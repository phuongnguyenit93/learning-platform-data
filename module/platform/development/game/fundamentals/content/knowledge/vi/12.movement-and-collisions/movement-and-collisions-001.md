# Chuyển động động học và chuyển động dựa trên vật lý

> Khi chọn cách di chuyển một đối tượng, câu hỏi đầu tiên là ai có quyền quyết định vị trí và vận tốc sau một bước: bộ điều khiển theo luật thiết kế hay mô phỏng chịu lực và tiếp xúc. Hai cách có thể cùng xuất hiện trong một game, nhưng không được âm thầm tranh quyền ghi trên cùng một vật thể trong cùng một bước.

## Mục tiêu học tập

- Phân biệt chuyển động do kịch bản quy định với chuyển động của vật thể động chịu lực, xung lượng và tiếp xúc.
- Chọn mô hình theo yêu cầu điều khiển, tương tác và khả năng kiểm chứng của một nguyên mẫu.
- Theo dõi đúng đơn vị của vị trí, vận tốc, gia tốc, lực và xung lượng qua một bước mô phỏng.
- Giải thích vì sao có va chạm không đồng nghĩa với việc vật thể phải do mô phỏng động lực học điều khiển.
- Kiểm tra một lõi chuyển động bằng dấu vết số, trạng thái biên và chính sách tạm dừng thay vì chỉ nhìn hình ảnh.

## 1. Bắt đầu từ hợp đồng chuyển động, không từ tên component

Trong nguyên mẫu game, ta thường gặp hai yêu cầu rất khác nhau:

- **Xe giao thư điều khiển chính xác:** giữ phải thì xe chạy 2 m/s, thả thì dừng; không đi qua bức tường; tải hình ảnh nặng nhẹ không thay đổi tốc độ.
- **Thùng hàng bị đẩy:** cùng một lực đẩy thì thùng nặng tăng tốc chậm hơn; bỏ tay ra vẫn trôi; gặp tường thì tiếp xúc làm thay đổi vận tốc.

Cả hai đều có vị trí, vận tốc và có thể có hình va chạm. Điểm khác là **cách tạo ra trạng thái tiếp theo**.

### 1.1. Chuyển động động học theo điều khiển

Trong ngữ cảnh bài này, *chuyển động động học* hay *kinematic movement* chỉ đường điều khiển mà mã gameplay chủ động chọn vận tốc, độ dời hoặc đích tới. Bộ điều khiển có thể dùng truy vấn hình học hay API di chuyển có kiểm tra va chạm để điều chỉnh yêu cầu trước khi chốt vị trí.

Ví dụ: ý định đi phải → vận tốc mong muốn 2 m/s → yêu cầu tiến 0,2 m trong 0,1 s → kiểm tra bức tường → chỉ được tiến 0,05 m.

Điều này **không** đồng nghĩa với “cộng thẳng vào transform mà không kiểm tra”. Va chạm và phản hồi có thể là trách nhiệm của bộ điều khiển. Nhân vật do kịch bản điều khiển còn có thể tự tích phân trọng lực, gia tốc hay vận tốc rơi. Việc có biến `velocity` và `gravity` không tự biến nó thành một rigid body động do solver điều khiển.

### 1.2. Chuyển động dựa trên mô phỏng vật lý

Với một vật thể động (*dynamic rigid body*), game thường cung cấp lực, xung lượng, mô-men hoặc mục tiêu điều khiển phù hợp. Mô phỏng dùng trạng thái hiện tại, khối lượng, lực và các ràng buộc tiếp xúc để tạo trạng thái tiếp theo.

Ý định đi phải lúc này có thể được ánh xạ thành lực kéo 4 N. Vận tốc mới còn phụ thuộc vào vận tốc cũ, khối lượng, lực cản và tiếp xúc. Không thể suy “đang giữ phải” thành “chắc chắn đang đi phải”: vật đang trôi sang trái có thể cần thời gian để hãm rồi đổi chiều.

Không phải mọi đại lượng của vật thể động đều bị cấm sửa trực tiếp. Một engine có thể cho đặt vận tốc hoặc dịch chuyển đặc biệt. Nhưng khi làm vậy, đó là một quyết định can thiệp vào mô phỏng, cần biết chính xác lực hay vận tốc nào được giữ hoặc thay thế. Không nên vừa dùng lực cho độ ì vừa ghi đè vận tốc mỗi khung rồi cho rằng hai việc tự cộng đúng ý định.

### 1.3. Tên “kinematic” không có cùng hợp đồng trong mọi công cụ

Cần tách **chiến lược điều khiển** khỏi **kiểu body cụ thể của engine**. Chẳng hạn, `CharacterBody2D` của Godot cung cấp đường di chuyển do script điều khiển cùng các tiện ích va chạm; tài liệu `CharacterBody2D` mô tả riêng hành vi của nó. Trong Box2D, kiểu `b2_kinematicBody` có quy tắc cặp body được xét tiếp xúc riêng, không phải bản thay thế một-một cho character controller.

Vì vậy, câu “kinematic luôn bị tường static chặn” không phải quy tắc chung. Bài mẫu dưới đây có bộ chặn biên **do ta tự định nghĩa**, không tuyên bố đó là mặc định của Box2D hay bất kỳ engine nào.

| Câu hỏi | Bộ điều khiển động học | Vật thể động dựa trên vật lý |
| --- | --- | --- |
| Đầu vào thường đưa xuống lớp chuyển động | Vận tốc, độ dời, đích hoặc ý định có luật riêng | Lực, xung lượng, mô-men, hoặc cơ chế điều khiển được lựa chọn rõ |
| Ai xác nhận chuyển động cuối | Mã điều khiển và API/truy vấn va chạm đã chọn | Bước mô phỏng và bộ giải ràng buộc |
| Khối lượng có tự làm đổi đáp ứng không | Không, trừ khi luật điều khiển chủ động dùng nó | Có với lực/xung lượng có phụ thuộc khối lượng |
| Thả đầu vào | Tùy luật: dừng ngay hoặc giảm dần | Không tự đồng nghĩa vận tốc bằng 0 |
| Có thể va chạm không | Có, nếu có đường kiểm tra/phản hồi phù hợp | Có, theo cấu hình body, shape, filter và solver |
| Kiểm tra trọng tâm | Yêu cầu so với độ dời được chấp nhận | Lực, khối lượng, thời gian, vận tốc và kết quả tiếp xúc |

## 2. Nối ý định tới vận tốc bằng đúng đại lượng

### 2.1. Giữ đơn vị trên giấy trước khi sửa công thức

Ta dùng một trục ngang, chiều dương sang phải:

| Ký hiệu | Ý nghĩa | Đơn vị trong bài |
| --- | --- | --- |
| `x` | Tọa độ tâm xe | m |
| `v` | Vận tốc | m/s |
| `a` | Gia tốc | m/s² |
| `h` | Thời gian một bước mô phỏng | s |
| `m` | Khối lượng | kg |
| `F` | Lực kéo | N = kg·m/s² |
| `J` | Xung lượng | N·s = kg·m/s |
| `c` | Hệ số cản tuyến tính của mô hình riêng | kg/s |
| `axis` | Ý định có hướng và biên độ | Không có đơn vị, từ −1 tới 1 |

Đơn vị “m” là hợp đồng của ví dụ. Với game dùng pixel hay đơn vị engine khác, phải có tỉ lệ chuyển nhất quán; không lấy con số tốc độ của dự án dùng mét áp thẳng vào dự án dùng pixel rồi kết luận một phương pháp quá nhanh.

### 2.2. Động học: thiết kế vận tốc trước

Với bộ điều khiển dừng ngay:

```text
v_mong_muốn = axis × tốc_độ
độ_dời_yêu_cầu = v_mong_muốn × h
vị_trí_đề_nghị = vị_trí_cũ + độ_dời_yêu_cầu
```

Sau kiểm tra môi trường, vị trí được chấp nhận có thể khác vị trí đề nghị. Nên giữ riêng ít nhất:

- Vận tốc mong muốn: người chơi đang yêu cầu gì.
- Vận tốc trạng thái sau xử lý: lớp chuyển động dự định duy trì gì sau bước.
- Độ dời thật chia cho thời gian bước: trong bước vừa rồi thực sự đi được bao nhiêu.

Ví dụ, tâm xe đang ở 4,70 m, biên phải cho tâm là 4,75 m, tốc độ mong muốn 2 m/s, `h = 0,1 s`. Yêu cầu là 0,20 m nhưng chỉ chấp nhận 0,05 m. Vận tốc trung bình theo độ dời là 0,5 m/s. Nếu luật chạm tường chốt vận tốc hướng vào tường bằng 0 thì vận tốc trạng thái cuối bước là 0, không phải 0,5 hoặc 2.

Bộ điều khiển vẫn có thể tạo độ tăng/giảm tốc. Ví dụ, mỗi bước tiến vận tốc hiện tại lại gần vận tốc đích một lượng không quá `a_max × h`. Đó là **luật tạo cảm giác có gia tốc**; chưa đủ để khẳng định vật thể có tương tác động lực học với các body khác.

### 2.3. Động lực học: lực đổi vận tốc theo thời gian

Trong mô hình một trục với khối lượng không đổi:

```text
F_tổng = F_kéo + F_cản
F_cản = −c × v
 a = F_tổng / m
```

Một phép tích phân đơn giản là Euler bán ẩn:

```text
v_mới = v_cũ + a × h
x_đề_nghị = x_cũ + v_mới × h
```

Ta gọi nó là bán ẩn vì dùng vận tốc **đã cập nhật** để cập nhật vị trí. Đây là xấp xỉ số của một mô hình đơn giản, không phải đáp án liên tục chính xác cho mọi lực hoặc bước thời gian.

Nếu `F = 4 N`, `m = 2 kg`, không cản thì `a = 2 m/s²`. Bắt đầu đứng yên ở `x = 1 m`, `h = 0,1 s`:

| Bước | Vận tốc mới, m/s | Vị trí mới, m |
| --- | ---: | ---: |
| 0 | 0,0 | 1,00 |
| 1 | 0,2 | 1,02 |
| 2 | 0,4 | 1,06 |
| 3 | 0,6 | 1,12 |
| 4 | 0,8 | 1,20 |
| 5 | 1,0 | 1,30 |

Tại 0,5 s, nghiệm liên tục của gia tốc không đổi cho độ dời `0,5 × 2 × 0,5² = 0,25 m`; mô hình bán ẩn cho 0,30 m. Đừng viết assertion rằng vị trí phải bằng nghiệm liên tục rồi “sửa” khối lượng để ép qua test. Phải chọn điều kiện nghiệm thu đúng với phương pháp số và sai số cho phép.

### 2.4. Xung lượng không phải lực được đổi tên

Một xung lượng làm đổi vận tốc theo:

```text
Δv = J / m
```

`J = 2 N·s` lên khối lượng 2 kg làm tăng vận tốc 1 m/s. Không nhân thêm `h` vào công thức này. Nếu game muốn một cú đẩy duy nhất, đầu vào tạo xung lượng cần là một **sự kiện được tiêu thụ một lần**, không phải mức đang giữ được áp lại mỗi tick.

Ngược lại, lực 4 N được duy trì trong 0,5 s có tổng xung lượng 2 N·s, nhưng lịch vị trí trong nửa giây khác với việc nhận toàn bộ xung lượng ngay đầu khoảng. Cùng vận tốc cuối chưa đồng nghĩa cùng đường đi hoặc cùng thời điểm chạm tường.

Khi dùng API của engine, phải đọc chế độ cụ thể. Ví dụ tài liệu `Rigidbody.AddForce` của Unity phân biệt `Force`, `Acceleration`, `Impulse` và `VelocityChange`; không được suy cả bốn cùng dùng công thức `F × h / m` chỉ vì cùng đi qua tên hàm `AddForce`.

## 3. Va chạm là một phần riêng của hợp đồng

### 3.1. Phát hiện và phản hồi không phải một việc

- **Phát hiện:** hình nào giao nhau, đường đi có gặp mặt nào, khoảng tiến hợp lệ còn bao nhiêu.
- **Phản hồi:** dừng, trượt, bật lại, đẩy vật khác, tạo sự kiện hay chỉ đánh dấu đang tiếp xúc.

Một bộ điều khiển động học có thể quét hình dạng tới vị trí đích rồi chỉ đi đến chỗ an toàn. Một vật thể động có thể được solver xử lý tiếp xúc và trao đổi xung lượng. Việc đều “không xuyên tường” không làm hai đường này có cùng nghĩa.

Tương tự, một vùng phát hiện đi vào để nhặt sao không nhất thiết cần lực phản hồi. Không nên làm mọi vùng tương tác thành vật cản chỉ để nhận callback.

### 3.2. Một vật thể cần một nguồn chuyển động có thẩm quyền

Chuỗi cập nhật nên đọc được theo hướng sau:

```mermaid
flowchart TD
    I["Input thành ý định có tên"] --> C["Chọn hợp đồng chuyển động"]
    C --> K["Bộ điều khiển tạo vận tốc hoặc độ dời"]
    C --> D["Mô phỏng nhận lực và xung lượng"]
    K --> Q["Kiểm tra và điều chỉnh theo môi trường"]
    D --> S["Tích phân và giải tiếp xúc"]
    Q --> A["Chốt vị trí và vận tốc"]
    S --> A
    A --> R["Snapshot cho hiển thị và âm thanh"]
    A --> E["Sự kiện tiếp xúc đã xác nhận"]
```

Sơ đồ không yêu cầu tự xây hai engine. Nó chỉ buộc nhóm chỉ ra nhánh nào đang có quyền chốt chuyển động của một đối tượng.

Nếu animation đồng thời kéo root, mã gameplay ghi transform, còn solver ghi rigid body thì dấu vết “ai sửa sau cùng” sẽ quyết định hình ảnh. Triệu chứng có thể là giật, xuyên, mất xung lực hoặc mỗi máy một cảm giác. Cách sửa là chọn thẩm quyền và đưa các thành phần còn lại về vai trò đầu vào hoặc trình bày.

### 3.3. Teleport cần đường riêng

Đặt lại nhân vật ở điểm xuất phát không phải chuyển động thông thường với vận tốc cực lớn. Một đường dịch chuyển tức thời nên công bố rõ:

1. Đích có hợp lệ, có nằm chồng lên vật cản không?
2. Có giữ vận tốc hay đặt lại bằng 0?
3. Snapshot trước để nội suy có bị vô hiệu hóa không?
4. Những callback hoặc ý định còn chờ của trạng thái cũ được xử lý thế nào?
5. Sự kiện xuất hiện ở đích có phải một hành động mới theo luật không?

Tài liệu Box2D cảnh báo việc đặt transform sau khi tạo body được xem như teleport và có thể có tác động không mong muốn. Cần dùng đường điều khiển được tài liệu engine hỗ trợ, thay vì dùng teleport mỗi khung để giả lập di chuyển bình thường.

## 4. Chọn mô hình theo điều cần kiểm chứng

Không nên chọn “vật lý cho thật” hoặc “động học cho dễ” trước khi có hành vi cần thử.

| Tình huống nguyên mẫu | Hướng khởi đầu hợp lý | Câu cần kiểm tra |
| --- | --- | --- |
| Nhân vật cần nhảy đúng khoảng, đổi hướng rõ, có dung sai thao tác | Bộ điều khiển nhân vật/động học | Độ đáp ứng, dốc, cạnh, thứ tự kiểm tra và quyền hỗ trợ có đúng ý đồ không? |
| Thùng cần bị nhiều vật đẩy và phản ứng theo khối lượng | Vật thể động | Lực, ma sát, tiếp xúc và ổn định theo bước có đạt yêu cầu không? |
| Cửa hoặc sàn đi theo hành trình tác giả đã đặt | Đường chuyển động được điều khiển hoặc body phù hợp engine | Vật đứng trên hoặc bị ép cạnh tương tác thế nào? |
| Viên trang trí chỉ bay trên giao diện | Chuyển động trình bày | Có cần tham gia mô phỏng gameplay không? |
| Game giải đố theo ô, mỗi lần đi một ô có luật rõ | Mô hình rời rạc, trình bày nội suy | Solver liên tục có bổ sung giá trị gì cho câu hỏi của nguyên mẫu? |

Một nhân vật dùng bộ điều khiển riêng và một thùng dùng rigid body động có thể cùng tồn tại. Tuy nhiên, **tương tác giữa chúng là một thiết kế cần làm**, không phải kết quả tự nhiên chỉ vì hai shape chạm nhau. Cần chốt lực đẩy tối đa, phản ứng khi thùng kẹt, khối lượng có ảnh hưởng tới nhân vật không và bên nào được giải vị trí cuối.

Đối với nguyên mẫu nhỏ, có thể thử hai cấu hình bằng cùng một tác vụ: đi tới vạch, dừng trong một vùng, đổi chiều và tiếp xúc tường. Ghi vị trí/vận tốc theo tick rồi hỏi người thử về khả năng dự đoán. Không dùng một thông số `speed = 4` ở cả hai kiểu khi một bên hiểu là m/s còn bên kia hiểu là N, vì đó không phải phép so sánh cùng đầu vào vật lý.

## 5. Ví dụ hoàn chỉnh: hai xe trên một ray có biên

### 5.1. Phạm vi và luật mô phỏng

Phòng thử “Ray giao thư” so sánh hai cách điều khiển trên một trục. Đây là mô hình toán và kiểm thử tự xây dựng, không phải một bản mô phỏng tương đương engine thương mại.

- Ray dài 5 m, từ 0 tới 5.
- Xe là đoạn có nửa chiều dài 0,25 m. Tâm hợp lệ từ 0,25 tới 4,75 m.
- Mỗi xe khởi đầu ở 1 m, vận tốc 0.
- Bước mô phỏng cố định 0,1 s. Mỗi lời gọi `step` là đúng một bước, không nhận thời gian render.
- Xe động học: `axis × 2 m/s`; thả thì dừng ngay.
- Xe động: lực kéo tối đa 4 N, khối lượng mặc định 2 kg, hệ số cản mặc định 0 kg/s.
- Xe động nhận thêm xung lượng tùy chọn theo một ID. ID đã được chấp nhận không được cấp lại.
- Cùng bước có xung lượng và lực: cộng `J/m` vào vận tốc trước, tính lực cản từ vận tốc ấy, rồi tích phân lực.
- Khi vị trí đề nghị vượt biên hoặc đến đúng biên với vận tốc hướng ra ngoài, tâm bị chặn và vận tốc trạng thái chốt bằng 0. Không bật lại.
- Tạm dừng: không chạy bước, không tiêu thụ ID xung lượng và không giữ lệnh trong hàng chờ. Người gọi chịu trách nhiệm không phát lại thao tác cũ ngoài ý muốn.
- Đóng xe: không chạy bước nữa. Snapshot đã trả về không được dùng để sửa trạng thái bên trong.

Biên trong bài là hai mặt phẳng bất động và ray không có chướng ngại giữa đường. Cách chặn tâm tại hai biên xử lý đúng **mô hình giới hạn này**; nó không phải thuật toán chống xuyên tổng quát cho tường mỏng, góc, sàn chuyển động, hai vật thể chạy ngược chiều hay va chạm quay.

### 5.2. Chạy bản mẫu

Lưu toàn bộ khối dưới thành `ray-giao-thu.mjs` trong một thư mục thực hành riêng. Chạy bằng Node.js hỗ trợ ES module:

```bash
node ray-giao-thu.mjs
```

Không cần cài thư viện ngoài. Các trường cấu hình của hai mode khác nhau được kiểm tra tách biệt để tránh truyền khối lượng vào bộ điều khiển rồi tưởng nó đang được sử dụng.

```javascript
import assert from 'node:assert/strict';

const EPS = 1e-10; // Chỉ dùng so kết quả test, không làm nới biên ray.
const near = (actual, expected) => {
  assert.ok(Math.abs(actual - expected) < EPS, `${actual} != ${expected}`);
};
const finite = (n, label) => {
  if (!Number.isFinite(n)) throw new TypeError(`${label}: not finite`);
  return n;
};
const plain = (value, label) => {
  if (value === null || typeof value !== 'object' || Array.isArray(value)
      || Object.getPrototypeOf(value) !== Object.prototype) {
    throw new TypeError(`${label}: expected plain object`);
  }
};
const keysOnly = (object, keys) => {
  for (const key of Object.keys(object)) {
    if (!keys.includes(key)) throw new TypeError(`unknown key: ${key}`);
  }
};

class Cart {
  #cfg;
  #state;
  #seen = new Set();

  constructor(options) {
    plain(options, 'options');
    const { mode } = options;
    if (mode !== 'kinematic' && mode !== 'dynamic') {
      throw new TypeError('mode');
    }
    const common = ['mode', 'h', 'left', 'right', 'radius', 'x'];
    keysOnly(options, common.concat(mode === 'kinematic'
      ? ['speed'] : ['mass', 'drive', 'drag']));
    const cfg = {
      mode, h: 0.1, left: 0, right: 5, radius: 0.25, x: 1,
      ...(mode === 'kinematic' ? { speed: 2 }
        : { mass: 2, drive: 4, drag: 0 }),
      ...options
    };
    for (const [key, value] of Object.entries(cfg)) {
      if (key !== 'mode') finite(value, key);
    }
    if (cfg.h <= 0 || cfg.h > 0.1 || cfg.radius <= 0
        || cfg.left + cfg.radius >= cfg.right - cfg.radius
        || cfg.x < cfg.left + cfg.radius
        || cfg.x > cfg.right - cfg.radius) {
      throw new RangeError('geometry or step');
    }
    if (mode === 'kinematic' && cfg.speed < 0) {
      throw new RangeError('speed');
    }
    if (mode === 'dynamic' && (cfg.mass <= 0 || cfg.drive < 0
        || cfg.drag < 0 || cfg.drag * cfg.h / cfg.mass > 1)) {
      throw new RangeError('mass, drive or explicit drag step');
    }
    this.#cfg = Object.freeze(cfg);
    this.#state = { tick: 0, x: cfg.x, v: 0, phase: 'running' };
  }

  snapshot() {
    return Object.freeze({ mode: this.#cfg.mode, ...this.#state });
  }

  setPaused(paused) {
    if (typeof paused !== 'boolean') throw new TypeError('paused');
    if (this.#state.phase === 'closed') return false;
    this.#state = { ...this.#state, phase: paused ? 'paused' : 'running' };
    return true;
  }

  close() {
    if (this.#state.phase === 'closed') return false;
    this.#state = { ...this.#state, phase: 'closed' };
    this.#seen.clear();
    return true;
  }

  step(command = {}) {
    plain(command, 'command');
    keysOnly(command, ['axis', 'kick']);
    const axis = command.axis === undefined ? 0 : command.axis;
    finite(axis, 'axis');
    if (Math.abs(axis) > 1) throw new RangeError('axis');
    let kick = null;
    if (command.kick !== undefined) {
      plain(command.kick, 'kick');
      keysOnly(command.kick, ['id', 'j']);
      const { id, j } = command.kick;
      if (typeof id !== 'string' || id.length < 1 || id.length > 32) {
        throw new TypeError('kick.id');
      }
      finite(j, 'kick.j');
      if (this.#cfg.mode !== 'dynamic') {
        throw new TypeError('kinematic cart has no impulse API');
      }
      kick = { id, j };
    }
    const s = this.#state;
    if (s.phase !== 'running') {
      return Object.freeze({ applied: false, reason: s.phase,
        state: this.snapshot() });
    }
    if (s.tick >= 100000) throw new RangeError('lab tick budget');
    const c = this.#cfg;
    const newKick = kick !== null && !this.#seen.has(kick.id);
    if (newKick && this.#seen.size >= 1024) {
      throw new RangeError('lab impulse-id budget');
    }
    let requestedVelocity;
    let force = 0;
    let v;
    if (c.mode === 'kinematic') {
      requestedVelocity = axis * c.speed;
      v = requestedVelocity;
    } else {
      const afterKick = s.v + (newKick ? kick.j / c.mass : 0);
      finite(afterKick, 'after impulse');
      force = axis * c.drive - c.drag * afterKick;
      finite(force, 'net force');
      v = afterKick + (force / c.mass) * c.h;
      requestedVelocity = null; // Không giả rằng axis là vận tốc đích.
    }
    finite(v, 'velocity candidate');
    const candidate = finite(s.x + v * c.h, 'position candidate');
    const lo = c.left + c.radius;
    const hi = c.right - c.radius;
    let x = candidate;
    let contact = null;
    if (candidate <= lo && v < 0) {
      x = lo;
      v = 0;
      contact = 'left';
    } else if (candidate >= hi && v > 0) {
      x = hi;
      v = 0;
      contact = 'right';
    }
    const measuredVelocity = finite((x - s.x) / c.h, 'measured velocity');
    const next = { tick: s.tick + 1, x, v, phase: s.phase };
    // Toàn bộ phép tính/validation hoàn tất trước điểm commit.
    if (newKick) this.#seen.add(kick.id);
    this.#state = next;
    return Object.freeze({
      applied: true, reason: 'stepped', requestedVelocity, force,
      impulseApplied: newKick, contact, measuredVelocity,
      state: this.snapshot()
    });
  }
}

const kin = new Cart({ mode: 'kinematic' });
const light = new Cart({ mode: 'dynamic' });
const heavy = new Cart({ mode: 'dynamic', mass: 4 });
const rows = [];
for (let tick = 1; tick <= 5; tick++) {
  kin.step({ axis: 1 });
  light.step({ axis: 1 });
  heavy.step({ axis: 1 });
  rows.push({ tick, kinematicX: kin.snapshot().x.toFixed(2),
    lightX: light.snapshot().x.toFixed(2),
    heavyX: heavy.snapshot().x.toFixed(2) });
}
console.table(rows);
near(kin.snapshot().x, 2);
near(light.snapshot().x, 1.30);
near(heavy.snapshot().x, 1.15);
near(light.snapshot().v, 1);
near(heavy.snapshot().v, 0.5);
kin.step({ axis: 0 });
light.step({ axis: 0 });
near(kin.snapshot().x, 2);
near(kin.snapshot().v, 0);
near(light.snapshot().x, 1.4);
near(light.snapshot().v, 1);

const wall = new Cart({ mode: 'kinematic', x: 4.7 });
const hit = wall.step({ axis: 1 });
near(hit.requestedVelocity, 2);
near(hit.state.x, 4.75);
near(hit.measuredVelocity, 0.5);
near(hit.state.v, 0);
assert.equal(hit.contact, 'right');
near(wall.step({ axis: -1 }).state.x, 4.55);

const impulse = new Cart({ mode: 'dynamic', drive: 0 });
assert.equal(impulse.step({ kick: { id: 'K1', j: 2 } }).impulseApplied, true);
assert.equal(impulse.step({ kick: { id: 'K1', j: 2 } }).impulseApplied, false);
near(impulse.snapshot().v, 1);
near(impulse.snapshot().x, 1.2);
impulse.setPaused(true);
const beforePause = impulse.snapshot();
assert.equal(impulse.step({ kick: { id: 'K2', j: 2 } }).applied, false);
assert.deepEqual(impulse.snapshot(), beforePause);
impulse.setPaused(false);
assert.equal(impulse.step({ kick: { id: 'K2', j: 2 } }).impulseApplied, true);
near(impulse.snapshot().v, 2);
near(impulse.snapshot().x, 1.4);

const beforeInvalid = impulse.snapshot();
assert.throws(() => impulse.step({ axis: NaN }), TypeError);
assert.deepEqual(impulse.snapshot(), beforeInvalid);
assert.throws(() => new Cart({ mode: 'kinematic', mass: 2 }), TypeError);
assert.throws(() => new Cart({ mode: 'dynamic', mass: 0 }), RangeError);
assert.throws(() => kin.step({ kick: { id: 'X', j: 1 } }), TypeError);
assert.equal(impulse.close(), true);
assert.equal(impulse.close(), false);
assert.equal(impulse.step({ axis: 1 }).applied, false);
assert.equal(Object.isFrozen(impulse.snapshot()), true);
console.log('PASS: motion modes, walls, impulse, pause and input contracts');
```

Chương trình dùng ngân sách 100.000 tick và 1.024 ID xung lượng mới cho mỗi xe. Giới hạn giúp một phòng thử hữu hạn không giữ bộ nhớ vô hạn. Nếu cần chạy lâu hơn, thiết kế vòng đời phiên và cơ chế cấp ID phù hợp; đừng âm thầm xóa ID cũ trong cùng miền chống cấp trùng rồi cho phép một lệnh đã xử lý có hiệu lực lần nữa.

ID là quy ước mô phỏng để minh họa tiêu thụ một lần. Bản mẫu không triển khai giao thức mạng, xác thực hay lưu bền. Cùng ID gửi lại với `j` khác vẫn không tạo thêm xung lượng; đây không phải API cho phép sửa một xung lượng đã commit. Các trường `axis` trong mỗi lời gọi vẫn là ý định của **bước mới**, nên việc trùng ID xung lượng không biến cả lời gọi thành bản replay của một tick cũ.

### 5.3. Đọc kết quả bằng câu hỏi thiết kế

Bảng đầu chương trình cho:

| Tick | Động học, m | Động 2 kg, m | Động 4 kg, m |
| --- | ---: | ---: | ---: |
| 1 | 1,20 | 1,02 | 1,01 |
| 2 | 1,40 | 1,06 | 1,03 |
| 3 | 1,60 | 1,12 | 1,06 |
| 4 | 1,80 | 1,20 | 1,10 |
| 5 | 2,00 | 1,30 | 1,15 |

Không nên kết luận “động học tốt hơn vì đi xa hơn”. Hai cấu hình đang trả lời hai câu hỏi:

- Bộ điều khiển có giữ được tốc độ đã cam kết không?
- Cùng lực và thời gian, thay khối lượng có tạo đáp ứng dự kiến không?

Muốn so cảm giác dừng, cần đặt nhiệm vụ và hiệu chỉnh hai bộ điều khiển tới phạm vi có ý nghĩa, rồi ghi nhận overshoot, thời gian hãm và mức người chơi dự đoán được. Không dùng một lần chạy với thông số tùy ý để xếp hạng cả hai kỹ thuật.

### 5.4. Những lựa chọn quan trọng của mẫu

**Thứ nhất, tách hai hợp đồng đầu vào.** Mode động học dùng tốc độ, mode động dùng lực. Constructor từ chối `mass` ở mode động học thay vì nhận nhưng bỏ qua. Cách này làm lỗi cấu hình xuất hiện ngay tại ranh giới.

**Thứ hai, giữ thời gian mô phỏng cố định trong cấu hình.** Không nhận `delta` từ bất kỳ chỗ nào gọi `step`. Bộ điều phối bên ngoài quyết định khi nào chạy tick. Đây là cách thu nhỏ bài thử, không phải khẳng định chỉ cần bước cố định là mọi engine sẽ tái lập giống hệt giữa nền tảng.

**Thứ ba, phân biệt vận tốc cuối với độ dời thực.** Ca chạm tường có thể đi một phần trong bước rồi dừng. Dùng `measuredVelocity` cho báo cáo khoảng đã đi, còn `state.v` là vận tốc cho bước tiếp. Không lấy một trong hai thay cho nhau mà không ghi ý nghĩa.

**Thứ tư, tính trên biến tạm rồi commit.** `NaN`, tràn phép nhân, hình học sai hay hết ngân sách không để lại nửa cập nhật. ID xung lượng chỉ được ghi nhận sau khi phép tính hợp lệ, nên lỗi trước commit không làm mất một quyền chưa thực sự áp dụng.

**Thứ năm, va chạm được mô tả hẹp.** Xe không quay; chỉ có hai biên cố định; không trao đổi động lượng giữa hai xe. Vì vậy mẫu có thể kiểm chứng bằng số mà không giả một đoạn clamp là rigid-body solver đầy đủ.

### 5.5. Ngoại lệ và giới hạn cần chủ động thử

- **Đứng sát tường rồi giữ hướng vào tường:** vị trí không tăng, vận tốc hướng ra ngoài miền bị triệt tiêu; chuyển hướng ngược phải đi ra được.
- **Nhận xung lượng trùng:** không cộng thêm `J/m`. Tuy nhiên, lực của bước mới vẫn được tính nếu `axis` khác 0.
- **Tạm dừng khi một thao tác đến:** không tiến tick và không nhận ID. Bên input nên hủy hay giữ thao tác theo luật riêng; ví dụ không có hàng chờ để tự xử lý thay.
- **Lực quá lớn sinh số không hữu hạn:** báo lỗi trước commit. Không âm thầm thay `Infinity` bằng một tọa độ biên và coi bước hợp lệ.
- **Hệ số cản quá lớn so với bước:** constructor từ chối miền `c × h / m > 1` của cách lấy mẫu cản tường minh này. Đó là giới hạn riêng của phòng thử, không phải quy luật rằng mọi solver hoặc mọi mô hình damping đều dùng cùng ngưỡng.
- **Ảnh đang nội suy từ snapshot cũ:** không ghi ảnh nội suy trở lại `Cart`. Nếu cần hiển thị sau một lần reset/teleport, có thể phải đặt cả snapshot trước và sau về trạng thái mới để tránh vẽ đường đi không tồn tại.

## 6. Đưa mô hình vào engine và vòng chơi thật

### 6.1. Phân công giữa input, controller và mô phỏng

Một pipeline dễ kiểm tra thường có các vai trò:

1. Lớp input ghi mức trục và sự kiện một lần theo người chơi/thiết bị.
2. Bộ điều khiển biến ý định thành yêu cầu chuyển động hoặc lực theo mode đã chọn.
3. Bước vật lý/di chuyển có kiểm tra môi trường xác nhận trạng thái.
4. Gameplay đọc kết quả tiếp xúc theo chính sách của engine và luật.
5. Renderer/animation/âm thanh nhận snapshot và sự kiện đã xác nhận.

Nếu callback physics có thể chạy nhiều lần giữa hai khung render, không được đọc một biến “vừa bấm” rồi áp xung lượng ở mọi lần chạy. Hãy định nghĩa mốc tiêu thụ và xóa đúng sau khi lệnh được xử lý. Ngược lại, một lực kéo đang giữ thường cần được cung cấp cho từng bước mà lực ấy có hiệu lực, theo hợp đồng API.

### 6.2. Tách nơi nhập đơn vị và nơi API đã xử lý thời gian

Trong lõi tự viết, ta tự dùng `F/m × h`. Với engine đã nhận lực thật, engine có thể tích phân theo bước của nó. Nhân lực thêm `delta` trước khi gọi chế độ Force có thể làm kết quả bị nhân thời gian hai lần.

Còn API nhận **độ dời** thì thường cần đưa `v × h`, trong khi API nhận **vận tốc** có thể tự dùng thời gian khi di chuyển. Không nhớ bằng tên “Move”; mở tài liệu đúng overload và phiên bản, ghi trên biến `desiredVelocity`, `requestedDisplacement` hay `impulse` để giữ ý nghĩa.

### 6.3. Dốc, nhảy, nền chuyển động và push là các chính sách thêm

Bài một trục chưa giải quyết các câu hỏi của nhân vật hoàn chỉnh:

- Tốc độ theo mặt dốc được tính dọc bề mặt hay theo chiếu ngang?
- Đứng trên nền đi lên có được mang theo không, và khi rời nền giữ vận tốc nào?
- Coyote time cấp quyền nhảy hay trực tiếp làm đổi vận tốc?
- Nhảy bằng đặt vận tốc, xung lượng hay một đường cong có điều khiển?
- Nhân vật đẩy thùng bằng lực thực, giới hạn tốc độ hay dịch chuyển kèm kiểm tra?
- Rơi khỏi nền chuyển từ trạng thái bám sang rơi tại mốc nào?

Mỗi quyết định cần được nối vào một nguồn trạng thái có thẩm quyền. Không nên cài hết vào bài thử đầu tiên, nhưng phải biết giới hạn để không mang kết luận “đã xử lý va chạm” sang một phạm vi chưa kiểm tra.

### 6.4. Khi muốn chuyển mode

Một thay đổi như “đang chạy chính xác rồi bị hất văng” có thể là chuyển sang điều khiển khác. Cần chốt tại biên tick:

- Lấy vận tốc thực nào làm đầu vào cho mode mới?
- Chuyển ai sở hữu vị trí và vô hiệu hóa đường cũ ở đâu?
- Giữ hay xóa lực, input buffer, tiếp xúc và snapshot nội suy?
- Khi về mode điều khiển, có snap vận tốc hay chuyển tiếp có giới hạn gia tốc?

Ví dụ này cố ý không có `setMode` lúc đang chạy. Tạo một API chuyển mode mà không giải các câu hỏi trên dễ làm cú đẩy biến mất ở khung kế tiếp do controller ghi đè vận tốc.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa theo hợp đồng |
| --- | --- | --- |
| Nhân vật có collider nhưng vẫn xuyên khi ghi transform | Đường ghi vị trí bỏ qua cơ chế kiểm tra cần dùng; callback xảy ra sau không tự sửa mọi tình huống | Chọn đường di chuyển/query được hỗ trợ và kiểm tra đúng hình, bước cùng filter |
| Tăng mass nhưng xe động học vẫn nhanh như cũ | Bộ điều khiển đang quy định vận tốc, mass không nằm trong phép tính | Nếu đó là ý đồ thì ghi rõ; nếu cần đáp ứng lực thì dùng hợp đồng phù hợp, không thêm mass trang trí |
| Nhấn đẩy một lần nhưng vận tốc tăng liên tục | Xung lượng bị phát lại như mức đang giữ | Tách edge/sự kiện và tiêu thụ một lần tại bước mô phỏng |
| Dùng lực nhưng xe dừng tức thì khi thả | Controller đang ghi `velocity = 0`, xóa quán tính | Chọn dừng tức thì có chủ đích hoặc thiết kế lực hãm; không vừa đòi trôi vừa xóa v |
| Nhân Force với delta trước khi gửi engine | Nhầm API nhận lực với lõi cần tự tích phân | Kiểm tra chế độ, đơn vị, thời điểm engine áp dụng và chỉ nhân thời gian ở lớp chịu trách nhiệm |
| Hoạt ảnh mượt nhưng kết quả contact giật | Trình bày và mô phỏng tranh quyền transform hoặc khác snapshot | Renderer đọc trạng thái; nội suy không ghi ngược vào body có thẩm quyền |
| Một bước qua sát tường cho báo cáo vận tốc lạ | Đang dùng độ dời trung bình thay cho vận tốc cuối hoặc ngược lại | Ghi cả desired/actual displacement/post-step velocity khi chẩn đoán |

Không phải mọi khác biệt đều là lỗi. Một nhân vật arcade dừng ngay là một lựa chọn thiết kế hợp lệ; một thùng còn trôi cũng hợp lệ. Lỗi là triển khai và nghiệm thu theo hai hợp đồng mâu thuẫn mà nhóm không biết.

## Bài thực hành

Các bài độc lập. Không lấy trạng thái kết thúc của bài trước làm trạng thái đầu bài sau. Dùng đơn vị và tích phân của bản mẫu nếu bài nói tới `Cart`.

### Bài 1. Cùng trục nhưng khác quyền điều khiển

Tạo hai xe bắt đầu `x = 1 m`, `h = 0,1 s`, không cản và không gần biên:

- K: động học, tốc độ 3 m/s.
- D: động, khối lượng 2 kg, lực kéo 6 N.

Chạy ba bước với `axis = 1`, sau đó một bước với `axis = 0`. Nộp bảng `tick`, `x`, `v` sau mỗi bước của hai xe. Giải thích vì sao bước thả không có cùng kết quả.

### Bài 2. Chạm tường không có nghĩa mọi loại vận tốc bằng nhau

Xe động 2 kg ở `x = 4,70 m`, vận tốc 0. Ray, bán kính và bước giữ mặc định. Ở bước 1, không lực kéo và nhận xung lượng `J1 = 4 N·s`. Ở bước 2, không lực kéo, gửi lại cùng ID `J1` và cùng giá trị. Ở bước 3, không lực kéo, nhận `J2 = −2 N·s`.

Nộp bảng `impulseApplied`, vị trí cuối, vận tốc cuối, vận tốc trung bình theo độ dời và contact cho ba bước. Nêu vì sao không được dùng giá trị `measuredVelocity` của bước 1 thay cho vận tốc trạng thái sau va chạm.

### Bài 3. Chọn mô hình và kế hoạch thử nhỏ

Nhóm đang làm game giao hàng có:

1. Nhân vật cần đổi hướng nhanh, dừng đúng vạch và nhảy theo khoảng cách thiết kế.
2. Thùng rỗng và thùng đầy cần bị đẩy khác nhau khi nhận cùng một lực.
3. Một cửa tự chạy theo lịch, không muốn bị thùng làm chậm.

Nộp một bảng chọn quyền điều khiển cho ba đối tượng, ít nhất một bất biến cho mỗi đối tượng và ba ca thử cho tương tác nhân vật–thùng–cửa. Không chỉ điền tên một component. Chỉ rõ hành vi nào phải kiểm chứng bằng engine thật mà mô hình một trục không đủ chứng cứ.

### Bài 4. Rà soát một phiên có cản, tạm dừng và lệnh lặp

Tạo riêng một xe bằng cấu hình `{ mode: 'dynamic', x: 4.4, h: 0.1, left: 0, right: 5, radius: 0.25, mass: 2, drive: 4, drag: 2 }`; vận tốc đầu bằng 0. Tọa độ và bán kính tính bằng m; `h` bằng s; `mass` bằng kg; `drive` bằng N; `drag` bằng kg/s. Không mang trạng thái từ bài khác vào. Thực hiện đúng thứ tự:

1. Gọi `step({ axis: 1, kick: { id: 'A', j: 2 } })`.
2. Gọi `setPaused(true)`, rồi thử `step({ axis: 1, kick: { id: 'B', j: 2 } })`.
3. Gọi `setPaused(false)`, rồi `step({ axis: 0, kick: { id: 'B', j: 2 } })`.
4. Gọi `step({ axis: 0, kick: { id: 'B', j: 20 } })`: ID cũ nhưng độ lớn bị thay đổi.
5. Gọi `step({ axis: -1, kick: { id: 'C', j: -2 } })`.
6. Gọi `close()`, rồi thử `step({ axis: 1, kick: { id: 'D', j: 2 } })`.

Nộp bảng cho sáu lần gọi `step`: `applied`, `tick`, `phase`, `x`, `v`, `force`, `impulseApplied`, `measuredVelocity` và `contact`. Ghi dấu “không trả về” cho trường vắng mặt thay vì tự bịa giá trị 0. Viết ít nhất bốn assertion kiểm chứng các nhánh: B chưa bị tiêu thụ khi tạm dừng; B không được áp lại dù đổi `j`; va biên không giữ vận tốc hướng ra ngoài miền; đóng xe không làm phát sinh tick. Giải thích thứ tự áp xung lượng, lấy mẫu lực cản và chốt va chạm ảnh hưởng kết quả thế nào.

<details>
<summary>Đáp án gợi ý bốn bài thực hành</summary>

**Bài 1.** K chọn v trực tiếp; D tăng v 0,3 m/s mỗi bước đang kéo.

| Tick | K: x, m | K: v, m/s | D: x, m | D: v, m/s |
| --- | ---: | ---: | ---: | ---: |
| 0 | 1,00 | 0,0 | 1,00 | 0,0 |
| 1 | 1,30 | 3,0 | 1,03 | 0,3 |
| 2 | 1,60 | 3,0 | 1,09 | 0,6 |
| 3 | 1,90 | 3,0 | 1,18 | 0,9 |
| 4, thả | 1,90 | 0,0 | 1,27 | 0,9 |

D không còn lực kéo nhưng cũng không có cản, nên tiếp tục đi. Nếu cần hãm, phải thêm lực hoặc luật hãm có chủ đích. K dừng ngay vì đó chính là hợp đồng của bộ điều khiển này, không phải đặc điểm bắt buộc của mọi character controller.

**Bài 2.** Tâm biên phải là 4,75 m. `J1 / m = 2 m/s`, vị trí đề nghị đầu tiên 4,90 m nhưng bị chặn.

| Bước | Nhận xung mới | x cuối, m | v cuối, m/s | Δx/h, m/s | Contact |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | Có | 4,75 | 0 | 0,5 | right |
| 2 | Không | 4,75 | 0 | 0 | null |
| 3 | Có | 4,65 | −1 | −1 | null |

Ở bước 2, bộ chặn không tạo contact mới khi vận tốc bằng 0; nó không có nghĩa hình học bỗng không còn chạm. Trường `contact` của mẫu mô tả lần hiệu chỉnh chuyển động trong bước, không phải trạng thái tiếp xúc bền. Dùng 0,5 m/s làm vận tốc kế tiếp sẽ vô tình khôi phục chuyển động hướng vào tường sau khi luật đã triệt tiêu nó.

**Bài 3.** Một cấu hình hợp lý:

| Đối tượng | Quyền chuyển động | Bất biến cần bảo vệ |
| --- | --- | --- |
| Nhân vật | Controller quy định ý định/vận tốc, đường di chuyển có kiểm tra môi trường | Không có hai đường cùng ghi vị trí; dừng/chuyển hướng theo hợp đồng và không xuyên vùng cấm |
| Thùng | Dynamic body, solver chốt từ lực/tiếp xúc | Cùng lực và thời gian, khối lượng tác động đúng cách; không tăng năng lượng vô cớ do controller dịch thẳng |
| Cửa | Bộ điều khiển hành trình, dùng loại body/cơ chế chuyển động phù hợp engine | Mốc vị trí theo lịch có chính sách khi bị cản; không để lực thùng âm thầm thay lịch ngoài ý đồ |

Ba ca thử: nhân vật đẩy hai thùng ở vùng thoáng; nhân vật đẩy thùng vào tường; cửa đóng khi thùng nằm trong đường đi. Ca cuối phải có quy tắc an toàn gameplay như dừng/đảo cửa/không cho đóng, hoặc xử lý được đặc tả khác. Việc cửa không bị làm chậm không tự cho phép nó ép mọi vật xuyên qua nhau. Tiếp xúc nhiều vật, ma sát, chuyển động quay, trượt và hành vi body cụ thể cần thử trong engine đã chọn. Mô hình ray chỉ cho chứng cứ về luật một chiều tự viết.

**Bài 4.** Mỗi tick hợp lệ áp xung mới trước, tính `force = axis × 4 − 2 × afterKick`, cập nhật vận tốc bằng `force / 2 × 0,1`, rồi mới chặn vị trí ở biên tâm 4,75 m. Dấu “—” dưới đây nghĩa là trường không được trả về trong nhánh không chạy bước; nó không phải giá trị 0 hay `null`.

| Lần gọi step | applied | tick | phase | x, m | v, m/s | force, N | impulseApplied | measuredVelocity, m/s | contact |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- | ---: | --- |
| 1: A, kéo phải | true | 1 | running | 4,510 | 1,10 | 2,00 | true | 1,10 | null |
| 2: B, đang pause | false | 1 | paused | 4,510 | 1,10 | — | — | — | — |
| 3: B, đã resume | true | 2 | running | 4,699 | 1,89 | −4,20 | true | 1,89 | null |
| 4: B lặp, j đổi | true | 3 | running | 4,750 | 0,00 | −3,78 | false | 0,51 | right |
| 5: C, kéo trái | true | 4 | running | 4,640 | −1,10 | −2,00 | true | −1,10 | null |
| 6: D, đã close | false | 4 | closed | 4,640 | −1,10 | — | — | — | — |

Ở lần 3, `afterKick = 1,1 + 2/2 = 2,1`; lực cản được tính trên 2,1 chứ không phải 1,1. Ở lần 4, ID B đã được ghi nhận nên 20 N·s không gây thêm xung; vận tốc đề nghị là `1,89 − 3,78/2 × 0,1 = 1,701 m/s`. Tọa độ đề nghị 4,8691 m vượt biên nên trạng thái cuối có `v = 0`, còn độ dời trong bước vẫn là 0,051 m. Lần 5 đi ngược được ngay vì không còn vận tốc hướng ra ngoài miền. Tạm dừng không tự xếp hàng lệnh B: chính người gọi đã gửi lại nó sau resume; khi đóng, trạng thái cuối được giữ nguyên.

Các assertion tối thiểu, với `r1` đến `r6` là kết quả tương ứng và `near` là hàm so sai số trong bản mẫu:

```javascript
assert.equal(r2.state.tick, 1);
assert.equal(r3.impulseApplied, true); // B chưa bị tiêu thụ bởi r2.
assert.equal(r4.impulseApplied, false); // ID, không phải j, quyết định trùng.
assert.equal(r4.contact, 'right');
near(r4.state.x, 4.75);
near(r4.state.v, 0);
assert.equal(r6.applied, false);
assert.equal(r6.reason, 'closed');
assert.equal(r6.state.tick, 4);
```

Đây là assertion bổ sung cho một phiên mới của `Cart`, không phải một chương trình độc lập thay thế sản phẩm mẫu. Khi đối chiếu số thập phân phải dùng sai số nhỏ, không yêu cầu so bằng tuyệt đối số thực nhị phân.

</details>

## Câu hỏi tự kiểm tra

1. Một nhân vật tự cập nhật vận tốc rơi do trọng lực có nhất thiết là dynamic rigid body không?
2. Vì sao dừng lực kéo không có nghĩa vật thể động phải đứng yên ngay?
3. Nếu cùng khối lượng và cùng `J`, vì sao không nhân xung lượng thêm `h`?
4. Khi đang giữ phải mà vật vẫn đi trái, dữ kiện đó có đủ chứng minh input bị lỗi không?
5. Một bước ở sát tường trả `contact: null` có chứng minh hai hình đã tách nhau không?
6. Vì sao nội suy hình ảnh không được ghi vị trí trở lại body có thẩm quyền?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Không. Controller có thể tự tích phân một luật rơi rồi yêu cầu di chuyển có kiểm tra va chạm. Cần nhìn ai chốt vị trí và ai xử lý tương tác lực, không chỉ nhìn tên biến.
2. Vận tốc là trạng thái đang có; hết lực kéo chỉ loại một thành phần gia tốc. Cản, ma sát, lực hãm hoặc ràng buộc khác mới quyết định nó giảm thế nào.
3. Xung lượng đã mang đơn vị lực nhân thời gian. `J/m` có đơn vị m/s; nhân thêm giây sẽ sai đại lượng và thay đáp ứng theo bước không đúng hợp đồng.
4. Chưa. Nó có thể đang có vận tốc trái và lực phải mới chỉ đang hãm. Phải xem mode, lực, khối lượng, v trước/sau và tiếp xúc; input có thể hoàn toàn đúng.
5. Không. `contact` trong mẫu chỉ báo hiệu bước vừa bị hiệu chỉnh ở biên. Xe đứng yên tại biên có thể vẫn chạm về hình học mà không phát sinh hiệu chỉnh mới; engine thật còn có hợp đồng sự kiện tiếp xúc riêng cần tra cứu.
6. Nội suy tạo vị trí để trình bày giữa hai snapshot, không phải kết quả vật lý mới. Ghi ngược nó sẽ tạo nguồn ghi thứ hai, có thể kéo body về trạng thái cũ và làm sai va chạm hoặc phản hồi của bước tiếp theo.

</details>

## Checklist nghiệm thu

- [ ] Chỉ ra đúng một đường có quyền chốt vị trí và vận tốc cho từng mode; renderer không ghi ngược trạng thái.
- [ ] Gắn đơn vị rõ cho tốc độ, độ dời, lực, xung lượng, khối lượng và bước thời gian tại ranh giới API.
- [ ] Kiểm chứng lực được tích phân thời gian đúng một lần theo chế độ API; xung lượng được đổi thành vận tốc bằng `J/m`.
- [ ] Chạy ca cùng lực với hai khối lượng và đối chiếu bảng số, không suy từ cảm giác nhìn ảnh.
- [ ] Kiểm tra biên theo tâm cộng/trừ bán kính, gồm đúng tại biên, vượt biên và đổi hướng ra khỏi tường.
- [ ] Ghi riêng vận tốc yêu cầu, vận tốc cuối và vận tốc đo từ độ dời; không dùng thay nhau sau va chạm.
- [ ] Thử lặp cùng ID xung lượng, kể cả khi `j` bị đổi, và xác nhận chỉ lần hợp lệ đầu tiên được áp dụng.
- [ ] Xác nhận lệnh trong lúc pause không tiến tick, không tiêu thụ ID và không tự được xếp hàng; lệnh sau close giữ snapshot cuối.
- [ ] Thử đầu vào sai và phép tính không hữu hạn; xác nhận trạng thái cùng tập ID không bị commit dở dang.
- [ ] Kiểm tra miền `drag × h / mass ≤ 1` của mẫu và không suy miền này thành quy luật damping chung của engine.
- [ ] Nêu rõ phần chưa được mô hình ray chứng minh và chạy ca tiếp xúc nhiều vật, nền/dốc hoặc quay bằng engine nếu dự án cần.

## Ghi nhớ

Điều cần giữ lại là **quyền sở hữu chuyển động, ý nghĩa đại lượng và ranh giới chứng cứ**. Chọn mô hình để nguyên mẫu kiểm chứng đúng trải nghiệm mong muốn; dùng dấu vết số để giải thích vì sao nó di chuyển như vậy; chỉ kết luận về tiếp xúc engine sau khi đã thử đúng đường thực thi của engine.

## Tài liệu tham khảo

- [Godot Engine — Physics introduction](https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html): đối chiếu các nhóm collision object và phân biệt phát hiện với phản hồi; đọc đúng phiên bản dự án vì nhánh `stable` có thể thay đổi. Mô hình ray và tham số trong bài là thiết kế riêng.
- [Godot Engine — CharacterBody2D](https://docs.godotengine.org/en/stable/classes/class_characterbody2d.html): tra hợp đồng body do script điều khiển, vận tốc và các phương thức di chuyển trước khi ánh xạ controller vào Godot.
- [Unity 6.0 — Rigidbody.AddForce](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/rigidbody/addforce): đối chiếu đơn vị và phụ thuộc khối lượng/thời gian của từng `ForceMode`; không coi mã tự tích phân trong bài là cách gọi API Unity.
- [Box2D — Simulation](https://box2d.org/documentation/md_simulation.html): tra body type, bước mô phỏng, lực/xung lượng và cảnh báo teleport để tránh suy hợp đồng giữa các engine từ cùng một nhãn. Cần chốt phiên bản Box2D khi triển khai thật.
