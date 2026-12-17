# Xây dựng nhịp độ, căng thẳng, khoảng nghỉ và cao trào

> Nhịp độ được tạo bởi cách trò chơi phân bố yêu cầu, thông tin và hệ quả theo thời gian, không chỉ bởi tốc độ di chuyển hay nhịp nhạc. Nguyên tắc cốt lõi là tạo sự tương phản có chủ đích: người chơi có cơ hội chuẩn bị, nhận ra áp lực đang tăng, thực hiện quyết định quan trọng và hiểu kết quả trước khi bước vào một chu kỳ mới.

## Mục tiêu học tập

- Phân biệt nhịp độ, độ khó, căng thẳng cảm nhận và chi phí xử lý của chương trình.
- Chuyển một ý đồ trải nghiệm thành các pha có điều kiện vào, điều kiện ra và giới hạn rõ ràng.
- Thiết kế khoảng nghỉ vẫn có ý nghĩa, không tước quyền điều khiển một cách không cần thiết.
- Xây dựng một bộ điều phối nhịp độ nhỏ, xử lý được hoàn thành sớm, hết hạn và tạm dừng.
- Lập kế hoạch chơi thử để đối chiếu nhịp dự kiến với những gì người chơi thực sự hiểu và cảm nhận.

## 1. Nhịp độ là cách yêu cầu thay đổi theo thời gian

Trong một nguyên mẫu game, hãy quan sát không chỉ người chơi **có làm được việc gì** mà còn **khi nào họ phải làm, có bao lâu để quyết định và sau đó được làm gì**. Cùng một thao tác gửi bưu kiện có thể xuất hiện trong bối cảnh rất khác nhau:

- Người chơi đứng ở trạm an toàn, đọc biểu tượng và chọn hướng gửi.
- Hai kiện cùng cần phân loại trong một khoảng thời gian đã được báo trước.
- Sau lần gửi cuối, hệ thống cho biết kết quả rồi cho người chơi xem lại các quyết định.

Ba tình huống dùng chung tập thao tác nhưng có nhịp khác nhau. Khác biệt đến từ mật độ yêu cầu, thời gian phản ứng, mức chưa biết, mức cam kết và quyền chủ động của người chơi.

### 1.1. Bốn khái niệm không nên gộp

| Khái niệm | Câu hỏi cần trả lời | Ví dụ quan sát được | Điều không thể tự suy ra |
| --- | --- | --- | --- |
| Nhịp độ | Yêu cầu và cơ hội hành động được phân bố như thế nào? | Có một đoạn đọc đường, một đoạn gửi nhanh, rồi một đoạn xem kết quả | Đoạn nhanh chắc chắn thú vị hơn đoạn chậm |
| Độ khó | Năng lực nào và mức chính xác nào cần để đạt mục tiêu? | Cửa sổ thao tác hẹp hơn hoặc bài toán cần nhiều bước suy luận hơn | Tăng độ khó luôn làm tăng cảm giác căng thẳng |
| Căng thẳng cảm nhận | Người chơi dự đoán và đánh giá hệ quả ra sao? | Người thử nói họ lo mất kiện khi gần hết giờ và giải thích được vì sao | Một thanh `intensity = 0.8` đo được trực tiếp cảm xúc của họ |
| Hiệu năng kỹ thuật | Máy mất bao nhiêu thời gian và tài nguyên để xử lý? | Khung hình bị chậm khi thêm hiệu ứng | Giật hình là một công cụ tăng căng thẳng hợp lệ |

Một người đã thuộc câu trả lời có thể thao tác rất nhanh mà không thấy căng thẳng. Người mới có thể thấy một câu đố không giới hạn thời gian gây áp lực vì chưa hiểu hệ quả. Vì vậy, hãy viết riêng **đặc tính hệ thống** và **giả thuyết trải nghiệm**, sau đó dùng chơi thử để nối hai phần.

### 1.2. Thời gian chờ không tự trở thành khoảng nghỉ

Màn tải dài, hoạt ảnh bắt buộc lặp lại và đường chạy trống có thể làm tốc độ sự kiện giảm nhưng chưa chắc cho người chơi hồi phục. Nếu họ đang chờ giao diện phản hồi, sợ mất tiến trình hoặc không biết bao giờ được hành động tiếp, sự gián đoạn ấy còn có thể làm trải nghiệm khó chịu hơn.

Một khoảng nghỉ được thiết kế phải có chức năng. Người chơi có thể dùng nó để xem lại mục tiêu, hiểu phần thưởng, chọn hướng, chuẩn bị vật dụng, thưởng thức môi trường hoặc tự quyết định bắt đầu đoạn tiếp. Không bắt buộc khoảng nghỉ nào cũng có mọi chức năng đó; phải chọn điều phù hợp với vòng chơi.

## 2. Tạo tương phản bằng nhiều trục, không chỉ bằng tốc độ

Trước khi vẽ một đường cong căng thẳng, hãy liệt kê những biến mà nguyên mẫu thật sự kiểm soát được.

| Trục điều chỉnh | Cách tăng yêu cầu | Cách giảm yêu cầu | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| Mật độ nhiệm vụ | Hai yêu cầu cần xử lý gần nhau hơn | Chỉ để lại một mục tiêu rõ ràng | Người mới không đọc kịp tín hiệu |
| Cửa sổ quyết định | Có hạn chót đã báo trước | Cho xem và cân nhắc không đếm ngược | Hạn chót không phù hợp với nhu cầu tiếp cận |
| Độ phức tạp | Kết hợp hai quy tắc đã học | Dùng lại một quy tắc quen | Thêm luật mới đúng lúc cao trào làm người chơi nhầm |
| Bất định | Chưa biết kết quả của tuyến đã chọn | Cho thông tin xác nhận hoặc một nơi an toàn | Giấu cả thông tin bắt buộc để chọn có hiểu biết |
| Cam kết | Chọn một phương án khó đảo ngược | Cho chuẩn bị và sửa trước khi xác nhận | Hệ quả không tương xứng hoặc không được truyền đạt |
| Trình bày | Âm thanh, chuyển động và bố cục tập trung sự chú ý | Giảm lớp âm, giảm chuyển động nền | Hiệu ứng lấn át thông tin cần đọc |

Không nên tăng tất cả các trục trong cùng một lần sửa. Nếu đồng thời rút ngắn thời gian, thêm quy tắc mới và tăng âm lượng, nhóm khó biết yếu tố nào làm người chơi mất kiểm soát. Chọn một thay đổi chính, ghi rõ các phần giữ nguyên và thử lại trên cùng loại tình huống.

### 2.1. Tách ba lớp thời gian

- **Vi nhịp:** khoảng từ ý định, thao tác đến phản hồi. Nhấn đúng mà phản hồi tới chậm có thể phá cảm giác làm chủ dù cấu trúc màn tốt.
- **Nhịp một đoạn:** chuỗi chuẩn bị, gia tăng yêu cầu, quyết định nổi bật và hồi phục trong một cuộc gặp, màn nhỏ hoặc câu đố.
- **Nhịp phiên:** quan hệ giữa nhiều đoạn; có thể xen khám phá, thử thách, kể chuyện và lựa chọn nâng cấp.

Một cao trào ở cấp đoạn không bắt buộc là điểm lớn nhất của cả phiên. Ngược lại, nếu mỗi đoạn đều dùng cùng cường độ và thời lượng, điểm được gọi là “cao trào” có thể mất khả năng nổi bật. Hãy ghi cấp thời gian đang thiết kế để không dùng một quy tắc điều phối nhỏ thay cho toàn bộ cấu trúc trò chơi.

### 2.2. Đường cong là bản dự đoán, không phải bằng chứng

Có thể vẽ bốn mốc “thấp → tăng → đỉnh → giảm” để nhóm cùng hiểu ý đồ. Tuy nhiên, trục đứng cần được đặt tên đúng. Nếu giá trị là số mục tiêu đang mở hoặc mức phát tín hiệu, hãy ghi đúng đại lượng đó. Không đặt tên là “mức sợ hãi thật” khi chưa có phương pháp đo trải nghiệm phù hợp.

Đường cong thiết kế cũng không cần trơn hoặc đối xứng. Một game giải đố có thể có thời gian suy nghĩ dài và khoảnh khắc tìm ra lời giải rất ngắn. Một game khám phá có thể dùng sự yên tĩnh như bối cảnh chính, không phải đoạn chờ tới thử thách. Mục tiêu là nhịp phù hợp trải nghiệm đã chọn, không phải bắt mọi thể loại theo một đồ thị duy nhất.

## 3. Từ ý đồ thành một chuỗi pha có thể thực thi

Một cấu trúc dễ thử trong nguyên mẫu là:

```mermaid
flowchart LR
    A["Định hướng: đọc luật và mục tiêu"] --> B["Người chơi xác nhận sẵn sàng"]
    B --> C["Báo trước: nêu yêu cầu sắp tới"]
    C --> D["Tăng nhịp: thực hiện các thao tác đã học"]
    D --> E["Cao trào: khoảng quyết định cuối"]
    D --> F["Hồi phục: xác nhận kết quả và giảm yêu cầu"]
    E --> F
    F --> G["Xem lại hoặc chủ động vào lượt mới"]
```

Mũi tên từ tăng nhịp sang hồi phục là có chủ đích: nếu người chơi hoàn thành hợp lệ sớm, không nhất thiết phải giữ họ chờ để trình diễn cao trào đã dự định.

### 3.1. Mỗi pha cần một hợp đồng

Với từng pha, ghi ít nhất:

1. **Mục đích:** pha này giúp người chơi làm hoặc hiểu điều gì?
2. **Điều kiện vào:** do vị trí, sự kiện, thao tác hay thời gian nào kích hoạt?
3. **Yêu cầu đang có:** mục tiêu nào còn hiệu lực; hành động nào hợp lệ?
4. **Điều kiện ra:** hoàn thành, hết thời gian, người chơi xác nhận hoặc một ngưỡng được định nghĩa.
5. **Xử lý tồn đọng:** tác vụ và hiệu ứng của pha cũ phải được kết thúc, giữ lại hoặc chuyển tiếp ra sao?

Chỉ đặt `phase = PEAK` chưa tạo được một cao trào. Các hệ thống nhiệm vụ, giao diện, âm thanh và cập nhật thời gian phải cùng hiểu ý nghĩa của trạng thái đó.

Ví dụ: nếu chuyển sang hồi phục chỉ tắt nhạc khẩn trương nhưng bộ đếm vẫn làm người chơi thua, khoảng nghỉ là giả. Ngược lại, nếu dừng mọi input khi đang hiển thị kết quả dù vẫn cho phép người chơi xem bản đồ, hệ thống đang lấy mất một hoạt động phù hợp với hồi phục.

### 3.2. Cao trào nên khai thác điều đã được chuẩn bị

Một cao trào có thể đến từ việc kết hợp các cơ chế quen, giải quyết hệ quả của lựa chọn trước hoặc phải ưu tiên trong một giới hạn rõ. Nó không cần luôn thêm số lượng đối tượng, âm lượng hay tốc độ.

Giả sử người chơi đã học cách nhận biểu tượng và chọn hướng gửi. Đoạn cuối có thể yêu cầu hoàn tất những kiện còn lại trong khoảng đã báo, thay vì bất ngờ đảo nghĩa biểu tượng. Nếu muốn đảo luật như một cơ chế đặc biệt, phải dạy và báo hiệu cơ chế ấy trước. Điều gây bất ngờ thú vị và điều làm người chơi không có cơ sở quyết định là hai việc khác nhau.

### 3.3. Kết thúc cao trào cần được nhận ra

Hệ thống nên xác nhận rõ ba điều:

- Điều gì vừa được chốt: thành công, cần thử lại hay chuyển mục tiêu?
- Những yêu cầu nào đã hết hiệu lực?
- Người chơi được làm gì tiếp theo?

Không chỉ dựa vào nhạc tắt hoặc màu nền đổi. Kết hợp thông tin bằng chữ, hình dạng, âm thanh hoặc kênh phù hợp với các tùy chọn tiếp cận. Hướng dẫn XAG 103 của Microsoft là một nguồn tham khảo về truyền tín hiệu thiết yếu qua nhiều kênh; ví dụ thiết kế trong bài là lựa chọn riêng, không phải thông số do hướng dẫn đó quy định.

## 4. Khoảng nghỉ, tạm dừng và quyền chủ động

Ba trạng thái dưới đây khác nhau và cần được xử lý riêng.

| Trạng thái | Thời gian mô phỏng | Hành động của người chơi | Mục đích |
| --- | --- | --- | --- |
| Hồi phục trong game | Có thể tiếp tục | Đi lại, đọc kết quả, quan sát hoặc chuẩn bị theo luật | Tạo tương phản và cho hiểu hệ quả |
| Tạm dừng do người chơi | Theo chính sách pause của game | Menu vẫn phải thao tác được | Cho người chơi gián đoạn phiên |
| Mất tập trung hoặc ứng dụng chạy nền | Theo chính sách nền tảng và chế độ chơi | Có thể chưa có input đáng tin cậy | Tránh tính sai thời gian hoặc tạo bất lợi ngoài chủ đích |

Trong game trực tuyến, một người mở menu có thể không làm cả phòng dừng. Khi đó không được dùng nguyên chính sách pause của nguyên mẫu một người để hứa rằng mọi hạn chót đều ngừng. Cần thiết kế nơi an toàn, cách rời phiên hoặc cơ chế thay thế phù hợp, nhưng đó là phạm vi mở rộng sau khi mô hình một người đã rõ.

### 4.1. Tách đồng hồ mô phỏng và thời gian thực

Bộ điều phối cần biết nó đang tích lũy loại thời gian nào. Trong nguyên mẫu một người của bài, thời gian pha chỉ tăng khi mô phỏng không pause. Năm giây trong menu không tiêu hao năm giây của cao trào.

Tài liệu Godot về pause phân biệt cách xử lý của từng node; tài liệu `Timer` cũng mô tả ảnh hưởng của time scale và thuộc tính pause. Khi tích hợp vào engine, không chỉ kiểm tra một biến `paused`: phải kiểm tra cả nguồn phát tín hiệu, timer, callback và giao diện menu có theo đúng chính sách không.

Không dùng thời gian hệ thống hiện tại trừ trực tiếp thời điểm bắt đầu rồi gọi đó là “thời gian chơi” nếu thiết kế yêu cầu bỏ qua pause. Nếu dùng slow motion, hãy quyết định cả luật hết hạn lẫn tín hiệu âm thanh chạy theo thời gian mô phỏng hay thời gian thực.

### 4.2. Hồi phục không đồng nghĩa với khóa điều khiển

Có thể giữ một nhịp giảm yêu cầu mà vẫn cho người chơi hoạt động. Ví dụ sau khi giao đủ kiện, họ có thể xoay camera, đọc dấu vết đường đi hoặc bấm bắt đầu lại sau khi đã xem kết quả.

Nếu cần một khoảng trình bày không thể bỏ qua, phải nêu lý do và thử xem nó có thực sự cần. Không lặp một hoạt ảnh dài sau mọi lần thất bại chỉ vì nó trông đẹp ở lần đầu. Người chơi đang học lại thao tác cần thời gian quay lại quyết định có giá trị, không phải thêm thời gian chờ bắt buộc.

## 5. Ví dụ hoàn chỉnh: bộ nhịp cho bảng gửi kiện “Bến Sao”

Đây là nguyên mẫu logic tự xây dựng, chạy bằng Node.js, không phải một game có đồ họa, vật lý hoặc âm thanh đã triển khai. Sản phẩm đầu ra là một lõi điều phối có thể chạy và kiểm thử: nó xác định pha, thời gian, hành động hợp lệ, kết quả và sự kiện để lớp trình bày sử dụng.

### 5.1. Dữ kiện và ý đồ

Người chơi gửi hai kiện có nhãn cố định:

- Kiện `A` phải đi hướng `EAST`.
- Kiện `B` phải đi hướng `WEST`.
- Chọn sai hướng không làm mất kiện hoặc đổi tiến độ; hệ thống phản hồi để người chơi sửa.
- Gửi một kiện đã xong không được tính thêm lần nữa.
- Gửi đủ hai kiện trong `BUILD` hoặc `PEAK` chốt `SUCCESS` và vào hồi phục ngay.
- Hết `PEAK` mà chưa đủ hai kiện chốt `RETRY`.
- `RETRY` là kết quả lượt thử của nguyên mẫu, không phải hình phạt mất dữ liệu hay giảm quyền dùng ứng dụng.

Cấu hình ban đầu:

| Pha | Thời lượng mô phỏng | Quy tắc | Chính sách tín hiệu dự kiến |
| --- | --- | --- | --- |
| `PREPARE` | Đợi người chơi chọn sẵn sàng | Đọc luật; chưa nhận lệnh gửi | Hiển thị hai nhãn và hai đích |
| `CUE` | 2.000 ms | Báo lượt sắp bắt đầu; chưa nhận gửi | Nêu “chuẩn bị gửi”, không chỉ đổi màu |
| `BUILD` | Tối đa 5.000 ms | Nhận lệnh gửi | Mục tiêu và đồng hồ đọc rõ |
| `PEAK` | Tối đa 3.000 ms | Giữ nguyên luật; là cơ hội cuối của lượt | Báo thời gian còn lại bằng thông tin rõ |
| `RECOVER` | 4.000 ms | Kết quả đã cố định; không nhận thêm kiện | Hiển thị kết quả và số kiện đã gửi |
| `DONE` | Không tự đổi pha | Kết thúc mô hình một lượt | Có thể tạo lượt mới bằng thao tác riêng |

Mọi thời lượng là **giả định dạy học để kiểm tra chuyển pha**, không phải chuẩn nhịp cho mọi game hay kết luận đã qua nghiên cứu người chơi. Trong sản phẩm thật cần tùy chọn phù hợp với nhu cầu về thời gian phản ứng; bài tập không dùng các con số này để suy ra năng lực của một nhóm người.

Ở đây `PEAK` chỉ tăng tính khẩn trương qua vị trí trong hạn chót và tín hiệu, không lén đổi ánh xạ hoặc khiến nút phản hồi chậm. Nguyên mẫu cố ý có ít luật để có thể phân biệt lỗi xử lý thời gian với một giả thuyết trải nghiệm chưa đạt.

### 5.2. Mã JavaScript tự chứa

Lưu đoạn mã thành `ben-sao.js`, chạy `node ben-sao.js`. Các lệnh `DELIVER` mô phỏng lựa chọn trực tiếp trên bảng gửi kiện; nếu ghép vào một game di chuyển, nơi tiếp nhận lệnh phải thêm kiểm tra tương tác tương ứng trước khi dùng mô hình này.

```javascript
"use strict";
const assert = require("node:assert/strict");

const DURATION = Object.freeze({
  CUE: 2000,
  BUILD: 5000,
  PEAK: 3000,
  RECOVER: 4000
});
const DESTINATION = Object.freeze({ A: "EAST", B: "WEST" });
const ACTIVE = new Set(["BUILD", "PEAK"]);

function newRun() {
  return {
    phase: "PREPARE",
    phaseMs: 0,
    activeMs: 0,
    paused: false,
    delivered: [],
    outcome: null
  };
}

function policy(state) {
  const accepting = ACTIVE.has(state.phase) && !state.paused;
  let playTimeLeftMs = null;
  if (state.phase === "BUILD") {
    playTimeLeftMs = DURATION.BUILD - state.phaseMs + DURATION.PEAK;
  } else if (state.phase === "PEAK") {
    playTimeLeftMs = DURATION.PEAK - state.phaseMs;
  }
  return {
    phase: state.phase,
    canDeliver: accepting,
    playTimeLeftMs,
    showResult: state.phase === "RECOVER" || state.phase === "DONE",
    urgentCue: state.phase === "PEAK" && !state.paused,
    outcome: state.outcome,
    deliveredCount: state.delivered.length
  };
}

function apply(previous, command) {
  const reject = reason => ({
    state: previous,
    events: [{ type: "Rejected", reason }],
    accepted: false
  });
  if (!command || typeof command !== "object" || Array.isArray(command)) {
    return reject("INVALID_COMMAND");
  }
  const known = new Set(["READY", "TICK", "PAUSE", "RESUME", "DELIVER"]);
  if (!known.has(command.type)) return reject("UNKNOWN_COMMAND");
  if (command.type === "TICK" &&
      (!Number.isInteger(command.dtMs) || command.dtMs < 0 ||
       command.dtMs > 1000)) {
    return reject("INVALID_DT");
  }
  if (previous.phase === "DONE") return reject("RUN_FINISHED");
  const state = { ...previous, delivered: [...previous.delivered] };
  const events = [];
  const enter = (phase, reason) => {
    state.phase = phase;
    state.phaseMs = 0;
    events.push({
      type: "PhaseChanged", phase, reason, atMs: state.activeMs
    });
  };
  const ok = () => ({ state, events, accepted: true });

  if (command.type === "PAUSE") {
    if (state.paused) return reject("ALREADY_PAUSED");
    state.paused = true;
    events.push({ type: "Paused", atMs: state.activeMs });
    return ok();
  }
  if (command.type === "RESUME") {
    if (!state.paused) return reject("NOT_PAUSED");
    state.paused = false;
    events.push({ type: "Resumed", atMs: state.activeMs });
    return ok();
  }
  if (state.paused) {
    if (command.type === "TICK") return ok();
    return reject("PAUSED");
  }
  if (command.type === "READY") {
    if (state.phase !== "PREPARE") return reject("ALREADY_STARTED");
    enter("CUE", "PLAYER_READY");
    return ok();
  }
  if (command.type === "DELIVER") {
    if (!ACTIVE.has(state.phase)) return reject("DELIVERY_CLOSED");
    if (!Object.hasOwn(DESTINATION, command.parcel)) {
      return reject("UNKNOWN_PARCEL");
    }
    if (state.delivered.includes(command.parcel)) {
      return reject("ALREADY_DELIVERED");
    }
    if (DESTINATION[command.parcel] !== command.lane) {
      return reject("WRONG_DESTINATION");
    }
    state.delivered.push(command.parcel);
    events.push({ type: "Delivered", parcel: command.parcel });
    if (state.delivered.length === 2) {
      state.outcome = "SUCCESS";
      enter("RECOVER", "ALL_PARCELS_DELIVERED");
    }
    return ok();
  }

  // TICK: chỉ tích lũy thời gian mô phỏng được bộ gọi cung cấp.
  let remaining = command.dtMs;
  while (remaining > 0 && state.phase !== "PREPARE" &&
         state.phase !== "DONE") {
    const untilBoundary = DURATION[state.phase] - state.phaseMs;
    const used = Math.min(remaining, untilBoundary);
    state.phaseMs += used;
    state.activeMs += used;
    remaining -= used;
    if (state.phaseMs < DURATION[state.phase]) break;
    if (state.phase === "CUE") {
      enter("BUILD", "CUE_COMPLETE");
    } else if (state.phase === "BUILD") {
      enter("PEAK", "BUILD_COMPLETE");
    } else if (state.phase === "PEAK") {
      state.outcome = "RETRY";
      enter("RECOVER", "DEADLINE_REACHED");
    } else if (state.phase === "RECOVER") {
      enter("DONE", "RESULT_WINDOW_COMPLETE");
    }
  }
  return ok();
}

function elapse(state, totalMs, sliceMs = 1000) {
  assert(Number.isInteger(totalMs) && totalMs >= 0);
  assert(Number.isInteger(sliceMs) && sliceMs > 0 && sliceMs <= 1000);
  let left = totalMs;
  while (left > 0 && state.phase !== "DONE") {
    const dtMs = Math.min(left, sliceMs);
    const result = apply(state, { type: "TICK", dtMs });
    assert(result.accepted);
    state = result.state;
    left -= dtMs;
  }
  return state;
}

function must(state, command) {
  const result = apply(state, command);
  assert.equal(result.accepted, true);
  return result.state;
}

// A. Đợi sẵn sàng: thời gian ở PREPARE không ăn vào lượt.
let a = elapse(newRun(), 5000);
assert.deepEqual(a, newRun());
a = must(a, { type: "READY" });
a = elapse(a, 2000);
assert.equal(a.phase, "BUILD");
assert.equal(policy(a).playTimeLeftMs, 8000);
a = must(a, { type: "DELIVER", parcel: "A", lane: "EAST" });
assert.equal(apply(a, {
  type: "DELIVER", parcel: "A", lane: "EAST"
}).accepted, false);
const beforeWrongLane = structuredClone(a);
const wrong = apply(a, { type: "DELIVER", parcel: "B", lane: "EAST" });
assert.equal(wrong.accepted, false);
assert.deepEqual(wrong.state, beforeWrongLane);
a = elapse(a, 1000);
a = must(a, { type: "DELIVER", parcel: "B", lane: "WEST" });
assert.equal(a.phase, "RECOVER");
assert.equal(a.outcome, "SUCCESS");
assert.equal(a.activeMs, 3000);
a = elapse(a, 4000);
assert.equal(a.phase, "DONE");
assert.equal(a.activeMs, 7000);

// B. Không gửi: hết hạn sau CUE + BUILD + PEAK, rồi mới hết hồi phục.
const b0 = must(newRun(), { type: "READY" });
let b = elapse(b0, 10000);
assert.equal(b.phase, "RECOVER");
assert.equal(b.outcome, "RETRY");
assert.equal(b.phaseMs, 0);
b = elapse(b, 4000);
assert.equal(b.phase, "DONE");
assert.equal(b.activeMs, 14000);

// C. Pause: đồng hồ pha không thay đổi; resume không nhân đôi thời gian.
let c = elapse(must(newRun(), { type: "READY" }), 7500);
assert.equal(c.phase, "PEAK");
assert.equal(c.phaseMs, 500);
c = must(c, { type: "PAUSE" });
const pausedSnapshot = structuredClone(c);
c = elapse(c, 5000);
assert.deepEqual(c, pausedSnapshot);
assert.equal(policy(c).canDeliver, false);
c = must(c, { type: "RESUME" });
c = elapse(c, 2500);
assert.equal(c.phase, "RECOVER");
assert.equal(c.outcome, "RETRY");

// D. Tổng thời gian bằng nhau, cách chia bước khác nhau cho cùng trạng thái.
const d0 = must(newRun(), { type: "READY" });
assert.deepEqual(elapse(d0, 8750, 250), elapse(d0, 8750, 1000));
const invalid = apply(d0, { type: "TICK", dtMs: -1 });
assert.equal(invalid.accepted, false);
assert.deepEqual(invalid.state, d0);
assert.equal(apply(a, { type: "READY" }).accepted, false);

console.log(JSON.stringify({
  success: policy(a),
  timeout: policy(b),
  pauseResult: policy(c)
}, null, 2));
console.log("PASS: pha, hết hạn, hoàn thành sớm, pause và biên thời gian");
```

### 5.3. Đọc dấu vết đầu-cuối

Một lượt thành công trong mã đi theo dấu vết sau:

| Thời gian mô phỏng kể từ sẵn sàng | Sự kiện | Trạng thái sau xử lý | Ý nghĩa nhịp |
| --- | --- | --- | --- |
| 0 ms | `READY` | `CUE`, chưa gửi kiện | Cho biết yêu cầu sắp mở |
| 2.000 ms | Kết thúc báo trước | `BUILD`, còn 8.000 ms cho việc gửi | Luật cốt lõi được dùng ở đoạn tăng nhịp |
| 2.000 ms | Gửi A đúng hướng | Đã gửi một kiện | Tiến độ được xác nhận ngay |
| 3.000 ms | Gửi B đúng hướng | `RECOVER`, `SUCCESS` | Chốt kết quả sớm, không bắt chờ đến đỉnh |
| 7.000 ms | Hết cửa sổ hồi phục | `DONE`, kết quả giữ nguyên | Kết thúc một lượt logic |

Nếu không gửi kiện nào, lượt vào `PEAK` ở 7.000 ms, `RECOVER` ở 10.000 ms và `DONE` ở 14.000 ms. Đây là thời gian mô phỏng, chưa tính lúc đợi sẵn sàng và lúc pause. Trường hợp gửi đủ sớm không đi qua `PEAK`; đó là nhánh thiết kế hợp lệ, không phải lỗi thiếu một sự kiện cao trào.

### 5.4. Vì sao tổ chức theo cách này?

**Một nguồn xác nhận pha.** Hàm `apply` chốt pha và sự kiện; giao diện chỉ đọc `policy`. Không để nhạc tự quyết định đã sang hồi phục hay chưa. Nếu lớp âm thanh nhận sự kiện muộn, luật vẫn giữ kết quả đã chốt.

**Không đổi luật ở đoạn cuối.** Hai ánh xạ đích vẫn như cũ. Người chơi phải vận dụng điều đã biết dưới hạn chót, không đoán một luật mới. Nếu chơi thử cho thấy chỉ có hồi hộp mà không có quyết định có ý nghĩa, cần thay đổi cơ chế hoặc bối cảnh, không chỉ tăng tín hiệu khẩn trương.

**Tách thành công khỏi lịch trình mong muốn.** Hoàn thành sớm đưa thẳng sang hồi phục. Bộ điều phối phục vụ luật chơi và trải nghiệm, không kéo dài lượt chỉ để chứng minh đường cong có một đỉnh.

**Giữ phần thời gian dư qua biên pha.** Nếu một bước cập nhật vượt đúng thời điểm đổi pha, phần còn lại được tích vào pha mới. Không đặt lại toàn bộ thời gian dư về 0 khiến nhịp phụ thuộc ngẫu nhiên vào cách chia khung.

**Hồi phục có ranh giới nghiệp vụ.** Kết quả đã cố định; gửi muộn không biến `RETRY` thành `SUCCESS`. Người chơi vẫn có thể xem kết quả bằng lớp trình bày, nhưng lệnh giao kiện của lượt cũ đã đóng.

### 5.5. Những biên phải hiểu trước khi tích hợp

- `TICK` chỉ nhận số nguyên từ 0 tới 1.000 ms. Khoảng lớn hơn bị từ chối, không bị âm thầm làm tròn hoặc cắt bỏ. Bộ gọi phải có chính sách rõ cho mất focus hoặc khựng dài; ví dụ pause phiên một người rồi cho tiếp tục, không đổ một khoảng chạy nền vào cao trào.
- Một `DELIVER` được xử lý trước `TICK` chạm hạn và một `DELIVER` tới sau `TICK` đó có thể cho kết quả khác. Game thật phải định nghĩa thứ tự lấy input, dấu thời gian và cập nhật; mã này xử lý đúng theo thứ tự lệnh được cung cấp, không tự phân xử sự kiện đồng thời từ nhiều máy.
- Không có lưu/khôi phục, mạng, timer của engine hoặc kiểm tra va chạm trong mẫu. Không được coi bộ kiểm tra Node là bằng chứng các phần ấy đã tích hợp.
- `urgentCue` là đề nghị trình bày, không phải quyền bật nhấp nháy hoặc âm thanh bất chấp tùy chọn người chơi. Mục tiêu và hạn chót phải còn đọc được khi tắt lớp trang trí đó.
- Tạo lượt mới bằng `newRun()` là hành động riêng của ứng dụng. Callback của lượt cũ trong game thật cần bị hủy hoặc gắn mã lượt để không gửi lệnh vào đối tượng lượt mới.

## 6. Từ lịch cố định đến điều phối có phản hồi

Lịch cố định có lợi ở giai đoạn nguyên mẫu: dễ tái hiện, dễ tìm lỗi biên và dễ so sánh hai bản. Tuy nhiên, cùng một lịch có thể khiến người thành thạo chờ lâu trong khi người mới chưa kịp chuẩn bị. Điều phối có phản hồi có thể điều chỉnh **khi nào** yêu cầu tới dựa trên tín hiệu trong game.

Trong bài trình bày *The AI Systems of Left 4 Dead*, Michael Booth mô tả một hệ thống tạo nhịp kịch tính bằng các pha và một ước lượng cường độ từ sự kiện chơi. Điểm tham khảo ở đây là tách việc phân bố áp lực theo thời gian khỏi một lịch bất biến. Không nên sao chép thông số của game ấy sang nguyên mẫu khác hoặc coi ước lượng nội bộ là phép đo trực tiếp cảm xúc người chơi.

### 6.1. Chọn tín hiệu có thể giải thích

Có thể bắt đầu từ các tín hiệu như:

- Số tác vụ bắt buộc còn mở.
- Số lần người chơi phải hủy hoặc sửa lựa chọn trong một đoạn.
- Thời gian từ khi yêu cầu xuất hiện đến khi họ bắt đầu phản ứng.
- Việc họ có tới vùng an toàn hoặc hoàn tất mục tiêu nhỏ hay chưa.

Mỗi tín hiệu cần định nghĩa nguồn và giới hạn. Phản ứng chậm có thể do người chơi đang khám phá, đọc, thao tác bằng thiết bị khác hoặc chưa hiểu mục tiêu. Không tự kết luận họ “căng thẳng cao” chỉ từ thời gian phản ứng.

Một lựa chọn an toàn cho bản thử đầu là dùng tín hiệu để trì hoãn **yêu cầu mới**, trong khi giữ nguyên luật và hệ quả của yêu cầu đang có. Không đổi độ dài cửa sổ ngay giữa thao tác mà không cho người chơi cơ sở hiểu. Nếu cần điều chỉnh hỗ trợ, phải thiết kế và kiểm chứng nó như một quy tắc, không như sửa ngầm để ép kết quả.

### 6.2. Tránh chuyển pha liên tục ở một ngưỡng

Nếu cứ `workload >= 3` là giảm yêu cầu và `workload < 3` là tăng lại, hệ thống có thể nhấp nháy giữa hai trạng thái khi số tác vụ quanh ngưỡng. Hai biện pháp khác nhau thường hữu ích:

- **Hai ngưỡng:** giảm yêu cầu khi đạt mức cao; chỉ cho tăng lại sau khi xuống dưới mức thấp hơn.
- **Thời gian giữ tối thiểu:** sau khi vào hồi phục, giữ đủ cửa sổ đã cam kết trước khi cân nhắc tăng yêu cầu mới.

Ví dụ giả định: hoãn nhiệm vụ mới khi có từ ba tác vụ mở trở lên; chỉ xem xét phát lại khi còn không quá một tác vụ và đã có ít nhất một đoạn hồi phục tối thiểu. Các con số phải được thử trên mô hình cụ thể. Đây là quy tắc cho tải công việc, không phải công thức suy ra trạng thái tinh thần.

Thời gian giữ tối thiểu cũng không nên chặn việc **giảm** áp lực khi người chơi yêu cầu pause hoặc khi hệ thống phát hiện lỗi. Quyền dừng phiên một người và xử lý sự cố không phải mục tiêu cần hy sinh để đường cong trông đẹp.

## 7. Chơi thử để kiểm tra nhịp, không chỉ kiểm tra đồng hồ

Một bộ kiểm tra có thể chứng minh rằng pha đổi ở đúng mốc và lệnh muộn bị từ chối. Nó không chứng minh người chơi nhận ra báo trước, hiểu điều đang diễn ra hay muốn tiếp tục. Cần hai lớp kiểm tra riêng.

### 7.1. Kiểm tra hệ thống

Với nguyên mẫu, ghi dấu vết gồm mã lượt, phiên bản cấu hình, pha, thời gian mô phỏng, lý do chuyển pha và kết quả. Không cần thu thập thông tin nhận diện cá nhân chỉ để xác nhận một chuyển trạng thái.

Các câu hỏi cơ bản:

- Mỗi lượt có tối đa một kết quả không?
- Hai cách chia cùng tổng thời gian có cho cùng trạng thái không, khi không có sự kiện xen giữa?
- Pause có làm đồng hồ, âm thanh, input và menu theo đúng chính sách không?
- Hoàn thành sớm có để lại timer hoặc tác vụ cũ gây áp lực ở pha hồi phục không?
- Tín hiệu cao trào có được tắt hoặc chuyển tiếp sạch khi ra pha không?

### 7.2. Kiểm tra trải nghiệm

Trước phiên thử, chọn một giả thuyết nhỏ. Ví dụ: “Báo trước bằng chữ và biểu tượng giúp người mới nhận ra rằng bước kế tiếp có hạn chót”. Hãy ghi những gì cần quan sát thay vì hỏi chung “có vui không”.

| Câu hỏi | Bằng chứng có ích | Giới hạn kết luận |
| --- | --- | --- |
| Người chơi nhận ra lượt đã bắt đầu chưa? | Họ chỉ đúng lúc cần gửi và giải thích được đồng hồ | Không tự chứng minh họ thấy nhịp phù hợp |
| Cao trào có rõ không? | Họ nhận ra đoạn cơ hội cuối và biết việc còn lại | Nhạc lớn làm họ chú ý chưa đủ chứng minh quyết định tốt hơn |
| Khoảng nghỉ có hữu ích không? | Họ xem kết quả, chuẩn bị hoặc tự chọn nghỉ thêm | Đứng yên có thể do bối rối, không phải hồi phục |
| Có quá tải không? | Bỏ sót thông tin, chọn nhầm, nhờ giải thích; lời kể sau phiên | Sai một lần không đủ kết luận thiếu năng lực |
| Lượt sau có khác vì đã học không? | Thay đổi cách đọc tín hiệu và thứ tự gửi | Không gộp lượt của người mới với lượt đã thuộc luật |

Có thể hỏi sau đoạn: “Bạn nghĩ điều gì làm thời gian bắt đầu chạy?”, “Lúc nào bạn thấy cần quyết định nhanh hơn?”, “Sau kết quả bạn muốn làm gì tiếp?”. Không nói trước rằng đoạn nào “phải căng thẳng”; lời dẫn đó có thể khiến người thử lặp lại nhãn của người thiết kế.

### 7.3. So sánh thay đổi trong phạm vi dữ liệu

Nếu một bản tăng báo trước từ 2 giây lên 4 giây, hãy giữ các yếu tố khác phù hợp với câu hỏi đang thử. Ghi rõ người thử đã chơi bản nào trước; người đã học ánh xạ không tương đương người lần đầu thấy bảng.

Không lấy thời gian hoàn thành ngắn hơn làm mục tiêu duy nhất. Thời gian giảm có thể do rõ hơn, nhưng cũng có thể do người chơi bỏ qua thông tin hoặc bấm thử liên tục. Kết hợp dấu vết hành động với cách họ giải thích quyết định. Với nhóm thử nhỏ, báo lại điều quan sát được của nhóm đó và những điều cần thử tiếp, không suy rộng thành tỷ lệ cho mọi người chơi.

## Lỗi thường gặp và cách sửa

| Cách làm | Vấn đề thực tế | Hướng sửa có thể kiểm tra |
| --- | --- | --- |
| Gắn cao trào với thêm thật nhiều hiệu ứng | Thông tin thiết yếu bị che; máy chậm hoặc gây khó chịu | Giữ một thay đổi chính, kiểm tra thông tin khi giảm hiệu ứng và đo hiệu năng riêng |
| Dùng một đường cong cho mọi người chơi | Người mới chưa hiểu, người thành thạo phải chờ | Thử cửa sổ chuẩn bị tự chủ trước; chỉ thêm thích nghi khi có tín hiệu rõ |
| Gọi thời gian chạy trống là khoảng nghỉ | Người chơi không có việc có ý nghĩa hoặc không biết mục tiêu | Cho chức năng cụ thể: đọc kết quả, chọn hướng hoặc chủ động tiếp tục |
| Chuyển pha bằng nhạc hoặc animation callback | Mất sự kiện hoặc tắt âm thanh có thể làm logic sai | Dùng trạng thái và kết quả có thẩm quyền; trình bày theo sự kiện ấy |
| Cứ xong nhanh là tăng áp lực ngay | Người làm tốt không bao giờ được hưởng nhịp hồi phục | Giữ cửa sổ hồi phục đã cam kết; tách hiệu suất khỏi quyền nghỉ |
| Đổi luật đúng lúc hạn chót gần hết | Người chơi không hiểu mình sai do thao tác hay do luật mới | Dạy cơ chế trước và giữ hợp đồng trong đoạn đang diễn ra |
| Để callback cũ phát yêu cầu sau kết quả | Khoảng nghỉ bị phá bởi tác vụ của lượt trước | Hủy tác vụ hoặc kiểm tra mã lượt và pha trước khi tạo yêu cầu |

## Bài thực hành

### Bài 1. Đọc dấu vết thời gian

Dùng đúng cấu hình `CUE = 2.000`, `BUILD = 5.000`, `PEAK = 3.000`, `RECOVER = 4.000` ms. Người chơi chọn `READY`, không gửi kiện nào, pause khi đã tích lũy 6.500 ms mô phỏng, đợi 10 giây thời gian thực rồi resume. Sau đó chương trình cấp thêm 3.500 ms mô phỏng.

Hãy ghi pha và thời gian trong pha tại lúc pause, lúc resume và sau 3.500 ms. Nêu kết quả lượt nếu đã có. Phân biệt tổng thời gian mô phỏng với thời gian thực đã trôi qua trong menu.

### Bài 2. Thiết kế nhánh hoàn thành sớm

Một bản game yêu cầu nhặt hai vật phẩm, sau đó tới trạm. Nhóm muốn giữ ba pha `BUILD`, `PEAK`, `RECOVER`; người chơi có thể tới trạm sớm ở `BUILD`. Hãy viết một bảng tối đa sáu dòng gồm sự kiện, điều kiện, pha kế tiếp và yêu cầu nào bị đóng. Quy định rõ khi nào thành công, khi nào chỉ là tiến độ và cách xử lý thông báo nhặt vật phẩm đến muộn.

### Bài 3. Lập phép thử khoảng nghỉ

Hai bản có cùng luật và hạn chót. Bản A tự vào lượt mới ngay sau kết quả; bản B giữ kết quả tối thiểu một đoạn ngắn rồi chờ người chơi bấm tiếp. Hãy đề xuất một giả thuyết, ba dấu vết cần ghi và hai câu hỏi sau phiên. Nêu ít nhất hai nguyên nhân khác có thể giải thích việc người chơi ở lại màn kết quả lâu hơn; không tự kết luận mọi thời gian đứng yên đều là hồi phục tốt.

### Bài 4. Điều phối yêu cầu mới mà không đổi nhiệm vụ đang chạy

Một nguyên mẫu giao hàng có hai chế độ điều phối `RUN` và `REST`. Ở `RUN`, khi số nhiệm vụ mở đạt từ 3 trở lên, bộ điều phối chuyển ngay sang `REST` và ngừng tạo yêu cầu mới. Chỉ được trở lại `RUN` khi **đã ở `REST` ít nhất 4 giây mô phỏng và còn không quá 1 nhiệm vụ mở**. Nhiệm vụ cũ vẫn giữ luật và hạn chót của nó; giảm yêu cầu không tự hoàn thành hoặc gia hạn chúng.

Ban đầu bộ điều phối ở `RUN`. Hệ thống đánh giá sau các sự kiện tại những mốc sau, không có lần đánh giá xen giữa:

| Thời điểm mô phỏng | Nhiệm vụ mở sau sự kiện |
| --- | --- |
| 0 giây | 3 |
| 1 giây | 2 |
| 2 giây | 1 |
| 4 giây | 2 |
| 5 giây | 1 |
| 6 giây | 3 |

Lập bảng chế độ sau mỗi lần đánh giá và thời điểm bắt đầu `REST` hiện tại. Viết điều kiện cho phép tạo yêu cầu mới có xét một cờ `paused`; nêu vì sao cờ này không được âm thầm gia hạn hạn chót của nhiệm vụ đang chạy ngoài chính sách pause đã chọn. Cuối cùng, giải thích hai ngưỡng và cửa sổ tối thiểu giải quyết hai vấn đề khác nhau như thế nào. Những mốc trên là dữ liệu giả định, không phải phép đo cảm xúc.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Tại 6.500 ms, đã qua `CUE` 2.000 ms và ở `BUILD` được 4.500 ms; còn 500 ms trước `PEAK`. Trong 10 giây pause, pha và thời gian mô phỏng giữ nguyên. Sau resume, thêm 500 ms tới `PEAK`, rồi 3.000 ms hết pha ấy: trạng thái là `RECOVER`, `phaseMs = 0`, `activeMs = 10.000`, kết quả `RETRY`. Thời gian trong menu không được cộng vào `activeMs`; bài không cung cấp mọi khoảng ngoài mô phỏng nên không suy ra tổng thời gian thực của cả phiên chỉ từ đồng hồ này.

**Bài 2.** Một hợp đồng nhất quán có thể là:

| Sự kiện | Điều kiện | Pha kế tiếp | Yêu cầu đã đóng |
| --- | --- | --- | --- |
| Nhặt vật phẩm | Vật phẩm chưa có, lượt còn hoạt động | Giữ pha hiện tại | Chỉ mục nhặt tương ứng |
| Tới trạm | Đủ hai vật phẩm, lượt còn hoạt động | `RECOVER`, thành công | Toàn bộ yêu cầu của lượt |
| Tới trạm | Chưa đủ hai vật phẩm | Giữ pha, giải thích phần thiếu | Không đóng mục tiêu chưa đạt |
| Hết `BUILD` | Chưa thành công | `PEAK` | Không tự xóa tiến độ nhặt |
| Hết `PEAK` | Chưa tới trạm hợp lệ | `RECOVER`, cần thử lại | Toàn bộ yêu cầu của lượt |
| Thông báo nhặt muộn | Lượt đã có kết quả hoặc mã lượt không khớp | Giữ kết quả | Không mở lại yêu cầu cũ |

Nhặt đủ là tiến độ, tới trạm hợp lệ mới là thành công theo đề. Cần phân biệt phản hồi hình ảnh đến muộn với sự kiện nhặt đã được luật xác nhận; không dùng callback trình bày để cấp thêm vật phẩm sau khi kết thúc.

**Bài 3.** Giả thuyết: quyền chủ động sang lượt giúp người chơi giải thích đúng kết quả và chọn lúc tiếp tục mà không bỏ lỡ thông tin. Có thể ghi mã bản dựng và thứ tự chơi; thời điểm kết quả xuất hiện tới khi họ yêu cầu lượt mới; sự kiện xem lại/đọc phần giải thích hoặc yêu cầu trợ giúp. Câu hỏi: “Bạn hiểu vì sao lượt vừa rồi kết thúc như vậy?” và “Bạn muốn tiếp tục ở thời điểm nào, có điều gì cản trở?”. Đứng lâu có thể do đang đọc để hiểu, không tìm thấy nút tiếp, bị phân tâm ngoài game hoặc muốn nghỉ; cần đối chiếu quan sát/lời kể, không gộp tất cả thành bằng chứng ủng hộ bản B.

**Bài 4.** Điều kiện vào `REST` được xét trước việc tạo yêu cầu mới ở cùng lần đánh giá. Kết quả là:

| Thời điểm | Chế độ sau đánh giá | Bắt đầu `REST` hiện tại | Lý do |
| --- | --- | --- | --- |
| 0 giây | `REST` | 0 giây | Đã có 3 nhiệm vụ mở |
| 1 giây | `REST` | 0 giây | Chỉ còn 2 nhưng chưa đạt ngưỡng thấp hoặc thời lượng |
| 2 giây | `REST` | 0 giây | Đã đạt ngưỡng thấp nhưng mới nghỉ 2 giây |
| 4 giây | `REST` | 0 giây | Đủ 4 giây nhưng đang có 2 nhiệm vụ, chưa đạt ngưỡng thấp |
| 5 giây | `RUN` | Không còn cửa sổ `REST` đang mở | Cả hai điều kiện đều đạt |
| 6 giây | `REST` | 6 giây | Tải lại đạt ngưỡng cao; mở cửa sổ mới |

Một điều kiện cho phép phát là `mode === "RUN" && !paused`, được dùng **sau khi** đã đánh giá tải và chỉ là quyền phát theo nhịp; từng yêu cầu vẫn phải qua các điều kiện khác của game nếu có. Khi pause, không tạo thêm yêu cầu chỉ vì bộ điều phối còn ở `RUN`. Đồng hồ và hạn chót của nhiệm vụ cũ tuân theo chính sách thời gian đã công bố; việc hoãn sinh nhiệm vụ mới không phải quyền sửa các nhiệm vụ cũ. Trong phiên một người dùng đồng hồ mô phỏng dừng khi pause, thời lượng hồi phục cũng không tăng trong menu.

Hai ngưỡng tạo vùng ổn định: tải 2 không buộc hệ thống vừa nghỉ xong đã đổi chế độ theo một ngưỡng duy nhất. Cửa sổ 4 giây bảo đảm không quay lại ngay cả khi tải giảm rất nhanh xuống 1 ở giây 2. Chúng bảo vệ chính sách phân bố yêu cầu; chúng không chứng minh người chơi đã hồi phục tinh thần. Cần chơi thử và hỏi cách họ hiểu nhịp mới có bằng chứng trải nghiệm.


</details>

## Câu hỏi tự kiểm tra

1. Nhịp độ, độ khó và căng thẳng cảm nhận khác nhau ở đâu khi người chơi đã thuộc luật?
2. Tại sao hoàn thành ở `BUILD` có thể đi thẳng tới `RECOVER` mà không cần chạy qua `PEAK`?
3. Một bước cập nhật đi qua biên pha còn thời gian dư: vì sao không nên bỏ phần dư ấy?
4. Khác biệt nào cần kiểm tra giữa pause phiên một người và việc mở menu trong phòng trực tuyến?
5. Vì sao tắt nhạc khẩn trương hoặc giảm hiệu ứng không được làm mất thông tin về hạn chót và kết quả?
6. Tải công việc xuống thấp và bộ điều phối cho phát lại có chứng minh người chơi đã hết căng thẳng không? Cần thêm bằng chứng gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Nhịp độ** là cách yêu cầu và cơ hội được phân bố theo thời gian; **độ khó** là yêu cầu về năng lực hoặc độ chính xác; **căng thẳng cảm nhận** là cách người chơi đánh giá tình huống và hệ quả. Người thuộc luật có thể xử lý cùng lịch nhanh hơn mà không thấy nhiều áp lực. Không dùng tốc độ thao tác để thay cho cả ba khái niệm.
2. Theo hợp đồng mẫu, đủ hai kiện hợp lệ là thành công, còn cao trào chỉ là cơ hội cuối nếu chưa hoàn thành. Giữ người chơi lại để chạy đủ đồ thị sẽ làm cấu trúc trình bày lấn quyền kết thúc của luật. Chuyển thẳng vẫn phải đóng tác vụ cũ và xác nhận kết quả rõ ràng.
3. Bỏ phần dư làm tổng thời gian tới mốc phụ thuộc cách chia bước cập nhật. Giữ phần dư và xử lý tiếp trong pha mới giúp hai cách chia cùng tổng thời gian cho cùng trạng thái khi không có lệnh xen giữa. Ở mẫu, giới hạn `TICK` vẫn phải được tôn trọng; không truyền một khoảng khựng bất kỳ rồi giả vờ nó hợp lệ.
4. Ở phiên một người có thể chọn dừng đồng hồ mô phỏng và để menu tiếp tục nhận thao tác. Trong phòng trực tuyến, đồng hồ có thẩm quyền của cả phòng có thể vẫn chạy; mở menu của một máy không bảo đảm mọi người được dừng. Cần kiểm tra luật cụ thể, nguồn thời gian, input, timer và callback thay vì suy từ tên menu.
5. Nhạc và hiệu ứng là kênh trình bày, không phải nguồn duy nhất xác nhận luật. Mục tiêu, thời gian còn lại và kết quả phải còn nhận biết qua các kênh phù hợp, kể cả khi người chơi tắt trang trí hoặc không tiếp nhận được một kênh. Cùng thời điểm, logic vẫn phải giữ nguyên pha và kết quả đã chốt.
6. Không. Tải là tín hiệu nội bộ cho chính sách phát yêu cầu, không trực tiếp đo cảm xúc. Cần quan sát cách người chơi đọc kết quả, chuẩn bị, tìm nút tiếp hoặc xin trợ giúp, kết hợp lời kể sau đoạn và bối cảnh phiên. Đứng yên hoặc tải thấp có thể do bối rối hay phân tâm, nên kết luận phải giới hạn theo dữ liệu đã có.

</details>

## Checklist nghiệm thu nhịp độ

- [ ] Nêu rõ đang thiết kế vi nhịp, nhịp một đoạn hay nhịp phiên và trải nghiệm dự kiến của cấp đó.
- [ ] Mỗi pha có điều kiện vào, hành động hợp lệ, điều kiện ra và chính sách xử lý tác vụ cũ.
- [ ] Hạn chót dùng đúng đồng hồ đã chọn; thời gian trong menu không tự cộng vào mô phỏng của mẫu.
- [ ] Kiểm tra hoàn thành sớm đi thẳng hồi phục, không bắt chờ một cao trào không còn cần thiết.
- [ ] Hết hạn chốt đúng một kết quả; lệnh gửi muộn không mở lại hoặc đổi kết quả của lượt cũ.
- [ ] So sánh ít nhất hai cách chia cùng tổng thời gian qua biên pha và xác nhận không mất thời gian dư.
- [ ] Pause và resume không làm menu mất điều khiển, không cộng đôi thời gian hoặc nhận lệnh gửi ngoài chính sách.
- [ ] Callback hoặc timer cũ không được tạo yêu cầu mới sau kết quả hay trong lượt mới không thuộc về nó.
- [ ] Tắt âm thanh hoặc giảm hiệu ứng vẫn cho phép nhận biết mục tiêu, hạn chót, kết quả và hành động tiếp theo.
- [ ] Nếu dùng điều phối có phản hồi, ghi riêng ngưỡng tải và cửa sổ tối thiểu, kiểm tra tải dao động và không sửa ngầm luật nhiệm vụ đang chạy.
- [ ] Phép chơi thử ghi đúng bản dựng, cấu hình, thứ tự chơi và bằng chứng trải nghiệm; không gọi dữ liệu tải nội bộ là phép đo cảm xúc.

## Ghi nhớ khi điều chỉnh nhịp

Nhịp tốt không có nghĩa là luôn nhanh hoặc luôn có một đỉnh thật lớn. Nó phải giúp người chơi nhận ra yêu cầu, có cơ sở hành động, trải nghiệm hệ quả và bước tiếp theo trong một cấu trúc có ý nghĩa. Hãy bắt đầu bằng các pha và luật rõ, kiểm tra đồng hồ cùng nhánh biên, rồi chơi thử để biết tương phản dự kiến có thực sự xuất hiện hay không.

Tách việc chốt trạng thái khỏi âm thanh, đồ họa và cảm giác được kỳ vọng. Giữ quyền pause của phiên một người theo chính sách đã chọn, không ép cao trào vào mọi nhánh thành công và không dùng một số nội bộ để khẳng định cảm xúc. Mỗi thay đổi nhịp cần có lý do, bằng chứng và phạm vi kết luận tương ứng.

## Tài liệu tham khảo

- [Michael Booth, Valve — The AI Systems of Left 4 Dead](https://cdn.cloudflare.steamstatic.com/apps/valve/2009/ai_systems_of_l4d_mike_booth.pdf): xem phần *Generate Dramatic Game Pacing* để tham khảo ý tưởng điều phối các pha và phân bố áp lực. Mã “Bến Sao” và thời lượng trong bài là thiết kế riêng, không tái hiện AI Director.
- [Godot Engine — Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html): tra chính sách pause của node, menu và các hệ thống khi tích hợp đồng hồ mô phỏng vào engine.
- [Godot Engine — Timer](https://docs.godotengine.org/en/stable/classes/class_timer.html): tra timer, time scale, pause và thời điểm phát tín hiệu khi xây thời lượng pha.
- [Microsoft — XAG 103: Additional channels for visual and audio cues](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/103): nguồn hướng dẫn về truyền tín hiệu thiết yếu qua nhiều kênh; trang lưu trữ có liên kết tới bộ tài liệu mới của Xbox.
