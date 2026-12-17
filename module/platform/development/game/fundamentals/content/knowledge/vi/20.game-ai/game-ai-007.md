# Điều khiển chuyển động đuổi theo, né tránh và giữ khoảng cách

> **Trọng tâm bài học:** Tính vận tốc mong muốn cho seek, arrive, flee và giữ vành khoảng cách trong một mô hình đom đóm 2D hư cấu, rồi kiểm tra nó qua từng tick. **Nguyên tắc cốt lõi:** Ý định, steering và motor có quyền hạn khác nhau; vận tốc mong muốn không phải chuyển động đã được chấp nhận, và tách nhóm không thay thế ràng buộc va chạm.

## Mục tiêu học tập

- Phân biệt chọn mục đích, chọn vận tốc mong muốn và thực hiện chuyển động có ràng buộc.
- Tính seek, arrive, flee và điều chỉnh vào/ra một vành khoảng cách bằng vector có đơn vị.
- Giải thích tác dụng của giới hạn tốc độ, gia tốc, thời gian đáp ứng và tick cố định.
- Xử lý hai điểm trùng nhau, ID đối tượng cũ, khoảng cách đúng tại biên và dữ liệu không hữu hạn.
- Kết hợp ý định, tách nhóm và thiên lệch tránh chậu cây mà không coi tổng vector là bảo đảm va chạm.
- Đọc và chạy một mô hình JavaScript tự chứa, phân biệt kết quả số học đã kiểm thử với hình ảnh hay physics của engine chưa kiểm thử.

## 1. Bối cảnh và giới hạn của bài

Một con đom đóm trong trò chơi vườn hoa có thể bay về một bông hoa, giảm tốc trước khi đến, lùi khỏi một dấu sáng hoặc giữ một vành khoảng cách quanh nhụy hoa. Nếu chỉ cộng hoặc trừ vị trí trong mỗi khung hình, hành vi rất dễ phụ thuộc FPS, xuyên qua chậu cây và đổi hướng liên tục tại một ngưỡng.

Bài này xây dựng lớp **điều hướng chuyển động cục bộ trong game 2D**: từ một ý định đơn giản, tính vận tốc mong muốn, giới hạn tốc độ đổi vận tốc rồi giao một phép dịch chuyển cho motor. Toàn bộ ví dụ là tọa độ, đĩa tròn và sprite hư cấu trên màn hình. Không có cảm biến, phương tiện hay ứng dụng theo dõi trong thế giới thực.

Kiến thức đầu vào: tọa độ 2D, vector cộng/trừ, độ dài, hàm số, vòng lặp và khái niệm vận tốc. Không cần engine để chạy ví dụ. Một runtime Node.js 20 trở lên là đủ.

Phần chuyên môn tập trung vào chuyển động. Cách NPC quyết định chọn bông hoa nào, thuật toán tìm đường toàn cục, hoạt ảnh cánh và phối trộn âm thanh là các lớp liên quan nhưng không được lén đưa vào công thức steering. Nếu cần đi vòng qua một mê cung, tăng hệ số tránh vật cản của ví dụ này không thay thế được tìm đường.

## 2. Ba lớp cần tách trước khi viết vector

Một chuỗi điều khiển có thể được chia thành:

1. **Ý định:** “bay tới bông hoa A”, “giữ vành quanh hoa A”, “tạm nghỉ”.
2. **Steering:** với vị trí và vận tốc hiện tại, đề xuất vận tốc nào cho tick kế tiếp?
3. **Motor:** áp dụng giới hạn và ràng buộc hình học để quyết định chuyển động thực sự được chấp nhận.

Việc tách lớp phù hợp với cách tư duy hành vi chuyển động trong [tài liệu gốc của Craig Reynolds](https://www.red3d.com/cwr/steer/). Công thức điều chỉnh và toàn bộ mã vườn hoa trong bài là ví dụ tự xây dựng. Không cần sao chép một thư viện steering để hiểu hợp đồng giữa các lớp.

| Dữ liệu | Ai sở hữu? | Ai được đọc? | Sai lầm cần tránh |
|---|---|---|---|
| ID bông hoa đang được chọn | Luật hành vi | Steering, debug | Steering tự đổi hoa mỗi khi gặp chậu |
| Vị trí/vận tốc trước tick | Simulation | Mọi bộ tính của tick | Một sprite nhìn thấy vị trí mới của sprite khác trong cùng lượt |
| Vận tốc mong muốn | Steering | Bộ tích phân, debug | Ghi thẳng transform rồi vẫn chạy motor |
| Dịch chuyển được chấp nhận | Motor | Simulation, hoạt ảnh | Animation kéo ngược body về pose cũ |
| Pose vẽ nội suy | Presentation | Renderer | Dùng pose này làm dữ liệu simulation cho tick tiếp theo |

Một NPC có thể muốn đi sang phải nhưng motor chỉ cho đi được một phần đoạn rồi dừng trước chậu. Đây không phải hai “sự thật” cạnh tranh. Ý định và kết quả là hai đại lượng khác nhau, cùng cần được giữ để chẩn đoán.

### Hợp đồng tọa độ của ví dụ

- Mặt phẳng dùng trục \(+x\) sang phải, \(+y\) lên trên.
- Tọa độ và bán kính dùng **px ảo**. Đó là đơn vị của mô hình, không cam kết là pixel vật lý của màn hình.
- Vận tốc dùng px/giây; gia tốc dùng px/giây²; thời gian dùng giây.
- Tất cả vector trong một phép tính đều ở cùng không gian world 2D.
- Bán kính sprite dùng cho ràng buộc với chậu. Bán kính vành quanh hoa được đo giữa hai tâm, không tự cộng bán kính sprite.
- Hoa là mốc hư cấu có ID và thế hệ. Cùng ID nhưng thế hệ khác nghĩa là đối tượng đã được tạo lại.
- Một tick đọc một snapshot. Hình ảnh có thể được vẽ nhiều hoặc ít khung hơn số tick đó.

Khi chuyển sang canvas có \(+y\) đi xuống, bạn có thể đổi tọa độ tại lớp vẽ. Không nên vừa đổi dấu trong renderer vừa đổi dấu ở mọi hành vi. Hướng quay được gọi theo phép toán `(-y, x)` trong hệ tọa độ đã khai báo, không dựa vào cảm giác nhìn đồng hồ trên một hệ trục chưa rõ.

### Những mode được triển khai

| Mode | Ý nghĩa trong vườn hoa | Khi không có đúng hoa |
|---|---|---|
| `seek` | Hướng về vị trí hoa hiện tại với tốc độ đề xuất lớn nhất | Hãm về đứng yên |
| `arrive` | Hướng về hoa và giảm tốc theo khoảng cách | Hãm về đứng yên |
| `flee` | Hướng ra xa dấu hoa khi đang trong phạm vi kích hoạt | Hãm về đứng yên |
| `band` | Điều chỉnh vào/ra vành, có thể thêm vận tốc tiếp tuyến | Hãm về đứng yên |
| `idle` | Hãm có kiểm soát; không cộng chuyển động nhóm | Không cần hoa |

`flee` ở đây là tên một phép vector trong game: dấu sáng làm đom đóm tản ra. Không có mô hình né một đối thủ ngoài đời. `seek` hướng về **vị trí hiện tại** của mốc. Nó chưa triển khai dự đoán giao điểm với một mục tiêu chuyển động.

“Giữ khoảng cách” cũng cần định nghĩa rõ. Duy trì bán kính tâm–tâm 22 px không đồng nghĩa giữ hở mép 22 px. Nếu muốn khoảng hở giữa hai đĩa, phải chuyển thành khoảng cách tâm bằng cách cộng bán kính của cả hai.

## 3. Từ vector vị trí đến vận tốc thực hiện

Cho \(p\) là tâm sprite và \(q\) là tâm hoa:

\[
r=q-p,\qquad d=\sqrt{r_x^2+r_y^2}
\]

Nếu \(d>0\), hướng tới hoa là \(n=r/d\); hướng ra xa là \(-n\).

Một vector vị trí không phải vận tốc. Viết `position += target - position` sẽ nhảy thẳng tới mục tiêu trong một lượt. Viết `position += normalize(target - position) * 2` sẽ di chuyển hai đơn vị **mỗi lần gọi**, không phải hai đơn vị mỗi giây.

Hợp đồng tích phân của bài:

\[
a=\operatorname{limit}\!\left(\frac{v^*-v}{\tau},a_{\max}\right)
\]

\[
v_{\text{free}}=\operatorname{limit}(v+a\Delta t,v_{\max})
\]

\[
\Delta p_{\text{requested}}=v_{\text{free}}\Delta t
\]

Trong đó:

- \(v^*\): vận tốc mong muốn sau khi kết hợp các ảnh hưởng.
- \(v\): vận tốc đang có.
- \(\tau>0\): thời gian đáp ứng, đơn vị giây.
- `limit(vector, m)`: giữ hướng và chỉ rút ngắn vector khi độ dài vượt `m`.
- Motor có quyền cắt bớt \(\Delta p_{\text{requested}}\) khi gặp chậu.

Giới hạn gia tốc là giới hạn **độ dài vector**, không phải kẹp riêng mỗi trục. Nếu kẹp \(a_x\) và \(a_y\) vào cùng biên \(90\), chuyển động chéo có thể đạt độ dài \(90\sqrt{2}\), làm thông số “90 px/giây²” không còn đúng.

### Ví dụ một tick

Sprite tại `(0, 0)`, vận tốc `(0, 0)`, vận tốc muốn là `(36, 0)`, \(\tau=0.2\), \(a_{\max}=90\), \(\Delta t=1/60\).

- Gia tốc trước giới hạn: `(180, 0)` px/giây².
- Sau giới hạn: `(90, 0)`.
- Vận tốc tự do: `(1.5, 0)` px/giây.
- Dịch chuyển yêu cầu: `(0.025, 0)` px.

Không được nhân `dt` thêm một lần nữa khi biến đổi gia tốc thành vận tốc rồi gọi API nhận vận tốc của engine. Ngược lại, API nhận **dịch chuyển** cần vector đã nhân `dt`. Chỉ tên biến `velocity` không đủ xác định API đang chờ loại đại lượng nào.

### Chuẩn hóa vector rỗng

Hai tâm có thể trùng nhau. Chia vector `(0,0)` cho độ dài 0 tạo dữ liệu không hợp lệ.

Bài dùng hai chính sách:

- Seek/arrive đúng tại tâm hoa trả về vận tốc đề xuất bằng 0.
- Flee/band cần hướng ra xa nên dùng hướng dự phòng xác định từ `hand`, không gọi số ngẫu nhiên mỗi tick.

Hướng dự phòng không khôi phục một hướng hình học bị mất. Nó chỉ là luật phá thế đối xứng để chương trình hữu hạn và có thể lặp lại. Nếu mỹ thuật muốn hướng khác cho từng sprite, hãy cấp `hand` hoặc một hướng khởi tạo như dữ liệu ổn định của instance.

### Phanh mềm không phải phanh tức thời

Vận tốc đề xuất bằng 0 vẫn cần thời gian làm vận tốc hiện tại nhỏ đi. Đó là đặc tính của mô hình có quán tính, không phải lỗi thiếu `return`.

Với gia tốc phanh gần hằng, ước lượng \(v^2/(2a)\) giúp hiểu tại sao một vùng giảm tốc quá ngắn dễ gây vượt đích. Đây là ước lượng cho trường hợp một chiều, không phải chứng minh hội tụ cho mô hình tổng vector có tiếp tuyến, chậu và nhiều sprite.

Nếu thiết kế yêu cầu đứng yên tức thời khi mở menu, đó là **pause policy** riêng. Không sửa `maxAccel` lên cực lớn chỉ để pause.

## 4. Seek, arrive và flee: cùng hướng nhưng khác hợp đồng tốc độ

### 4.1. Seek liên tục

\[
v^*_{\text{seek}}=
\begin{cases}
v_{\max}n & d>\varepsilon\\
0 & \text{ngược lại}
\end{cases}
\]

Seek hữu ích khi bám một waypoint chưa phải điểm cuối. Nó không tự có vùng dừng. Nếu một sprite có quán tính bay xuyên qua tâm mốc, hướng seek sẽ đổi sang phía ngược lại và có thể tạo dao động.

Đừng gọi seek là arrive chỉ vì hình ảnh đang “tiến gần”. Tốc độ mong muốn ở sát đích mới là khác biệt quan trọng.

### 4.2. Arrive với vùng dừng và vùng giảm tốc

Chọn \(r_{\text{stop}}<r_{\text{slow}}\):

\[
s(d)=v_{\max}\,
\operatorname{clamp}\!\left(
\frac{d-r_{\text{stop}}}{r_{\text{slow}}-r_{\text{stop}}},
0,1\right)
\]

\[
v^*_{\text{arrive}}=s(d)n
\]

Ở cấu hình mẫu, `stopRadius = 1`, `slowRadius = 24`, `maxSpeed = 36`.

| Khoảng cách tâm \(d\) | Tốc độ muốn | Cách đọc |
|---|---:|---|
| 0 hoặc 1 px | 0 px/giây | Trong vùng dừng |
| 12.5 px | 18 px/giây | Nửa vùng chuyển tiếp |
| 24 px | 36 px/giây | Đạt trần |
| 60 px | 36 px/giây | Xa hơn không làm tăng trần |

Công thức liên tục tại hai biên, nhưng chuyển động thực hiện vẫn phụ thuộc vận tốc đang có và giới hạn gia tốc. Với \(\tau\) rất lớn, một sprite nhanh vẫn có thể vượt vùng dừng rồi quay lại. Không dùng một test thành công với cấu hình mẫu để tuyên bố mọi cấu hình arrive đều hội tụ.

Một chính sách khác là snap về điểm dừng khi đã đủ gần và đủ chậm. Nếu thêm chính sách đó, phải nêu hai điều kiện, giới hạn sai số và ai sở hữu snap. Ví dụ không lén dịch sprite tới tâm để làm bài kiểm tra “đẹp”.

### 4.3. Flee có phạm vi

Bài dùng một trường hợp đơn giản:

\[
v^*_{\text{flee}}=
\begin{cases}
-v_{\max}n & d<r_{\text{flee}}\\
0 & d\ge r_{\text{flee}}
\end{cases}
\]

Tại đúng `fleeRange`, vận tốc đề xuất bằng 0. Sprite còn vận tốc vẫn phanh dần chứ không đứng ngay trên đường tròn.

Hàm này có bước nhảy ở ngưỡng phạm vi. Đó là sự đánh đổi có chủ ý để thấy rõ hợp đồng. Nếu dấu hoa dao động quanh biên khiến hiệu ứng bật/tắt, có thể:

- Dùng tốc độ giảm dần khi tiến tới biên.
- Dùng hai ngưỡng vào/ra và một bit trạng thái.
- Khóa mode trong một thời lượng tối thiểu của game.

Không trộn ba cách mà không giải thích thứ tự ưu tiên. Trong ví dụ chạy được, **chỉ mode `band` có hysteresis**. Mode flee không được quảng cáo là đã có chống rung.

### 4.4. Hoa chuyển động

Mỗi tick có thể cung cấp một vị trí hoa mới. Seek/arrive khi đó phản ứng với snapshot mới nhất. Chúng không bảo đảm bắt kịp hoa có tốc độ lớn hơn `maxSpeed`.

Một dự đoán ngắn theo vận tốc mốc là một biến thể khác, không được triển khai trong bài. Trước khi thêm bất kỳ dự đoán nào, phải phân biệt sai số lấy mẫu, hiệu ứng hoạt ảnh, mất mốc và giới hạn tốc độ. Đối với đom đóm trang trí, dùng vị trí mốc hiện tại thường dễ đọc và dễ chỉnh hơn một cơ chế dự đoán không cần thiết.

## 5. Giữ một vành khoảng cách thay vì một đường tròn mong manh

Dùng một bán kính chính xác làm điều kiện đổi chiều thường gây rung: ở trong thì ra, vừa vượt ra thì vào. Thay vào đó, đặt:

- `inner = 18` px.
- `outer = 26` px.
- Trung điểm `mid = 22` px.
- Trạng thái hướng kính `out`, `in` hoặc `hold`.

### Luật chuyển trạng thái

1. Nếu \(d<18\), chuyển sang `out`.
2. Nếu \(d>26\), chuyển sang `in`.
3. Khi ở trong vành:
   - `out` được giữ cho đến khi \(d\ge22\).
   - `in` được giữ cho đến khi \(d\le22\).
   - `hold` tiếp tục giữ.
4. Tại đúng 18 hoặc 26, không tự kích hoạt một nhánh mới từ `hold`.

Đây là hysteresis theo **trạng thái đang có**. Hai sprite cùng cách tâm 20 px có thể nhận kết quả khác nếu một sprite đang `out`, còn sprite kia đã `in`. Điều đó không ngẫu nhiên: lịch sử ngắn đã được biểu diễn tường minh trong state.

| Trạng thái trước | \(d\) | Trạng thái sau | Giải thích |
|---|---:|---|---|
| `hold` | 17 | `out` | Quá gần |
| `out` | 20 | `out` | Chưa đến trung điểm |
| `out` | 22 | `hold` | Đã đủ xa |
| `in` | 24 | `in` | Chưa vào đến trung điểm |
| `in` | 20 | `hold` | Đã đủ gần |
| `hold` | 26 | `hold` | Bằng biên ngoài, không vượt |
| `hold` | 27 | `in` | Quá xa |

### Thành phần hướng kính và tiếp tuyến

Đặt \(u\) là hướng từ hoa ra sprite. Khi cần ra:

\[
s_r=v_{\max}\operatorname{clamp}((22-d)/r_{\text{slow}},0,1)
\]

Khi cần vào:

\[
s_r=-v_{\max}\operatorname{clamp}((d-22)/r_{\text{slow}},0,1)
\]

Khi `hold`, \(s_r=0\). Một tiếp tuyến vuông góc là \(t=(-u_y,u_x)\); nhân với `hand` để chọn chiều quay.

\[
v^*_{\text{band}}=\operatorname{limit}(s_ru+s_tt,v_{\max})
\]

`orbitSpeed = 0` cho một luật giữ khoảng cách không có chuyển động tiếp tuyến. `orbitSpeed = 8` tạo chuyển động bay vòng nhẹ. Cả hai đều dùng được; mã chấp nhận giá trị 0 ở thông số này.

Không có bảo đảm rằng vận tốc thực luôn tiếp tuyến đúng tuyệt đối. Gia tốc hữu hạn tạo trễ đổi hướng, và bước tích phân thẳng theo tick tạo sai số hướng kính. Vì vậy sprite có thể ổn định gần trung điểm nhưng không đúng bằng 22 px. Vành là mục tiêu hành vi, không phải một ràng buộc cứng như một khớp vật lý.

Mode `band` cũng không bảo đảm mọi thời điểm đều trong `[18,26]`. Khi bắt đầu ở 40 px, nó phải mất thời gian để vào vành. Khi hoa bị teleport, khoảng cách có thể thay đổi tức thời. Nếu luật game đòi ràng buộc tuyệt đối, đó là một mô hình khác cần giải quyết riêng.

## 6. Tách nhóm, thiên lệch tránh chậu và ràng buộc motor

Ba việc sau dễ bị gọi chung là “né tránh” nhưng không tương đương:

1. **Flee khỏi mốc:** đổi hướng ưu tiên theo một dấu game.
2. **Separation giữa sprite:** đề xuất giảm việc các sprite dồn vào nhau.
3. **Va chạm với chậu:** không chấp nhận một chuyển động đi qua hình đĩa đứng yên.

Ví dụ tính separation cho hai sprite ở gần nhau:

\[
v^*_{\text{sep},j}=u_{ij}\,
v_{\max}\left(1-\frac{d_{ij}}{r_{\text{sep}}}\right)
\quad\text{khi }d_{ij}<r_{\text{sep}}
\]

Tổng các đóng góp được giới hạn độ dài về `maxSpeed`. Trong công thức này, `separationRange` là khoảng cách **giữa tâm**, không phải khoảng hở giữa hai viền. Nó là tham số cảm giác nhóm; không phải phép kiểm tra giao nhau của hai shape.

Hai tâm trùng nhau dùng ID để chọn hai hướng đối nhau trên trục x. Không dùng `Math.random()` trong tick, vì một lần test lặp lại có thể đổi kết quả ngay ở điểm khó nhất.

Tuy nhiên, acceleration cap có thể làm hai sprite nhận cùng vận tốc ở tick đầu dù `wanted` khác nhau. Separation cũng có thể bị triệt tiêu bởi ảnh hưởng khác. Vì vậy nó **không phải** hệ thống chống xuyên nhau và không bảo đảm nhóm thoát được chỗ kẹt.

### Chậu cây là đĩa tĩnh

Từ tâm sprite đến tâm chậu, tính:

\[
gap=d-r_{\text{sprite}}-r_{\text{pot}}
\]

Nếu `gap` nhỏ hơn `avoidMargin`, bộ tính chọn chậu có gap nhỏ nhất rồi tạo một thiên lệch gồm hướng ra xa và một phần tiếp tuyến. Bằng gap thì ID ổn định quyết định chậu được giữ trước.

Lý do chỉ chọn một chậu: mô hình dễ giải thích và chẩn đoán. Đây cũng là một giới hạn: trong một khe hẹp, chậu nguy hiểm thứ hai có thể chưa được phản ánh đủ trong steering. Motor vẫn kiểm tra **mọi chậu**, nên ràng buộc đĩa tĩnh và lựa chọn steering không bị nhập làm một.

Thiên lệch tiếp tuyến giúp tránh trường hợp chỉ có lực đẩy đối đầu với hướng tới hoa. Nhưng nó không chứng minh thoát được tất cả cấu hình đối xứng. Một vành chậu kín hoặc một lối không đủ rộng vẫn không có đường đi.

### Phép motor của bài kiểm tra cả đoạn dịch chuyển

Nếu chỉ kiểm tra vị trí cuối tick, một sprite có thể bắt đầu bên trái chậu và kết thúc bên phải chậu mà cả hai đầu đều ở ngoài. Đường đi ở giữa vẫn xuyên qua chậu.

Ví dụ dùng phép giao đoạn thẳng với đĩa mở rộng:

- Mở rộng bán kính chậu thành \(R=r_{\text{sprite}}+r_{\text{pot}}\).
- Xét đoạn tâm sprite \(p+t\Delta p\), với \(0\le t\le1\).
- Nếu đoạn đi vào phần trong đĩa, chọn thời điểm giao đầu tiên.
- Dừng một khoảng số học nhỏ trước điểm đó; đặt vận tốc sau va chạm bằng 0.
- Nếu ngay đầu tick đã nằm sâu trong chậu, giữ nguyên vị trí và trả `SPAWN_OVERLAP`.

Với \(m=p-c\), nghiệm được tìm từ:

\[
(\Delta p\cdot\Delta p)t^2
+2(m\cdot\Delta p)t
+(m\cdot m-R^2)=0
\]

Đây là motor toán học riêng cho đĩa tĩnh trong game 2D. Nó không xử lý trượt theo tường, đa giác, chậu di động, lực, xoay shape hay va chạm giữa các sprite. Tiếp xúc tiếp tuyến không đi vào phần trong được phép đi qua. Các so sánh có epsilon, nên không được trình bày nó như một chứng minh hình học chính xác vô hạn.

`SPAWN_OVERLAP` không tự đẩy sprite ra một hướng tùy ý. Game cần tìm một điểm spawn hợp lệ hoặc có một bước phục hồi vị trí có kiểm tra. Vẽ sprite ở ngoài mà vẫn để body ở trong không giải quyết được lỗi simulation.

### Gia tốc khi motor cản

`maxAccel` ràng buộc thay đổi vận tốc tự do do steering. Va chạm có thể đặt vận tốc về 0 nhanh hơn mức đó. Vì vậy test gia tốc cần tách:

- Tick không bị cản: kiểm tra \(\lVert v_{next}-v\rVert\le a_{\max}\Delta t\).
- Tick có va chạm: kiểm tra hợp đồng motor và lý do bị cản, không áp nhầm bất biến gia tốc tự do.

Đồng thời, vận tốc lưu sau khi dừng trước chậu không phải vận tốc trung bình của toàn tick. Nếu animation cánh hay hiệu ứng cần tốc độ đã dịch chuyển, tính từ \((p_{next}-p)/\Delta t\), không lấy `wanted` làm sự thật.

## 7. Kết hợp ảnh hưởng và giữ kết quả lặp lại được

Ví dụ chọn một phép trộn đơn giản:

\[
v^*=\operatorname{limit}\left(
v^*_{\text{goal}}
+w_s v^*_{\text{sep}}
+w_o v^*_{\text{obstacle}},
v_{\max}\right)
\]

Trong `BASE`, \(w_s=0.5\), \(w_o=1.4\). Đây là trọng số không có đơn vị vì cả ba thành phần đã là px/giây.

**Giới hạn tốc độ cuối cùng không bảo đảm hướng cuối cùng hợp lý.** Hai ảnh hưởng trái hướng có thể triệt tiêu. Một trọng số lớn có thể làm quỹ đạo khó đọc. Đừng tăng mọi trọng số cùng lúc để “né mạnh hơn”.

Các lựa chọn khác có thể phù hợp hơn:

- Chọn theo ưu tiên: nếu phải xử lý nguy cơ chồng shape thì tạm không theo hoa.
- Phân bổ ngân sách vector: ảnh hưởng trước dùng một phần năng lực còn lại.
- Chọn từ tập vận tốc hợp lệ trong một hệ thống avoidance chuyên dụng.

Những lựa chọn này có hợp đồng khác nhau; bài không triển khai chúng dưới tên của phép trộn có trọng số.

### Snapshot và thứ tự

Tại đầu tick:

1. Kiểm tra mọi dữ liệu.
2. Sao chép và sắp sprite theo ID ổn định.
3. Sắp chậu theo ID.
4. Tính tất cả steering từ **mảng sprite trước tick**.
5. Chỉ ghi các kết quả vào một cấu trúc output mới.

Nếu cập nhật sprite A rồi dùng vị trí mới của A để tính B, thứ tự mảng làm thay đổi luật. Việc render engine duyệt node theo thứ tự nào không nên quyết định con đom đóm nào được “biết tương lai”.

Sắp ID cũng làm thứ tự cộng số thực ổn định trong cùng môi trường thực thi. Điều đó hữu ích cho test, nhưng **không** tạo một cam kết lockstep bit-for-bit giữa mọi engine, CPU hay phiên bản runtime. Những phép `sqrt`, biểu diễn vector float32/float64 và backend physics có thể khác.

### Dữ liệu bị từ chối

Chương trình từ chối:

- `NaN`, vô cực, tọa độ ngoài miền mô hình khai báo.
- ID trùng, mode không biết, thế hệ âm hay không nguyên.
- Bán kính không dương.
- `dt` quá lớn, vùng giảm tốc sai thứ tự, vành bị đảo.
- Vận tốc đầu vào đã lớn hơn trần đang áp dụng.

Một hot reload hạ `maxSpeed` có thể làm state cũ vi phạm kiểm tra cuối cùng. Đó là tín hiệu cần một chính sách migrate state tại ranh giới tick, không phải lý do xóa validation. Ví dụ không tự sửa âm thầm state hoặc config lỗi.

Input được kiểm tra trước khi tính và output được kiểm tra lại trước khi trả; không có ghi một nửa vào frame đầu vào. Miền tọa độ chỉ là giới hạn số học của mô hình, không phải collider biên bản đồ. Một update ra ngoài miền bị từ chối thay vì tự clamp hoặc chờ tới tick sau mới báo lỗi. Game gọi hàm vẫn cần quyết định báo lỗi, dừng instance hay dùng bản config hợp lệ trước đó.

### Luồng một tick

```mermaid
flowchart TD
    A["Snapshot world và config"] --> B{"Dữ liệu hợp lệ?"}
    B -- "Không" --> X["Từ chối; không sửa frame"]
    B -- "Có" --> C{"Đang pause?"}
    C -- "Có" --> P["Giữ tick, pose và vận tốc"]
    C -- "Không" --> D["Xác minh ID và thế hệ hoa"]
    D --> E["Tính ý định seek, arrive, flee hoặc band"]
    E --> F["Tính separation và thiên lệch chậu từ snapshot cũ"]
    F --> G["Trộn, giới hạn vận tốc muốn"]
    G --> H["Giới hạn gia tốc và tích phân"]
    H --> I["Motor đoạn với đĩa tĩnh"]
    I --> J["State mới và lý do debug"]
    J --> K["Vẽ nội suy, không sửa simulation"]
```

Sơ đồ phân biệt nhánh từ chối với một update hợp lệ nhưng bị chậu cản. Hai tình huống đó không nên cùng bị ghi thành “NPC đứng im”.

## 8. Sản phẩm mẫu — vườn đom đóm và chậu tròn

### Dữ kiện

- Tick 60 lần/giây.
- Tốc độ tối đa 36 px/giây; gia tốc tự do tối đa 90 px/giây².
- Thời gian đáp ứng 0.2 giây.
- Hoa ID `flower`, thế hệ 1, tại `(60,0)`.
- Đom đóm bán kính 2 px, bắt đầu ở `(0,0)`, vận tốc bằng 0.
- Ca arrive đầu tiên không có sprite khác hoặc chậu; các ca kiểm thử sau độc lập với nó.
- Ca đĩa tĩnh dùng chậu tâm `(0,0)`, bán kính 3; gọi riêng motor trên một đoạn dài để bắt lỗi xuyên chậu.
- Ca nhóm có hai sprite và hai chậu; chỉ kiểm tra giới hạn và ràng buộc đĩa tĩnh, không hứa cả nhóm sẽ tới đích.

### Sản phẩm bàn giao và đầu ra cần quan sát

Sản phẩm hoàn chỉnh là chương trình tự chứa ở mục 9 cùng kết quả đối chiếu ở mục 10: nhận snapshot world và config, trả state mới đã kiểm tra cùng debug, không sửa frame gốc. Người học chép một khối mã đầy đủ, chạy toàn bộ bộ kiểm thử rồi đối chiếu JSON; không cần ghép một thư viện hay scene ẩn. Ca arrive phải vào bao dừng mẫu sau 900 tick, ca đoạn dài phải dừng ở x xấp xỉ -5.000001, và các nhánh pause, mốc sai thế hệ, spawn overlap cùng dữ liệu lỗi phải giữ đúng hợp đồng đã nêu.

Chương trình ở mục 9 phải in:

- Tick và chuyển động đầu tiên của arrive.
- Khoảng cách còn lại sau 900 tick trong ca không chậu.
- Vị trí dừng trước đĩa của ca đoạn dài.
- Lý do cản chuyển động.
- Số assertion đã đi qua.

Số kiểm tra là bằng chứng về các điều kiện được mã hóa, không phải thước đo chất lượng hình ảnh hay hiệu năng. Dữ liệu hoàn toàn tổng hợp; không có benchmark GPU, đường bay đo từ trò chơi thật hay thí nghiệm người chơi.

### Vì sao thiết kế như vậy?

1. **Dùng một mốc hoa có ID/thế hệ:** minh họa mất mốc mà không cần registry phức tạp; tạo lại cùng ID không được tự bám nhầm.
2. **Giữ `desired` và motor riêng:** một ý định sai có thể bị motor cản; debug phải chỉ ra sai ở tầng nào.
3. **Dùng đĩa tĩnh:** công thức đủ nhỏ để người học kiểm tra; giới hạn của mô hình hiện rõ thay vì giả làm physics engine.
4. **Giữ state và debug tách:** UI chẩn đoán có thể vẽ mũi tên mà không trở thành nguồn dữ liệu hành vi.
5. **Cấp `hand` xác định:** phá đối xứng mà không đưa ngẫu nhiên không kiểm soát vào vòng lặp.
6. **Validation trước update:** một sprite lỗi không làm các sprite khác đã di chuyển nửa lượt.

### Các nhánh bất thường phải đọc được

- Không có đúng hoa: `NO_FLOWER`, hãm có kiểm soát; không âm thầm đổi sang hoa khác.
- Pause: giữ nguyên vị trí, vận tốc và tick mô phỏng; trả debug `PAUSED`.
- Spawn nằm trong chậu: `SPAWN_OVERLAP`, cần tầng sở hữu spawn xử lý.
- Đĩa cản: `FIXTURE`, vị trí được cắt ở trước tiếp xúc; không đổi hoa.
- Hai tâm sprite trùng: separation dùng ID; không bảo đảm chúng tách ngay trong một tick.
- Config/input sai: ném lỗi trước khi tạo ra một lượt cập nhật được chấp nhận.

## 9. Chương trình JavaScript chạy độc lập

Chép toàn bộ khối sau vào một file do bạn tự tạo, ví dụ `firefly-steering.js`, rồi chạy `node firefly-steering.js`. Không cần package ngoài. Các lời gọi `moveDisk` trực tiếp trong test cố ý thử đoạn dài; chúng không có nghĩa là `step` chấp nhận một `dt` lớn như vậy.

Đây là mã mô hình và bộ kiểm thử số học, không phải script gắn sẵn vào một scene engine. Giới hạn 64 sprite/chậu và miền tọa độ trong validation là giới hạn của bài thực hành, không phải một khuyến nghị tối ưu cho mọi dự án.

```js
"use strict";

// Node.js 20+; đơn vị tọa độ ảo: px, giây.
const BASE = Object.freeze({
  dt: 1 / 60, maxSpeed: 36, maxAccel: 90, response: 0.2,
  stopRadius: 1, slowRadius: 24, fleeRange: 32,
  inner: 18, outer: 26, orbitSpeed: 8,
  separationRange: 12, separationWeight: 0.5,
  avoidMargin: 12, avoidWeight: 1.4
});
const EPS = 1e-9;
const zero = () => ({ x: 0, y: 0 });
const add = (a,b) => ({ x:a.x+b.x, y:a.y+b.y });
const sub = (a,b) => ({ x:a.x-b.x, y:a.y-b.y });
const mul = (a,k) => ({ x:a.x*k, y:a.y*k });
const dot = (a,b) => a.x*b.x + a.y*b.y;
const length = a => Math.hypot(a.x,a.y);
const clamp = (x,a,b) => Math.max(a,Math.min(b,x));
const unit = (a,fallback={x:1,y:0}) => {
  const n=length(a); return n>EPS ? mul(a,1/n) : {...fallback};
};
const limit = (a,max) => {
  const n=length(a); return n>max && n>EPS ? mul(a,max/n) : {...a};
};
const order = (a,b) => a.id<b.id ? -1 : a.id>b.id ? 1 : 0;
function need(ok,message) { if (!ok) throw new Error(message); }
function scalar(n,max=10000) {
  return Number.isFinite(n) && Math.abs(n)<=max;
}
function vec(v) { return v && scalar(v.x) && scalar(v.y); }
function id(s) { return typeof s==="string" && /^[A-Za-z0-9_-]{1,32}$/.test(s); }
function integer(n) { return Number.isSafeInteger(n) && n>=0; }
function config(c) {
  const mayBeZero=new Set(["orbitSpeed","separationWeight","avoidWeight"]);
  for (const key of Object.keys(BASE))
    need(scalar(c[key]) && (mayBeZero.has(key)?c[key]>=0:c[key]>0),"config: "+key);
  need(c.dt<=0.05,"dt too large");
  need(c.stopRadius<c.slowRadius,"arrival radii");
  need(c.inner<c.outer,"band radii");
  need(c.orbitSpeed<=c.maxSpeed,"orbit speed");
}
function validate(f,c) {
  config(c);
  need(f && integer(f.tick) && f.tick<Number.MAX_SAFE_INTEGER,"tick");
  need(typeof f.paused==="boolean","paused");
  need(Array.isArray(f.agents) && f.agents.length<=64,"agents");
  need(Array.isArray(f.fixtures) && f.fixtures.length<=64,"fixtures");
  if (f.flower!==null)
    need(f.flower && id(f.flower.id) && integer(f.flower.gen) &&
      vec(f.flower.p),"flower");
  const seen=new Set();
  for (const a of f.agents) {
    need(a && id(a.id) && !seen.has(a.id),"agent id");
    seen.add(a.id);
    need(vec(a.p) && vec(a.v) && length(a.v)<=c.maxSpeed+EPS,"agent vectors");
    need(scalar(a.radius,100) && a.radius>0,"agent radius");
    need(["seek","arrive","flee","band","idle"].includes(a.mode),"mode");
    need(["hold","in","out"].includes(a.band),"band");
    need(a.hand===1 || a.hand===-1,"hand");
    need(id(a.targetId) && integer(a.targetGen),"target");
  }
  seen.clear();
  for (const o of f.fixtures) {
    need(o && id(o.id) && !seen.has(o.id),"fixture id");
    seen.add(o.id);
    need(vec(o.p) && scalar(o.radius,100) && o.radius>0,"fixture");
  }
}
function desired(a,flower,c) {
  if (a.mode==="idle") return {v:zero(),band:"hold",reason:"IDLE"};
  if (!flower || flower.id!==a.targetId || flower.gen!==a.targetGen)
    return {v:zero(),band:"hold",reason:"NO_FLOWER"};
  const to=sub(flower.p,a.p), d=length(to);
  const toward=unit(to), away=unit(mul(to,-1),{x:a.hand,y:0});
  if (a.mode==="seek")
    return {v:d>EPS?mul(toward,c.maxSpeed):zero(),band:"hold",reason:"SEEK"};
  if (a.mode==="arrive") {
    const s=c.maxSpeed*clamp((d-c.stopRadius)/(c.slowRadius-c.stopRadius),0,1);
    return {v:mul(toward,s),band:"hold",reason:"ARRIVE"};
  }
  if (a.mode==="flee")
    return {v:d<c.fleeRange?mul(away,c.maxSpeed):zero(),band:"hold",reason:"FLEE"};
  const mid=(c.inner+c.outer)/2;
  let b=a.band;
  if (d<c.inner) b="out";
  else if (d>c.outer) b="in";
  else if ((b==="out" && d>=mid) || (b==="in" && d<=mid)) b="hold";
  let radial=0;
  if (b==="out") radial=c.maxSpeed*clamp((mid-d)/c.slowRadius,0,1);
  if (b==="in") radial=-c.maxSpeed*clamp((d-mid)/c.slowRadius,0,1);
  const tangent={x:-away.y*a.hand,y:away.x*a.hand};
  return {
    v:limit(add(mul(away,radial),mul(tangent,c.orbitSpeed)),c.maxSpeed),
    band:b,reason:"BAND_"+b.toUpperCase()
  };
}
function separation(a,all,c) {
  let sum=zero();
  for (const other of all) {
    if (other.id===a.id) continue;
    const delta=sub(a.p,other.p), d=length(delta);
    if (d>=c.separationRange) continue;
    // Hai điểm trùng nhau nhận hai hướng đối nhau, không dùng random().
    const fallback={x:a.id<other.id?-1:1,y:0};
    const strength=c.maxSpeed*(1-d/c.separationRange);
    sum=add(sum,mul(unit(delta,fallback),strength));
  }
  return limit(sum,c.maxSpeed);
}
function fixtureBias(a,fixtures,c) {
  let selected=null, best=Infinity;
  // fixtures đã sort; bằng gap thì giữ ID nhỏ hơn.
  for (const o of fixtures) {
    const gap=length(sub(a.p,o.p))-a.radius-o.radius;
    if (gap<c.avoidMargin && gap<best) { selected=o; best=gap; }
  }
  if (!selected) return {v:zero(),id:null};
  const away=unit(sub(a.p,selected.p),{x:a.hand,y:0});
  const tangent={x:-away.y*a.hand,y:away.x*a.hand};
  const s=c.maxSpeed*clamp(1-best/c.avoidMargin,0,1);
  return {v:limit(mul(add(away,mul(tangent,0.5)),s),c.maxSpeed),id:selected.id};
}
// Motor riêng cho đĩa đứng yên. Không xử lý hình đa giác hoặc đĩa di động.
function moveDisk(p,velocity,dt,radius,fixtures) {
  const delta=mul(velocity,dt), aa=dot(delta,delta);
  let earliest=1, hit=null;
  for (const o of fixtures) {
    const m=sub(p,o.p), R=radius+o.radius;
    const cc=dot(m,m)-R*R, bb=dot(m,delta);
    if (cc < -EPS)
      return {p:{...p},v:zero(),blocked:"SPAWN_OVERLAP",fixture:o.id};
    if (aa<=EPS) continue;
    if (cc<=EPS && bb<0) {
      earliest=0; hit=o.id; break;
    }
    const disc=bb*bb-aa*cc;
    // Tiếp tuyến không đi vào phần trong của đĩa được phép đi qua.
    if (disc<=EPS) continue;
    const t=(-bb-Math.sqrt(disc))/aa;
    if (t>=0 && t<=earliest) { earliest=t; hit=o.id; }
  }
  if (hit!==null) {
    const safe=Math.max(0,earliest-1e-6/Math.max(length(delta),1e-6));
    return {p:add(p,mul(delta,safe)),v:zero(),blocked:"FIXTURE",fixture:hit};
  }
  return {p:add(p,delta),v:{...velocity},blocked:null,fixture:null};
}
function step(frame,c=BASE) {
  // Toàn bộ dữ liệu được kiểm tra trước khi tính, không sửa input.
  validate(frame,c);
  const all=frame.agents.slice().sort(order);
  const fixtures=frame.fixtures.slice().sort(order);
  const out={
    tick:frame.tick+(frame.paused?0:1),paused:frame.paused,
    flower:frame.flower?{...frame.flower,p:{...frame.flower.p}}:null,
    fixtures:fixtures.map(o=>({...o,p:{...o.p}})),
    agents:[],debug:[]
  };
  for (const a of all) {
    if (frame.paused) {
      out.agents.push({...a,p:{...a.p},v:{...a.v}});
      out.debug.push({id:a.id,reason:"PAUSED",blocked:null});
      continue;
    }
    const goal=desired(a,frame.flower,c);
    const moving=goal.reason!=="IDLE" && goal.reason!=="NO_FLOWER";
    const sep=moving?separation(a,all,c):zero();
    const bias=moving?fixtureBias(a,fixtures,c):{v:zero(),id:null};
    const wanted=limit(add(goal.v,
      add(mul(sep,c.separationWeight),mul(bias.v,c.avoidWeight))),c.maxSpeed);
    const accel=limit(mul(sub(wanted,a.v),1/c.response),c.maxAccel);
    const freeVelocity=limit(add(a.v,mul(accel,c.dt)),c.maxSpeed);
    const moved=moveDisk(a.p,freeVelocity,c.dt,a.radius,fixtures);
    out.agents.push({...a,p:moved.p,v:moved.v,band:goal.band});
    out.debug.push({
      id:a.id,reason:goal.reason,goal:goal.v,wanted,accel,
      biasFixture:bias.id,blocked:moved.blocked,fixture:moved.fixture
    });
  }
  // Không trả state vượt miền số học rồi mới lỗi ở tick sau.
  validate(out,c);
  return out;
}
function agent(idValue,p,mode="arrive") {
  return {id:idValue,p:{...p},v:zero(),radius:2,mode,
    band:"hold",hand:1,targetId:"flower",targetGen:1};
}
function world(agents,fixtures=[]) {
  return {tick:0,paused:false,flower:{id:"flower",gen:1,p:{x:60,y:0}},
    fixtures,agents};
}
let checks=0;
function check(ok,label) { checks++; if (!ok) throw new Error(label); }
function near(a,b,eps=1e-8) { return Math.abs(a-b)<=eps; }
function rejects(fn,label) {
  let failed=false; try { fn(); } catch { failed=true; } check(failed,label);
}
function runTests() {
  const c=BASE, a=agent("a",{x:0,y:0});
  let w=world([a]);
  const original=JSON.stringify(w), first=step(w);
  check(JSON.stringify(w)===original,"input unchanged");
  check(near(first.agents[0].v.x,1.5),"first vx");
  check(near(first.agents[0].p.x,0.025),"first px");
  check(first.tick===1,"tick once");
  for (let i=0;i<900;i++) {
    const old=w.agents[0]; w=step(w); const now=w.agents[0];
    check(length(now.v)<=c.maxSpeed+EPS,"speed cap");
    check(length(sub(now.v,old.v))<=c.maxAccel*c.dt+1e-8,"free acceleration cap");
    check(Number.isFinite(now.p.x+now.p.y),"finite");
  }
  check(length(sub(w.agents[0].p,w.flower.p))<1.01,"arrival envelope");
  const paused={...w,paused:true}; const frozen=step(paused);
  check(frozen.tick===paused.tick,"pause tick policy");
  check(JSON.stringify(frozen.agents)===JSON.stringify(paused.agents),"pause freeze");
  const missing=world([{...a,v:{x:10,y:0},targetGen:2}]);
  const miss=step(missing);
  check(miss.debug[0].reason==="NO_FLOWER","generation mismatch");
  check(miss.agents[0].v.x<10,"missing target brakes");
  let at=agent("center",{x:60,y:0},"flee");
  const flee=step(world([at]));
  check(flee.agents[0].v.x>0,"coincident flee fallback");
  const far=desired({...a,p:{x:0,y:0},mode:"flee"},w.flower,c);
  check(length(far.v)===0,"flee radius cutoff");
  const f={id:"flower",gen:1,p:zero()};
  const b=agent("b",{x:30,y:0},"band");
  check(desired(b,f,c).band==="in","outside band");
  check(desired({...b,p:{x:20,y:0},band:"in"},f,c).band==="hold","inner half reached");
  check(desired({...b,p:{x:17,y:0},band:"hold"},f,c).band==="out","too close");
  check(desired({...b,p:{x:20,y:0},band:"out"},f,c).band==="out","hysteresis retains");
  check(desired({...b,p:{x:22,y:0},band:"out"},f,c).band==="hold","midpoint releases");
  const ca=agent("a",zero()), cb=agent("b",zero());
  check(separation(ca,[ca,cb],c).x<0,"coincident a left");
  check(separation(cb,[ca,cb],c).x>0,"coincident b right");
  const pair=world([cb,ca],[{id:"pot",p:{x:20,y:8},radius:3}]);
  const reversed={...pair,agents:pair.agents.slice().reverse(),
    fixtures:pair.fixtures.slice().reverse()};
  check(JSON.stringify(step(pair))===JSON.stringify(step(reversed)),"order invariant");
  const pot={id:"pot",p:zero(),radius:3};
  const hit=moveDisk({x:-20,y:0},{x:100,y:0},0.5,2,[pot]);
  check(hit.blocked==="FIXTURE" && hit.p.x < -5,"segment cannot cross disk");
  check(length(hit.v)===0,"collision owns stop");
  const tangent=moveDisk({x:-20,y:5},{x:100,y:0},0.5,2,[pot]);
  check(tangent.blocked===null,"tangent allowed");
  const overlap=moveDisk(zero(),{x:1,y:0},0.1,2,[pot]);
  check(overlap.blocked==="SPAWN_OVERLAP","overlap reported");
  const outside=moveDisk({x:-5,y:0},{x:-10,y:0},0.1,2,[pot]);
  check(outside.blocked===null && outside.p.x < -5,"boundary outward allowed");
  const inside=moveDisk({x:-5,y:0},{x:10,y:0},0.1,2,[pot]);
  check(inside.blocked==="FIXTURE","boundary inward stopped");
  let garden=world([agent("a",{x:-60,y:-5}),agent("b",{x:-65,y:8})],
    [{id:"pot",p:{x:0,y:0},radius:8},{id:"lamp",p:{x:25,y:14},radius:4}]);
  for (let i=0;i<600;i++) {
    garden=step(garden);
    for (const sprite of garden.agents) {
      check(length(sprite.v)<=c.maxSpeed+1e-8,"garden speed");
      for (const o of garden.fixtures)
        check(length(sub(sprite.p,o.p))>=sprite.radius+o.radius-1e-7,"static disk outside");
    }
  }
  const before=JSON.stringify(pair);
  rejects(()=>step({...pair,agents:[ca,{...cb,id:"a"}]}),"duplicate id");
  rejects(()=>step({...pair,agents:[{...ca,p:{x:NaN,y:0}}]}),"NaN");
  rejects(()=>step(pair,{...c,inner:30,outer:20}),"inverted band");
  rejects(()=>step(pair,{...c,dt:1}),"large dt");
  rejects(()=>step({...pair,flower:undefined}),"explicit flower/null");
  check(JSON.stringify(pair)===before,"rejection leaves input intact");
  return {
    first:{tick:first.tick,x:first.agents[0].p.x,vx:first.agents[0].v.x},
    arriveDistance:Number(length(sub(w.agents[0].p,w.flower.p)).toFixed(6)),
    crossingStopX:Number(hit.p.x.toFixed(6)),
    collision:hit.blocked,checks
  };
}
console.log(JSON.stringify(runTests(),null,2));
```

## 10. Đọc kết quả: điều gì đã được chứng minh và điều gì chưa?

Với chương trình nguyên vẹn, kết quả số học là:

```json
{
  "first": {
    "tick": 1,
    "x": 0.025,
    "vx": 1.5
  },
  "arriveDistance": 0.96022,
  "crossingStopX": -5.000001,
  "collision": "FIXTURE",
  "checks": 6331
}
```

Các giá trị được làm tròn ở phần tổng kết; so sánh trong assertion dùng dung sai riêng. Khoảng cách arrive nhỏ hơn 1.01 sau 900 tick không có nghĩa sprite đứng chính xác tại tâm. Nó ở trong vùng dừng đã thiết kế, không cần tiếp tục sửa sai số về 0.

### Ma trận kiểm tra trong chương trình

| Nhóm | Điều kiện được kiểm tra | Không được suy ra |
|---|---|---|
| Tick đầu | Gia tốc, vận tốc và dịch chuyển đúng đơn vị | Cảm giác chuyển hướng đã đẹp |
| Arrive không chậu | Tốc độ/gia tốc hữu hạn và kết thúc trong bao dừng mẫu | Mọi cấu hình đều hội tụ |
| Pause | Không tiến tick mô phỏng, không đổi pose hay vận tốc | Animation/UI tự động pause |
| Mất thế hệ hoa | Không bám nhầm instance; có hãm | Tất cả registry của engine đều an toàn |
| Biên vành | Chuyển state đúng dấu so sánh | Luôn nằm trong vành bất kể khởi tạo |
| Tâm trùng | Vector dự phòng hữu hạn và xác định | Hai sprite không bao giờ chồng nhau |
| Đảo thứ tự | Cùng snapshot cho cùng output đã sort | Determinism tuyệt đối giữa mọi máy |
| Đoạn dài qua đĩa | Không bỏ qua chậu chỉ vì endpoint ở ngoài | Collider mọi hình dạng đã hoàn chỉnh |
| Nhóm có chậu | Không lọt sâu vào đĩa tĩnh trong ca mẫu | Luôn tìm được đường tới hoa |
| Input sai | Có từ chối, frame gốc không đổi | Dữ liệu từ mọi nguồn đã được chuẩn hóa tự động |

Số 6,331 gồm các assertion lặp qua nhiều tick, không phải 6,331 kịch bản độc lập. Một bộ kiểm thử tốt cần cả bất biến dài hạn lẫn các ca được chọn để chạm đúng ranh giới.

Khi chạy thêm phép đảo thứ tự ở cả 600 tick của scene nhóm, hai lượt vẫn cho cùng output. Trong đúng ca đó, không có tick sprite bị chậu cản, không có tick hai sprite chồng nhau, nhưng khoảng cách cuối tới hoa vẫn xấp xỉ 4.285705 và 4.285714 px. Goal và separation có thể cân bằng trước khi vào vùng dừng: đây là lý do phải đo tiến triển riêng, không dùng “không xuyên chậu” làm điều kiện hoàn tất. Những số này là kết quả mô hình đã kiểm tra, không phải bảo đảm cho scene khác.

### Một quan sát hữu ích về quỹ đạo vòng

Nếu khởi tạo một sprite ở `(40,0)`, mode `band`, hoa ở `(0,0)`, không có sprite/chậu khác, dùng `BASE` và chạy 1,200 tick, phép tính mẫu cho khoảng cách xấp xỉ 22.365643 px, tốc độ xấp xỉ 8.000036 px/giây, state hướng kính vẫn là `in`. State đó không tự động là lỗi: nó còn tạo một thành phần hướng kính nhỏ để bù quán tính khi quay.

Đây là một quan sát của mô hình ở đúng dữ kiện đã nêu, không phải bán kính quỹ đạo lý thuyết hay hứa hẹn engine sẽ vẽ giống hệt. Thử `orbitSpeed = 0` để tách hành vi giữ vành khỏi chuyển động tiếp tuyến trước khi chỉnh cảm giác bay.

## 11. Nối mô hình vào engine mà không có hai người cùng lái

### Vòng tick và pose vẽ

Mô hình nhận `BASE.dt` cố định. Nếu game dùng vòng lặp tự viết:

1. Tích lũy thời gian đã trôi.
2. Chạy các bước cố định cần thiết trong một ngân sách đã quy định.
3. Giữ hai state simulation liên tiếp.
4. Vẽ pose nội suy giữa chúng.
5. Không dùng pose đã nội suy làm đầu vào tick kế tiếp.

Một khung hình chậm không nên biến thành một bước `dt = 0.8` giây ném vào mô hình. Mã cố ý từ chối `dt > 0.05`. Nếu game giới hạn số bước bắt kịp, cần ghi nhận thời gian backlog hoặc chính sách bỏ thời gian; không che đi tác động tới gameplay. Physics tick và frame vẽ là hai nhịp khác nhau trong [tài liệu nội suy physics của Godot](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html).

Ví dụ không kèm scheduler thời gian thực. Các vòng `for` trong test chạy đúng số tick đã biết, không đo đồng hồ tường hay FPS.

### Nếu dùng CharacterBody2D của Godot

Ở một integration thực tế:

- Giữ dữ liệu steering ở cùng hệ tọa độ với body.
- Giao vận tốc mong muốn/đã xử lý tới một chủ thể di chuyển duy nhất.
- Để API chuyển động body xử lý tương tác với collider của engine.
- Đọc vận tốc hoặc dịch chuyển đã thực hiện trở lại nếu luật điều khiển cần phản hồi.
- Không vừa gọi motor đĩa của bài vừa để collider engine cản cùng một lần di chuyển mà chưa xác định rõ ai là nguồn kết quả cuối.

[CharacterBody2D](https://docs.godotengine.org/en/stable/classes/class_characterbody2d.html) có các API chuyển động và trạng thái va chạm. Chọn API theo kiểu game; ví dụ này không phải một adapter đã chạy thử trong Godot. Đặc biệt, không chép một vector “dịch chuyển một tick” vào thuộc tính đang mang đơn vị vận tốc.

[Vector2](https://docs.godotengine.org/en/stable/classes/class_vector2.html) cung cấp các phép vector tương ứng, nhưng cần đọc quy tắc của hàm chuẩn hóa, giới hạn độ dài và sai số của phiên bản dự án. Sự khác biệt độ chính xác so với JavaScript là một lý do không tuyên bố kết quả bit-for-bit giống nhau.

### Nếu có NavigationAgent

Một hệ thống đường đi có thể trả waypoint kế tiếp; steering hướng tới waypoint thay vì hướng thẳng tới hoa cuối cùng. Tầng tìm đường cần kiểm tra đích không tới được, endpoint và lúc nào phải lập lại đường đi.

Theo [hướng dẫn NavigationAgents](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationagents.html), việc di chuyển parent vẫn do mã của game đảm nhận. Không được nghĩ rằng gán đích cho helper node đồng nghĩa body đã tự chạy tới đó.

Không để hai lớp local avoidance chồng lên nhau tùy tiện. Nếu một backend trả vận tốc đã điều chỉnh để tránh nhóm, hãy xác định:

- Đầu vào backend là vận tốc nào?
- Kết quả nào được giao cho motor?
- Collider vẫn kiểm tra điều gì?
- Khoảng cách mong muốn và việc hoàn tất waypoint do ai quyết định?

Cộng thêm một lần separation sau backend có thể phá ý nghĩa kết quả backend vừa tính. “Có cả hai chắc tốt hơn” không phải hợp đồng kỹ thuật.

### Nếu dùng MoveTowards hoặc tween

[Unity Vector3.MoveTowards](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/vector3/movetowards) nhận giới hạn bước khoảng cách ở mỗi lần gọi. Nó là ví dụ hữu ích để thấy sự khác nhau giữa giới hạn **bước vị trí** và giới hạn **độ lớn vận tốc/gia tốc**. Đổi một phép vector sang MoveTowards không tự giữ toàn bộ quán tính của mô hình này.

Tween cũng không nên tự ghi transform body trong khi controller đang di chuyển cùng body. Một cách tách về kiến trúc game là tween phần hình ảnh con, hoặc chuyển quyền sở hữu body ở một ranh giới state rõ ràng. Không có integration Unity hay tween cụ thể nào được kiểm thử trong bài.

## 12. Chỉnh thông số và chi phí theo giả thuyết

### Thứ tự chỉnh dễ chẩn đoán

1. **Chỉ một sprite, không chậu:** kiểm tra hệ trục và tốc độ theo thời gian.
2. **So sánh seek với arrive:** dùng cùng điểm xuất phát để thấy vùng giảm tốc.
3. **Đặt vận tốc khởi tạo lệch hướng:** quan sát tác dụng của `response` và `maxAccel`.
4. **Band không quay:** đặt `orbitSpeed = 0`, kiểm tra biên và hysteresis.
5. **Band có tiếp tuyến:** tăng từ 0 tới 8, quan sát sai số hướng kính.
6. **Thêm chậu đơn:** phân biệt mũi tên thiên lệch với motor cản.
7. **Thêm sprite thứ hai:** kiểm tra thứ tự snapshot và lực tách nhóm.
8. **Cuối cùng mới tăng số lượng:** đo chi phí, không phỏng đoán từ cảm giác mượt.

Giữ một ảnh chụp config hoặc ID phiên bản của nó cùng trace. Nếu một clip ghi màn hình tốt hơn sau khi thay ba biến, bạn chưa biết biến nào tạo cải thiện.

### Một bảng giả thuyết có thể bác bỏ

| Hiện tượng | Giả thuyết thử trước | Thay đổi độc lập | Kết quả cần ghi |
|---|---|---|---|
| Arrive vượt qua hoa nhiều lần | Hãm quá muộn so với quán tính | Tăng `slowRadius`, giữ biến khác | Số lần đổi dấu hướng kính, thời gian vào bao dừng |
| Bay vòng quá rộng | Trễ đổi hướng lớn so với tốc độ tiếp tuyến | Giảm `orbitSpeed` | Bao khoảng cách trong cửa sổ quan sát đã cố định |
| Dồn nhóm | Separation yếu hoặc bị cap che | Tăng vừa `separationWeight` | Khoảng cách tối thiểu, mức rung, tiến triển tới hoa |
| Đứng trước chậu | Local bias và goal cân bằng, hoặc lối không có | Xem debug trước khi đổi hệ số | `goal`, `wanted`, lý do motor và trạng thái đường đi |
| Lúc mượt lúc giật | Vẽ pose tick trực tiếp hoặc backlog | Bật debug tick/frame riêng | Số tick mỗi frame, pose trước/sau nội suy |
| Tốn CPU | Quét toàn bộ hàng xóm/chậu | Thêm broad phase sau khi đo | Chi phí truy vấn và tổng chi phí, không chỉ số phép toán |

Các đại lượng “thời gian vào bao dừng”, “bao khoảng cách” cần được định nghĩa trước. Ví dụ phải ở trong bán kính 1.1 px liên tục 120 tick mới coi arrive ổn định. Một lần đi ngang qua vùng đó không phải hoàn tất.

### Độ phức tạp của ví dụ

Với \(N\) sprite và \(M\) chậu:

- Separation quét cặp: \(O(N^2)\).
- Thiên lệch chậu và motor: \(O(NM)\).
- Sắp ID: \(O(N\log N+M\log M)\).
- Tạo output/debug: có cấp phát theo số đối tượng và tick.

Đây là mô hình dễ đọc, chưa tối ưu cấp phát. Muốn mở rộng, có thể dùng spatial grid hoặc truy vấn của engine để giới hạn ứng viên. Nhưng phải chứng minh không bỏ mất hàng xóm cần thiết ở biên ô, và giữ một thứ tự cộng xác định nếu test phụ thuộc vào nó.

Giảm tần suất steering là một thay đổi hành vi, không chỉ tối ưu CPU. Nếu chỉ tính `wanted` mỗi bốn tick nhưng motor vẫn chạy mỗi tick, cần xác định độ cũ được phép của hoa, thời gian phản ứng khi mất mốc và lúc nào phải ép cập nhật ngay. Không giảm tần suất motor hoặc bỏ tick vật lý theo cùng một công tắc mà không kiểm tra lại ràng buộc.

Các vòng test hiện tại không đo hiệu năng thực. Muốn báo số ms, cần ghi runtime/engine, máy, build, scene, warm-up, cách lấy mẫu và phân vị frame. Không đổi số assertion thành “hỗ trợ hàng nghìn NPC”.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa cụ thể |
|---|---|---|
| FPS cao thì bay nhanh | Dùng khoảng cách mỗi frame | Chuyển sang vận tốc nhân thời gian ở tick cố định; so vị trí sau cùng số giây mô phỏng |
| Bay chéo vượt tốc độ | Clamp từng trục | Dùng giới hạn độ dài vector thay clamp từng trục; assert sau trộn và sau tích phân |
| Sát hoa vẫn bay hết tốc | Dùng seek thay arrive | Dùng arrive với vùng dừng/giảm tốc; đối chiếu tốc độ muốn tại 1, 12.5 và 24 px |
| Vượt đích rồi rung | Vùng giảm tốc nhỏ, đáp ứng chậm | Tách ca không chậu, điều chỉnh một thông số mỗi lượt |
| Hai tâm trùng tạo NaN | Chuẩn hóa vector 0 | Dùng nhánh dự phòng hữu hạn, test tại đúng tâm |
| Hai sprite trùng chưa tách ở tick đầu | Acceleration cap che khác biệt wanted | So sánh goal, wanted, accel; không nhầm separation với collider |
| Vành đổi hướng liên tục | Một ngưỡng hoặc state không được lưu | Lưu band trong state và dùng các biên trong/ngoài cùng trung điểm; log state trước/sau để kiểm tra |
| Quỹ đạo vòng không đúng bán kính 22 | Quán tính và bước tích phân | Đo bao khoảng cách; không gọi đó là khớp bán kính cứng |
| Xuyên chậu ở bước dài | Chỉ kiểm endpoint | Kiểm cả đoạn với đĩa mở rộng và cắt tại tiếp xúc đầu; thêm ca hai endpoint ngoài nhưng đoạn qua tâm chậu |
| Đứng trước chậu dù còn đường vòng | Cực tiểu cục bộ | Xem tầng tìm đường, không tăng vô hạn avoidance weight |
| Không rời chậu lúc spawn | Spawn overlap, không có depenetration | Khi nhận `SPAWN_OVERLAP`, chọn lại spawn đã kiểm tra; không chỉ kéo sprite hình ảnh ra ngoài |
| Bám hoa vừa được tái tạo nhầm | Chỉ so ID, không so thế hệ | So cả target ID và thế hệ; khi lệch trả `NO_FLOWER` rồi hãm, để luật hành vi chọn mốc mới |
| Đảo thứ tự mảng thì đổi quỹ đạo | Update in-place hoặc tổng không ổn định | Tính trên snapshot cũ và sort ID trước tổng |
| Giảm tốc độ cấu hình làm crash | State cũ vượt trần mới | Migrate state tại tick hoặc hoãn config; không bỏ validation |
| Mở menu rồi sprite vọt đi | Tích lũy thời gian pause không có policy | Tách đồng hồ simulation, animation và UI |
| Debug mũi tên đúng nhưng sprite không đi | Motor cản hoặc ownership tranh nhau | Giữ một nơi ghi body transform, dùng chuyển động motor chấp nhận cho state; log writer cuối và lý do bị cản |

Không cần thử mọi sửa chữa trong bảng cùng lúc. Chọn một ca nhỏ nhất còn tái hiện được lỗi, ghi giả thuyết, sửa một lớp và chạy lại cả ca biên có liên quan.

## 14. Bài thực hành

Các bài dưới đây **độc lập**, không lấy state cuối của bài trước làm state đầu của bài sau. Dùng công thức và hàm ở mục 9, không phải một physics engine khác. Khi đề không đổi trường khác, tạo sprite bằng `agent`: vận tốc 0, bán kính 2, band hold, hand 1, target flower thế hệ 1; frame từ `world` có tick 0 và paused false.

### Bài 1 — Tính một tick arrive có đơn vị

Đặt hoa tại `(12.5,0)`, sprite tại `(0,0)`, vận tốc ban đầu `(0,0)`. Không có sprite/chậu khác. Dùng toàn bộ `BASE`.

Hãy trả:

1. Tốc độ arrive mong muốn.
2. Gia tốc trước và sau giới hạn.
3. Vận tốc sau tick đầu.
4. Vị trí sau tick đầu.
5. Vì sao kết quả không phải 18 px đã đi được?

Đầu ra là một bảng với đơn vị cho từng hàng.

### Bài 2 — Biên và lịch sử của vành

Trong từng hàng độc lập, hoa hợp lệ tại gốc, sprite ở mode `band` trên trục \(+x\), `orbitSpeed = 0`, các thông số khác theo `BASE`.

| Khoảng cách | State trước |
|---:|---|
| 17 | `hold` |
| 20 | `out` |
| 22 | `out` |
| 24 | `in` |
| 26 | `hold` |
| 27 | `hold` |

Trả state sau và vector vận tốc muốn. Sau đó giải thích tại sao hai hàng cùng khoảng cách 20 nhưng state trước `out` và `in` có thể khác nhau.

### Bài 3 — Trùng tâm, tách nhóm và cap gia tốc

Hai sprite ID `a` và `b` đều ở `(0,0)`, vận tốc 0, mode arrive, bán kính 2, `hand = 1`. Hoa hợp lệ tại `(60,0)`, không chậu; dùng `BASE`.

Tính:

- Vector separation của từng sprite.
- Vector wanted sau trọng số và giới hạn.
- Vận tốc/vị trí của mỗi sprite sau tick đầu.
- Liệu hai sprite đã chắc chắn tách nhau sau một tick chưa?

Chỉ ra ít nhất một lý do không thể dùng separation thay cho chống chồng collider.

### Bài 4 — Chống bỏ qua chậu giữa đoạn

Gọi trực tiếp `moveDisk`, không gọi `step`:

- Bắt đầu `(-20,0)`.
- Vận tốc `(100,0)` px/giây.
- `dt = 0.5` giây.
- Bán kính sprite 2.
- Một chậu tâm `(0,0)`, bán kính 3.

Tính endpoint chưa cản, thời điểm tiếp xúc theo tham số \(t\), vị trí trước margin và vị trí sau margin. Nêu kết quả `blocked` và vận tốc trả về.

Làm thêm ca độc lập có điểm bắt đầu `(-20,5)` và giữ mọi dữ kiện khác. Vì sao hai ca endpoint đều có thể ở ngoài chậu nhưng kết quả motor khác?

### Bài 5 — Hoa sai thế hệ, pause và config đổi

Tạo frame tick 40, `paused = false`; một sprite ID `a` tại `(0,0)`, vận tốc `(12,0)`, mode arrive, target `flower` gen 1. Hoa trong frame có cùng ID nhưng gen 2, vị trí `(60,0)`. Không chậu/sprite khác; dùng `BASE`.

Trả reason, tick tiếp theo, vận tốc x và vị trí x. Với một bản sao **frame gốc** có `paused = true`, trả bốn thông tin tương tự. Cuối cùng, dùng frame gốc và config mới `maxSpeed = 9`; hàm phải clamp hay từ chối theo hợp đồng hiện tại?

### Bài 6 — Thí nghiệm phân biệt ba tầng lỗi

Dùng scene nhóm trong `runTests`: hai sprite `a` ở `(-60,-5)` và `b` ở `(-65,8)`, cả hai arrive về hoa `(60,0)`; hai chậu `pot` tại `(0,0)` bán kính 8 và `lamp` tại `(25,14)` bán kính 4. Chạy 600 tick với `BASE`.

Nộp một hàm kiểm tra hoặc pseudocode có:

1. So sánh output khi đảo thứ tự sprite **và** chậu trước mỗi tick.
2. Kiểm tra giới hạn tốc độ và khoảng cách với mọi đĩa tĩnh.
3. Ghi số tick bị cản và khoảng cách tới hoa cuối lượt.
4. Một kiểm tra riêng phát hiện hai sprite chồng nhau, không nhầm với assertion đĩa tĩnh.
5. Kết luận nếu tất cả assertion đĩa tĩnh đạt nhưng một sprite chưa tới hoa.
6. Một giới hạn của kết quả khi đưa sang engine.

Không yêu cầu và không được bịa số ms, FPS, tỷ lệ hoàn tất ngoài dữ liệu thật vừa chạy. Một sprite không tới được hoa không tự động là lỗi của phép giao đoạn–đĩa.

## 15. Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án và lập luận sau khi tự làm</summary>

### Đáp án 1

\(s=36(12.5-1)/(24-1)=18\) px/giây. Hướng là `(1,0)` nên desired bằng `(18,0)`.

Gia tốc trước giới hạn bằng `(18/0.2,0) = (90,0)` px/giây²; đúng bằng trần nên không thay đổi. Sau một tick, vận tốc là `(1.5,0)` px/giây; vị trí là `(0.025,0)` px. Số 18 là tốc độ **muốn**, không phải dịch chuyển, và vận tốc đang có vẫn phải tăng theo thời gian.

### Đáp án 2

| \(d\) | State trước | State sau | Vận tốc muốn `(x,y)` px/giây |
|---:|---|---|---:|
| 17 | `hold` | `out` | `(7.5,0)` |
| 20 | `out` | `out` | `(3,0)` |
| 22 | `out` | `hold` | `(0,0)` |
| 24 | `in` | `in` | `(-3,0)` |
| 26 | `hold` | `hold` | `(0,0)` |
| 27 | `hold` | `in` | `(-7.5,0)` |

Hàng `d=20, in` chuyển sang `hold` vì đã qua trung điểm theo hướng vào; wanted bằng 0 khi orbitSpeed bằng 0. Hàng `d=20, out` vẫn giữ `out` đến trung điểm. State lưu lịch sử hướng kính chính là nguồn khác biệt.

Đây là desired, không phải vận tốc sau tích phân. Nếu sprite đã có vận tốc, một hàng desired 0 vẫn cần phanh.

### Đáp án 3

Tại khoảng cách 0, strength bằng 36. ID phá đối xứng cho:

- `sep_a = (-36,0)`.
- `sep_b = (36,0)`.

Cả hai có goal `(36,0)`. Sau trọng số 0.5:

- `wanted_a = (18,0)`.
- `wanted_b = limit((54,0),36) = (36,0)`.

Gia tốc trước giới hạn lần lượt là 90 và 180 px/giây²; sau giới hạn cả hai đều 90. Do đó cả hai có vận tốc `(1.5,0)`, vị trí `(0.025,0)` sau tick đầu. Chúng **chưa tách nhau** ở thời điểm đó.

Tách nhóm chỉ đề xuất hướng/vận tốc. Ví dụ không có motor xử lý va chạm sprite–sprite; gia tốc, ảnh hưởng goal và cấu hình nhóm có thể trì hoãn hoặc triệt tiêu việc tách. Không được đổi kết quả test thành “sprite không bao giờ chồng”.

### Đáp án 4

Đoạn yêu cầu dài 50 px nên endpoint thô là `(30,0)`. Bán kính mở rộng \(R=5\). Điểm chạm đầu ở `(-5,0)`, tương ứng \(t=15/50=0.3\).

Motor lùi margin vật lý \(10^{-6}\) px dọc đoạn, nên kết quả x xấp xỉ `-5.000001`, y bằng 0. Kết quả là `FIXTURE`, vận tốc trả về `(0,0)`.

Ca y bằng 5 chỉ tiếp tuyến đĩa mở rộng. Theo hợp đồng của motor, tiếp tuyến không vào phần trong được phép đi qua: endpoint là `(30,5)` và `blocked = null`. Endpoint test bỏ sót sự khác nhau ở giữa đoạn; kiểm tra đoạn mới nắm được ca xuyên tâm.

### Đáp án 5

Hoa sai thế hệ dẫn tới goal 0 và reason `NO_FLOWER`. Không cộng separation hoặc bias trong nhánh này. Gia tốc bằng `(0-12)/0.2 = -60` px/giây², trong giới hạn. Sau một tick:

- Tick 41.
- \(v_x=12-60/60=11\) px/giây.
- \(p_x=11/60\approx0.1833333333\) px.

Với frame gốc bị pause: reason `PAUSED`, tick vẫn 40, vận tốc x vẫn 12, vị trí x vẫn 0. Pause đóng băng state theo chính sách, không xóa vận tốc.

Config maxSpeed 9 làm vận tốc đầu vào 12 vượt trần. Validation từ chối, không tự clamp và không sửa frame gốc. Muốn hot reload như vậy, cần migrate state có chủ đích trước khi nhận config mới.

### Đáp án 6

Một cấu trúc kiểm tra đúng có thể dùng hai bản sao cùng scene:

1. Trước mỗi tick, đảo mảng agents/fixtures của bản thứ hai.
2. Gọi `step` cho cả hai với cùng config.
3. So sánh state/debug đã sort hoặc cấu trúc JSON theo hợp đồng output.
4. Với từng sprite, kiểm tra tốc độ không vượt 36 cộng dung sai.
5. Với từng cặp sprite–chậu, kiểm tra khoảng cách ít nhất tổng bán kính trừ dung sai.
6. Với từng cặp sprite–sprite, tính một cờ riêng nếu khoảng cách nhỏ hơn tổng bán kính. Cờ này chỉ quan sát; không khẳng định motor đĩa tĩnh có trách nhiệm giải quyết.
7. Đếm debug `blocked !== null`, ghi khoảng cách tới hoa sau 600 tick; không yêu cầu một tổng số bị cản định sẵn để làm assertion pass bằng may rủi.

Nếu đĩa tĩnh không bị xuyên nhưng chưa tới hoa, có thể steering mắc cực tiểu cục bộ, đường đi bị chặn, hoặc thời lượng quan sát chưa đủ. Kiểm tra waypoint/đích tới được và tiến triển; không kết luận motor sai chỉ vì nó đang cản một vector không hợp lệ.

Khi sang engine, collider, solver, tick, sai số và cách cấp chuyển động có thể khác. Cần chạy lại scene tích hợp và kiểm tra hình ảnh; test Node không thay thế bước đó.

</details>

## 16. Câu hỏi tự kiểm tra

Trước khi mở phần đối chiếu, trả lời bằng lời của bạn:

1. Vì sao `target - position` không thể được cộng thẳng như vận tốc mỗi frame?
2. Tại đúng `fleeRange`, desired có bằng 0 không? State vận tốc có buộc bằng 0 không?
3. Vì sao band cần lưu state nhưng một khoảng cách hiện tại không đủ?
4. Trong ví dụ, “separation” và “không xuyên chậu” được kiểm thử khác nhau thế nào?
5. Hai sprite có wanted khác nhau nhưng bước đầu giống nhau có mâu thuẫn không?
6. Hoa tái tạo với cùng ID nhưng gen khác cần gây hành vi gì?
7. Tại sao sort mảng vẫn chưa bảo đảm kết quả giống hệt bit giữa các engine?
8. Khi sprite đứng trước chậu, những mũi tên/debug nào giúp phân biệt lỗi goal, trộn vector và motor?

<details>
<summary>Gợi ý đối chiếu tám câu hỏi</summary>

1. Đó là một sai khác vị trí, đơn vị px; vận tốc phải có px/giây và bước tích phân theo thời gian. Dùng mỗi frame còn làm tốc độ phụ thuộc tần suất gọi.
2. Desired bằng 0 vì điều kiện của bài là nhỏ hơn phạm vi. Vận tốc đang có vẫn hãm theo response/gia tốc, không dừng ngay.
3. State biểu diễn hướng điều chỉnh trước đó. Trong vành, một sprite đang ra có thể tiếp tục tới trung điểm; một sprite đang vào có thể đã đủ gần.
4. Separation là một đóng góp mềm vào wanted. Motor đĩa tĩnh xét cả đoạn chuyển động và có quyền cắt đoạn, nhưng không xử lý các sprite như đĩa động.
5. Không. Sau phép chia response và cap gia tốc, hai gia tốc có thể bằng nhau dù wanted khác. Cần xem từng tầng.
6. Trả `NO_FLOWER` rồi hãm theo policy hiện tại; không tự nhận instance mới làm cùng mục tiêu. Luật hành vi có thể chọn lại sau đó.
7. Sort chỉ cố định thứ tự của dữ liệu và phép cộng trong cùng runtime; số thực, hàm toán và physics backend vẫn có thể khác.
8. Vẽ goal, separation, bias, wanted và vận tốc thực; log `reason`, `biasFixture`, `blocked` và dịch chuyển được chấp nhận. Goal sai hướng khác với wanted bị triệt tiêu hoặc motor cản đúng.

</details>

## 17. Checklist nghiệm thu

- [ ] Mọi vector cộng/trừ trong steering có cùng hệ tọa độ và đúng đơn vị.
- [ ] Có một nơi duy nhất sở hữu cập nhật vị trí body.
- [ ] Đã thử seek và arrive riêng trên cùng scene không chậu.
- [ ] Biên dừng/giảm tốc, flee và vành có dấu so sánh rõ ràng.
- [ ] Vector rỗng, tâm trùng và mốc sai thế hệ không tạo NaN.
- [ ] Tất cả sprite đọc cùng snapshot cũ, không cập nhật dây chuyền.
- [ ] Pause và mất mốc có chính sách rõ cho cả tick lẫn vận tốc.
- [ ] Không gọi tách nhóm là bảo đảm không chồng collider.
- [ ] Ca đoạn dài xuyên qua chậu được kiểm tra, không chỉ endpoint.
- [ ] Spawn overlap trả một lý do có thể xử lý, không bị che bằng phần hình ảnh.
- [ ] Debug phân biệt desired, chuyển động yêu cầu và chuyển động thực hiện.
- [ ] Các giới hạn engine, đường đi, số thực và test hình ảnh được ghi riêng khỏi kết quả mô hình.

Một nguyên mẫu đạt checklist này vẫn cần người thiết kế nhìn chuyển động, thử độ đọc được và kiểm tra máy đích. Tính đúng của công thức là điều kiện cần, không phải toàn bộ chất lượng trải nghiệm.

## 18. Tài liệu tham khảo

Các liên kết sau được đối chiếu khi soạn bài. Chọn phiên bản khớp dự án; đường `stable` và tài liệu trực tuyến có thể thay đổi. Số liệu vườn hoa, chính sách state và chương trình trong bài không phải benchmark hay mã sao chép từ các nguồn.

1. [Craig Reynolds — Steering Behaviors For Autonomous Characters](https://www.red3d.com/cwr/steer/): nguồn gốc cách phân lớp mục đích, steering và locomotion; ví dụ hành vi chuyển động trong animation/game.
2. [Godot — Vector2](https://docs.godotengine.org/en/stable/classes/class_vector2.html): tra phép toán vector, chuẩn hóa, giới hạn độ dài và biểu diễn số.
3. [Godot — CharacterBody2D](https://docs.godotengine.org/en/stable/classes/class_characterbody2d.html): đối chiếu hợp đồng chuyển động và phản hồi collider ở tầng motor engine.
4. [Godot — Using NavigationAgents](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationagents.html): tách path following, avoidance và mã thực sự di chuyển parent.
5. [Godot — Physics interpolation introduction](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html): phân biệt physics tick với frame vẽ, nền tảng để không lấy FPS làm đồng hồ hành vi.
6. [Unity — Vector3.MoveTowards](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/vector3/movetowards): tham khảo khác biệt giữa bước khoảng cách và mô hình vận tốc/gia tốc.
