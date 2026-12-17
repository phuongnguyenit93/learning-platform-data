# Chuyển điểm, hướng và vector giữa các hệ tọa độ

> **Trọng tâm bài học:** Chọn đúng đường đổi cho điểm, độ dời, hướng hình học và pháp tuyến khi chuyển giữa hai hệ tọa độ affine. **Nguyên tắc cốt lõi:** Chốt cùng một snapshot, ghép đúng chiều nguồn–world–đích rồi áp dụng phép toán theo ý nghĩa của đại lượng, không theo kiểu lưu trữ `Vector2`.

## Mục tiêu học tập

- Phân loại điểm, độ dời, hướng đơn vị và pháp tuyến từ ý nghĩa gameplay của dữ liệu.
- Lập đúng phép chuyển từ không gian A sang B thông qua các phép local-to-world đã biết.
- Giải thích vì sao tịnh tiến tác động lên điểm nhưng không tác động lên độ dời.
- Chọn chính sách cho hướng khi có scale không đều, thay vì mặc định mọi hàm có chữ `Direction` giống nhau.
- Kiểm chứng phép đổi bằng dấu vết số, phép khứ hồi và quan hệ vuông góc sau biến đổi.

Cùng cặp số `(1, 2)` có thể là vị trí một ổ cắm trên thùng xe, độ dời của kiện hàng hoặc một hướng chưa chuẩn hóa. Ba cách hiểu này không được phép đi qua cùng một hàm chỉ vì đều dùng kiểu `Vector2`. Khi xe quay, dịch và co giãn, nhầm loại đại lượng sẽ tạo những lỗi rất đặc trưng: mũi tên đổi hướng khi xe chỉ tịnh tiến, khoảng cách bị thay bằng tốc độ, hoặc pháp tuyến không còn vuông góc mặt.

Bài học xây một công cụ chuyển đổi affine 2D nhỏ, chạy bằng Node.js, để kiểm tra đường đi của dữ liệu trước khi gắn vào engine. Các công thức tổng quát cũng áp dụng cho affine 3D khi thay phần tuyến tính 2×2 bằng 3×3. Phép chiếu phối cảnh, vận tốc trong hệ quy chiếu chuyển động và phản hồi vật lý cần những hợp đồng bổ sung; chúng không được ngầm gộp vào một phép nhân ma trận.

## 1. Loại đại lượng quyết định phép biến đổi

### 1.1. Một giá trị cần nhiều hơn hai hoặc ba thành phần

Tên biến như `target`, `offset` hoặc `forward` chưa đủ để suy ra cách đổi. Mỗi giá trị trao giữa hai hệ thống nên có tối thiểu:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Ý nghĩa | Đây là một nơi chốn, chênh lệch hay hướng? | Điểm ổ cắm, độ dời, hướng nhìn |
| Không gian | Các thành phần đang đo theo gốc và trục nào? | `parcelLocal`, `world`, `dockLocal` |
| Đơn vị | Một đơn vị có nghĩa gì? | Mét của mô hình, mét world, không đơn vị |
| Thời điểm | Transform của khung nào được dùng? | Snapshot tick 120 |
| Chính sách scale | Chiều dài cần giữ hay được đổi? | Độ dời theo hình học hoặc hướng quay không scale |

Trong mã lớn, có thể dùng kiểu bao như `Point<Local>` hoặc tên `socketPointA`, `offsetVectorA`. Trong nguyên mẫu, tên rõ và assertion tại ranh giới thường đã giúp loại nhiều lỗi. Không cần xây cả hệ kiểu hình học chỉ để đổi một điểm.

### 1.2. Điểm là vị trí so với một gốc

Điểm trả lời **“ở đâu?”**. Điểm local `(0, 0)` là gốc local của đối tượng, không phải gốc world. Nếu cả đối tượng dịch sang phải, vị trí world của điểm phải đi theo.

Với phần tuyến tính `L` và tịnh tiến `t`:

```text
p_đích = L · p_nguồn + t
```

Tịnh tiến không phải phần trang trí có thể bỏ khi “đã quay đúng”. Nó cho biết gốc nguồn nằm ở đâu trong đích. Điểm gắn đèn, tâm camera, vị trí con trỏ sau unproject và đỉnh collider đều là những ví dụ cần xét gốc.

### 1.3. Vector tự do là chênh lệch, không có một gốc cố định

Một độ dời `v = q − p` trả lời **“đi bao xa theo các trục?”**. Dịch cả `p` và `q` cùng một lượng không đổi chênh lệch:

```text
q' − p' = (Lq + t) − (Lp + t) = L(q − p)
v_đích = L · v_nguồn
```

Do đó không cộng tịnh tiến cho vector tự do. Scale, quay và shear vẫn có thể đổi nó. Một đoạn dài một đơn vị local có thể dài hai đơn vị world khi đối tượng được scale 2 theo trục tương ứng.

Điểm trừ điểm tạo vector; điểm cộng vector tạo điểm; vector cộng vector vẫn là vector. Cộng hai vị trí như thể cộng hai độ dời thường che một giả định sai về gốc. Trung điểm là tổ hợp affine `0,5p + 0,5q`, có tổng trọng số bằng 1, không phải bằng chứng mọi phép cộng điểm đều mang cùng ý nghĩa.

### 1.4. “Hướng” có hai hợp đồng thường bị nhập làm một

Một hướng không quan tâm chiều dài, nhưng **cách tìm hướng sau scale** vẫn phải được chọn:

1. **Hướng của một đoạn hình học sau biến đổi:** lấy `L · d`, sau đó chuẩn hóa. Nó trùng hướng từ hai đầu mút đã biến đổi.
2. **Hướng theo tư thế quay, bỏ qua scale:** dùng phép quay đã định nghĩa cho hệ trục, không dùng toàn bộ phần tuyến tính của hình học.

Hai kết quả có thể khác khi scale không đều. Cho `L = diag(2, 1)` và `d = (1, 1)`. Hình học sau biến đổi có hướng `(2, 1)/√5`, trong khi phép quay đơn vị không làm đổi `(1, 1)/√2`. Cả hai có thể phục vụ một thiết kế khác nhau; chọn sai hợp đồng mới là lỗi.

Trong Unity, `TransformDirection` được tài liệu mô tả là bỏ qua vị trí và scale, giữ chiều dài; `TransformVector` thì chịu scale. Không được lấy tên hàm của một engine làm định nghĩa toán học chung. Với ma trận chứa shear hoặc phản chiếu, muốn lấy một “tư thế quay” riêng còn cần quy tắc phân rã rõ ràng. Không thể chỉ chuẩn hóa độc lập hai cột rồi coi chúng luôn tạo thành một phép quay trực chuẩn.

Trong chương trình của bài, tên `tangentDirection` có ý nghĩa hẹp: **hướng của vector hình học sau toàn bộ affine**, không phải bản sao `TransformDirection` của Unity.

## 2. Chọn đường đi giữa hai không gian

### 2.1. Ma trận có chiều, không chỉ có tên đối tượng

Bài dùng vector cột. Ký hiệu `M_WA` biến thành phần trong A sang world W:

```text
p_W = M_WA · p_A
p_W = M_WB · p_B
p_B = inverse(M_WB) · M_WA · p_A
```

Vì vậy:

```text
M_BA = inverse(M_WB) · M_WA
```

Đọc từ phải sang trái theo đường đi A → W → B. Nếu chỉ biết transform từ A tới cha C thì trước hết ghép `M_WA = M_WC · M_CA`. Không cần A và B là anh em; cần mỗi phép local-to-world đã bao gồm đúng toàn bộ đường cha.

Thứ tự không thể đổi tùy tiện. “Dịch rồi quay” khác “quay rồi dịch”; `inverse(A · B) = inverse(B) · inverse(A)`. Nếu thư viện dùng vector hàng, biểu thức viết theo thứ tự khác. Cách an toàn là ghi rõ đầu vào/đầu ra từng hàm thay vì nhớ một chuỗi chữ cái rời ngữ nghĩa.

### 2.2. Tọa độ thuần nhất giúp thấy điểm khác vector

Affine 2D được viết:

```text
    [ a  c  tx ]
M = [ b  d  ty ]
    [ 0  0   1 ]

điểm: [x, y, 1]ᵀ
vector: [x, y, 0]ᵀ
```

Nhân điểm nhận phần `tx, ty`; nhân vector không nhận phần đó. Đây là một cách biểu diễn sự khác nhau về ý nghĩa, không phải mẹo sửa lỗi bằng cách đổi `w` ngẫu nhiên.

Với affine 3D, điểm thường có `w = 1`, vector có `w = 0` trong biểu diễn 4 thành phần. Với phép chiếu phối cảnh, kết quả điểm cần chia theo `w` thích hợp và khả năng đổi ngược phải được xét riêng. Không lấy hàm affine 2D bên dưới áp trực tiếp lên tọa độ clip.

### 2.3. Dùng một snapshot đồng nhất

Công thức đúng vẫn cho kết quả sai nếu trộn thời điểm. Ví dụ xe A đã ở tick 121, bến B còn ở tick 120, còn hình ảnh hiển thị là nội suy giữa 119 và 120. Ma trận `inverse(B) · A` lúc đó không đại diện cho một thế giới nhất quán.

Chọn một trong các đường:

- Logic va chạm và tương tác dùng snapshot mô phỏng cùng tick.
- Hiệu ứng bám đối tượng trên ảnh dùng transform trình bày cùng thời điểm ảnh.
- Tương tác click trên ảnh có thể dùng snapshot camera/đối tượng của ảnh đó để xác định ý định, rồi gửi ý định cho luật kiểm tra lại theo trạng thái có thẩm quyền.

Không đưa vị trí đã nội suy ngược vào mô phỏng chỉ vì nó trông khớp ảnh hơn. Nếu cache phép đổi, khóa cache theo phiên, tick hoặc revision của **cả nguồn lẫn đích**. Khi cha đổi, transform toàn cục của con cũng có thể đổi dù thuộc tính local của con giữ nguyên.

```mermaid
flowchart TD
    A["Đọc ý nghĩa và không gian của dữ liệu"] --> B["Chốt cùng snapshot nguồn và đích"]
    B --> C["Lấy local-to-world của cả hai"]
    C --> D["Kiểm tra khả nghịch của đích"]
    D --> E["Ghép đích-ngược nhân nguồn"]
    E --> F["Chọn point, vector, hướng hoặc normal"]
    F --> G["Tính đầu ra và kiểm tra miền giá trị"]
    G --> H["Đối chiếu đường đi, đơn vị và bất biến"]
    D --> I["Từ chối nếu không có phép đổi hợp lệ"]
```

## 3. Scale, pháp tuyến và những đại lượng không được đổi máy móc

### 3.1. Chiều dài và góc không luôn được bảo toàn

Quay trực chuẩn bảo toàn độ dài và góc. Scale đều nhân mọi độ dài cùng hệ số. Scale không đều và shear có thể đổi góc giữa các vector, nên các phép kiểm tra sau không tương đương nói chung:

```text
distance trong local <= bán kính world
normalize(v_local) rồi nhân L
nhân L rồi normalize
```

Hai cách cuối tạo cùng hướng khi `L` không làm vector mất nghĩa, nhưng chỉ cách chuẩn hóa **sau** mới bảo đảm chiều dài đầu ra là 1. Đặc biệt không bỏ mất độ lớn của một độ dời hay vận tốc bằng cách chuẩn hóa nó chỉ để “trông như direction”.

Nếu một tương tác có bán kính 2 mét world, cách dễ kiểm tra nhất là đưa các điểm về world rồi đo khoảng cách world. Một đường tròn local sau scale không đều thành ellipse; không dùng khoảng cách Euclid local với nguyên bán kính world trừ khi đã chứng minh điều kiện tương đương.

### 3.2. Pháp tuyến bảo vệ quan hệ vuông góc

Pháp tuyến của mặt có nhiệm vụ khác một vector chạy dọc mặt. Nếu tiếp tuyến `u` và pháp tuyến `n` thỏa `nᵀu = 0`, sau biến đổi `u' = Lu`, ta cần `n'ᵀu' = 0`. Chọn:

```text
n' = inverse(L)ᵀ · n
```

thì `n'ᵀLu = nᵀu`. Khi chỉ cần hướng pháp tuyến, chuẩn hóa kết quả sau cùng. Nếu `L` suy biến, biểu thức này không tồn tại. Khi ma trận chỉ quay trực chuẩn, inverse-transpose trùng phép quay nên khác biệt dễ bị bỏ sót cho tới lúc artist thêm scale không đều.

Ví dụ `L = diag(2, 1)`, `u = (1, 1)`, `n = (1, −1)`. Tiếp tuyến thành `(2, 1)`. Nếu dùng cùng `L` cho normal, nhận `(2, −1)` và tích vô hướng bằng 3, không còn vuông góc. Dùng inverse-transpose nhận `(0,5, −1)`, tích vô hướng bằng 0.

Đây là đổi pháp tuyến hình học, không tự quyết định mặt nào được coi là mặt trước. Scale âm có thể đảo tính thuận/nghịch của hệ trục và thứ tự đỉnh; quy tắc culling, winding và normal của mesh phải nhất quán. Không tự đảo dấu mọi normal chỉ vì thấy scale âm mà chưa xét hợp đồng bề mặt.

### 3.3. Tia có điểm gốc và vector chỉ phương

Với tia tham số:

```text
r_A(s) = o_A + s · d_A
```

đổi sang B bằng point cho `o` và vector cho `d`:

```text
r_B(s) = point(M_BA, o_A) + s · vector(M_BA, d_A)
```

Tham số `s` được giữ nguyên. Nếu chuẩn hóa `d_B`, cùng một giá trị `s` không còn chỉ cùng một điểm, trừ khi đã điều chỉnh lại tham số. Đây là lỗi thường xuất hiện khi raycast local trả `t` rồi đem so trực tiếp với “mét world”. Nên trả điểm hit, đưa về world và tính khoảng cách world, hoặc đặc tả rõ toàn bộ hợp đồng tham số.

### 3.4. Vector vận tốc trong một hệ đang chuyển động

Đổi **thành phần** một vector tức thời bằng ma trận khác với tính vận tốc tương đối trong một hệ có gốc hoặc trục đang chuyển động. Nếu:

```text
p_W(t) = L_WA(t) · p_A(t) + t_WA(t)
```

thì đạo hàm chứa ba phần:

```text
v_W = L_WA · v_A + đạo_hàm(L_WA) · p_A + đạo_hàm(t_WA)
```

Vì vậy, nhân `v_A` với phần tuyến tính không tự cộng vận tốc xe mẹ hoặc phần do quay quanh gốc. Với frame cố định theo thời gian, hai phần đạo hàm transform bằng 0 và công thức rút gọn mới đủ. Trong ví dụ của bài, mọi phép đổi thực hiện trên **một snapshot tĩnh**; chương trình không mô phỏng động học hệ quy chiếu quay.

## 4. Ví dụ hoàn chỉnh: chuyển ổ cắm và đường đẩy giữa hai bến

### 4.1. Bối cảnh và dữ kiện

Một nguyên mẫu giao kiện có hai hệ local A và B. Ta cần chuyển vị trí ổ cắm, độ dời đẩy kiện và hướng pháp tuyến của một mép từ A sang B để các hệ thống có thể trao đổi dữ liệu mà không sửa trực tiếp transform của nhau.

Quy ước của phòng thử:

- Hệ 2D, X sang phải, Y hướng lên; góc dương ngược chiều kim đồng hồ.
- Vector cột; `compose(P, C)` nghĩa là áp dụng C trước rồi P.
- Các điểm được đo theo đơn vị của mô hình trước scale; world của ví dụ tính bằng mét.
- A có gốc world `(5, 1)`, quay `+90°`, scale `(2, 1)`.
- B có gốc world `(−1, 3)`, quay `−90°`, scale `(1, 1)`.
- Snapshot có tick 120 và không thay đổi trong phép đổi.
- Ổ cắm `p_A = (1, 2)`, độ dời `v_A = (1, 1)`, pháp tuyến `n_A = (1, −1)`.
- `n_A` vuông góc với tiếp tuyến có cùng thành phần như `v_A`.

Hai local-to-world:

```text
M_WA = [ 0  -1   5 ]      M_WB = [ 0   1  -1 ]
       [ 2   0   1 ]             [-1   0   3 ]
       [ 0   0   1 ]             [ 0   0   1 ]

M_BA = inverse(M_WB) · M_WA
     = [-2   0   2 ]
       [ 0  -1   6 ]
       [ 0   0   1 ]
```

Dấu vết chuẩn:

| Đại lượng | Trong A | Qua world | Trong B |
| --- | --- | --- | --- |
| Điểm ổ cắm | `(1, 2)` | `(3, 3)` | `(0, 4)` |
| Vector đẩy | `(1, 1)` | `(−1, 2)` | `(−2, −1)` |
| Hướng đoạn đã biến đổi | Cùng hướng `(1, 1)` | Chuẩn hóa `(−1, 2)` | `(−2, −1)/√5` |
| Normal chưa chuẩn hóa | `(1, −1)` | `(1, 0,5)` | `(−0,5, 1)` |

Hai số `0,5` trong hàng normal là số thập phân; không phải tọa độ ba chiều. Chương trình dùng `{x, y}` để tránh sự mơ hồ về dấu phẩy.

### 4.2. Chương trình Node tự chứa

Lưu nguyên khối dưới đây thành `convert-spaces.mjs`, chạy `node convert-spaces.mjs`. Không cần thư viện ngoài. Đây là đề nghị tạo tệp của người học khi thực hành, không yêu cầu sửa cây dự án của khóa học.

Miền số của thư viện minh họa được **giới hạn chủ động**: thành phần hữu hạn có trị tuyệt đối không quá một triệu. Phép nghịch đảo còn bị từ chối nếu ma trận gần suy biến theo ngưỡng tương đối đã chọn hoặc kết quả vượt miền này. Đây là chính sách để phòng thử có kết quả rõ, không phải hằng số dùng được cho mọi engine và tỷ lệ thế giới.

```javascript
import assert from 'node:assert/strict';

const LIMIT = 1e6;
const REL_DET_MIN = 1e-10;
const LENGTH_MIN = 1e-10;

function numberInRange(x, name) {
  if (!Number.isFinite(x) || Math.abs(x) > LIMIT) {
    throw new RangeError(`${name}: outside finite demo range`);
  }
  return x;
}
function xy(x, y) {
  return Object.freeze({
    x: numberInRange(x, 'x'),
    y: numberInRange(y, 'y')
  });
}
function readXY(v) {
  if (!v || typeof v !== 'object') throw new TypeError('expected x/y');
  return xy(v.x, v.y);
}
// [a,b,c,d,tx,ty] means x'=a*x+c*y+tx; y'=b*x+d*y+ty.
function affine(...values) {
  if (values.length !== 6) throw new TypeError('expected six coefficients');
  values.forEach((x, i) => numberInRange(x, `matrix[${i}]`));
  return Object.freeze([...values]);
}
function readMatrix(m) {
  if (!Array.isArray(m)) throw new TypeError('expected affine array');
  return affine(...m);
}
function compose(parent, child) {
  const [a,b,c,d,tx,ty] = readMatrix(parent);
  const [e,f,g,h,ux,uy] = readMatrix(child);
  return affine(
    a*e+c*f, b*e+d*f,
    a*g+c*h, b*g+d*h,
    a*ux+c*uy+tx, b*ux+d*uy+ty
  );
}
function trs(position, angle, scale) {
  const p = readXY(position), s = readXY(scale);
  numberInRange(angle, 'angle in radians');
  const c = Math.cos(angle), n = Math.sin(angle);
  return affine(c*s.x, n*s.x, -n*s.y, c*s.y, p.x, p.y);
}
function inverse(m) {
  const [a,b,c,d,tx,ty] = readMatrix(m);
  const span = Math.max(Math.abs(a), Math.abs(b), Math.abs(c), Math.abs(d));
  const det = a*d-b*c;
  if (span === 0 || Math.abs(det) <= REL_DET_MIN*span*span) {
    throw new RangeError('singular or ill-conditioned demo transform');
  }
  const ia = d/det, ib = -b/det, ic = -c/det, id = a/det;
  return affine(ia, ib, ic, id, -(ia*tx+ic*ty), -(ib*tx+id*ty));
}
function point(m, value) {
  const [a,b,c,d,tx,ty] = readMatrix(m), p = readXY(value);
  return xy(a*p.x+c*p.y+tx, b*p.x+d*p.y+ty);
}
function vector(m, value) {
  const [a,b,c,d] = readMatrix(m), v = readXY(value);
  return xy(a*v.x+c*v.y, b*v.x+d*v.y);
}
function unit(value) {
  const v = readXY(value), length = Math.hypot(v.x, v.y);
  if (length <= LENGTH_MIN) throw new RangeError('no usable direction');
  return xy(v.x/length, v.y/length);
}
function add(a, b) { return xy(a.x+b.x, a.y+b.y); }
function sub(a, b) { return xy(a.x-b.x, a.y-b.y); }
function times(v, k) { return xy(v.x*k, v.y*k); }
function dot(a, b) { return a.x*b.x+a.y*b.y; }
function snapshot(tick, entries) {
  if (!Number.isSafeInteger(tick) || tick < 0) throw new RangeError('tick');
  const frames = Object.create(null);
  for (const [name, matrix] of entries) {
    if (!/^[A-Za-z][A-Za-z0-9_]*$/.test(name) || Object.hasOwn(frames, name)) {
      throw new TypeError('invalid or duplicate frame name');
    }
    frames[name] = readMatrix(matrix);
  }
  return Object.freeze({tick, frames: Object.freeze(frames)});
}
function converter(snap, from, to) {
  const src = snap.frames[from], dst = snap.frames[to];
  if (!src || !dst) throw new RangeError('unknown frame');
  const m = compose(inverse(dst), src);
  // Normal conversion requires the source-to-target linear map to be invertible.
  // Compute lazily: a point/vector may still have a defined forward mapping
  // when the source geometry is flattened, even though a normal does not.
  return Object.freeze({
    tick: snap.tick,
    point: p => point(m, p),
    vector: v => vector(m, v),
    tangentDirection: v => unit(vector(m, v)),
    normalDirection: value => {
      const n = readXY(value);
      const inv = inverse(m);
      return unit(xy(inv[0]*n.x+inv[1]*n.y, inv[2]*n.x+inv[3]*n.y));
    }
  });
}
function near(a, b, eps = 1e-9) {
  assert.ok(Math.abs(a-b) <= eps*Math.max(1,Math.abs(a),Math.abs(b)),
    `${a} != ${b}`);
}
function nearXY(a, b) { near(a.x,b.x); near(a.y,b.y); }
function show(v) {
  const clean = x => Math.abs(x) < 1e-12 ? 0 : Number(x.toFixed(6));
  return {x: clean(v.x), y: clean(v.y)};
}

const I = affine(1,0,0,1,0,0);
const A = trs(xy(5,1), Math.PI/2, xy(2,1));
const B = trs(xy(-1,3), -Math.PI/2, xy(1,1));
const state = snapshot(120, [['W',I], ['A',A], ['B',B]]);
const aToW = converter(state,'A','W');
const aToB = converter(state,'A','B');
const bToA = converter(state,'B','A');
const pA = xy(1,2), vA = xy(1,1), nA = xy(1,-1);
const pW = aToW.point(pA), pB = aToB.point(pA);
const vB = aToB.vector(vA);
const dB = aToB.tangentDirection(vA);
const nB = aToB.normalDirection(nA);

nearXY(pW, xy(3,3));
nearXY(pB, xy(0,4));
nearXY(vB, xy(-2,-1));
nearXY(bToA.point(pB), pA);
nearXY(bToA.vector(vB), vA);
near(Math.hypot(dB.x,dB.y),1);
near(dot(vB,nB),0);
// A transformed displacement equals the difference of transformed endpoints.
nearXY(sub(aToB.point(add(pA,vA)),pB),vB);
// Preserve a ray/segment parameter; do not normalize its direction here.
for (const s of [0,0.25,1,2]) {
  nearXY(aToB.point(add(pA,times(vA,s))), add(pB,times(vB,s)));
}
// Translating both frames by one common world offset changes no A-to-B result.
const shift = trs(xy(20,-7),0,xy(1,1));
const shifted = snapshot(120,[['A',compose(shift,A)],['B',compose(shift,B)]]);
nearXY(converter(shifted,'A','B').point(pA),pB);
nearXY(converter(shifted,'A','B').vector(vA),vB);
// A zero direction is not silently replaced with a favorite axis.
assert.throws(() => aToB.tangentDirection(xy(0,0)),RangeError);
// A collapsed destination does not define one unique inverse conversion.
const flat = snapshot(121,[['A',A],['B',trs(xy(0,0),0,xy(0,1))]]);
assert.throws(() => converter(flat,'A','B'),RangeError);
// A collapsed source has a forward point map but no normal transform.
const sourceFlat = snapshot(121,[['A',trs(xy(2,3),0,xy(0,1))],['B',I]]);
nearXY(converter(sourceFlat,'A','B').point(xy(7,2)),xy(2,5));
assert.throws(() => converter(sourceFlat,'A','B').normalDirection(nA),RangeError);
assert.throws(() => aToB.point({x:NaN,y:0}),RangeError);
assert.throws(() => converter(state,'A','missing'),RangeError);
assert.equal(state.tick,120);
assert.ok(Object.isFrozen(state.frames.A));

console.log('socket world:',show(pW));
console.log('socket in B:',show(pB));
console.log('displacement in B:',show(vB));
console.log('geometric direction in B:',show(dB));
console.log('normal direction in B:',show(nB));
console.log('PASS: frame conversion, invariants and boundary policies');
```

Kết quả chính:

```text
socket world: { x: 3, y: 3 }
socket in B: { x: 0, y: 4 }
displacement in B: { x: -2, y: -1 }
geometric direction in B: { x: -0.894427, y: -0.447214 }
normal direction in B: { x: -0.447214, y: 0.894427 }
PASS: frame conversion, invariants and boundary policies
```

### 4.3. Đọc kết quả theo thiết kế

**Điểm và độ dời dùng cùng ma trận nhưng khác phép áp dụng.** Điểm `(1, 2)` tới `(0, 4)` vì phải xét cả gốc A và B. Vector `(1, 1)` tới `(−2, −1)` chỉ chịu phần tuyến tính. Nếu nhầm vector thành point, kết quả `(0, 5)` vẫn là hai số hữu hạn nhưng không còn là độ dời giữa hai đầu mút đã đổi.

**Phép chuẩn hóa có chủ sở hữu.** `vector` giữ độ lớn mới để vận chuyển một đoạn hình học; `tangentDirection` chủ động bỏ độ lớn. Nếu luật muốn đi thêm 0,5 mét world theo mũi tên, hãy lấy hướng world đã chuẩn hóa rồi nhân 0,5, không nhân độ dời local bằng 0,5 rồi hy vọng scale không ảnh hưởng. Ngược lại, nếu muốn theo đúng một đoạn một đơn vị trên mô hình đã scale, phải giữ vector hình học.

**Normal có đường tính riêng.** Phép thử `dot(vB, nB) = 0` kiểm tra điều normal có nhiệm vụ bảo vệ. Chỉ kiểm tra normal có độ dài 1 không đủ: một vector sai cũng có thể được chuẩn hóa thành độ dài 1.

**Không gian được chọn một lần trên snapshot.** Converter không đọc lại transform global đang thay đổi giữa hai lời gọi. Nó cũng không giữ cache qua nhiều tick. Bản thật có thể cache để tiết kiệm, nhưng phải thêm cơ chế vô hiệu hóa, không chỉ giữ tham chiếu tới một ma trận mutable rồi hy vọng mọi người cập nhật đúng.

**Điều kiện lỗi rõ hơn một giá trị “mặc định”.** Đích co về một đường không có nghịch đảo duy nhất. Chương trình từ chối trước khi tạo converter, thay vì trả `(0, 0)` và làm kiện hàng nhảy về gốc. Source bị ép phẳng vẫn có phép point/vector đi thuận, nên chỉ đường normal bị từ chối; không đánh đồng mọi phép đi thuận với nhu cầu nghịch đảo.

### 4.4. Giới hạn của sản phẩm mẫu

Phòng thử xác minh công thức và hợp đồng dữ liệu trên affine 2D. Nó không có renderer, physics engine, raycast engine hoặc hệ phân cấp tự cập nhật. Các ma trận A/B được chốt trực tiếp ở cùng tick, không lấy từ một scene đang chạy. `numberInRange`, ngưỡng determinant và ngưỡng chiều dài là chính sách số minh họa; chúng không phải bộ ước lượng điều kiện đầy đủ cho thế giới cực lớn, scale cực nhỏ hay tính toán Float32.

Khi ghép vào engine, cần xác minh thêm thứ tự cập nhật transform, không gian mà API nhận, quy ước đơn vị, xử lý negative scale, khả năng có shear và cách engine báo lỗi singular. Các nguồn API không biến việc chương trình Node chạy đúng thành bằng chứng một adapter engine đã hoạt động.

## 5. Chuyển từ công thức sang lời gọi API của engine

Một bảng đối chiếu nên mô tả **ngữ nghĩa**, không chỉ thay tên hàm:

| Mục đích | Đường toán của bài | Điều phải kiểm tra ở API |
| --- | --- | --- |
| Gắn hiệu ứng ở điểm local | `point(localToWorld, p)` | API nhận local hay world; có tính cha/scale không |
| Đổi độ dời world sang local | Phần tuyến tính của `worldToLocal` | Có dùng nghịch đảo affine đầy đủ không |
| Hướng sau hình học bị scale | Chuẩn hóa `L · d` | Có phải API bỏ scale hay không |
| Hướng chỉ theo rotation | Phép quay nguồn/đích đã chốt | Quy ước phân rã, reflection và hệ cha |
| Normal cho mặt bị scale | Chuẩn hóa `inverse(L)ᵀ · n` | API có tự tạo normal matrix không |
| Chọn local từ điểm world | `point(inverse(localToWorld), pWorld)` | Đích có khả nghịch; snapshot và đơn vị có đúng không |

Ví dụ Unity 6.0, với hai `Transform` A và B, có thể biểu diễn ý định point bằng `B.InverseTransformPoint(A.TransformPoint(pA))`. Với vector chịu scale, dùng cặp vector tương ứng, không thay bằng cặp direction chỉ vì đang xử lý `Vector3`. Với hướng rotation-only, sử dụng đúng hợp đồng của direction API; kết quả không bắt buộc trùng hướng đoạn mesh đã bị kéo theo một trục.

Tài liệu Godot `Transform2D` phân biệt `basis_xform`, bỏ origin, với áp dụng transform lên điểm. `inverse()` đòi basis trực chuẩn; `affine_inverse()` dành cho phép nghịch đảo affine tổng quát khi determinant khác 0. Do đó một bản thử chỉ quay có thể che lỗi dùng đường inverse sai khi sau đó thêm scale không đều. Chốt nhánh phiên bản tài liệu trước khi áp dụng tên API vào dự án.

Không cần tự thay mọi lời gọi engine bằng thư viện của bài. Mục tiêu là biết câu hỏi nào phải đặt trước khi chọn hàm và biết assertion nào chứng minh phép chọn ấy đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| Mũi tên đổi hướng khi chỉ dời gốc | Dùng point cho vector | Dời cả nguồn/đích cùng lượng; vector không được nhận offset. Dùng đường tuyến tính. |
| Điểm đúng trong một scene nhưng sai khi thêm cha | Chỉ ghép local của đối tượng | Ghi toàn bộ local-to-world, thử cha quay và scale; không bỏ một mắt xích. |
| Hướng đơn vị dài hơn 1 sau đổi | Chuẩn hóa trước rồi để scale tác động | Nếu hợp đồng chỉ giữ hướng hình học, chuẩn hóa sau; nếu cần độ dời thì không chuẩn hóa. |
| Normal đã chuẩn hóa vẫn nghiêng sai mặt | Dùng `L` thay inverse-transpose | Kiểm tra dot với tiếp tuyến đã đổi phải gần 0; đổi đúng normal matrix. |
| Chọn vật thể lệch khi camera hoặc xe vừa dịch | Trộn snapshot | Ghi tick/revision của camera, nguồn và đích; dùng một tập đồng nhất. |
| Điểm nhảy về gốc khi scale bằng 0 | Nuốt lỗi inverse bằng giá trị mặc định | Từ chối phép đổi và giữ trạng thái có thẩm quyền; báo lý do để người dùng sửa cấu hình. |
| Ray hit đúng hình nhưng khoảng cách giới hạn sai | Chuẩn hóa chỉ phương mà không đổi tham số | Giữ tham số theo vector chưa chuẩn hóa hoặc tính lại khoảng cách bằng điểm hit world. |
| Chuyển vận tốc sang tàu mẹ cho kết quả thiếu chuyển động | Chỉ đổi thành phần, chưa tính hệ quy chiếu chuyển động | Tách bài toán đổi cơ sở tức thời khỏi đạo hàm vị trí; tính thêm vận tốc gốc/phần do quay theo mô hình vật lý. |

Đừng sửa bằng một dấu trừ, một phép đảo trục hay một offset cố định trước khi tìm được mắt xích sai. Một “bản vá” làm đúng điểm hiện tại nhưng phá quan hệ vector bằng hiệu hai điểm là dấu hiệu phép sửa chưa mang đúng ý nghĩa.

## Bài thực hành

### Bài 1. Tách điểm khỏi độ dời

Dùng vector cột và cùng một snapshot tĩnh: `M_WA = T(5, 1) · R(90°) · S(2, 1)`, `M_WB = T(−1, 3) · R(−90°) · S(1, 1)`. X sang phải, Y lên trên, góc dương ngược chiều kim đồng hồ; world tính bằng mét. Cho `p_A = (2, 1)`, `v_A = (−1, 2)` theo đơn vị mô hình trước scale.

1. Tính `p_W`, `p_B` và `v_B`.
2. Tính riêng `q_A = p_A + v_A`, đổi `q_A` sang B rồi trừ `p_B`.
3. Nếu lập trình viên dùng hàm point cho `v_A`, kết quả sai là gì? Nêu một phép kiểm tra tự động bắt lỗi này.

Đầu ra: bảng thành phần cùng đơn vị/ý nghĩa và một assertion so sánh hai đường tính độ dời.

### Bài 2. Hướng hình học và normal dưới scale không đều

Một phép đổi có phần tuyến tính `L = diag(3, 1)` và tịnh tiến `(8, −2)`. Cho tiếp tuyến `u = (1, 1)`, normal `n = (1, −1)`; đây là vector hình học, không phải hướng rotation-only của engine.

1. Tính tiếp tuyến đã đổi và hướng đơn vị tương ứng.
2. Tính normal bằng inverse-transpose, rồi chuẩn hóa.
3. So tích vô hướng giữa tiếp tuyến mới với normal đúng và normal bị đổi nhầm bằng `L`.
4. Giải thích tịnh tiến có tham gia các phép tính trên không.

Đầu ra: các vector, tích vô hướng và một câu giải thích vì sao “đã normalize” chưa chứng minh normal đúng.

### Bài 3. Chọn snapshot và xử lý phép đổi không tồn tại

Một scene giữ hai snapshot độc lập. Ở tick 40, A là `T(4, 0)` và B là identity. Ở tick 41, A là `T(6, 0)` và B là `T(1, 0)`. Điểm ổ cắm A là `(1, 0)`. Không có quay hoặc scale ở hai tick này.

1. Tính điểm trong B ở tick 40 và tick 41.
2. Nếu lấy A tick 41 với B tick 40, kết quả là gì, và vì sao nó không phải kết quả có thẩm quyền của một trong hai snapshot?
3. Tick 42 có B là `T(1, 0) · S(0, 1)`. Có thể tìm duy nhất điểm B từ mọi điểm world không? API tương tác nên trả lỗi hay tự trả `(0, 0)`?
4. Đề xuất khóa cache và hai ca thử để lần thay đổi cha hoặc đổi phiên không dùng lại phép chuyển cũ.

Đầu ra: bảng ba phép tính, chính sách lỗi và điều kiện vô hiệu hóa cache. Không cần xây scene manager.

### Bài 4. Tia và pháp tuyến qua một đích có shear

Dùng vector cột trong một snapshot tĩnh số 9. Hai local-to-world được cho trực tiếp, cùng đơn vị mét và cùng quy ước X phải, Y lên:

```text
M_WC = [0  -1   4]      M_WD = [1   1  -2]
       [2   0  -1]             [0   1   3]
       [0   0   1]             [0   0   1]
```

Tia trong C có `o_C = (1, 1)`, `d_C = (1, −1)` và `r_C(s) = o_C + s·d_C`, với `s ≥ 0` không mang nghĩa khoảng cách mét. Pháp tuyến của một cạnh song song với `d_C` là `n_C = (1, 1)`.

1. Tính `M_DC`, gốc tia và chỉ phương tia trong D. Tính điểm ứng với `s = 2` bằng hai đường: đổi cả điểm và đổi gốc/chỉ phương rồi thế tham số.
2. Tính hướng pháp tuyến trong D bằng inverse-transpose và kiểm tra nó vuông góc chỉ phương đã đổi.
3. Nếu API đích yêu cầu chỉ phương đơn vị trong D, cần thay `s = 2` bằng tham số nào để vẫn đến đúng điểm? Giải thích vì sao tham số mới chưa chắc là mét world.
4. Snapshot 10 chỉ dịch C thêm `(1, 0)` world, D giữ nguyên. Một kết quả xử lý bất đồng bộ của snapshot 9 về sau khi snapshot 10 đã trở thành trạng thái tương tác đang dùng. Nêu cách nhận diện kết quả cũ, tính lại điểm `s = 2` trong D ở snapshot 10 và quy định điều gì xảy ra nếu D ở snapshot 11 bị thay bằng `T(−2, 3) · S(0, 1)`.

Đầu ra: ma trận chuyển, bảng tia/pháp tuyến/điểm của snapshot 9, tham số thay thế, điểm của snapshot 10 và chính sách áp dụng kết quả cho cả ba snapshot. Không cần xây hàng đợi bất đồng bộ.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** A đổi `(x, y)` thành `(5 − y, 1 + 2x)`; A sang B là `(2 − 2x, 6 − y)` với điểm và `(−2x, −y)` với vector.

| Dữ liệu | Kết quả | Ý nghĩa |
| --- | --- | --- |
| `p_W` | `(4, 5)` | Vị trí ổ cắm world |
| `p_B` | `(−2, 5)` | Cùng vị trí đo từ B |
| `v_B` | `(2, −2)` | Độ dời, không nhận offset |
| `q_A` | `(1, 3)` | Điểm cuối trong A |
| `q_B` | `(0, 3)` | Điểm cuối trong B |
| `q_B − p_B` | `(2, −2)` | Khớp đổi vector |
| Đổi nhầm `v_A` bằng point | `(4, 4)` | Sai vì đã cộng `(2, 6)` |

Assertion phù hợp là `nearXY(sub(convert.point(add(p, v)), convert.point(p)), convert.vector(v))`. Nó kiểm tra quan hệ affine chứ không chỉ một cặp tọa độ may mắn. Muốn bắt việc lỡ dùng point cho vector trong một adapter, đối chiếu đầu ra adapter với hiệu hai điểm; đồng thời thử các gốc khác 0.

**Bài 2.** `u' = (3, 1)`, hướng đơn vị là `(3, 1)/√10`. Normal trước chuẩn hóa là `(1/3, −1)`, hướng đơn vị là `(1, −3)/√10`. Tích với normal đúng chưa chuẩn hóa là `3 × 1/3 + 1 × (−1) = 0`; dùng normal đã chuẩn hóa vẫn bằng 0. Normal đổi nhầm là `(3, −1)`, tích với `u'` bằng `9 − 1 = 8`; chuẩn hóa normal sai chỉ đổi nó thành `8/√10`, vẫn khác 0. Tịnh tiến không tham gia vì cả hai là đại lượng vector/normal, không phải điểm. Điều cần bảo vệ của normal là vuông góc mặt, không chỉ có chiều dài 1.

**Bài 3.** Tick 40: `(4, 0) + (1, 0) = (5, 0)` world và B. Tick 41: world `(7, 0)`, trừ gốc B `(1, 0)` nhận `(6, 0)`. Trộn A41/B40 nhận `(7, 0)`, không khớp B40=`(5,0)` hoặc B41=`(6,0)`; đây là trạng thái ghép không thuộc một snapshot đã định nghĩa.

Ở tick 42, trục X của B bị ép về 0. Nhiều điểm B khác nhau cùng rơi vào cùng một điểm world, còn điểm world ngoài đường ảnh của B không có tiền ảnh. Vì thế không tồn tại nghịch đảo affine duy nhất. API cần báo `NON_INVERTIBLE_DESTINATION` hoặc lỗi tương đương và không cập nhật trạng thái tương tác bằng một điểm giả.

Khóa cache có thể gồm `sessionId`, revision world của A, revision world của B và loại đường tính. Ca thử một: giữ local A nhưng đổi transform cha, phải tính lại local-to-world và phép đổi. Ca thử hai: tạo phiên mới tái sử dụng tên A/B và số tick, không được dùng cache phiên cũ. Nếu hệ đã dùng một snapshot bất biến có định danh duy nhất, có thể khóa theo định danh snapshot cùng hai frame; vẫn phải quy định vòng đời thu hồi cache.

**Bài 4.** Nghịch đảo D trừ shear của X theo Y và trừ đúng gốc. Ghép `inverse(M_WD) · M_WC` nhận:

```text
M_DC = [-2  -1  10]
       [ 2   0  -4]
       [ 0   0   1]
```

| Kết quả snapshot 9 | Giá trị | Kiểm chứng |
| --- | --- | --- |
| `o_D` | `(7, −2)` | Đổi điểm, có cộng gốc |
| `d_D` | `(−1, 2)` | Đổi vector, không cộng gốc |
| `r_D(2)` | `(5, 2)` | `(7, −2) + 2·(−1, 2)` |
| Đổi trực tiếp `r_C(2) = (3, −1)` | `(5, 2)` | Khớp đường gốc cộng vector |
| Normal D chưa chuẩn hóa | `(−1, −1/2)` | Nhân `inverse(L_DC)ᵀ` với `(1, 1)` |
| Hướng normal D | `(−2, −1)/√5` | Dot với `(−1, 2)` bằng 0 |

Chỉ phương đơn vị trong D là `(−1, 2)/√5`; cần dùng tham số mới `ℓ = 2√5` vì đã chia vector cho `√5`. Nó đo chiều dài theo chuẩn Euclid của các thành phần D. D có shear nên chuẩn này không đồng nhất với mét world: đoạn đang xét có độ dài world `2√5`, nhưng đó là sự trùng hợp của chỉ phương cụ thể này, không phải thuộc tính chung của D. Chẳng hạn vector D `(0, 1)` có độ dài D bằng 1 nhưng đổi sang world thành `(1, 1)` dài `√2` mét.

Kết quả bất đồng bộ phải kèm định danh phiên/snapshot và frame nguồn–đích đã dùng. Khi trạng thái tương tác yêu cầu snapshot 10, bỏ kết quả 9 thay vì gắn nhãn lại cho nó; nếu thiết kế cố ý xử lý click của một ảnh cũ, phải giữ rõ ý định gắn snapshot ảnh và kiểm tra lại theo trạng thái có thẩm quyền. Ở snapshot 10, dịch C thêm một mét world X cũng làm điểm D tăng `(1, 0)`, nên điểm đúng là `(6, 2)`; hướng tia và normal không đổi vì phần tuyến tính giữ nguyên. Ở snapshot 11, D mất nghịch đảo duy nhất: báo lỗi đích suy biến, không áp dụng điểm mới và không dùng tọa độ cũ như thể còn hợp lệ trong frame D mới. Trạng thái hợp lệ đã chốt trước đó chỉ được giữ với nhãn snapshot cũ, không trở thành kết quả chuyển đổi của snapshot 11.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai giá trị cùng lưu bằng `Vector2` vẫn có thể cần hai hàm chuyển khác nhau? Nêu bất biến để phát hiện việc vô tình cộng tịnh tiến cho độ dời.
2. Với vector cột, vì sao không thể đổi A sang B bằng `M_WA · inverse(M_WB)`? Trường hợp thử identity có đủ phát hiện việc đảo thứ tự không?
3. Nguồn bị ép phẳng và đích bị ép phẳng khác nhau thế nào đối với đường point/vector và đường normal của converter trong bài?
4. Normal đã có độ dài 1 và transform có scale âm: hai điều này đã đủ quyết định normal đúng và mặt trước của mesh chưa? Cần kiểm chứng thêm gì?
5. Một nhân vật đứng yên trên sàn xe đang quay có `v_local = (0, 0)`. Vì sao chỉ nhân vector này với phần tuyến tính không cho vận tốc world của nhân vật?
6. Có nên dùng transform trình bày nội suy để cập nhật trực tiếp mô phỏng chỉ vì con trỏ khớp hình ảnh hơn? Phân biệt nơi dùng snapshot ảnh và nơi kiểm tra quyền tương tác.

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Kiểu lưu trữ không mang đủ ngữ nghĩa.** Điểm phụ thuộc gốc, độ dời là hiệu hai điểm; vì thế chỉ điểm nhận tịnh tiến. Đối chiếu `vector(q − p) = point(q) − point(p)` với gốc khác 0 sẽ bắt phần tịnh tiến bị cộng nhầm; đồng thời dịch chung cả hai frame không được đổi kết quả chuyển độ dời.
2. **Chiều ghép phải nối được đầu ra với đầu vào.** `M_WA` đưa A tới world, rồi `inverse(M_WB)` mới đưa world về B, nên tích là `inverse(M_WB) · M_WA`. Tích đảo thứ tự không biểu diễn đường đó. Identity hoặc các tịnh tiến tình cờ giao hoán có thể che lỗi; cần ít nhất một ca quay kết hợp tịnh tiến không giao hoán và điểm chuẩn độc lập.
3. **Đi thuận không đòi nguồn khả nghịch.** Khi nguồn suy biến còn đích khả nghịch, vẫn có ảnh duy nhất cho mỗi điểm/vector nguồn, dù nhiều đầu vào có thể trùng ảnh. Đổi normal bằng inverse-transpose cần nghịch đảo của phần tuyến tính toàn đường nên bị từ chối. Đích suy biến làm `inverse(M_WB)` không tồn tại, vì thế converter tổng quát của bài từ chối trước cả đường point/vector; không chọn tùy tiện một trong các tiền ảnh.
4. **Chưa đủ ở cả hai ý.** Độ dài 1 không bảo đảm vuông góc, nên cần dot gần 0 với tiếp tuyến đã đổi và kiểm tra điểm chuẩn dưới scale không đều. Scale âm có thể đảo tính thuận/nghịch của cơ sở và winding; mặt trước phụ thuộc quy tắc mesh/culling của engine. Phải kiểm tra determinant, thứ tự đỉnh và hợp đồng mặt trước cùng nhau, không tự lật mọi normal để sửa hình ảnh.
5. **Đạo hàm transform vẫn khác 0 dù tọa độ local đứng yên.** Thành phần `L·v_local` bằng 0 nhưng còn `đạo_hàm(L)·p_local` do quay và `đạo_hàm(t)` do gốc xe chuyển động. Nếu nhân vật lệch khỏi tâm quay, thành phần do quay tạo vận tốc world. Đổi cơ sở tức thời không thay thế phép tính động học này.
6. **Không tự ghi trạng thái trình bày vào mô phỏng.** Snapshot ảnh phục vụ bám hiệu ứng hoặc diễn giải con trỏ đã trỏ vào đâu trên ảnh; ý định đó cần giữ định danh thời điểm thích hợp. Luật tương tác kiểm tra lại theo snapshot có thẩm quyền và chính sách game. Tách hai việc này giúp hình ảnh khớp con trỏ mà không âm thầm trộn tick hay trao quyền mô phỏng cho nội suy.

</details>

## Checklist nghiệm thu

- [ ] Gắn rõ ý nghĩa point/vector/hướng/normal, frame và đơn vị tại đầu vào lẫn đầu ra của adapter.
- [ ] Ghi rõ quy ước vector cột/hàng và kiểm tra thứ tự ghép bằng một ca quay cộng tịnh tiến không giao hoán.
- [ ] Lấy local-to-world bao gồm toàn bộ cha, từ cùng một snapshot đã định danh cho nguồn và đích.
- [ ] Đối chiếu ít nhất một điểm chuẩn có gốc khác 0, quay và scale không đều, không chỉ thử identity hoặc khứ hồi.
- [ ] Kiểm tra đổi độ dời bằng hiệu hai điểm đã đổi và bất biến khi dịch chung cả hai frame.
- [ ] Ghi rõ hướng cần rotation-only hay hướng hình học; kiểm tra hướng đơn vị sau chuẩn hóa và từ chối vector quá ngắn.
- [ ] Đổi normal bằng inverse-transpose khi áp dụng, kiểm tra dot với tiếp tuyến và kiểm tra riêng winding/culling dưới scale âm.
- [ ] Kiểm tra đích suy biến, nguồn suy biến, số không hữu hạn và giới hạn số; không thay lỗi bằng tọa độ gốc giả.
- [ ] Thử tia với ít nhất hai tham số khác 0; khi chuẩn hóa chỉ phương, điều chỉnh tham số hoặc đo khoảng cách từ điểm hit world.
- [ ] Vô hiệu hóa cache khi cha, nguồn, đích hoặc phiên đổi; chặn kết quả bất đồng bộ không khớp snapshot tương tác đang yêu cầu.
- [ ] Tách phép đổi trên snapshot tĩnh khỏi vận tốc hệ quy chiếu chuyển động và kiểm tra lại quy ước của API engine mục tiêu.

## Ghi nhớ khi ghép vào một tương tác thật

Bắt đầu bằng một sơ đồ nhỏ: giá trị đến từ đâu, thuộc loại gì, phải tới đâu và được đo ở tick nào. Sau đó mới chọn API. Một phép đổi đáng tin cần ít nhất một dấu vết số không đối xứng: gốc khác 0, có quay và có scale không đều. Chỉ thử identity hoặc một đối tượng ở gốc sẽ bỏ lọt phần lớn nhầm lẫn giữa point, vector và direction.

Khứ hồi là cần nhưng chưa đủ. Hai hàm sai có thể sai đối xứng và vẫn đưa một điểm trở về ban đầu. Hãy kết hợp khứ hồi với điểm chuẩn độc lập, vector bằng hiệu hai điểm, normal vuông góc tiếp tuyến và chính sách suy biến. Khi hợp đồng này rõ, engine chỉ còn là nơi hiện thực nó, không phải nơi quyết định lại ý nghĩa của dữ liệu.

## Tài liệu tham khảo

- [Unity 6.0 — Transform.TransformPoint](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/transform/transformpoint): tra đường đổi vị trí local–world và ảnh hưởng của scale; đối chiếu với loại dữ liệu điểm của bài.
- [Unity 6.0 — Transform.TransformVector](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/transform/transformvector): tra vector chịu scale nhưng không nhận vị trí transform; dùng để phân biệt độ dời với điểm.
- [Unity 6.0 — Transform.TransformDirection](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/transform/transformdirection): tra hợp đồng bỏ vị trí/scale và giữ chiều dài; không đồng nhất với `tangentDirection` của chương trình minh họa.
- [Godot Engine — Transform2D](https://docs.godotengine.org/en/stable/classes/class_transform2d.html): tra basis, origin, `basis_xform`, `inverse` và `affine_inverse`; nhánh stable có thể đổi, cần đối chiếu phiên bản dự án.
- [Pharr, Jakob và Humphreys — Applying Transformations, PBRT 4e](https://pbr-book.org/4ed/Geometry_and_Transformations/Applying_Transformations): nguồn của các tác giả để tra phép áp dụng cho điểm/vector/normal, inverse-transpose và tham số tia. Các tình huống, số liệu và mã Node trong bài là ví dụ tự xây dựng.
