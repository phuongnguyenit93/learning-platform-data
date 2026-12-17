# Ma trận biến đổi và kết hợp tịnh tiến, quay, co giãn

> **Trọng tâm bài học:** ma trận biến đổi xác định cách đặt một không gian vào không gian khác để gắn bộ phận, vẽ hình và đổi điểm tương tác. **Nguyên tắc cốt lõi:** chốt chiều ánh xạ, loại đại lượng và thứ tự tác dụng trước khi nhân; renderer và phép chọn phải sử dụng cùng một phiên bản transform đã được kiểm tra.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Biểu diễn tịnh tiến, quay và co giãn 2D bằng ma trận thuần nhất 3×3 theo một quy ước đã chốt.
- Tính kết quả của hai thứ tự biến đổi khác nhau và giải thích vì sao chúng không tương đương.
- Kết hợp biến đổi cha–con, phân biệt điểm với vector độ dời và xác định vị trí của một pivot.
- Dùng nghịch đảo affine để đổi điểm thế giới về không gian cục bộ, đồng thời xử lý trường hợp không thể đảo.
- Nhận diện những giới hạn của TRS, của phép phân rã ma trận và của việc áp dụng trực tiếp một mảng số cho API khác.

Bài học dùng các mô hình nhỏ tự xây dựng. Phần triển khai là chương trình Node.js in kết quả và chạy assertion, không phải renderer hay hệ vật lý của một engine. Các phép toán được giữ tách khỏi vẽ để có thể kiểm tra bằng dữ kiện cụ thể.

## 1. Chốt hợp đồng trước khi đọc ma trận

### 1.1. Ma trận đang ánh xạ từ đâu tới đâu?

Giả sử hình một tấm biển được định nghĩa quanh gốc riêng của nó. Tọa độ `(1, 0)` nghĩa là một điểm cách gốc biển một đơn vị theo trục X của biển, không có nghĩa nó nằm tại X = 1 của màn chơi.

Ta đặt tên:

- `M_vehicle`: từ tọa độ cục bộ của xe sang thế giới.
- `M_sign`: từ tọa độ cục bộ của biển sang tọa độ của xe.
- `M_worldSign`: từ tọa độ cục bộ của biển sang thế giới.

Viết đầy đủ chiều ánh xạ giúp phát hiện một lỗi phổ biến: cộng vị trí cha vào vị trí con nhưng bỏ qua việc trục của cha đã quay hoặc co giãn.

Một quy ước ký hiệu hữu ích là `M_đích←nguồn`. Khi ấy:

```text
M_world←sign = M_world←vehicle × M_vehicle←sign
```

Không gian ở giữa phải khớp nhau. Cách ghi này cũng nhắc rằng không thể tùy tiện nhân một phép world→camera với một điểm vẫn đang ở local mà thiếu bước local→world.

### 1.2. Quy ước được dùng xuyên suốt bài

| Thành phần | Quy ước của bài |
| --- | --- |
| Không gian 2D | X tăng sang phải, Y tăng lên trên |
| Góc dương | Quay ngược chiều kim đồng hồ khi nhìn mặt phẳng XY |
| Đơn vị góc trong hàm toán | Radian; 90° tương ứng `Math.PI / 2` |
| Vector trong công thức | Vector cột; kết quả là `p' = M p` |
| Chiều ánh xạ của TRS | Local → parent |
| Thứ tự tác dụng | Trong tích `A B p`, `B` tác dụng trước, rồi `A` |
| Mảng JavaScript | Lưu theo từng hàng: `m00, m01, m02, m10, ...` |
| Đơn vị chiều dài | Đơn vị thế giới giả định, không mặc định là pixel |

**Cách lưu phần tử không quyết định vector là hàng hay cột.** Một mảng được lưu theo hàng vẫn có thể thực hiện đại số vector cột, như chương trình trong bài. Tương tự, một API có thể nhận tham số theo hàng nhưng lưu nội bộ theo cột. Đừng suy thứ tự nhân chỉ từ cụm từ “row-major”.

Một số môi trường 2D dùng Y tăng xuống dưới. Cùng bộ số trong ma trận quay có thể hiện ra theo chiều thị giác khác khi hệ trục đổi. Khi chuyển sang engine, hãy kiểm tra trục, đơn vị góc, thứ tự nhân và ý nghĩa từng hàm thay vì sửa dấu theo cảm giác.

### 1.3. Ma trận là phép ánh xạ, không phải vật thể thứ hai

Ma trận không tự di chuyển mesh, sprite hay collider. Mã vẽ hoặc mô phỏng lấy dữ liệu cục bộ rồi áp dụng phép ánh xạ đó. Nếu hình ảnh dùng một ma trận nhưng collider dùng ba phép cộng tay khác, chúng có thể không còn khớp.

Cũng cần phân biệt:

- **Gán transform:** xác định trạng thái hiện tại bằng một ma trận được tính từ tham số.
- **Tích lũy transform:** nhân thêm một phép biến đổi vào trạng thái cũ.

Tích lũy có thể đúng cho một công cụ chỉnh sửa, nhưng không nên lấy “mỗi frame nhân thêm scale 1,01” thay cho việc đặt kích thước mong muốn từ dữ liệu. Nó phụ thuộc số lần cập nhật và có thể tích lũy sai số. Với một đối tượng có tham số TRS rõ ràng, thường dễ kiểm soát hơn khi giữ tham số làm nguồn rồi dựng lại ma trận khi chúng thay đổi.

## 2. Từ phép biến đổi tuyến tính tới affine

### 2.1. Phần tuyến tính thay đổi hai trục cơ sở

Một phép tuyến tính 2D có dạng:

```text
[ x' ]   [ a  b ] [ x ]
[ y' ] = [ c  d ] [ y ]
```

Tức là:

```text
x' = a x + b y
y' = c x + d y
```

Cột thứ nhất `(a, c)` là nơi vector cơ sở `(1, 0)` đi tới. Cột thứ hai `(b, d)` là nơi `(0, 1)` đi tới. Mọi vector còn lại được ghép từ hai kết quả ấy.

Cách nhìn bằng cột hữu ích khi debug: vẽ gốc đã biến đổi, rồi vẽ hai mũi tên từ gốc theo hai cột. Bạn sẽ thấy ngay trục nào quay, dài hơn hoặc bị lật. Không cần chỉ nhìn chín số rồi đoán hình cuối.

Ma trận đơn vị giữ nguyên mọi điểm và vector:

```text
I = [ 1  0 ]
    [ 0  1 ]
```

Nhưng mọi phép tuyến tính đều giữ gốc tại gốc. Tịnh tiến không giữ gốc, nên một ma trận 2×2 nhân trực tiếp `(x, y)` không đủ để biểu diễn nó.

### 2.2. Thêm tọa độ thuần nhất để biểu diễn tịnh tiến

Đối với một điểm, ta dùng bộ ba `(x, y, 1)`:

```text
[ x' ]   [ a  b  tx ] [ x ]
[ y' ] = [ c  d  ty ] [ y ]
[ 1  ]   [ 0  0   1 ] [ 1 ]
```

Do đó:

```text
x' = a x + b y + tx
y' = c x + d y + ty
```

Đây là phép **affine**: phần tuyến tính kết hợp với tịnh tiến. Trong phạm vi bài, hàng cuối luôn là `(0, 0, 1)`. Ma trận chiếu phối cảnh không tuân theo toàn bộ giả định này và không được đưa vào bộ hàm affine của ví dụ.

Một phép affine khả nghịch bảo toàn đường thẳng và quan hệ song song, nhưng không nhất thiết giữ góc, khoảng cách hoặc diện tích. Khi phép biến đổi suy biến, một đường còn có thể bị ép thành điểm. Vì vậy, đừng mặc định một transform có scale khác nhau trên hai trục vẫn giữ mọi phép đo hình học như cũ.

### 2.3. Điểm và vector độ dời có cùng hai thành phần nhưng khác ngữ nghĩa

Một độ dời dùng `(dx, dy, 0)`, nên tịnh tiến không tác động lên nó:

```text
[ dx' ]   [ a  b  tx ] [ dx ]
[ dy' ] = [ c  d  ty ] [ dy ]
[  0  ]   [ 0  0   1 ] [  0 ]
```

Ví dụ với phép tịnh tiến `(10, 4)`:

- Điểm `(1, 0)` trở thành `(11, 4)`.
- Độ dời `(1, 0)` vẫn là `(1, 0)`.

Nếu dùng hàm biến đổi điểm cho hướng nhìn, vị trí của đối tượng sẽ bị cộng vào hướng. Ngược lại, dùng hàm vector cho tọa độ đỉnh sẽ làm mất phần đặt đối tượng vào thế giới.

Một vector được co giãn hoặc quay có thể đổi độ dài. Chỉ chuẩn hóa sau phép biến đổi nếu đầu ra thực sự cần là **hướng đơn vị**. Với độ dời hoặc vận tốc có độ lớn mang ý nghĩa, chuẩn hóa sẽ làm mất thông tin ấy.

Pháp tuyến bề mặt là một trường hợp riêng: khi có co giãn không đều, không dùng máy móc cùng phép biến đổi với tiếp tuyến. Trong 3D, pháp tuyến thường cần nghịch đảo chuyển vị của phần tuyến tính rồi chuẩn hóa. Chủ đề này quan trọng cho ánh sáng nhưng không được triển khai bằng hàm `vector` của ví dụ dưới đây.

## 3. Ba phép cơ bản và thứ tự tác dụng

### 3.1. Tịnh tiến

```text
T(tx, ty) = [ 1  0  tx ]
            [ 0  1  ty ]
            [ 0  0   1 ]
```

Với điểm `(2, 1)` và `T(5, -3)`, kết quả là `(7, -2)`. Tịnh tiến nói trên được biểu diễn trong hệ trục của **đích ánh xạ đang xét**, không phải mặc định trong trục màn hình.

### 3.2. Quay quanh gốc

Theo hệ Y hướng lên của bài:

```text
R(θ) = [ cosθ  -sinθ  0 ]
       [ sinθ   cosθ  0 ]
       [   0      0   1 ]
```

Với `θ = π/2`, `(1, 0)` đi tới `(0, 1)`. Trong tính toán số thực, một thành phần có thể là khoảng `6,12 × 10^-17` thay vì đúng 0. Điều đó cần được kiểm tra bằng dung sai phù hợp, không phải sửa kết quả bằng cách làm tròn mọi phép nhân.

Một phép quay thuần túy giữ độ dài và góc, và có nghịch đảo `R(-θ)`. Tính chất này không cho phép lấy chuyển vị của cả ma trận TRS có scale/tịnh tiến rồi coi đó là nghịch đảo.

### 3.3. Co giãn theo trục

```text
S(sx, sy) = [ sx   0  0 ]
            [  0  sy  0 ]
            [  0   0  1 ]
```

- `(sx, sy) = (2, 2)`: co giãn đều, các độ dài nhân hai.
- `(2, 1)`: chiều theo X được nhân hai nhưng Y giữ nguyên.
- `(-1, 1)`: phản chiếu qua trục Y.
- `(0, 1)`: ép mọi điểm lên một đường, làm mất một chiều thông tin.

Scale bằng 0 vẫn có kết quả thuận hợp lệ. Nó không có nghịch đảo duy nhất: nhiều điểm cục bộ khác nhau đã rơi vào cùng một điểm đích. Không thay scale bằng số rất nhỏ chỉ để “né lỗi inverse” nếu thao tác chọn hoặc vật lý còn đòi hỏi vị trí cục bộ chính xác.

### 3.4. TRS không phải ba từ có thể đổi chỗ

Với quy ước vector cột, một bố trí thường gặp là:

```text
M = T R S
p_parent = T (R (S p_local))
```

Nghĩa là co giãn trong trục local, quay kết quả, rồi đặt nó vào parent.

Viết phần tử ra sẽ thấy scale tác động lên hai cột cơ sở:

```text
T R S = [ cosθ sx  -sinθ sy  tx ]
        [ sinθ sx   cosθ sy  ty ]
        [    0         0      1 ]
```

Tích hai ma trận không phải nhân từng ô tương ứng. Phần tử hàng `i`, cột `j` của `C=A B` là tổng các tích `A[i,k] B[k,j]` theo chỉ số `k`. Trong ma trận 3×3, có ba hạng cho tổng đó. Với affine, hàng cuối cố định giúp rút gọn công thức, như hàm `mul` ở phần triển khai. Tính ma trận ghép một lần cho nhiều đỉnh thường dễ quản lý hơn áp dụng riêng từng T, R, S tại mọi nơi.

Cho:

```text
p = (1, 0)
S = S(2, 1)
R = R(π/2)
T = T(5, 2)
```

| Tích | Các bước tác dụng lên điểm | Kết quả |
| --- | --- | --- |
| `T R S` | `(1,0)` → `(2,0)` → `(0,2)` → `(5,4)` | `(5,4)` |
| `R T S` | `(1,0)` → `(2,0)` → `(7,2)` → `(-2,7)` | `(-2,7)` |

Ở dòng thứ hai, cả phần tịnh tiến bị quay quanh gốc. Đó không phải sai số làm tròn mà là một phép ánh xạ khác.

Phép nhân ma trận có tính kết hợp: `(A B) C = A (B C)` trong đại số chính xác. Điều này cho phép tính trước `M = A B C` rồi dùng nó cho nhiều điểm. Nhưng nó **không** cho phép hoán vị `A B` thành `B A`. Máy tính dùng số thực hữu hạn nên hai cách nhóm phép tính cũng có thể chênh rất nhỏ về số học.

### 3.5. Nhân thêm ở trái hoặc phải mang ý nghĩa khác nhau

Giả sử `M` ánh xạ local→world:

- `M_new = T_world M`: tịnh tiến kết quả trong trục world.
- `M_new = M T_local`: đưa điểm đi trong local trước khi áp dụng toàn bộ `M`.

Nếu `M` có quay và scale, một đơn vị dịch theo local có thể không tương ứng một đơn vị theo X world. Đối với xoay cũng cần biết gốc quay đang nằm ở đâu; “xoay theo world” không đồng nghĩa chắc chắn “xoay tại tâm đối tượng”.

Nên đặt tên hàm theo ý định, như `moveInParentAxes`, thay vì một hàm `applyTransform` mà người gọi phải nhớ thứ tự nhân được giấu bên trong.

## 4. Cha–con, pivot và nghịch đảo

### 4.1. Biến đổi cha–con là hợp thành các ánh xạ

```text
p_world = M_vehicle M_sign p_sign
```

Tọa độ local của biển không đổi khi xe chuyển động. Cái đổi là ma trận từ xe ra thế giới và do đó ma trận tổng của biển. Với nhiều cấp, ta tiếp tục nhân từ gốc cây tới lá theo cùng quy ước.

```mermaid
flowchart LR
    A["Điểm trong hình biển"] --> B["Trừ pivot cục bộ"]
    B --> C["Co giãn và quay"]
    C --> D["Đặt vào vị trí gắn trên xe"]
    D --> E["Biến đổi xe sang thế giới"]
    E --> F["Điểm thế giới để vẽ hoặc đối chiếu"]
    F --> G["Nghịch đảo để đổi điểm chọn về biển"]
    G --> H["Kiểm tra miền hình học cục bộ"]
```

Sơ đồ là chuỗi ý nghĩa. Trong mã, bước B–D có thể được tính thành một ma trận local duy nhất, không cần tạo một thực thể scene riêng cho từng phép.

### 4.2. Hai câu hỏi pivot khác nhau

**Quay các điểm đang nằm trong cùng hệ quanh điểm `q`:**

```text
M = T(q) R T(-q)
```

Trước hết đưa `q` về gốc, quay, rồi trả gốc về vị trí `q`. Chính `q` không di chuyển.

**Gắn pivot local `a` của một asset vào anchor `b` của parent:**

```text
M_parent←asset = T(b) R S T(-a)
```

Sau ánh xạ này, `a` đi tới `b`, bất kể góc hoặc scale, vì `T(-a)` đưa `a` về gốc trước. Đây là ý nghĩa khác với cộng một độ dời `b` vào toàn bộ hình vốn đã đặt tại `a`.

Ví dụ, asset có pivot `(1,0)`, anchor cần ở `(5,6)`, scale `(2,1)` và quay 90°:

- Pivot `(1,0)` đi tới `(5,6)`.
- Điểm `(2,0)` cách pivot một đơn vị local X; sau scale và quay, nó ở `(5,8)`.

Ghi rõ vị trí trong dữ liệu là “tọa độ của pivot” hay “tọa độ gốc asset”. Đổi pivot mà giữ nguyên cùng một trường `position` có thể làm hình nhảy nếu hai bên đang dùng hai nghĩa khác nhau.

### 4.3. Đổi ngược phải đảo cả phép lẫn thứ tự

Nếu `M = T R S` và các scale khác 0:

```text
M^-1 = S^-1 R^-1 T^-1
```

Vì muốn hoàn tác, ta phải bỏ tịnh tiến trước, rồi bỏ quay, cuối cùng bỏ scale.

Với dạng tổng quát `M=[A,t; 0,1]`, phần tuyến tính là `A=[a,b; c,d]`. Nếu `det(A)=a d-b c` khác 0 trong toán học chính xác:

```text
A^-1 = (1 / det(A)) [ d  -b ]
                     [ -c  a ]

M^-1 = [ A^-1  -A^-1 t ]
       [   0       1    ]
```

Phần tịnh tiến của inverse không chỉ là `-t`: nó còn phải được biến đổi bởi `A^-1`. Định thức âm cho biết phần tuyến tính đảo định hướng, chẳng hạn phản chiếu một trục; điều đó không có nghĩa phép biến đổi không thể đảo. Định thức bằng 0 mới là điều kiện mất khả nghịch trong đại số chính xác. Trong mã số thực còn cần kiểm tra độ ổn định và miền giá trị, không chỉ phép so sánh với 0.

Với cây cha–con:

```text
(M_parent M_local)^-1 = M_local^-1 M_parent^-1
```

Để kiểm tra con trỏ đã nằm trong biển, không bắt buộc dựng một công thức va chạm mới cho mọi góc quay. Có thể:

1. Nhận điểm con trỏ đã ở world.
2. Tính nghịch đảo của `M_worldSign`.
3. Đổi điểm world về local của biển.
4. Kiểm tra với hình chữ nhật local đã biết.

Khi scale bằng 0 hoặc ma trận gần suy biến ở độ chính xác đang dùng, bước 2 phải trả một kết quả không thể chọn, chứ không được coi con trỏ nằm tại `(0,0)`.

### 4.4. Giữ nguyên world khi chuyển parent

Nếu muốn chuyển một biển từ xe này sang xe khác mà giữ nguyên toàn bộ phép biến đổi thế giới:

```text
M_localNew = inverse(M_parentNew) M_worldOld
```

Phép này chỉ khả thi khi parent mới đảo được. Sau khi tính, cần xác nhận:

```text
M_parentNew M_localNew ≈ M_worldOld
```

Không chỉ trừ vị trí hai xe. Góc, scale và shear cũng tham gia. Nếu engine chỉ cho lưu TRS mà ma trận local mới có shear, cần một chính sách khác: đổi cây, thêm node trung gian hoặc chấp nhận không giữ nguyên toàn bộ hình. Không được âm thầm bỏ phần shear rồi báo rằng chuyển parent không đổi kết quả.

## 5. Ví dụ hoàn chỉnh: biển gắn trên xe thư

### 5.1. Hợp đồng và kết quả cần đạt

Ta có một xe thư và một biển chữ nhật dùng làm vùng tương tác. Không gian theo hệ Y hướng lên đã chốt ở đầu bài.

- Xe đặt tại `(10,4)`, quay 90°, không đổi kích thước.
- Gốc biển đặt tại `(3,0)` trong không gian xe.
- Biển quay -90° so với xe và scale `(2,1)` theo trục local.
- Hình biển local là hình chữ nhật đóng `[-1,1] × [-1,1]`.
- Điểm đúng trên biên được tính là nằm trong biển. Không có vùng mở rộng chọn bổ sung.
- Ma trận suy biến hoặc quá kém ổn định theo ngưỡng của mẫu làm thao tác chọn bị từ chối có lý do.

Kết quả mong đợi:

| Dữ kiện local | Kết quả world |
| --- | --- |
| Gốc biển `(0,0)` | `(10,7)` |
| Góc `(1,1)` | `(12,8)` |
| Độ dời `(1,0)` | `(2,0)` |
| Bốn góc | `(8,6)`, `(12,6)`, `(12,8)`, `(8,8)` |

Điểm world `(12,8)` phải được nhận vì nó nằm trên góc. Điểm `(12.4,8)` phải bị từ chối vì local X = 1,2. Hai góc quay cộng lại thành 0° trong trường hợp này, nhưng cách cộng góc đơn giản ấy không thay thế được phép hợp thành tổng quát.

### 5.2. Chương trình tự chứa

Lưu khối sau thành `bien-xe.cjs`, chạy `node bien-xe.cjs`. Không cần thư viện ngoài. Mã dùng API assert tích hợp của Node để dừng ngay khi một bất biến mẫu sai.

```javascript
const assert = require("node:assert/strict");

// Mảng theo hàng; phép toán theo vector cột.
// Chỉ chấp nhận affine 2D, không chấp nhận ma trận phối cảnh.
function finite(...xs) {
  if (!xs.every(x => typeof x === "number" && Number.isFinite(x))) {
    throw new TypeError("Cần các số hữu hạn");
  }
}

function affine(a, b, tx, c, d, ty) {
  finite(a, b, tx, c, d, ty);
  return Object.freeze([a, b, tx, c, d, ty, 0, 0, 1]);
}

function checkMatrix(m) {
  if (!Array.isArray(m) || m.length !== 9) {
    throw new TypeError("Cần mảng affine 3x3");
  }
  finite(...m);
  if (m[6] !== 0 || m[7] !== 0 || m[8] !== 1) {
    throw new TypeError("Hàng cuối phải là [0, 0, 1]");
  }
}

function checkPair(p) {
  if (!Array.isArray(p) || p.length !== 2) {
    throw new TypeError("Cần một cặp [x, y]");
  }
  finite(...p);
}

const identity = () => affine(1, 0, 0, 0, 1, 0);
const translate = (x, y) => affine(1, 0, x, 0, 1, y);
const scale = (x, y) => affine(x, 0, 0, 0, y, 0);

function rotate(rad) {
  finite(rad);
  const c = Math.cos(rad), s = Math.sin(rad);
  return affine(c, -s, 0, s, c, 0);
}

// Trả A * B: B tác dụng trước A. Không sửa đầu vào.
function mul(A, B) {
  checkMatrix(A);
  checkMatrix(B);
  return affine(
    A[0] * B[0] + A[1] * B[3],
    A[0] * B[1] + A[1] * B[4],
    A[0] * B[2] + A[1] * B[5] + A[2],
    A[3] * B[0] + A[4] * B[3],
    A[3] * B[1] + A[4] * B[4],
    A[3] * B[2] + A[4] * B[5] + A[5]
  );
}

function point(M, p) {
  checkMatrix(M);
  checkPair(p);
  const out = [
    M[0] * p[0] + M[1] * p[1] + M[2],
    M[3] * p[0] + M[4] * p[1] + M[5]
  ];
  finite(...out);
  return out;
}

function vector(M, v) {
  checkMatrix(M);
  checkPair(v);
  const out = [
    M[0] * v[0] + M[1] * v[1],
    M[3] * v[0] + M[4] * v[1]
  ];
  finite(...out);
  return out;
}

function trs(x, y, rad, sx, sy) {
  return mul(translate(x, y), mul(rotate(rad), scale(sx, sy)));
}

function anchored(x, y, rad, sx, sy, pivotX, pivotY) {
  return mul(trs(x, y, rad, sx, sy), translate(-pivotX, -pivotY));
}

// null: không có nghịch đảo dùng được theo chính sách số học mẫu.
function inverse(M) {
  checkMatrix(M);
  const k = Math.max(Math.abs(M[0]), Math.abs(M[1]),
                     Math.abs(M[3]), Math.abs(M[4]));
  if (k === 0) return null;
  const a = M[0] / k, b = M[1] / k;
  const c = M[3] / k, d = M[4] / k;
  const det = a * d - b * c;
  if (Math.abs(det) <= 1e-12) return null;
  const ia = d / det / k, ib = -b / det / k;
  const ic = -c / det / k, id = a / det / k;
  const tx = -(ia * M[2] + ib * M[5]);
  const ty = -(ic * M[2] + id * M[5]);
  if (![ia, ib, tx, ic, id, ty].every(Number.isFinite)) return null;
  return affine(ia, ib, tx, ic, id, ty);
}

function pickClosedRect(worldMatrix, worldPoint) {
  checkPair(worldPoint);
  const inv = inverse(worldMatrix);
  if (inv === null) {
    return { ok: false, reason: "non-invertible-or-unstable", local: null };
  }
  const p = point(inv, worldPoint);
  // Dung sai local nhỏ, riêng cho biên của ví dụ có kích thước khoảng 1.
  const e = 1e-9;
  const inside = p[0] >= -1 - e && p[0] <= 1 + e &&
                 p[1] >= -1 - e && p[1] <= 1 + e;
  return { ok: inside, reason: inside ? "inside" : "outside", local: p };
}

function reparentKeepWorld(oldWorld, newParent) {
  checkMatrix(oldWorld);
  const inv = inverse(newParent);
  return inv === null ? null : mul(inv, oldWorld);
}

function near(actual, expected, eps = 1e-9) {
  assert.equal(actual.length, expected.length);
  actual.forEach((x, i) => {
    assert.ok(Math.abs(x - expected[i]) <= eps * Math.max(1, Math.abs(expected[i])),
      `Sai tại ${i}: nhận ${x}, cần ${expected[i]}`);
  });
}

const quarter = Math.PI / 2;
const vehicle = trs(10, 4, quarter, 1, 1);
const sign = trs(3, 0, -quarter, 2, 1);
const world = mul(vehicle, sign);
const before = JSON.stringify([vehicle, sign]);

near(point(world, [0, 0]), [10, 7]);
near(point(world, [1, 1]), [12, 8]);
near(vector(world, [1, 0]), [2, 0]);
near(mul(identity(), world), world);
near(mul(world, identity()), world);

const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
const expected = [[8, 6], [12, 6], [12, 8], [8, 8]];
corners.forEach((p, i) => near(point(world, p), expected[i]));
const invWorld = inverse(world);
assert.notEqual(invWorld, null);
corners.forEach(p => near(point(invWorld, point(world, p)), p));
assert.equal(pickClosedRect(world, [12, 8]).ok, true);
assert.equal(pickClosedRect(world, [12.4, 8]).ok, false);

// Hai thứ tự tạo hai phép ánh xạ khác nhau.
const T = translate(5, 2), R = rotate(quarter), S = scale(2, 1);
near(point(mul(T, mul(R, S)), [1, 0]), [5, 4]);
near(point(mul(R, mul(T, S)), [1, 0]), [-2, 7]);
near(point(mul(sign, vehicle), [1, 1]), [8, -18]);

// Pivot local [1, 0] phải trùng anchor [5, 6].
const withPivot = anchored(5, 6, quarter, 2, 1, 1, 0);
near(point(withPivot, [1, 0]), [5, 6]);
near(point(withPivot, [2, 0]), [5, 8]);

// Parent mới: vẫn giữ nguyên ma trận world của biển.
const newParent = trs(-4, 2, 0, 1, 1);
const newLocal = reparentKeepWorld(world, newParent);
assert.notEqual(newLocal, null);
near(mul(newParent, newLocal), world);

// Scale âm còn đảo được; scale 0 thì không.
const reflected = trs(3, 4, Math.PI / 3, -2, 1);
const invReflected = inverse(reflected);
assert.notEqual(invReflected, null);
near(point(invReflected, point(reflected, [0.25, -0.5])), [0.25, -0.5]);
assert.equal(inverse(scale(0, 1)), null);
assert.equal(pickClosedRect(scale(0, 1), [0, 0]).reason,
             "non-invertible-or-unstable");
assert.equal(reparentKeepWorld(world, scale(0, 1)), null);
assert.equal(inverse(scale(1e-14, 1)), null);
assert.throws(() => rotate(Infinity), TypeError);
assert.throws(() => point(world, [NaN, 0]), TypeError);
assert.throws(() => point([1, 0, 0, 0, 1, 0, 0.2, 0, 1], [0, 0]), TypeError);
assert.equal(JSON.stringify([vehicle, sign]), before);

const printable = p => p.map(x => Number(x.toFixed(6)));
console.log("Gốc biển:", printable(point(world, [0, 0])));
console.log("Góc local [1,1]:", printable(point(world, [1, 1])));
console.log("Độ dời local [1,0]:", printable(vector(world, [1, 0])));
console.log("Chọn [12,8]:", pickClosedRect(world, [12, 8]).reason);
console.log("Chọn [12.4,8]:", pickClosedRect(world, [12.4, 8]).reason);
console.log("PASS: transform, thứ tự, pivot, inverse và biên");
```

Đầu ra chính:

```text
Gốc biển: [ 10, 7 ]
Góc local [1,1]: [ 12, 8 ]
Độ dời local [1,0]: [ 2, 0 ]
Chọn [12,8]: inside
Chọn [12.4,8]: outside
PASS: transform, thứ tự, pivot, inverse và biên
```

### 5.3. Vì sao chọn thiết kế này?

**Một quy ước xuyên suốt.** `mul(A,B)` luôn mang nghĩa `A B`. Hai hàm `point` và `vector` buộc người gọi chọn ngữ nghĩa, thay vì một tham số `w` dễ bị đặt sai ở nhiều nơi.

**Giữ matrix bất biến trong bộ hàm.** Các factory trả mảng đóng băng, còn phép nhân tạo kết quả mới. Vì vậy việc tính world không vô tình sửa local của biển hoặc transform xe đang được chỗ khác sử dụng. Đây là lựa chọn minh họa tính rõ ràng, không phải khẳng định mọi engine phải cấp phát mảng cho mỗi phép tính.

**Chọn ở local thay vì viết lại collider world theo từng góc.** Khi inverse tồn tại, hình chữ nhật local là một vùng có ý nghĩa ổn định. Cách này còn dùng được khi world transform chứa shear. Nó không biến hình chữ nhật local thành một hình chữ nhật thẳng trục ở world.

**Tách “không chọn được” khỏi “ngoài hình”.** `non-invertible-or-unstable` cho biết ánh xạ không dùng được cho phép đổi ngược. `outside` cho biết phép đổi hợp lệ nhưng điểm nằm ngoài. Giao diện có thể cùng không kích hoạt tương tác, song log và quyết định sửa dữ liệu cần hai lý do riêng.

**Không lấy làm tròn làm nguồn dữ liệu.** `printable` chỉ làm đầu ra console dễ đọc. Mọi kiểm tra và phép đổi ngược dùng số chưa làm tròn. Nếu làm tròn ma trận sau từng frame, sai số có thể tích lũy và làm hỏng những phép khứ hồi vốn ổn định.

### 5.4. Giới hạn số học và biên của mẫu

`inverse` chuẩn hóa bốn phần tử tuyến tính bằng một độ lớn chung trước khi tính định thức. Ngưỡng `1e-12` là chính sách đơn giản để từ chối trường hợp quá kém ổn định trong mẫu, không phải một chuẩn dung sai cho mọi game. Nó cũng không phải phép tính đầy đủ số điều kiện của ma trận.

Một ma trận rất nhỏ nhưng co giãn đều vẫn có thể vượt qua phép kiểm tra tỷ lệ này; khi đổi ngược, sai số điểm world có thể bị khuếch đại thành sai số local lớn. Game thực cần giới hạn kích thước có ý nghĩa, phạm vi tọa độ, độ chính xác và thao tác tương tác mong muốn. Không chỉ chọn một `epsilon` cho toàn dự án.

Dung sai `1e-9` trong vùng chọn là **đơn vị local** của hình vuông kích thước khoảng 1. Nó hỗ trợ sai số quanh biên, không có nghĩa người chơi được thêm một vùng chạm bằng `1e-9` pixel. Nếu thiết kế cần vùng chạm 8 pixel, phải chuyển yêu cầu đó qua camera và scale hoặc xử lý trong không gian giao diện thích hợp.

Bộ hàm từ chối `NaN`, vô cực, sai kích thước và ma trận không affine. Nó chưa có hệ scene graph, cache, parser cấu hình, camera, renderer hoặc vật lý. Muốn thêm các phần đó cần giữ rõ nơi cập nhật transform và thời điểm tính lại trước khi dùng, thay vì coi assertion của phòng thử là chứng nhận cho một engine hoàn chỉnh.

## 6. Những điểm cần giữ khi mở rộng sang game thật

### 6.1. Scale không đều có thể tạo shear qua phân cấp

Xét một parent co giãn `(2,1)` và một child quay 45°. Phần tuyến tính tổng là `S(2,1) R(π/4)`. Hai cột của nó không còn vuông góc:

```text
Cột X = (√2, √2/2)
Cột Y = (-√2, √2/2)
Tích vô hướng = -2 + 1/2 = -3/2
```

Vì thế một hình vuông có thể thành hình bình hành, không chỉ là hình chữ nhật được quay. Không thể luôn lấy độ dài hai cột và một góc rồi khôi phục đúng bằng `R S` đơn giản. Việc một engine lưu node riêng bằng TRS không đảm bảo mọi ma trận world trong cây đều có thể phân rã thành TRS không shear.

Khi asset hoặc collider không chấp nhận shear, hãy thiết kế lại phân cấp: tách node bố trí khỏi node chỉnh kích thước, hạn chế scale không đều ở tổ tiên hoặc dùng hình học đã chuẩn bị cho trường hợp đó. Đừng sửa bằng cách chuẩn hóa từng cột của world rồi bỏ qua phần biến dạng mà không xác định tác động.

### 6.2. Không thay hình đã biến đổi bằng một AABB mà không nói rõ

Muốn tạo AABB world của một hình chữ nhật local, có thể biến đổi cả bốn góc rồi lấy min/max theo từng trục. AABB đó chứa hình gốc nhưng thường rộng hơn khi có quay hoặc shear. Nó phù hợp làm bước lọc nhanh; không mặc định là vùng tương tác chính xác.

Nếu đã có world point và inverse ổn định, kiểm tra điểm trong hình local cho phép giữ đúng hình chữ nhật đã biến đổi. Với đường tròn và scale không đều, hình world thành ellipse. Kiểm tra khoảng cách world bằng một bán kính nhân “scale lớn nhất” chỉ là một phép bao, không phải nghiệm hình học chính xác.

### 6.3. Cache phải có quy tắc làm mới

Có thể cache `worldMatrix` và `worldInverse` để tránh tính lại cho nhiều điểm trong cùng frame. Nhưng nếu transform cha thay đổi, world của mọi hậu duệ liên quan cũng cũ.

Một giao thức nhỏ có thể là:

1. Đánh dấu node local bẩn khi tham số thay đổi.
2. Cập nhật world từ cha trước rồi tới con.
3. Chỉ dựng inverse từ đúng phiên bản world vừa tính.
4. Cho renderer và hit-test sử dụng cùng phiên bản đó.

Không lấy inverse của frame trước cho input hiện tại nếu hình đã được vẽ bằng world mới. Cũng cần xác định hệ thống chơi dùng transform mô phỏng hay transform nội suy trình bày khi kiểm tra tương tác; trộn chúng không có chính sách có thể tạo cảm giác hình ở đây nhưng vùng chọn ở chỗ khác.

### 6.4. Sang 3D, thêm một chiều không làm mất hợp đồng

Một affine 3D dùng ma trận 4×4 với hàng cuối `(0,0,0,1)` theo vector cột. Điểm có `w=1`, độ dời có `w=0`. Phần tuyến tính là 3×3 và tịnh tiến nằm ở cột cuối trong cách viết này.

Quan hệ `M_worldChild = M_worldParent M_localChild` và công thức gắn pivot vẫn giữ nguyên cấu trúc. Nhưng quay 3D có ba trục, thứ tự quay quanh các trục không hoán đổi tùy ý. Nếu dùng Euler, cần chốt rõ thứ tự và trục; dùng quaternion không tự xóa yêu cầu biết phép quay đang áp dụng trước hay sau.

Phép chiếu phối cảnh còn có bước xử lý `w`. Không đưa nó vào hàm `inverse` affine 2D ở trên. Một điểm màn hình 3D nói chung không xác định duy nhất một điểm world nếu thiếu độ sâu hoặc bề mặt giao cần chọn.

Khi giao tiếp GPU hoặc thư viện, xác minh cách lưu ma trận, quy tắc nhân, hệ tay trái/phải và tọa độ clip bằng một cảnh thử tối thiểu có gốc cùng ba trục. Chuyển vị mảng cho tới khi “trông đúng” trên một hình đối xứng không đủ làm bằng chứng đúng quy ước.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Vì sao gây lỗi | Cách sửa cụ thể |
| --- | --- | --- |
| Ghi `R T` trong khi muốn đối tượng quay tại chỗ rồi đặt vào vị trí | Tịnh tiến cũng bị quay quanh gốc | Viết chuỗi tác dụng lên một điểm cụ thể; dùng `T R` cho đúng ý định đã chốt |
| Cộng vị trí parent và child, bỏ phần cơ sở | Child không đi theo trục parent đã quay hoặc scale | Nhân đầy đủ `M_parent M_local` |
| Dùng hàm biến đổi điểm cho hướng | Tịnh tiến lọt vào hướng | Tách API điểm `w=1` và độ dời `w=0` |
| Truyền 90 vào `Math.sin` vì dữ liệu ghi độ | Hàm toán đang nhận radian | Chuyển độ sang radian ở ranh giới nhập, đặt tên trường như `angleDeg`/`angleRad` |
| Giả định API row-major chắc chắn nhân vector hàng | Trộn cách lưu với đại số | Đọc hợp đồng API và kiểm tra phép tịnh tiến bất đối xứng như `(5,2)` |
| Dùng chuyển vị của TRS làm inverse | Transpose không hoàn tác tịnh tiến và scale tổng quát | Dùng inverse phù hợp và kiểm tra khứ hồi |
| Khi inverse lỗi, dùng ma trận đơn vị | Con trỏ bị diễn giải như thể local trùng world | Trả trạng thái không thể đổi, không thực hiện thao tác chọn |
| Lấy world AABB làm vùng chính xác sau quay | Các góc bao chứa thêm vùng không thuộc hình | Dùng AABB để lọc rồi kiểm tra local hoặc hình world thực |

Các ca thử tốt nên bất đối xứng: vị trí X/Y khác nhau, scale hai trục khác nhau, điểm không ở gốc và góc không phải lúc nào cũng 0°. Chỉ thử hình vuông ở gốc với scale đều có thể che nhiều lỗi đổi hàng/cột hoặc đổi thứ tự.

## Bài thực hành

### Bài 1. Hai thứ tự không tương đương

Cho điểm `p=(2,1)`, `S=S(2,1)`, `R=R(π/2)` và `T=T(4,-1)`. Dùng đúng quy ước vector cột của bài.

1. Tính từng bước của `T R S p`.
2. Tính từng bước của `R T S p`.
3. Nêu phép biến đổi nào tác động tới phần tịnh tiến trong trường hợp thứ hai.

Đầu ra là hai bảng dấu vết, không chỉ hai tọa độ cuối.

### Bài 2. Biển trên xe với phép phản chiếu

Một xe có `M_parent=T(6,2) R(π/2)`. Biển có `M_local=T(2,0) S(-1,2)`. Hình biển vẫn là miền đóng `[-1,1]²`.

1. Tính vị trí world của gốc biển và của điểm local `(1,1)`.
2. Tính độ dời world tương ứng với local `(1,0)`.
3. Đổi điểm world `(4,3)` về local và kết luận nó có nằm trong biển không.
4. Nếu scale X của biển đổi thành 0, giải thích thao tác chọn nên trả gì, không cần bịa một tọa độ local.

### Bài 3. Anchor của pivot và chuyển parent

Một asset có pivot local `a=(1,2)`. Cần đặt pivot tại anchor `b=(5,6)` của world, quay 90° và scale `(2,1)`. Không có parent ở bước đầu.

1. Viết ma trận ghép, rồi tính nơi pivot và điểm local `(2,2)` đi tới.
2. Sau đó gắn asset vào parent mới chỉ tịnh tiến `(10,-3)` mà muốn giữ nguyên world. Viết công thức local mới và tính anchor của pivot trong parent mới.
3. Nêu điều kiện chặn nếu parent mới là `T(10,-3) S(0,1)`.

### Bài 4. Vùng chọn khi parent đổi và cache chưa cập nhật

Một bảng có vùng local đóng `[-1,1]²`, local transform `L=T(1,0) R(π/4)`. Parent chỉ có tịnh tiến và scale, theo đúng hệ Y hướng lên và vector cột:

- Ở phiên bản 10: `P0=T(2,1) S(2,1)`. Cache chứa `M0=P0 L` và inverse của nó.
- Ở phiên bản 11: parent đổi thành `P1=T(5,2) S(2,1)`; renderer đã vẽ với `M1=P1 L`.
- Điểm chọn đã ở world là `q=(7+√2, 2+√2/2)`. Không có camera hoặc vùng chọn mở rộng trong bài tập.

Hãy nộp một hồ sơ kiểm tra gồm:

1. Ma trận `M1`, hai cột tuyến tính và tích vô hướng của chúng; kết luận có thể thay chính xác bằng `R S` (scale local trước, quay sau) không shear hay không.
2. Tọa độ local của `q` khi dùng inverse đúng phiên bản 11 và khi dùng cache phiên bản 10. Ghi rõ phép chọn đúng và biểu hiện lỗi nếu bỏ qua kiểm tra phiên bản.
3. Một giao thức làm mới cache có điều kiện chấp nhận/từ chối, để render và hit-test dùng cùng một ánh xạ.
4. Cách xử lý độc lập nếu parent mới là `T(5,2) S(0,1)`: không tự thay inverse bằng đơn vị và không kết luận điểm chỉ là “ngoài hình”.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Hai bảng dấu vết cùng xuất phát từ `(2,1)`:

| Bước của `T R S` | Điểm sau bước |
| --- | --- |
| Bắt đầu | `(2,1)` |
| `S(2,1)` | `(4,1)` |
| `R(π/2)` | `(-1,4)` |
| `T(4,-1)` | `(3,3)` |

| Bước của `R T S` | Điểm sau bước |
| --- | --- |
| Bắt đầu | `(2,1)` |
| `S(2,1)` | `(4,1)` |
| `T(4,-1)` | `(8,0)` |
| `R(π/2)` | `(0,8)` |

Ở tích thứ hai, `R` quay cả kết quả của tịnh tiến; do đó không chỉ hình mà cả phần đặt hình vào hệ đích chịu phép quay quanh gốc. Đây là khác biệt về phép ánh xạ, không phải do dung sai số thực.

**Bài 2.** Gốc biển ở local xe `(2,0)`, sau quay thành `(0,2)`, rồi thêm `(6,2)` thành `(6,4)`. Điểm `(1,1)` sau scale là `(-1,2)`, sau tịnh tiến local là `(1,2)`, sau quay `(-2,1)`, rồi tới world `(4,3)`. Độ dời `(1,0)` sau scale là `(-1,0)`, sau quay là `(0,-1)`; không có tịnh tiến nào tác động lên độ dời. Vì vậy `(4,3)` đổi ngược đúng về `(1,1)`, nằm trên biên và được nhận. Scale X bằng 0 làm mất chiều thông tin; trả lý do không thể đổi ngược/không thể chọn theo chính sách, không thay inverse bằng đơn vị.

**Bài 3.** `M=T(5,6) R(π/2) S(2,1) T(-1,-2)`. Pivot đi tới `(5,6)`. Điểm `(2,2)` trừ pivot còn `(1,0)`, scale thành `(2,0)`, quay thành `(0,2)`, cộng anchor thành `(5,8)`. Parent mới `P=T(10,-3)`, nên local mới là `P^-1 M=T(-10,3) M`. Anchor local là `(-5,9)`. Kiểm tra: thêm `(10,-3)` cho anchor này được `(5,6)`. Parent có scale `(0,1)` không đảo được; không được xác nhận reparent giữ world đầy đủ, cần giữ cấu trúc cũ hoặc dùng một chính sách bố trí khác được chỉ định.

**Bài 4.** Đặt `r=√2`. Vì `L=T(1,0) R(π/4)`, phép scale của parent tác động cả độ dời gắn bảng:

`M1 = [r,-r,7; r/2,r/2,2; 0,0,1]`.

Hai cột tuyến tính là `cX=(r,r/2)` và `cY=(-r,r/2)`. Tích vô hướng bằng `-2+1/2=-3/2`, khác 0; hai trục không vuông góc. Do đó không thể khôi phục chính xác phần tuyến tính này bằng riêng `R S` không shear, dù từng node ban đầu có tham số TRS.

| Phép đổi | Kết quả local của `q` | Ý nghĩa |
| --- | --- | --- |
| `inverse(M1) q` | `(1,0)` | Trên cạnh phải; phải được nhận theo miền đóng |
| `inverse(M0) q` | `(1+5√2/4,-√2/4) ≈ (2,767767;-0,353553)` | Bị gán ngoài hình nếu dùng nhầm cache cũ |

Ma trận cũ có cùng phần tuyến tính nhưng gốc `(4,1)` thay vì `(7,2)`. Chênh lệch world `(3,1)` bị đổi qua `R(-π/4) S(1/2,1)`, tạo sai lệch local `(5√2/4,-√2/4)`. Lỗi không nằm ở độ chính xác của hàm inverse: inverse đó đúng cho một phiên bản khác.

Một giao thức hợp lệ là đánh dấu bảng bẩn khi parent đổi, tính world parent trước rồi world child, tạo inverse từ chính world mới và xuất một snapshot có `version=11` cho cả render/hit-test. Chỉ nhận phép chọn khi `worldVersion == inverseVersion == displayedVersion` và inverse dùng được. Nếu còn phiên bản 10, cập nhật hoặc trì hoãn phép chọn với lý do cache cũ, không phát một kết quả “ngoài hình” như thể đã kiểm tra hình mới.

Nếu parent dùng `S(0,1)`, phần tuyến tính tổng mất hạng. Có thể vẫn vẽ hình bị ép theo chính sách trình bày, nhưng không có inverse duy nhất để đổi world về local. Phép chọn này trả `non-invertible-or-unstable`, không sửa cây hay tự tạo tọa độ thay thế. Muốn hỗ trợ chọn đối tượng bị ép cần một quy tắc tương tác khác được thiết kế và kiểm thử riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `row-major` chưa đủ để biết `T R S` tác dụng theo chiều nào?
2. Vì sao một hướng nhìn lại bị sai nếu áp dụng cùng hàm với vị trí đỉnh?
3. Vì sao chuyển parent mà chỉ giữ world position có thể vẫn đổi hình?
4. Nếu đã có inverse và round-trip một điểm đúng, đã đủ kết luận mọi phép hình học trong cảnh đúng chưa?
5. Vì sao định thức âm không đồng nghĩa với việc không thể đổi ngược, trong khi scale bằng 0 lại cần bị chặn?
6. Vì sao dung sai local `1e-9` trong phép chọn không tự đáp ứng yêu cầu “nới vùng bấm 8 pixel”?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Đây là cách lưu/chuyển phần tử, còn chiều tác dụng phụ thuộc quy ước vector cột hay hàng và định nghĩa phép nhân của API. Phải biết cả hai.
2. Vị trí đỉnh cần phần tịnh tiến; hướng hoặc độ dời không có phần ấy. Gộp API mà không kiểm soát ngữ nghĩa dễ cộng vị trí đối tượng vào hướng.
3. World position chỉ mô tả một điểm. Góc, scale, shear và vị trí các điểm khác vẫn có thể đổi. Giữ ma trận world là một yêu cầu mạnh hơn giữ vị trí của gốc.
4. Chưa. Cần kiểm tra phạm vi dữ liệu, nhiều điểm/vector, biên, thứ tự, trạng thái suy biến và việc renderer/collider dùng cùng transform. Một điểm đặc biệt có thể tình cờ không bộc lộ lỗi; phép chiếu hay sai đơn vị cũng không được chứng minh đúng chỉ bằng một vòng đổi dùng cùng hai công thức sai tương ứng.
5. Định thức âm cho biết đảo định hướng, như phản chiếu một trục; nếu nó khác 0 và số học đủ ổn định thì inverse vẫn tồn tại. Scale bằng 0 làm các điểm khác nhau rơi vào cùng kết quả và mất thông tin, nên không còn ánh xạ ngược duy nhất. Không thay phép kiểm tra ổn định số học bằng một quy tắc “chỉ nhận định thức dương”.
6. Hai đại lượng có đơn vị khác nhau. Số pixel cho một đơn vị local phụ thuộc transform, camera và cách hiển thị; scale không đều còn làm quan hệ này khác nhau theo hướng. Cần định nghĩa vùng hỗ trợ trong không gian phù hợp và quy đổi theo snapshot đang dùng, thay vì tăng cùng một epsilon cho mọi đối tượng.

</details>

## Checklist nghiệm thu phép biến đổi

- [ ] Ghi rõ không gian nguồn, không gian đích, đơn vị dài và quy ước trục của từng ma trận.
- [ ] Đối chiếu riêng cách lưu phần tử với quy ước vector hàng/cột và định nghĩa phép nhân của API.
- [ ] Kiểm tra gốc, hai vector cơ sở và ít nhất một điểm bất đối xứng, không chỉ một hình ở gốc.
- [ ] Tách API điểm và vector độ dời; xác nhận tịnh tiến chỉ tác động lên điểm.
- [ ] Kiểm chứng thứ tự TRS bằng một ca có quay, scale không đều và tịnh tiến khác nhau theo X/Y.
- [ ] Xác nhận pivot local đi tới đúng anchor khi thay góc hoặc scale.
- [ ] Kiểm tra hợp thành cha–con và reparent bằng toàn bộ world matrix, không chỉ world position.
- [ ] Thử phản chiếu, scale 0 và ma trận kém ổn định; không dùng ma trận đơn vị khi inverse bị từ chối.
- [ ] Phân biệt hình biến đổi thật với AABB bao và không bỏ shear khi phân rã mà không có chính sách.
- [ ] Đảm bảo world, inverse và hình đang hiển thị cùng phiên bản; parent thay đổi làm bẩn đúng các hậu duệ.
- [ ] Kiểm tra biên trong đúng đơn vị và chạy lại mã mẫu cùng các ca hồi quy trước khi ghép engine.

## Ghi nhớ khi dựng một transform mới

Hãy bắt đầu bằng câu “ánh xạ từ không gian nào sang không gian nào”, rồi xác định điểm hay độ dời. Chốt quy ước và viết thứ tự tác dụng trước khi tối ưu cách lưu hoặc cách cache. Dùng gốc, hai trục và ít nhất một điểm bất đối xứng để đối chiếu.

Trong bài, `T R S` có nghĩa co giãn trước, quay sau, tịnh tiến cuối; world của child là world của parent nhân local của child. Gắn pivot là một bước đổi gốc có chủ đích. Nghịch đảo không chỉ có phép quay đổi dấu mà phải hoàn tác toàn bộ ánh xạ theo thứ tự ngược, và có thể không tồn tại hoặc không ổn định cho dữ liệu hiện tại.

Khi những hợp đồng này được giữ, ma trận giúp renderer, vùng tương tác và cấu trúc cha–con nói cùng một ngôn ngữ. Khi chúng bị giấu sau tên hàm chung chung, chín hay mười sáu phần tử chỉ làm lỗi khó quan sát hơn.

## Tài liệu tham khảo

- [Godot Engine — Matrices and transforms](https://docs.godotengine.org/en/stable/tutorials/math/matrices_and_transforms.html): tra cơ sở, gốc và các phép biến đổi trong engine; chú ý quy ước Y hướng xuống của Godot 2D khi đối chiếu với hệ Y hướng lên trong bài. Ví dụ xe thư và số liệu ở đây là thiết kế riêng.
- [MDN — DOMMatrix](https://developer.mozilla.org/en-US/docs/Web/API/DOMMatrix): tra các phương thức nhân trước/nhân sau, đơn vị góc và hành vi khi không thể đảo của API trình duyệt; không thay API Node tự xây trong bài bằng `DOMMatrix` mà bỏ bước chuyển quy ước.
- [Three.js — Matrix4](https://threejs.org/docs/pages/Matrix4.html): tra biểu diễn ma trận, compose/decompose và giới hạn phân rã khi phân cấp có scale không đều. Bộ mảng affine 3×3 của bài không dùng layout phần tử của `Matrix4.elements`.
