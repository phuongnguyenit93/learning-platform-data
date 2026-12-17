# Quan hệ cha con và ảnh hưởng của biến đổi phân cấp

> **Trọng tâm:** theo dõi cách local transform của từng bộ phận hợp thành với chuỗi tổ tiên để tạo world transform của cả nhánh. **Nguyên tắc cốt lõi:** khi đổi cha, phải chọn rõ giữ local hay giữ toàn bộ world, kiểm tra khả nghịch và chu trình trước khi công bố một trạng thái nhất quán.

## Mục tiêu học tập

- Giải thích quan hệ giữa biến đổi cục bộ, biến đổi thế giới và chuỗi tổ tiên.
- Tính vị trí của một điểm gắn khi cha tịnh tiến, quay hoặc co giãn.
- Chọn giữ local hay giữ world khi gắn, tháo hoặc đổi cha một đối tượng.
- Nhận diện shear, phép phản chiếu, cha suy biến và các giới hạn của cách cộng riêng vị trí–góc–scale.
- Thiết kế cập nhật và kiểm tra cây mà không tạo chu trình hoặc trạng thái nửa chừng.


Một đèn được gắn trên cột của xe không nên phải tự cộng vị trí xe ở mọi khung hình. Ta muốn sửa vị trí xe một lần, còn cột, đèn và điểm phát sáng cùng đi theo đúng quan hệ đã thiết kế. Cây biến đổi giải quyết nhu cầu đó bằng cách lưu mỗi bộ phận trong không gian của cha, rồi suy ra vị trí của nó trong thế giới.

Điều quan trọng không phải là kéo một đối tượng xuống dưới đối tượng khác trong trình biên tập. Phải xác định **đại lượng nào được giữ**, **biến đổi nào được kế thừa** và **thời điểm nào toàn bộ cây được đọc như một trạng thái nhất quán**. Khi thay cha, một đối tượng có thể giữ chỗ trong thế giới hoặc giữ cách gắn tương đối; hai yêu cầu ấy khác nhau và thường dẫn tới hai kết quả nhìn thấy khác nhau.

Bài này dùng mô hình affine 2D để thấy rõ mọi phép tính. Đơn vị độ dài là mét, góc là radian, X hướng phải và Y hướng lên. Ví dụ không mô phỏng vật lý, animation hoặc renderer của một engine. Các số liệu là giả định dạy học; khi đưa sang Godot 2D cần đổi theo quy ước Y hướng xuống của dự án, không sao chép dấu góc một cách máy móc.

## 1. Quan hệ cha con mô tả một không gian đặt trong không gian khác

### Một offset luôn cần câu trả lời “so với ai?”

Giả sử gốc của cột ở `(1, 0)` trong không gian xe. Con số này có nghĩa “một mét dọc trục X của xe”, không mặc định là một mét sang phải màn hình hoặc thế giới. Khi xe quay 90 độ, điểm gắn đó quay cùng xe.

Với một node `C` có cha `P`:

- `local(C)` đổi tọa độ từ không gian của `C` sang không gian của `P`.
- `world(P)` đổi tọa độ từ không gian của `P` sang thế giới.
- `world(C)` là phép nối hai đường đổi đó.

Nếu `C` không có cha biến đổi, mô hình của bài coi nó là một root và `world(C) = local(C)`. Một hệ có thể có nhiều root, tạo thành rừng thay vì một cây duy nhất. Khái niệm “root” ở đây không đồng nghĩa với camera, gốc địa lý hoặc đối tượng quản lý game.

Một cây minh họa:

```mermaid
flowchart TD
    W["Không gian thế giới"] --> V["Xe: local so với thế giới"]
    V --> M["Cột: local so với xe"]
    M --> B["Đèn: local so với cột"]
    B --> T["Điểm phát sáng: local so với đèn"]
    W --> D["Bến nhận: một root khác"]
    D -. "Có thể nhận đèn sau thao tác đổi cha" .-> B
```

Đường nét đứt là **phương án đổi quan hệ**, không phải thêm một cha thứ hai. Trong mô hình cây của bài, một node chỉ có tối đa một cha tại một thời điểm.

### Ba quan hệ không nên bị nhập làm một

| Quan hệ | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Cha biến đổi | Tọa độ của bộ phận được diễn giải trong không gian nào? | Đèn gắn với cột xe |
| Sở hữu nghiệp vụ | Hệ thống nào được quyết định trạng thái và vòng đời? | Phiên giao hàng sở hữu quyền giao đèn |
| Tham chiếu sử dụng | Đối tượng nào cần đọc hoặc gọi đối tượng khác? | HUD đọc trạng thái đèn |

Một engine có thể ràng buộc thêm việc hủy, kích hoạt, xử lý hoặc lưu scene vào cây node của nó. Đó là hợp đồng cụ thể của engine, không phải kết quả của phép nhân ma trận. Chẳng hạn tài liệu `Node` của Godot phân biệt `owner`, cây và việc giải phóng các node con. Không được suy rằng một tham chiếu trong danh sách vật phẩm tự được xóa chỉ vì đối tượng đã rời cây. [Godot — Node](https://docs.godotengine.org/en/stable/classes/class_node.html)

Với dữ liệu tài khoản, điểm số hoặc dịch vụ sống qua nhiều scene, hãy giữ chủ sở hữu rõ ràng ngoài cây trình bày nếu đó là nhu cầu của kiến trúc. Đổi cha một hình đèn không tự chuyển quyền sở hữu món đồ giữa hai người chơi.

## 2. Biến đổi thế giới là phép hợp thành, không phải phép cộng từng trường

### Chốt quy ước trước khi nhân

Trong bài, một ma trận affine 2D được lưu bằng sáu số:

```text
[a, b, c, d, tx, ty]

| a  c  tx |   | x |
| b  d  ty | × | y |
| 0  0   1 |   | 1 |

x' = a*x + c*y + tx
y' = b*x + d*y + ty
```

Hai cột `(a, b)` và `(c, d)` cho biết hai trục cơ sở của node đi đâu; `(tx, ty)` là vị trí gốc. Với vector cột, công thức phân cấp là:

```text
W_child = W_parent × L_child
p_world = W_parent × L_child × p_child
```

Với nhánh gồm ba cấp root, parent và child:

```text
W_child = L_root × L_parent × L_child
```

Phép ở bên phải tác dụng trước lên điểm. Thứ tự này được chọn cho mã của bài; khi dùng thư viện khác, cần đối chiếu quy ước vector, cách lưu và định nghĩa toán tử nhân. Cách bố trí bộ nhớ row-major/column-major không đủ để tự suy ra thứ tự tác dụng.

### Một phép tính đủ để bắt lỗi cộng vị trí

Xe có vị trí `(10, 2)`, quay `π/2` và scale đều `2`. Cột có local translation `(1, 0)`; đèn có local translation `(0, 0.5)` so với cột.

- Gốc cột trước hết là `(1, 0)` trong xe; scale thành `(2, 0)`, quay thành `(0, 2)`, rồi cộng `(10, 2)`: world là `(10, 4)`.
- Gốc đèn là `(1, 0.5)` trong xe; scale thành `(2, 1)`, quay thành `(-1, 2)`, rồi cộng `(10, 2)`: world là `(9, 4)`.
- Điểm ở local `(0.25, 0)` của đèn có world là `(9, 4.5)`.

Nếu chỉ cộng ba vị trí, ta được `(11, 2.5)`, sai cả hướng lẫn độ dài. Điều này không phải lỗi làm tròn, mà là đã bỏ mất các phép quay và co giãn của tổ tiên.

### Tác động lên cả nhánh

Đổi local transform của một node làm thay đổi world transform của mọi hậu duệ phụ thuộc nó. Đổi local của đèn không làm thay đổi xe hoặc cột, nhưng đổi cách đặt điểm phát sáng dưới đèn.

Nếu tăng scale root từ `1` lên `2`, khoảng cách local giữa các con cũng tăng gấp đôi trong thế giới. Nếu chỉ muốn phóng to hình xe mà không thay khoảng cách tới đèn, đặt hình vẽ dưới một node con chuyên trình bày và scale node hình đó. Không nên scale root gameplay rồi bù ngược thủ công cho từng bộ phận.

## 3. Những gì xuất hiện khi quay và scale đi qua nhiều cấp

### Scale không đều và quay có thể sinh shear

Một phép local `T × R × S` chỉ gồm tịnh tiến, quay và co giãn theo hai trục. Nhưng tích của nhiều phép như vậy không nhất thiết còn biểu diễn được bằng **một** bộ `T, R, S` không có shear.

Lấy cha scale `(2, 1)`, con quay 45 độ. Hai trục world của con là:

```text
u = (sqrt(2), 1/sqrt(2))
v = (-sqrt(2), 1/sqrt(2))
u · v = -2 + 0.5 = -1.5
```

Hai trục không vuông góc. Hình vuông local có thể trở thành hình bình hành trong thế giới. Nếu lấy riêng độ dài hai cột rồi dựng lại một rotation/scale vuông góc, ta đã bỏ mất một phần biến đổi. Đây là suy ra trực tiếp từ ma trận của ví dụ, không phải benchmark của engine.

Tài liệu Godot giải thích affine có thể chứa shear ngoài rotation và scale. Mô hình bên dưới giữ nguyên đủ sáu hệ số thay vì ép phân rã sau mỗi lần đổi cha. Điều đó giúp bảo toàn hình dạng trong phạm vi affine 2D của bài. [Godot — Matrices and transforms](https://docs.godotengine.org/en/stable/tutorials/math/matrices_and_transforms.html)

Trong dự án thật, có ba hướng hợp lệ tùy yêu cầu:

1. Tránh scale không đều trên các tổ tiên của bộ phận cần quay tự do.
2. Tách nhánh gameplay và nhánh hình vẽ để scale artwork không làm méo không gian điều khiển.
3. Dùng biểu diễn/thành phần thực sự hỗ trợ affine hoặc skew, và kiểm tra giới hạn renderer, collider, animation tương ứng.

Không thêm một thao tác “chuẩn hóa trục” mà không nói rõ nó làm thay đổi hình dạng đang có.

### Scale âm không chỉ là một số nhỏ hơn không

Scale X âm tạo phản chiếu. Trong 2D, dấu của `a*d - b*c` cho biết định hướng cơ sở bị đảo hay không. Điều đó có thể tác động đến cách diễn giải trái/phải, winding hình, normal hoặc quy tắc vẽ trong hệ cụ thể.

Độ dài của cột luôn không âm, nên chỉ đo độ dài rồi ghép lại không đủ giữ dấu phản chiếu. Góc hiển thị trong Inspector cũng có thể có nhiều cách phân rã tương đương; không nên dùng sự đổi số Euler đơn lẻ để kết luận hình đã nhảy.

Một hướng chuyển động có thể được định nghĩa theo local trục X của xe, hoặc theo hướng world đã chuẩn hóa. Nếu dùng toàn bộ basis đã scale để biến đổi nó, độ dài cũng đổi. Đây là quyết định về đơn vị và tốc độ, không phải mặc định “mọi vector đều phải nhân cùng một hàm như điểm”.

### Scale bằng không và ma trận khó đảo

Nếu cha scale X bằng `0`, nhiều điểm local cùng thành một tọa độ world. Đường đi local → world vẫn tính được, nhưng không tồn tại một phép đảo duy nhất để quay về local.

Vì vậy:

- Đọc world hoặc vẽ một nhánh bị ép phẳng có thể vẫn có ý nghĩa trong mô hình affine.
- Đặt một world transform mới cho con hoặc đổi cha mà giữ world cần phép nghịch đảo của cha mới.
- Khi nghịch đảo không đáp ứng ngưỡng số học đã chọn, phải từ chối trước khi sửa cây, không dùng chia cho `0` rồi lan truyền `NaN`.

Một determinant khác `0` về toán học nhưng quá nhỏ so với độ lớn hệ số cũng có thể gây khuếch đại sai số. Mẫu dùng ngưỡng tương đối bảo thủ cho bài học; đây không phải bộ giải điều kiện số tổng quát. Hệ có dải đơn vị rất khác cần chính sách số học riêng và phép đo sai số sau chuyển đổi.

## 4. Đổi cha là một giao dịch có chính sách bảo toàn

### Giữ local

Cho node `C` đang có local `L`. Đổi sang cha `N`, giữ nguyên `L`:

```text
L_new = L_old
W_new = W_N × L_old
```

Dùng khi muốn gắn món đồ vào cùng tư thế tương đối của một socket đã thống nhất, hoặc chuyển một mẫu bố trí sang root khác. Đối tượng thường đổi chỗ trong thế giới, và đó có thể là điều được yêu cầu.

“Giữ local” không phải “snap về gốc”. Muốn đặt đúng socket, cần đặt local mong muốn, ví dụ identity hoặc một offset riêng, sau khi xác định chính sách của thao tác.

### Giữ world

Muốn giữ trọn world transform `W_old`, phải tìm local mới:

```text
L_new = inverse(W_N) × W_old
```

Nếu tháo thành root thì `W_N` là identity và `L_new = W_old`. Phải dùng world transform của cha mới trong cùng trạng thái quan sát, không dùng giá trị cache cũ từ trước khi cha vừa di chuyển.

Giữ **vị trí gốc** không đủ giữ hướng, scale và hình dạng. Kiểm tra ba điểm không thẳng hàng trong 2D, chẳng hạn `(0,0)`, `(1,0)`, `(0,1)`, sẽ phát hiện lỗi chỉ giữ translation. Với một nhánh, nếu world transform của root nhánh giữ nguyên và local của hậu duệ không đổi, world của hậu duệ cũng được giữ theo phép hợp thành.

Unity cung cấp `Transform.SetParent` với lựa chọn `worldPositionStays`; Godot có `Node.reparent` và `keep_global_transform` cho các loại node hỗ trợ. Đây là hai điểm tra API, không bảo đảm mọi hình dạng affine của mô hình được giữ nguyên khi ép về biểu diễn TRS của engine. Kiểm tra loại node và cấu hình scale thực tế. [Unity 6.0 — Transform.SetParent](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/transform/setparent), [Godot — Node.reparent](https://docs.godotengine.org/en/stable/classes/class_node.html#class-node-method-reparent)

### Các bước an toàn

1. Xác nhận node và cha mới còn thuộc cùng một đồ thị hợp lệ.
2. Chọn rõ `keepLocal` hay `keepWorld`.
3. Tính local dự kiến; khi cần đảo thì kiểm tra khả nghịch trước.
4. Kiểm tra cây dự kiến không có chu trình và không vượt giới hạn số học.
5. Chỉ khi tất cả đạt mới commit đồng thời quan hệ cha và local.
6. Công bố snapshot/revision mới; renderer, hit-test và công cụ gỡ lỗi đọc cùng snapshot.

Không được đổi trường `parent` trước rồi mới tính inverse. Nếu bước sau thất bại, đối tượng đã thuộc cha mới nhưng giữ local cũ sẽ nằm ở một trạng thái không phải trước hoặc sau giao dịch mong muốn.

## 5. Ví dụ hoàn chỉnh: đèn trên xe chuyển sang bến nhận

### Hợp đồng và giới hạn của phòng thử

Sản phẩm dưới đây là chương trình Node.js không cần package ngoài. Nó quản lý một rừng transform 2D nhỏ với các quy tắc:

- Tối đa 128 node, độ sâu đường tổ tiên tối đa 64 node.
- Mỗi node có tên duy nhất; handle chỉ dùng được trong đúng instance đồ thị tạo ra nó.
- Local/world là đủ sáu hệ số affine; không tự phân rã về TRS sau đổi cha.
- Mỗi chỉnh sửa tạo candidate, tính lại toàn bộ world theo phụ thuộc rồi mới commit. Cách này ưu tiên dễ kiểm tra, không nhằm hiệu năng của scene lớn.
- Snapshot là bản sao bất biến, gắn một revision. Không lộ `Map` hoặc mảng local nội bộ.
- Một lỗi chu trình, cha mới không đảo được hoặc số vượt giới hạn không làm tăng revision và không để lại thay đổi một phần.
- Không tự hủy con, mô phỏng va chạm hoặc chuyển quyền nghiệp vụ khi đổi cha. `close()` chỉ kết thúc đồ thị thử.

Các giới hạn hệ số và ngưỡng inverse là chính sách cố định của mẫu để kết quả dễ kiểm tra, không phải giới hạn tọa độ do các engine cam kết.

Lưu nguyên khối dưới đây thành `hierarchy-demo.cjs`, chạy `node hierarchy-demo.cjs`. Chỉ cần Node.js hỗ trợ class private fields; bản kiểm chứng của bài dùng Node 24. Không cần tạo repo, editor hoặc tài nguyên đồ họa để chạy phép thử này.

```javascript
'use strict';
const assert = require('node:assert/strict');

const LIMIT = 1e6;
const INVERSE_EPS = 1e-12;
const MAX_NODES = 128;
const MAX_DEPTH = 64;
const I = () => [1, 0, 0, 1, 0, 0];

function matrix(value) {
  if (!Array.isArray(value) || value.length !== 6 ||
      !value.every(n => Number.isFinite(n) && Math.abs(n) <= LIMIT)) {
    throw new Error('matrix outside lesson domain');
  }
  return value.slice();
}
function mul(A, B) {
  const [a,b,c,d,x,y] = A;
  const [e,f,g,h,u,v] = B;
  return matrix([
    a*e+c*f, b*e+d*f, a*g+c*h, b*g+d*h,
    a*u+c*v+x, b*u+d*v+y
  ]);
}
function trs(x, y, angle = 0, sx = 1, sy = 1) {
  if (![x,y,angle,sx,sy].every(Number.isFinite)) {
    throw new Error('TRS must be finite');
  }
  const c = Math.cos(angle), s = Math.sin(angle);
  return matrix([c*sx, s*sx, -s*sy, c*sy, x, y]);
}
function inverse(M) {
  const [a,b,c,d,x,y] = matrix(M);
  const scale = Math.max(Math.abs(a), Math.abs(b), Math.abs(c), Math.abs(d));
  if (scale === 0) throw new Error('inverse unavailable');
  const A=a/scale, B=b/scale, C=c/scale, D=d/scale;
  const det = A*D-B*C;
  if (Math.abs(det) <= INVERSE_EPS) throw new Error('inverse unavailable');
  const ia=D/(scale*det), ib=-B/(scale*det);
  const ic=-C/(scale*det), id=A/(scale*det);
  return matrix([ia,ib,ic,id,-ia*x-ic*y,-ib*x-id*y]);
}
function point(M, p) {
  if (!Array.isArray(p) || p.length !== 2 || !p.every(Number.isFinite)) {
    throw new Error('point must be finite');
  }
  const [a,b,c,d,x,y] = M;
  const result = [a*p[0]+c*p[1]+x, b*p[0]+d*p[1]+y];
  if (!result.every(Number.isFinite)) throw new Error('point overflow');
  return result;
}
function near(A, B, epsilon = 1e-9) {
  assert.equal(A.length, B.length);
  A.forEach((x,i) => assert.ok(Math.abs(x-B[i]) <= epsilon,
    `component ${i}: ${x} != ${B[i]}`));
}
function evaluate(nodes) {
  const worlds = new Map(), visiting = new Set();
  function visit(name, depth) {
    if (depth > MAX_DEPTH) throw new Error('hierarchy too deep');
    if (visiting.has(name)) throw new Error('cycle');
    // Even a cached ancestor must fit the current path-depth check.
    if (worlds.has(name)) return worlds.get(name);
    const node = nodes.get(name);
    if (!node) throw new Error('missing parent');
    visiting.add(name);
    const parent = node.parent === null ? I() : visit(node.parent, depth+1);
    const world = mul(parent, matrix(node.local));
    visiting.delete(name);
    worlds.set(name, world);
    return world;
  }
  // Validate path length independently of memoization order.
  for (const name of nodes.keys()) {
    const path = new Set();
    let current = name;
    while (current !== null) {
      if (path.has(current)) throw new Error('cycle');
      path.add(current);
      if (path.size > MAX_DEPTH) throw new Error('hierarchy too deep');
      const n = nodes.get(current);
      if (!n) throw new Error('missing parent');
      current = n.parent;
    }
    visit(name, 1);
  }
  return worlds;
}

class Hierarchy {
  #nodes = new Map();
  #worlds = new Map();
  #handles = new WeakMap();
  #revision = 0;
  #closed = false;
  #open() {
    if (this.#closed) throw new Error('hierarchy closed');
  }
  #name(handle) {
    this.#open();
    if ((typeof handle !== 'object' && typeof handle !== 'function') ||
        handle === null || !this.#handles.has(handle)) {
      throw new Error('foreign or invalid handle');
    }
    return this.#handles.get(handle);
  }
  #copy() {
    return new Map([...this.#nodes].map(([name,n]) => [name, {
      parent: n.parent, local: n.local.slice()
    }]));
  }
  #commit(candidate) {
    const next = this.#revision + 1;
    if (!Number.isSafeInteger(next)) throw new Error('revision overflow');
    const worlds = evaluate(candidate);
    this.#nodes = candidate;
    this.#worlds = worlds;
    this.#revision = next;
  }
  create(name, parent, local) {
    this.#open();
    if (typeof name !== 'string' || !/^[a-z][a-z0-9-]*$/.test(name) ||
        this.#nodes.has(name)) throw new Error('invalid or duplicate name');
    if (this.#nodes.size >= MAX_NODES) throw new Error('node limit');
    const parentName = parent === null ? null : this.#name(parent);
    const candidate = this.#copy();
    candidate.set(name, {parent: parentName, local: matrix(local)});
    this.#commit(candidate);
    const handle = Object.freeze({name});
    this.#handles.set(handle, name);
    return handle;
  }
  setLocal(handle, local) {
    const name = this.#name(handle);
    const candidate = this.#copy();
    candidate.get(name).local = matrix(local);
    this.#commit(candidate);
  }
  reparent(handle, parent, mode) {
    const name = this.#name(handle);
    const parentName = parent === null ? null : this.#name(parent);
    if (mode !== 'keepLocal' && mode !== 'keepWorld') throw new Error('bad mode');
    const old = this.#nodes.get(name);
    if (old.parent === parentName) return false;
    const candidate = this.#copy();
    const local = mode === 'keepLocal' ? old.local.slice() : mul(
      inverse(parentName === null ? I() : this.#worlds.get(parentName)),
      this.#worlds.get(name)
    );
    candidate.set(name, {parent: parentName, local});
    this.#commit(candidate);
    return true;
  }
  getMatrix(handle, space = 'world') {
    const name = this.#name(handle);
    if (space === 'world') return this.#worlds.get(name).slice();
    if (space === 'local') return this.#nodes.get(name).local.slice();
    throw new Error('bad space');
  }
  pointWorld(handle, p = [0,0]) {
    return point(this.getMatrix(handle), p);
  }
  snapshot() {
    this.#open();
    const nodes = [...this.#nodes.keys()].sort().map(name => Object.freeze({
      name, parent: this.#nodes.get(name).parent,
      local: Object.freeze(this.#nodes.get(name).local.slice()),
      world: Object.freeze(this.#worlds.get(name).slice())
    }));
    return Object.freeze({revision: this.#revision, nodes: Object.freeze(nodes)});
  }
  close() {
    if (this.#closed) return false;
    this.#closed = true;
    this.#nodes.clear();
    this.#worlds.clear();
    return true;
  }
}

const g = new Hierarchy();
const truck = g.create('truck', null, trs(10,2,Math.PI/2,2,2));
const mount = g.create('mount', truck, trs(1,0));
const beacon = g.create('beacon', mount, trs(0,0.5));
const tip = g.create('tip', beacon, trs(0.25,0));
const dock = g.create('dock', null, trs(-3,1));
near(g.pointWorld(mount), [10,4]);
near(g.pointWorld(beacon), [9,4]);
near(g.pointWorld(tip), [9,4.5]);
console.log('initial beacon:', g.pointWorld(beacon).map(n => +n.toFixed(3)));

const beforeBeacon = g.getMatrix(beacon);
const beforeTip = g.getMatrix(tip);
assert.equal(g.reparent(beacon,dock,'keepWorld'), true);
near(g.getMatrix(beacon), beforeBeacon);
near(g.getMatrix(tip), beforeTip);
near(g.getMatrix(beacon,'local').slice(4), [12,3]);
console.log('keepWorld local origin:', [12,3]);

g.setLocal(truck,trs(20,2,Math.PI/2,2,2));
near(g.pointWorld(mount), [20,4]);
near(g.pointWorld(beacon), [9,4]);
g.setLocal(dock,trs(-2,1));
near(g.pointWorld(beacon), [10,4]);
near(g.pointWorld(tip), [10,4.5]);
console.log('after dock moves:', g.pointWorld(beacon).map(n => +n.toFixed(3)));

const parcel = g.create('parcel',truck,trs(1,0));
near(g.pointWorld(parcel), [20,4]);
const localParcel = g.getMatrix(parcel,'local');
g.reparent(parcel,dock,'keepLocal');
near(g.getMatrix(parcel,'local'),localParcel);
near(g.pointWorld(parcel), [-1,1]);
console.log('keepLocal parcel:', g.pointWorld(parcel).map(n => +n.toFixed(3)));

const stretch = g.create('stretch',null,trs(0,0,0,2,1));
const tilted = g.create('tilted',stretch,trs(0,0,Math.PI/4));
const [a,b,c,d] = g.getMatrix(tilted);
near([a*c+b*d],[-1.5]);
console.log('dot of world axes:', +(a*c+b*d).toFixed(3));

const flat = g.create('flat',null,trs(0,0,0,0,1));
const stable = JSON.stringify(g.snapshot());
assert.throws(() => g.reparent(beacon,flat,'keepWorld'), /inverse unavailable/);
assert.throws(() => g.reparent(truck,mount,'keepLocal'), /cycle/);
assert.throws(() => g.setLocal(dock,[1,0,0,1,NaN,0]));
assert.equal(JSON.stringify(g.snapshot()),stable);

const independent = g.snapshot();
const exported = g.getMatrix(beacon);
exported[4] = 999;
near(g.pointWorld(beacon),[10,4]);
g.reparent(beacon,null,'keepWorld');
near(g.pointWorld(beacon),[10,4]);
assert.equal(independent.nodes.find(n => n.name === 'beacon').parent,'dock');
assert.ok(Object.isFrozen(independent.nodes[0].world));
assert.equal(g.close(),true);
assert.equal(g.close(),false);
assert.throws(() => g.snapshot(),/closed/);
console.log('PASS hierarchy, subtree, reparent, shear and atomic failures');
```

Đầu ra chính, ngoài định dạng khoảng trắng của runtime:

```text
initial beacon: [ 9, 4 ]
keepWorld local origin: [ 12, 3 ]
after dock moves: [ 10, 4 ]
keepLocal parcel: [ -1, 1 ]
dot of world axes: -1.5
PASS hierarchy, subtree, reparent, shear and atomic failures
```

### Theo dõi gói thay đổi thay vì chỉ nhìn gốc đèn

| Mốc | Cha đèn | Gốc đèn world | Điểm phát sáng world | Điều cần được giữ |
| --- | --- | --- | --- | --- |
| Khởi tạo | `mount` | `(9,4)` | `(9,4.5)` | Hợp thành xe → cột → đèn → điểm |
| Chuyển sang bến | `dock` | `(9,4)` | `(9,4.5)` | Toàn bộ world matrix của đèn và nhánh dưới |
| Xe chạy thêm 10 m theo X thế giới | `dock` | `(9,4)` | `(9,4.5)` | Đèn không còn phụ thuộc xe |
| Bến dịch thêm 1 m theo X thế giới | `dock` | `(10,4)` | `(10,4.5)` | Đèn đi theo cha mới |
| Từ chối cha ép phẳng | `dock` | `(10,4)` | `(10,4.5)` | Cây và revision giữ nguyên khi lỗi |
| Tháo đèn thành root, giữ world | Không có | `(10,4)` | `(10,4.5)` | Local đèn trở thành world cũ |

Việc kiểm tra cả `tip` làm lộ lỗi đổi local của hậu duệ để bù sai. Không có nhu cầu sửa `tip` khi chuyển cả nhánh mà giữ trọn transform root nhánh.

### Vì sao mẫu chọn cách thiết kế này?

1. **Handle không phải tên đường dẫn:** quan hệ cha có thể đổi mà handle cũ vẫn trỏ đúng node trong cùng đồ thị. Không dùng chuỗi `truck/mount/beacon` như danh tính nghiệp vụ bền vững.
2. **Lưu affine đầy đủ:** `keepWorld` có thể tạo một local chứa shear. Giữ sáu hệ số tránh giả vờ rằng mọi kết quả đều là TRS vuông góc.
3. **Candidate trước, commit sau:** chu trình hoặc inverse lỗi được phát hiện trước khi thay trạng thái sống; các hệ đọc không gặp một node nửa đổi cha.
4. **Tính toàn cây để dễ kiểm chứng:** giới hạn nhỏ giúp đổi local/cha và công bố snapshot mới như một giao dịch. Khi tối ưu dirty subtree, phải giữ các bất biến này, không chỉ giảm phép nhân.
5. **Snapshot không phải đối tượng sống:** bản đã gửi cho renderer giữ cùng revision ngay cả sau khi cây tiếp tục đổi. Nó không tự biến thành dữ liệu của khung mới.

### Những ca mẫu cố ý từ chối hoặc chưa làm

- Cha mới suy biến trong `keepWorld` bị từ chối. Nếu chỉ giữ local, một nhánh ép phẳng vẫn được chấp nhận trong mô hình, vì không cần inverse.
- Gắn tổ tiên xuống hậu duệ bị từ chối. Không có phép nhân world hữu hạn theo cây nếu cứ đi lên lại gặp chính nó.
- Một local hợp lệ nhưng tạo world vượt `LIMIT` sẽ làm cả candidate thất bại. Không âm thầm clamp hệ số vì clamp làm đổi hình và có thể phá cách gắn.
- Mô hình không giải bài toán va chạm khi đổi cha. Đưa một kiện hàng vào xe đang chạy còn cần luật về vận tốc, tiếp xúc, chủ sở hữu và thời điểm vật lý.
- Chương trình chỉ kiểm tra số học và hợp đồng dữ liệu. Nó chưa chứng minh cảnh trông đúng trong engine, collider phản ứng đúng hoặc đường animation không ghi đè transform.

## 6. Đưa quan hệ phân cấp vào một nguyên mẫu thật

### Chọn một chủ sở hữu cho mỗi trường trong một pha

Một lỗi thường gặp là controller đặt world position, animation ghi local rotation, rồi hệ gắn đồ lại viết cả transform. Kết quả phụ thuộc hệ nào chạy cuối, không phụ thuộc luật rõ ràng.

Một cách chia hợp đồng:

- Mô phỏng quyết định world pose của root chuyển động.
- Hệ gắn quyết định quan hệ socket và local offset của món đồ tại mốc được phép.
- Animation điều chỉnh nhánh xương/trình bày đã được giao quyền, không tự đổi chủ sở hữu vật phẩm.
- Renderer đọc snapshot sau các cập nhật cần thiết; hit-test dùng transform của cùng revision hoặc ghi rõ lý do khác.

Không phải mọi thành phần đều cần cùng một đồng hồ. Nhưng khi các hệ cùng tác động một pose, thứ tự đọc–ghi và cách đưa dữ liệu giữa tick/khung phải được thiết kế. “Đặt làm con” không tự giải quyết xung đột thẩm quyền.

### Khi chỉ cần đi theo vị trí, đừng vô tình kế thừa toàn bộ

Nhãn tên nhân vật cần đi theo world position, nhưng thường không được lật ngược cùng sprite. Một camera có thể đi theo vị trí xe nhưng không muốn nhận scale hoặc độ nghiêng của xe.

Các lựa chọn gồm:

- Tách root gameplay có scale chuẩn khỏi nhánh artwork được lật/phóng to.
- Đặt UI/camera ở root riêng, đọc một điểm world rồi chuyển sang không gian trình bày của nó.
- Dùng cơ chế “top level” hoặc ràng buộc từng thành phần nếu engine hỗ trợ và đúng yêu cầu.

Không sửa bằng cách gán scale nghịch đảo mỗi khung mà chưa xét scale `0`, scale âm, quay, shear và người sở hữu dữ liệu. Phương án bù từng trường dễ che lỗi cấu trúc.

### Cache world cần biết nguyên nhân hết hạn

Với một scene lớn, tính lại toàn cây ở mọi thay đổi có thể tốn kém. Một cơ chế dirty hợp lệ cần theo dõi ít nhất:

- Local của node đổi.
- Một tổ tiên đổi world.
- Node đổi cha, dù local không đổi.
- Dữ liệu tổ tiên được tải/thay thế hoặc một origin shift đổi hệ tham chiếu.

Có thể đánh dấu cả nhánh dưới node dirty, hoặc dùng revision của local và world cha để kiểm tra cache. Cập nhật world phải đi theo phụ thuộc cha trước con. Duyệt theo thứ tự tạo node không bảo đảm điều đó sau reparent.

Một kiểm tra hữu ích: đọc snapshot trước, đổi cha/cha di chuyển, đọc lại tại revision mới; phải thấy con cập nhật, trong khi snapshot cũ vẫn giữ nguyên dữ liệu. Đừng kiểm tra chỉ “hàm getter có trả về mảng không”.

### Giữ giới hạn theo engine

`Node2D.position`, `transform` và các thuộc tính global có mục đích khác nhau. Khi dùng Godot, tra đúng loại node thay vì coi node thường nào cũng có biến đổi 2D. [Godot — Node2D](https://docs.godotengine.org/en/stable/classes/class_node2d.html)

Trong Unity, tài liệu Transform nêu parenting và giới hạn của scale không đều. Hãy thử hình và collider đại diện của dự án trước khi dựa vào một tổ hợp scale phức tạp; ma trận tính được không có nghĩa mọi thành phần của engine hỗ trợ cùng một biến dạng. [Unity 6.0 — Transforms](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/gameobject-fundamentals/class-transform)

Khi một phép đổi cha gây bước nhảy world có chủ đích, cần xử lý lịch sử nội suy theo engine để không vẽ đường lướt giữa hai pose không thuộc cùng chuyển động. Đây khác với `keepWorld`, vốn nhằm giữ pose liên tục tại thời điểm đổi cha. Việc reset lịch sử chỉ cho trình bày không được tự cấp thêm tick hoặc lặp sự kiện gameplay.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Nguyên nhân/hệ quả | Cách sửa có thể kiểm tra |
| --- | --- | --- |
| Đèn chỉ đi theo vị trí xe, không quay quanh cột | Cộng position, bỏ basis cha | Kiểm tra xe quay 90 độ và scale 2; so cả gốc đèn và điểm phát sáng |
| Đổi cha giữ cùng `localPosition` rồi mong không nhảy | Đã chọn giữ local nhưng mong giữ world | Ghi rõ mode; với keepWorld dùng inverse cha mới và so ba điểm cơ sở |
| Chỉ lưu lại world position khi tháo đồ | Gốc đúng nhưng hướng/hình dạng đổi | Giữ transform đủ theo khả năng biểu diễn, hoặc công bố chỉ giữ vị trí |
| Scale root để đổi cỡ ảnh rồi tốc độ/offset sai | Artwork và không gian gameplay bị ghép | Tách nhánh visual; giữ root gameplay theo hợp đồng đơn vị |
| Lấy góc cộng và scale nhân để tái tạo world | Không xét shear và phản chiếu | Dùng ma trận đầy đủ; kiểm tra tích vô hướng hai cột và determinant |
| Gắn node vào con của chính nó | Tạo chu trình trong quan hệ tổ tiên | Xác minh toàn candidate trước commit; snapshot trước/sau lỗi phải bằng nhau |
| Con trễ một khung sau khi cha đổi | Cache world cũ hoặc cập nhật sai thứ tự | Dirty theo tổ tiên/reparent; công bố snapshot sau pha cập nhật |
| Đổi cha rồi mới kiểm tra inverse | Lỗi số học để lại quan hệ nửa chừng | Tính trước, kiểm tra trước, commit cả local và parent cùng nhau |

## Bài thực hành

### Bài 1. Theo một nhánh qua hai hệ trục

Dùng quy ước X phải, Y lên và vector cột của bài. Root `R` có world `T(4,1) × R(π/2) × S(2,2)`. Con `A` có local `T(1,0)`. Con `B` của `A` có local `T(0,1)`. Một điểm `P` ở local `(0.5,0)` của `B`.

Tính world của gốc `A`, gốc `B` và `P`. Sau đó đổi riêng vị trí root từ `(4,1)` sang `(7,1)`, giữ nguyên góc và scale; tính lại ba world point. Đầu ra gồm bảng trước/sau và một câu giải thích vì sao không cộng trực tiếp các vị trí local.

### Bài 2. Chọn mode khi đổi cha

Một node `item` có world matrix `[0,2,-2,0,8,6]`. Cha mới có world matrix `[1,0,0,1,3,1]`. Local cũ của item là `[1,0,0,1,2,0]`.

Tính local mới nếu giữ world. Nếu giữ local cũ, tính world mới. Với mỗi mode, tính world của điểm local `(1,0)` để chỉ ra rằng giữ translation không mô tả hết hình dạng. Cuối cùng xét cha mới có ma trận `[0,0,0,1,3,1]`: thao tác nào cần bị từ chối theo hợp đồng của mẫu, và trạng thái sau lỗi phải như thế nào?

### Bài 3. Đối chiếu một lệnh thất bại và một kết quả có shear

Tạo root `A` scale `(2,1)`, child `B` quay `π/4` và child `C` dưới `B` tịnh tiến `(1,0)`. Tất cả translation còn lại bằng `0`. Tính world của `C`, hai cột world của `B` và tích vô hướng của chúng.

Đề xuất ba assertion cho lệnh đổi cha `A` xuống `C` với `keepLocal`. Sau đó tháo `B` thành root với `keepWorld`; mô tả cần lưu gì để world của `B` và `C` không đổi. Không được chỉ ghi “lưu lại position”.

### Bài 4. Nghiệm thu giao dịch và snapshot qua một chuỗi thao tác

Dùng lớp `Hierarchy` của ví dụ nhưng tạo một đồ thị mới, độc lập. Tạo lần lượt năm node: `cart` là root với `T(6,1) × R(π/2)`; `dock` là root với `T(-2,3) × S(2,1)`; `item` dưới cart có local `T(2,0)`; `tip` dưới item có local `T(0,1)`; `flat` là root với `S(0,1)`. Các scale/góc không nêu lần lượt là `1`/`0`. Lưu snapshot `S0` ngay sau lần tạo thứ năm; revision lúc này là `5`.

Thực hiện tuần tự trên cùng đồ thị, bắt lỗi để tiếp tục bước sau:

1. Đổi cha item sang dock bằng `keepWorld`.
2. Đặt local cart thành `T(9,1) × R(π/2)`.
3. Đặt local dock thành `T(-1,3) × S(2,1)`.
4. Gọi lại đổi cha item sang dock bằng `keepWorld` khi cha đã là dock.
5. Đổi cha item sang flat bằng `keepWorld`.
6. Đổi cha dock xuống tip bằng `keepLocal`.
7. Đặt local item thành `T(1,0)`.
8. Đọc lại S0 mà không ghi vào nó.

Lập bảng cho trạng thái ban đầu và sau từng bước: thành công/no-op/lỗi, revision sống, cha của item, gốc world của item và tip. Tính đủ sáu hệ số local item sau bước 1 và world item sau bước 7. Với bước 8, ghi riêng dữ liệu đọc từ S0 và trạng thái sống. Đề xuất ít nhất bốn assertion để phát hiện cập nhật con bằng cache cũ, sửa dở khi lỗi hoặc làm biến đổi snapshot cũ; giải thích nhánh nào cần được tính lại khi chuyển sang tối ưu dirty subtree.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Trước khi root dịch: `A=(4,3)`, `B=(2,3)`, `P=(2,4)`. Vector `(1,1)` từ root tới B được scale thành `(2,2)`, quay thành `(-2,2)`, cộng gốc `(4,1)` thành `(2,3)`. Điểm P thêm nửa mét local theo X, qua scale/quay thành `(0,1)` trong world. Sau dịch root: `A=(7,3)`, `B=(5,3)`, `P=(5,4)`. Cả nhánh nhận cùng độ dời world `(3,0)`, nhưng không thể suy kết quả ban đầu bằng cộng position vì cha còn quay và scale.

**Bài 2.** Cha mới chỉ tịnh tiến nên inverse là `T(-3,-1)`. Local giữ world là `[0,2,-2,0,5,5]`. Gốc item vẫn `(8,6)` và điểm `(1,0)` là `(8,8)`. Nếu giữ local cũ, world mới là `[1,0,0,1,5,1]`: gốc `(5,1)`, điểm `(1,0)` là `(6,1)`. Cha ép phẳng không khả nghịch nên giữ world bị từ chối, parent/local/revision giữ nguyên. Giữ local không cần inverse và có thể chấp nhận trong miền affine của mẫu, nhưng phải chấp nhận rằng hình bị ép và world point không còn phân biệt đầy đủ theo X.

**Bài 3.** Hai cột B là `u=(sqrt(2),1/sqrt(2))`, `v=(-sqrt(2),1/sqrt(2))`; dot bằng `-1.5`, nên không vuông góc. Gốc C là `u`, tức xấp xỉ `(1.414214,0.707107)`. Ba assertion cho lệnh tạo chu trình: lệnh ném lỗi; snapshot sau bằng snapshot trước gồm cả parent/local/world; revision không tăng. Có thể kiểm tra thêm node vẫn đọc được sau lỗi. Khi tháo B giữ world, local B mới phải là đủ sáu hệ số của world cũ; local C không đổi. Ép về một bộ quay/scale vuông góc sẽ bỏ shear, nên không đáp ứng điều kiện bảo toàn toàn hình của bài.

**Bài 4.** Kết quả lý tưởng dưới đây bỏ qua sai số lượng giác cỡ epsilon. Đổi cha giữ world làm local item thành `[0,1,-0.5,0,4,0]`: nhân inverse dock với world item, không chỉ trừ gốc. Sau bước 7, world item là `[2,0,0,1,1,3]`.

| Mốc | Kết quả thao tác | Revision sống | Cha item | Gốc item world | Gốc tip world |
| --- | --- | --- | --- | --- | --- |
| Ban đầu | Tạo đủ năm node | 5 | cart | (6,3) | (5,3) |
| 1 | Thành công, trả `true` | 6 | dock | (6,3) | (5,3) |
| 2 | Thành công | 7 | dock | (6,3) | (5,3) |
| 3 | Thành công | 8 | dock | (7,3) | (6,3) |
| 4 | No-op, trả `false` | 8 | dock | (7,3) | (6,3) |
| 5 | Lỗi inverse, không commit | 8 | dock | (7,3) | (6,3) |
| 6 | Lỗi chu trình, không commit | 8 | dock | (7,3) | (6,3) |
| 7 | Thành công | 9 | dock | (1,3) | (1,4) |
| 8 | Chỉ đọc; trạng thái sống không đổi | 9 | dock | (1,3) | (1,4) |

S0 vẫn có revision `5`, cha item là cart, item ở `(6,3)` và tip ở `(5,3)`. Đây không phải cache sống bị trễ; đó là dữ liệu cố định của một lần công bố trước. Bước 4 không tạo revision vì không đổi quan hệ; bước 5 và 6 không tạo revision vì candidate không hợp lệ.

Các assertion cần có: (a) sau bước 1, ba điểm `(0,0)`, `(1,0)`, `(0,1)` của item giữ world trong epsilon và local tip không đổi; (b) bước 2 không làm nhánh item dịch, còn bước 3 làm cả item/tip dịch `(1,0)`; (c) snapshot trước/sau mỗi lỗi bằng nhau, gồm cả revision; (d) bước 4 trả `false` và revision vẫn `8`; (e) sau bước 7, tip là `(1,4)` dù không sửa local tip; (f) đọc lại S0 vẫn đúng các giá trị ban đầu và các mảng của nó vẫn bị đóng băng. Khi tối ưu, local cart đổi chỉ làm bẩn nhánh cart hiện tại, không phải item đã tách; dock đổi làm bẩn dock → item → tip; item đổi làm bẩn item → tip. Reparent phải đổi quan hệ phụ thuộc ngay và tính world cha trước con; không được dựa vào thứ tự tạo node.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một con giữ nguyên local vẫn đổi world khi cha quay?
2. Vì sao “nhân scale cha với scale con” chưa đủ mô tả mọi phép hợp thành?
3. Một node đã giữ đúng gốc world sau reparent còn có thể sai những gì?
4. Vì sao quan hệ cha biến đổi không đủ để quyết định ai được nhận điểm khi giao vật phẩm?
5. Vì sao một determinant khác 0 vẫn có thể khiến mẫu từ chối `keepWorld`, và tại sao không âm thầm thay scale gần 0 bằng một số khác?
6. Vì sao thứ tự tạo node không đủ để cập nhật world sau reparent, và điều gì phân biệt snapshot cũ với cache world hết hạn?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Local được diễn giải trong cơ sở của cha; cơ sở đó đổi hướng trong thế giới nên cùng bộ số local đi tới world point khác. Đó là hành vi đúng của vật gắn, không phải drift.
2. Các trục co giãn có thể quay tương đối qua nhiều cấp, tạo basis không trực giao. Một cặp scale riêng và một góc không giữ đủ hệ số shear.
3. Hướng trục, độ dài trục, định hướng phản chiếu và hình dạng của các điểm khác có thể đổi. Kiểm tra gốc cùng hai điểm cơ sở trong 2D thay vì chỉ một position.
4. Cây transform chỉ xác định phép đổi tọa độ. Quyền giao, chủ sở hữu vật phẩm và chống nhận trùng là trạng thái luật cần được xác nhận riêng trước khi phản hồi trình bày.
5. Phép đảo của basis gần suy biến có thể khuếch đại sai số, hoặc kết quả vượt miền hệ số cho phép; mẫu kiểm tra ngưỡng tương đối trước khi commit. Tự thay scale làm đổi hình và hợp đồng đầu vào, nên phải từ chối rõ ràng hoặc yêu cầu một chính sách khác được thiết kế trước.
6. Sau reparent, cha mới có thể được tạo muộn hơn con, nên duyệt theo thứ tự tạo có thể đọc world cha cũ. Cần tính theo phụ thuộc cha trước con hoặc kiểm tra revision. Snapshot cũ cố ý giữ một trạng thái bất biến đã công bố; cache sống hết hạn là dữ liệu đáng lẽ phải được tính lại cho revision đang đọc.

</details>

## Checklist nghiệm thu cây biến đổi

- [ ] Ghi rõ hệ trục, đơn vị, quy ước vector và thứ tự nhân trước khi nối mã thư viện/engine.
- [ ] Kiểm tra `W_child = W_parent × L_child` bằng một ca có cả tịnh tiến, quay 90 độ và scale khác 1.
- [ ] Xác nhận root dùng world bằng local và đồ thị cho phép nhiều root mà không tạo cha ngầm ngoài hợp đồng.
- [ ] Với `keepWorld`, so ba điểm không thẳng hàng trong epsilon, không chỉ so vị trí gốc.
- [ ] Với `keepLocal`, so đủ local trước/sau và chấp nhận world thay đổi theo cha mới, không nhầm với snap về gốc.
- [ ] Kiểm tra hậu duệ đi theo cha mới, không còn đi theo cha cũ, trong khi local hậu duệ không bị sửa để bù.
- [ ] Thử tạo chu trình, handle ngoài đồ thị và dữ liệu không hữu hạn; xác nhận lỗi không đổi snapshot hoặc revision.
- [ ] Thử cha scale 0 và gần suy biến; từ chối phép đảo không đạt chính sách mà không clamp âm thầm.
- [ ] Dùng một ca scale không đều kèm quay và một ca scale âm để kiểm tra shear/phản chiếu không bị mất khi bảo toàn world.
- [ ] Đọc world đúng revision sau thay local/reparent; xác nhận snapshot cũ và mảng trả ra không thể sửa trạng thái sống.
- [ ] Kiểm tra giới hạn số node/độ sâu/hệ số của mô hình; khi tích hợp engine, thử thêm hình, collider và lịch sử nội suy đại diện thay vì coi bài kiểm tra ma trận là kiểm thử engine.

## Ghi nhớ khi xây một nhánh biến đổi

Hãy đọc một local transform như một hợp đồng “không gian con đặt trong không gian cha”, không như sáu số độc lập. Cha thay đổi thì cả nhánh phụ thuộc thay đổi; giữ local và giữ world khi đổi cha là hai chính sách khác nhau. Quyền cập nhật, khả năng đảo, shear và vòng đời phải được làm rõ ở ranh giới thao tác.

Đối với nguyên mẫu nhỏ, một cây đơn giản, một pha cập nhật và một snapshot dễ tái lập thường hữu ích hơn nhiều lớp cache chưa đo được lợi ích. Khi tối ưu hoặc tích hợp engine, giữ các phép thử về ba điểm cơ sở, nhánh hậu duệ và giao dịch thất bại để biết việc thay đổi vẫn bảo toàn đúng hợp đồng.

## Tài liệu tham khảo

- [Godot Engine — Node2D](https://docs.godotengine.org/en/stable/classes/class_node2d.html): tra biến đổi local/global, position, rotation, scale và skew của node 2D; đối chiếu hệ trục trước khi chuyển mã mẫu sang engine.
- [Godot Engine — Node](https://docs.godotengine.org/en/stable/classes/class_node.html): tra `reparent`, loại node hỗ trợ giữ global, `owner` và vòng đời cây; đặc biệt không coi quan hệ tham chiếu là quyền sở hữu nghiệp vụ.
- [Godot Engine — Matrices and transforms](https://docs.godotengine.org/en/stable/tutorials/math/matrices_and_transforms.html): tra basis, hợp thành và shear. Mã đồ thị affine trong bài là mô hình dạy học riêng, không phải mã nội bộ Godot.
- [Unity 6.0 — Transform.SetParent](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/transform/setparent): đối chiếu tham số `worldPositionStays` và mục đích giữ cách đặt local hoặc giữ cách đặt world khi đổi cha.
- [Unity 6.0 — Transforms](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/gameobject-fundamentals/class-transform): tra parenting và các lưu ý với scale không đều trước khi dùng hierarchy cho hình vẽ, animation hoặc collider thật.
