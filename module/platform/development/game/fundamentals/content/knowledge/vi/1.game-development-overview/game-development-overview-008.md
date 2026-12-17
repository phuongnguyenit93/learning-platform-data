# Phân tích một trò chơi từ góc nhìn kỹ thuật và thiết kế

> **Trọng tâm bài học:** nối lựa chọn và trải nghiệm mong muốn của người chơi với luật, trạng thái, phản hồi và dấu vết có thể kiểm tra. **Nguyên tắc cốt lõi:** mỗi kết luận chỉ có giá trị trong phạm vi bằng chứng của đúng bản dựng; mã luật đúng không tự chứng minh giao diện dễ hiểu hoặc game chạy mượt.

## Mục tiêu học tập

- Lập một hồ sơ phân tích có phạm vi, phiên bản và điều kiện quan sát rõ ràng.
- Tách luật, hành vi phát sinh và trải nghiệm người chơi thay vì dùng chúng thay thế cho nhau.
- Mô hình hóa trạng thái, hành động, phản hồi và điều kiện kết thúc của một vòng chơi.
- Phân biệt điều trực tiếp quan sát được với suy luận kỹ thuật và giả thuyết cần kiểm chứng.
- Chuyển một nhận xét như “khó hiểu” hoặc “không mượt” thành câu hỏi, phép đo và ca thử cụ thể.

Phân tích game không phải là kể lại cốt truyện, liệt kê tính năng hoặc đoán engine qua hình ảnh. Mục tiêu là giải thích được **người chơi đang quyết định điều gì, hệ thống thực thi quyết định đó ra sao và bằng chứng nào cho thấy trải nghiệm dự kiến thực sự xuất hiện**. Một báo cáo tốt giúp nhóm chọn được phần cần dựng nguyên mẫu, phần cần đo và điều chưa đủ cơ sở để kết luận.

Trong bài này, ta dùng một game lưới nhỏ tự xây dựng tên **Đường về trạm**. Toàn bộ luật và dữ liệu của ví dụ được nêu trong bài; đây không phải mô tả về một sản phẩm thương mại hoặc kết quả nghiên cứu người chơi có thật. Ví dụ chủ động bỏ đồ họa, âm thanh và mạng để tách lớp luật khỏi lớp trình diễn, rồi chỉ ra cách mở rộng kế hoạch phân tích sang các lớp đó.

## 1. Bắt đầu bằng câu hỏi, không bắt đầu bằng danh sách tính năng

Một game có thể được phân tích để học cách thiết kế, tìm lỗi, đánh giá hiệu năng, kiểm tra khả năng tiếp cận hoặc xác định phạm vi nguyên mẫu. Các mục đích này cần bằng chứng khác nhau. Nếu không chốt mục đích, báo cáo dễ có rất nhiều ảnh chụp nhưng không hỗ trợ quyết định nào.

Một hồ sơ mở đầu ngắn nên ghi:

| Trường | Ví dụ cho Đường về trạm | Ý nghĩa |
| :--- | :--- | :--- |
| Câu hỏi chính | Người mới có phân biệt được “đến cửa” và “đủ điều kiện thoát” không? | Giới hạn điều muốn biết |
| Đối tượng phân tích | Nguyên mẫu luật trên lưới 5 × 5 | Không đánh đồng với game đã hoàn thiện |
| Bản dựng | `rules-demo-1`, luật hai ngôi sao, giới hạn 10 bước hợp lệ | Cho phép tái hiện |
| Nền tảng quan sát | Mô hình JavaScript chạy trong console | Không giả vờ đã đánh giá cảm giác điều khiển hình ảnh |
| Kịch bản | Thu hai sao rồi về cửa; thử đi vào tường và thắng ở bước cuối | Nêu rõ đường đi và nhánh biên |
| Phạm vi loại trừ | Không đánh giá mạng, độ trễ thiết bị, animation hoặc doanh thu | Ngăn kết luận vượt bằng chứng |
| Đầu ra cần có | Sơ đồ luật, bảng dấu vết, vấn đề và đề xuất kiểm tra | Biến ghi chép thành công cụ làm việc |

Nếu phân tích game của bên khác, ghi thêm tên game, phiên bản, chế độ, màn chơi và cách truy cập hợp pháp. Không cần sao chép tài nguyên, vượt bảo vệ hay truy cập máy chủ nội bộ để viết một phân tích học thuật từ trải nghiệm được phép sử dụng. Nếu không có mã nguồn hoặc công cụ đo nội bộ, phải giữ giới hạn đó trong kết luận.

**Câu hỏi yếu:** “Game này có hay không?”

**Câu hỏi làm việc được:** “Trong màn đầu, người chơi có dự đoán đúng vì sao cửa chưa mở sau khi mới thu một sao không; phản hồi nào giúp họ sửa cách hiểu?”

Câu hỏi thứ hai nêu một quyết định thiết kế, một tình huống và loại bằng chứng cần thu. Nó không biến cảm nhận thành một con số tùy tiện.

## 2. Nhìn cùng một tình huống qua lớp thiết kế và lớp kỹ thuật

### 2.1. Lớp thiết kế: hệ thống tạo lựa chọn như thế nào?

Khung MDA phân biệt **Mechanics**, **Dynamics** và **Aesthetics** để nối cách xây dựng hệ thống với trải nghiệm khi chơi. Trong bài này, có thể dùng ba câu hỏi thực hành dưới đây. Đây là cách vận dụng khung, không phải thang điểm chứng minh chất lượng game. [Bài nghiên cứu MDA của Hunicke, LeBlanc và Zubek](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/).

| Lớp | Câu hỏi phân tích | Ví dụ ở Đường về trạm |
| :--- | :--- | :--- |
| Mechanics: quy tắc và dữ liệu | Điều gì được phép, mất bao nhiêu tài nguyên, điều kiện kết thúc là gì? | Mỗi bước hợp lệ mất một lượt; phải thu đủ hai sao và đến cửa |
| Dynamics: cách chơi phát sinh khi luật vận hành | Người chơi ứng phó với thông tin và giới hạn ra sao? | Tính đường đi, thử một nhánh, quay lại hoặc tránh bước thừa |
| Aesthetics: trải nghiệm được cảm nhận | Người chơi có cảm giác gì trong tình huống cụ thể? | Có thể mong muốn tạo cảm giác suy luận và kiểm soát; phải hỏi và quan sát mới biết thực tế |

Không viết “có giới hạn lượt nên người chơi căng thẳng” như một sự thật đã xác nhận. Giới hạn lượt là luật; căng thẳng là một khả năng cần kiểm chứng. Người đã biết đường ngắn nhất có thể không thấy áp lực, trong khi người chưa hiểu luật có thể bối rối thay vì thấy thử thách thú vị.

**Vòng chơi cốt lõi** mô tả chuỗi hành động có ý nghĩa đối với người chơi, chẳng hạn:

1. Đọc vị trí sao, cửa và ô cản.
2. Chọn bước đi tiếp theo theo số lượt còn lại.
3. Quan sát vị trí, sao đã thu và phản hồi của bước vừa thực hiện.
4. Sửa kế hoạch rồi tiếp tục cho tới thắng hoặc hết lượt.

Đây không phải vòng lặp cập nhật mỗi khung hình. Một vòng chơi có thể kéo dài nhiều giây hoặc nhiều phút; một vòng cập nhật là cơ chế chạy của chương trình. Chỉ nhìn thao tác theo lượt cũng không đủ kết luận engine không có vòng cập nhật liên tục.

### 2.2. Lớp kỹ thuật: điều gì làm cho luật và phản hồi đáng tin?

Dùng bảng dưới đây để tránh bỏ sót hệ thống quan trọng, nhưng không bắt buộc game nào cũng có mọi hệ thống:

| Thành phần | Điều cần ghi nhận | Câu hỏi kiểm chứng |
| :--- | :--- | :--- |
| Đầu vào | Loại thiết bị, ánh xạ thao tác, giữ phím hay nhấn một lần | Một lần nhấn có tạo đúng một ý định không? |
| Trạng thái và luật | Dữ liệu của phiên, thứ tự áp dụng quy tắc, bất biến | Bước thắng ở lượt cuối có bị gán nhầm thành thua không? |
| Chuyển động và va chạm | Hệ tọa độ, vật cản, cách xử lý biên | Hình vẽ và vùng được phép di chuyển có nhất quán không? |
| Camera và đồ họa | Thông tin nào được nhìn thấy hoặc bị che | Có thể phân biệt cửa khóa và cửa mở mà không chỉ dựa vào màu không? |
| Âm thanh và phản hồi | Sự kiện nào có tín hiệu và tín hiệu kéo dài bao lâu | Tắt âm thanh có làm mất thông tin thiết yếu không? |
| Lưu và khôi phục | Nội dung được lưu, điểm lưu, phiên bản dữ liệu | Tiếp tục ván có khôi phục đúng số sao và lượt không? |
| Hiệu năng | Thời gian xử lý, thời gian khung hình, bộ nhớ, ngữ cảnh đo | Bước bị chậm ở luật, tải tài nguyên hay trình diễn? |
| Nhiều người và mạng, nếu có | Ai có thẩm quyền, dữ liệu nào đồng bộ, xử lý mất kết nối | Hai máy có thể nhìn khác nhau trong chốc lát mà luật vẫn nhất quán không? |

Bảng là **câu hỏi điều tra**, không phải mô tả kiến trúc đã được phát hiện. Ví dụ thấy hai máy có cùng điểm số không chứng minh game sử dụng một kiểu đồng bộ cụ thể. Một cảnh có nhiều nhân vật cũng không chứng minh họ đều là người chơi trực tuyến.

Trong Godot, tài liệu chính thức phân biệt xử lý theo khung hình và xử lý vật lý theo nhịp cố định. Sự phân biệt này hữu ích khi đặt câu hỏi về thời gian mô phỏng; không được suy từ đó rằng mọi game có cùng cách cài đặt. [Godot: Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html).

## 3. Tách quan sát, suy luận và giả thuyết

Một báo cáo có ích phải cho người đọc biết **điều nào đã thấy, điều nào mới giải thích được bằng một mô hình có thể sai**.

| Loại phát biểu | Ví dụ hợp lệ | Điều không được lén suy thêm |
| :--- | :--- | :--- |
| Quan sát trực tiếp | Sau thao tác đi sang phải, nhân vật đứng ở ô cạnh bên và bộ đếm giảm từ 3 xuống 2 | Chưa biết hệ thống dùng event bus, ECS hay node tree |
| Suy luận có giới hạn | Chuỗi thử hiện tại phù hợp với luật “bước hợp lệ mới mất lượt” | Chưa bao phủ mọi địa hình, kỹ năng hoặc chế độ |
| Giả thuyết cần kiểm tra | Người thử đi vào cửa sớm vì thông báo yêu cầu sao không rõ | Không kết luận đó là nguyên nhân duy nhất |
| Đề xuất | Thử thông báo có số sao còn thiếu, giữ nguyên luật và bản đồ | Chưa được tuyên bố là bản sửa chắc chắn hiệu quả |

Mẫu ghi ngắn:

```text
ID: OBS-03
Bản dựng và tình huống: rules-demo-1, đến cửa với một sao
Dữ kiện: vị trí đổi tới cửa; lượt giảm một; trạng thái vẫn playing
Bằng chứng: log trước/sau và luật phiên bản hiện tại
Diễn giải tạm: cửa đi vào được nhưng chưa kết thúc ván
Chưa biết: người mới có hiểu điều kiện còn thiếu hay không
Kiểm tra tiếp: dùng bản có giao diện và hỏi người thử giải thích vì sao chưa thắng
```

Một nhận xét có thể rất chắc về lớp này nhưng chưa nói được gì về lớp khác. Log chứng minh số sao không tăng hai lần là bằng chứng tốt về luật thu thập. Nó không chứng minh biểu tượng sao dễ nhìn trên điện thoại hoặc âm thanh thu thập dễ nghe.

### Một dấu vết nên gắn với phiên cụ thể

Tối thiểu ghi `session_id`, thứ tự sự kiện, thao tác, trạng thái trước/sau và kết quả. Nếu cần thời gian, phải ghi rõ đơn vị và ý nghĩa: thời điểm nhận input, bắt đầu mô phỏng hay hoàn thành trình diễn. Không gọi tất cả chúng là “độ trễ”.

Với phép đo khoảng thời gian ngắn trong trình duyệt, `performance.now()` trả về dấu thời gian tính bằng mili giây theo mốc thời gian của ngữ cảnh đó. Cần phân biệt nó với thời gian lịch và không trực tiếp so hai giá trị thô từ hai thiết bị như thể cùng một đồng hồ. [MDN: Performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now).

Trong ví dụ theo lượt của bài, thứ tự bước là đủ để kiểm tra luật, nên không thêm mốc thời gian chỉ để bảng trông có vẻ chuyên nghiệp.

## 4. Một quy trình phân tích có thể lặp lại

```mermaid
flowchart TD
    A["Chốt câu hỏi và bản dựng"] --> B["Chơi hoặc chạy kịch bản có ghi chép"]
    B --> C["Tách quan sát khỏi suy luận"]
    C --> D["Mô hình hóa luật, trạng thái và phản hồi"]
    D --> E["Đối chiếu dấu vết với mô hình"]
    E --> F{"Bằng chứng có mâu thuẫn không?"}
    F -->|"Có"| G["Thu hẹp câu hỏi và thêm ca thử"]
    G --> B
    F -->|"Không"| H["Nêu kết luận có giới hạn"]
    H --> I["Đề xuất thay đổi hoặc phép đo tiếp"]
    I --> B
```

### 4.1. Lượt đầu: quan sát trải nghiệm liên tục

Chơi một đoạn đủ để nhận diện mục tiêu, cách học điều khiển, chuỗi hành động lặp lại và điều kiện kết thúc. Đừng dừng ở mọi khung hình khiến trải nghiệm tự nhiên bị phá vỡ. Ghi những thời điểm đáng chú ý để xem lại sau.

Nếu phân tích game chưa biết, không bắt người thử vừa chơi vừa đọc một danh sách dài câu hỏi dẫn dắt. “Bạn đang cố làm gì?” trung tính hơn “Bạn có thấy cửa này quá khó hiểu không?”. Nếu ghi hình hoặc thu dữ liệu từ người khác, xin sự đồng ý và giới hạn thông tin cá nhân thu thập.

### 4.2. Lượt hai: tách các hệ thống và thử nhánh biên

Chạy lại cùng tình huống, chỉ đổi một điều cần kiểm tra. Ví dụ:

- Đến cửa khi chưa có sao, có một sao và có đủ hai sao.
- Đi vào vật cản khi còn nhiều lượt và khi chỉ còn một lượt.
- Thắng ở bước hợp lệ thứ 10.
- Gửi thêm hành động sau khi ván đã kết thúc.
- Bắt đầu lại rồi kiểm tra dữ liệu phiên cũ không còn tác động.

Một ca thử cần **trạng thái xuất phát + hành động + kết quả mong đợi**. “Thử nhiều lần xem có lỗi không” không cho biết đã bao phủ gì.

### 4.3. Lượt ba: đối chiếu thiết kế với bằng chứng kỹ thuật

Đặt hai cột cạnh nhau:

| Ý định thiết kế | Bằng chứng cần tìm |
| :--- | :--- |
| Người chơi cân nhắc từng bước | Có quyết định trước ngã rẽ; không chỉ giữ phím chạy tự động |
| Lỗi thao tác không trừng phạt người chơi mới | Bước bị chặn không trừ lượt; thông báo phân biệt với bước hợp lệ |
| Cửa cho mục tiêu rõ ràng | Người thử có thể giải thích điều kiện thoát trước hoặc sau khi nhận phản hồi |
| Mỗi sao chỉ thu một lần | Trở lại ô sao cũ không tăng số sao hoặc cấp thêm lượt |
| Kết thúc nhất quán | Thắng ở lượt cuối được ưu tiên hơn điều kiện hết lượt |

Hai bằng chứng ở các hàng khác nhau không thay thế cho nhau. Một người giải thích đúng cửa không chứng minh xử lý trạng thái cuối ván đã đúng. Ngược lại, mã luật đúng cũng không chứng minh người chơi hiểu nó.

## 5. Ví dụ hoàn chỉnh: hồ sơ phân tích Đường về trạm

### 5.1. Bối cảnh và đặc tả có thể kiểm tra

Người chơi ở trên một lưới 5 × 5, tọa độ `x` tăng sang phải, `y` tăng xuống dưới. Mỗi thao tác di chuyển hợp lệ đi đúng một ô theo bốn hướng chính. Không có bước chéo, bước chờ hoặc ngẫu nhiên.

```text
       x=0  1  2  3  4
 y=0    .  .  .  .  .
 y=1    .  .  A  .  .
 y=2    P  .  #  .  E
 y=3    .  .  B  .  .
 y=4    .  .  .  .  .

P: xuất phát (0,2)    E: cửa (4,2)
A: sao (2,1)          B: sao (2,3)
#: ô cản (2,2)       .: ô đi được
```

Các quy tắc:

1. Bắt đầu tại `(0,2)`, chưa thu sao, có 10 bước hợp lệ, trạng thái `playing`.
2. Đi ra ngoài lưới hoặc vào ô cản không đổi vị trí, không mất bước và trả phản hồi bị chặn.
3. Mỗi bước được chấp nhận mất một bước còn lại. Đi lại vào một ô đã đi vẫn mất bước.
4. Đặt chân lên ô sao chưa thu thì thu sao đó; trở lại ô sao đã thu không được thu thêm.
5. Cửa là ô có thể đi vào. Đến cửa khi chưa đủ hai sao vẫn ở `playing` nếu còn bước; có phản hồi điều kiện chưa đủ.
6. Khi đến cửa với đủ hai sao, trạng thái thành `won`, kể cả đó là bước hợp lệ thứ 10.
7. Nếu một bước hợp lệ làm hết lượt mà chưa thỏa điều kiện thắng, trạng thái thành `lost`.
8. Khi đã `won` hoặc `lost`, mọi hành động tiếp theo không đổi trạng thái. Bắt đầu ván mới tạo trạng thái mới hoàn toàn.

**Bất biến cần bảo vệ:** vị trí nằm trong lưới và không nằm trên ô cản; lượt còn lại không âm; mỗi sao chỉ được tính một lần; trạng thái kết thúc không bị một input mới vô tình đảo lại thành `playing`.

### 5.2. Mô hình trạng thái và trách nhiệm

| Dữ liệu | Tác dụng | Có phải dữ liệu hiển thị thuần túy không? |
| :--- | :--- | :--- |
| `x`, `y` | Quyết định vị trí, ô cản, thu sao và cửa | Không, là dữ liệu luật |
| `remaining` | Ngân sách hành động còn lại | Không |
| `collected` | Danh tính sao đã thu | Không; chỉ lưu tổng đếm sẽ khó phát hiện thu trùng |
| `phase` | `playing`, `won`, `lost` | Không |
| Màu cửa, vị trí camera, âm lượng | Trình bày trạng thái cho người chơi | Không cần trong lõi luật của ví dụ |

Ta không lưu thêm `canWin` hoặc `doorColor` vào lõi chỉ để tiện hiển thị. Điều kiện cửa đủ sao được suy từ dữ liệu chuẩn. Trong một game lớn, dữ liệu dẫn xuất có thể được cache vì hiệu năng, nhưng phải có quy tắc cập nhật để tránh hai nguồn sự thật mâu thuẫn.

### 5.3. Mã luật tự chứa và dấu vết đầu-cuối

Đoạn JavaScript sau chạy độc lập bằng Node.js hoặc console của trình duyệt có hỗ trợ JavaScript hiện đại. Nó **không dựng giao diện và không mô phỏng thời gian thực**. Vì vậy đầu ra đủ để kiểm tra luật, nhưng không đủ để đánh giá sự dễ đọc, độ mượt hoặc cảm giác điều khiển của một bản game có đồ họa.

```javascript
"use strict";

const WIDTH = 5;
const HEIGHT = 5;
const WALL = "2,2";
const STAR_CELLS = ["2,1", "2,3"];
const EXIT = "4,2";
const DELTAS = Object.freeze({
  up: [0, -1],
  down: [0, 1],
  left: [-1, 0],
  right: [1, 0]
});

function newGame() {
  return { x: 0, y: 2, remaining: 10, collected: [], phase: "playing" };
}

function transition(state, action) {
  if (state.phase !== "playing") {
    return { state, accepted: false, events: ["session_finished"] };
  }
  if (!Object.hasOwn(DELTAS, action)) {
    return { state, accepted: false, events: ["unsupported_action"] };
  }

  const [dx, dy] = DELTAS[action];
  const x = state.x + dx;
  const y = state.y + dy;
  const cell = `${x},${y}`;
  if (x < 0 || x >= WIDTH || y < 0 || y >= HEIGHT || cell === WALL) {
    return { state, accepted: false, events: ["blocked"] };
  }

  const collected = [...state.collected];
  const events = ["moved"];
  if (STAR_CELLS.includes(cell) && !collected.includes(cell)) {
    collected.push(cell);
    events.push("star_collected");
  }

  const remaining = state.remaining - 1;
  const atExit = cell === EXIT;
  const complete = collected.length === STAR_CELLS.length;
  let phase = "playing";

  if (atExit && complete) {
    phase = "won";
    events.push("won");
  } else {
    if (atExit && !complete) events.push("exit_locked");
    if (remaining === 0) {
      phase = "lost";
      events.push("lost");
    }
  }

  return {
    state: { x, y, remaining, collected, phase },
    accepted: true,
    events
  };
}

function replay(actions) {
  let state = newGame();
  const trace = [];
  for (let i = 0; i < actions.length; i += 1) {
    const action = actions[i];
    const result = transition(state, action);
    state = result.state;
    trace.push({
      input: i + 1,
      action,
      accepted: result.accepted,
      cell: `${state.x},${state.y}`,
      stars: state.collected.length,
      remaining: state.remaining,
      phase: state.phase,
      events: result.events.join(" | ")
    });
  }
  return { state, trace };
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const route = [
  "right", "up", "right", "right", "down",
  "down", "left", "right", "up", "right"
];
const win = replay(route);
assert(win.state.phase === "won", "Phải thắng theo đường đi đã đặc tả");
assert(win.state.remaining === 0, "Đường đi dùng đúng 10 bước hợp lệ");
assert(win.state.collected.length === 2, "Phải thu đủ hai sao");
console.table(win.trace);

const afterWin = transition(win.state, "left");
assert(!afterWin.accepted, "Không nhận thêm bước sau kết thúc");
assert(afterWin.state === win.state, "Phiên đã kết thúc không đổi dữ liệu");

const outside = transition(newGame(), "left");
assert(!outside.accepted && outside.state.x === 0 && outside.state.remaining === 10,
  "Đi ra ngoài lưới không đổi trạng thái hoặc mất lượt");

const wall = replay(["right", "right"]);
assert(wall.trace[1].events === "blocked", "Bước thứ hai gặp ô cản");
assert(wall.state.x === 1 && wall.state.remaining === 9,
  "Bước bị chặn không đổi vị trí hoặc trừ thêm lượt");

const earlyExit = replay(["up", "right", "right", "right", "right", "down"]);
assert(earlyExit.state.phase === "playing", "Một sao chưa đủ để thắng");
assert(earlyExit.state.collected.length === 1, "Chỉ đi qua sao A");
assert(earlyExit.state.remaining === 4, "Đã đi sáu bước hợp lệ");
assert(earlyExit.trace.at(-1).events.includes("exit_locked"),
  "Phải có sự kiện giải thích cửa chưa mở");

const exhausted = replay(Array(10).fill("up").map((value, index) =>
  index % 2 === 0 ? value : "down"
));
assert(exhausted.state.phase === "lost", "Hết bước mà chưa thoát thì thua");
assert(exhausted.state.remaining === 0, "Lượt còn lại không âm");

const returnedToStar = replay(["up", "right", "right", "left", "right"]);
assert(returnedToStar.state.collected.length === 1,
  "Quay lại sao A không tạo sao thứ hai");

const invalid = transition(newGame(), "jump");
assert(!invalid.accepted && invalid.state.remaining === 10,
  "Hành động chưa hỗ trợ không tiêu hao lượt");

const restarted = newGame();
assert(restarted.phase === "playing" && restarted.remaining === 10,
  "Ván mới khôi phục lượt và trạng thái");
assert(restarted.collected.length === 0, "Ván mới không giữ sao ván trước");
console.log("PASS: route, boundary, locked exit, loss, duplicate star, restart");
```

Mô hình nhận đầu vào từ trạng thái hợp lệ do `newGame()` và các chuyển trạng thái trước đó tạo ra; nó không phải API nhận save game không đáng tin cậy. Nếu mở chức năng nhập bản lưu từ ngoài, phải bổ sung kiểm tra cấu trúc, giới hạn giá trị và tính nhất quán trước khi gọi `transition()`, không chỉ kiểm tra `phase` là một chuỗi hợp lệ.

Dấu vết mong đợi của đường đi thắng:

| Bước hợp lệ | Hành động | Vị trí sau bước | Sao | Lượt còn lại | Trạng thái |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | Phải | `(1,2)` | 0 | 9 | `playing` |
| 2 | Lên | `(1,1)` | 0 | 8 | `playing` |
| 3 | Phải | `(2,1)` | 1 | 7 | `playing` |
| 4 | Phải | `(3,1)` | 1 | 6 | `playing` |
| 5 | Xuống | `(3,2)` | 1 | 5 | `playing` |
| 6 | Xuống | `(3,3)` | 1 | 4 | `playing` |
| 7 | Trái | `(2,3)` | 2 | 3 | `playing` |
| 8 | Phải | `(3,3)` | 2 | 2 | `playing` |
| 9 | Lên | `(3,2)` | 2 | 1 | `playing` |
| 10 | Phải | `(4,2)` | 2 | 0 | `won` |

### 5.4. Giải thích các quyết định thiết kế

**Tách luật khỏi trình diễn.** `transition()` không biết âm thanh, hoạt ảnh hay DOM. Có thể phát lại cùng chuỗi hành động để kiểm tra kết quả luật trước khi dựng giao diện. Bản có đồ họa vẫn phải kiểm tra lớp ánh xạ input và phản hồi; kiểm thử lõi không thay thế kiểm thử toàn bộ game.

**Lưu danh tính sao, không chỉ lưu tổng.** Nếu chỉ tăng `starCount` mỗi khi bước vào ô sao mà không đánh dấu sao đã thu, người chơi có thể đi ra rồi quay lại để nhận cùng sao nhiều lần. Dữ liệu `collected` cho phép diễn đạt đúng bất biến “hai vật phẩm khác nhau”.

**Ưu tiên thắng trước hết lượt.** Hai điều kiện cùng có thể đúng ở bước 10: đã dùng hết lượt và đã tới cửa với đủ sao. Thứ tự trong code phản ánh quyết định thiết kế, không phải chi tiết triển khai tùy tiện. Đổi thứ tự có thể biến đường đi được thiết kế là hợp lệ thành thất bại.

**Cho phép đứng ở cửa chưa đủ điều kiện.** Đây là quy ước của chính ví dụ, không phải luật mặc định của mọi game. Sự kiện `exit_locked` giúp giao diện giải thích thay vì im lặng. Trong bản chơi thật, thông báo như “Cần thêm 1 sao để thoát” có thể dễ hiểu hơn “Không thể”; cần thử trước khi kết luận.

**Không trừ lượt cho bước bị chặn.** Quyết định này giảm tổn thất do thao tác hướng vào tường nhưng không làm game tự động dễ hiểu. Nếu game không phản hồi, người chơi vẫn có thể nghĩ phím hỏng. Tín hiệu bị chặn phải khác bước thành công và không chỉ phụ thuộc vào âm thanh hoặc một màu duy nhất.

### 5.5. Kết luận nào được phép và kết luận nào chưa được phép?

Từ mã luật và dấu vết đã nêu, có thể kiểm tra đường đi thắng, cửa khóa, thu sao một lần, lượt cuối và đầu vào sau kết thúc. Không được viết rằng “người mới đều thích game” hoặc “game đạt 60 FPS” vì ví dụ không có phiên thử người dùng hay bộ dựng hình.

Một bản kết luận đúng phạm vi có thể là:

> Với luật `rules-demo-1`, chuỗi 10 hành động được chỉ định kết thúc tại cửa với hai sao và trạng thái thắng. Những ca thử kèm theo kiểm tra bước bị chặn không mất lượt, cửa chưa đủ sao không kết thúc sớm, thu sao không trùng và trạng thái cuối không nhận thêm bước. Chưa có bằng chứng về sự dễ hiểu của giao diện, cảm giác điều khiển, hiệu năng dựng hình hoặc mức hấp dẫn đối với người chơi.

Đề xuất tiếp theo cũng phải tương ứng với điều chưa biết: dựng một bản hiển thị tối thiểu, cho người mới thử cùng kịch bản, hỏi họ giải thích điều kiện cửa và ghi lại chỗ họ hiểu khác dự kiến. Chưa cần thêm nhiều màn, hệ thống trang bị hoặc kết nối trực tuyến chỉ để trả lời câu hỏi này.

## 6. Phân tích hiệu năng mà không nhầm với độ khó

“Game phản hồi chậm” có thể chỉ ít nhất ba vấn đề khác nhau:

- **Độ trễ thao tác:** thời gian từ input đến khi người chơi thấy hoặc nghe kết quả.
- **Nhịp khung hình:** thời gian dựng các khung có ổn định không; khựng ngắn có thể bị che nếu chỉ xem trung bình.
- **Nhịp thiết kế:** animation, thời gian chờ hoặc quy tắc theo lượt cố ý làm hành động diễn ra chậm.

Không sửa cả ba bằng cách “tăng tốc nhân vật”. Trước hết xác định lớp nào tạo chậm và chậm trong điều kiện nào.

Nếu mục tiêu là 60 khung hình/giây, khoảng thời gian trung bình tương ứng là `1000 / 60 ≈ 16,67 ms` mỗi khung. Đây là phép quy đổi ngân sách, không phải số đo của ví dụ. Thời gian khung có phân bố không đều thì một giá trị trung bình không đủ mô tả cảm giác khựng. Cần nêu thiết bị, độ phân giải, bản dựng, kịch bản, cách lấy mẫu và các phân vị như p95/p99 khi dùng chúng.

Ví dụ một ca đo có ý nghĩa: “Chạy cùng đường camera trong 60 giây ở cùng thiết lập, ghi thời gian khung và đánh dấu lần tải cảnh; lặp lại sau khi cảnh đã được nạp.” Một ca đo không có ý nghĩa: “Máy mình thấy mượt nên bản di động chắc cũng ổn.”

Với phân tích theo hộp đen, chỉ có thể báo những gì công cụ thực sự đo. Một video 30 FPS không chứng minh luồng mô phỏng trong game cũng chạy 30 lần/giây. Không được đổi một chỉ số dễ thu thành một kết luận về hệ thống không quan sát được.

## 7. Từ vấn đề sang một thay đổi có thể kiểm chứng

Sau khi phát hiện vấn đề, viết một thẻ đề xuất nhỏ thay vì một danh sách tính năng lớn:

```text
Vấn đề: Một người thử đến cửa với một sao và nói “cửa không hoạt động”.
Bằng chứng hiện có: Ghi chép của một phiên; chưa có cơ sở suy rộng.
Giả thuyết: Điều kiện hai sao chưa được truyền đạt đủ rõ.
Thay đổi thử: Ghi “1/2 sao, cần thêm 1 sao” tại cửa và trong HUD.
Giữ nguyên: Bản đồ, luật tiêu hao lượt, vị trí sao và đường đi.
Kiểm tra: Hỏi người thử giải thích cửa cần gì, ghi hành động sau phản hồi.
Điều kiện xem xét tiếp: Nếu đã hiểu cửa nhưng vẫn bỏ cuộc, điều tra giới hạn lượt
và khả năng lập kế hoạch thay vì tiếp tục tăng độ nổi của thông báo.
```

Nếu thay cả vị trí cửa, số lượt, tốc độ, màu sắc và phần thưởng cùng lúc, rất khó biết thay đổi nào tạo khác biệt. Trong một nghiên cứu chính thức, cần thiết kế mẫu, cách phân nhóm và phân tích phù hợp. Ở giai đoạn học và nguyên mẫu nhỏ, điều quan trọng trước mắt là không tuyên bố quan hệ nhân quả từ vài phiên quan sát không được kiểm soát.

Ưu tiên sửa dựa trên tác động và bằng chứng. Lỗi nhân đôi sao phá vỡ luật cốt lõi có thể cần xử lý trước việc căn lại biểu tượng. Nhưng một tín hiệu không thể phân biệt đối với nhóm người chơi mục tiêu cũng có thể chặn hoàn toàn việc chơi; “chỉ là giao diện” không đồng nghĩa với mức ưu tiên thấp.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao gây vấn đề | Cách làm có ích hơn |
| :--- | :--- | :--- |
| Kể lại mọi sự kiện trong màn chơi | Có nhiều nội dung nhưng không giải thích được quyết định hay hệ thống | Chọn một vòng chơi, chỉ ra hành động, trạng thái và phản hồi |
| Đoán kiến trúc qua ảnh chụp | Nhiều cách cài đặt cho cùng một biểu hiện | Gắn nhãn suy luận và nêu cần bằng chứng nào để xác nhận |
| Đồng nhất ý định và cảm nhận | Luật có thể đúng nhưng người chơi hiểu khác | Ghi riêng mục tiêu thiết kế, hành vi quan sát và lời giải thích của người chơi |
| Chỉ thử đường đi thành công | Dễ bỏ sót trạng thái cuối, biên bản đồ và điều kiện thiếu | Viết ca thử trước/sau rõ ràng cho cả nhánh thất bại |
| Đổi nhiều hệ thống cùng lúc | Không biết nguyên nhân của kết quả mới | Chọn một giả thuyết và giữ các điều kiện còn lại ổn định khi khả thi |
| Dùng số trung bình làm kết luận duy nhất | Che khuất khựng, khác biệt nhóm hoặc lỗi hiếm nhưng quan trọng | Xem dấu vết, phân bố và các tình huống cụ thể |
| Cho điểm “vui 8/10” mà không nêu đối tượng và cách thu | Số trông chính xác nhưng không hỗ trợ quyết định | Mô tả câu hỏi, người thử, bối cảnh và giới hạn suy rộng |
| Gọi log luật là bằng chứng cho toàn bộ sản phẩm | Bỏ qua input, hình ảnh, âm thanh, thiết bị và cách hiểu của người chơi | Nêu lớp đã kiểm tra và lập kế hoạch cho các lớp chưa kiểm tra |

## Bài thực hành

### Bài 1. Phân loại phát biểu theo mức bằng chứng

Với bản `rules-demo-1`, người phân tích ghi ba câu:

1. “Chuỗi 10 bước trong bảng kết thúc với `phase = won`.”
2. “Game chắc dùng ECS vì các đối tượng hoạt động độc lập.”
3. “Thông báo `exit_locked` có thể chưa đủ giúp người mới hiểu vì sao không thắng.”

Phân loại mỗi câu thành quan sát/kiểm chứng, suy luận chưa được chứng minh hoặc giả thuyết. Viết lại câu thứ hai để không vượt quá dữ kiện và đề xuất bằng chứng cần bổ sung.

### Bài 2. Lập dấu vết cho đường đi bị chặn

Bắt đầu ván mới. Gửi lần lượt `right`, `right`, `up`, `right`. Lập bảng gồm vị trí, lượt còn lại, sao đã thu, hành động được nhận hay không và sự kiện. Giải thích vì sao số input không bằng số bước hợp lệ.

### Bài 3. Chọn một thay đổi và ca thử

Giả sử một phiên có giao diện cho thấy người thử đứng ở cửa khi có một sao, bấm tiếp ba lần rồi hỏi “có phải cửa bị lỗi không?”. Dữ kiện này là ví dụ giả định, không phải kết quả nghiên cứu. Đề xuất một thay đổi phản hồi, hai thứ cần giữ nguyên và một câu hỏi trung tính dùng sau phiên. Nêu một kết luận bạn **chưa được phép** đưa ra.

### Bài 4. Tổng hợp số đo thành một quyết định điều tra

Nhóm cung cấp hai mẫu **giả lập để luyện tính**, không phải phép đo từ mã console của bài. Mỗi mẫu là mười khoảng thời gian khung hình liên tiếp, đơn vị mili giây, lấy từ hai bản dựng có đồ họa A và B trên cùng máy, cùng độ phân giải và cùng đoạn camera:

- A: `16, 16, 16, 16, 46, 16, 16, 16, 16, 16`.
- B: `18, 18, 18, 18, 18, 18, 18, 18, 18, 18`.

Ngưỡng đánh dấu một khoảng dài trong bài này là **lớn hơn 33,33 ms**; đó là ngưỡng phân tích do nhóm đặt, không phải tiêu chuẩn phổ quát. Hãy nộp:

1. Bảng tính trung bình và số khoảng vượt ngưỡng cho từng mẫu.
2. Hai câu kết luận: một điều mẫu trực tiếp cho biết và một điều mẫu **không** chứng minh về mục tiêu 60 FPS ổn định.
3. Một kế hoạch kiểm tra tiếp gồm kịch bản giữ cố định, dữ kiện phải lưu và cách khoanh vùng nguyên nhân. Chọn việc thu thêm bằng chứng, không mặc định sửa thuật toán va chạm chỉ vì mẫu A có một khoảng dài.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1.** Câu 1 là kết quả có thể kiểm chứng từ chuỗi input và mô hình luật; phải nói rõ đã chạy hay mới đối chiếu bằng tay. Câu 2 là suy luận về kiến trúc không có cơ sở từ biểu hiện đã nêu. Có thể viết: “Các đối tượng có hành vi được quan sát là tách biệt; chưa biết cách tổ chức dữ liệu và cập nhật nội bộ.” Muốn xác nhận ECS cần mã nguồn, tài liệu kiến trúc đáng tin cậy hoặc thông tin kỹ thuật được công bố, không chỉ thêm ảnh chụp. Câu 3 là giả thuyết về khả năng hiểu phản hồi, cần kiểm tra bằng bản hiển thị và người thử.

**Bài 2.** Sau `right`: `(1,2)`, 9 lượt, 0 sao, nhận bước, `moved`. Lần `right` tiếp theo hướng vào `(2,2)` bị chặn: vẫn `(1,2)`, 9 lượt, 0 sao, không nhận bước, `blocked`. Sau `up`: `(1,1)`, 8 lượt, 0 sao, `moved`. Sau `right`: `(2,1)`, 7 lượt, 1 sao, `moved` và `star_collected`. Có bốn input nhưng chỉ ba bước được chấp nhận; ngân sách bước phản ánh luật, không chỉ đếm số phím đã gửi.

**Bài 3.** Có thể thêm “Cần thêm 1 sao để thoát” và bộ đếm `1/2` thay cho một tín hiệu khóa chung chung. Giữ nguyên vị trí cửa/sao và số lượt để tập trung điều tra cách hiểu. Hỏi “Theo bạn, cần làm gì tiếp để kết thúc màn?” thay vì “Thông báo mới có rõ hơn không?”. Chưa được kết luận mọi người chơi đều khó hiểu cửa, thay đổi chắc chắn tăng tỷ lệ hoàn thành hoặc giới hạn 10 lượt đang cân bằng tốt. Một phiên chỉ cung cấp dấu hiệu cho câu hỏi tiếp theo.

**Bài 4.** Bảng tổng hợp:

| Mẫu | Tổng thời gian của 10 khoảng | Trung bình mỗi khoảng | Số khoảng lớn hơn 33,33 ms |
| :--- | :--- | :--- | :---: |
| A | `9 × 16 + 46 = 190 ms` | `190 / 10 = 19 ms` | 1 |
| B | `10 × 18 = 180 ms` | `180 / 10 = 18 ms` | 0 |

Trong đúng hai đoạn giả lập này, B có trung bình thấp hơn và không có khoảng vượt ngưỡng đã đặt; A có một khoảng 46 ms mà chỉ xem trung bình có thể bỏ qua. Chưa được kết luận B luôn mượt hơn hoặc một trong hai bản duy trì ổn định 60 FPS: mẫu chỉ có mười khoảng, và ngay trung bình 18 ms của B vẫn lớn hơn ngân sách xấp xỉ 16,67 ms/khung của 60 FPS. Không lấy trung bình hai giá trị FPS tức thời để thay phép tính thời gian khung.

Một kế hoạch phù hợp là phát lại cùng đường camera nhiều lượt đủ dài, tách lượt tải lạnh và lượt đã nạp tài nguyên, giữ thiết bị/độ phân giải/thiết lập cố định giữa A và B. Lưu mã bản dựng, mã phiên, khoảng thời gian từng khung và dấu mốc như tải tài nguyên hoặc bắt đầu bước mô phỏng. Nếu có công cụ đo nội bộ, đối chiếu phần xử lý luật, tải tài nguyên và dựng hình tại các khung dài để thu hẹp nguyên nhân; nếu chỉ có quan sát hộp đen, báo giới hạn đó và chỉ kết luận về dấu vết đo được. Phép đo mới phải xảy ra trước quyết định sửa hệ thống cụ thể, vì hai mẫu hiện tại không quy được nguyên nhân cho va chạm, camera hay GPU.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao vòng chơi cốt lõi không đồng nghĩa với vòng cập nhật mỗi khung hình?
2. Tại sao dữ liệu `collected` cần danh tính sao chứ không chỉ một bộ đếm?
3. Trong ví dụ, vì sao phải xét thắng trước điều kiện hết lượt?
4. Một video cho thấy nhân vật giật có đủ chứng minh lỗi nằm ở thuật toán va chạm không?
5. Khi log của một lần chạy trái với bảng luật dự kiến, vì sao không nên sửa ngay bảng luật để khớp log?

<details>
<summary>Gợi ý trả lời Câu hỏi tự kiểm tra 1–5</summary>

1. Vòng chơi mô tả chuỗi quyết định và phản hồi có ý nghĩa với người chơi; vòng cập nhật là cơ chế chương trình tiến triển mô phỏng và trình diễn. Một quyết định có thể kéo dài nhiều lần cập nhật, và một game theo lượt vẫn có thể cập nhật hình ảnh liên tục.
2. Bộ đếm chỉ nói có bao nhiêu; danh tính cho phép biết sao nào đã thu để không cộng lại khi quay lại ô cũ. Trạng thái phải đủ để phân biệt các lịch sử có hệ quả khác nhau.
3. Ở bước thứ 10, điều kiện đủ sao tại cửa và còn 0 lượt cùng đúng. Đặc tả cho phép thắng ở bước cuối, nên thứ tự xử lý phải bảo vệ quyết định đó.
4. Chưa đủ. Có thể do nhịp khung, camera, tải tài nguyên, video ghi lại hoặc nhiều lớp khác. Cần kịch bản tái hiện và phép đo phù hợp trước khi quy nguyên nhân.
5. Log có thể đến từ sai bản dựng, trạng thái xuất phát khác hoặc lỗi ghi nhận; cũng có thể mã đang sai so với đặc tả. Cần giữ lại dấu vết, kiểm tra phiên bản/đầu vào, tái hiện mâu thuẫn và xác nhận luật mong muốn trước khi đổi đặc tả hoặc mã. Đổi bảng chỉ để khớp một lần chạy sẽ xóa mất dấu hiệu lỗi và khiến báo cáo tự xác nhận chính nó.

</details>

## Checklist nghiệm thu báo cáo phân tích

- [ ] Ghi rõ câu hỏi, bản dựng, chế độ, nền tảng và những lớp không được kiểm tra.
- [ ] Tách ít nhất một luật, một hành vi phát sinh và một trải nghiệm mong muốn; không dùng ý định thay kết quả quan sát.
- [ ] Gắn nhãn quan sát, suy luận và giả thuyết trong các kết luận quan trọng.
- [ ] Mô hình trạng thái đủ phân biệt sao đã thu, lượt còn lại và phiên đã kết thúc.
- [ ] Bảng dấu vết khớp kết quả cho chuỗi thắng mười bước, kể cả thắng đúng bước cuối.
- [ ] Có ca thử bước bị chặn không mất lượt, sao không thu hai lần và input sau kết thúc không đổi trạng thái.
- [ ] Không gọi kết quả chạy lõi JavaScript là bằng chứng về hình ảnh, âm thanh, độ trễ thiết bị hoặc phản ứng của người chơi.
- [ ] Mỗi số đo thời gian có đơn vị, điểm bắt đầu/kết thúc và điều kiện thu; không so trực tiếp đồng hồ thô của hai thiết bị.
- [ ] Đề xuất tiếp theo nêu giả thuyết, điều giữ nguyên, bằng chứng cần thu và kết luận chưa được phép suy rộng.
- [ ] Các bảng, phép tính và nguồn tham khảo đã được đối chiếu; đáp án thực hành và tự kiểm tra nằm trong các khối gấp riêng.

## Tổng kết

Một bản phân tích đáng tin đi từ câu hỏi rõ ràng tới quan sát có dấu vết, mô hình luật, kiểm tra biên và kết luận đúng phạm vi. Góc nhìn thiết kế giải thích ý nghĩa của lựa chọn và trải nghiệm mong muốn; góc nhìn kỹ thuật kiểm tra dữ liệu, thứ tự xử lý và khả năng truyền đạt kết quả. Hai lớp bổ sung cho nhau, không lớp nào tự chứng minh thay lớp còn lại.

Hãy kết thúc báo cáo bằng **điều đã biết, điều chưa biết và phép thử tiếp theo nhỏ nhất có thể giảm bất định**. Đó là cách biến việc chơi và xem mã thành một quyết định phát triển có thể bảo vệ bằng bằng chứng.

## Tài liệu tham khảo

- [Hunicke, LeBlanc và Zubek — MDA: A Formal Approach to Game Design and Game Research](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/): nguồn nghiên cứu gốc cho việc nối quy tắc, hành vi phát sinh và trải nghiệm khi phân tích game.
- [Godot Engine — Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html): tài liệu chính thức giúp phân biệt nhịp xử lý theo khung hình với xử lý vật lý; dùng để đặt câu hỏi kỹ thuật, không để suy đoán engine của game khác.
- [MDN — Performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now): cách đọc dấu thời gian độ phân giải cao và các giới hạn khi dùng để đo khoảng thời gian trong một ngữ cảnh JavaScript.
