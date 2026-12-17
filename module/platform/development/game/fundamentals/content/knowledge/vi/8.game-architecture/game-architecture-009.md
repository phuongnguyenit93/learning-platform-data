# Lựa chọn mức độ kiến trúc phù hợp với nguyên mẫu

> **Trọng tâm bài học:** kiến trúc của nguyên mẫu phải giúp nhóm trả lời câu hỏi về trò chơi, không trở thành sản phẩm thay thế cho trò chơi. **Nguyên tắc cốt lõi:** giữ những ranh giới bảo vệ phép thử và các thay đổi có khả năng xảy ra, đồng thời chưa trả chi phí cho khả năng mở rộng chưa có bằng chứng cần dùng.

## Mục tiêu học tập

- Chuyển mục tiêu của một nguyên mẫu thành các quyết định kiến trúc có phạm vi và thời hạn xem lại.
- Phân biệt đơn giản có chủ đích với việc trộn quyền sửa trạng thái, và phân biệt khả năng thay đổi thực tế với tổng quát hóa suy đoán.
- Chọn giữa mã một tệp có ranh giới rõ, module theo trách nhiệm và cơ chế nhiều hệ thống bằng bằng chứng thay đổi.
- Kiểm tra một ranh giới bằng thay cấu hình, thay trình bày, chơi lại và đầu vào đến sau khi phiên đã đóng.
- Ghi lại điều đã kiểm chứng, điều chưa làm và điều kiện khiến nhóm phải xem lại lựa chọn.

## 1. Chọn kiến trúc cho câu hỏi nào?

Một nguyên mẫu có thể được tạo để thử cảm giác chạy và nhảy, kiểm chứng người chơi có hiểu cách phối hợp, đo một đường dựng hình trên thiết bị đích, hoặc thử quy trình sản xuất màn chơi. Những nguyên mẫu ấy không cần cùng một tập cấu trúc.

Nếu câu hỏi là “hai thao tác có tạo ra một quyết định thú vị không?”, dành toàn bộ tuần đầu xây hệ thống plugin cho nhiều chế độ chơi có thể không cung cấp thêm bằng chứng. Ngược lại, nếu câu hỏi là “nhà thiết kế có tự tạo được ba biến thể màn mà không sửa mã không?”, đường nạp dữ liệu và thông báo cấu hình sai thuộc ngay phép thử; không thể bỏ chúng với lý do đây chỉ là nguyên mẫu.

Một bản mô tả phạm vi kiến trúc nên trả lời ít nhất năm câu:

| Câu hỏi | Ví dụ câu trả lời có thể hành động |
| --- | --- |
| Quyết định sản phẩm nào đang chờ bằng chứng? | Giữ hay bỏ cơ chế mang vật phẩm về trạm với số lượt giới hạn |
| Ai thay đổi bản này trong vòng thử? | Một lập trình viên; một người thiết kế đề xuất hai ngân sách lượt |
| Những thứ nào có khả năng thay đổi ngay? | Ngân sách lượt, vị trí vật phẩm, thông báo kết quả |
| Phải bảo vệ tính đúng đắn nào? | Không cấp điểm hai lần; đầu vào bị từ chối không tốn lượt; chơi lại không nhận lệnh từ phiên cũ |
| Những điều gì chưa nằm trong phép thử? | Chơi qua mạng, lưu tiến độ, nhiều vật phẩm và hệ thống màn do người dùng tự tạo |

Đây là **hợp đồng của vòng thử**, không phải tuyên bố các tính năng bị loại sẽ không bao giờ tồn tại. Khi mục tiêu thay đổi, ta được phép thay kiến trúc. Cần tránh biến một giả định tạm thời thành lời hứa hỗ trợ lâu dài mà nhóm không nhận ra.

### “Kiến trúc” không đồng nghĩa với nhiều tầng

Dù chỉ có một hàm `main`, chương trình vẫn có cách tổ chức dữ liệu, phụ thuộc và thời gian. Vấn đề là cách tổ chức ấy có làm thay đổi tiếp theo trở nên khó hiểu hay nguy hiểm không.

Ba câu hỏi thường hữu ích hơn việc đếm class:

1. **Ai có quyền quyết định kết quả?** Nếu cả nút bấm, hoạt ảnh và bảng điểm đều có thể tăng điểm thì số lượng tệp ít không làm hệ thống đơn giản.
2. **Muốn đổi một quyết định cần hiểu bao nhiêu ngữ cảnh?** Đổi chữ trên HUD có phải đọc cả đường cấp thưởng và reset không?
3. **Khi bỏ bản thử, nhóm cần giữ lại gì?** Có thể chỉ giữ dữ liệu quan sát, đặc tả luật và vài phép kiểm tra, không giữ toàn bộ mã.

Một tệp chứa lõi luật thuần, phần điều phối phiên và một adapter văn bản có thể phù hợp hơn mười tệp nối qua một bus toàn cục. Nhưng khi cùng tệp trở thành điểm tranh chấp giữa nhiều người hoặc mỗi thay đổi nhỏ đều đụng những miền không liên quan, tách module có thể đem lại lợi ích rõ ràng. Không có ngưỡng số dòng chung quyết định điều đó.

## 2. Chi phí kiến trúc cần tính cả lúc làm và lúc hiểu

Một ranh giới mới thường đem lại một lợi ích và một hóa đơn. Lợi ích có thể là kiểm tra luật không cần mở engine, thay cách hiển thị mà không sửa điểm, hoặc cho hai người làm hai phần ít va chạm. Hóa đơn gồm tên gọi, giao diện, khởi tạo, truyền dữ liệu, dọn dẹp và cách theo dấu lỗi qua ranh giới đó.

Không nên chỉ so “viết nhanh ban đầu” với “mã đẹp”. Hãy nhìn một chu kỳ hoàn chỉnh:

**tìm đúng chỗ → hiểu hợp đồng → sửa → chạy lại ca cũ → đưa vào bản có thể thử → đọc bằng chứng**.

Nếu sửa một tham số trong mười giây nhưng phải khởi động lại cả chuỗi dịch vụ mất nhiều công, vòng thử chưa chắc nhanh. Nếu có thể chạy nhiều test nhưng không đưa được thay đổi vào bản chơi trên thiết bị đích, nhóm cũng chưa trả lời được câu hỏi trải nghiệm.

### Chi phí nào nên ghi nhận?

| Nhóm chi phí | Điều nên quan sát trong dự án |
| --- | --- |
| Tạo lập | Các cấu trúc cần viết trước khi có hành vi có thể thử |
| Nhận thức | Các tên, quan hệ và thứ tự phải hiểu để sửa đúng một việc |
| Thay đổi | Phạm vi sửa và các giả định cần cập nhật cùng nhau |
| Kiểm chứng | Ca nào tự động, ca nào cần engine, thiết bị hoặc người chơi |
| Vận hành | Cách chạy, nạp tài nguyên, khởi tạo phiên, đóng và khôi phục |
| Chi phí bỏ đi | Phần nền tảng còn phải bảo trì dù giả thuyết sản phẩm bị bác bỏ |

Các mục này không tạo thành một công thức điểm số phổ quát. Một lỗi cấp thưởng trùng có thể làm hỏng toàn bộ dữ liệu quan sát, trong khi thêm vài phút khởi động chỉ làm chậm một phiên. Trước hết phải thỏa điều kiện đúng và an toàn của phép thử, rồi mới so công sức.

### Hai kiểu “để sau” khác nhau

- **Trì hoãn một quyết định có thể đảo lại:** chưa tạo hệ thống plugin vì hiện chỉ có một cách hiển thị; giữ lời gọi trình bày trong một hàm để khi cần có chỗ thay.
- **Bỏ mặc rủi ro đang hiện hữu:** cho callback hoạt ảnh sửa điểm vì “sau này mới tách”, trong khi nhóm đang cần so hai tốc độ hoạt ảnh. Điều này làm hai cấu hình không còn cùng luật.

Mục đích không phải trì hoãn tất cả. Ta trì hoãn những cơ chế chưa có ích, nhưng phải làm rõ các dữ kiện mà kết luận của vòng thử đang dựa vào.

## 3. Chọn một tập ranh giới, không chọn một cấp bậc danh giá

Có thể dùng các phương án dưới đây như những cấu hình để thảo luận. Chúng không phải thang trưởng thành mà game nào cũng phải leo lên.

| Phương án | Khi có thể phù hợp | Chi phí và dấu hiệu cần xem lại |
| --- | --- | --- |
| Một script làm đầu mối trong một scene | Thử một tương tác ngắn, một người sửa, ít trạng thái | Phải giữ quyền sửa rõ; xem lại khi UI, luật và tài nguyên cùng đổi trong một hàm |
| Một tệp với các khối dữ liệu, luật và adapter tách rõ | Phép thử nhỏ nhưng cần chạy luật bằng dữ liệu và đổi thông báo | Chưa hỗ trợ cộng tác theo nhiều tệp; xem lại khi nhiều người hay sửa cùng vùng |
| Một số module theo trách nhiệm | Có nhiều adapter, nhiều nơi dùng chung luật hoặc nhóm cần chia quyền sửa | Cần API, điểm nối và cách chạy test/module nhất quán |
| Component theo miền hoặc biến thể | Có nhiều tổ hợp khả năng thật, một lớp đang gánh nhiều miền độc lập | Có thêm khởi tạo, giao tiếp và vòng đời; không tự động đồng nghĩa với ECS |
| ECS, job, pipeline riêng | Dữ liệu/thứ tự xử lý hoặc tải thật tạo nhu cầu đã đo | Cần mô hình query, quyền ghi, thay đổi cấu trúc và công cụ chẩn đoán; không chọn chỉ vì “game sẽ lớn” |

Một nguyên mẫu trong engine có thể dùng component có sẵn của engine nhưng vẫn chỉ cần vài script. Không cần xây một container dịch vụ mới chỉ để được gọi là “dependency injection”; truyền trực tiếp một hàm hoặc tham chiếu khi khởi tạo đã có thể làm rõ phụ thuộc. Tương tự, một sự kiện nội bộ cho HUD không kéo theo nhu cầu bus toàn cục cho mọi hệ thống.

### Ranh giới tối thiểu thường đáng cân nhắc

Không phải nguyên mẫu nào cũng cần tách thành tệp riêng, nhưng nên làm rõ:

- **Dữ liệu luật:** trạng thái nào quyết định thắng, thua, điểm hoặc quyền hành động.
- **Trình bày:** đọc trạng thái nào và nhận thông tin kết quả nào, không tự cấp lại hệ quả.
- **Phiên và vòng đời:** ai tạo trạng thái mới, ai đóng đường nhận lệnh cũ.
- **Đầu vào bên ngoài:** tham số, tài nguyên hoặc kết quả tải cần được kiểm tra ở đâu.
- **Giả định thời gian:** theo lượt, theo tick hay theo thời gian thực; có pause hay không.

Trong nguyên mẫu kỹ thuật thuần dựng hình, dữ liệu luật có thể rất ít, còn đường đo GPU và cấu hình thiết bị mới là ranh giới quan trọng nhất. Vì vậy danh sách này là gợi ý đặt câu hỏi, không phải yêu cầu dựng năm lớp cho mọi dự án.

### Đừng mở rộng phạm vi một cách ngầm định

“Tách được hàm luật” không chứng minh mô hình đã sẵn sàng cho nhiều người chơi. Chơi qua mạng còn liên quan đến quyền xác nhận, danh tính, thứ tự, độ trễ và dữ liệu được phép chia sẻ. “Có sự kiện” cũng không chứng minh khả năng phát lại đầy đủ; kết quả có tái lập hay không còn phụ thuộc đầu vào, seed, phiên bản luật và đồng hồ.

Nếu một trong những điều đó trở thành mục tiêu mới, hãy ghi rõ đây là một quyết định kiến trúc mới. Không quảng cáo một đường nối nhỏ như bảo đảm cho mọi tình huống tương lai.

## 4. Dùng thay đổi thử để quyết định giữ, tách hay bỏ

Đánh giá kiến trúc bằng một sơ đồ tĩnh thường bỏ sót công việc thực. Hãy chọn hai hoặc ba thay đổi gần với vòng thử kế tiếp, rồi ghi lại đường đi của chúng.

Ví dụ với game mang đèn về trạm:

| Thay đổi thử | Điều muốn kiểm tra | Dấu hiệu không đạt |
| --- | --- | --- |
| Đổi ngân sách từ 6 thành 7 lượt | Thông số có một nguồn chuẩn; luật vẫn cùng hợp đồng | Có nhiều hằng số lượt trong logic, HUD và test không được đặt tên |
| Thay văn bản bằng một bộ render thu thập snapshot | Trình bày có thể thay mà không sửa luật | Test cần giả lập toàn bộ scene chỉ để tính điểm |
| Bắt đầu hai phiên độc lập | Không có điểm/số lượt toàn cục bị chia sẻ nhầm | Chơi ở phiên A làm HUD hoặc dữ liệu phiên B đổi |
| Đóng phiên rồi gọi lại callback cũ | Quyền dùng trạng thái gắn với vòng đời | Callback cũ vẫn cấp điểm hoặc ghi vào phiên mới |
| Đổi một luật thật: giao hàng ở hai trạm khác nhau | Nhận biết giới hạn của mô hình hiện tại | Chỉ thêm `if` ở UI mà không sửa trạng thái và ca kiểm tra |

Bốn dòng đầu có thể nằm trong phép thử nhỏ của bài. Dòng cuối là **tín hiệu xem lại**, không phải việc cần triển khai trước. Khi nó chưa có trong vòng thử, ghi rõ rằng mã chỉ có một trạm và một vật phẩm giúp tránh suy đoán quá mức.

```mermaid
flowchart TD
    A["Chốt câu hỏi và bản thử"] --> B["Liệt kê thay đổi gần nhất"]
    B --> C["Chọn ranh giới tối thiểu"]
    C --> D["Tạo một đường chơi đầu-cuối"]
    D --> E["Chạy thay đổi thử và ca hồi quy"]
    E --> F{"Bảo vệ được phép thử?"}
    F -->|"Chưa"| G["Sửa ranh giới gây lỗi"]
    G --> D
    F -->|"Có"| H{"Có chi phí lặp lại đáng kể?"}
    H -->|"Có bằng chứng"| I["Tách hoặc thay cấu trúc có mục tiêu"]
    I --> E
    H -->|"Chưa"| J["Giữ cấu trúc và thu bằng chứng chơi"]
    J --> K["Ghi quyết định và điều kiện xem lại"]
    K --> B
```

### Đặt giới hạn cho công việc kiến trúc

Trước khi thử một giải pháp phức tạp hơn, chốt đầu ra và ngân sách cho nó. Ví dụ: “Trong tối đa hai giờ của nhóm, chứng minh có thể thay renderer mà test luật không đổi; nếu cần viết bộ đăng ký/plugin dùng chung thì dừng nhánh đó và quay về lời gọi trực tiếp”. Hai giờ ở đây là ví dụ chính sách của nhóm, không phải chuẩn ngành.

Kết quả của phép thử có thể là giữ nguyên, tách một module nhỏ, hoặc bỏ phần kiến trúc chưa dùng. Một giải pháp bị loại vẫn tạo ra thông tin nếu nhóm ghi đúng lý do. Không cần biến mọi nhánh thử thành một framework được giữ lại.

## 5. Ví dụ hoàn chỉnh: nguyên mẫu “Đèn về trạm”

### 5.1. Bối cảnh và hợp đồng luật

Nhóm đang thử quyết định **đi lấy đèn rồi trở về trong ngân sách hữu hạn**. Nguyên mẫu dùng đường thẳng bốn ô `0, 1, 2, 3`. Trạm giao ở ô 0, đèn ở ô 2, nhân vật xuất phát ở ô 0 và có 6 lượt.

Các lệnh:

- `right` hoặc `left`: đi một ô nếu không ra ngoài đường.
- `pick`: nhặt nếu đang ở ô đèn và đèn còn trên đất.
- `deliver`: giao nếu đang ở trạm và đang mang đèn.

Một lệnh được chấp nhận tiêu một lượt. Lệnh sai tên hoặc không thỏa điều kiện không đổi trạng thái, không tiêu lượt. Giao hợp lệ thắng ngay và nhận đúng một điểm, kể cả khi đó là lượt cuối. Hết lượt mà chưa giao thì thua. Sau thắng hoặc thua, các lệnh gameplay không còn được nhận.

Chơi lại là **tạo một phiên mới**, không sửa nhiều biến rời rạc trên phiên cũ. Mô hình trong bài không có di chuyển theo thời gian thực, đồ họa, âm thanh, lưu đĩa, vật phẩm thứ hai hay mạng. Nó chứng minh đường luật và ranh giới trình bày có thể kiểm tra; chưa chứng minh cảm giác điều khiển trong một engine.

### 5.2. Quyết định kiến trúc của vòng thử

Chọn một tệp JavaScript chạy bằng Node với ba phần:

| Phần | Quyền quyết định | Không được làm |
| --- | --- | --- |
| `step` và trạng thái | Kiểm tra lệnh, tiêu lượt, đổi vật phẩm, chốt kết quả | In màn hình, chờ callback trình bày hoặc đọc biến toàn cục |
| `createSession` | Giữ một trạng thái, cung cấp snapshot, đóng phiên, chặn gọi lồng | Cho người xem giữ tham chiếu có thể sửa trạng thái nội bộ |
| Điểm vào demo/CLI | Ánh xạ dòng nhập thành lệnh và trình bày snapshot/kết quả | Cấp điểm theo câu thông báo hoặc sửa số lượt trực tiếp |

Chưa tạo interface cho từng câu lệnh, service locator, event bus hay ECS. Một renderer và một hàm nhận danh sách sự kiện được truyền trực tiếp vào phiên. Tên sự kiện dùng để quan sát kết quả; không có một hàng chờ ngầm tiếp tục sửa luật sau khi `step` trả về.

### 5.3. Mã tự chứa

Lưu mã sau thành `architecture-prototype.cjs` trong thư mục thực hành riêng. Cần một bản Node.js đang được hỗ trợ có module `node:assert/strict`. Không cần package ngoài, engine hoặc tài nguyên tải về.

Chạy `node architecture-prototype.cjs` để thực hiện kiểm tra và in dấu vết mẫu. Chạy `node architecture-prototype.cjs --play` để chơi bằng dòng lệnh; nhập `restart` để bắt đầu lại, `quit` để thoát. Các lệnh thực hành này dành cho người học; không cần tạo tệp nào trong kho nội dung để đọc bài.

```javascript
'use strict';
const assert = require('node:assert/strict');

function configOf(input = {}) {
  if (input === null || typeof input !== 'object' || Array.isArray(input)) {
    throw new TypeError('Config must be an object');
  }
  const c = { size: 4, pickup: 2, budget: 6, ...input };
  if (Object.keys(c).some(k => !['size', 'pickup', 'budget'].includes(k)) ||
      !Number.isSafeInteger(c.size) || c.size < 2 || c.size > 20 ||
      !Number.isSafeInteger(c.pickup) || c.pickup < 1 || c.pickup >= c.size ||
      !Number.isSafeInteger(c.budget) || c.budget < 1 || c.budget > 100) {
    throw new TypeError('Invalid config');
  }
  return Object.freeze(c);
}

function initial(c) {
  return Object.freeze({
    position: 0, remaining: c.budget,
    item: 'ground', phase: 'playing', score: 0
  });
}

function checkState(s, c) {
  assert.ok(Number.isSafeInteger(s.position) && s.position >= 0 && s.position < c.size);
  assert.ok(Number.isSafeInteger(s.remaining) && s.remaining >= 0 && s.remaining <= c.budget);
  assert.ok(['ground', 'carried', 'delivered'].includes(s.item));
  assert.ok(['playing', 'won', 'lost'].includes(s.phase));
  assert.ok(s.score === 0 || s.score === 1);
  if (s.phase === 'won') {
    assert.equal(s.item, 'delivered');
    assert.equal(s.position, 0);
    assert.equal(s.score, 1);
  } else {
    assert.notEqual(s.item, 'delivered');
    assert.equal(s.score, 0);
    if (s.phase === 'playing') assert.ok(s.remaining > 0);
    if (s.phase === 'lost') assert.equal(s.remaining, 0);
  }
}

function frozenEvents(events) {
  return Object.freeze(events.map(e => Object.freeze({ ...e })));
}

function reject(state, reason) {
  return Object.freeze({
    accepted: false, reason, state, events: frozenEvents([])
  });
}

function step(state, command, c) {
  checkState(state, c);
  if (state.phase !== 'playing') return reject(state, 'finished');
  if (!['left', 'right', 'pick', 'deliver'].includes(command)) {
    return reject(state, 'unknown-command');
  }
  const next = { ...state };
  const events = [];
  if (command === 'left' || command === 'right') {
    const target = state.position + (command === 'left' ? -1 : 1);
    if (target < 0 || target >= c.size) return reject(state, 'outside');
    next.position = target;
    events.push({ type: 'Moved', position: target });
  } else if (command === 'pick') {
    if (state.position !== c.pickup || state.item !== 'ground') {
      return reject(state, 'nothing-to-pick');
    }
    next.item = 'carried';
    events.push({ type: 'Picked' });
  } else {
    if (state.position !== 0 || state.item !== 'carried') {
      return reject(state, 'cannot-deliver');
    }
    next.item = 'delivered';
    next.score = 1;
    events.push({ type: 'Delivered', score: 1 });
  }
  next.remaining -= 1;
  if (next.item === 'delivered') next.phase = 'won';
  else if (next.remaining === 0) next.phase = 'lost';
  if (next.phase !== 'playing') events.push({ type: 'Ended', phase: next.phase });
  checkState(next, c);
  return Object.freeze({
    accepted: true, reason: 'ok',
    state: Object.freeze(next), events: frozenEvents(events)
  });
}

function createSession(input = {}, ports = {}) {
  const c = configOf(input);
  const render = ports.render ?? (() => {});
  const onEvents = ports.onEvents ?? (() => {});
  if (typeof render !== 'function' || typeof onEvents !== 'function') {
    throw new TypeError('Ports must be functions');
  }
  let state = initial(c);
  let closed = false;
  let busy = false;
  function snapshot() { return Object.freeze({ ...state }); }
  return Object.freeze({
    snapshot,
    dispatch(command) {
      if (closed) return reject(snapshot(), 'closed');
      if (busy) return reject(snapshot(), 'reentrant');
      busy = true;
      try {
        const result = step(state, command, c);
        state = result.state;
        const warnings = [];
        // Trình bày lỗi không được hoàn tác một lệnh luật đã chấp nhận.
        try { render(snapshot(), result.reason); }
        catch { warnings.push('render-failed'); }
        try { onEvents(result.events); }
        catch { warnings.push('events-port-failed'); }
        return Object.freeze({
          ...result, state: snapshot(), warnings: Object.freeze(warnings)
        });
      } finally {
        busy = false;
      }
    },
    close() { closed = true; }
  });
}

const winning = ['right', 'right', 'pick', 'left', 'left', 'deliver'];
function playAll(session, commands) {
  return commands.map(command => session.dispatch(command));
}

function selfTest() {
  const c = configOf();
  const start = initial(c);
  for (const command of ['left', 'pick', 'deliver', 'dance', null]) {
    const r = step(start, command, c);
    assert.equal(r.accepted, false);
    assert.strictEqual(r.state, start);
    assert.equal(r.events.length, 0);
  }
  const run = createSession();
  const trace = playAll(run, winning);
  assert.deepEqual(trace.map(r => r.state.remaining), [5, 4, 3, 2, 1, 0]);
  assert.deepEqual(run.snapshot(), {
    position: 0, remaining: 0, item: 'delivered', phase: 'won', score: 1
  });
  assert.equal(run.dispatch('deliver').reason, 'finished');
  assert.equal(run.snapshot().score, 1);
  const short = createSession({ budget: 5 });
  playAll(short, winning);
  assert.equal(short.snapshot().phase, 'lost');
  assert.equal(short.snapshot().item, 'carried');
  const a = createSession();
  const b = createSession();
  a.dispatch('right');
  assert.equal(b.snapshot().position, 0);
  const oldInput = command => a.dispatch(command);
  a.close();
  assert.equal(oldInput('right').reason, 'closed');
  assert.equal(b.snapshot().remaining, 6);
  const badView = createSession({}, { render() { throw new Error('screen'); } });
  assert.deepEqual(badView.dispatch('right').warnings, ['render-failed']);
  assert.equal(badView.snapshot().position, 1);
  let nested;
  const guarded = createSession({}, {
    render() { nested = guarded.dispatch('right'); }
  });
  guarded.dispatch('right');
  assert.equal(nested.reason, 'reentrant');
  assert.equal(guarded.snapshot().position, 1);
  assert.throws(() => configOf({ budget: 0 }), TypeError);
  assert.throws(() => configOf({ pickup: 4 }), TypeError);
  assert.throws(() => configOf({ unused: true }), TypeError);
  console.log('SELF_TEST PASS');
}

function renderText(s, reason = 'start') {
  console.log(`x=${s.position} turns=${s.remaining} item=${s.item} phase=${s.phase} score=${s.score} (${reason})`);
}

function demo() {
  console.log('DEMO');
  const session = createSession({}, { render: renderText });
  renderText(session.snapshot());
  playAll(session, winning);
  session.close();
}

async function interactive() {
  const readline = require('node:readline/promises');
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
  let session = createSession({}, { render: renderText });
  console.log('left | right | pick | deliver | restart | quit');
  renderText(session.snapshot());
  try {
    for await (const line of rl) {
      const command = line.trim().toLowerCase();
      if (command === 'quit') break;
      if (command === 'restart') {
        session.close();
        session = createSession({}, { render: renderText });
        renderText(session.snapshot());
      } else {
        session.dispatch(command);
      }
    }
  } finally {
    session.close();
    rl.close();
  }
}

selfTest();
if (process.argv.includes('--play')) {
  interactive().catch(error => { console.error(error.message); process.exitCode = 1; });
} else {
  demo();
}
```

### 5.4. Dấu vết và điều đã được kiểm tra

Sau dòng `SELF_TEST PASS`, demo có các mốc sau:

| Sau lệnh | Vị trí | Lượt còn | Vật phẩm | Kết quả | Điểm |
| --- | ---: | ---: | --- | --- | ---: |
| Bắt đầu | 0 | 6 | `ground` | `playing` | 0 |
| `right` | 1 | 5 | `ground` | `playing` | 0 |
| `right` | 2 | 4 | `ground` | `playing` | 0 |
| `pick` | 2 | 3 | `carried` | `playing` | 0 |
| `left` | 1 | 2 | `carried` | `playing` | 0 |
| `left` | 0 | 1 | `carried` | `playing` | 0 |
| `deliver` | 0 | 0 | `delivered` | `won` | 1 |

Với `budget: 5`, năm lệnh hợp lệ đầu tiên dùng hết lượt ở ô 0 khi đang mang đèn. Phiên chuyển `lost`; lệnh giao tiếp theo bị từ chối. Validator chấp nhận cấu hình này vì nó kiểm tra miền giá trị, **không chứng minh màn có lời giải**. Nếu mục tiêu sản phẩm yêu cầu mọi bản thử đều thắng được, cần một gate nội dung riêng: trong mô hình hiện tại, đường ngắn nhất cần `2 × pickup + 2` lệnh. Không nên giấu quy tắc ấy trong renderer.

Một vài điểm thiết kế đáng giữ trong vòng thử:

1. **Một nguồn chốt kết quả.** `step` xác nhận giao rồi mới xét hết lượt, vì hợp đồng cho phép thắng ở lượt cuối. Không có callback âm thanh hoặc hoạt ảnh cấp lại điểm.
2. **Snapshot tách quyền sở hữu.** Người xem nhận một object phẳng bị đóng băng, không được gán lại số lượt. Nếu sau này trạng thái có mảng/object lồng, cách sao chép nông này không còn đủ; phải thiết kế bản sao hoặc dữ liệu bất biến tương ứng.
3. **Cấu hình theo phiên.** `configOf` tạo object mới trước khi đóng băng; sửa object đầu vào sau đó không đổi ngân sách đang chơi. Đổi thông số cho vòng thử tiếp theo bằng phiên mới giúp dấu vết có thể giải thích.
4. **Phụ thuộc được truyền tại một chỗ.** Có thể thay `renderText` bằng hàm lưu snapshot để kiểm tra mà không sửa `step`. Chưa có nhu cầu tra dịch vụ động theo chuỗi ký tự.
5. **Đóng đường vào cũ.** `close` không tạo phiên mới; nó làm phiên cũ từ chối các lời gọi sau đó. Composition root phải đóng bản cũ rồi giữ tham chiếu bản mới. Một callback còn trỏ bản cũ không được chuyển ngầm sang bản mới.
6. **Lỗi trình bày không được biến luật thành hai lần thực thi.** Phiên đã đi sang ô 1 dù renderer ném lỗi. Kết quả chứa cảnh báo; adapter nên ghi chẩn đoán hoặc tái dựng từ snapshot, không gửi lại lệnh `right` để “thử vẽ lại”.

`busy` giải quyết riêng trường hợp observer gọi lồng `dispatch` đồng bộ trong cùng một lần xử lý. Nó không phải cơ chế chống mọi lệnh trùng: hai lời gọi `right` hợp lệ liên tiếp vẫn là hai hành động theo luật của bản này. Nếu thêm transport hoặc yêu cầu có mã, chính sách chống trùng phải được đặc tả riêng, không suy ra từ cờ `busy`.

Mẫu không giữ danh sách listener, không tạo timer và không phát âm thanh. Vì vậy `close` chỉ cần khóa đường nhận lệnh trong phạm vi mẫu. Trong một game có input callback được đăng ký với engine, timer hoặc tác vụ tải đang chờ, người sở hữu còn phải tháo đăng ký/hủy công việc hoặc kiểm tra token phiên theo hợp đồng của từng API. Chỉ chép một cờ `closed` vào mọi nơi không tự bảo đảm cleanup.

### 5.5. Giới hạn chứng cứ và hướng mở rộng nhỏ nhất

Kiểm tra tự động ở đây bảo vệ các chuyển trạng thái, cách ly phiên và việc trình bày không quyết định điểm. Nó không đo frame time, không xác nhận input trên tay cầm và không chứng minh người chơi thấy cơ chế hấp dẫn. Muốn trả lời các câu hỏi ấy phải ghép đường chơi vào môi trường tương ứng và thử với nhiệm vụ cụ thể.

Nếu vòng thử tới chỉ cần thay chữ và ngân sách, giữ một tệp có thể là lựa chọn hợp lý. Nếu có một bản CLI và một bản engine cùng dùng luật, có thể tách `configOf`, `initial`, `checkState`, `step` sang module luật; hai adapter phụ thuộc module đó. Việc tách không cần đổi hợp đồng lệnh để đạt được mục tiêu.

Nếu xuất hiện nhiều vật phẩm, bản đồ nhánh hoặc nhiều người mang hàng, chưa nên thay chuỗi `item` bằng một interface tổng quát một cách tự động. Trước tiên viết các bất biến mới: vật phẩm thuộc ai, giao ở đâu, có tranh chấp không, đầu vào được xác nhận theo thứ tự nào. Những câu trả lời ấy mới quyết định biểu diễn và ranh giới.

## 6. Ghi quyết định để biết khi nào phải xem lại

Một ghi chú quyết định ngắn giúp người khác hiểu vì sao nhóm chưa dùng một cơ chế lớn hơn. Không cần biến nó thành một tài liệu quy trình nặng nề.

Ví dụ hồ sơ của nguyên mẫu trên:

| Mục | Nội dung |
| --- | --- |
| Câu hỏi | Người chơi có lập kế hoạch đi–về theo lượt không? |
| Phạm vi | Một người, một đèn, một trạm, theo lượt; một vòng thử ngắn |
| Lựa chọn | Một tệp; lõi luật thuần; session closure; renderer truyền trực tiếp |
| Lý do | Cần thay ngân sách và trình bày, chưa cần nhiều kiểu thực thể hoặc mạng |
| Bằng chứng | Dấu vết mẫu, ca từ chối, phiên độc lập, callback cũ sau đóng, observer lỗi |
| Chưa kiểm chứng | Trải nghiệm thật, engine, thiết bị đầu vào và chi phí renderer |
| Điều kiện xem lại | Hai adapter cùng dùng luật; người thứ hai hay sửa cùng vùng; thêm nhiều chủ sở hữu vật phẩm |
| Phần bỏ được | Renderer văn bản và dữ liệu demo; không hứa giữ API thử nghiệm này như SDK |

### Dùng chi phí quan sát, không dùng dự đoán giả chính xác

Có thể ghi thời gian từ yêu cầu đổi ngân sách đến bản chạy qua ca cũ, số lần phải tìm cùng một hằng số và lỗi đã phát hiện. Không nên quy đổi “giảm ba lời gọi” thành tiết kiệm một giờ nếu chưa đo. Cũng không kết luận bản nhiều module chậm hơn runtime chỉ vì nó có nhiều tệp; cần đo phần thực thi liên quan trên cấu hình mục tiêu.

Một phép so sánh nhỏ có thể dùng cùng ba thay đổi thử cho hai nhánh kiến trúc. Giữ cùng yêu cầu, cùng phép kiểm tra và ghi lại việc người thực hiện đã quen nhánh nào. Nếu nhánh B được làm sau khi đã hiểu bài toán ở nhánh A, thời gian thấp hơn có thể do học được vấn đề, không chỉ do cấu trúc.

Khi hai phương án đều qua gate và chưa có khác biệt công sức đáng tin, lựa chọn ít cơ chế phải bảo trì hơn thường là điểm xuất phát có thể giải thích. Đây là phán đoán theo phạm vi hiện tại, không phải định luật rằng ít class luôn tốt hơn.

### Chuyển từ nguyên mẫu sang sản phẩm là một quyết định riêng

Không cần xóa sạch mọi mã nguyên mẫu chỉ vì nó mang nhãn “prototype”. Cũng không nên giữ lại chỉ vì đã tốn công viết. Đánh giá từng phần theo yêu cầu mới:

- Đặc tả luật và các dấu vết đã xác minh có thể trở thành bộ hồi quy.
- Dữ liệu người thử chỉ có giá trị trong điều kiện đã thu; giữ được trace không làm mẫu nhỏ trở thành nghiên cứu đại diện.
- Adapter văn bản có thể bỏ khi bản engine thay thế nó.
- Cấu hình, lưu trữ, mạng và tài nguyên cần được kiểm tra lại theo yêu cầu phát hành nếu chúng chưa nằm trong bản thử.
- Những API nội bộ đã bị người khác dùng như hợp đồng cần một kế hoạch đổi, không thể giả định “đây là mã thử nên sửa gì cũng được”.

Một bản mẫu nhỏ đáng tin là nơi nhóm hiểu rõ cái gì được giản lược. Một bản nhỏ nguy hiểm là nơi không ai biết các giả định đang nằm ở đâu.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc kết luận sai | Hệ quả có thể thấy | Hướng sửa gắn với bằng chứng |
| --- | --- | --- |
| “Chỉ là prototype” nên nút nhặt tự tăng điểm | Đổi UI làm thay luật; số lần nhận thưởng không còn đáng tin | Để một đường luật xác nhận vật phẩm và điểm; thử nhấn lại sau kết thúc |
| Làm sẵn bus, plugin, pooling và ECS cho mọi khả năng | Nhiều công việc nền trước khi có bản chơi; khó xác định phần nào cần thiết | Ghi thay đổi gần nhất mà từng cơ chế phục vụ; bỏ hoặc hoãn cơ chế không có việc cụ thể |
| Dùng một singleton giữ mọi trạng thái để tránh truyền tham chiếu | Hai phiên hoặc hai bài test tác động lẫn nhau | Chốt scope; tạo dữ liệu phiên trong factory; chạy hai phiên xen kẽ |
| Chỉ tách file mà không tách quyền sửa | Cùng trạng thái vẫn bị nhiều callback thay đổi | Vẽ đường ghi dữ liệu, không chỉ sơ đồ import; giới hạn ai được gọi chuyển trạng thái |
| Mọi khác biệt đều là config | Dữ liệu biến thành ngôn ngữ script khó kiểm tra; điều kiện ẩn trong chuỗi | Tham số hóa lựa chọn trong hợp đồng hiện có; luật mới cần mô hình và phép kiểm tra mới |
| Chọn ECS hoặc nhiều luồng để xử lý độ trễ chưa đo | Tăng khó khăn quan sát mà chưa biết nút thắt | Thu trace hoặc profile cho tình huống đại diện; phân biệt độ trễ input, mô phỏng và render |
| Viết lại hoàn toàn khi thêm renderer thứ hai | Mất bộ kiểm tra và mang lỗi luật sang bản mới | Tách adapter tại đường đã có; dùng cùng dấu vết để kiểm tra sau thay đổi |
| Đồng nhất “test tự động xanh” với “đủ để thử cùng người chơi” | Có thể thiếu đường nhập, thông báo, reset hoặc bản xuất hoạt động | Giữ cổng chạy đầu-cuối trong môi trường mục tiêu bên cạnh test luật |

Đặc biệt, một ranh giới “sạch” nhưng đòi mọi người học quá nhiều lớp trung gian có thể đi ngược mục đích giảm lượng ngữ cảnh cần hiểu. Hãy để một người khác tìm đường từ thao tác tới kết quả và giải thích lại bằng lời của họ; chỗ họ phải đoán thường đáng xem hơn một tranh luận tên pattern.

## Bài thực hành

### Bài 1. Chọn phần cần làm trước

Một nhóm hai người có ba ngày để thử game 2D một màn, một nhân vật, không lưu tiến độ. Ngày kế tiếp cần đổi hai mức tốc độ, so hai cách phản hồi nhặt đèn và cho chơi lại mười lần. Các đề xuất gồm: bộ plugin cho mọi thể loại, tham số tốc độ theo phiên, một nguồn cấp điểm, nút reset có dọn đăng ký input, và hệ thống mạng dự phòng.

Hãy lập bảng **làm trong vòng này / hoãn / cần thêm dữ kiện** cho năm đề xuất, nêu rủi ro mà mỗi quyết định bảo vệ. Đầu ra cần có hai ca kiểm tra đầu-cuối và một điều kiện xem lại kiến trúc. Không được chỉ chọn theo số ngày hoặc độ ngắn của tên công việc.

### Bài 2. Dự đoán dấu vết mà không đổi mã

Dùng cấu hình mặc định và API trong ví dụ. Tạo hai phiên A, B. Gửi theo thứ tự:

1. A: `right`.
2. A: `pick`.
3. B: `left`.
4. Đóng A.
5. Gọi callback còn giữ A với lệnh `right`.
6. B: `right`, `right`, `pick`, `left`, `left`, `deliver`.
7. B: `deliver` lần nữa.

Ghi vị trí, lượt, vật phẩm và kết quả của từng phiên sau các mốc. Phân biệt lý do từ chối bước 2, 3, 5 và 7. Giải thích vì sao callback cũ không được tự chuyển sang thao tác trên B.

### Bài 3. Tách đúng một ranh giới

Nhóm muốn giữ cùng luật “Đèn về trạm” nhưng thử hai đầu ra: văn bản cho người chơi và một danh sách snapshot cho phép kiểm tra tự động. Không thêm mạng, timer hay vật phẩm.

Hãy chỉ ra phần mã được dùng chung, giao diện tối thiểu cho hai đầu ra và nơi nối chúng. Đề xuất ba assertion chứng minh đổi renderer không đổi kết quả. Sau đó nêu một thay đổi yêu cầu mà chỉ thay renderer sẽ không giải quyết được, cùng câu hỏi về dữ liệu phải trả lời trước khi sửa.

### Bài 4. Chọn mức tách khi phép thử đã đổi

Nguyên mẫu giả định “Hạt vào giỏ” có một người, một vật phẩm và bốn lượt. Bản mới phải có hai đầu ra dùng **cùng luật**: CLI để chạy dấu vết tự động và HUD trong engine để quan sát người chơi. Hiện HUD và callback hoạt ảnh đều gọi `addScore`; một lần giao đôi lúc cộng hai điểm. Nhóm còn **6 giờ công tổng cộng**, không phải sáu giờ lịch cho mỗi người. Các ước lượng sau là dữ kiện giả định của bài:

| Công việc | Giờ công | Đầu ra |
| --- | ---: | --- |
| A. Tách lõi luật và factory phiên thành module dùng chung | 2 | Một nơi xác nhận giao, snapshot và đóng phiên |
| B. Nối CLI và HUD qua các hàm được truyền khi khởi tạo | 1 | Hai adapter gọi cùng lõi |
| C. Thêm hồi quy giao lần cuối, giao trùng và callback phiên cũ | 1 | Ca kiểm tra tự động có kết quả cụ thể |
| D. Chạy đường nhập–chơi–chơi lại trên bản engine cần thử | 1 | Bằng chứng đầu-cuối, không chỉ test lõi |
| E. Viết bus plugin để thay mọi hệ thống theo tên | 4 | Cơ chế chưa có người dùng trong vòng thử |
| F. Thêm lưu tiến độ lên máy chủ | 3 | Tính năng chưa thuộc câu hỏi hiện tại |

Nộp: (1) tập công việc chọn và ngân sách còn lại; (2) sơ đồ phụ thuộc bằng lời tối đa bốn dòng; (3) bảng ít nhất ba điều kiện nghiệm thu, gồm xử lý renderer lỗi sau khi luật đã giao thành công; (4) một điều kiện xem lại và một nhánh nếu công việc A vượt ước lượng thêm 2 giờ công. Không cắt cổng đúng luật hoặc cổng bản chơi rồi gọi kế hoạch là “đã xong”.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Một phân loại có căn cứ:

| Đề xuất | Quyết định | Vì sao |
| --- | --- | --- |
| Plugin cho mọi thể loại | Hoãn | Chưa có người dùng thứ hai hoặc thay đổi thực tế cần cơ chế mở rộng ấy |
| Tham số tốc độ theo phiên | Làm | Hai cấu hình là đối tượng của phép thử; cần ghi cấu hình và tránh đổi giữa phiên không được nhận biết |
| Một nguồn cấp điểm | Làm | Bảo vệ việc hai loại phản hồi vẫn thực thi cùng luật, tránh callback cấp điểm lặp |
| Reset/dọn input | Làm | Mười lần chơi lại dễ lộ đăng ký trùng hoặc dữ liệu cũ; đây là yêu cầu hiện tại |
| Mạng dự phòng | Hoãn, trừ khi có thêm dữ kiện khác mục tiêu đã nêu | Không phục vụ phép thử một người; chỉ một callback “có thể bất đồng bộ” không tạo yêu cầu mạng |

Ca đầu-cuối thứ nhất: cùng chuỗi hành động hợp lệ ở hai cấu hình phản hồi đều cho cùng điểm và trạng thái, tắt một kênh phản hồi không làm mất vật phẩm. Ca thứ hai: reset mười lần rồi nhấn một lần chỉ tạo đúng một lệnh; vị trí, điểm và cấu hình mới đúng với phiên tương ứng. Điều kiện xem lại có thể là cần hai màn dùng chung luật nhưng khác dữ liệu, hoặc hai người thường sửa một script tới mức gây lỗi tích hợp. Cần ghi lại dấu vết, không mặc định điều đó chắc chắn xảy ra.

**Bài 2.** Sau bước 1, A ở ô 1, còn 5 lượt, đèn `ground`, đang chơi. B vẫn ở ô 0, còn 6. Bước 2 bị từ chối `nothing-to-pick`, A không đổi. Bước 3 bị từ chối `outside`, B không đổi. Đóng A không thay số lượt hay ép thắng/thua; nó chấm dứt quyền nhận lệnh. Bước 5 bị từ chối `closed`, A vẫn ở ô 1 và còn 5.

Ở bước 6, B đi qua sáu trạng thái trong bảng demo và thắng tại ô 0 với 0 lượt, đèn `delivered`, điểm 1. Bước 7 bị từ chối `finished`, không cấp thêm điểm. Callback giữ A thuộc đường vào của phiên A; tự chuyển nó sang B khiến sự kiện từ ngữ cảnh cũ thay đổi phiên người chơi đang dùng, làm mất ý nghĩa của việc đóng A.

**Bài 3.** Giữ `configOf`, `initial`, `checkState`, `step` và hợp đồng `createSession`; hai renderer nhận snapshot phẳng cùng lý do. Điểm nối là đối số `ports.render` của factory. Không cần một bộ tra renderer theo tên hoặc thay `step` thành nhiều lớp.

Ba assertion có thể là: (1) chạy cùng `winning` trên phiên có renderer văn bản và phiên thu snapshot cho hai snapshot cuối giống nhau; (2) renderer ném lỗi thì lệnh được chấp nhận vẫn chỉ tiêu một lượt và cảnh báo xuất hiện; (3) thử sửa snapshot trong renderer không làm thay đổi dữ liệu của phiên, rồi lệnh kế tiếp vẫn theo trạng thái hợp lệ. Do mã strict và snapshot bị đóng băng, phép gán sai có thể ném lỗi; renderer lỗi được phiên ghi nhận, không phải một cách sửa luật.

Thêm hai người tranh một đèn không giải quyết bằng đổi renderer. Cần trả lời ai sở hữu đèn, thứ tự chấp nhận hai lệnh và chính sách hòa/ưu tiên. Những quyết định ấy tác động trạng thái và luật trước khi tác động trình bày.

**Bài 4.** Chọn A + B + C + D = **5 giờ công**, còn **1 giờ công dự phòng**. Hoãn E và F: chúng chưa tạo bằng chứng cho hai đầu ra chung luật và sẽ vượt ngân sách khi cộng vào tập bắt buộc. Một module nhỏ ở đây có lý do cụ thể là hai runner dùng lại một luật; không phải vì nguyên mẫu đã đạt một số dòng nào đó.

Phụ thuộc: CLI → API phiên/lõi luật; HUD → cùng API; điểm nối khởi tạo truyền renderer vào factory; lõi không gọi CLI hoặc API engine. State phiên nằm trong factory và không dùng biến điểm toàn cục. Renderer nhận snapshot/kết quả, không sở hữu `addScore`.

| Ca nghiệm thu | Kết quả bắt buộc và lý do |
| --- | --- |
| Cùng cấu hình và chuỗi lệnh ở CLI/HUD | Snapshot cuối và điểm bằng nhau; thay adapter không được thay luật |
| Giao ở lượt cuối, rồi gọi giao lần nữa | Lần hợp lệ thắng và cấp đúng một điểm; lần sau bị từ chối, không tiêu thêm hay cấp lại |
| Luật đã giao thành công nhưng renderer ném lỗi | Giữ trạng thái thắng/điểm 1; báo chẩn đoán hoặc dựng lại từ snapshot, không gửi lại lệnh giao để thử vẽ |
| Chơi lại rồi callback còn giữ phiên cũ chạy | Phiên cũ từ chối; snapshot phiên mới giữ nguyên cho tới đầu vào mới hợp lệ |

Điều kiện xem lại có thể là có hai người cùng sửa một adapter, hoặc thêm nhiều vật phẩm có chủ sở hữu khác nhau. Khi ấy ghi va chạm/thay đổi thật, rồi đánh giá ranh giới liên quan, không tự triển khai bus vì có thêm một màn.

Nếu A mất 4 thay vì 2 giờ công, tập bắt buộc trở thành **7 giờ công**, vượt khả năng còn lại **1 giờ công**. Một nhánh hợp lệ là xin điều chỉnh mốc thử hoặc bổ sung một giờ công và giữ bốn đầu ra. Nếu không thể đổi mốc/nguồn lực, có thể hạ phạm vi phép thử hiện tại về chỉ CLI đã được nghiệm thu, ghi rõ **chưa đạt yêu cầu thử HUD trong engine** và không thu kết luận về trải nghiệm bản engine. Không được bỏ C/D nhưng vẫn báo đạt cả hai runner. Các tổng giờ không chứng minh lịch song song khả thi; A phải chốt API trước khi B tích hợp, C có thể chuẩn bị ca trước nhưng cần chạy lại sau tích hợp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tệp chứa ba trách nhiệm có hợp đồng rõ chưa chắc kém phù hợp hơn ba mươi tệp dùng chung một biến điểm?
2. Khi nào một cơ chế tổng quát hóa là đầu tư cho phép thử, thay vì công việc suy đoán?
3. `busy` trong ví dụ ngăn điều gì, và tại sao không nên quảng cáo nó như cơ chế chống mọi hành động trùng?
4. Nếu test luật đạt nhưng người thử không hiểu vì sao hết lượt, nhóm nên xem lại phần bằng chứng nào?
5. Vì sao `configOf({ budget: 5 })` hợp lệ chưa chứng minh màn chơi trong ví dụ có lời giải?
6. Khi chuyển từ nguyên mẫu sang sản phẩm, vì sao cả “giữ toàn bộ vì đã viết rồi” lẫn “xóa toàn bộ vì là prototype” đều thiếu căn cứ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Số tệp không phản ánh quyền ghi và lượng ngữ cảnh cần hiểu. Một tệp vẫn có thể cho thay renderer độc lập; nhiều tệp cùng sửa biến toàn cục vẫn khiến thay đổi lan rộng và khó cách ly phiên.
2. Khi có thay đổi gần nhất, người dùng hoặc phép kiểm chứng cụ thể cần khả năng ấy, và lợi ích được so với công sức thiết kế, chạy, hiểu, kiểm tra và dọn dẹp. Không phải cứ dùng lại hai dòng là cần một framework.
3. Nó ngăn gọi lồng đồng bộ vào phiên trong lúc phiên đang trình bày một kết quả. Hai lần gửi liên tiếp ngoài khoảng ấy vẫn là hai lệnh. Chính sách nhận biết cùng một yêu cầu qua transport cần dữ kiện và hợp đồng riêng.
4. Test chuyển trạng thái không đo khả năng hiểu phản hồi. Cần quan sát người chơi, thông báo, bộ đếm lượt, nguyên nhân kết thúc và đường học luật; chưa đủ cơ sở kết luận lõi luật sai hoặc engine quá chậm.
5. Validator chỉ kiểm tra miền cấu hình: số lượt là số nguyên trong giới hạn, không tìm một đường thắng. Với vật phẩm ở ô 2, đường ngắn nhất cần `2 × 2 + 2 = 6` lệnh, nên ngân sách 5 vẫn hợp lệ về kiểu/miền nhưng không đủ thắng. Nếu mọi màn bắt buộc có lời giải, thêm gate nội dung có căn cứ, không đổi renderer để che mất thất bại.
6. Chi phí đã bỏ ra không chứng minh mã còn phù hợp, còn nhãn prototype không chứng minh mã vô dụng. Đánh giá đặc tả, hồi quy, luật, adapter và giả định theo yêu cầu mới; có thể giữ dấu vết đã xác minh, bỏ renderer văn bản và kiểm tra lại mạng/lưu trữ nếu nay mới cần. API đã có người dùng còn cần kế hoạch thay đổi, kể cả khi ban đầu chỉ là thử nghiệm.

</details>

## Checklist nghiệm thu mức kiến trúc nguyên mẫu

- [ ] Nêu được quyết định sản phẩm mà bản thử phải cung cấp bằng chứng, cùng phạm vi chưa làm.
- [ ] Liệt kê các thay đổi gần nhất và giải thích ranh giới nào giúp thực hiện từng thay đổi.
- [ ] Chỉ có một đường luật được quyền chốt điểm, quyền sở hữu vật phẩm và kết quả phiên.
- [ ] Đổi renderer hoặc tắt hiệu ứng không làm đổi snapshot luật của cùng một dấu vết.
- [ ] Đầu vào bị từ chối không tiêu lượt, không cấp điểm và trả lý do có thể quan sát.
- [ ] Hai phiên xen kẽ không dùng chung nhầm trạng thái, cấu hình hoặc điểm.
- [ ] Chơi lại đóng phiên trước; callback giữ phiên cũ không tác động phiên mới.
- [ ] Lỗi renderer sau commit chỉ tạo cảnh báo/dựng lại, không kích hoạt lệnh luật lần hai.
- [ ] Ghi rõ phép kiểm tra tự động nào đã chạy và đường engine/thiết bị/người chơi nào còn chưa thử.
- [ ] Kế hoạch tính cả hồi quy, tích hợp, cleanup và bản chạy đầu-cuối, không chỉ chi phí chia module.
- [ ] Ghi quyết định giữ/tách/bỏ, phần có thể bỏ đi và tín hiệu cụ thể khiến nhóm xem lại.

## Ghi nhớ

Giữ ba điều trước khi mở thêm một tầng: **đang bảo vệ quyết định nào, bằng chứng nào cho thấy cần tầng ấy, và khi bỏ nó thì mất khả năng kiểm chứng gì**. Nếu chưa trả lời được, hãy tạo một đường chơi nhỏ có ranh giới rõ rồi thu thêm dữ kiện. Nếu đã thấy một ranh giới gây lỗi lặp lại, sửa đúng ranh giới thay vì dùng nhãn “nguyên mẫu” để trì hoãn mãi.

## Tài liệu tham khảo

- [Robert Nystrom — Architecture, Performance, and Games, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/architecture-performance-and-games.markdown): nguồn của tác giả để tra mối quan hệ giữa thay đổi, chi phí hiểu mã và mức đầu tư cho khả năng mở rộng; cấu hình và chương trình “Đèn về trạm” là ví dụ riêng của bài.
- [Robert Nystrom — Component, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/component.markdown): đối chiếu mục đích tách miền và chi phí lắp/nối component; không suy ra rằng mọi nguyên mẫu cần component riêng hay ECS.
- [Godot Engine — Scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html): ví dụ tài liệu engine về quan hệ scene, điểm vào, phụ thuộc và vòng đời. Nhánh `stable` có thể đổi; khi áp dụng vào dự án thật cần đối chiếu đúng bản engine đang dùng.
- [Node.js — Assert](https://nodejs.org/api/assert.html): tra strict assertions và so sánh dữ liệu dùng trong chương trình minh họa; các luật, ngưỡng cấu hình và ca kiểm tra của nguyên mẫu là thiết kế dạy học riêng.
