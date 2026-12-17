# Phối cảnh, trực giao và các thông số camera

> **Trọng tâm bài học:** phân biệt phép chiếu phối cảnh với trực giao và tính tác động của FOV, aspect, near/far đến khung hình. **Nguyên tắc cốt lõi:** chốt hệ tọa độ, đơn vị và viewport trước khi tính; vị trí/hướng camera, phép chiếu và khả năng một vật thật sự được nhìn thấy là những vấn đề liên quan nhưng không đồng nhất.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vị trí/hướng camera với phép chiếu của camera.
- Giải thích vì sao phối cảnh làm vật xa nhỏ đi, còn trực giao không làm vậy.
- Tính vùng nhìn từ FOV, khoảng cách và tỷ lệ khung hình.
- Đặt vùng trực giao bằng đơn vị thế giới và đổi sang kích thước pixel.
- Chọn `near`, `far`, cách xử lý resize và chính sách đóng khung phù hợp.
- Phân biệt di chuyển camera, đổi FOV, đổi zoom trực giao và phóng to ảnh sau kết xuất.
- Chẩn đoán vật biến mất, hình bị kéo giãn, cạnh nhấp nháy và điểm giao diện chiếu sai.
- Viết kiểm tra số học cho phép chiếu trước khi kiểm tra hình ảnh trong engine.

## 1. Bối cảnh và kiến thức đầu vào

Một khối lập phương không đổi kích thước trong thế giới nhưng vẫn có thể lớn lên trên màn hình khi camera tiến lại gần. Cũng chính khối đó, dưới một camera khác, giữ nguyên kích thước dù camera lùi rất xa. Sự khác biệt nằm ở **phép chiếu**, không phải ở hình học hay hệ thống vật lý.

Trong một nguyên mẫu trò chơi, camera là một phần của luật cung cấp thông tin cho người chơi. Camera quyết định người chơi thấy bao nhiêu bàn chơi, ước lượng khoảng cách ra sao và có nhận ra một vật bị che khuất hay không. Chọn phép chiếu và các thông số camera vì thế vừa là bài toán hình học, vừa là quyết định thiết kế trải nghiệm.

Bài này thuộc phần Đồ họa 3D của nền tảng phát triển trò chơi. Ta xây dựng một mô hình camera đủ rõ để áp dụng vào vòng lặp cập nhật và kết xuất, thử các bố cục cho chơi đơn hoặc nhiều người, rồi kiểm tra chúng trên những tỷ lệ màn hình khác nhau. Phạm vi không bao gồm thiết kế camera bám nhân vật hoàn chỉnh, hậu kỳ điện ảnh hoặc dựng một bộ kết xuất từ đầu.

Bạn nên biết vector ba chiều, phép đổi tọa độ, tam giác vuông, `sin`, `cos`, `tan` và cấu trúc một khung hình. Không cần thuộc ma trận chiếu; các công thức quan trọng sẽ được suy ra từ hình học.

**Quy ước đơn vị:** ví dụ dùng mét cho thế giới, độ cho thông số FOV trong giao diện và radian cho hàm lượng giác JavaScript. Một dự án có thể chọn đơn vị khác, nhưng vị trí, kích thước, vận tốc và clipping plane phải nhất quán với lựa chọn đó.

## 2. Một camera có hai nhóm trách nhiệm khác nhau

### 2.1. Ngoại tại: camera đứng đâu và quay thế nào?

Vị trí và hướng camera xác định một hệ trục cục bộ. Một điểm thế giới được đổi sang hệ này trước khi áp dụng phép chiếu. Di chuyển camera không làm thay đổi tọa độ thế giới của đối tượng; nó làm thay đổi tọa độ của đối tượng **so với camera**.

Các thành phần thường gặp:

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| `position` | Camera ở đâu trong thế giới? | `(0, 3, 8)` |
| Hướng quay hoặc `lookAt` | Camera nhìn về đâu? | Nhìn vào tâm bàn chơi |
| `up` | Hướng nào được xem là phía trên? | Gần với trục Y thế giới |
| Ma trận view | Đổi từ world space sang camera space bằng cách nào? | Nghịch đảo biến đổi camera |

`lookAt` cần một điểm đích khác vị trí camera. Hướng nhìn và vector `up` cũng không được song song nếu muốn dựng một cơ sở định hướng duy nhất theo cách thông thường. Đây là vấn đề định hướng, không phải lỗi FOV.

### 2.2. Nội tại: camera biến không gian thành hình ảnh thế nào?

Phép chiếu mô tả cách ánh xạ không gian camera lên mặt phẳng hình ảnh. Các tham số liên quan gồm loại chiếu, FOV hoặc kích thước vùng trực giao, aspect ratio, near/far và một số dạng dịch tâm chiếu.

Trong mô hình ma trận dùng vector cột:

```text
p_world = M × p_local
p_view  = V × p_world
p_clip  = P × p_view
p_ndc   = p_clip.xyz / p_clip.w
p_pixel = viewport(p_ndc)

M: model; V: view; P: projection
```

Thứ tự `P × V × M` trong biểu thức này gắn với quy ước vector cột. Không đảo hoặc chép nguyên thứ tự sang thư viện dùng vector hàng mà không kiểm tra. Cách lưu ma trận theo hàng/cột trong bộ nhớ cũng không tự quyết định cách diễn giải biểu thức đại số.

Tài liệu [MDN về model, view và projection](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_model_view_projection) là điểm đọc thêm cho chuỗi biến đổi này. Trong bài, ta tính trực tiếp các thành phần thay vì triển khai một thư viện ma trận.

```mermaid
flowchart LR
    A[Điểm local] --> B[Biến đổi model]
    B --> C[Điểm world]
    C --> D[Biến đổi view]
    D --> E[Điểm camera]
    E --> F[Phép chiếu]
    F --> G[Clip và chia theo w]
    G --> H[Tọa độ chuẩn hóa]
    H --> I[Viewport và pixel]
```

Sơ đồ là đường đi khái niệm của dữ liệu. Bộ kết xuất còn có nội suy, rasterization, depth test và nhiều bước khác; một phép thử một điểm không thay thế tất cả các bước đó.

## 3. Chốt quy ước trước khi tính

Các công thức và chương trình độc lập của bài dùng:

- Camera ở gốc camera space, nhìn dọc theo trục **âm Z**.
- X dương sang phải, Y dương lên trên.
- Một điểm phía trước có `z < 0` và **độ sâu dương** `d = -z`.
- Frustum đối xứng, không lens shift, không jitter, không crop đặc biệt; zoom bằng `1` trừ khi nêu khác. Nếu API có zoom phối cảnh bổ sung, dùng FOV hiệu dụng cho công thức hình học.
- NDC của X và Y nằm trong `[-1, 1]` khi ở trong khung hình.
- Tọa độ pixel có gốc trên trái, X sang phải, Y xuống dưới.
- Phần minh họa ma trận dùng độ sâu NDC kiểu OpenGL/WebGL thông thường: gần là `-1`, xa là `1`, không reversed-Z.

Một API khác có thể dùng chiều Z khác hoặc khoảng depth NDC `[0, 1]`. Không dùng công thức depth của bài cho API đó mà chưa chuyển đổi. Các quan hệ hình học về chiều cao vùng nhìn vẫn áp dụng khi đã định nghĩa lại độ sâu dương nhất quán.

**Độ sâu không nhất thiết là khoảng cách Euclid.** Với điểm `(3, 4, -10)`, độ sâu dọc trục nhìn là `10`, còn khoảng cách đến camera là `sqrt(125) ≈ 11,18`. Near/far trong mô hình này là các mặt phẳng theo trục nhìn, không phải hai mặt cầu bán kính near/far.

Một điểm có thể ở trong near/far nhưng ngoài cạnh bên. Ngược lại, điểm nằm đúng giữa màn hình về X/Y vẫn không hiện nếu ở sau camera hoặc trước near plane.

## 4. Phép chiếu phối cảnh

### 4.1. Trực giác: vật xa có góc nhìn nhỏ hơn

Trong phối cảnh, các tia chiếu đi qua tâm chiếu. Hai đoạn thẳng bằng nhau và cùng hướng, đặt vuông góc với trục nhìn tại các độ sâu khác nhau, tạo kích thước hình ảnh khác nhau.

Nếu chiều cao vật là `h`, ở độ sâu `d`, và vật đủ điều kiện nằm trên mặt phẳng song song ảnh, kích thước chiếu tỷ lệ với `h/d`. Nhân đôi độ sâu làm chiều cao ảnh còn một nửa. Điều này không nói rằng mọi vật quay tùy ý đều có hình chữ nhật bao giảm đúng một nửa; khi vật có nhiều độ sâu hoặc đổi góc quay, cần xét từng đỉnh.

Các đường song song có thành phần chạy xa theo chiều nhìn có thể hội tụ về điểm tụ. Hai đường vốn song song mặt phẳng ảnh không nhất thiết hội tụ trong ảnh. Tránh học quy tắc quá rộng rằng “mọi đường song song đều gặp nhau”.

### 4.2. FOV dọc, FOV ngang và aspect ratio

Gọi:

- `v` là FOV dọc toàn phần, đơn vị radian trong công thức.
- `a = W/H` là tỷ lệ rộng/cao của **viewport đang kết xuất**.
- `d > 0` là độ sâu dọc hướng nhìn.

Tam giác từ tâm camera tới mép trên cho:

```text
nửa chiều cao vùng nhìn tại d = d × tan(v / 2)
H_view(d) = 2 × d × tan(v / 2)
W_view(d) = a × H_view(d)
```

FOV ngang `u` thỏa mãn:

```text
tan(u / 2) = a × tan(v / 2)
u = 2 × atan(a × tan(v / 2))
```

Không lấy `u = a × v`. Góc chỉ gần tỷ lệ trong giới hạn góc nhỏ, không phải công thức chung cho camera trò chơi.

Ví dụ với `v = 60°`, `a = 16/9`, `d = 10 m`:

```text
H_view ≈ 11,547 m
W_view ≈ 20,528 m
FOV ngang ≈ 91,493°
```

Một tấm vuông cao `2 m`, nằm chính diện tại `d = 10 m`, chiếm khoảng `2/11,547 = 17,32%` chiều cao ảnh. Trên viewport cao `1080 px`, đó là khoảng `187,06 px`. Đặt nó tại `d = 20 m` thì chiều cao giảm còn khoảng `93,53 px`.

Đây là kích thước hình học liên tục. Kết quả raster thực có thể làm tròn, khử răng cưa hoặc chịu ảnh hưởng của hình bao và vị trí subpixel.

### 4.3. Công thức chiếu X/Y trực tiếp

Với `t = tan(v/2)`, điểm camera `(x, y, z)` và `d = -z > 0`:

```text
x_ndc = x / (d × a × t)
y_ndc = y / (d × t)

pixel_x = (x_ndc + 1) × W / 2
pixel_y = (1 - y_ndc) × H / 2
```

Điểm `(0, 0, -10)` luôn nằm giữa viewport đối xứng. Điểm ở rìa phải có `x = d × a × t`, nên `x_ndc = 1`. Dấu trừ trong công thức `pixel_y` đổi trục Y hướng lên thành hướng xuống.

`x_ndc` và `y_ndc` hữu hạn chưa đủ để nói điểm hiện được: phải kiểm tra phía trước, near/far và cạnh bên. Phải đặc biệt tránh chia cho `d = 0` hoặc dùng kết quả chiếu của một điểm sau camera làm nhãn giao diện.

### 4.4. Frustum phối cảnh là chóp cụt

Near và far cắt một chóp thành thể tích hữu hạn. Tiết diện tại độ sâu lớn hơn rộng hơn. Với `near = n`, `far = f`:

| Mặt cắt | Chiều cao | Chiều rộng |
|---|---|---|
| Near | `2n tan(v/2)` | `2na tan(v/2)` |
| Far | `2f tan(v/2)` | `2fa tan(v/2)` |

Thay near không được dùng như cách zoom. Khi FOV và viewport giữ nguyên, tọa độ ảnh X/Y của một điểm còn ở trong frustum không thay đổi chỉ vì near được đổi. Điều thay đổi là vùng bị cắt và cách biểu diễn độ sâu.

Trong quy ước ma trận của bài, ma trận phối cảnh đối xứng có thể viết theo các hàng:

```text
P = [ 1/(a*t)    0          0              0       ]
    [    0     1/t         0              0       ]
    [    0      0    -(f+n)/(f-n)   -2*f*n/(f-n)   ]
    [    0      0         -1              0       ]
```

Với `p_view = [x, y, z, 1]`, hàng cuối tạo `w_clip = -z = d`. Phép chia theo `w` chính là nguồn gốc của quan hệ `x/d`, `y/d`. Không cần tự truyền ma trận này vào engine nếu engine đã quản lý phép chiếu; nó giúp giải thích vì sao công thức hoạt động.

## 5. Phép chiếu trực giao

### 5.1. Các tia chiếu song song

Ở trực giao, vị trí X/Y trong ảnh không chia theo độ sâu. Hai vật có cùng kích thước và hướng, chỉ tịnh tiến dọc hướng nhìn, có cùng kích thước chiếu. Vật xa vẫn có thể bị vật gần che khuất; trực giao không xóa thứ tự chiều sâu, vật liệu, ánh sáng hay depth test.

Phép chiếu này hữu ích khi người chơi cần so sánh kích thước và đọc bố cục rõ: xếp hình trên lưới, bàn cờ 3D, công trình dạng mô hình, bản đồ thu nhỏ hoặc một số phần giao diện. Nó không tự làm cho trò chơi “phẳng” hoặc biến mesh 3D thành sprite.

### 5.2. Vùng nhìn bằng đơn vị thế giới

Gọi bốn giới hạn trong camera space là `left = l`, `right = r`, `bottom = b`, `top = t`. Với camera đối xứng:

```text
l = -Sx/2; r = Sx/2
b = -Sy/2; t = Sy/2
```

`Sx` và `Sy` là chiều rộng/cao thực dụng của vùng nhìn khi chưa áp dụng zoom bổ sung. Phép chiếu tổng quát X/Y:

```text
x_ndc = 2 × (x - l) / (r - l) - 1
y_ndc = 2 × (y - b) / (t - b) - 1
```

Không có `d` trong hai biểu thức. Nếu vùng nhìn cao `12 m` và viewport cao `1080 px`, tỷ lệ là `90 px/m`. Tấm vuông cao `2 m` có chiều cao `180 px` ở cả `d = 5 m` và `d = 50 m`, miễn còn trong near/far và không đổi hướng.

Để không làm méo tỷ lệ hình học, vùng nhìn và viewport phải có cùng tỷ lệ:

```text
Sx / Sy = W / H = a
Sx = Sy × a
```

Nếu muốn giữ chiều cao vùng nhìn là `12 m`, màn hình rộng thêm sẽ thấy nhiều hơn theo chiều ngang. Nếu muốn giữ chiều rộng `20 m`, màn hình cao thêm sẽ thấy nhiều hơn theo chiều dọc. Đây là chính sách thiết kế, không có một chính sách duy nhất đúng cho mọi trò chơi.

### 5.3. Zoom trực giao

Nhiều engine cung cấp một hệ số zoom. Trong mô hình đối xứng có `zoom = q > 0`, ta có:

```text
Sy_effective = Sy_base / q
Sx_effective = Sx_base / q
```

Tăng `q` từ `1` lên `2` làm vùng nhìn nhỏ còn một nửa theo mỗi chiều, vật lớn gấp đôi theo mỗi chiều. Tịnh tiến camera dọc hướng nhìn **không** tạo hiệu ứng này với trực giao; nó chỉ đổi độ sâu tương đối và có thể ảnh hưởng clipping, ánh sáng phụ thuộc góc nhìn hoặc hiệu ứng khác trong pipeline.

Với camera xoay nghiêng, đẩy camera theo trục Z thế giới có thể đồng thời làm thay đổi vị trí ngang/dọc trong camera space. Khi nói “lùi camera không làm đổi kích thước”, ta nói tịnh tiến dọc chính hướng nhìn, giữ nguyên hướng, không nói mọi phép tịnh tiến tùy ý.

### 5.4. Trực giao khác đẳng cự

**Trực giao** là loại phép chiếu. **Đẳng cự** là một bố trí trục nhìn đặc biệt trong họ chiếu trục đo, nơi ba trục tọa độ có mức thu ngắn bằng nhau. Camera trực giao nhìn thẳng từ trên xuống không phải vì thế mà trở thành đẳng cự.

Một cách dựng hướng đẳng cự là nhìn theo đường chéo không gian như `(1, 1, 1)` về gốc với cơ sở up phù hợp. Các bộ góc Euler cụ thể phụ thuộc thứ tự xoay và quy ước trục của engine; đừng chép cặp góc không rõ quy ước rồi coi đó là định nghĩa.

Phối cảnh dùng FOV rất hẹp và camera rất xa có thể trông gần giống trực giao trên một cảnh nông. Nó vẫn là phối cảnh: các lớp có độ sâu khác nhau vẫn có tỷ lệ khác nhau, chỉ là khác biệt nhỏ hơn.

## 6. Chọn loại chiếu theo thông tin người chơi cần

| Tình huống | Lựa chọn khởi đầu | Điều phải thử |
|---|---|---|
| Khám phá môi trường 3D và di chuyển theo chiều sâu | Phối cảnh | Ước lượng khoảng cách, che khuất, tốc độ cảm nhận |
| Bàn chơi ô lưới cần đọc kích thước thống nhất | Trực giao | Vật cao che ô sau, phân biệt tầng và độ cao |
| Xem trước mô hình vật phẩm | Một trong hai | So sánh kích cỡ hay thể hiện hình khối là ưu tiên? |
| Bản đồ thu nhỏ từ trên xuống | Thường trực giao | Phạm vi bản đồ, biểu tượng và tầng bị chồng |
| Chia đôi màn hình | Tùy lối chơi | Aspect riêng từng vùng, đủ thông tin cho từng người |
| Cảnh kể chuyện đổi góc nhìn | Thường phối cảnh | Chuyển cảnh và mức thay đổi cảm giác không gian |

Đừng chọn trực giao chỉ vì muốn tránh mọi bài toán camera. Nó đơn giản hóa một số quan hệ tỷ lệ nhưng vẫn phải giải quyết che khuất, điểm tương tác, clipping và phân chia lớp. Cũng đừng chọn FOV rất rộng chỉ để “nhìn được tất cả”: vật thể rìa ảnh có thể khó đọc hơn và vật mục tiêu trở nên quá nhỏ.

Đối với trò nhiều người, chính sách góc nhìn ảnh hưởng lượng thông tin. Nếu một tỷ lệ màn hình được nhìn thêm khu vực có ý nghĩa, hãy quyết định điều đó có chấp nhận được không. Có thể dùng phạm vi chơi chung, giới hạn thông tin từ logic game hoặc một viewport có tỷ lệ cố định. Phép chiếu không thay thế kiểm soát thông tin từ máy chủ.

## 7. FOV, dolly, zoom: ba thao tác không tương đương

### 7.1. Đổi FOV tại cùng vị trí

Giảm FOV làm vùng nhìn hẹp hơn và vật lớn hơn trên ảnh. Tỷ lệ kích thước ảnh giữa hai vật cùng hình dạng nhưng ở hai độ sâu cố định vẫn theo tỷ lệ nghịch độ sâu. Camera chưa thay đổi điểm quan sát nên quan hệ phối cảnh của cảnh, xét cùng các điểm trong ảnh, không được đổi theo kiểu tịnh tiến camera.

FOV lớn không đồng nghĩa engine luôn bật méo ống kính kiểu thùng. Phép chiếu phối cảnh thẳng thông thường vẫn biểu diễn đường thẳng thành đường thẳng; cảm giác kéo giãn gần rìa ở góc rộng khác với một bộ lọc lens distortion.

### 7.2. Di chuyển camera: dolly

Tịnh tiến camera lại gần mục tiêu làm giảm độ sâu tới mục tiêu. Các lớp khác nhau thay đổi độ sâu theo những tỷ lệ khác nhau, vì thế quan hệ tiền cảnh/hậu cảnh và parallax thay đổi.

Ví dụ ban đầu, một tấm chính ở `d = 10 m`, tấm nền ở `d = 20 m`, hai tấm cao bằng nhau:

```text
Tỷ lệ chiều cao ảnh tấm chính / tấm nền = 20/10 = 2
```

Đưa camera gần hơn `5 m` trong cùng hướng, độ sâu mới là `5 m` và `15 m`, tỷ lệ thành `3`. Nếu chỉ giảm FOV ở vị trí cũ, tỷ lệ vẫn là `2`.

Vì vậy “nền bị nén” khi dùng góc hẹp thường gắn với việc chọn vị trí camera xa hơn để giữ kích thước chủ thể, chứ không phải bản thân đổi FOV tại chỗ đã thay đổi mọi tỷ lệ độ sâu.

### 7.3. Phóng to ảnh sau kết xuất

Crop một ảnh đã kết xuất và kéo nó lớn lên không mang lại thêm chi tiết hình học ngoài ảnh đó. Nó khác với đổi phép chiếu rồi kết xuất lại ở độ phân giải đích. Cũng cần phân biệt ba nghĩa thường bị gọi chung là zoom:

1. Đổi FOV hoặc tiêu cự trong camera phối cảnh.
2. Đổi kích thước vùng trực giao.
3. Scale/crop ảnh đầu ra.

Khi viết yêu cầu cho lập trình viên, nêu rõ thao tác nào, giữ nguyên gì và kỳ vọng đối với bố cục. “Zoom gấp đôi nhưng giữ nguyên cảm giác khoảng cách” là một yêu cầu khác “tiến camera lại gần nhân vật”.

### 7.4. Chuyển giữa phối cảnh và trực giao

Muốn hai camera có cùng chiều cao vùng nhìn tại mặt phẳng mục tiêu ở độ sâu `d`, đặt:

```text
Sy_ortho = 2 × d × tan(v/2)
```

Chẳng hạn `d = 10 m`, `v = 60°` cho `Sy_ortho ≈ 11,547 m`. Hai camera khớp tỷ lệ trên đúng mặt phẳng đó. Tấm ở `d = 20 m` không khớp: trực giao vẫn giữ kích thước, phối cảnh giảm một nửa.

Khi chuyển loại camera, hãy giữ vị trí, hướng, điểm mục tiêu và viewport phù hợp rồi khớp vùng nhìn. Đừng kỳ vọng đổi một cờ sẽ giữ toàn bộ cảnh giống hệt nhau ở mọi độ sâu. Nội suy trực tiếp từng phần tử của hai ma trận bất kỳ cũng không phải một bộ điều khiển camera tổng quát đáng tin cậy.

## 8. Near, far, clipping và độ chính xác chiều sâu

### 8.1. Hai mặt phẳng cắt không phải hai “mức zoom”

Trong camera phối cảnh cơ bản phải có `0 < near < far`. Một điểm có `d < near` hoặc `d > far` nằm ngoài phạm vi theo chiều sâu. Với một tam giác cắt qua mặt phẳng, GPU có thể cắt phần ngoài và giữ phần trong; không nhất thiết loại cả tam giác chỉ vì một đỉnh nằm ngoài.

Trong một số API trực giao, near bằng `0` hợp lệ. Không vì vậy mà dùng near bằng `0` cho phối cảnh. Hãy kiểm tra hợp đồng API, không suy từ tên hai lớp camera có cùng một thuộc tính.

Near/far không thay thế:

- Fog: làm nhạt hình theo khoảng cách nhưng không tự định nghĩa mọi chi phí kết xuất.
- Occlusion: đối tượng nằm trong frustum có thể bị đối tượng khác che.
- Layer mask: đối tượng đúng vùng nhìn vẫn có thể bị loại theo lớp.
- Logic hoạt động: vật ngoài far có thể vẫn chạy AI hoặc vật lý nếu game chưa có chính sách riêng.
- Culling theo bounding volume: kiểm tra ở mức đối tượng thường là phép thử bảo thủ, khác clipping chính xác từng primitive.

### 8.2. Vì sao near quá nhỏ dễ làm độ sâu khó phân biệt?

Với phép chiếu phối cảnh thông thường và depth buffer hữu hạn, độ sâu không được phân bố tuyến tính theo `d`. Từ ma trận ở trên, sau khi đổi depth NDC sang `[0, 1]`:

```text
depth01(d) = f/(f-n) - f*n/((f-n)*d)
```

Nó cho `0` tại `d = n` và `1` tại `d = f`. Khi các mặt rất gần nhau tạo ra giá trị depth quá sát nhau, việc lượng tử hóa có thể làm chúng không phân biệt ổn định, xuất hiện z-fighting.

Thực hành khởi đầu là đặt near xa nhất có thể mà vẫn đáp ứng góc nhìn gần, và far không xa hơn phạm vi cảnh cần thấy. Đây là hướng dẫn cho depth truyền thống, không phải lời khẳng định mọi pipeline dùng cùng phân bố. Xem [OpenGL FAQ về depth buffer](https://www.opengl.org/archives/resources/faq/technical/depthbuffer.htm) để hiểu quan hệ near/far trong bối cảnh này.

Reversed-Z kết hợp dạng depth phù hợp và các kỹ thuật khác có thể thay đổi đáng kể độ chính xác. Nếu engine hỗ trợ sẵn, dùng theo tài liệu của engine; không đổi một mình depth compare mà nghĩ đã chuyển đầy đủ pipeline. Bài này không triển khai kỹ thuật đó.

### 8.3. Trình tự sửa một trường hợp z-fighting

Giả sử hai tấm biển 3D gần như đồng phẳng nhấp nháy khi nhìn xa:

1. Kiểm tra chúng có vô tình nằm trùng nhau hay không.
2. Kiểm tra thang đo cảnh, near/far và loại depth pipeline đang dùng.
3. Bỏ các vùng nhìn xa không cần thiết; tăng near nếu thiết kế cho phép.
4. Nếu đó là lớp decal có chủ đích, dùng cơ chế decal hoặc depth bias được engine hỗ trợ.
5. Kiểm thử ở camera gần nhất, xa nhất và góc nhìn xiên.

Đẩy hai mặt ra xa nhau một lượng tùy tiện có thể chữa triệu chứng nhưng làm sai hình học. Giảm near xuống cực nhỏ thường không chữa vấn đề này; với depth truyền thống, nó có thể làm phân bố chính xác kém hữu ích hơn cho phần cảnh cần xem.

Không có một cặp `0,1–1000` thần kỳ. Một bàn chơi dài `10 m` và một cảnh thế giới dài hàng chục kilômét cần các quyết định khác nhau.

## 9. Resize và đóng khung trên nhiều màn hình

### 9.1. Aspect lấy từ viewport, không mặc định lấy cả cửa sổ

Nếu màn hình rộng `1920 px`, cao `1080 px`, aspect toàn màn hình là `16/9`. Nếu chia thành hai viewport trái/phải mỗi vùng rộng `960 px`, cao `1080 px`, aspect từng camera là `8/9`, không phải `16/9`.

Dùng aspect sai thường làm hình tròn thành elip hoặc khối vuông bị kéo ngang. Trong hệ dùng canvas, phân biệt:

- Kích thước CSS hoặc kích thước hiển thị.
- Kích thước drawing buffer dùng để raster.
- Vùng viewport/scissor của từng camera.
- Tỷ lệ pixel của thiết bị.

Nếu drawing buffer và vùng hiển thị có cùng tỷ lệ, chúng cho cùng aspect dù khác số pixel. Device pixel ratio không phải một hệ số zoom camera. Nó chủ yếu liên quan mật độ lấy mẫu và chi phí kết xuất khi tăng kích thước buffer.

Khi viewport có chiều cao bằng `0`, chẳng hạn panel đang ẩn, không tính `W/H`. Hoãn cập nhật hoặc dùng kích thước hợp lệ cuối cùng rồi cập nhật lại khi panel hiện ra.

### 9.2. Giữ FOV dọc hay giữ FOV ngang?

Nếu giữ `v` cố định, chiều cao vùng nhìn tại cùng độ sâu cố định và chiều rộng tăng theo aspect. Màn hình ngang thấy thêm hai bên; màn hình dọc thấy ít hai bên hơn.

Nếu muốn giữ FOV ngang `u` cố định:

```text
v = 2 × atan(tan(u/2) / a)
```

Một chính sách “khớp cả bàn chơi” có thể tính FOV hoặc khoảng cách từ khung cần chứa thay vì cố định một góc. Một chính sách tỷ lệ cố định có thể dùng letterbox/pillarbox, nhưng phải tính viewport và ánh xạ chuột theo vùng ảnh thật, không theo cả cửa sổ.

**Ví dụ:** với `v = 60°`, aspect `16/9` cho FOV ngang khoảng `91,49°`. Đổi sang `9/16` mà vẫn giữ FOV dọc cho FOV ngang khoảng `35,98°`. Không thể coi đây là cùng lượng thông tin ngang.

### 9.3. Khớp một hình chữ nhật chính diện

Giả sử khung mục tiêu rộng `Bw`, cao `Bh`, nằm trên một mặt phẳng vuông góc trục nhìn, có tâm đúng trên trục camera. Khoảng cách tối thiểu theo phối cảnh là:

```text
d_vertical   = (Bh/2) / tan(v/2)
d_horizontal = (Bw/2) / (a × tan(v/2))
d_fit = max(d_vertical, d_horizontal)
```

Nếu muốn mép cách biên, nhân kích thước cần chứa với một hệ số như `1,1` rồi tính. Hệ số này là quy ước lấy dư `10%` trên kích thước khung mục tiêu, không mặc nhiên bằng “lề 10% chiều ảnh ở từng mép”.

Với khung `8 × 4 m`, FOV dọc `60°`:

| Aspect | Khoảng cách theo chiều dọc | Theo chiều ngang | `d_fit` |
|---|---:|---:|---:|
| `16/9` | `3,464 m` | `3,897 m` | `3,897 m` |
| `9/16` | `3,464 m` | `12,317 m` | `12,317 m` |

Công thức này chưa đủ cho một hộp sâu, một hình chữ nhật xoay nghiêng hoặc một nhóm vật lệch trục. Khi đó hãy đổi các đỉnh của thể tích bao sang một cơ sở camera dự kiến rồi tính điều kiện cho từng đỉnh.

Một cách suy luận chính xác hơn cho hộp: giả sử camera đặt tại `(0, 0, D)` trong cơ sở đang xét và nhìn về `-Z`, mỗi đỉnh có tọa độ tương đối với tâm `(xi, yi, zi)`. Độ sâu đỉnh là `D - zi`. Để chứa đỉnh:

```text
D >= zi + abs(xi) / (a × tan(v/2))
D >= zi + abs(yi) / tan(v/2)
D >= zi + near
```

Lấy giá trị lớn nhất qua mọi điều kiện, mọi đỉnh, rồi kiểm tra far và thêm lề hợp lý. Không dùng khoảng cách từ tâm tới camera thay cho độ sâu từng đỉnh khi vật có độ dày đáng kể.

Đối với trực giao, để chứa hình chữ nhật chính diện không méo:

```text
Sy_fit = max(Bh, Bw/a)
Sx_fit = a × Sy_fit
```

## 10. Ví dụ hoàn chỉnh: bộ kiểm chứng camera bằng JavaScript

**Kịch bản đầu-cuối:** nhóm phát triển cần kiểm tra hai chế độ camera trước khi đưa chúng vào một nguyên mẫu bàn chơi. Đầu vào gồm viewport `1920 × 1080`, phối cảnh FOV dọc `60°`, trực giao cao `12 m`, khoảng cắt `0,1–100 m` và các điểm có tọa độ đã biết trong camera space. Đầu ra là bộ hàm chiếu có kiểm tra đầu vào, các assertion dừng ngay khi sai, thông báo `PASS` và bảng tọa độ pixel để đối chiếu.

Chương trình dưới đây không cần Three.js, DOM hoặc GPU. Chép nguyên khối vào `camera-math.cjs` rồi chạy bằng Node.js. Nó giúp phát hiện lỗi độ/radian, aspect, dấu Z và điều kiện clipping trước khi thử cảnh thật.

`inside` trong chương trình chỉ có nghĩa **điểm nằm trong thể tích nhìn quy ước**. Nó không kiểm tra vật bị che, back-face, layer, vật liệu hoặc kích thước một mesh.

```javascript
'use strict';

function check(condition, message) {
  if (!condition) throw new Error(message);
}
function close(actual, expected, label, eps = 1e-8) {
  check(Math.abs(actual - expected) <= eps, label);
}
function finite(value, label) {
  check(Number.isFinite(value), `${label} phải hữu hạn`);
}
function positive(value, label) {
  finite(value, label);
  check(value > 0, `${label} phải > 0`);
}
function radians(degrees) {
  return degrees * Math.PI / 180;
}
function validateViewport(width, height) {
  positive(width, 'width');
  positive(height, 'height');
}
function validateRange(near, far) {
  positive(near, 'near'); // Hợp đồng đơn giản của ví dụ này.
  positive(far, 'far');
  check(far > near, 'far phải > near');
}
function validateFov(fovY) {
  finite(fovY, 'fovY');
  check(fovY > 0 && fovY < 180, 'FOV phải trong (0, 180) độ');
}
function pointDepth(point) {
  check(Array.isArray(point) && point.length === 3, 'Cần [x, y, z]');
  point.forEach((v, i) => finite(v, `point[${i}]`));
  return -point[2];
}
function pixelFromNdc(x, y, width, height) {
  return [(x + 1) * width / 2, (1 - y) * height / 2];
}
function projectPerspective(point, cfg) {
  const { width, height, near, far, fovY } = cfg;
  validateViewport(width, height);
  validateRange(near, far);
  validateFov(fovY);
  const depth = pointDepth(point);
  if (depth <= 0) return { inside: false, reason: 'not-in-front' };
  const tanHalf = Math.tan(radians(fovY) / 2);
  const aspect = width / height;
  const x = point[0] / (depth * aspect * tanHalf);
  const y = point[1] / (depth * tanHalf);
  return {
    inside: depth >= near && depth <= far && Math.abs(x) <= 1 && Math.abs(y) <= 1,
    ndc: [x, y],
    pixel: pixelFromNdc(x, y, width, height),
    depth
  };
}
function projectOrthographic(point, cfg) {
  const { width, height, near, far, viewHeight } = cfg;
  validateViewport(width, height);
  validateRange(near, far);
  positive(viewHeight, 'viewHeight');
  const depth = pointDepth(point);
  const viewWidth = viewHeight * width / height;
  const x = 2 * point[0] / viewWidth;
  const y = 2 * point[1] / viewHeight;
  return {
    inside: depth >= near && depth <= far && Math.abs(x) <= 1 && Math.abs(y) <= 1,
    ndc: [x, y],
    pixel: pixelFromNdc(x, y, width, height),
    depth
  };
}
function rectangleFitDistance(boxWidth, boxHeight, aspect, fovY) {
  positive(boxWidth, 'boxWidth');
  positive(boxHeight, 'boxHeight');
  positive(aspect, 'aspect');
  validateFov(fovY);
  const tanHalf = Math.tan(radians(fovY) / 2);
  return Math.max(boxHeight / (2 * tanHalf), boxWidth / (2 * aspect * tanHalf));
}
function mustThrow(fn, label) {
  let threw = false;
  try { fn(); } catch { threw = true; }
  check(threw, label);
}

const cfg = { width: 1920, height: 1080, near: 0.1, far: 100, fovY: 60 };
const center = projectPerspective([0, 0, -10], cfg);
check(center.inside, 'Tâm phải trong khung');
close(center.pixel[0], 960, 'Tâm X');
close(center.pixel[1], 540, 'Tâm Y');

const nearPoint = projectPerspective([0, 1, -10], cfg);
const farPoint = projectPerspective([0, 1, -20], cfg);
close(nearPoint.ndc[1], 2 * farPoint.ndc[1], 'Phối cảnh giảm theo độ sâu');
check(!projectPerspective([0, 0, 1], cfg).inside, 'Điểm sau camera');
check(!projectPerspective([0, 0, -0.05], cfg).inside, 'Điểm trước near');
check(!projectPerspective([0, 0, -101], cfg).inside, 'Điểm sau far');
check(!projectPerspective([100, 0, -10], cfg).inside, 'Điểm ngoài cạnh');
check(projectPerspective([0, 0, -0.1], cfg).inside, 'Tâm near hợp lệ');
check(projectPerspective([0, 0, -100], cfg).inside, 'Tâm far hợp lệ');

const ortho = { ...cfg, viewHeight: 12 };
const orthoA = projectOrthographic([0, 1, -5], ortho);
const orthoB = projectOrthographic([0, 1, -50], ortho);
close(orthoA.pixel[1], orthoB.pixel[1], 'Trực giao không giảm theo độ sâu');
close(540 - orthoA.pixel[1], 90, 'Một mét tương ứng 90 pixel');
close(rectangleFitDistance(8, 4, 16 / 9, 60), 3.897114317029974, 'Khớp khung ngang');
mustThrow(() => projectPerspective([0, 0, -1], { ...cfg, height: 0 }), 'Cấm height=0');
mustThrow(() => projectPerspective([0, 0, -1], { ...cfg, near: 0 }), 'Cấm near=0');
mustThrow(() => projectPerspective([0, 0, -1], { ...cfg, fovY: 180 }), 'Cấm FOV=180');
mustThrow(() => projectOrthographic([0, 0, -1], { ...ortho, viewHeight: -1 }), 'Cấm vùng âm');

console.log('PASS: kiểm tra số học camera');
console.table([
  { camera: 'perspective', depth: 10, yPixel: nearPoint.pixel[1] },
  { camera: 'perspective', depth: 20, yPixel: farPoint.pixel[1] },
  { camera: 'orthographic', depth: 5, yPixel: orthoA.pixel[1] },
  { camera: 'orthographic', depth: 50, yPixel: orthoB.pixel[1] }
]);
```

Kết quả dự kiến của `yPixel` xấp xỉ `446,469`, `493,235`, `450`, `450`. Điểm có Y dương nằm phía trên tâm nên pixel Y nhỏ hơn `540`. Nếu kết quả ngược, hãy kiểm tra bước chuyển NDC sang pixel, không sửa dấu trong vật lý của cả trò chơi.

Ví dụ cố ý chọn hợp đồng near dương cho cả hai hàm để đơn giản hóa kiểm tra. Điều này không phủ nhận API trực giao có thể cho phép near bằng `0`. Hàm cũng không cắt đoạn thẳng hoặc đa giác: nếu một cạnh đi qua near plane, cần thuật toán clipping cạnh/đa giác hoặc giao việc đó cho GPU, không nối tùy tiện các điểm đã bị loại.

Đối với tọa độ rất sát cạnh, sai số số thực có thể khiến một phép thử điểm bên CPU khác một chút kết quả raster. Bài kiểm tra cạnh X/Y nên có dung sai có chủ đích hoặc dùng các điểm rõ ràng trong/ngoài. Dung sai không được dùng để che lỗi quy ước trục hoặc near/far đảo ngược.

### Phân tích thiết kế và tiêu chí chấp nhận sản phẩm mẫu

1. **Tách hai hàm chiếu nhưng dùng chung hợp đồng điểm và viewport:** việc so sánh không bị lẫn khác biệt do trục Y, dấu Z hoặc cách đổi ra pixel. Cùng một điểm và bộ cấu hình được đưa vào từng hàm để cô lập đúng ảnh hưởng của phép chiếu.
2. **Trả cả `ndc`, `pixel`, `depth` và `inside`:** dữ liệu trung gian giúp khoanh vùng sai số. Khi NDC đúng nhưng pixel sai, cần xem ánh xạ viewport; khi độ sâu sai, cần xem biến đổi view hoặc hợp đồng tọa độ, không chỉnh FOV bù.
3. **Từ chối cấu hình suy biến trước phép chia:** viewport cao bằng `0`, near bằng `0` trong hợp đồng này và FOV `180°` phải ném lỗi rõ ràng thay vì để `Infinity`/`NaN` đi vào giao diện. Với panel đang ẩn, bên gọi hoãn chiếu cho tới khi nhận được kích thước dương.
4. **Kiểm tra quan hệ bất biến thay vì chỉ nhìn một ảnh:** phối cảnh phải giảm tọa độ Y NDC một nửa khi độ sâu tăng gấp đôi, còn trực giao phải giữ nguyên vị trí pixel. Các quan hệ này giúp bắt lỗi ngay cả khi một bộ số sai tình cờ vẫn đặt điểm giữa màn hình.

Nhánh ngoại lệ đã có trong mã gồm điểm sau camera, điểm quá gần/quá xa, điểm ngoài cạnh và đầu vào không hợp lệ; tâm ở chính near/far được chấp nhận theo phép so sánh đóng của mô hình. Nghiệm thu bộ kiểm chứng khi mọi assertion chạy qua và bốn giá trị `yPixel` khớp kết quả đã nêu trong sai số làm tròn. Sau đó mới nối vào engine ở phần kế tiếp và thực hiện thí nghiệm ảnh; không đổi tên kết quả `inside` thành “nhìn thấy” vì nó chưa xét occlusion hoặc toàn bộ mesh.

## 11. Áp dụng trong engine: ví dụ Three.js

Đoạn sau là **mã tích hợp**, không phải chương trình độc lập. Nó giả định dự án đã có `THREE`, `renderer`, `scene`, canvas có kích thước hiển thị hợp lệ và vòng lặp kết xuất. Cài đặt, quản lý phiên bản và khởi tạo renderer thuộc cấu hình dự án.

Theo [tài liệu PerspectiveCamera](https://threejs.org/docs/pages/PerspectiveCamera.html), `fov` của lớp này là góc dọc tính bằng độ, `aspect` thường lấy rộng/cao, và phải cập nhật ma trận chiếu sau khi đổi thông số chiếu.

```javascript
const perspective = new THREE.PerspectiveCamera(60, 1, 0.2, 80);
const orthographic = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.2, 80);

perspective.position.set(0, 3, 8);
perspective.lookAt(0, 0, 0);
orthographic.position.copy(perspective.position);
orthographic.quaternion.copy(perspective.quaternion);

let activeCamera = perspective;
let baseOrthoHeight = 12;

function updateCameraViewport(width, height) {
  if (!(Number.isFinite(width) && Number.isFinite(height) && width > 0 && height > 0)) {
    return false;
  }
  const aspect = width / height;
  perspective.aspect = aspect;
  perspective.updateProjectionMatrix();

  const halfHeight = baseOrthoHeight / 2;
  orthographic.left = -halfHeight * aspect;
  orthographic.right = halfHeight * aspect;
  orthographic.top = halfHeight;
  orthographic.bottom = -halfHeight;
  orthographic.updateProjectionMatrix();
  return true;
}

function setProjectionMode(mode) {
  if (mode !== 'perspective' && mode !== 'orthographic') {
    throw new Error('Loại camera không hợp lệ');
  }
  activeCamera = mode === 'perspective' ? perspective : orthographic;
}

function renderFrame() {
  const canvas = renderer.domElement;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!updateCameraViewport(width, height)) return;
  renderer.setSize(width, height, false);
  renderer.render(scene, activeCamera);
}
```

Trong một ứng dụng thật, chỉ cập nhật kích thước buffer và ma trận chiếu khi thông số thay đổi, thay vì vô điều kiện mỗi khung hình như bản minh họa đơn giản. CSS nên định nghĩa kích thước hiển thị để lệnh `setSize(..., false)` không tạo vòng phản hồi bố cục. Chính sách pixel ratio cũng cần được quản lý ở cấp renderer, không nhân thêm vào FOV.

Đây là hai camera riêng, nên đổi chế độ không tự đồng bộ một camera đã bị điều khiển sau khởi tạo. Nếu thêm bộ điều khiển chuột, hãy gắn nó vào đúng camera hiện hành và đồng bộ vị trí/hướng khi chuyển nếu muốn giữ góc quan sát.

Đối với camera trực giao của Three.js, các giới hạn `left/right/top/bottom` và hệ số `zoom` tạo vùng nhìn. Sau khi đổi chúng, gọi `updateProjectionMatrix()`; xem [tài liệu OrthographicCamera](https://threejs.org/docs/pages/OrthographicCamera.html). Đừng áp dụng trực tiếp quy ước “size là nửa chiều cao” của một engine khác vào `baseOrthoHeight` trong ví dụ này: biến trên là **toàn chiều cao cơ sở** do ta tự đặt tên.

Một mục tiêu cách camera theo khoảng cách Euclid `sqrt(73)` không nhất thiết ở độ sâu đó trong mọi hướng camera. Nếu cần khớp mặt phẳng mục tiêu, lấy độ sâu bằng phép chiếu vector từ camera tới mục tiêu lên hướng nhìn chuẩn hóa, hoặc biến mục tiêu sang camera space rồi lấy `-z` theo quy ước tương ứng.

## 12. Thí nghiệm hình ảnh có kiểm soát

Mục đích của thí nghiệm là gắn dự đoán số với quan sát, không chỉ kéo thanh trượt đến khi ảnh có vẻ đẹp.

### 12.1. Dựng cảnh cơ sở

Trong engine đang dùng:

1. Dựng ba tấm vuông `2 × 2 m`, cùng hướng đối diện camera, ở các độ sâu `5`, `10`, `20 m`.
2. Đặt tâm các tấm lệch nhau theo X để có thể quan sát, nhưng giữ chúng song song mặt phẳng ảnh.
3. Dùng vật liệu màu khác nhau và thêm lưới có đơn vị biết trước.
4. Camera cố định, viewport `1280 × 720`, FOV dọc `60°`, near `0,2`, far `50`.
5. Ghi lại độ sâu và chiều cao ảnh của từng tấm; chưa đổi FOV hoặc vị trí.

Nếu tấm bên gần bị ngoài cạnh ảnh, giảm độ lệch ngang của các tấm tới mức còn trong khung hoặc quan sát từng tấm lần lượt. Đừng để vấn đề che khuất khiến phép đo tỷ lệ bị nhầm.

Dự đoán phối cảnh: chiều cao tấm tại `5 m` gấp đôi tại `10 m`, tại `20 m` bằng một nửa tại `10 m`. Chiều cao ảnh lý tưởng lần lượt xấp xỉ `249,42`, `124,71`, `62,35 px` trên viewport cao `720 px`.

### 12.2. Đổi từng yếu tố một

| Lượt | Chỉ thay đổi | Dự đoán cần viết trước khi chạy |
|---|---|---|
| A | FOV dọc `60°` thành `90°` | Tất cả nhỏ đi, tỷ lệ giữa các tấm không đổi |
| B | Từ cấu hình gốc, tiến camera `2 m` | Tỷ lệ giữa các lớp đổi vì độ sâu thành `3, 8, 18 m` |
| C | Dùng trực giao cao `12 m` | Cả ba cùng chiều cao `120 px` |
| D | Giữ trực giao, lùi dọc hướng nhìn | Chiều cao không đổi, nhưng cần kiểm tra far |
| E | Trực giao, zoom `2` | Chiều cao tăng gấp đôi nếu API dùng hợp đồng zoom nêu trên |
| F | Giữ FOV dọc, đổi sang viewport dọc | Chiều cao theo pixel phụ thuộc chiều cao viewport; phạm vi ngang hẹp lại |

Lượt B phải khởi đầu từ cấu hình gốc, không tiếp tục cấu hình FOV `90°` của lượt A. Ghi cấu hình cùng ảnh chụp để tránh cộng dồn biến đổi ngoài ý muốn.

### 12.3. Thử clipping và phân biệt lỗi khác

Xoay nghiêng một tấm so với mặt phẳng ảnh, rồi đưa nó gần camera cho một phần vượt qua near plane. Dự đoán mặt cắt xuất hiện ở đâu. Tiếp theo, đặt nó hoàn toàn sau camera; nó phải biến mất khỏi ảnh thường. Sau đó khôi phục cảnh và chỉ đổi far để một tấm xa vượt ra ngoài.

Nếu kết quả không đúng, kiểm tra layer mask, hướng mặt, active camera và tọa độ thế giới trước khi thay tất cả tham số cùng lúc. Thí nghiệm này không kiểm chứng tính đúng của bóng đổ, phản xạ hoặc khả năng nhìn xuyên vật.

### 12.4. Tiêu chí nghiệm thu nguyên mẫu

- Có bảng cấu hình từng lượt và dự đoán trước khi chạy.
- Các tỷ lệ kích thước đo được gần dự đoán trong giới hạn pixel đã chấp nhận.
- Không bị kéo giãn khi đổi aspect.
- Vật gần/xa bị cắt đúng như thiết kế; không sửa bằng near bằng `0` ở phối cảnh.
- Với hai viewport, mỗi camera dùng kích thước vùng riêng.
- Người thử phân biệt được hướng sâu hoặc tầng cao bằng tín hiệu bổ sung khi dùng trực giao.

Chỉ ghi “đã kiểm thử trong engine” sau khi thực sự chạy thí nghiệm. Bộ kiểm tra Node ở phần trước chỉ xác nhận toán học của mô hình rút gọn, không chứng minh renderer, shader, driver và bố cục giao diện của dự án hoạt động đúng.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra trước | Hành động cụ thể |
|---|---|---|
| Vật biến mất khi camera lại gần | Vật cắt near hoặc camera đi xuyên vật | Đo độ sâu nhỏ nhất; lùi camera/giới hạn đường đi hoặc giảm near nhưng vẫn dương nếu thiết kế cho phép |
| Toàn cảnh trống | Camera quay sai hướng, dùng nhầm camera hoặc loại hết vật theo lớp/khoảng cắt | Đặt vật kiểm chứng trước active camera; sửa hướng/layer và bảo đảm độ sâu vật nằm giữa near/far |
| Hình tròn thành elip | Aspect camera khác viewport làm sai tỷ lệ X/Y | Đặt aspect bằng rộng/cao của viewport thật, cập nhật projection rồi kiểm tra lại hình tròn |
| Chỉnh FOV nhưng ảnh không đổi | Chưa cập nhật projection hoặc chỉnh nhầm camera | Sửa FOV trên đúng camera truyền vào render rồi gọi cập nhật projection theo API |
| Lùi trực giao nhưng vật không nhỏ | Đúng tính chất trực giao | Đổi view size hoặc zoom thay vì dolly |
| Đổi chế độ khiến vật nhảy kích thước | Chưa khớp vùng nhìn tại mặt phẳng mục tiêu | Dùng `Sy = 2d tan(v/2)` |
| Điểm UI nhảy sang phía đối diện | Chiếu điểm sau camera hoặc dùng sai dấu độ sâu | Kiểm tra phía trước trước khi đặt UI |
| Nhãn nằm đúng ở giữa nhưng lệch khi resize | Chuyển NDC bằng toàn cửa sổ thay vì viewport | Dùng kích thước/offset viewport trong công thức dưới bảng và đổi CSS/buffer pixel về cùng đơn vị |
| Cạnh hai mặt nhấp nháy | Mặt đồng phẳng hoặc độ sâu không đủ phân biệt gây z-fighting | Bỏ mặt trùng; siết near/far theo cảnh, hoặc dùng decal/depth bias của engine nếu lớp chồng là có chủ ý |
| Màn hình dọc cắt mất bàn chơi | Giữ FOV dọc mà không đổi bố cục | Chọn lại chính sách fit hoặc letterbox |
| Camera nhìn bị lật khi qua đỉnh | Hướng nhìn gần song song `up` làm cơ sở định hướng suy biến | Giới hạn góc quay tránh cực hoặc dùng bộ điều khiển định hướng có cơ sở ổn định ở cực |

Với một nhãn UI trên viewport có gốc `(vx, vy)`, tọa độ trong toàn cửa sổ cần cộng offset:

```text
screen_x = vx + (x_ndc + 1) × viewportWidth / 2
screen_y = vy + (1 - y_ndc) × viewportHeight / 2
```

Bảng trên mới xét cùng một hệ đơn vị pixel. Nếu lớp UI dùng CSS pixel còn viewport dùng drawing-buffer pixel, cần đổi tỷ lệ tương ứng. Không trộn tọa độ pixel vật lý với pixel CSS trong cùng phép cộng.

Một điểm nằm trong frustum vẫn có thể bị che. Nếu nhãn phải ẩn sau tường, cần một phép kiểm tra che khuất riêng hoặc phương pháp dựa depth phù hợp; chỉ kiểm tra `abs(x_ndc) <= 1` và `abs(y_ndc) <= 1` không làm được điều đó.

## Bài thực hành

Hãy làm phần đề trước, sau đó mới mở gợi ý đối chiếu. Trừ khi nêu khác, dùng camera đối xứng nhìn `-Z`, zoom `1`, không crop, vật song song mặt phẳng ảnh.

### Bài 1. Dự đoán kích thước phối cảnh

Viewport `1600 × 900`, FOV dọc `60°`. Tấm bảng cao `1,5 m`, ở độ sâu `12 m`.

1. Tính chiều cao vùng nhìn tại tấm bảng.
2. Tính chiều cao ảnh lý tưởng bằng pixel.
3. Chuyển tấm bảng về độ sâu `6 m`, không đổi thông số khác. Kết quả mới là bao nhiêu?
4. FOV ngang có bằng `60 × 16/9` không? Giải thích bằng công thức.

<details>
<summary>Tự đối chiếu bài 1</summary>

`H_view = 24 tan(30°) ≈ 13,856 m`.

Chiều cao ảnh `900 × 1,5 / 13,856 ≈ 97,43 px`. Tại `6 m`, chiều cao tăng gấp đôi, khoảng `194,86 px`.

FOV ngang phải tính `2 atan((16/9) tan(30°)) ≈ 91,49°`, không phải `106,67°`. Cần đổi về radian khi gọi `Math.tan`, rồi đổi kết quả `Math.atan` trở lại độ nếu muốn trình bày bằng độ.

</details>

### Bài 2. Trực giao và đổi tỷ lệ màn hình

Camera trực giao có chiều cao vùng nhìn `10 m`, viewport `1200 × 800`.

1. Chiều rộng vùng nhìn và tỷ lệ pixel/mét là bao nhiêu?
2. Một khối cao `2 m`, chính diện, chiếm bao nhiêu pixel theo chiều cao?
3. Đổi viewport thành `800 × 1200`, vẫn giữ chiều cao vùng nhìn `10 m`. Chiều rộng vùng nhìn mới là bao nhiêu?
4. Muốn chứa đủ bàn chơi rộng `12 m`, cao `8 m` trên viewport dọc đó, chiều cao vùng nhìn nhỏ nhất là bao nhiêu?

<details>
<summary>Tự đối chiếu bài 2</summary>

Ban đầu aspect `1,5`, vùng nhìn rộng `15 m`, tỷ lệ `80 px/m`. Khối cao `2 m` chiếm `160 px`.

Sau resize, aspect `2/3`, vùng nhìn rộng `20/3 ≈ 6,667 m`. Do viewport cao `1200 px`, tỷ lệ mới là `120 px/m`; khối cao `2 m` thành `240 px`. Giữ world-height không có nghĩa giữ nguyên số pixel khi chiều cao viewport thay đổi.

Để chứa bàn: `Sy = max(8, 12/(2/3)) = 18 m`, `Sx = 12 m`. Nếu cần lề, phải tăng hơn giá trị vừa khít này.

</details>

### Bài 3. Phân biệt dolly với đổi FOV

Hai tấm cùng cao: tấm A ở độ sâu `8 m`, tấm B ở `24 m`.

1. Tỷ lệ chiều cao ảnh A/B ban đầu là bao nhiêu?
2. Giảm FOV nhưng giữ camera tại chỗ có đổi tỷ lệ đó không?
3. Tiến camera `4 m` theo hướng nhìn có làm tỷ lệ đổi không?
4. Nếu dùng trực giao và vẫn giữ view size, kết luận nào còn đúng?

<details>
<summary>Tự đối chiếu bài 3</summary>

Phối cảnh ban đầu cho A/B bằng `24/8 = 3`. Đổi FOV tại cùng vị trí nhân kích thước hai ảnh bằng cùng một hệ số nên tỷ lệ vẫn là `3`.

Tiến `4 m` làm độ sâu thành `4` và `20 m`, tỷ lệ thành `5`. Với trực giao, hai tấm bằng nhau có kích thước ảnh bằng nhau, tỷ lệ `1`, kể cả khi tịnh tiến camera dọc hướng nhìn mà cả hai vẫn trong near/far. Việc chúng có che nhau không là câu hỏi riêng.

</details>

### Bài 4. Phát hiện lỗi cấu hình

Một dự án chia màn hình `1920 × 1080` thành hai nửa trái/phải bằng nhau. Mỗi camera đang dùng `aspect = 1920/1080`. Nhân vật bị méo tỷ lệ theo chiều ngang, và khi camera tiến gần tường thì một phần tường biến mất. Lập trình viên đề nghị đặt near thành `0` và nhân FOV với `2`.

Hãy chỉ ra ít nhất ba vấn đề trong đề nghị, rồi nêu thứ tự kiểm tra hợp lý.

<details>
<summary>Tự đối chiếu bài 4</summary>

Aspect từng viewport phải là `960/1080 = 8/9`, không phải aspect toàn màn hình. Đổi near không sửa méo tỷ lệ. Near bằng `0` không hợp lệ cho phối cảnh cơ bản. Nhân FOV với `2` tùy tiện thay đổi phạm vi nhìn và có thể tạo góc không hợp lệ; đó không phải phép sửa aspect.

Trước hết sửa viewport/aspect và cập nhật projection. Tiếp theo kiểm tra camera có đi vào tường không, near plane cắt phần nào và khoảng cách tối thiểu thiết kế có hợp lý không. Sau đó điều chỉnh near dương hoặc cơ chế tránh xuyên camera theo yêu cầu, thay vì thay đồng thời mọi tham số.

</details>

### Bài 5. Thiết kế một chính sách camera có thể kiểm chứng

Thiết kế camera cho trò xếp khối trên bàn `8 × 6 m`, khối có thể cao tới `3 m`, hỗ trợ `16/9`, `4/3` và `9/16`. Người chơi phải thấy toàn bộ khu vực hợp lệ và không được nhầm hai khối có cùng kích thước.

Viết một đề xuất ngắn gồm:

- Loại chiếu và lý do.
- Hướng camera, tín hiệu cho chiều cao, cách xử lý vật che ô sau.
- Chính sách fit khi resize, xét cả chiều cao khối chứ không chỉ mặt bàn.
- Điều kiện near/far và tình huống kiểm thử biên.
- Điều nào có thể kiểm tra số học, điều nào cần người chơi thử.

<details>
<summary>Hướng tự đánh giá bài 5</summary>

Trực giao là một lựa chọn có lý do vì giữ tỷ lệ cùng kích thước giữa các độ sâu. Tuy nhiên, phải có hướng nhìn và tín hiệu bóng/viền/lưới/tầng để đọc khối cao; trực giao không tự giải quyết che khuất.

Fit nên dựa trên hình bao của bàn cùng các vị trí khối cao nhất trong cơ sở camera dự kiến. Chiếu các đỉnh hình bao rồi tìm vùng trực giao bao hết, áp dụng aspect và thêm lề. Chỉ dùng `8 × 6` của mặt bàn có thể bỏ sót góc khối cao trên ảnh khi nhìn nghiêng.

Thử khối cao nhất ở từng góc, các khối chồng nhau, viewport dọc hẹp và camera gần/xa giới hạn. Số học kiểm tra chứa khung, tỷ lệ và clipping. Khả năng hiểu độ cao, mức che khuất chấp nhận được và cảm giác điều khiển phải được thử trong cảnh thật với người chơi. Một đáp án phối cảnh vẫn có thể tốt nếu giải thích được tradeoff và có kết quả thử phù hợp.

</details>

## Câu hỏi tự kiểm tra

1. Nếu chỉ đổi ma trận chiếu mà không đổi ma trận view, camera có thật sự chuyển sang điểm quan sát khác không? Vì sao phải tách hai trách nhiệm này?
2. Vì sao tăng near có thể cắt mất vật gần nhưng không phải một phép zoom đối với những điểm vẫn nằm trong frustum?
3. Một điểm có `inside = true` trong bộ kiểm chứng nhưng không xuất hiện trên màn hình. Điều đó đã đủ để kết luận công thức chiếu sai chưa?
4. Giữ FOV dọc khi đổi từ màn hình dọc sang màn hình rộng có thể ảnh hưởng tính công bằng thông tin trong trò nhiều người như thế nào?
5. Khi hai camera phối cảnh và trực giao khớp kích thước tại một mặt phẳng mục tiêu, vì sao không nên hứa toàn bộ cảnh khớp khi chuyển chế độ?
6. Một bộ kiểm tra số học PASS còn thiếu bằng chứng gì trước khi nghiệm thu tích hợp camera vào trò chơi thật?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** View biểu diễn điểm quan sát và cơ sở camera, còn projection ánh xạ dữ liệu camera space sang clip space. Chỉ đổi projection làm thay phạm vi/tỷ lệ ảnh chứ không tạo parallax do di chuyển điểm quan sát; tách chúng giúp chẩn đoán đúng loại lỗi.
2. **Near quyết định ranh giới cắt và phân bố depth.** Với FOV/aspect cố định, công thức X/Y của điểm còn hợp lệ không chứa near. Vật có thể mất vì bị cắt, không phải vì kích thước chiếu đã được thu/phóng.
3. **Chưa.** `inside` chỉ kiểm tra một điểm theo các mặt phẳng giới hạn đã khai báo. Occlusion, back-face, layer, vật liệu, camera được render và phần còn lại của mesh vẫn có thể làm kết quả ảnh khác dự đoán đơn điểm.
4. **Màn hình rộng có thể thấy thêm hai bên tại cùng độ sâu.** Nếu đó là thông tin chiến thuật, cần chủ động chọn chính sách viewport cố định, phạm vi thông tin chung hoặc giới hạn từ logic game; chỉ tăng độ phân giải không phải nguyên nhân hình học của lợi thế này.
5. **Phối cảnh chia X/Y cho độ sâu còn trực giao không chia.** Quan hệ khớp `Sy = 2d tan(v/2)` chỉ được áp tại độ sâu `d` đã chọn; lớp trước/sau có tỷ lệ khác ở phối cảnh nhưng không có thay đổi tương ứng ở trực giao.
6. **Cần thử tích hợp và hình ảnh.** Phải kiểm tra cập nhật projection, resize thực, viewport/CSS pixel, clipping mesh và tín hiệu độ sâu/che khuất trong engine; còn khả năng người chơi đọc bố cục cần quan sát thử nghiệm chơi. Node không thực thi renderer, shader hay GPU của dự án.

</details>

## Checklist nghiệm thu camera

### Hình học và hợp đồng dữ liệu

- [ ] Đã ghi rõ camera nhìn theo trục nào và cách tính độ sâu dương.
- [ ] Biết FOV đang là góc dọc hay góc ngang, toàn phần hay nửa góc.
- [ ] Độ được đổi sang radian ở đúng chỗ.
- [ ] Aspect lấy từ viewport hiện hành, không mặc định từ cả cửa sổ.
- [ ] Near/far, vị trí và kích thước thế giới cùng đơn vị.
- [ ] Đã xử lý điểm sau camera, near/far và viewport kích thước bằng `0`.

### Trải nghiệm và đa nền tảng

- [ ] Đã chọn rõ giữ FOV dọc, giữ FOV ngang, fit mục tiêu hay khung tỷ lệ cố định.
- [ ] Màn hình dọc và màn hình chia đôi không che mất thông tin bắt buộc.
- [ ] Việc một màn hình rộng nhìn thêm hai bên là có chủ đích.
- [ ] Trực giao có đủ tín hiệu độ sâu và chiều cao cho quyết định chơi.
- [ ] Chuyển loại camera chỉ hứa khớp tỷ lệ tại mặt phẳng đã chọn, không hứa khớp cả cảnh.

### Kết xuất và kiểm thử

- [ ] Cập nhật projection sau khi đổi thông số tương ứng.
- [ ] Phân biệt clipping, culling, occlusion và đối tượng không hoạt động.
- [ ] Near/far được chọn theo phạm vi thật, không theo một cặp mặc định vô thức.
- [ ] Có kiểm tra số học tối thiểu và thử hình ảnh riêng trong engine.
- [ ] Chưa coi bộ kiểm tra điểm là bằng chứng mesh luôn hiện hoặc giao diện luôn không bị che.

## Tóm tắt

**Phối cảnh** đưa độ sâu vào mẫu số của phép chiếu X/Y: vật xa nhỏ hơn. **Trực giao** ánh xạ X/Y tuyến tính trong một hộp nhìn: tịnh tiến chỉ theo chiều sâu không đổi kích thước ảnh. Vị trí/hướng camera và loại phép chiếu là hai nhóm lựa chọn khác nhau.

Với phối cảnh đối xứng, công thức cốt lõi là `H_view = 2d tan(v/2)` và `W_view = aspect × H_view`. Với trực giao, bạn chủ động đặt kích thước vùng nhìn bằng đơn vị thế giới. Near/far xác định phạm vi cắt theo trục nhìn và tham gia cách biểu diễn chiều sâu, không phải thanh điều khiển zoom.

Một camera tốt không chỉ cho hình ảnh đẹp ở màn hình của người viết. Nó có quy ước rõ ràng, chính sách resize có chủ đích, lượng thông tin phù hợp với lối chơi và bằng chứng kiểm thử ở những trường hợp biên quan trọng.

## Tài liệu tham khảo

Các công thức và số liệu ví dụ trong bài được suy ra theo quy ước đã khai báo; các liên kết sau giúp đối chiếu thuật ngữ và hợp đồng API:

1. [MDN: WebGL model view projection](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_model_view_projection) — chuỗi biến đổi và vai trò phép chia homogeneous.
2. [Three.js: PerspectiveCamera](https://threejs.org/docs/pages/PerspectiveCamera.html) — ý nghĩa tham số và cập nhật ma trận chiếu của camera phối cảnh.
3. [Three.js: OrthographicCamera](https://threejs.org/docs/pages/OrthographicCamera.html) — giới hạn vùng nhìn và camera trực giao.
4. [Three.js Manual: Cameras](https://threejs.org/manual/pages/cameras.html) — cách quan sát frustum và thử thay đổi camera trong ví dụ thư viện.
5. [OpenGL FAQ: The Depth Buffer](https://www.opengl.org/archives/resources/faq/technical/depthbuffer.htm) — kiến thức nền về near/far và giới hạn độ chính xác depth truyền thống; đây là tài liệu nền tảng cũ, không phải hướng dẫn mặc định cho mọi pipeline hiện đại.
