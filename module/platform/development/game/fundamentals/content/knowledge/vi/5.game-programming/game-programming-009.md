# Viết mã có thể kiểm tra, tái sử dụng và điều chỉnh khi chơi thử

> **Trọng tâm bài học:** đặt luật, cấu hình và lớp giao tiếp vào các ranh giới giúp gọi lại, kiểm chứng và thay đổi có căn cứ. **Nguyên tắc cốt lõi:** bảo vệ hợp đồng bằng dữ kiện trước/sau và giữ dấu vết của từng cấu hình; test xanh xác nhận điều được kiểm tra, không tự chứng minh trải nghiệm chơi đã tốt.

## Mục tiêu học tập

- Phân biệt khả năng kiểm tra luật, khả năng tái sử dụng mã và khả năng điều chỉnh tham số khi chơi thử.
- Tách phép chuyển trạng thái khỏi đầu vào thiết bị, trình bày và các tác dụng phụ.
- Thiết kế cấu hình có đơn vị, miền giá trị và thời điểm áp dụng rõ ràng.
- Viết kiểm tra theo ví dụ, bất biến và dấu vết hành động cho một lõi gameplay nhỏ.
- Ghi đủ phiên bản và điều kiện thử để so sánh hai cấu hình mà không thay kết luận thiết kế bằng kết quả kiểm thử.

Một nguyên mẫu game thường thay đổi nhanh: tăng thời gian phản hồi, giảm chi phí hành động, chuyển điều khiển từ bàn phím sang tay cầm hoặc thử một cách thưởng khác. Nếu mỗi thay đổi đều yêu cầu sửa nhiều callback và chơi lại toàn bộ màn bằng tay, nhóm sẽ tốn công xác nhận những điều đã biết thay vì học thêm về trải nghiệm.

Mục tiêu không phải dựng một framework cho mọi trò chơi. Mục tiêu là giữ các quyết định quan trọng ở nơi có thể gọi trực tiếp, kiểm tra bằng dữ kiện cụ thể và thay đổi có dấu vết. Bài học dùng một lõi luật JavaScript chạy bằng Node.js để minh họa; nguyên tắc tương tự có thể áp dụng khi xây nguyên mẫu trong engine 2D hoặc 3D.

## 1. Ba phẩm chất liên quan nhưng không thay thế nhau

| Phẩm chất | Câu hỏi cần trả lời | Bằng chứng ban đầu | Điều chưa chứng minh |
| --- | --- | --- | --- |
| Có thể kiểm tra | Có gọi được luật với trạng thái và hành động đã biết, rồi quan sát kết quả không? | Kiểm tra bước đi tốn đúng năng lượng, giao hàng ở lượt cuối vẫn thắng | Người chơi thấy thao tác dễ hiểu hoặc hấp dẫn |
| Có thể tái sử dụng | Có dùng cùng hợp đồng cho hai nơi thực sự có cùng ý nghĩa không? | Bàn phím, tay cầm và bot đều gửi cùng dạng lệnh `move` | Một lớp tổng quát sẽ phù hợp mọi thể loại game |
| Có thể điều chỉnh | Có đổi đúng một quyết định thiết kế mà biết phạm vi ảnh hưởng không? | Cấu hình thay `restGain`, có mã bản cân bằng và kiểm tra hồi quy | Tham số mới cân bằng hơn chỉ vì chương trình vẫn chạy |

Một hàm có thể được gọi trong test nhưng vẫn khó tái sử dụng nếu nó âm thầm đọc tên node của đúng một scene. Ngược lại, một hàm dùng ở nhiều scene có thể khó kiểm tra nếu kết quả phụ thuộc thời gian máy hoặc nguồn ngẫu nhiên không kiểm soát. Đưa mọi con số vào Inspector cũng chưa tạo ra khả năng điều chỉnh tốt: người thử vẫn cần biết đơn vị, giới hạn, quan hệ giữa các trường và lúc thay đổi có hiệu lực.

### 1.1. Tái sử dụng ý nghĩa, không chỉ tái sử dụng hình dạng

Hai đoạn mã đều trừ một số không có nghĩa chúng là cùng một luật. Trừ pin khi đi, trừ điểm khi phạm lỗi và tiêu một vé để vào màn có thể khác về điều kiện, quyền hoàn tác và dấu vết. Có thể dùng chung một phép toán nhỏ, nhưng không nên giấu ba hợp đồng nghiệp vụ dưới tên chung như `processValue`.

Một dấu hiệu hợp lý để tách dùng chung là: hai nơi có cùng điều kiện đầu vào, cùng hệ quả quan sát được và sẽ cần thay đổi cùng nhau khi quy tắc ấy đổi. Nếu chỉ có một nơi dùng và chưa có nhu cầu thứ hai, giữ hàm nhỏ, tên rõ và ranh giới ổn định thường có ích hơn dựng hệ thống plugin.

### 1.2. Kiểm thử đúng luật khác với đánh giá thiết kế

Kiểm tra “nghỉ tăng 2 năng lượng, không vượt trần” bảo vệ một hợp đồng. Việc người chơi có thấy nghỉ là lựa chọn thú vị hay chỉ là thao tác bắt buộc lặp lại phải được quan sát trong chơi thử. Nếu nhóm đổi nghỉ từ 2 lên 3, test bám hợp đồng cũ có thể cần đổi có chủ đích; test về trần năng lượng hoặc không thay đổi trạng thái sau kết thúc vẫn phải giữ.

Đừng xóa test thất bại chỉ để có kết quả xanh. Trước tiên phân loại:

1. Mã mới vi phạm luật đã thống nhất.
2. Luật đã được đổi có chủ đích, nhưng dữ kiện kỳ vọng chưa cập nhật.
3. Test khóa một chi tiết triển khai không còn quan trọng.
4. Cấu hình đang làm lộ một giả định chưa được đặc tả.

Quyết định sửa mã, sửa test hay làm rõ luật phụ thuộc loại lỗi, không phụ thuộc mong muốn chốt nhanh bản dựng.

## 2. Tách lõi luật khỏi lớp tiếp xúc với môi trường

Một ranh giới hữu ích cho nguyên mẫu là:

```text
trạng thái trước + lệnh đã chuẩn hóa + cấu hình của phiên
                       ↓
              trạng thái sau + sự kiện kết quả
```

Lõi luật không cần biết phím A, node `Player`, loa, tệp lưu hoặc nhãn giao diện nằm ở đâu. Lớp bên ngoài nhận thao tác, chuyển thành ý định, gọi lõi và trình bày sự kiện đã được xác nhận. Đây là một cách tổ chức, không phải yêu cầu mọi game phải dùng lập trình hàm hoặc sao chép toàn bộ thế giới mỗi frame.

```mermaid
flowchart LR
    I["Phím, tay cầm hoặc bot"] --> A["Adapter chuẩn hóa lệnh"]
    A --> C["Lõi chuyển trạng thái"]
    R["Cấu hình đã chốt cho phiên"] --> C
    S["Trạng thái hiện tại"] --> C
    C --> N["Trạng thái mới"]
    C --> E["Sự kiện kết quả"]
    E --> V["Hình ảnh và giao diện"]
    E --> O["Âm thanh và dấu vết thử"]
    T["Bộ kiểm tra không cần scene"] --> C
    N --> S
```

### 2.1. Lệnh là yêu cầu, sự kiện là kết quả

`{ type: "deliver" }` nghĩa là người chơi muốn giao hàng. Nó không khẳng định có hàng, đang ở đúng trạm hoặc ván còn nhận hành động. Chỉ sau khi luật chấp nhận mới có sự kiện `Delivered`. Âm thanh chúc mừng đọc sự kiện đó, không tự tăng điểm khi phát xong.

Lệnh bị từ chối cũng có thể tạo phản hồi có ích: “Chưa ở trạm” hoặc “Không đủ năng lượng”. Trong bài này, từ chối không tiêu lượt và không đổi trạng thái. Đó là quyết định thiết kế phải được công bố; game khác có thể quy định một hành động thất bại vẫn tiêu thời gian.

### 2.2. Quyền sở hữu thay đổi cần rõ hơn tên class

Lõi là nơi quyết định năng lượng và kết quả ván. Giao diện có thể giữ trạng thái thuần trình bày như mục đang được chọn, nhưng không có một bản `score` riêng được tự tăng để “hiển thị trước”. Nếu cần dự đoán, phải có mô hình riêng và cách đối chiếu với nguồn xác nhận; đừng để tối ưu cảm giác trở thành hai nguồn luật.

Trong ví dụ nhỏ, tạo object trạng thái mới giúp thấy rõ trước/sau và phát hiện sửa nhầm tham chiếu. Với game nhiều đối tượng cập nhật liên tục, có thể dùng cập nhật tại chỗ với quyền ghi rõ, snapshot có chọn lọc hoặc vùng dữ liệu riêng. Chi phí cấp phát và cách tối ưu phải được đo trên mục tiêu thực tế, không suy ra từ việc mẫu dùng `Object.freeze`.

### 2.3. Đưa yếu tố thay đổi từ bên ngoài vào qua hợp đồng

| Phụ thuộc | Cách làm khó kiểm tra | Hợp đồng có thể kiểm tra |
| --- | --- | --- |
| Thời gian | Gọi đồng hồ hệ thống sâu trong luật hồi chiêu | Truyền `dt` hoặc tick hợp lệ, quy định pause và giới hạn bước |
| Ngẫu nhiên | Gọi `Math.random()` trong nhiều callback | Một nguồn được cấp rõ; lưu seed hoặc kết quả lấy mẫu và thứ tự dùng |
| Tải nội dung | Trộn nhận callback với tăng tiến độ | Callback gửi lệnh mang token của phiên hiện tại; luật kiểm tra token |
| Trình bày | Đợi hoạt ảnh xong mới trao phần thưởng | Luật ghi kết quả trước; trình bày đọc sự kiện, có chính sách khi bị hủy |
| Cấu hình | Đọc biến global có thể bị đổi giữa lượt | Chốt bản cấu hình vào đầu phiên hoặc dùng lệnh đổi cấu hình có chính sách riêng |

Ví dụ trong bài không có đồng hồ hay ngẫu nhiên, nên tính lặp lại không cần giả lập các phụ thuộc đó. Không thêm interface chỉ để đủ mô hình kiến trúc. Chỉ tạo điểm thay thế khi có nguồn biến thiên hoặc môi trường thật cần được kiểm soát.

## 3. Biến tham số thành một hợp đồng điều chỉnh

### 3.1. Tên, đơn vị và miền giá trị phải đi cùng nhau

`speed: 5` chưa đủ nếu không biết đơn vị thế giới mỗi giây, ô mỗi lượt hay phần trăm tốc độ cơ sở. Tương tự, `restGain` là năng lượng nhận mỗi hành động nghỉ được chấp nhận, không phải tốc độ hồi theo giây.

Một bản cấu hình nhỏ cần trả lời:

- Trường nào là số nguyên, trường nào cho phép phần thập phân?
- Giá trị 0 có ý nghĩa gì? Là tắt tính năng hay là dữ liệu không hợp lệ?
- Có quan hệ bắt buộc giữa các trường, như năng lượng khởi đầu không vượt trần không?
- Nếu dữ liệu sai, từ chối tạo phiên hay thay bằng mặc định? Thay ngầm có làm phép thử sai ý định không?
- Phiên đang chơi giữ thông số cũ hay nhận thay đổi ngay?

Không nên cho phép một thông số chỉ vì bộ nạp đọc được nó. Với luật dùng số nguyên, nhận `1.5` rồi làm tròn ở nơi khác khiến bộ kiểm tra và gameplay khó thống nhất. Ngược lại, một giới hạn kỹ thuật không được giả làm kết luận thiết kế. Bộ nạp có thể chấp nhận cấu hình không thể thắng; kiểm tra khả năng đạt mục tiêu là bước khác.

### 3.2. Tách dữ liệu dùng chung khỏi trạng thái của từng phiên

Cấu hình `maxEnergy: 6` mô tả trần. Trạng thái `energy: 2` mô tả ván hiện tại. Không ghi năng lượng còn lại vào asset cấu hình dùng chung, vì hai nhân vật hoặc hai phiên có thể vô tình ảnh hưởng nhau.

Trong engine, asset tài nguyên có thể được nhiều đối tượng cùng tham chiếu. Tài liệu Godot về Resources mô tả vai trò dữ liệu và hành vi dùng chung khi nạp; khi dùng cho cân bằng cần quyết định bản nào chỉ đọc và bản nào là dữ liệu riêng của phiên. [Godot — Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html)

### 3.3. Chốt cấu hình theo phiên để so sánh có nghĩa

Một lựa chọn đơn giản cho nguyên mẫu là: phiên mới lấy bản sao cấu hình đã kiểm tra; phiên đang chơi không thay đổi khi người thiết kế sửa bản nguồn. Mỗi lần đổi thông số tạo mã cân bằng mới, chẳng hạn `base-01` và `rest-01`.

Mã phiên bản không tự chứng minh hai cấu hình giống nhau. Nếu vô tình tái dùng một mã cho hai bộ giá trị, dấu vết phải vẫn có đủ cấu hình thực. Ví dụ dưới dùng một khóa tạo từ toàn bộ cấu hình phẳng để tránh đưa nhầm trạng thái giữa hai lõi. Khóa này không phải chữ ký bảo mật hay cơ chế chống gian lận.

Đổi cấu hình giữa ván có thể là tính năng hợp lệ, nhưng phải đặc tả như một chuyển đổi: áp dụng lúc nào, xử lý năng lượng đang cao hơn trần mới ra sao, có ghi lại không và kiểm tra cũ còn dùng được không. Không nên cho một callback đọc ngay tài nguyên chỉnh sửa được chỉ vì cách đó tiện trong buổi thử.

## 4. Viết kiểm tra theo hành vi cần bảo vệ

### 4.1. Bắt đầu từ một bảng dữ kiện nhỏ

| Nhóm | Dữ kiện | Kết quả cần quan sát |
| --- | --- | --- |
| Đường bình thường | Có hàng, đủ pin, đến đúng trạm | Giao đúng một lần, nhận đúng thưởng |
| Biên không gian | Đang ở ô 0, yêu cầu đi trái | Không đổi vị trí, pin hoặc lượt |
| Biên tài nguyên | Pin nhỏ hơn chi phí bước | Từ chối trước khi cập nhật |
| Biên kết thúc | Giao đúng ở lượt cho phép cuối | Thắng theo ưu tiên đã công bố |
| Sau kết thúc | Gửi lệnh giao lại | Không cộng thưởng lần nữa |
| Cấu hình | Đổi bản nguồn sau khi tạo game | Phiên đã tạo vẫn dùng thông số đã chốt |
| Cách ly phiên | Chơi game A rồi tạo B | B bắt đầu từ trạng thái riêng |
| Dấu vết | Cùng cấu hình và cùng chuỗi lệnh | Cùng trạng thái và sự kiện theo cùng thứ tự |

Test nên chỉ ra hợp đồng bằng tên và dữ kiện. Tên “test 4” không giúp biết lỗi nằm ở luật hay môi trường. So sánh cả các trường có ý nghĩa, không chỉ kiểm tra hàm không ném lỗi.

### 4.2. Kết hợp ví dụ cụ thể và bất biến

Một ví dụ thắng cho thấy một đường đi hoạt động. Nó không bao phủ mọi chuỗi. Các bất biến có thể kiểm tra sau nhiều hành động:

- Vị trí luôn nằm trong đoạn đường.
- Năng lượng là số nguyên và nằm từ 0 tới trần.
- Lượt không vượt ngân sách.
- Điểm bằng 0 trước khi thắng và chỉ có đúng một phần thưởng khi thắng.
- Ván kết thúc không quay lại đang chơi do lệnh thường.
- Đầu vào bị từ chối không làm thay đổi trạng thái.

Nếu viết bộ duyệt trạng thái cho một mô hình hữu hạn, phải ghi phạm vi: nó chỉ duyệt bộ lệnh, miền cấu hình và mức mô hình được đưa vào. Không nên gọi đó là bằng chứng toàn bộ game không lỗi; adapter, nội dung, hiển thị và tương tác thật vẫn có đường riêng cần thử.

### 4.3. Giữ kiểm tra đủ gần hành vi nhưng không khóa mọi chi tiết

Kiểm tra `turn` tăng một sau hành động hợp lệ bảo vệ luật. Kiểm tra biến nội bộ tên `next` hay thứ tự gọi một hàm phụ có thể khóa cách tổ chức mà người chơi không thấy. Khi refactor giữ hành vi, test hợp đồng nên vẫn xanh.

Có lúc thứ tự quan trọng: `Delivered` phải xuất hiện trước `Finished` để lớp ngoài biết nguyên nhân kết thúc, nếu API đã công bố như vậy. Khi đó thứ tự sự kiện là hợp đồng chứ không còn là chi tiết tùy ý. Ghi rõ lựa chọn này thay vì vừa kiểm tra thứ tự vừa gọi nó “không quan trọng”.

Node cung cấp assertion và test runner riêng. Mẫu dưới chỉ dùng `node:assert/strict` để giữ một tệp tự chạy; khi bộ test lớn hơn, có thể chuyển từng tình huống sang `node:test` mà không thay lõi luật. [Node.js — Assert](https://nodejs.org/api/assert.html), [Node.js — Test runner](https://nodejs.org/api/test.html)

## 5. Ví dụ hoàn chỉnh: lõi điều chỉnh được của “Hạt về trạm”

### 5.1. Luật và phạm vi nguyên mẫu

Đây là trò chơi một người theo lượt, không phải mô phỏng vật lý liên tục:

- Đường gồm các ô nguyên từ 0 tới 6; bắt đầu ở 0, gói hạt ở 3, trạm nhận ở 6.
- Người chơi có 5 năng lượng, trần 6. Đi một ô tốn 1; nhặt gói tốn 1.
- Nghỉ nhận tối đa 2 năng lượng, không vượt trần. Nghỉ lúc đã đầy bị từ chối.
- Lệnh hợp lệ `move`, `pick`, `rest` và `deliver` đều tiêu một lượt; lệnh bị từ chối không tiêu lượt.
- Chỉ có thể nhặt gói trên mặt đất khi đứng đúng ô. Chỉ giao khi đang mang gói và đứng ở trạm.
- Có tối đa 10 lượt. Giao thành công được 10 điểm và thắng. Nếu hành động hợp lệ cuối cùng chưa giao, ván thua.
- **Ưu tiên kiểm tra giao thành công trước hết lượt.** Giao đúng ở lượt 10 vẫn thắng.
- Sau thắng hoặc thua, mọi lệnh thông thường bị từ chối; chơi lại tạo trạng thái mới.

Năng lượng 0 không tự làm thua vì vẫn có thể nghỉ nếu còn lượt. Gói chỉ có một vòng đời `ground → carried → delivered`; không có lệnh bỏ gói. Những giới hạn này giúp mẫu đủ nhỏ để kiểm tra, không phải khẳng định đó là luật tốt nhất cho game giao hàng.

### 5.2. Mã tự chứa và cách chạy

Lưu toàn bộ khối mã thành `hat-ve-tram.cjs`, chạy `node hat-ve-tram.cjs` với Node.js 22 trở lên. Không cần gói ngoài. Mã chạy một hành trình, so sánh hai cấu hình và thực hiện kiểm tra; nó chưa có renderer, ánh xạ phím hay buổi chơi thử với người thật.

```javascript
// hat-ve-tram.cjs
'use strict';
const assert = require('node:assert/strict');

const RULE_FIELDS = [
  'schemaVersion', 'balanceId', 'roadEnd', 'parcelAt',
  'startEnergy', 'maxEnergy', 'moveCost', 'pickCost',
  'restGain', 'maxTurns', 'reward'
];
const STATE_FIELDS = [
  'rulesKey', 'x', 'energy', 'turn', 'parcel', 'phase', 'score'
];

function exactRecord(value, fields) {
  if (value === null || typeof value !== 'object' ||
      Array.isArray(value)) return false;
  const proto = Object.getPrototypeOf(value);
  if (proto !== Object.prototype && proto !== null) return false;
  const keys = Reflect.ownKeys(value);
  return keys.length === fields.length &&
    fields.every(key => Object.hasOwn(value, key));
}

function makeRules(raw) {
  if (!exactRecord(raw, RULE_FIELDS)) {
    throw new TypeError('RULE_FIELDS');
  }
  if (raw.schemaVersion !== 1 ||
      typeof raw.balanceId !== 'string' ||
      !/^[a-z][a-z0-9-]{0,39}$/.test(raw.balanceId)) {
    throw new TypeError('RULE_VERSION');
  }
  for (const key of RULE_FIELDS) {
    if (key !== 'balanceId' && !Number.isSafeInteger(raw[key])) {
      throw new TypeError('RULE_INTEGER:' + key);
    }
  }
  if (raw.roadEnd < 1 || raw.roadEnd > 30 ||
      raw.parcelAt < 0 || raw.parcelAt > raw.roadEnd ||
      raw.maxEnergy < 1 || raw.maxEnergy > 100 ||
      raw.startEnergy < 0 || raw.startEnergy > raw.maxEnergy ||
      raw.moveCost < 1 || raw.moveCost > raw.maxEnergy ||
      raw.pickCost < 1 || raw.pickCost > raw.maxEnergy ||
      raw.restGain < 1 || raw.restGain > 100 ||
      raw.maxTurns < 1 || raw.maxTurns > 100 ||
      raw.reward < 0 || raw.reward > 1000000) {
    throw new RangeError('RULE_RANGE');
  }
  // Tất cả trường là scalar; đây là bản sao phẳng đã kiểm tra.
  return Object.freeze(Object.fromEntries(
    RULE_FIELDS.map(key => [key, raw[key]])
  ));
}

function createGame(rawRules) {
  const rules = makeRules(rawRules);
  const rulesKey = JSON.stringify(rules);

  function checkState(s) {
    if (!exactRecord(s, STATE_FIELDS) || s.rulesKey !== rulesKey) {
      throw new TypeError('STATE_SCHEMA_OR_RULES');
    }
    for (const key of ['x', 'energy', 'turn', 'score']) {
      if (!Number.isSafeInteger(s[key])) {
        throw new TypeError('STATE_INTEGER:' + key);
      }
    }
    if (s.x < 0 || s.x > rules.roadEnd ||
        s.energy < 0 || s.energy > rules.maxEnergy ||
        s.turn < 0 || s.turn > rules.maxTurns ||
        !['ground', 'carried', 'delivered'].includes(s.parcel) ||
        !['playing', 'won', 'lost'].includes(s.phase)) {
      throw new RangeError('STATE_RANGE');
    }
    const won = s.phase === 'won';
    if (won !== (s.parcel === 'delivered') ||
        s.score !== (won ? rules.reward : 0) ||
        (won && s.x !== rules.roadEnd) ||
        (s.phase === 'playing' && s.turn >= rules.maxTurns) ||
        (s.phase === 'lost' && s.turn !== rules.maxTurns)) {
      throw new Error('STATE_INVARIANT');
    }
    return s;
  }

  function initial() {
    return Object.freeze(checkState({
      rulesKey, x: 0, energy: rules.startEnergy,
      turn: 0, parcel: 'ground', phase: 'playing', score: 0
    }));
  }

  function result(state, events) {
    return Object.freeze({
      state,
      events: Object.freeze(events.map(event => Object.freeze(event)))
    });
  }

  function reject(state, reason) {
    return result(state, [{ type: 'Rejected', reason, turn: state.turn }]);
  }

  function step(state, command) {
    checkState(state);
    if (state.phase !== 'playing') return reject(state, 'FINISHED');
    if (command === null || typeof command !== 'object' ||
        Array.isArray(command)) return reject(state, 'BAD_COMMAND');

    const next = { ...state, turn: state.turn + 1 };
    let event;
    switch (command.type) {
      case 'move': {
        if (!exactRecord(command, ['type', 'dx']) ||
            ![-1, 1].includes(command.dx)) {
          return reject(state, 'BAD_COMMAND');
        }
        const x = state.x + command.dx;
        if (x < 0 || x > rules.roadEnd) return reject(state, 'OUTSIDE');
        if (state.energy < rules.moveCost) return reject(state, 'NO_ENERGY');
        next.x = x;
        next.energy -= rules.moveCost;
        event = { type: 'Moved', x, cost: rules.moveCost };
        break;
      }
      case 'pick': {
        if (!exactRecord(command, ['type'])) return reject(state, 'BAD_COMMAND');
        if (state.parcel !== 'ground' || state.x !== rules.parcelAt) {
          return reject(state, 'NO_PARCEL_HERE');
        }
        if (state.energy < rules.pickCost) return reject(state, 'NO_ENERGY');
        next.energy -= rules.pickCost;
        next.parcel = 'carried';
        event = { type: 'Picked', cost: rules.pickCost };
        break;
      }
      case 'rest': {
        if (!exactRecord(command, ['type'])) return reject(state, 'BAD_COMMAND');
        if (state.energy === rules.maxEnergy) return reject(state, 'ALREADY_FULL');
        next.energy = Math.min(rules.maxEnergy, state.energy + rules.restGain);
        event = { type: 'Rested', gained: next.energy - state.energy };
        break;
      }
      case 'deliver': {
        if (!exactRecord(command, ['type'])) return reject(state, 'BAD_COMMAND');
        if (state.parcel !== 'carried' || state.x !== rules.roadEnd) {
          return reject(state, 'CANNOT_DELIVER');
        }
        next.parcel = 'delivered';
        next.score = rules.reward;
        event = { type: 'Delivered', reward: rules.reward };
        break;
      }
      default:
        return reject(state, 'BAD_COMMAND');
    }

    const events = [event];
    if (next.parcel === 'delivered') {
      next.phase = 'won';
      events.push({ type: 'Finished', outcome: 'won' });
    } else if (next.turn === rules.maxTurns) {
      next.phase = 'lost';
      events.push({ type: 'Finished', outcome: 'lost' });
    }
    return result(Object.freeze(checkState(next)), events);
  }

  return Object.freeze({ rules, initial, step, checkState });
}

function play(game, commands) {
  let state = game.initial();
  const trace = [];
  for (const command of commands) {
    const before = state;
    const output = game.step(state, command);
    state = output.state;
    trace.push({ command, before, after: state, events: output.events });
  }
  return { state, trace };
}

const baseRules = {
  schemaVersion: 1, balanceId: 'base-01',
  roadEnd: 6, parcelAt: 3, startEnergy: 5, maxEnergy: 6,
  moveCost: 1, pickCost: 1, restGain: 2, maxTurns: 10, reward: 10
};
const right = () => ({ type: 'move', dx: 1 });
const route = [
  right(), right(), right(), { type: 'pick' }, right(),
  { type: 'rest' }, right(), right(), { type: 'deliver' }
];
const base = createGame(baseRules);
const trial = play(base, route);
assert.deepEqual(
  [trial.state.phase, trial.state.turn, trial.state.energy, trial.state.score],
  ['won', 9, 0, 10]
);
assert.deepEqual(trial.trace.at(-1).events.map(e => e.type),
  ['Delivered', 'Finished']);

// Từ chối không làm thay đổi trạng thái, không tiêu lượt.
const start = base.initial();
const outside = base.step(start, { type: 'move', dx: -1 });
assert.equal(outside.state, start);
assert.equal(outside.events[0].reason, 'OUTSIDE');
assert.equal(base.step(start, { type: 'move', dx: 0 }).state, start);
assert.equal(base.step(start, { type: 'move', dx: 1, bonus: 10 }).state, start);
assert.equal(base.step(start, null).state, start);
assert.equal(base.step(start, { type: 'deliver' }).state, start);

// Không lấy thưởng từ callback hay giao lại sau khi kết thúc.
const again = base.step(trial.state, { type: 'deliver' });
assert.equal(again.state, trial.state);
assert.equal(again.events[0].reason, 'FINISHED');
assert.equal(again.state.score, 10);

// Giao đúng ở lượt cuối thắng; hết lượt trước khi giao thì thua.
const lastTurn = createGame({ ...baseRules, balanceId: 'last-01', maxTurns: 9 });
assert.equal(play(lastTurn, route).state.phase, 'won');
const tooShort = createGame({ ...baseRules, balanceId: 'short-01', maxTurns: 8 });
const shortRun = play(tooShort, route);
assert.deepEqual([shortRun.state.phase, shortRun.state.turn, shortRun.state.score],
  ['lost', 8, 0]);

// Cấu hình đầu vào bị sửa không thay cấu hình đã chốt của game.
const editable = { ...baseRules, balanceId: 'copy-01' };
const fixed = createGame(editable);
editable.restGain = 99;
assert.equal(fixed.rules.restGain, 2);
assert.notEqual(base.initial(), base.initial());
assert.deepEqual(base.initial(), start);
assert.deepEqual(play(base, route), play(base, route));
assert.throws(() => base.step(lastTurn.initial(), right()), /STATE_SCHEMA_OR_RULES/);
assert.throws(() => createGame({ ...baseRules, restGain: 0 }), /RULE_RANGE/);
assert.throws(() => createGame({ ...baseRules, pickCost: 1.5 }), /RULE_INTEGER/);
assert.throws(() => createGame({ ...baseRules, extra: true }), /RULE_FIELDS/);

// Cùng lõi, cấu hình hồi pin khác: cùng dấu vết không còn cho cùng kết quả.
const restOne = createGame({ ...baseRules, balanceId: 'rest-01', restGain: 1 });
const sameCommands = play(restOne, route);
assert.deepEqual(
  [sameCommands.state.phase, sameCommands.state.turn, sameCommands.state.x],
  ['playing', 7, 5]
);
assert.equal(sameCommands.trace[7].events[0].reason, 'NO_ENERGY');
const routeWithTwoRests = [
  right(), right(), right(), { type: 'pick' }, right(),
  { type: 'rest' }, right(), { type: 'rest' }, right(), { type: 'deliver' }
];
const adjusted = play(restOne, routeWithTwoRests);
assert.deepEqual([adjusted.state.phase, adjusted.state.turn], ['won', 10]);

for (const [label, run] of [
  ['base-01', trial], ['rest-01/same-commands', sameCommands],
  ['rest-01/two-rests', adjusted]
]) {
  const { phase, x, energy, turn, score } = run.state;
  console.log(label, { phase, x, energy, turn, score });
}
console.log('PASS: example and contract checks');
```

### 5.3. Dấu vết của hành trình cơ sở

Bảng này chỉ ghi các hành động hợp lệ; ban đầu có 5 năng lượng và chưa dùng lượt nào.

| Lượt sau hành động | Hành động | Vị trí | Năng lượng | Gói | Kết quả |
| ---: | --- | ---: | ---: | --- | --- |
| 1 | Đi phải | 1 | 4 | Dưới đất | Đang chơi |
| 2 | Đi phải | 2 | 3 | Dưới đất | Đang chơi |
| 3 | Đi phải | 3 | 2 | Dưới đất | Đang chơi |
| 4 | Nhặt | 3 | 1 | Đang mang | Đang chơi |
| 5 | Đi phải | 4 | 0 | Đang mang | Đang chơi |
| 6 | Nghỉ | 4 | 2 | Đang mang | Đang chơi |
| 7 | Đi phải | 5 | 1 | Đang mang | Đang chơi |
| 8 | Đi phải | 6 | 0 | Đang mang | Đang chơi |
| 9 | Giao | 6 | 0 | Đã giao | Thắng, 10 điểm |

Nếu chỉ giảm `restGain` từ 2 xuống 1, lệnh thứ tám trong cùng danh sách không đủ pin để đi từ 5 tới 6. Nó bị từ chối nên lượt vẫn là 7. Lệnh giao tiếp theo cũng bị từ chối vì chưa ở trạm. Đây không phải bug của lõi; nó là thay đổi hệ quả mà cấu hình mới tạo ra.

Thêm một lần nghỉ trước bước đi cuối tạo hành trình thắng ở lượt 10. Tuy nhiên, kết quả đó mới chứng minh có một phương án thắng trong mô hình. Nó chưa chứng minh thêm một lần nghỉ làm trải nghiệm thú vị, rõ ràng hay công bằng hơn.

### 5.4. Vì sao ranh giới này giúp điều chỉnh và dùng lại?

1. **Cấu hình là ảnh chụp phẳng.** Sửa object người thiết kế dùng trước đó không lén đổi các game đã tạo. Các giới hạn 30 ô, 100 lượt và mức điểm là miền hỗ trợ của mẫu, không phải chuẩn chung của phát triển game.
2. **Một nơi giữ phép chuyển.** Tất cả lệnh hợp lệ tăng lượt trong `step`; không có một handler phím khác tự trừ pin. Muốn bot chạy cùng luật chỉ cần nó phát lệnh, không gọi hàm tăng điểm trực tiếp.
3. **Từ chối xảy ra trước kết quả được lưu.** `next` có thể được chuẩn bị trong hàm, nhưng chỉ object qua kiểm tra mới được trả về. Lệnh không hợp lệ giữ nguyên object `state`, giúp test đối chiếu cả dữ liệu lẫn tham chiếu.
4. **Sự kiện không thực hiện đầu ra.** `Delivered` và `Finished` là dữ liệu để adapter diễn đạt. Test chạy không cần loa, cửa sổ hoặc cảnh engine. Nếu bỏ âm thanh, kết quả và điểm không đổi.
5. **Mỗi lần chạy có đủ căn cứ tái lập.** Cùng cấu hình và chuỗi lệnh cho cùng dấu vết. Hai factory có thể dùng chung cách triển khai mà không chia sẻ trạng thái ván.

`checkState` phát hiện cấu trúc hoặc bất biến sai trong quá trình phát triển. Nó không chứng minh trạng thái đã đi qua một hành trình hợp lệ và không xác thực dữ liệu do máy khách khác gửi lên. Khi nạp save hoặc nhận dữ liệu qua mạng, cần ranh giới kiểm tra, phiên bản và quyền xác nhận riêng; đừng coi một object hợp miền là bằng chứng người chơi thật đã đạt trạng thái đó.

`Object.freeze` trong mẫu là đủ cho cấu hình và trạng thái chỉ có scalar. Nếu thêm mảng túi đồ hoặc object vị trí, đóng băng lớp ngoài không tự bảo vệ phần lồng. Khi đó cần bản sao có chủ đích, cấu trúc bất biến hoặc quyền truy cập được kiểm soát; không chỉ giữ nguyên `freeze` rồi tuyên bố mọi dữ liệu đã an toàn.

### 5.5. Các trường hợp biên nên giữ trong hồi quy

| Trường hợp | Kỳ vọng của mẫu | Lý do |
| --- | --- | --- |
| Đi ra ngoài đường | Trạng thái không đổi, `OUTSIDE` | Không tiêu pin trước khi biết đích hợp lệ |
| Nghỉ khi đã đầy | Không tiêu lượt | Nghỉ không có hệ quả được từ chối theo luật đã chọn |
| Nhặt lần hai | Không tiêu pin/lượt, không tạo gói mới | Vòng đời gói có một nguồn dữ liệu |
| Giao bằng đúng lượt cuối | Thắng | Ưu tiên thành công trước kiểm tra hết lượt |
| Đi hết lượt mà chưa giao | Thua, điểm 0 | Đến trạm và giao là hai hành động riêng |
| Gửi lệnh sau thua hoặc thắng | Trạng thái kết thúc được giữ | Không cấp thưởng hoặc hồi sinh bằng callback muộn |
| Dùng trạng thái thuộc cấu hình khác | Ném lỗi hợp đồng | Không tiếp tục tính trên dữ kiện của phép thử khác |

Trong dự án thật, cũng cần kiểm tra adapter: giữ phím có tạo quá nhiều lệnh không, chuyển scene có ngắt kết nối cũ không, một sự kiện có bị hai listener cùng phát âm thanh không. Các test lõi không bao phủ những hành vi đó chỉ vì file này chạy thành công.

## 6. Tổ chức một vòng chỉnh tham số có thể đối chiếu

### 6.1. Ghi câu hỏi trước khi đổi giá trị

Giả sử câu hỏi là: “Ở đoạn mang hàng về, người chơi có nhận ra nghỉ là lựa chọn khôi phục năng lượng hay nghĩ ván đã bị kẹt?”. Câu hỏi đó khác với “Hồi pin nhanh hơn có làm họ thích hơn không?”. Không nên đồng thời đổi mức hồi, thông báo, vị trí gói và ngân sách lượt rồi kết luận một yếu tố đã giải quyết vấn đề.

Một phiếu thử ngắn có thể gồm:

| Trường | Ví dụ dữ liệu cần ghi |
| --- | --- |
| Bản mã | Mã bản dựng của lõi và adapter đang thử |
| Cấu hình | `schemaVersion`, `balanceId` và toàn bộ giá trị thực |
| Điều kiện bắt đầu | Phiên mới; ô 0; 5 pin; gói dưới đất; 0 lượt |
| Thiết bị/điều khiển | Cấu hình bàn phím hay tay cầm thực sự được dùng |
| Hỗ trợ | Người hướng dẫn có nhắc nút nghỉ hay không, nhắc ở thời điểm nào |
| Dấu vết | Thứ tự lệnh, lý do từ chối, trạng thái trước/sau và kết thúc |
| Quan sát | Dừng thao tác ở đâu, chọn gì tiếp, giải thích phản hồi ra sao |
| Câu trả lời sau phiên | Người chơi tự mô tả pin, lượt và điều kiện kết thúc như thế nào |
| Giới hạn | Mẫu nhỏ, mức quen thuộc, chỉ thử một màn; không suy rộng sang cả game |

Mã mẫu chỉ tạo dấu vết trong bộ nhớ và in kết quả. Phiếu trên là thiết kế công việc cho buổi thử tiếp theo, không phải khẳng định đã có hệ thống telemetry, lưu trữ hay dữ liệu người chơi thật.

### 6.2. Ba lớp kiểm tra sau một thay đổi

1. **Kiểm tra cấu hình:** đọc đúng schema, đúng miền, đúng bản chốt cho phiên mới. Không áp dụng ngầm cho ván đang chạy.
2. **Kiểm tra luật:** chạy hồi quy, test biên và những bất biến vẫn phải giữ. Đổi `restGain` không cho phép pin vượt trần hoặc giao lại cộng thêm điểm.
3. **Kiểm tra trải nghiệm:** chơi trên thiết bị mục tiêu với nhiệm vụ rõ, ghi trợ giúp và hỏi cách hiểu. Chỉ lớp này mới cung cấp bằng chứng về độ rõ hoặc cảm nhận của người thử.

Nếu test luật thất bại, không nên tiếp tục dùng bản dựng ấy để đánh giá cảm giác như thể nó thực hiện đúng thiết kế. Nếu test luật đạt nhưng người chơi không nhận ra nút nghỉ, chưa có căn cứ kết luận mức hồi 2 là không phù hợp; lỗi có thể nằm ở thông tin, ánh xạ hoặc mục tiêu thử.

### 6.3. Chọn điểm mở rộng theo nhu cầu tiếp theo

- Muốn dùng tay cầm: viết adapter chuyển nút thành `move`, `pick`, `rest`, `deliver`; giữ lõi, thêm test ánh xạ và chính sách lặp.
- Muốn thay hình ảnh 2D bằng cảnh 3D: xác định phần trình bày mới có còn dùng luật ô nguyên hay không. Nếu số chiều luật thay đổi, đó là thay hợp đồng, không chỉ thay renderer.
- Muốn nhiều gói: thay mô hình vòng đời và điều kiện kết thúc, thêm định danh gói và bất biến; đừng chỉ thay `parcel` bằng mảng rồi giữ mọi test cũ.
- Muốn tính theo thời gian thực: đặc tả thời gian, thứ tự input/update và pause; không đổi `turn` thành `Date.now()` ở vài vị trí.
- Muốn tùy chỉnh giữa ván: tạo chính sách chuyển cấu hình, giới hạn thời điểm và dữ liệu ghi lại; không mở quyền ghi trực tiếp vào `rules`.

Một thiết kế tái sử dụng tốt giúp nhìn thấy thay đổi nào nhỏ và thay đổi nào thực sự đổi ý nghĩa. Nó không cam kết mọi mở rộng đều chỉ sửa một dòng cấu hình.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả khi sửa hoặc thử | Cách tiếp cận phù hợp hơn |
| --- | --- | --- |
| Đọc `Player` global, scene và đồng hồ trong cùng hàm tính thưởng | Test cần cả môi trường; lỗi trình bày khó tách khỏi luật | Truyền dữ kiện cần thiết và trả kết quả; adapter giữ kết nối với môi trường |
| Rải cùng chi phí hành động trong input, AI và UI | Các đường dùng luật khác nhau; chỉnh một chỗ không đủ | Một hợp đồng luật xác nhận chi phí; giao diện hỏi hoặc đọc kết quả từ nguồn ấy |
| Sửa asset cấu hình dùng chung để giữ năng lượng từng người | Phiên hoặc đối tượng ảnh hưởng nhau | Tách cấu hình chỉ đọc khỏi trạng thái sở hữu riêng |
| Dùng cùng mã cân bằng cho nhiều bộ số hoặc sửa giữa phiên | Không tái lập được kết quả quan sát | Lưu toàn bộ cấu hình, chốt theo phiên và dùng mã bản mới khi thay đổi |
| Test chỉ chờ một ván thắng không ném lỗi | Không phát hiện pin âm, thưởng lặp hoặc thứ tự kết thúc sai | Thêm từ chối, sát giới hạn, sau kết thúc và bất biến |
| Dùng test xanh để kết luận game thú vị | Đánh đồng đúng chức năng với trải nghiệm | Giữ phép thử luật và phép thử người chơi thành hai nguồn bằng chứng |
| Tổng quát hóa mọi cơ chế thành một lớp nhiều tùy chọn | Mỗi nhánh cấu hình lại là một luật ngầm khó bao phủ | Tách phần thực sự chung, giữ khác biệt có tên và hợp đồng riêng |

Không có nghĩa nguyên mẫu đầu tiên phải đầy đủ mọi lớp ngay từ ngày đầu. Khi một lỗi lặp lại hoặc một điều chỉnh thường xuyên đụng nhiều chỗ, đó là bằng chứng để cải thiện ranh giới. Refactor nên có kiểm tra hành vi trước và sau, thay vì vừa đổi kiến trúc vừa đổi cân bằng mà không biết khác biệt đến từ đâu.

## Bài thực hành

### Bài 1. Đọc dấu vết khi chỉnh mức hồi

Dùng đúng cấu hình `baseRules`, chỉ đổi `balanceId` thành `rest-01` và `restGain` thành 1. Thực hiện danh sách `route` trong mã mẫu.

1. Lập bảng vị trí, năng lượng và lượt sau từng lệnh, kể cả lệnh bị từ chối.
2. Nêu lý do hai lệnh cuối không đưa ván tới thắng.
3. Chèn ít nhất một lệnh vào danh sách để thắng trong tối đa 10 lượt mà không sửa luật.
4. Nêu một kết luận về trải nghiệm mà dấu vết này **chưa** cho phép đưa ra.

### Bài 2. Kiểm tra cấu hình và cách ly

Tạo game A từ một object cấu hình có `restGain: 2`. Sau đó sửa chính object đầu vào thành `restGain: 4`, rồi tạo game B từ object đã sửa, dùng mã `balanceId` mới cho B.

1. Viết assertion cho mức hồi của A và B.
2. Từ trạng thái mới có 5 pin, cho cả hai nghỉ một lần. Xác định pin và lượt sau nghỉ.
3. Giải thích vì sao kết quả của bước 2 không đủ phân biệt đầy đủ hai mức hồi.
4. Chọn một trạng thái đạt tới được từ mỗi game để sự khác biệt hiện rõ, rồi ghi chuỗi lệnh tạo trạng thái đó.

### Bài 3. Thêm kiểm tra trước khi thêm renderer

Giữ nguyên mã luật; dùng cấu hình cơ sở cho các ca 1, 2, 4 và bản `maxTurns: 8` cho ca 3. Dùng assertion để xác nhận:

1. Nghỉ lúc pin đầy không tiêu lượt.
2. Nhặt lại khi đã mang gói không trừ pin lần nữa.
3. Ván thua ở lượt 8 không thể nhận điểm khi gửi `deliver` muộn.
4. Gọi `step` với trạng thái đầu vào hợp lệ không sửa dữ liệu object trước đó.

Với từng kiểm tra, ghi trạng thái được tạo từ chuỗi lệnh nào và trường nào cần so sánh. Không khởi tạo tay một object trạng thái sai bất biến chỉ để đạt nhanh dữ kiện.

### Bài 4. Kiểm tra ranh giới trước khi đổi thiết bị

Một bản dựng dùng nguyên lõi và cấu hình cơ sở. Phiên A đã thắng theo `route`; phiên B mới bắt đầu bằng `base.initial()`. Adapter của B có hợp đồng riêng: chỉ nhận sự kiện mang mã phiên B; mỗi lần nhấn mới tạo tối đa một lệnh; phím tự lặp không tạo lệnh. Tay cầm và chuột cũng gửi một sự kiện cho mỗi lần nhấn, không phải cho mỗi khung hình giữ nút. Các dòng bàn phím không lặp dưới đây là những lần nhấn riêng, đã nhả giữa hai lần.

| Dòng | Nguồn, mã phiên và dữ kiện | Ánh xạ nếu được adapter nhận |
| ---: | --- | --- |
| 1 | Bàn phím, B, ArrowRight, `repeat: false` | `{ type: 'move', dx: 1 }` |
| 2 | Bàn phím, B, ArrowRight, `repeat: true` | Phím tự lặp, không tạo lệnh |
| 3 | Tay cầm, B, nhấn nút đi phải | `{ type: 'move', dx: 1 }` |
| 4 | Callback đã xếp hàng từ A, yêu cầu giao | `{ type: 'deliver' }`, nhưng mã phiên đã cũ |
| 5 | Chuột, B, nhấn Nhặt | `{ type: 'pick' }` |
| 6 | Bàn phím, B, ArrowRight, `repeat: false` | `{ type: 'move', dx: 1 }` |

1. Lập bảng trạng thái B sau cả sáu dòng: vị trí, pin, lượt, gói và kết quả. Phân biệt dòng bị chặn ở adapter với lệnh tới lõi nhưng bị luật từ chối.
2. Nêu số lệnh tới lõi, số chuyển trạng thái được chấp nhận và số sự kiện `Delivered`. Thiết kế một spy chỉ đếm phản ứng với `Delivered`, không tự sửa điểm.
3. Viết ít nhất bốn kiểm tra ranh giới, gồm cách ly A/B, phím tự lặp, callback cũ và lệnh Nhặt sai chỗ. Mỗi kiểm tra phải nói rõ dữ kiện trước và kết quả cần bảo vệ.
4. Nêu điều còn phải thử trên thiết bị thật. Không thêm `sessionId` vào trạng thái của lõi chỉ để bài kiểm tra adapter chạy được.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Dấu vết sau từng lệnh khi mức hồi là 1:

| Lệnh thứ | Lệnh | Vị trí | Pin | Lượt đã dùng | Kết quả lệnh |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | Đi phải | 1 | 4 | 1 | Chấp nhận |
| 2 | Đi phải | 2 | 3 | 2 | Chấp nhận |
| 3 | Đi phải | 3 | 2 | 3 | Chấp nhận |
| 4 | Nhặt | 3 | 1 | 4 | Chấp nhận, đang mang |
| 5 | Đi phải | 4 | 0 | 5 | Chấp nhận |
| 6 | Nghỉ | 4 | 1 | 6 | Chấp nhận |
| 7 | Đi phải | 5 | 0 | 7 | Chấp nhận |
| 8 | Đi phải | 5 | 0 | 7 | Từ chối, `NO_ENERGY` |
| 9 | Giao | 5 | 0 | 7 | Từ chối, `CANNOT_DELIVER` |

Ba bước phải tạo vị trí 1, 2, 3 và năng lượng 4, 3, 2 ở lượt 1–3. Nhặt ở lượt 4 còn 1 pin. Đi tới 4 ở lượt 5 còn 0. Nghỉ ở lượt 6 có 1 pin. Đi tới 5 ở lượt 7 còn 0. Lệnh đi tiếp bị `NO_ENERGY`, vẫn ở 5 với 0 pin và 7 lượt. Lệnh giao bị `CANNOT_DELIVER`, dữ kiện không đổi. Chèn `rest` trước bước đi cuối: nghỉ ở lượt 8 có 1, đi tới 6 ở lượt 9 còn 0, giao ở lượt 10 thì thắng. Chưa biết người chơi thật có nhận ra cần nghỉ, có thấy lựa chọn ấy thú vị hoặc có đánh giá phản hồi rõ ràng hay không.

**Bài 2.** A giữ `rules.restGain === 2`; B có `rules.restGain === 4`. Cả hai từ 5 pin nghỉ một lần đều đạt trần 6 và dùng 1 lượt, vì hồi bị chặn bởi trần. Kết quả giống nhau không có nghĩa cấu hình giống nhau. Tạo lại trạng thái đầu của mỗi game rồi đi phải ba lần: ở ô 3, còn 2 pin, đã dùng 3 lượt. Nghỉ tiếp đưa A tới 4 pin và B tới 6 pin, đều ở lượt 4. Dùng trạng thái tạo từ đúng game, không lấy trạng thái A đưa vào B, vì khóa cấu hình khác nhau.

Một nhóm assertion cụ thể, đặt sau mã mẫu trong cùng tệp, là:

```javascript
const aRules = { ...baseRules, balanceId: 'a-01', restGain: 2 };
const gameA = createGame(aRules);
aRules.restGain = 4;
aRules.balanceId = 'b-01';
const gameB = createGame(aRules);
assert.equal(gameA.rules.restGain, 2);
assert.equal(gameB.rules.restGain, 4);
for (const game of [gameA, gameB]) {
  const firstRest = game.step(game.initial(), { type: 'rest' }).state;
  assert.deepEqual([firstRest.energy, firstRest.turn], [6, 1]);
}
const threeMoves = [right(), right(), right()];
const aBefore = play(gameA, threeMoves).state;
const bBefore = play(gameB, threeMoves).state;
assert.deepEqual([aBefore.x, aBefore.energy, aBefore.turn], [3, 2, 3]);
assert.deepEqual([bBefore.x, bBefore.energy, bBefore.turn], [3, 2, 3]);
const aRested = gameA.step(aBefore, { type: 'rest' }).state;
const bRested = gameB.step(bBefore, { type: 'rest' }).state;
assert.deepEqual([aRested.energy, aRested.turn], [4, 4]);
assert.deepEqual([bRested.energy, bRested.turn], [6, 4]);
```

**Bài 3.** Các đường tạo dữ kiện có thể là:

| Kiểm tra | Chuỗi tạo dữ kiện | Đối chiếu |
| --- | --- | --- |
| Nghỉ khi đầy | Từ đầu nghỉ một lần: pin 6, lượt 1; sau đó nghỉ tiếp | `ALREADY_FULL`, cùng trạng thái, pin 6 và lượt 1 |
| Nhặt lại | Đi phải ba lần, nhặt: ô 3, pin 1, lượt 4, `carried`; gửi `pick` tiếp | `NO_PARCEL_HERE`, cùng trạng thái, không mất pin/lượt |
| Giao muộn sau thua | Tạo game ngân sách 8 rồi thực hiện `route`; ván thua ở lượt 8 | Gửi `deliver` trả `FINISHED`, điểm vẫn 0, không có `Delivered` |
| Không sửa đầu vào | Lưu một bản dữ liệu của trạng thái mới, gọi đi phải một lần | Object trước giữ ô 0, pin 5, lượt 0; object sau ô 1, pin 4, lượt 1 |

Có thể đối chiếu bản trước bằng `assert.deepEqual` với dữ kiện đã lưu và kiểm tra object sau khác object trước khi hành động được chấp nhận. Khi bị từ chối, hợp đồng mẫu cố ý trả lại chính object trước đó. Hai trường hợp không mâu thuẫn.

**Bài 4.** Mã phiên là dữ kiện của adapter. Cấu hình giống nhau không biến trạng thái đang thắng của A thành trạng thái khởi đầu của B: phải tạo trạng thái mới cho B, rồi chỉ lưu kết quả trả về từ các lệnh của B.

| Dòng | Xử lý | Vị trí B | Pin | Lượt | Gói | Kết quả |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| Ban đầu | Trạng thái mới, không lấy trạng thái A | 0 | 5 | 0 | `ground` | `playing` |
| 1 | Lõi nhận đi phải | 1 | 4 | 1 | `ground` | `playing` |
| 2 | Adapter bỏ phím tự lặp; không gọi lõi | 1 | 4 | 1 | `ground` | `playing` |
| 3 | Lõi nhận đi phải từ tay cầm | 2 | 3 | 2 | `ground` | `playing` |
| 4 | Adapter bỏ callback A; không gọi lõi | 2 | 3 | 2 | `ground` | `playing` |
| 5 | Lõi từ chối `pick` vì gói ở ô 3: `NO_PARCEL_HERE` | 2 | 3 | 2 | `ground` | `playing` |
| 6 | Lõi nhận đi phải | 3 | 2 | 3 | `ground` | `playing` |

Có **4 lệnh** tới lõi ở dòng 1, 3, 5, 6; **3 chuyển trạng thái** được chấp nhận; **0 sự kiện `Delivered`**. Spy phản ứng giao thành công phải đếm 0 và điểm B vẫn 0. Nếu bộ đếm 1 chỉ vì callback A tới muộn, lỗi nằm ở đường nhận/phản ứng, không phải lý do để thêm thưởng vào lõi.

Bộ kiểm tra tối thiểu có thể gồm:

- Sau khi tạo B, xác nhận B ở ô 0, pin 5, lượt 0, chưa mang gói; dữ liệu A vẫn `won`, đã giao và có 10 điểm. Không ghi B qua cùng một biến trạng thái toàn cục của A.
- Chụp trạng thái B và số lần gọi `step` sau dòng 1; dòng 2 phải giữ nguyên cả hai. Một test chỉ kiểm tra vị trí không đủ, vì việc gọi lõi rồi sửa bù còn có thể làm lọt sự kiện.
- Sau dòng 3, dòng 4 không tăng số lần gọi lõi, không thêm sự kiện và không tăng spy. Có thể thử callback A khi B đã gần trạm nữa để tránh trường hợp bị luật từ chối tình cờ che lỗi mã phiên.
- Dòng 5 **phải** tăng số lần gọi lõi nhưng trả `Rejected/NO_PARCEL_HERE`, giữ nguyên object trạng thái và không tiêu pin/lượt. Phân biệt lỗi ánh xạ với từ chối hợp lệ của luật.
- Sau dòng 6, so sánh các trường `x = 3`, `energy = 2`, `turn = 3`, `parcel = 'ground'`, `phase = 'playing'`, `score = 0`; dữ liệu A không thay đổi.

Những kiểm tra này có thể dùng sự kiện giả và hàm spy trong Node. Vẫn cần thử trên bàn phím/tay cầm thật để kiểm tra ánh xạ, nhấn–nhả, tiêu điểm, độ trễ và phản hồi. Bài chưa cung cấp renderer hay chứng cứ từ thiết bị thật; không gọi bộ kiểm tra adapter là một buổi chơi thử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chuyển mọi con số sang cấu hình chưa đủ làm một game dễ điều chỉnh khi chơi thử?
2. Một test cần scene hoặc âm thanh có nhất thiết sai không? Khi nào cần kiểm tra như vậy?
3. Cùng chuỗi lệnh trên hai cấu hình cho kết quả khác nhau có luôn là lỗi không?
4. Vì sao test “không bị thua” chưa đủ bảo vệ thứ tự ưu tiên thắng ở lượt cuối?
5. Khi refactor không đổi luật, những quan sát nào cần giữ và điều gì không nên bị test khóa cứng?
6. Nếu hai bản dựng cùng ghi `balanceId` nhưng dùng giá trị thực khác nhau, chỉ lưu mã đó có đủ tái lập một phiên không? Vì sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Cần cả đơn vị, miền giá trị, quan hệ giữa trường, thời điểm có hiệu lực và dấu vết của phiên. Không có chúng, chỉnh được con số nhưng khó biết nó tác động vào phép thử nào.
2. Không. Test tích hợp cần xác nhận ánh xạ, kết nối, vòng đời và đầu ra thật; vấn đề là mọi test luật đều bị phụ thuộc môi trường dù câu hỏi không cần môi trường đó. Hai lớp bổ sung cho nhau.
3. Không. Đó có thể là hệ quả đúng của thay đổi tham số. Phải so với hợp đồng của từng cấu hình và quyết định thay đổi; đồng thời giữ các bất biến chung như không vượt trần và không thưởng lặp.
4. Nó có thể bỏ lọt ván đang chơi vô hạn hoặc ván thắng với dữ liệu sai. Cần kiểm tra kết quả là `won`, lượt đúng giới hạn, gói đã giao, điểm đúng và thứ tự sự kiện kết thúc như hợp đồng.
5. Giữ trạng thái, lý do từ chối, sự kiện và thứ tự đã công bố cho cùng dữ kiện đầu vào; đồng thời giữ quy tắc không sửa đầu vào nếu đó là hợp đồng. Tên biến cục bộ, số hàm phụ hoặc cách chia tệp có thể thay đổi; khóa chúng khiến refactor an toàn cũng bị báo lỗi. Test tích hợp vẫn cần bảo vệ ánh xạ và vòng đời bên ngoài lõi.
6. Không. Một mã bị tái dùng cho hai bộ giá trị không phân biệt được điều kiện thực sự đã chạy. Cần lưu bản mã, schema, toàn bộ cấu hình đã chốt cùng chuỗi lệnh và điều kiện phiên; một khóa có thể giúp đối chiếu nhưng không thay cho dữ liệu tái lập hoặc tự trở thành chữ ký bảo mật.

</details>

## Checklist nghiệm thu mã và vòng điều chỉnh

- [ ] Có thể gọi phép chuyển luật bằng trạng thái, lệnh và cấu hình mà không khởi tạo scene hoặc thiết bị đầu vào.
- [ ] Mỗi trường cân bằng có tên, đơn vị, miền hợp lệ và quan hệ với các trường khác; cấu hình sai bị xử lý theo chính sách đã công bố.
- [ ] Phiên hiện tại giữ đúng ảnh chụp cấu hình, phiên mới có trạng thái riêng và không ghi ngược vào tài nguyên dùng chung.
- [ ] Test kiểm tra trạng thái và sự kiện có ý nghĩa, gồm lý do từ chối, không chỉ kiểm tra chương trình không ném lỗi.
- [ ] Hồi quy bao phủ sát giới hạn tài nguyên, giao đúng lượt cuối, hết lượt và đầu vào sau kết thúc.
- [ ] Đã kiểm tra bất biến sau nhiều lệnh trong miền mô hình được nêu rõ, không suy rộng thành toàn bộ game không lỗi.
- [ ] Lớp ánh xạ có test cho nhấn mới, lặp phím và mã phiên cũ; không nhét dữ kiện thiết bị vào lõi chỉ để xử lý callback.
- [ ] Hình ảnh, âm thanh và logger chỉ phản ứng với kết quả đã xác nhận; tắt đầu ra không thay đổi điểm hoặc kết quả ván.
- [ ] Một phép refactor không đổi luật giữ được hành vi quan sát, còn thay đổi luật có cập nhật kỳ vọng và lý do riêng.
- [ ] Bản thử ghi bản mã, toàn bộ cấu hình, điều kiện bắt đầu, chuỗi hành động và mức trợ giúp để đối chiếu được.
- [ ] Báo cáo tách test luật, test tích hợp và chơi thử thật; không dùng test xanh để kết luận người chơi thấy vui hoặc rõ ràng.

## Ghi nhớ

Tóm lại, mã có thể kiểm tra giúp xác nhận luật; ranh giới có ý nghĩa giúp dùng lại đúng phần chung; cấu hình có hợp đồng giúp thử thay đổi có căn cứ. Không phẩm chất nào thay được việc quan sát một nguyên mẫu đang chạy trong bối cảnh người chơi mục tiêu.

## Tài liệu tham khảo

- [Node.js — Assert](https://nodejs.org/api/assert.html): tra assertion ở chế độ strict và so sánh dữ liệu để bảo vệ hợp đồng của ví dụ; phép thử và thông số “Hạt về trạm” là thiết kế riêng của bài.
- [Node.js — Test runner](https://nodejs.org/api/test.html): tra cách tách các tình huống thành bài kiểm tra, quản lý vòng đời và chạy bộ test khi dự án lớn hơn một tệp tự chạy.
- [Godot Engine — Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html): tra vai trò tài nguyên dữ liệu, khả năng dùng chung và tài nguyên tùy chỉnh khi đưa cấu hình nguyên mẫu vào engine; không lưu trạng thái từng phiên vào tài nguyên dùng chung ngoài ý định.
