# Khối lượng, trọng lực, lực, xung lực và ma sát

> **Trọng tâm bài học:** Dự đoán và kiểm chứng chuyển động của khối đồ chơi bằng khối lượng, tổng lực, xung lực và trạng thái ma sát. **Nguyên tắc cốt lõi:** Lực làm đổi vận tốc theo thời gian, xung lực làm đổi động lượng theo sự kiện, còn ma sát phải được xét theo tiếp xúc và hướng trượt tương đối.

## Mục tiêu học tập

- Phân biệt khối lượng với trọng lượng và xác định đúng đơn vị của lực, gia tốc, xung lực.
- Tính gia tốc, độ đổi vận tốc và độ dời cho một khối chịu lực không đổi trong mô hình đã chọn.
- Chọn lực hoặc xung lực theo ý định điều khiển và kiểm tra số lần áp dụng trong lịch vật lý.
- Xác định chế độ nghỉ hoặc trượt, tính ngưỡng ma sát và xử lý thời điểm dừng mà không tạo đảo chiều giả.
- Chạy ví dụ JavaScript, đối chiếu kết quả số và chỉ ra giới hạn khi chuyển sang API engine.

Một khối gỗ đồ chơi có thể đứng yên khi bị đẩy nhẹ, bắt đầu trượt khi bị đẩy mạnh và tiếp tục trượt một đoạn sau khi người chơi buông nút. Ba trạng thái ấy không cần ba luật chuyển động tùy tiện. Chúng có thể xuất phát từ cùng một mô hình: cộng lực, xét tiếp xúc, tính thay đổi vận tốc rồi cập nhật vị trí.

Trong phát triển trò chơi, hiểu mô hình này giúp ta chọn đúng tham số thay vì thử ngẫu nhiên: tăng khối lượng để thay đổi phản ứng với cùng một lực, đổi trọng lực để thay đổi nhịp rơi, dùng xung lực cho một sự kiện tức thời và dùng ma sát để mô tả tương tác giữa các bề mặt. Bài học dùng khối đồ chơi trượt trên mặt bàn và vật thể rơi tự do trong môi trường mô phỏng, không mô phỏng thiết bị ngoài đời.

## 1. Chọn mô hình trước khi chọn con số

Ta giới hạn bài toán chính như sau:

- Vật là một khối cứng có khối lượng không đổi, chỉ chuyển động tịnh tiến theo trục ngang `x`.
- Mặt bàn phẳng, nằm ngang, đứng yên; khối không rời bàn, không quay và không lật.
- Lực điều khiển nằm ngang và đi qua khối tâm.
- Trọng lực đều, bỏ qua lực cản không khí; ma sát được xấp xỉ bằng mô hình khô Coulomb.
- Mỗi bước mô phỏng nhận một lực điều khiển không đổi trong bước ấy.

Đây là mô hình học tập, không phải một bộ giải vật lý đa năng. Những giả định này cho phép tính phản lực của bàn bằng độ lớn trọng lực và phân tích ma sát theo một chiều. Nếu chuyển sang sườn dốc, bàn đang gia tốc hoặc khối có thể bay lên, phải thay đổi mô hình thay vì giữ nguyên công thức cũ.

### Hệ đơn vị và chiều dương

Trong phần tính toán, dùng mét, giây và kilôgam. Chọn chiều phải là `+x`; khi xét rơi tự do, chọn chiều lên là `+y`.

| Đại lượng | Ký hiệu | Đơn vị | Ý nghĩa trong mã |
|---|---|---|---|
| Vị trí | `x` | m | Vật đang ở đâu |
| Vận tốc | `v` | m/s | Vị trí đổi nhanh thế nào, có dấu chỉ chiều |
| Gia tốc | `a` | m/s² | Vận tốc đổi nhanh thế nào |
| Khối lượng | `m` | kg | Mức quán tính đối với chuyển động tịnh tiến |
| Lực | `F` | N = kg·m/s² | Tác dụng làm biến đổi động lượng theo thời gian |
| Xung lực | `J` | N·s = kg·m/s | Tổng tác dụng của lực trong một khoảng thời gian |
| Hệ số ma sát | `μ` | Không có đơn vị | Tham số của cặp bề mặt trong mô hình |

`v = -2 m/s` không có nghĩa là “chậm hơn 0”; nó có nghĩa vật đang đi sang trái với tốc độ `2 m/s`. Tương tự, một gia tốc âm có thể làm vật đi sang phải chậm lại hoặc làm vật đi sang trái nhanh hơn.

Nếu hình ảnh dùng `100 pixel = 1 m`, giữ `x` theo mét rồi đổi ở lớp vẽ: `screenX = originX + 100 * x`. Đừng đổi riêng vị trí sang pixel nhưng để gia tốc, kích thước và vận tốc theo một hệ đơn vị khác mà không quy đổi. Trong engine 2D, đơn vị tọa độ và ý nghĩa của tham số có thể khác ví dụ này; phải kiểm tra quy ước của engine.

## 2. Khối lượng không phải trọng lượng

Khối lượng `m` xuất hiện trong quan hệ giữa tổng lực và gia tốc. Với cùng một tổng lực, vật có khối lượng lớn hơn thay đổi vận tốc chậm hơn. Khối lượng không tự sinh ra lực kéo chậm vật và cũng không phải là giá trị tốc độ tối đa.

Trọng lực là một lực. Trong một trường trọng lực đều:

```text
F_gravity = m * g_vector
```

Với quy ước chiều lên dương, `g_vector = (0, -9.81) m/s²`. Một vật `2 kg` có lực trọng trường hướng xuống với độ lớn `19.62 N`. Đổi môi trường sang `g = 4 m/s²` thì khối lượng vẫn là `2 kg`, nhưng độ lớn lực trọng trường còn `8 N`. Phân biệt khối lượng và trọng lượng, cũng như đơn vị newton của lực, được trình bày trong [OpenStax: Mass and Weight](https://openstax.org/books/university-physics-volume-1/pages/5-4-mass-and-weight).

Trong các ví dụ số tiếp theo, ta chủ động chọn `g = 10 m/s²` để dễ kiểm tra bằng tay. Đây là tham số của thế giới trò chơi, không phải phát biểu rằng gia tốc trọng trường ở mọi nơi đều bằng 10.

### Vì sao vật nặng không tự rơi nhanh hơn?

Nếu chỉ có trọng lực, không có lực cản hay tiếp xúc:

```text
a = F_gravity / m = (m * g_vector) / m = g_vector
```

Hai khối đồ chơi `1 kg` và `4 kg`, cùng vị trí và vận tốc ban đầu, có cùng gia tốc rơi trong mô hình này. Sau `0.5 s` từ trạng thái nghỉ, với `g = 10`, cả hai có vận tốc `-5 m/s` và độ dời `-1.25 m` theo nghiệm liên tục.

Nếu một trò chơi cho khối nặng rơi nhanh hơn để tạo cảm giác, đó là một luật thiết kế bổ sung, chẳng hạn khác `gravityScale` hoặc khác lực cản. Không nên giải thích nó như hệ quả tự động của việc tăng khối lượng.

### Khối lượng bằng không trong mã

Với vật động thông thường, yêu cầu `m > 0` và hữu hạn trước khi tính `1 / m`. Không truyền `m = 0` vào công thức rồi hy vọng nó tự biến thành tường. Engine thường có loại vật tĩnh hoặc quy ước nội bộ riêng; vật tĩnh không được định nghĩa bằng phép chia cho không trong mã gameplay.

Khối lượng cũng khác mật độ. Nếu engine tính khối lượng từ hình dạng và mật độ, đổi kích thước có thể làm đổi khối lượng. Không nên vừa giả định khối lượng cố định vừa thay hình dạng mà bỏ qua cơ chế cập nhật của engine.

## 3. Lực gây gia tốc, không trực tiếp ấn định vận tốc

Với khối lượng không đổi trong hệ quy chiếu quán tính, định luật II Newton cho chuyển động tịnh tiến là:

```text
F_net = sum(F_i)
a = F_net / m
```

Các lực được cộng như vector. Không cộng độ lớn rồi bỏ mất chiều. Một lực `+8 N` và một lực `-3 N` cho tổng lực `+5 N`, không phải `11 N`. Nội dung vật lý cốt lõi này được đối chiếu với [OpenStax: Newton's Second Law](https://openstax.org/books/university-physics-volume-1/pages/5-3-newtons-second-law).

Ví dụ không ma sát: khối `2 kg`, ban đầu đứng yên, chịu lực ngang `+6 N` trong `0.5 s`:

```text
a = 6 / 2 = 3 m/s²
Δv = a * 0.5 = 1.5 m/s
v_cuối = 1.5 m/s
Δx = 0.5 * a * 0.5² = 0.375 m
```

Nếu đổi sang `4 kg` nhưng giữ nguyên lực và thời gian, gia tốc và độ tăng vận tốc giảm một nửa. Nếu ngừng lực trong môi trường không ma sát, vật giữ vận tốc đang có. “Không có lực” không đồng nghĩa “vận tốc bằng không”.

### Sơ đồ lực của khối trên bàn

```text
                   N: phản lực của bàn
                   ↑
       ma sát  ← [ khối ] →  lực điều khiển
                   ↓
                  m*g
```

Ở đây `N` trong sơ đồ là độ lớn phản lực pháp tuyến, còn `N` sau một con số như `6 N` là ký hiệu đơn vị newton. Khi lập trình nên đặt tên `normalForce` để tránh nhập nhằng.

Khối không gia tốc theo phương đứng, không có lực đứng bổ sung, nên `normalForce = m*g`. Trọng lực vẫn tồn tại; nó được phản lực của bàn cân bằng theo phương đứng. Không phải “tắt trọng lực” thì khối mới nằm yên trên bàn.

Nếu khối không chạm bàn, phản lực bằng không và không có ma sát khô với bàn. Nếu khối nằm trên dốc, phản lực không còn mặc nhiên là `m*g`. Muốn giải một bài mới, hãy vẽ các lực trước, chọn trục sau, rồi mới thay số.

### Tác dụng tại đâu cũng quan trọng

Bài này đặt lực qua khối tâm để chỉ xét tịnh tiến. Trong vật rắn có quay, lực lệch khối tâm còn có thể gây mômen. Hai thao tác có cùng vector lực nhưng khác điểm đặt không nhất thiết cho cùng chuyển động tổng thể. Không cần viết bộ giải quay để học bài này, nhưng cũng không nên coi kết quả một chiều là mô tả đầy đủ của mọi lực trong 3D.

## 4. Xung lực: một thay đổi động lượng theo sự kiện

Động lượng tuyến tính của vật có khối lượng không đổi là `p = m*v`. Xung lực của tổng lực trong một khoảng thời gian bằng thay đổi động lượng:

```text
J = integral(F_net dt) = Δp
Δv = J / m
```

Nếu lực không đổi, `J = F_net * Δt`. Trong mô phỏng, một sự kiện ngắn có thể được lý tưởng hóa thành cập nhật tức thời `v += J/m`; vị trí không nhảy tức thời chỉ vì áp dụng xung lực. Đây là quan hệ xung lực–động lượng trong [OpenStax: Impulse and Collisions](https://openstax.org/books/university-physics-volume-1/pages/9-2-impulse-and-collisions).

Với khối `2 kg`, xung lực ngang `+4 N·s` làm vận tốc tăng ngay `2 m/s`. Nếu vật đang đi trái với `v = -3 m/s`, vận tốc mới là `-1 m/s`: sự kiện làm vật bớt đi trái, chưa đủ để đổi chiều.

| Ý định gameplay | Đại lượng tự nhiên | Cách áp dụng |
|---|---|---|
| Người chơi giữ nút đẩy khối | Lực | Tác dụng trong từng bước vật lý khi nút còn được giữ |
| Một miếng đệm tạo cú hích một lần cho đồ chơi | Xung lực | Tiêu thụ đúng một sự kiện rồi áp dụng một lần |
| Luôn muốn tăng vận tốc đúng `2 m/s` bất kể khối lượng | Độ đổi vận tốc, hoặc `J = m*2` | Nói rõ đây là luật điều khiển mong muốn |
| Vật tiếp tục trượt sau khi buông nút | Không còn lực đẩy | Giữ vận tốc hiện có, để các lực khác xử lý |

Hai vật nhận cùng `J` không có cùng `Δv` nếu khối lượng khác nhau. Muốn chúng nhận cùng `Δv`, phải tính xung lực theo từng khối lượng. “Khối nặng cũng nhảy cao như khối nhẹ” là một quyết định thiết kế có thể thực hiện có chủ ý, không phải lỗi vật lý nếu luật được xác định rõ.

### Hai lỗi thời gian thường gặp

**Nhân thời gian hai lần cho lực.** Khi tự tích phân, cần `v += F/m * dt`. Khi gọi một API nhận lực và tự tích phân bên trong engine, truyền `F`, không mặc nhiên truyền `F*dt`. Phải đọc hợp đồng API để biết mình đang cung cấp lực hay xung lực.

**Lặp một xung lực ở mọi khung hình.** Nếu xung lực `4 N·s` bị gọi 60 lần trong một giây, tổng xung lực là `240 N·s`, không còn là một cú hích `4 N·s`. Nếu số lần gọi phụ thuộc tốc độ vẽ, kết quả còn phụ thuộc thiết bị. Tài liệu [Godot 4.5: RigidBody2D](https://docs.godotengine.org/en/4.5/classes/class_rigidbody2d.html) phân biệt rõ các hàm `apply_central_force()` dùng theo bước vật lý với `apply_central_impulse()` dùng cho sự kiện một lần.

Một tín hiệu “nút đang giữ” và một sự kiện “nút vừa được nhấn” vì vậy phải được quản lý khác nhau. Với sự kiện, hàng đợi đầu vào cần bảo đảm mỗi sự kiện được tiêu thụ đúng một lần, kể cả khi một khung vẽ có nhiều bước vật lý.

## 5. Ma sát không chỉ là trừ một số khỏi vận tốc

Ma sát khô liên quan đến chuyển động tương đối tại chỗ tiếp xúc. Trong bài toán khối trượt trên bàn đứng yên, hướng trượt tương đối trùng với hướng vận tốc ngang của khối. Trên băng chuyền hoặc mặt sàn đang di chuyển, phải xét vận tốc tương đối với mặt sàn; lấy dấu của vận tốc thế giới một cách máy móc có thể cho sai hướng ma sát.

### 5.1. Ma sát nghỉ: đủ để cân bằng, nhưng có giới hạn

Khi hai bề mặt chưa trượt tương đối, độ lớn ma sát nghỉ thỏa:

```text
|F_static| <= μ_s * normalForce
```

Đây là một giới hạn trên, không phải giá trị luôn luôn đạt tới. Một khối đứng yên không bị đẩy ngang không cần tự nhiên nhận lực ma sát cực đại.

Với `m = 2 kg`, `g = 10 m/s²`, `μ_s = 0.4`:

```text
normalForce = 20 N
staticLimit = 0.4 * 20 = 8 N
```

- Đẩy `+3 N`: ma sát nghỉ có thể bằng `-3 N`, tổng lực ngang bằng 0.
- Đẩy `+6 N`: ma sát nghỉ có thể bằng `-6 N`, khối vẫn đứng yên.
- Đẩy `+10 N`: vượt giới hạn `8 N`, trạng thái đứng yên không còn được duy trì bằng ma sát nghỉ của mô hình.

Ở đúng ngưỡng `8 N`, mô hình trong bài chọn tiếp tục đứng yên nếu trước đó đã nghỉ. Trong tính toán số tổng quát, ngưỡng chuyển trạng thái còn chịu dung sai và cách giải tiếp xúc.

### 5.2. Ma sát trượt: chống lại trượt tương đối

Trong mô hình Coulomb đơn giản:

```text
|F_kinetic| = μ_k * normalForce
F_kinetic = -sign(v_relative) * μ_k * normalForce
```

Ta chọn `0 <= μ_k <= μ_s` cho bộ tham số của bài. Đây là mô hình gần đúng của cặp bề mặt, không mô tả mọi vật liệu hay mọi chế độ chuyển động. Định nghĩa, hướng và hai chế độ ma sát được đối chiếu với [OpenStax: Friction](https://openstax.org/books/university-physics-volume-1/pages/6-2-friction).

Giữ khối `2 kg` ở trên và chọn `μ_k = 0.3`, ma sát trượt có độ lớn `6 N`. Khi khối đang trượt sang phải:

| Lực điều khiển | Ma sát | Tổng lực | Kết quả ban đầu |
|---:|---:|---:|---|
| `+10 N` | `-6 N` | `+4 N` | Nhanh dần sang phải, `a = +2 m/s²` |
| `+6 N` | `-6 N` | `0 N` | Giữ vận tốc đang có |
| `0 N` | `-6 N` | `-6 N` | Chậm dần, `a = -3 m/s²` cho đến khi dừng |
| `-2 N` | `-6 N` | `-8 N` | Chậm dần nhanh hơn; khi dừng phải xét lại chế độ nghỉ |

Cùng lực `+6 N`, khối đang nghỉ có thể tiếp tục nghỉ, còn khối đang trượt có thể tiếp tục trượt đều. Trạng thái hiện tại là một phần của bài toán, không thể suy vận tốc chỉ từ lực điều khiển.

### 5.3. Không để ma sát tự đẩy vật qua vận tốc không

Nếu viết `v -= frictionAcceleration * dt` mà không xét dấu và thời điểm dừng, một vận tốc dương rất nhỏ có thể trở thành âm. Bước sau lại đổi chiều ma sát, tạo rung qua lại quanh zero.

Với khối chỉ chịu ma sát trượt trên mặt bàn, đặt `a_f = μ_k*g`. Nếu tốc độ đầu là `speed`, thời gian dừng là `speed/a_f` khi `a_f > 0`. Nếu thời gian dừng nằm trong bước đang xét, vật dừng ở thời điểm đó; phần còn lại của bước phải dùng trạng thái nghỉ, không tiếp tục lực ma sát theo hướng trượt cũ.

Khi còn lực điều khiển, không phải lúc nào cũng được kẹp vận tốc về 0 vĩnh viễn. Một lực đủ lớn theo chiều ngược lại có thể làm vật dừng rồi bắt đầu trượt ngược ngay trong cùng bước. Mã mẫu ở dưới tách bước tại thời điểm dừng để thể hiện trường hợp này.

### 5.4. Đừng đồng nhất ma sát, lực cản và damping

- Ma sát khô cần tiếp xúc với bề mặt; trong mô hình trượt đơn giản, độ lớn không tỉ lệ trực tiếp với tốc độ.
- Lực cản môi trường có thể phụ thuộc vận tốc tương đối với môi trường; luật cụ thể phải được chọn và ghi rõ.
- Damping là tham số suy giảm chuyển động của bộ mô phỏng. Nó có thể hoạt động cả khi vật không chạm mặt bàn, và công thức phụ thuộc engine.

Đặt damping lớn không tương đương với làm mặt sàn nhám hơn. Dùng cả hai mà không phân biệt dễ tạo một khối “dính trong không khí”. Tài liệu [Box2D: Simulation, phần Damping](https://box2d.org/documentation/md_simulation.html) phân biệt damping với ma sát tiếp xúc; khi tra cứu phiên bản khác, có thể tìm mục “Damping” trong cùng tài liệu.

Ví dụ quy ước suy giảm tự viết `v(t+dt) = v(t)*exp(-k*dt)` có `k` mang đơn vị `1/s`. Còn `v *= 0.98` sau mỗi khung vẽ không định nghĩa một thời gian suy giảm cố định: sau một giây, thiết bị vẽ nhiều khung hơn sẽ nhân nhiều lần hơn. Đây là một luật giảm tốc khác, không phải mô hình ma sát Coulomb.

## 6. Đưa các đại lượng vào vòng lặp cập nhật

Trong một mô phỏng tự viết, một thứ tự dễ kiểm soát là:

```text
Đọc lệnh của bước vật lý
→ Áp dụng các xung lực một lần của bước
→ Tập hợp lực và điều kiện tiếp xúc
→ Tính vận tốc, vị trí mới trong dt
→ Kiểm tra trạng thái hữu hạn và xuất dữ liệu cho lớp hiển thị
```

Sơ đồ dưới cụ thể hóa nhánh nghỉ/trượt cho **khối luôn nằm trên bàn ngang** của bài. Khi gặp thời điểm dừng, phải xét lại ngưỡng nghỉ cho phần thời gian còn lại trước khi quyết định có trượt ngược hay không.

```mermaid
flowchart TD
    A["Nhận lực giữ và sự kiện của tick"] --> B["Tiêu thụ xung lực đúng một lần"]
    B --> C["Tính phản lực từ giả định bàn ngang"]
    C --> D{"Khối đang nghỉ?"}
    D -->|Có| E{"Lực nằm trong ngưỡng nghỉ?"}
    E -->|Có| F["Cân bằng lực và giữ vị trí"]
    E -->|Không| G["Chọn hướng trượt và tính ma sát trượt"]
    D -->|Không| G
    G --> H{"Có dừng trong bước?"}
    H -->|Có| I["Đi tới lúc dừng và lấy thời gian còn lại"]
    I --> E
    H -->|Không| J["Tích phân đoạn chuyển động còn lại"]
    F --> K["Kiểm tra hữu hạn rồi xuất trạng thái để vẽ"]
    J --> K
```

Một phép tích phân thường dùng để minh họa là Euler bán ẩn:

```text
a = forceSum / mass
v_new = v_old + a * dt
x_new = x_old + v_new * dt
```

Nó khác Euler tường minh ở chỗ dùng vận tốc mới để cập nhật vị trí. Với gia tốc không đổi, công thức vị trí liên tục chính xác là `x_new = x_old + v_old*dt + 0.5*a*dt²`; đừng trộn kết quả hai phương pháp rồi cho rằng mọi sai khác đều là lỗi lực.

Chẳng hạn rơi tự do từ nghỉ trong `1 s`, `g = 10`, dùng Euler bán ẩn với `dt = 1/60 s` cho độ dời khoảng `-5.08333 m`, trong khi nghiệm liên tục là `-5 m`. Vận tốc cuối đều bằng khoảng `-10 m/s`; sai số vị trí giảm khi giảm bước thời gian. “Có `dt` trong công thức” không đồng nghĩa “nghiệm số chính xác với mọi `dt`”.

Bước vật lý cố định giúp các lần chạy so sánh có cùng lịch cập nhật. Nó không tự bảo đảm tính xác định tuyệt đối giữa mọi nền tảng, cũng không thay thế xử lý va chạm và dung sai đúng. Khi dùng engine, hãy làm việc trong vòng cập nhật vật lý mà engine cung cấp, không tự tích phân cùng một vật lần thứ hai trong vòng vẽ.

## 7. Ví dụ hoàn chỉnh: khối đồ chơi trên bàn ngang

**Kịch bản đầu-cuối:** Một nguyên mẫu chỉ có khối đồ chơi trên bàn ngang. Ca chính bắt đầu ở `x = 0 m`, `v = 0 m/s`, dùng `m = 2 kg`, `g = 10 m/s²`, `μ_s = 0.4`, `μ_k = 0.3` và bước `1/60 s`: đẩy `6 N` trong `1 s`, tăng lên `10 N` trong `1 s`, rồi buông trong `1 s`. Đầu ra là trạng thái đứng yên ở pha đầu, kết thúc pha đẩy mạnh tại `x = 1 m`, `v = 2 m/s`, và kết thúc pha buông tại `x = 5/3 m`, `v = 0`. Các ca kiểm tra bổ sung trong cùng chương trình khởi tạo khối riêng để kiểm chứng khối lượng, xung lực, đảo chiều và dữ liệu lỗi, không cộng dồn vào ca chính.

Đoạn JavaScript sau chạy bằng Node.js, không cần thư viện ngoài. Lưu nguyên khối mã thành `cart-demo.js` trong một thư mục học tập của bạn rồi chạy `node cart-demo.js`. Tên file này chỉ là gợi ý để người học chạy ví dụ, không phải một phần bắt buộc của dự án.

Mẫu cố ý dùng nghiệm gia tốc không đổi cho từng đoạn của bước, thay vì Euler. Khi vận tốc chạm zero, nó xử lý phần thời gian còn lại ở chế độ nghỉ hoặc trượt theo hướng mới. Cách này khả thi vì bài toán chỉ có một chiều, lực ngoài không đổi trong bước và phản lực đã biết; nó không thay thế bộ giải tiếp xúc nhiều vật.

```javascript
"use strict";

function finite(value, name) {
  if (!Number.isFinite(value)) {
    throw new Error(name + " phải là số hữu hạn");
  }
}

function makeCart({ mass, muS = 0.4, muK = 0.3, g = 10,
                    x = 0, v = 0 }) {
  for (const [name, value] of Object.entries({ mass, muS, muK, g, x, v })) {
    finite(value, name);
  }
  if (mass <= 0 || g < 0 || muK < 0 || muS < muK) {
    throw new Error("Cần mass > 0, g >= 0 và muS >= muK >= 0");
  }
  return { mass, muS, muK, g, x, v };
}

// j là xung lực theo trục x, đơn vị N.s. Không nhân thêm dt.
function applyImpulse(cart, j) {
  finite(j, "impulse");
  const nextV = cart.v + j / cart.mass;
  finite(nextV, "v sau xung lực");
  cart.v = nextV;
}

// Giải chuyển động từ trạng thái nghỉ trong thời gian h.
function startFromRest(cart, drive, h, normalForce) {
  if (Math.abs(drive) <= cart.muS * normalForce) {
    cart.v = 0; // Ma sát nghỉ cân bằng drive; vị trí không đổi.
    return;
  }
  const direction = Math.sign(drive);
  const a = (drive - direction * cart.muK * normalForce) / cart.mass;
  cart.x += 0.5 * a * h * h;
  cart.v = a * h;
}

// drive: N; dt: s. drive không đổi trong đúng một bước này.
function stepCart(cart, drive, dt) {
  finite(drive, "drive");
  finite(dt, "dt");
  finite(cart.x, "x");
  finite(cart.v, "v");
  if (dt <= 0) throw new Error("dt phải > 0");

  // Chỉ đúng do mặt bàn ngang, không có lực đứng bổ sung.
  const normalForce = cart.mass * cart.g;
  if (cart.v === 0) {
    startFromRest(cart, drive, dt, normalForce);
  } else {
    const oldV = cart.v;
    const friction = -Math.sign(oldV) * cart.muK * normalForce;
    const a = (drive + friction) / cart.mass;
    const stopping = oldV * a < 0;
    const stopTime = stopping ? -oldV / a : Infinity;

    if (stopTime <= dt) {
      // Đi đúng đến lúc dừng, không kéo ma sát cũ qua zero.
      cart.x += oldV * stopTime + 0.5 * a * stopTime * stopTime;
      cart.v = 0;
      // Nếu lực vẫn đủ lớn, có thể bắt đầu trượt ngược chiều.
      startFromRest(cart, drive, dt - stopTime, normalForce);
    } else {
      cart.x += oldV * dt + 0.5 * a * dt * dt;
      cart.v = oldV + a * dt;
    }
  }
  finite(cart.x, "x sau bước");
  finite(cart.v, "v sau bước");
}

function advance(cart, drive, steps, dt = 1 / 60) {
  for (let i = 0; i < steps; i++) stepCart(cart, drive, dt);
}

function near(actual, expected, name, tolerance = 1e-9) {
  if (Math.abs(actual - expected) > tolerance) {
    throw new Error(name + ": nhận " + actual + ", cần " + expected);
  }
}

// 1. Cùng lực nhưng khác khối lượng, không ma sát.
const light = makeCart({ mass: 1, muS: 0, muK: 0 });
const heavy = makeCart({ mass: 2, muS: 0, muK: 0 });
advance(light, 6, 30); // 0.5 s
advance(heavy, 6, 30);
near(light.v, 3, "v khối nhẹ");
near(heavy.v, 1.5, "v khối nặng");
near(heavy.x, 0.375, "x khối nặng");

// 2. Cú hích một lần: không cần chờ một bước mới đổi vận tốc.
const pushed = makeCart({ mass: 2 });
applyImpulse(pushed, 4);
near(pushed.v, 2, "xung lực");
near(pushed.x, 0, "x chưa đổi khi chỉ áp xung lực");

// 3. Lực 6 N chưa vượt ma sát nghỉ cực đại 8 N.
const cart = makeCart({ mass: 2 });
advance(cart, 6, 60);
near(cart.x, 0, "đứng yên");
near(cart.v, 0, "v khi chưa vượt ngưỡng");

// 4. Lực 10 N thắng ma sát trượt 6 N: a = 2 m/s².
advance(cart, 10, 60);
near(cart.x, 1, "x sau 1 s đẩy mạnh");
near(cart.v, 2, "v sau 1 s đẩy mạnh");
console.log("Sau đẩy: x=" + cart.x.toFixed(6) + ", v=" + cart.v.toFixed(6));

// 5. Buông lực: mất 2/3 s để dừng, đi thêm 2/3 m.
advance(cart, 0, 60);
near(cart.x, 5 / 3, "x khi dừng");
near(cart.v, 0, "không rung quanh zero");
console.log("Sau buông: x=" + cart.x.toFixed(6) + ", v=" + cart.v.toFixed(6));

// 6. Kiểm tra một bước chứa cả dừng và đảo chiều có chủ ý.
const reverse = makeCart({ mass: 2, v: 1 });
stepCart(reverse, -10, 0.5);
near(reverse.v, -0.75, "v sau đảo chiều");
near(reverse.x, -0.078125, "x sau đảo chiều");

// 7. Cùng tổng thời gian, lực không đổi: chia bước khác nhau.
const coarse = makeCart({ mass: 2 });
const fine = makeCart({ mass: 2 });
advance(coarse, 10, 30, 1 / 30);
advance(fine, 10, 120, 1 / 120);
near(coarse.v, fine.v, "v khi đổi độ chia bước");
near(coarse.x, fine.x, "x khi đổi độ chia bước");

// 8. Khối lượng không hợp lệ phải bị từ chối.
let rejected = false;
try { makeCart({ mass: 0 }); } catch (_) { rejected = true; }
if (!rejected) throw new Error("Đã chấp nhận mass = 0");
console.log("8 nhóm kiểm tra: PASS");
```

Kết quả hiển thị mong đợi:

```text
Sau đẩy: x=1.000000, v=2.000000
Sau buông: x=1.666667, v=0.000000
8 nhóm kiểm tra: PASS
```

### Đọc lại các quyết định trong mã

1. **Chặn cấu hình vô nghĩa trước khi mô phỏng.** `makeCart()` kiểm tra tham số lúc khởi tạo. Sau đó, ví dụ coi `mass`, `muS`, `muK`, `g` là cấu hình không bị sửa trực tiếp. Trong hệ thống cho phép đổi vật liệu hoặc khối lượng giữa lúc chạy, hãy cung cấp hàm cập nhật có kiểm tra thay vì sửa tùy ý các trường đó. Nhờ vậy, phép chia khối lượng không âm thầm sinh trạng thái không hữu hạn.

2. **Tách sự kiện khỏi chuyển động theo thời gian.** `applyImpulse()` không làm thay đổi vị trí ngay. Phần chuyển động xảy ra trong các bước tiếp theo; nếu bước ấy có ma sát, vận tốc sẽ giảm sau cú hích. Vì vậy, đo `v` ngay sau xung lực và đo `v` sau cả một bước là hai thời điểm khác nhau; tách hai phép đo giúp chẩn đoán đúng nguồn sai lệch.

3. **Dùng ngưỡng nghỉ thay vì một lực cố định.** `startFromRest()` không “thêm ma sát bằng 8 N”. Nó kiểm tra khả năng cân bằng lực. Nếu lực nằm trong giới hạn, tổng lực ngang được xem bằng 0. Nếu vượt giới hạn, chuyển sang ma sát trượt với dấu phù hợp. Lựa chọn này giữ khối đứng yên khi bị đẩy nhẹ và không tự tạo chuyển động khi không bị đẩy.

4. **Xử lý biên dừng bên trong bước.** Nhánh `stopTime <= dt` chia thời gian thành hai đoạn. Trong kiểm tra đảo chiều, ban đầu `v = +1`, lực đẩy `-10 N` và ma sát `-6 N`, nên gia tốc là `-8 m/s²`; vật dừng sau `0.125 s`, đi được `0.0625 m`. Còn `0.375 s`, lực `-10 N` vượt ngưỡng nghỉ; ma sát nay hướng phải, gia tốc là `-2 m/s²`. Vận tốc cuối `-0.75 m/s`, vị trí cuối `-0.078125 m`. Dấu của ma sát đổi do hướng trượt đổi, không do tên nút điều khiển. Nếu dừng đúng cuối bước, thời gian còn lại bằng 0 nên không có chuyển động bổ sung.

5. **Đối chiếu nhiều độ chia bước nhưng giới hạn kết luận.** Nhóm kiểm tra chia bước cho kết quả gần như nhau vì mẫu giải chính xác từng đoạn với dữ kiện không đổi; sai khác còn lại là làm tròn số thực. Không được suy từ đó rằng mọi engine, mọi hệ lực hoặc mọi lịch đầu vào đều cho cùng kết quả ở `30 Hz` và `120 Hz`. Nếu một lực đổi giữa bước, thời điểm thay đổi ấy phải được biểu diễn rõ trong lịch mô phỏng.

### Những gì mẫu chưa làm

Mẫu không có hình dạng va chạm, phát hiện tiếp xúc, nhiều khối đè nhau, độ nảy, quay, nghiêng, băng chuyền, lực cản không khí hoặc xử lý mạng. `normalForce = mass*g` được biết trước nhờ giả định mặt bàn. Mã kiểm tra hữu hạn là hàng rào chẩn đoán cho ví dụ, không phải chiến lược phục hồi mọi trạng thái tràn số.

Muốn mở rộng thành trò chơi nhiều vật, đừng thêm từng phép kẹp vị trí rồi gọi đó là bộ giải vật rắn hoàn chỉnh. Hãy chọn engine phù hợp và giữ phần gameplay tập trung vào ý định lực, xung lực và tham số vật liệu.

## 8. Chuyển hiểu biết sang engine mà không áp dụng hai lần

Một engine vật lý thường có trạng thái vật, bộ tích lũy lực, trọng lực của thế giới và bộ giải tiếp xúc. Bạn cung cấp dữ liệu, engine tính chuyển động. Không vừa để trọng lực của engine hoạt động vừa cộng `m*g` bằng tay trừ khi chủ ý cần thêm một lực trọng trường khác.

Khi tích hợp một API thực tế, kiểm tra các điểm sau:

1. **Loại vật:** vật động có chịu lực không, hay đây là vật điều khiển vị trí/nhân vật kinematic?
2. **Hợp đồng hàm:** tham số là lực, xung lực, gia tốc hay độ đổi vận tốc? Engine có tự nhân thời gian và chia khối lượng không?
3. **Vòng đời lực:** lời gọi chỉ tác dụng ở bước hiện tại, hay cộng vào một lực thường trực cho đến khi xóa?
4. **Điểm đặt và hệ tọa độ:** vector ở hệ thế giới hay hệ vật; lực có đi qua khối tâm không?
5. **Trọng lực và damping:** có giá trị mặc định, hệ số theo từng vật hoặc nhiều nguồn cùng tác dụng không?
6. **Ma sát vật liệu:** engine ghép vật liệu hai bề mặt như thế nào; có phân biệt tham số nghỉ và trượt hay dùng một cơ chế xấp xỉ khác?
7. **Vật ngủ:** trạng thái nghỉ tối ưu hiệu năng có cần được đánh thức theo hợp đồng API không?

Ví dụ, Godot 4.5 có cả hàm áp lực theo bước và hàm cộng lực thường trực; nhầm hai loại sẽ khiến lực tích lũy ngoài ý muốn. Với cùng engine, sửa transform hoặc vận tốc liên tục cũng không tương đương để một vật động phản ứng với lực. Đối chiếu [tài liệu RigidBody2D của đúng phiên bản](https://docs.godotengine.org/en/4.5/classes/class_rigidbody2d.html) trước khi triển khai.

Box2D mô tả ma sát theo tiếp xúc và có cơ chế kết hợp hệ số của hai bề mặt. Do đó, một giá trị ma sát trên riêng khối chưa đủ để kết luận nó sẽ trượt thế nào trên mọi nền. Xem [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html), đặc biệt các mục lực, xung lực, damping và ma sát. Ví dụ JavaScript ở trên không gọi các API này và không giả định chúng có cùng bộ giải hay cùng tham số.

## 9. Thiết kế cảm giác chơi bằng đại lượng đo được

Muốn khối “nặng hơn” có thể mang nhiều ý khác nhau. Hãy đổi mong muốn mơ hồ thành tiêu chí trước khi chỉnh tham số.

| Mong muốn | Câu hỏi đo được | Hướng thử có chủ ý |
|---|---|---|
| Khối khó khởi động | Với lực giữ cố định, bao lâu mới đạt vận tốc mục tiêu? | Đổi khối lượng hoặc lực điều khiển; xét cả ngưỡng ma sát nghỉ |
| Mặt bàn trơn hơn | Từ cùng vận tốc ban đầu, khối đi thêm bao xa sau khi buông? | Giảm ma sát trượt của cặp tiếp xúc |
| Khối rơi nhanh hơn | Thời gian rơi qua cùng độ cao là bao nhiêu? | Đổi trường trọng lực hoặc luật rơi, không tăng khối lượng một cách vô cớ |
| Một cú hích dễ dự đoán | Ngay sau sự kiện, `Δv` bằng bao nhiêu? | Chọn cố định `J` hoặc cố định `Δv` và ghi rõ lựa chọn |
| Thao tác không phụ thuộc tốc độ vẽ | Cùng chuỗi lệnh theo tick có cho sai số trong ngưỡng chấp nhận? | Tách bước vật lý khỏi vẽ và tiêu thụ sự kiện đúng một lần |

Với khối chỉ trượt do ma sát trên mặt bàn, gia tốc chậm dần có độ lớn `μ_k*g`, không phụ thuộc khối lượng vì `m` triệt tiêu. Thời gian dừng từ tốc độ `v0 > 0` là `v0/(μ_k*g)` và quãng đường dừng là `v0²/(2*μ_k*g)` khi `μ_k*g > 0`. Nếu gấp đôi tốc độ ban đầu, quãng đường dừng tăng bốn lần trong mô hình ấy. Khi `μ_k = 0`, không dùng công thức chia này: không có lực khác thì vật không tự dừng.

Trong trò chơi nhiều người, cùng một sự kiện xung lực có thể bị nhận hoặc xử lý lặp nếu không có quy tắc xác thực và chống trùng. Vật lý đúng công thức chưa đủ để bảo đảm hành vi mạng đúng. Bài này không xây giao thức mạng; điều cần giữ là phân biệt “trạng thái giữ nút” với “một sự kiện đã tiêu thụ”.

## 10. Quan sát để tìm lỗi thay vì đoán

Khi thử nghiệm, ghi theo từng tick một tập nhỏ dữ liệu: thời gian mô phỏng, lực điều khiển, số sự kiện xung lực, khối lượng, vận tốc trước/sau và chế độ nghỉ/trượt. Không cần in mọi vật ở mọi khung hình nếu điều đó làm chậm chương trình.

| Hiện tượng | Điều cần kiểm tra đầu tiên |
|---|---|
| Vật nặng rơi nhanh hơn dù chỉ có trọng lực đều | Có nhân khối lượng khi cộng gia tốc không; có khác lực cản, gravity scale hay thời điểm bắt đầu không? |
| Tốc độ tăng khi bật màn hình tần số cao | Lực hoặc xung lực có bị áp theo khung vẽ thay vì lịch vật lý không? |
| Khối chưa bị đẩy mà tự trôi | Ma sát nghỉ có bị áp bằng giá trị cực đại theo một hướng tùy ý không? |
| Khối rung trái phải lúc dừng | Ma sát trượt có đi qua zero mà không đổi chế độ không? |
| Buông nút rồi lực đẩy vẫn tăng | Có gọi lặp API cộng lực thường trực hoặc quên xóa lực giữ không? |
| Khối không chịu lực như dự đoán | Có đang sửa vận tốc/transform sau bộ giải, dùng sai loại vật hoặc chưa xử lý trạng thái ngủ không? |
| Đổi kích thước làm phản ứng khác hẳn | Khối lượng hoặc mômen quán tính có được engine tính lại từ mật độ không? |

Mỗi lần chỉ thay một nhóm giả thuyết. Ví dụ, để kiểm tra quan hệ `F/m`, tạm dùng bài toán không ma sát và không va chạm; nếu giữ nhiều nguồn lực ẩn, kết quả đo sẽ không kiểm tra riêng được khối lượng.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tăng khối lượng để mong khối rơi nhanh hơn trong cùng trường đều | `m` triệt tiêu trong `a = m*g/m`; thay đổi đó không tạo khác biệt rơi khi chỉ có trọng lực | Giữ phép tính `a = g`; nếu thiết kế cần nhịp rơi khác, thay tham số trọng lực có chủ ý và ghi rõ luật |
| Truyền `F*dt` vào API đã nhận lực và tự tích phân | Thời gian bị tính hai lần, độ đổi vận tốc nhỏ sai và phụ thuộc bước | Tra hợp đồng hàm; truyền `F` cho API nhận lực, hoặc tự tính `F/m*dt` khi chính mã của bạn tích phân |
| Áp cùng cú hích ở mọi khung vẽ hoặc nhân `J` thêm `dt` | Sự kiện bị lặp hoặc sai đơn vị, khiến tổng đổi vận tốc không còn bằng `J/m` | Tiêu thụ một sự kiện đúng một lần tại tick vật lý; cập nhật `v += J/m` không nhân thêm thời gian |
| Gán ma sát nghỉ luôn bằng `μ_s*N` | Khối có thể tự trôi hoặc chịu tổng lực sai dù lực đẩy còn nhỏ | Khi đang nghỉ và `abs(drive) <= μ_s*N`, dùng ma sát `-drive`; chỉ chuyển chế độ khi vượt ngưỡng |
| Trừ ma sát theo hướng cũ cho toàn bộ bước chứa thời điểm dừng | Vận tốc vượt zero, tạo rung hoặc đảo chiều không có nguồn lực | Tính thời điểm dừng, đi đến đó rồi xét lại ma sát nghỉ và lực điều khiển trong phần thời gian còn lại |
| Dùng `N = m*g` trên mọi mặt hoặc áp ma sát bàn khi không tiếp xúc | Bỏ qua hình học và các lực đứng, nên ngưỡng ma sát không còn đúng | Chỉ dùng công thức của mẫu trong giả định bàn ngang; ở mô hình khác, xác định tiếp xúc và phản lực bằng mô hình phù hợp hoặc bộ giải engine |
| Vừa tự tích phân vừa để engine cập nhật cùng vật | Trọng lực, lực hoặc vị trí bị cập nhật hai lần; kết quả khó đối chiếu | Chọn một nơi sở hữu trạng thái: mẫu tự viết hoặc bộ giải engine; với engine chỉ cung cấp đầu vào theo đúng API |

## Bài thực hành

Các bài sau độc lập, không cộng dồn trạng thái giữa các bài. Dùng mô hình vật khối lượng không đổi và cùng quy ước dấu như phần lý thuyết.

### Bài 1: Phân biệt lực với vận tốc

Một khối `3 kg` trên mặt phẳng không ma sát có `v0 = -1 m/s`. Lực ngang `+6 N` tác dụng đều trong `0.5 s`.

1. Tính gia tốc, vận tốc cuối và độ dời trong khoảng đó.
2. Khi lực ngừng, vận tốc có tự trở lại `-1 m/s` không?
3. Trong mô hình này, nếu tiếp tục không có lực thì vật làm gì?

### Bài 2: Một xung lực, hai khối lượng

Hai khối có khối lượng `1 kg` và `4 kg`, ban đầu đứng yên, cùng nhận một xung lực `+4 N·s`. Chưa xét thời gian chuyển động sau sự kiện và chưa xét ma sát.

1. Vận tốc ngay sau sự kiện của mỗi khối là bao nhiêu?
2. Muốn cả hai cùng nhận `Δv = +3 m/s`, cần xung lực bao nhiêu cho từng khối?
3. Vì sao không nhân thêm `dt` vào những xung lực vừa tính?

### Bài 3: Ngưỡng ma sát và dừng lại

Khối `2 kg` nằm trên bàn ngang, `g = 10 m/s²`, `μ_s = 0.4`, `μ_k = 0.3`.

1. Từ trạng thái nghỉ, lực `+7 N` có làm khối trượt không? Ma sát thực tế khi ấy bằng bao nhiêu?
2. Nếu khối đã trượt sang phải với `v0 = 3 m/s`, rồi không còn lực ngang nào ngoài ma sát, mất bao lâu và đi thêm bao xa để dừng?
3. Nếu hệ số ma sát trượt bằng 0, câu trả lời có còn hữu hạn không?

### Bài 4: Tìm lỗi trong luật cập nhật

Một người viết ba dòng sau cho mỗi khung vẽ:

```text
velocity += impulse / mass * frameDelta
velocity -= 0.2
position += velocity
```

Hãy chỉ ra ít nhất bốn điều chưa rõ hoặc sai về đại lượng, thời gian, dấu, điều kiện tiếp xúc và số lần áp sự kiện. Viết lại luồng xử lý bằng lời cho một khối nhận cú hích một lần rồi trượt trên bàn. Không cần đoán một engine cụ thể.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Gia tốc `+2 m/s²`; vận tốc cuối `0 m/s`. Độ dời `(-1)*0.5 + 0.5*2*0.5² = -0.25 m`. Vật đã đi sang trái rồi dừng ở cuối khoảng. Ngừng lực không khôi phục vận tốc cũ; trong mô hình không có lực tiếp theo, vật giữ vận tốc 0 ở vị trí mới.

**Bài 2.** Vận tốc lần lượt `+4 m/s` và `+1 m/s`. Để cùng tăng `3 m/s`, cần `3 N·s` và `12 N·s`. Xung lực đã bao hàm tích phân lực theo thời gian; quan hệ cần dùng là `Δv = J/m`, không phải `J*dt/m`.

**Bài 3.** Phản lực `20 N`, giới hạn nghỉ `8 N`. Lực `7 N` chưa làm khối khởi trượt theo mô hình; ma sát thực tế `-7 N`. Khi đang trượt với `3 m/s` và buông lực, gia tốc `-3 m/s²` cho tới lúc dừng; thời gian `1 s`, quãng đường `1.5 m`. Nếu ma sát trượt bằng 0 và không có lực ngang khác, vật tiếp tục chuyển động đều; không có thời gian dừng hữu hạn do ma sát.

**Bài 4.** Dòng đầu dùng sai đơn vị vì nhân thêm thời gian vào xung lực; nếu chạy mỗi khung thì sự kiện bị lặp. Dòng hai không xét `dt`, khối lượng, chiều vận tốc, phản lực hay tiếp xúc; nó có thể tự đẩy vật sang trái. Dòng ba thiếu `dt` nếu vị trí tính bằng mét và vận tốc tính bằng m/s. Luồng thay thế: nhận sự kiện vào hàng đợi, tiêu thụ một lần ở tick vật lý để đổi vận tốc bằng `J/m`, xác định tiếp xúc và chế độ ma sát, tích phân chuyển động trong `dt`, xử lý dừng mà không để ma sát tự đảo chiều, rồi dùng trạng thái đó để hiển thị.

</details>

## Câu hỏi tự kiểm tra

1. Một vật có vận tốc âm nhưng gia tốc dương có nhất thiết đang đi sang phải không? Đại lượng nào cho biết hướng chuyển động tức thời?
2. Vì sao hai khối khác khối lượng có thể rơi cùng gia tốc nhưng chịu trọng lực khác nhau?
3. Nếu tổng lực ngang bằng 0, có thể kết luận khối đang đứng yên không? Vì sao?
4. Vì sao không thể thay trực tiếp hệ số ma sát tiếp xúc bằng một giá trị damping rồi coi đó là cùng mô hình?
5. Khi dùng cùng một engine, tại sao phải phân biệt hàm áp lực trong một bước và hàm cộng lực thường trực?
6. Bước vật lý cố định có bảo đảm mọi nền tảng cho trạng thái giống nhau tuyệt đối không? Cần giữ yếu tố nào nhất quán khi so sánh hai lần chạy?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Dấu của vận tốc quyết định hướng chuyển động tức thời; vận tốc âm nghĩa là đang đi trái, còn gia tốc dương làm vận tốc tăng về phía dương và có thể chỉ đang hãm chuyển động trái.
2. Trọng lực có độ lớn `m*g`, nhưng khi chia tổng lực đó cho khối lượng, gia tốc còn `g`. Kết luận cần cùng trường đều và bỏ qua lực cản, tiếp xúc cùng các lực khác.
3. **Không.** Tổng lực bằng 0 cho gia tốc bằng 0 trong mô hình khối lượng không đổi; khối giữ vận tốc hiện có, có thể bằng 0 hoặc khác 0.
4. Ma sát khô gắn với tiếp xúc, phản lực và chế độ nghỉ/trượt; damping là luật suy giảm do bộ mô phỏng quy định, có thể vẫn tác dụng ngoài tiếp xúc. Thay tùy ý sẽ đổi cả điều kiện tác dụng lẫn quy luật chuyển động.
5. Hàm cho một bước phải được cấp lại khi cần tiếp tục lực, còn hàm cộng lực thường trực giữ tác dụng đến khi xóa. Gọi lặp hàm thứ hai có thể tích lũy lực ngoài ý muốn; vì thế cần kiểm tra vòng đời lực trong hợp đồng API.
6. **Không.** Bước cố định chỉ là một điều kiện giúp so sánh; vẫn có khác biệt làm tròn, thứ tự xử lý hoặc bộ giải. Cần cùng cấu hình, trạng thái đầu, lịch lực theo tick, sự kiện đã chống trùng và dung sai đo trước khi đối chiếu.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ vật chỉ tịnh tiến trên bàn ngang, không quay, không rời bàn và lực giữ không đổi trong từng bước.
- [ ] Dùng nhất quán mét, giây, kilôgam và chiều dương; chỉ đổi sang pixel tại lớp hiển thị.
- [ ] Từ chối khối lượng không dương, số không hữu hạn, hệ số âm và `dt <= 0` trong dữ liệu của mẫu.
- [ ] Kiểm chứng trường hợp không ma sát: cùng lực thì gia tốc tỉ lệ nghịch khối lượng; ngừng lực thì giữ vận tốc.
- [ ] Đo vận tốc ngay sau xung lực và xác nhận `Δv = J/m`, không đổi vị trí tức thời hoặc tiêu thụ lại sự kiện.
- [ ] Thử lực thấp hơn, đúng và cao hơn ngưỡng ma sát nghỉ; hai ca đầu giữ nguyên trạng thái nghỉ theo quy ước bài.
- [ ] Thử khối trượt cả hai chiều, dừng giữa bước và dừng đúng cuối bước; không có rung hoặc đảo chiều chỉ do ma sát.
- [ ] Thử lực ngược đủ lớn để khối dừng rồi trượt ngược, đồng thời kiểm tra dấu ma sát sau khi đổi hướng.
- [ ] Chạy đủ 8 nhóm kiểm tra và so ba dòng đầu ra với kết quả công bố; dùng dung sai số thay vì so chuỗi số thực tùy ý.
- [ ] Khi tích hợp engine, xác định duy nhất nơi sở hữu trạng thái, vòng đời lực, nguồn trọng lực và cách ghép ma sát trước khi tinh chỉnh cảm giác chơi.

## 11. Điều cần giữ lại

Khối lượng trả lời “cùng một tổng lực hoặc xung lực sẽ đổi vận tốc mạnh đến đâu”, không trả lời “vật tự chạy nhanh bao nhiêu”. Trọng lực là lực `m*g`, còn gia tốc rơi tự do trong trường đều là `g`. Lực được tích lũy theo thời gian; xung lực được áp theo sự kiện. Ma sát nghỉ có giới hạn và ma sát trượt chống lại trượt tương đối tại tiếp xúc.

Khi một chuyển động không đúng dự đoán, quay về bốn câu hỏi: đang cộng những lực nào, chúng có đúng đơn vị và chiều không, tác dụng trong bao lâu, và mô hình tiếp xúc có còn đúng giả định không? Trả lời được bốn câu ấy thường hữu ích hơn việc tăng một tham số “độ nặng” chung chung.

## Tài liệu tham khảo

- [OpenStax — University Physics Volume 1, 5.3 Newton's Second Law](https://openstax.org/books/university-physics-volume-1/pages/5-3-newtons-second-law): Tra quan hệ tổng lực, khối lượng và gia tốc, cùng cách xác định lực ngoài tác dụng lên hệ.
- [OpenStax — University Physics Volume 1, 5.4 Mass and Weight](https://openstax.org/books/university-physics-volume-1/pages/5-4-mass-and-weight): Đối chiếu khối lượng, trọng lượng, đơn vị newton và gia tốc rơi khi bỏ qua lực cản.
- [OpenStax — University Physics Volume 1, 6.2 Friction](https://openstax.org/books/university-physics-volume-1/pages/6-2-friction): Tra mô hình ma sát nghỉ, ma sát trượt và hướng tương tác giữa các bề mặt tiếp xúc.
- [OpenStax — University Physics Volume 1, 9.2 Impulse and Collisions](https://openstax.org/books/university-physics-volume-1/pages/9-2-impulse-and-collisions): Tra tích phân lực theo thời gian và định lý xung lực–động lượng; bài này chỉ áp dụng quan hệ ấy cho cú hích khối đồ chơi.
- [Godot Engine 4.5 — RigidBody2D](https://docs.godotengine.org/en/4.5/classes/class_rigidbody2d.html): Kiểm tra hợp đồng `apply_central_force()`, `apply_central_impulse()`, lực thường trực và quyền cập nhật trạng thái vật động; không trộn với phiên bản khác.
- [Box2D — Simulation](https://box2d.org/documentation/md_simulation.html): Tra các mục Forces and Impulses, Damping và Friction để phân biệt lực, xung lực, suy giảm và ma sát tiếp xúc; đối chiếu phiên bản trước khi dùng API.
