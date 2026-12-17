# Chuẩn hóa hướng di chuyển và xử lý vùng chết tay cầm

> **Trọng tâm bài học:** biến đầu vào bàn phím và cần analog thành ý định có hướng, biên độ và miền giá trị rõ ràng. **Nguyên tắc cốt lõi:** giới hạn tốc độ chéo nhưng giữ được mức nghiêng analog; chỉ một tầng sở hữu vùng chết và mô phỏng áp dụng tốc độ cùng thời gian đúng một lần.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt lấy hướng đơn vị với giới hạn độ dài, và chọn đúng phép cho bàn phím hoặc cần analog.
- Tính vùng chết tròn có ánh xạ lại biên độ, giải thích vai trò của ngưỡng trong và ngưỡng bão hòa ngoài.
- Giữ được điều khiển chậm khi nghiêng nhẹ, đồng thời tránh tăng tốc ở đường chéo.
- Đặt thứ tự xử lý trục, vùng chết, đường đáp ứng, chọn thiết bị và chuyển sang vận tốc.
- Kiểm chứng các ca tâm, biên, chéo, ngắt kết nối, mất tiêu điểm và cấu hình sai bằng một chương trình chạy được.

Một nhân vật không nên chạy nhanh hơn chỉ vì người chơi bấm hai phím thay vì một. Một cần analog cũng không nên biến thành công tắc chạy tối đa ngay khi lệch khỏi tâm. Hai yêu cầu này trông giống nhau vì đều xử lý vector, nhưng cần những phép biến đổi khác nhau.

Bài học xây dựng một đường xử lý đầu vào hai chiều cho nguyên mẫu game nhìn từ trên xuống. Đích đến là một **vector ý định di chuyển có độ dài từ 0 đến 1**, với quy ước và chính sách có thể kiểm tra. Phần tính toán không tự quyết định vật lý, va chạm, gia tốc hoặc hoạt ảnh của nhân vật.

## 1. Chốt đầu ra trước khi sửa công thức

### 1.1. Vector đầu vào không phải vận tốc

Với một game trên mặt phẳng, ta chọn hợp đồng:

- Trục X dương hướng sang phải.
- Trục Y dương hướng lên trên bản đồ.
- Độ dài vector `move` nằm trong `[0, 1]`.
- `(0, 0)` nghĩa là không yêu cầu di chuyển.
- Một vector độ dài `0,5` nghĩa là yêu cầu một nửa mức di chuyển tối đa của nguyên mẫu.
- `move` không có đơn vị mét hoặc giây. Vận tốc và bước thời gian được áp dụng ở mô phỏng.

Nếu tốc độ tối đa là `v_max = 4 m/s`, một mô hình không có gia tốc có thể dùng:

\[
\mathbf{v} = v_{max}\mathbf{move},\qquad
\mathbf{p}_{next} = \mathbf{p} + \mathbf{v}\Delta t.
\]

Ở đây `Δt` là thời gian mô phỏng được chấp nhận, tính bằng giây. Vector `(0,5; 0)` cho vận tốc `(2; 0) m/s`. Không nhân thêm tốc độ hoặc `Δt` ở bước đọc thiết bị rồi lại nhân lần nữa trong mô phỏng.

Đối với nhân vật có gia tốc, `move` có thể tạo vận tốc mong muốn, sau đó bộ điều khiển tiến dần tới vận tốc đó. Việc cần ở tâm làm **ý định** về 0 không có nghĩa một vật đang trượt phải dừng tức thì. Tách hai lớp giúp phân biệt trôi cần với quán tính do luật chuyển động.

### 1.2. Vì sao bàn phím chạy chéo nhanh hơn?

Một cách tổng hợp bốn phím là:

\[
x = right-left,\qquad y = up-down.
\]

Mỗi phím có giá trị 0 hoặc 1. Bấm phải tạo `(1, 0)`, độ dài bằng 1; bấm phải và lên tạo `(1, 1)`, độ dài bằng `√2`, xấp xỉ `1,4142`.

Nếu nhân thẳng với tốc độ 4 m/s, đường chéo có tốc độ khoảng 5,657 m/s. Vấn đề không nằm ở `delta time`, mà ở miền giá trị vector trước khi chuyển thành vận tốc.

Cách sửa thích hợp cho vector bàn phím hai trục này là giới hạn độ dài tối đa 1:

\[
limit(\mathbf{x}) =
\begin{cases}
\mathbf{x}, & \|\mathbf{x}\|\leq 1,\\
\mathbf{x}/\|\mathbf{x}\|, & \|\mathbf{x}\|>1.
\end{cases}
\]

`(1, 1)` trở thành khoảng `(0,7071; 0,7071)`. Tổng hai thành phần vẫn lớn hơn 1, nhưng **độ dài Euclid** bằng 1. Không yêu cầu `|x| + |y| = 1`, vì đó là một hình học khác.

### 1.3. Chuẩn hóa mọi vector sẽ phá điều khiển analog

Chuẩn hóa lấy `x / length` cho mọi đầu vào khác 0. Do đó `(0,1; 0)` cũng trở thành `(1; 0)`. Người chơi chỉ nghiêng cần nhẹ nhưng nhân vật đã chạy tối đa.

| Đầu vào | Lấy hướng đơn vị | Giới hạn độ dài 1 | Ý nghĩa khi điều khiển analog |
| :--- | :--- | :--- | :--- |
| `(0, 0)` | Phải xử lý riêng | `(0, 0)` | Không di chuyển |
| `(0,3; 0,4)` | `(0,6; 0,8)` | `(0,3; 0,4)` | Giữ độ nghiêng một nửa |
| `(1; 1)` | Khoảng `(0,7071; 0,7071)` | Khoảng `(0,7071; 0,7071)` | Không vượt tốc độ chéo |

**Lấy hướng** và **giữ mức độ yêu cầu** là hai thao tác độc lập. Trong phần xử lý cần, ta sẽ tạm lấy hướng để tính đầu ra, nhưng nhân lại với biên độ đã ánh xạ. Không bỏ mất biên độ đó ở dòng cuối.

## 2. Vùng chết là một phép ánh xạ có hình học

### 2.1. Tâm thiết bị không nhất thiết là số 0 chính xác

Khi người chơi thả tay, cảm biến có thể báo các giá trị nhỏ quanh tâm. Ví dụ `(0,03; -0,02)` không chứng minh người chơi đang muốn đi chéo. Nếu dùng trực tiếp, camera hoặc nhân vật có thể dịch chuyển chậm dù không ai chạm cần.

Vùng chết trong là khu vực đầu vào được chủ động coi là trung tính. Nó không sửa được cảm biến vật lý và không chứng minh mọi giá trị ngoài ngưỡng đều là ý định thật. Ngưỡng quá nhỏ để lọt trôi; ngưỡng quá lớn làm mất vùng điều khiển tinh tế.

Các giá trị `0,20` và `0,95` dưới đây là **tham số dạy học của nguyên mẫu**, không phải cấu hình tốt nhất cho mọi tay cầm. Thiết bị, API, lớp xử lý đã có và nhu cầu tiếp cận có thể đòi hỏi giá trị khác.

### 2.2. Vùng chết theo trục và vùng chết tròn không tương đương

Một cách đơn giản đặt từng thành phần về 0 khi `abs(axis) <= d`. Cách này tạo các dải dọc và ngang quanh hai trục. Nó thuận tiện khi cố ý muốn bám trục, nhưng có thể làm đổi hướng.

Ví dụ với `d = 0,20`, vector `(0,19; 0,50)` có hướng hơi lệch phải so với hướng lên. Bỏ riêng X cho ra `(0; 0,50)`: hướng bị kéo về thẳng đứng. Hiện tượng này không phải lỗi chia cho độ dài mà là kết quả của hình dạng vùng chết đã chọn.

Với điều khiển tự do trên mặt phẳng, vùng chết tròn xét bán kính:

\[
r = \sqrt{x^2+y^2}.
\]

Nếu `r <= d_inner`, đầu ra là vector 0. Nếu vượt ngưỡng, giữ hướng `x/r, y/r` và quyết định lại **độ lớn**. Mọi đầu vào có cùng bán kính được xử lý giống nhau, bất kể góc.

Không có quy tắc rằng vùng chết tròn luôn đúng cho mọi trò chơi. Menu bốn hướng, thao tác đi lưới hoặc thiết bị có gate đặc biệt có thể cần chọn trục hay lượng tử hóa hướng. Đó là chính sách khác; đừng vô tình đem chính sách menu áp vào điều khiển nhân vật tự do.

### 2.3. Cắt nhỏ về 0 rồi giữ nguyên bên ngoài gây bước nhảy

Giả sử chỉ dùng:

```text
nếu r <= 0,20: trả về 0
nếu không: trả về vector gốc
```

Khi r chuyển từ `0,2000` sang `0,2001`, biên độ đầu ra nhảy từ 0 lên khoảng `0,2001`. Với tốc độ tối đa 4 m/s, tốc độ yêu cầu gần như nhảy lên 0,8 m/s. Đây có thể là lựa chọn chủ đích, nhưng không cho một đường tăng liên tục từ nghỉ.

Để dùng phần hành trình còn lại một cách liên tục, chọn thêm ngưỡng bão hòa `d_outer`, với:

\[
0 \leq d_{inner} < d_{outer} \leq 1.
\]

Ta định nghĩa biên độ sau vùng chết:

\[
s(r) =
\begin{cases}
0, & r\leq d_{inner},\\
\dfrac{r-d_{inner}}{d_{outer}-d_{inner}},
& d_{inner}<r<d_{outer},\\
1, & r\geq d_{outer}.
\end{cases}
\]

Đầu ra:

\[
\mathbf{move}=\frac{\mathbf{x}}{r}s(r)
\quad\text{khi } r>d_{inner}.
\]

Hàm liên tục tại hai ngưỡng nhưng độ dốc thay đổi tại đó. Liên tục không đồng nghĩa đạo hàm trơn. Điều quan trọng trước tiên là xác định đúng hợp đồng và kiểm tra cảm giác thực tế.

`d_outer = 0,95` nghĩa là đạt độ lớn đầu vào 0,95 đã được xem là yêu cầu tối đa. Một số tài liệu hoặc giao diện gọi phần `1 - d_outer` là vùng chết ngoài; trong bài này `outer` luôn là **bán kính bắt đầu bão hòa**, không phải độ rộng dải ngoài.

### 2.4. Tính một vài mẫu trước khi viết mã

Với `inner = 0,20`, `outer = 0,95`, chưa thêm đường đáp ứng:

| Đầu vào theo hệ X phải, Y lên | Bán kính r | Biên độ ra s | Vector ra |
| :--- | :--- | :--- | :--- |
| `(0,08; 0,06)` | `0,10` | `0` | `(0; 0)` |
| `(0,20; 0)` | `0,20` | `0` | `(0; 0)` |
| `(0,575; 0)` | `0,575` | `0,50` | `(0,50; 0)` |
| `(0,30; 0,40)` | `0,50` | `0,40` | `(0,24; 0,32)` |
| `(0,57; 0,76)` | `0,95` | `1` | `(0,60; 0,80)` |
| `(1; 1)` | `√2` | `1` | Khoảng `(0,7071; 0,7071)` |

Mẫu `(0,30; 0,40)` đáng chú ý: hướng đơn vị là `(0,60; 0,80)` nhưng biên độ sau ánh xạ chỉ là `0,40`. Trả về riêng hướng đơn vị sẽ làm sai chính mục tiêu giữ analog.

### 2.5. Đường đáp ứng không thay thế vùng chết

Nếu muốn điều khiển chậm dễ hơn sau khi vượt tâm, có thể áp dụng:

\[
m = s^\gamma,\qquad \gamma>0.
\]

- `γ = 1`: giữ ánh xạ tuyến tính.
- `γ > 1`: giảm biên độ trung gian; ví dụ `0,5² = 0,25`.
- `0 < γ < 1`: tăng biên độ trung gian, có thể nhạy hơn gần tâm.

Sau đó dùng `move = direction * m`. Cả hai đầu 0 và 1 được giữ. Đường đáp ứng này là lựa chọn thiết kế của bài, không phải lời khẳng định mọi engine dùng cùng công thức.

Thứ tự có ý nghĩa. Nếu áp dụng lũy thừa trước ngưỡng, một điểm có cùng bán kính ban đầu có thể rơi vào vùng chết khác với thiết kế. Hãy viết rõ: sửa miền giá trị → xét vùng chết → ánh xạ biên độ → đường đáp ứng. Không dùng `γ` để che việc thiết bị bị lệch tâm hoặc đầu vào đã bị xử lý hai lần.

## 3. Đặt phép biến đổi vào một đường xử lý có chủ sở hữu

```mermaid
flowchart TD
    A["Đọc snapshot thiết bị còn kết nối"] --> B["Kiểm tra số và quy ước trục"]
    B --> C["Hiệu chỉnh đã chốt nếu có"]
    C --> D["Vùng chết tròn và ánh xạ biên độ"]
    D --> E["Đường đáp ứng trong miền 0 đến 1"]
    E --> F["Chọn nguồn bàn phím hoặc cần"]
    F --> G["Ý định move có độ dài không quá 1"]
    G --> H["Mô phỏng đổi thành vận tốc và vị trí"]
    H --> I["Hiển thị và đo lại dữ kiện"]
```

### 3.1. Đọc đúng trục và không đoán bố trí mọi thiết bị

Trước khi xử lý vùng chết, lớp đọc thiết bị phải trả về cùng quy ước. Nếu một nguồn coi kéo cần lên là Y âm còn thế giới game coi lên là Y dương, đảo Y đúng một lần ở ranh giới đó.

Gamepad API trên web trả các trục trong miền `[-1, 1]`; không phải mọi mảng trục đều có cùng bố trí. Mẫu dưới chỉ chấp nhận `mapping = "standard"`, dùng hai trục đầu cho cần trái rồi đổi chiều Y. Thiết bị chưa có bố trí được nhận diện sẽ trả trung tính thay vì âm thầm dùng nhầm trục. Dự án thật có thể cung cấp cấu hình ánh xạ riêng. [MDN: Gamepad.axes](https://developer.mozilla.org/en-US/docs/Web/API/Gamepad/axes), [W3C: Gamepad](https://w3c.github.io/gamepad/).

Giá trị `NaN`, vô cực, thiếu trục hoặc thiết bị không còn kết nối không được đi vào phép chuẩn hóa. Một vector có NaN có thể làm hỏng vị trí và mọi phép so sánh phía sau. Trong nguyên mẫu, dữ liệu thiết bị không hợp lệ trở về trung tính kèm chẩn đoán; cấu hình thuật toán không hợp lệ thì báo lỗi ngay.

### 3.2. Hiệu chỉnh phải dựa vào phép đo có giới hạn

Có thể đo vùng nghỉ khi người chơi được hướng dẫn thả cần và đo hành trình khi họ chủ động xoay hết biên. Ghi rõ:

- Đang đo thiết bị và cấu hình nào.
- Khoảng thời gian lấy mẫu và điều kiện tay không chạm cần.
- Phân bố độ lệch, điểm ngoại lai và ngưỡng đã chọn.
- Đầu vào ở đó đã qua driver hoặc processor nào.
- Cách trở về mặc định và kiểm tra lại sau khi đổi thiết bị.

Không liên tục cập nhật tâm chỉ vì một giá trị đứng yên vài giây: người chơi có thể đang giữ cần nghiêng nhẹ có chủ đích. Bù tâm cũng không chỉ là trừ một số rồi quên dải còn lại. Sau khi trừ tâm lệch, hành trình dương và âm có thể không đối xứng; nếu cần hiệu chỉnh toàn dải phải chốt phép co giãn và giới hạn tương ứng.

Trong mã mẫu, tâm lý tưởng được chọn là 0 và chưa triển khai phép hiệu chỉnh thiết bị. Điều này giúp tách việc kiểm chứng thuật toán khỏi việc kết luận về phần cứng thật.

### 3.3. Mỗi vùng chết chỉ có một chủ sở hữu

Giả sử một lớp đã biến bán kính đầu vào `0,35` thành `0,20`. Nếu lớp tiếp theo lại dùng ngưỡng trong `0,20`, yêu cầu đó trở về 0. Người chơi cần nghiêng nhiều hơn dự tính mới bắt đầu đi.

Khi dùng engine, kiểm tra giá trị ở từng tầng thay vì suy từ tên API. Godot có `Input.get_vector()` tạo vector từ bốn action, giới hạn độ dài và xử lý vùng chết tròn; ngưỡng có thể được truyền rõ hoặc lấy từ action. Đừng mặc định vector nhận từ hàm này vẫn là mẫu cần thô để đưa tiếp vào cùng một deadzone tự viết. [Godot: Input.get_vector](https://docs.godotengine.org/en/stable/classes/class_input.html#class-input-method-get-vector).

Unity Input System 1.11 có processor ở control, binding và action; cần gamepad có thể đã được gắn `StickDeadzone` tại control. Tài liệu cũng phân biệt processor cho từng trục với processor cho cả stick. Trước khi thêm lớp riêng, xác định bạn đang đọc giá trị đã xử lý hay chưa. [Unity Input System 1.11: Processors](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Processors.html).

Hai mô tả này giúp tìm đúng điểm tích hợp, không bảo đảm các mặc định engine giống tham số của nguyên mẫu. Chốt phiên bản dự án và kiểm tra bằng cùng bộ dữ liệu tại ranh giới đã chọn.

### 3.4. Chọn giữa các thiết bị cũng là một quy tắc

Nếu bàn phím cho `(1, 0)` và tay cầm cho `(0, 1)`, cộng rồi giới hạn tạo di chuyển chéo. Đó có thể không phải ý định của người đang chơi. Nếu cộng vector chưa giới hạn, còn có nguy cơ vượt tốc độ.

Một vài chính sách hợp lệ tùy thiết kế:

- Bàn phím có hướng khác 0 thì dùng bàn phím; nếu không thì dùng cần.
- Dùng nguồn có biên độ lớn nhất, quy định rõ cách xử lý hòa.
- Dùng thiết bị hoạt động gần đây nhất, với điều kiện xác định thế nào là hoạt động và cách tránh đổi liên tục do nhiễu.
- Chỉ nhận thiết bị đã được gán cho người chơi đó.

Nguyên mẫu chọn cách đầu để kết quả đơn giản và tái lập. Hai phím trái/phải triệt tiêu nhau có thể làm vector bàn phím bằng 0; khi ấy cần được dùng lại. Nếu thiết kế muốn “bất kỳ phím nào đang giữ cũng khóa nguồn cần”, cần một cờ hoạt động riêng chứ không suy từ độ dài vector.

### 3.5. Đừng chuẩn hóa lần cuối sau khi đã giữ analog

Sau vùng chết, có thể cần đổi hướng theo camera. Trên mặt phẳng, chọn hai vector cơ sở vuông góc và có độ dài 1 rồi tính:

\[
move_{world}=right_{camera}x+forward_{plane}y.
\]

Với một cơ sở trực chuẩn, độ lớn được giữ. Nếu lấy trực tiếp forward của camera đang chúc xuống và xóa Y thế giới mà không chuẩn hóa cơ sở, tốc độ theo hướng trước có thể khác hướng ngang. Nếu lấy hướng cuối cùng rồi chuẩn hóa mọi lúc, lại mất analog.

Hãy kiểm tra cơ sở và giữ `magnitude` riêng khi cần. Việc chiếu theo sườn dốc, trượt hoặc giới hạn khả năng leo là phần của bộ điều khiển chuyển động, không nên được “sửa” bằng deadzone.

## 4. Ví dụ hoàn chỉnh: phòng thử cần của “Xe giao hạt”

### 4.1. Hợp đồng nguyên mẫu

Xe giao hạt di chuyển tự do trong một mặt phẳng không có chướng ngại. Chương trình dòng lệnh không đọc tay cầm thật; nó nhận các snapshot giả lập cùng hình dạng dữ liệu và in ra quyết định.

- Hệ trục mô phỏng: X phải, Y lên.
- Tốc độ tối đa: `4 m/s`, không gia tốc và không quán tính.
- Cần: vùng chết tròn `inner = 0,20`, bão hòa `outer = 0,95`, `gamma = 1`.
- Bàn phím: triệt tiêu hai hướng đối nhau, giới hạn độ dài 1.
- Nguồn bàn phím khác 0 được ưu tiên; không cộng nguồn.
- Snapshot cần không kết nối, mapping khác `standard` hoặc dữ liệu không hữu hạn không tạo chuyển động từ cần.
- Khi mất tiêu điểm hoặc pause, đầu ra là 0; không giữ lại vector của snapshot cũ.
- Mỗi bước mô phỏng dùng `dt` trong `[0; 0,25]` giây. Caller phải chia bước hoặc chọn chính sách thời gian khác nếu khoảng lớn hơn; hàm không âm thầm cắt thời gian.

Các số liệu chỉ minh họa thuật toán. Chưa có renderer, va chạm hay phép đo cảm biến vật lý, nên không thể kết luận một tay cầm thật đã hết trôi hoặc một cấu hình đã dễ điều khiển.

### 4.2. Chương trình Node.js tự chứa

Lưu đoạn mã thành `can-xe.cjs` rồi chạy `node can-xe.cjs`. Chương trình chỉ dùng thư viện chuẩn và tự kiểm tra các kết quả quan trọng trước khi in bảng.

```javascript
"use strict";
const assert = require("node:assert/strict");

const ZERO = Object.freeze({ x: 0, y: 0 });
const NO_KEYS = Object.freeze({ left: false, right: false, up: false, down: false });
const PROFILE = Object.freeze({ inner: 0.20, outer: 0.95, gamma: 1 });
const MAX_SPEED = 4;

function checkProfile(c) {
  if (!c || ![c.inner, c.outer, c.gamma].every(Number.isFinite) ||
      c.inner < 0 || c.inner >= c.outer || c.outer > 1 || c.gamma <= 0) {
    throw new RangeError("Invalid stick profile");
  }
}

function clamp(x, low, high) {
  return Math.max(low, Math.min(high, x));
}

function bounded(x, y) {
  const r = Math.hypot(x, y);
  return r > 1 ? { x: x / r, y: y / r } : { x, y };
}

function digitalVector(keys) {
  if (!keys || !["left", "right", "up", "down"].every(
    key => typeof keys[key] === "boolean")) {
    throw new TypeError("Expected four Boolean key states");
  }
  return bounded(Number(keys.right) - Number(keys.left),
                 Number(keys.up) - Number(keys.down));
}

function stickVector(raw, profile) {
  checkProfile(profile);
  if (!raw || !Number.isFinite(raw.x) || !Number.isFinite(raw.y)) {
    return { vector: { ...ZERO }, rawRadius: 0, status: "unavailable-or-invalid" };
  }
  // Adapter contract is [-1, 1] per axis. Retain a diagnostic if it is broken.
  const x = clamp(raw.x, -1, 1);
  const y = clamp(raw.y, -1, 1);
  const r = Math.hypot(x, y);
  const clamped = x !== raw.x || y !== raw.y;
  if (r <= profile.inner) {
    return { vector: { ...ZERO }, rawRadius: r,
             status: clamped ? "clamped-neutral" : "neutral" };
  }
  const s = clamp((r - profile.inner) / (profile.outer - profile.inner), 0, 1);
  const magnitude = s ** profile.gamma;
  return {
    vector: { x: (x / r) * magnitude, y: (y / r) * magnitude },
    rawRadius: r,
    status: clamped ? "clamped" : "valid"
  };
}

function standardPadRaw(pad) {
  if (!pad || pad.connected !== true || pad.mapping !== "standard" ||
      !pad.axes || pad.axes.length < 2) return null;
  // Standard gamepad uses positive Y down; our game uses positive Y up.
  if (!Number.isFinite(pad.axes[0]) || !Number.isFinite(pad.axes[1])) return null;
  return { x: pad.axes[0], y: -pad.axes[1] };
}

function sampleMove({ keys, pad, focused, paused }, profile = PROFILE) {
  checkProfile(profile);
  if (typeof focused !== "boolean" || typeof paused !== "boolean") {
    throw new TypeError("Expected focus and pause state");
  }
  const keyboard = digitalVector(keys);
  const stick = stickVector(standardPadRaw(pad), profile);
  if (!focused || paused) {
    return { vector: { ...ZERO }, source: "blocked", stickStatus: stick.status };
  }
  if (keyboard.x !== 0 || keyboard.y !== 0) {
    return { vector: keyboard, source: "keyboard", stickStatus: stick.status };
  }
  return { vector: stick.vector,
           source: Math.hypot(stick.vector.x, stick.vector.y) > 0 ? "stick" : "none",
           stickStatus: stick.status };
}

function step(position, move, dt) {
  if (!position || !move ||
      ![position.x, position.y, move.x, move.y, dt].every(Number.isFinite) ||
      dt < 0 || dt > 0.25 || Math.hypot(move.x, move.y) > 1 + 1e-12) {
    throw new RangeError("Invalid simulation input");
  }
  const next = {
    x: position.x + MAX_SPEED * move.x * dt,
    y: position.y + MAX_SPEED * move.y * dt
  };
  if (!Number.isFinite(next.x) || !Number.isFinite(next.y)) {
    throw new RangeError("Position overflow");
  }
  return next;
}

function pad(x, y, connected = true) {
  return { connected, mapping: "standard", axes: [x, y] };
}

function almost(a, b, epsilon = 1e-10) {
  assert.ok(Math.abs(a - b) <= epsilon, `${a} != ${b}`);
}

function smoke() {
  assert.deepEqual(stickVector({ x: 0, y: 0 }, PROFILE).vector, ZERO);
  assert.deepEqual(stickVector({ x: 0.08, y: 0.06 }, PROFILE).vector, ZERO);
  assert.deepEqual(stickVector({ x: 0.20, y: 0 }, PROFILE).vector, ZERO);
  almost(stickVector({ x: 0.575, y: 0 }, PROFILE).vector.x, 0.5);
  const small = stickVector({ x: 0.3, y: 0.4 }, PROFILE).vector;
  almost(small.x, 0.24); almost(small.y, 0.32);
  const edge = stickVector({ x: 0.57, y: 0.76 }, PROFILE).vector;
  almost(edge.x, 0.6); almost(edge.y, 0.8);
  const diagonal = digitalVector({ ...NO_KEYS, up: true, right: true });
  almost(Math.hypot(diagonal.x, diagonal.y), 1);
  assert.deepEqual(digitalVector({ ...NO_KEYS, left: true, right: true }), ZERO);
  almost(stickVector({ x: 0.575, y: 0 }, { ...PROFILE, gamma: 2 }).vector.x, 0.25);
  assert.equal(stickVector({ x: NaN, y: 0 }, PROFILE).status, "unavailable-or-invalid");
  assert.throws(() => stickVector(ZERO, { ...PROFILE, outer: 0.2 }), RangeError);
  assert.throws(() => step(ZERO, ZERO, 0.3), RangeError);
  const input = { keys: NO_KEYS, pad: pad(0, -0.95), focused: true, paused: false };
  almost(sampleMove(input).vector.y, 1);
  assert.deepEqual(sampleMove({ ...input, pad: pad(1, 0, false) }).vector, ZERO);
  assert.deepEqual(sampleMove({ ...input, focused: false }).vector, ZERO);
  assert.deepEqual(sampleMove({ ...input, paused: true }).vector, ZERO);
  const chosen = sampleMove({ ...input, keys: { ...NO_KEYS, right: true } });
  assert.equal(chosen.source, "keyboard");
  assert.deepEqual(chosen.vector, { x: 1, y: 0 });
}

function demo() {
  smoke();
  const frames = [
    { name: "drift", keys: NO_KEYS, pad: pad(0.08, -0.06), focused: true, paused: false },
    { name: "half-right", keys: NO_KEYS, pad: pad(0.575, 0), focused: true, paused: false },
    { name: "key-diagonal", keys: { ...NO_KEYS, up: true, right: true },
      pad: pad(0.95, 0), focused: true, paused: false },
    { name: "disconnect", keys: NO_KEYS, pad: pad(1, 0, false), focused: true, paused: false },
    { name: "pause", keys: NO_KEYS, pad: pad(1, 0), focused: true, paused: true },
    { name: "resume-neutral", keys: NO_KEYS, pad: pad(0, 0), focused: true, paused: false }
  ];
  let position = { x: 0, y: 0 };
  const rows = frames.map(frame => {
    const output = sampleMove(frame);
    position = step(position, output.vector, 0.25);
    return {
      frame: frame.name, source: output.source, diagnostic: output.stickStatus,
      moveX: output.vector.x.toFixed(6), moveY: output.vector.y.toFixed(6),
      magnitude: Math.hypot(output.vector.x, output.vector.y).toFixed(6),
      posX: position.x.toFixed(6), posY: position.y.toFixed(6)
    };
  });
  almost(position.x, 0.5 + Math.SQRT1_2);
  almost(position.y, Math.SQRT1_2);
  console.log("SMOKE PASS");
  console.table(rows);
}

module.exports = { ZERO, NO_KEYS, PROFILE, digitalVector, stickVector,
                   standardPadRaw, sampleMove, step, smoke, demo };
if (require.main === module) demo();
```

### 4.3. Dấu vết dự kiến

Bảng làm tròn sáu chữ số thập phân. Sai khác rất nhỏ do biểu diễn số thực không được dùng để làm tròn tọa độ thật sau mỗi bước.

| Snapshot | Nguồn chọn | move | Vị trí sau bước 0,25 s |
| :--- | :--- | :--- | :--- |
| Nhiễu nghỉ `(0,08; 0,06)` theo hệ game | Không nguồn | `(0; 0)` | `(0; 0)` |
| Nửa hành trình hữu ích sang phải | Cần | `(0,5; 0)` | `(0,5; 0)` |
| Bàn phím lên + phải, cần vẫn nghiêng phải | Bàn phím | `(0,707107; 0,707107)` | `(1,207107; 0,707107)` |
| Cần ngắt, không phím | Không nguồn | `(0; 0)` | Không đổi |
| Pause, cần vẫn nghiêng | Bị chặn | `(0; 0)` | Không đổi |
| Tiếp tục, snapshot mới ở tâm | Không nguồn | `(0; 0)` | Không đổi |

`rawRadius` tính sau khi giới hạn từng trục vào miền hợp đồng. Trạng thái `clamped` là dấu hiệu cần điều tra adapter hoặc dữ liệu thử; nó không nên bị giấu trong một phép hiệu chỉnh tự động. Không dùng mẫu bị giới hạn làm bằng chứng rằng phần cứng đã được đo toàn dải.

### 4.4. Những quyết định đáng giữ lại khi đưa vào dự án

1. **Một ý định duy nhất trước mô phỏng.** Nguồn bàn phím và cần không cùng tăng vị trí, nên không xuất hiện hai lần di chuyển trong một tick.
2. **Tách hướng và biên độ.** Cần nghiêng vừa tạo tốc độ vừa; vector đường chéo vẫn bị giới hạn đúng.
3. **Không lưu “hướng gần nhất” làm lệnh đang có hiệu lực.** Mỗi snapshot mới quyết định lại chuyển động. Nếu muốn giữ hướng nhìn khi nghỉ, lưu một biến `facing` riêng; không đưa nó ngược vào `move`.
4. **Dữ liệu hỏng và cấu hình sai có phản ứng khác nhau.** Tay cầm mất hoặc snapshot hỏng cho đầu ra trung tính; lỗi cấu hình thuộc dự án phải được sửa và không âm thầm dùng số mặc định.
5. **Mô phỏng không có quyền sửa profile.** Có thể chốt profile theo người chơi/thiết bị khi bắt đầu phiên hoặc ở một ranh giới đổi cấu hình rõ ràng. Lưu profile cùng dữ liệu thử khi so sánh hai cách điều khiển.

Một nhánh ngoại lệ quan trọng là thiết bị không có mapping chuẩn. Mẫu không đọc tùy tiện hai trục đầu trong trường hợp đó. Chọn trung tính an toàn, thông báo cần gán lại hoặc chọn cấu hình tương thích. Không diễn giải “không di chuyển” như bằng chứng rằng người chơi đã thả cần.

## 5. Kiểm chứng từ số học đến cảm giác điều khiển

### 5.1. Bộ ca tối thiểu cho phép ánh xạ

Không chỉ thử một giá trị trục X. Kiểm tra:

- Tâm chính xác và vài điểm nằm trong vòng nghỉ.
- Điểm đúng ngưỡng trong, ngay dưới và ngay trên ngưỡng.
- Điểm đúng ngưỡng ngoài và vượt ngoài.
- Nhiều hướng cùng bán kính: phải, lên, trái, xuống và chéo.
- Hai đầu vào cùng hướng nhưng khác biên độ, để xác nhận tốc độ không bị biến thành nhị phân.
- Trục âm và chiều Y sau adapter.
- NaN, vô cực, thiếu trục, mapping lạ và ngắt kết nối.
- Profile có `inner == outer`, `inner < 0`, `outer > 1`, gamma không dương hoặc không hữu hạn.

Có thể kiểm tra tính chất tổng quát bằng nhiều mẫu:

\[
\|out\|\leq1,
\]

và khi không trung tính, đầu ra cùng hướng với vector hợp lệ đã vào bộ xử lý. Tích có hướng 2D `x * outY - y * outX` gần 0 là một cách kiểm chứng cùng phương; thêm tích vô hướng không âm để loại hướng ngược.

Với profile gamma dương, biên độ đầu ra phải không giảm khi tăng bán kính theo cùng một hướng. Không so sánh từng thành phần riêng giữa hai hướng khác nhau rồi kết luận tính đơn điệu bị vi phạm.

### 5.2. Dừng không mong muốn khác trôi không mong muốn

Nếu raw đã ở ngoài vùng chết nhưng đầu ra bằng 0, kiểm tra processor trùng, quyền chọn nguồn, focus/pause và điều kiện gameplay. Nếu raw ở tâm nhưng nhân vật vẫn trượt, xem vận tốc hiện tại, gia tốc hãm, lực hoặc chuyển động do animation. Log cả raw, vector đã xử lý và trạng thái mô phỏng để biết vấn đề ở lớp nào.

Một bộ lọc làm mượt sau deadzone có thể giữ đuôi giá trị khác 0 sau khi thả cần. Nếu yêu cầu của game là ngừng ý định ngay khi raw vào vùng nghỉ, phải quy định reset hoặc snap 0 tương ứng; đừng gọi mọi đuôi lọc là lỗi deadzone. Ngược lại, thêm lọc trước ngưỡng cũng thay đổi thời điểm vượt ngưỡng và cảm giác đáp ứng.

### 5.3. Đo thiết bị thật bằng nhiệm vụ rõ ràng

Sau khi các phép tính đạt, mới kiểm tra phần cứng trong môi trường dự án:

1. Thả cần, quan sát raw và đầu ra ở nhiều lần bắt đầu; không suy một mẫu ngắn thành độ trôi dài hạn.
2. Nghiêng rất nhẹ theo tám hướng, rồi tăng dần tới hết hành trình.
3. Đi chậm dọc một hành lang và dừng tại mốc, xem người chơi có kiểm soát được mức nhỏ hay không.
4. Đi một đoạn có cùng thời gian bằng phím phải và phím chéo; so độ dài đường, không chỉ độ tăng X.
5. Ngắt và kết nối lại, đổi thiết bị, chuyển focus rồi quay lại; xác nhận vector cũ không bị tái sử dụng.
6. Nếu có điều chỉnh ngưỡng cho người dùng, kiểm tra cả cấu hình cực trị được cho phép và cách phục hồi mặc định.

Ghi thiết bị, kết nối, phiên bản nền tảng/API, profile và bản dựng. Một cấu hình “không trôi” nhưng không thể đi chậm là kết quả có đánh đổi, không phải tự động đạt.

### 5.4. Giới hạn của phép ánh xạ tròn

Phép bão hòa giữ đầu ra trong hình tròn không khôi phục mọi thông tin từ một cơ cấu có vùng đo gần hình vuông hoặc không đều. Ở những vùng bán kính vượt `outer`, nhiều độ nghiêng cùng hướng đều thành biên độ 1. Nếu thiết kế cần dùng lại toàn bộ hành trình theo hướng, đó là bài toán hiệu chỉnh miền thiết bị riêng, cần dữ liệu đo và quy tắc ánh xạ được kiểm tra.

Tương tự, vùng chết tròn không giúp giảm run góc khi cần đã nghiêng xa tâm, không xác định thiết bị thuộc người chơi nào và không bảo đảm thời điểm sampling phù hợp với tick. Giữ các trách nhiệm đó tách biệt để mỗi bản sửa có thể được nghiệm thu.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc triệu chứng | Hệ quả | Cách sửa đúng lớp |
| :--- | :--- | :--- |
| Chuẩn hóa mọi vector khác 0 | Nghiêng nhẹ cũng chạy tối đa | Giữ biên độ; chỉ giới hạn chiều dài, hoặc nhân hướng với biên độ sau deadzone |
| Chặn từng trục nhưng mong hướng được giữ nguyên | Các hướng gần trục bị kéo thẳng, góc đổi | Chọn hình học radial nếu muốn đẳng hướng; dùng axial chỉ khi chủ đích |
| Vượt ngưỡng là trả nguyên giá trị thô | Có bước nhảy tốc độ ngay khi bắt đầu di chuyển | Ánh xạ phần `[inner, outer]` về `[0, 1]` nếu muốn liên tục |
| Thêm một deadzone “đề phòng” sau action đã xử lý | Vùng không phản ứng lớn và khó đi chậm | Đo từng tầng, để một nơi sở hữu phép ánh xạ |
| Cộng bàn phím và stick rồi cập nhật riêng từng lần | Vượt tốc độ hoặc xuất hiện hướng tổng ngoài dự kiến | Chốt một chính sách chọn/kết hợp trước mô phỏng |
| Giữ vector cuối khi tay cầm biến mất | Xe tiếp tục chạy sau ngắt kết nối | Snapshot mất phải hủy hiệu lực đầu vào đó; hướng nhìn có thể lưu riêng |
| Nhân `dt` ở adapter rồi lại nhân ở mô phỏng | Tốc độ phụ thuộc độ dài bước theo cách sai | Adapter trả ý định không đơn vị, mô phỏng áp tốc độ và thời gian đúng một lần |
| Dùng deadzone để sửa cảm giác camera hoặc quán tính | Tâm có thể ổn nhưng chuyển động vẫn không đúng ý | Kiểm tra cơ sở camera, gia tốc, lực và lọc ở đúng tầng |

## Bài thực hành

### Bài 1. Theo dấu phép ánh xạ analog

Dùng đúng profile `inner = 0,20`, `outer = 0,95`, `gamma = 1`. Đầu vào đã theo hệ X phải, Y lên, chưa có hiệu chỉnh hay processor khác:

- A: `(0,12; 0,16)`.
- B: `(0,30; 0,40)`.
- C: `(-0,57; 0,76)`.
- D: `(1; 1)`.

Với mỗi mẫu, tính bán kính, biên độ sau ánh xạ và vector ra. Với B, tính độ dời của xe tốc độ tối đa 4 m/s trong 0,25 giây. Giải thích vì sao gọi `normalize()` ở cuối sẽ cho kết quả sai.

### Bài 2. Bàn phím và ưu tiên nguồn

Dùng các hàm trong ví dụ, `dt = 0,25`, vị trí đầu `(0; 0)`. Tay cầm standard liên tục báo axes `[0; -0,575]`, tức nghiêng lên trong hệ game. Các snapshot phím lần lượt:

1. Chỉ phải.
2. Phải và lên.
3. Trái và phải, không lên/xuống.
4. Không phím, nhưng tay cầm đã `connected = false` và mảng axes vẫn chứa giá trị cũ.

Tất cả snapshot đều focused và không pause. Lập bảng nguồn chọn, vector và vị trí sau từng bước. Nêu một quy tắc đầu vào nếu thiết kế muốn khi giữ bất kỳ phím hướng nào cũng không cho stick hoạt động.

### Bài 3. Nhận diện xử lý hai lần

Xét một cần chỉ theo X dương. Lớp A dùng `inner = 0,20`, `outer = 0,95`, `gamma = 1`. Lớp B dùng cùng công thức nhưng `inner = 0,20`, `outer = 1`, `gamma = 1` trên kết quả của A. Không có sai số hoặc hiệu chỉnh khác.

1. Với raw X bằng `0,35`, tính đầu ra sau A và sau B.
2. Tính ngưỡng raw X mà đầu ra B mới bắt đầu lớn hơn 0.
3. So sánh với trường hợp chỉ dùng A.
4. Đề xuất ba dữ kiện cần log để chứng minh lỗi nằm ở processor trùng, thay vì tự tăng độ nhạy.

### Bài 4. Giữ analog khi đổi theo camera và đổi vòng đời

Một nguyên mẫu mới dùng cùng hàm `stickVector`, nhưng profile là `inner = 0,20`, `outer = 0,95`, `gamma = 2`. Đầu vào raw trong bảng **đã theo hệ game X phải, Y lên**, không phải mảng axes Y xuống của API. Không có bàn phím hoặc processor khác. Mỗi snapshot được đọc mới ngay trước một bước mô phỏng.

Xe chạy trong mặt phẳng XZ thế giới với cơ sở camera trực chuẩn cố định:

- `right = (0; 0; −1)`.
- `forward = (1; 0; 0)`.
- `moveWorld = right * move.x + forward * move.y`.
- Tốc độ tối đa `5 m/s`, `dt = 0,20 s`, vị trí đầu `(2; 0; −1) m`.
- Pause hoặc mất kết nối cho ý định 0. Khi nối lại, dùng snapshot mới; bài này **không** yêu cầu chờ thả cần về tâm. Không chuẩn hóa `moveWorld` lần cuối.

| Bước | Raw theo hệ game | Còn kết nối | Pause |
| :--- | :--- | :--- | :--- |
| 1 | `(0,30; 0,40)` | Có | Không |
| 2 | `(0,30; 0,40)` | Có | Có |
| 3 | Vẫn chứa `(0,30; 0,40)` cũ | Không | Không |
| 4 | `(0; 0,95)` mới | Có | Không |

Lập bảng biên độ sau gamma, `move`, `moveWorld` và vị trí sau mỗi bước. Viết giả mã đường xử lý, chỉ rõ nơi chặn vòng đời và nơi nhân tốc độ/thời gian. Giải thích hậu quả nếu chuẩn hóa `moveWorld` của bước 1 thành vector đơn vị. Đề xuất bốn ca nghiệm thu, trong đó có cơ sở camera không trực chuẩn và chính sách nối lại khác với bài.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Mẫu | r | Biên độ ra | Vector ra |
| :--- | :--- | :--- | :--- |
| A | `0,20` | `0` | `(0; 0)` |
| B | `0,50` | `(0,50 − 0,20) / 0,75 = 0,40` | `(0,24; 0,32)` |
| C | `0,95` | `1` | `(-0,60; 0,80)` |
| D | `√2` | `1` | Khoảng `(0,707107; 0,707107)` |

B có độ lớn 0,40. Vận tốc là `(0,96; 1,28) m/s`; sau 0,25 s, độ dời là `(0,24; 0,32) m`, độ dài 0,40 m. Nếu chuẩn hóa kết quả B, nó thành `(0,60; 0,80)`, làm tốc độ tăng từ 1,6 lên 4 m/s và mất ý nghĩa analog.

Mẫu A được coi ở đúng biên toán học. Khi viết test số thực, có thể dùng điểm trên trục như `(0,20; 0)` cho phép so sánh biên chính xác theo giá trị literal của chương trình; không biến một epsilon tùy tiện thành việc nới toàn bộ vùng chết mà không nêu rõ hợp đồng.

**Bài 2.** Tay cầm sau xử lý cho `(0; 0,5)` khi còn kết nối.

| Bước | Nguồn | move | Vị trí sau bước |
| :--- | :--- | :--- | :--- |
| 1 | Bàn phím | `(1; 0)` | `(1; 0)` |
| 2 | Bàn phím | `(0,707107; 0,707107)` | `(1,707107; 0,707107)` |
| 3 | Cần | `(0; 0,5)` | `(1,707107; 1,207107)` |
| 4 | Không nguồn | `(0; 0)` | Không đổi |

Bước 3 có hai phím được giữ nhưng vector tổng bàn phím bằng 0, nên chính sách của mẫu cho phép dùng stick. Nếu muốn mọi phím hướng giữ đều ưu tiên nguồn bàn phím, tính thêm `keyboardActive = left || right || up || down`; khi cờ này đúng, chọn vector bàn phím kể cả khi nó bằng 0. Đó là thay đổi chính sách chọn nguồn, không phải sửa deadzone.

Bước 4 dùng trạng thái kết nối để vô hiệu snapshot cũ. Chỉ kiểm tra xem `axes` còn trong object hay không sẽ không đủ.

**Bài 3.** Với `raw = 0,35`, lớp A trả `(0,35 − 0,20) / 0,75 = 0,20`. Lớp B coi giá trị `0,20` ở biên trong, nên trả 0. Lớp B chỉ lớn hơn 0 khi kết quả A lớn hơn `0,20`, tức:

\[
\frac{raw-0,20}{0,75}>0,20
\quad\Longrightarrow\quad raw>0,35.
\]

Nếu chỉ có A, chuyển động bắt đầu khi `raw > 0,20`. Chồng hai lớp đẩy ngưỡng hữu hiệu lên `0,35`; đây không phải cảm biến tự thay đổi.

Cần log ít nhất: raw cùng định danh thiết bị/đường đọc; vector sau A cùng profile/version; vector sau B cùng profile/version. Đối chiếu thêm nguồn được chọn và trạng thái pause/focus để tránh kết luận sai nếu đầu ra bị chặn ở một tầng khác. Không chỉ log vị trí cuối vì quán tính và va chạm có thể che nguyên nhân.

**Bài 4.** Bước 1 có `r = 0,50`, `s = 0,40`, nên biên độ sau gamma là `0,40² = 0,16`. Hướng `(0,60; 0,80)` nhân với `0,16` tạo `move = (0,096; 0,128)`. Cơ sở trực chuẩn chỉ quay hướng, không đổi độ dài.

| Bước | Biên độ có hiệu lực | move | moveWorld | Vị trí sau bước, m |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `0,16` | `(0,096; 0,128)` | `(0,128; 0; −0,096)` | `(2,128; 0; −1,096)` |
| 2 | `0` do pause | `(0; 0)` | `(0; 0; 0)` | `(2,128; 0; −1,096)` |
| 3 | `0` do mất kết nối | `(0; 0)` | `(0; 0; 0)` | `(2,128; 0; −1,096)` |
| 4 | `1` | `(0; 1)` | `(1; 0; 0)` | `(3,128; 0; −1,096)` |

Vì `5 × 0,20 = 1`, độ dời từng bước có cùng các thành phần số với `moveWorld`, nhưng khác đơn vị. Ở bước 2 có thể tính chẩn đoán biên độ cần là `0,16`; **biên độ có hiệu lực** vẫn là 0 vì quyền di chuyển bị chặn. Ở bước 3, object chứa raw cũ không có quyền khôi phục chuyển động.

```text
kiểm tra profile cùng cơ sở camera của cấu hình đã chốt
nếu snapshot mới mất kết nối, mất focus hoặc đang pause:
    move = vector 0
nếu không:
    move = stickVector(raw theo hệ game, profile).vector
moveWorld = right * move.x + forward * move.y
vận tốc = 5 mét/giây * moveWorld
vị trí mới = vị trí cũ + vận tốc * 0,20 giây
```

Nếu chuẩn hóa cuối bước 1, hướng thế giới trở thành `(0,8; 0; −0,6)`. Xe đi 1 m thay vì 0,16 m, tới `(2,8; 0; −1,6)`, tức chạy tối đa dù người chơi chỉ yêu cầu mức nhỏ. Không sửa vấn đề cơ sở bằng cách xóa biên độ.

Bốn ca nghiệm thu độc lập:

1. **Tâm/biên:** raw đúng `(0,20; 0)` cho ý định 0; raw `(0; 0,95)` cho độ dài 1, và không đổi profile khi đo.
2. **Cơ sở sai:** thay `right` bằng `(0; 0; −2)` làm yêu cầu đi phải bị nhân đôi. Kiểm tra cấu hình phải phát hiện cơ sở không đơn vị/không vuông góc, rồi sửa cơ sở trước khi chuyển ý định; không chấp nhận “chuẩn hóa mọi đầu ra” vì nó phá analog. Cơ sở này là dữ liệu hợp lệ bắt buộc, không phải nhánh được mã mẫu tự động kiểm tra.
3. **Pause/ngắt:** với raw cũ khác 0, bước 2–3 không đổi vị trí; log lý do chặn riêng với mức cần trung tính. Nếu còn quán tính do bộ điều khiển khác, kiểm tra **ý định** 0 riêng, không tự hứa vật thể dừng ngay.
4. **Nối lại có điều kiện:** nếu sản phẩm đổi sang yêu cầu về tâm trước khi nhận lại, phải thêm trạng thái chờ trung tính. Nối lại khi nghiêng không di chuyển, đọc một snapshot trong vùng chết mới mở khóa, snapshot nghiêng sau đó mới được dùng. Đó là chính sách mới cần ca thử riêng; không được ghi kết quả này như hành vi sẵn có của mẫu hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `limitLength(1)` và chuẩn hóa mọi vector khác 0 chỉ cho cùng kết quả ở một số đầu vào?
2. Cùng raw `(0,19; 0,50)` với ngưỡng `0,20`, vì sao deadzone theo trục có thể đổi hướng còn radial giữ hướng?
3. Tại sao áp `gamma` trước và sau vùng chết không có cùng nghĩa, dù cả hai công thức đều trả giá trị trong `[0, 1]`?
4. Điều kiện nào của cơ sở camera giúp giữ biên độ analog? Vì sao chuẩn hóa đầu ra không phải cách sửa chung?
5. Đầu ra 0 do tay cầm mất kết nối khác gì đầu ra 0 do raw ở tâm về mặt chẩn đoán và vòng đời?
6. Khi bỏ pause và cần vẫn nghiêng, nguyên mẫu hiện tại có bắt buộc đợi về tâm không? Muốn đổi quy tắc đó cần thêm điều gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Giới hạn chiều dài giữ nguyên vector có độ dài dưới 1; chuẩn hóa đổi mọi độ dài dương thành 1. Chúng trùng ở vector đã có độ dài 1 hoặc khi cả hai cùng xử lý một vector dài hơn 1, nhưng khác với analog như `(0,3; 0,4)`. Vector 0 cần quy tắc an toàn riêng khi chuẩn hóa.
2. Theo trục đặt X về 0 nên hướng nghiêng phải bị kéo về trục Y. Radial chỉ nhân toàn bộ vector với cùng một hệ số dựa trên bán kính, vì vậy giữ tỷ lệ X:Y khi đầu ra khác 0. Chọn radial hay axial phải theo hành vi cần có, không mặc định một cách luôn tốt hơn.
3. Vùng chết quyết định phần hành trình nào là trung tính; gamma định hình độ nhạy của phần hành trình đã được ánh xạ. Đổi thứ tự làm thay đổi điểm vượt ngưỡng và độ dốc. Phải chốt thứ tự cùng profile/version để so phép thử và tránh bù sai bằng tăng độ nhạy.
4. Hai vector cơ sở cần có độ dài 1 và vuông góc, trong đúng mặt phẳng đã chọn. Chúng bảo toàn độ dài của tổ hợp `right*x + forward*y`. Chuẩn hóa đầu ra có thể che việc một trục bị co giãn, nhưng đồng thời biến analog nhỏ thành tốc độ tối đa và không khôi phục đúng góc nếu cơ sở sai.
5. Raw ở tâm là một mẫu hợp lệ có ý nghĩa trung tính; thiết bị mất là không còn nguồn hợp lệ cho snapshot đó. Cả hai có thể trả vector 0, nhưng log/trạng thái khác nhau giúp phát hiện ngắt kết nối, hiển thị thông báo và không dùng lại dữ liệu cũ. Vector 0 một mình không chứng minh người chơi đã thả cần.
6. Không. `sampleMove` dùng snapshot mới mỗi lần và chặn khi `paused` hoặc không focused; lúc trở lại hợp lệ nó có thể dùng ngay cần đang nghiêng. Nếu muốn chờ về tâm phải có cờ/trạng thái mở khóa gắn với vòng đời thiết bị hoặc ngữ cảnh, kiểm tra snapshot trung tính rồi mới nhận ý định tiếp theo, cùng ca thử nối lại và mất focus.

</details>

## Checklist nghiệm thu hướng di chuyển và vùng chết

- [ ] Ghi quy ước trục, miền giá trị và đơn vị tại adapter và mô phỏng; thử hướng lên không bị đảo hai lần.
- [ ] Hai phím chéo cho vector dài 1, hai phím đối nhau triệt tiêu đúng chính sách.
- [ ] Cần nghiêng một phần giữ biên độ trung gian; không có normalize cuối làm mất analog.
- [ ] Kiểm tra `0 ≤ inner < outer ≤ 1`, gamma dương/hữu hạn; cấu hình sai bị báo lỗi trước khi dùng.
- [ ] Kiểm tra tâm, ngưỡng trong, ngưỡng ngoài và các điểm hai phía của ngưỡng bằng dữ liệu tái lập.
- [ ] Cùng bán kính theo nhiều hướng cho cùng biên độ; đầu ra có độ dài không vượt 1 trong dung sai số đã chọn.
- [ ] Lập sơ đồ processor thực của engine và bảo đảm chỉ một tầng sở hữu deadzone mong muốn.
- [ ] Ghi và thử chính sách ưu tiên nguồn, kể cả hai phím đối nhau khi stick vẫn nghiêng.
- [ ] Snapshot thiếu/sai số, mapping lạ, pause, mất focus và ngắt kết nối không tái dùng vector cũ; log lý do riêng.
- [ ] Nếu dùng camera, kiểm tra cơ sở trực chuẩn và biên độ qua phép đổi; tốc độ/thời gian chỉ áp một lần ở mô phỏng.
- [ ] Tách kết quả kiểm tra số học với phép thử thiết bị thật; lưu profile, thiết bị, phiên bản và điều kiện nghiệm thu đi chậm/dừng/nối lại.

## Ghi nhớ trước khi chỉnh cảm giác điều khiển

Một pipeline tốt giữ được ba sự thật cùng lúc: vector không làm nhân vật vượt tốc độ chéo, cần analog vẫn có biên độ trung gian, và vùng nghỉ tạo đầu ra trung tính theo đúng ngưỡng đã chọn. Muốn đạt điều đó phải biết đầu vào đã qua những lớp nào, ai có quyền chọn thiết bị và ý định được chuyển thành chuyển động ở đâu.

Hãy dùng bảng số và phép thử tái lập để bảo vệ hợp đồng, sau đó dùng thiết bị cùng nhiệm vụ chơi thật để đánh giá đánh đổi. Số học đúng là điều kiện cần; không thay thế được việc kiểm tra người chơi có thể đi chậm, dừng đúng chỗ và tiếp tục sau khi đổi thiết bị hay không.

## Tài liệu tham khảo

- [Godot Engine — Input.get_vector](https://docs.godotengine.org/en/stable/classes/class_input.html#class-input-method-get-vector): tra hợp đồng vector từ bốn action, giới hạn độ dài và deadzone tròn; đọc đúng phiên bản engine trước khi tích hợp.
- [Unity Input System 1.11 — Processors](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Processors.html): đối chiếu `AxisDeadzone`, `StickDeadzone` và vị trí processor ở control, binding, action; không mặc định sample nhận được còn nguyên thô.
- [MDN — Gamepad.axes](https://developer.mozilla.org/en-US/docs/Web/API/Gamepad/axes): tra kiểu dữ liệu và miền giá trị trục khi viết adapter web.
- [W3C — Gamepad](https://w3c.github.io/gamepad/): đặc tả giao diện, tình trạng kết nối và bố trí standard; dùng để kiểm tra hợp đồng đọc cần, không dùng như kết quả hiệu chỉnh phần cứng của nguyên mẫu.
