# Xử lý tình huống biên, hòa và hành động không hợp lệ

> Trọng tâm bài học là làm cho luật chơi có câu trả lời nhất quán tại những điểm mà hai điều kiện cùng đúng, dữ liệu vừa chạm giới hạn hoặc một yêu cầu không còn phù hợp với trạng thái hiện tại. Nguyên tắc cốt lõi: xác định kết quả từ dữ kiện và thứ tự xử lý đã công bố, rồi ghi nhận một lần; không để thứ tự callback, hiệu ứng hoặc thao tác gửi lại tự quyết định luật.

## Mục tiêu học tập

- Phân biệt dữ liệu sai dạng, hành động trái luật, hành động hợp lệ nhưng bất lợi và lỗi của hệ thống.
- Viết quy ước rõ cho ngưỡng, thời điểm đánh giá và ưu tiên giữa các điều kiện kết thúc.
- Xử lý hòa theo mô hình theo lượt hoặc đồng thời mà không dựa vào thứ tự duyệt người chơi.
- Thiết kế phép chuyển trạng thái không cập nhật dở dang khi một hành động bị từ chối.
- Lập bảng ca biên và đối chiếu trạng thái, kết quả, phản hồi sau từng ca.

## 1. Nhận diện đúng loại tình huống trước khi xử lý

Trong một nguyên mẫu, đường chơi thuận lợi thường được viết trước: nhân vật đủ năng lượng, nút được bấm đúng lúc, vật phẩm còn tồn tại và chỉ một điều kiện thắng xuất hiện. Tuy nhiên, trải nghiệm thật còn có nhấn đúp, đầu vào cũ, đổi màn khi hiệu ứng chưa xong, tài nguyên vừa hết và hai người cùng đạt mục tiêu. Các tình huống này thuộc phạm vi thiết kế luật và quản lý trạng thái, không chỉ là phần sửa lỗi giao diện.

Bốn câu hỏi nên đặt cho mỗi hành động:

1. Yêu cầu có biểu diễn đúng một hành động mà game hỗ trợ không?
2. Hành động có được phép trong trạng thái hiện tại không?
3. Nếu được phép, nó tạo ra hệ quả nào, kể cả khi người chơi không được lợi?
4. Phản hồi nào giúp người chơi hiểu kết quả mà không sửa luật một lần nữa?

| Loại tình huống | Ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| Sai dạng hoặc sai miền dữ liệu | Chỉ số ô là `2.5`, tọa độ là `NaN`, thiếu mã người chơi | Từ chối ở ranh giới nhận lệnh, không diễn giải thành một hành động khác |
| Đúng dạng nhưng trái luật hiện tại | Muốn dùng kỹ năng cần 2 năng lượng khi chỉ có 1 | Từ chối theo luật, giữ tài nguyên và giải thích điều kiện chưa đạt |
| Hợp lệ nhưng bất lợi | Chọn nghỉ khi đang đủ năng lượng, chấp nhận mất một lượt cơ hội | Thực thi hệ quả đã quy định; không sửa lựa chọn chỉ vì thuật toán cho rằng nó kém |
| Hai điều kiện cùng đúng | Cả hai người đạt mục tiêu trong cùng lượt đồng thời | Dùng chính sách hòa hoặc ưu tiên đã chốt trước khi chơi |
| Yêu cầu đến muộn hoặc gửi lại | Gói của vòng 2 được nhận sau khi đã chốt vòng 2 | Nhận diện vòng/phiên, không áp dụng lại vào vòng hiện tại |
| Lỗi trạng thái nội bộ | Bộ đếm vật phẩm âm dù mọi thao tác hợp lệ đều phải giữ nó không âm | Xem là lỗi triển khai hoặc dữ liệu, ghi dấu vết và phục hồi có kiểm soát; không đổ thành lỗi thao tác của người chơi |

**Một hành động hợp lệ không nhất thiết làm tăng tiến độ.** Nếu luật cho phép chờ, bỏ lượt hoặc thử một nước đi rủi ro, kết quả không tốt vẫn có thể là kết quả đúng. Ngược lại, thông báo “không đủ tài nguyên” không được đi kèm với việc đã trừ một phần tài nguyên.

Phân loại này còn giúp chọn âm thanh và hình ảnh phản hồi. Một động tác bị chặn vì thiếu năng lượng cần gợi ý về điều kiện; nó không nên phát hiệu ứng thành công rồi âm thầm hoàn trả. Một ván hòa cần được thể hiện như kết quả hợp lệ nếu đó là kết quả luật cho phép, thay vì hiện dòng lỗi chung.

## 2. Biến “tình huống biên” thành điều kiện có thể kiểm tra

### 2.1. Ghi rõ miền giá trị và dấu so sánh

“Đủ gần”, “còn thời gian” và “đạt điểm” chưa phải điều kiện hoàn chỉnh. Cần xác định đại lượng, đơn vị và phép so sánh:

| Mô tả chưa đủ rõ | Quy ước có thể triển khai |
| --- | --- |
| Chạm vật phẩm thì nhặt | Khoảng cách tâm không vượt bán kính tương tác: `distance <= radius` |
| Có năng lượng thì dùng được | Năng lượng hiện tại ít nhất bằng chi phí: `energy >= cost` |
| Có thể đặt ở mép bản đồ | Chỉ số nguyên thỏa `0 <= x < width` và `0 <= y < height` |
| Hết giờ thì kết thúc | Sau khi hoàn tất xử lý của tick giới hạn đã quy định, chốt kết quả một lần |
| Đủ điểm thì thắng | Sau khi giải quyết hành động hợp lệ, kiểm tra `score >= target` trên trạng thái mới |

Với chi phí 2, bộ ba kiểm tra hữu ích là năng lượng 1, 2 và 3. Với lưới có chiều rộng 5, các chỉ số gần biên là `-1`, `0`, `4`, `5`. Những ca này không thay thế toàn bộ kiểm thử nhưng giúp phát hiện việc dùng sai `<` và `<=`.

Không tự ép kiểu đầu vào ở lõi luật. Nếu giao diện nhận chuỗi `"2"`, lớp giao diện có thể chuyển nó thành số sau khi kiểm tra định dạng. Lõi luật nên có hợp đồng rõ về việc nó nhận số hay chuỗi. Trong JavaScript, `Number.isInteger` kiểm tra số nguyên mà không biến chuỗi số thành số; đặc tả của phép kiểm tra này nằm trong [ECMAScript: Number.isInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.isinteger). Kiểm tra nguyên vẫn phải đi cùng giới hạn miền, vì số nguyên âm hoặc quá lớn có thể không hợp lệ với game.

### 2.2. Xác định thời gian của luật, không suy từ hình ảnh

Hai hiệu ứng cùng xuất hiện trong một khung hình không chứng minh hai hành động đồng thời theo luật. Cần nói rõ đơn vị giải quyết:

- **Theo lượt:** một hành động được chấp nhận có thứ tự trước hành động khác.
- **Theo vòng đồng thời:** hệ thống thu đủ lựa chọn rồi giải quyết trên cùng ảnh chụp trạng thái đầu vòng.
- **Theo tick mô phỏng:** các sự kiện được gắn vào bước thời gian xác định; hệ thống có chính sách cho sự kiện cùng tick.

Số khung hình hiển thị và số tick mô phỏng có thể khác nhau. Nếu người chơi A thắng chỉ vì đối tượng A nằm trước trong danh sách cập nhật, đó là ưu tiên do cấu trúc chương trình, trừ khi chính thiết kế đã công bố nó. Chương [Update Method của Robert Nystrom](https://github.com/munificent/game-programming-patterns/blob/master/book/update-method.markdown) là tài liệu của tác giả về mô hình cập nhật từng đối tượng và những hệ quả cần lưu ý của thứ tự cập nhật.

Khi dùng số thực, cũng không thêm một hằng “sai số” tùy ý rồi gọi là công bằng. Với tiền, điểm và lượt có thể mô hình hóa bằng số nguyên, nên ưu tiên đơn vị nguyên phù hợp. Với thời gian hoặc khoảng cách liên tục, sai số cần có đơn vị, phạm vi và quy ước phân loại ở biên; không dùng nó để che lỗi chọn thời điểm kiểm tra.

### 2.3. Tách phiên, vòng và lần gửi

Một lệnh nên mang đủ thông tin để xác định nó thuộc bối cảnh nào. Mã phiên trả lời “ván nào”; số vòng trả lời “ảnh chụp trạng thái nào”; mã lần gửi, nếu có, trả lời “yêu cầu truyền thông nào”. Chúng không thay thế nhau.

Ví dụ, nút xác nhận vòng 3 gửi lại sau khi giao diện đã chuyển sang vòng 4. Không được lấy dữ kiện vòng 3 áp dụng vào vòng 4 chỉ vì tên hành động vẫn là `charge`. Khi ván đã kết thúc, callback chậm cũng không được mở lại ván hoặc cộng thêm điểm. Chặn nút ở giao diện giúp giảm nhầm lẫn, nhưng lõi luật vẫn cần kiểm tra phiên và trạng thái.

## 3. Từ chối hành động mà không để lại cập nhật dở dang

Một phép chuyển trạng thái có thể được mô tả bằng bốn phần:

```text
(trạng thái trước, yêu cầu) -> (chấp nhận/từ chối, trạng thái sau, lý do, sự kiện)
```

Với chính sách “hành động không hợp lệ không mất lượt”, điều kiện cần giữ là:

```text
Nếu từ chối: trạng thái nghiệp vụ sau = trạng thái nghiệp vụ trước.
```

Thông báo giao diện hoặc nhật ký chẩn đoán có thể thay đổi, nhưng năng lượng, điểm, vị trí, số vòng và quyền nhận thưởng không được thay đổi. Cần phân biệt nhật ký nhận yêu cầu với sự kiện nghiệp vụ thành công: ghi `ActionRejected` để chẩn đoán không đồng nghĩa với phát `EnergySpent`.

Quy trình an toàn ở mức nguyên mẫu:

1. Kiểm tra cấu trúc và định danh bối cảnh.
2. Kiểm tra pha chơi và điều kiện của hành động.
3. Tính thay đổi dự kiến trên bản nháp, chưa công bố cho hệ thống khác.
4. Giải quyết tương tác giữa các thay đổi theo chính sách đã chọn.
5. Đánh giá kết thúc và chốt trạng thái mới.
6. Phát sự kiện mô tả kết quả đã được chốt; giao diện và âm thanh đọc các sự kiện đó.

```mermaid
flowchart TD
    A["Nhận yêu cầu cho phiên và vòng"] --> B["Kiểm tra dạng dữ liệu và bối cảnh"]
    B -->|"Không đạt"| R["Từ chối, giữ trạng thái nghiệp vụ"]
    B -->|"Đạt"| C["Kiểm tra luật trên trạng thái đầu vòng"]
    C -->|"Không hợp lệ"| R
    C -->|"Hợp lệ"| D["Tính bản nháp của cả vòng"]
    D --> E["Giải quyết xung đột và điều kiện kết thúc"]
    E --> F["Chốt duy nhất một trạng thái mới"]
    F --> G["Phát sự kiện cho hình ảnh và âm thanh"]
```

Một lỗi thường gặp là trừ chi phí ngay khi bắt đầu xử lý rồi mới kiểm tra đích đến. Nếu sau đó nhận ra đích ngoài bản đồ, việc hoàn tác có thể bỏ sót bộ đếm hoặc hiệu ứng. Kiểm tra trước, tính bản nháp và chốt sau giúp giảm dạng lỗi này.

“Nguyên tử” trong bài này chỉ có nghĩa **người quan sát lõi luật không nhận một nửa kết quả** của một lần giải quyết. Nó không tự cung cấp giao dịch cơ sở dữ liệu hay tính nguyên tử giữa nhiều máy. Khi đưa ví dụ lên hệ thống nhiều người chơi thật, còn phải xác định nơi có quyền chốt trạng thái, quản lý mất kết nối, lưu trữ và xử lý lỗi. Không nên gán những bảo đảm đó cho một hàm JavaScript cục bộ.

## 4. Thiết kế hòa và ưu tiên kết thúc có chủ đích

### 4.1. Trước hết xác định “cùng lúc” có nghĩa gì

Trong game theo lượt, A hoàn tất mục tiêu ở lượt của A có thể kết thúc ván trước lượt B. Trong game giải quyết đồng thời, kết quả của A và B phải được tính từ cùng trạng thái ban đầu, rồi mới xác định ai đạt mục tiêu. Hai quy tắc đều có thể hợp lý nhưng tạo chiến thuật khác nhau.

Giả sử hai người cùng cần 4 điểm. Trước vòng, mỗi người có 2 điểm và đủ năng lượng. Mỗi lệnh nạp hợp lệ tăng 2 điểm. Nếu mô hình là đồng thời, trạng thái sau vòng là A=4 và B=4. Chọn A thắng vì mã kiểm tra A trước đã làm thay đổi luật đồng thời thành ưu tiên ẩn.

Các chính sách khi cùng đạt mục tiêu có thể là:

- Hòa và kết thúc ván.
- So sánh một chỉ số phụ đã định nghĩa, chẳng hạn tài nguyên còn lại.
- Mở một vòng phụ có mục tiêu, giới hạn và cách xử lý hòa tiếp rõ ràng.
- Chia phần thưởng theo một quy tắc khác với điểm xếp hạng.

Không chọn một chính sách chỉ vì nó dễ viết hơn. Vòng phụ có thể làm tăng thời lượng phiên; chỉ số phụ có thể tạo động cơ tích trữ; chia phần thưởng có thể phù hợp hợp tác nhưng không phù hợp giải đấu. Bài học này dùng hòa kết thúc để giữ nguyên mẫu nhỏ.

### 4.2. Dùng bảng quyết định thay cho nhiều câu `if` rời rạc

Một bảng đánh giá sau vòng đồng thời có thể như sau:

| A đạt mục tiêu | B đạt mục tiêu | Đã hết số vòng | Kết quả |
| --- | --- | --- | --- |
| Có | Có | Bất kỳ | Hòa do cùng đạt mục tiêu |
| Có | Không | Bất kỳ | A thắng |
| Không | Có | Bất kỳ | B thắng |
| Không | Không | Chưa | Tiếp tục |
| Không | Không | Rồi | So điểm; cao hơn thắng, bằng nhau hòa |

Bảng này đã quyết định rõ: điều kiện mục tiêu được xét trước luật hết vòng. Đây là **lựa chọn thiết kế của ví dụ**, không phải quy tắc chung bắt buộc cho mọi game. Nếu dự án muốn “hết giờ là thất bại bất kể bước cuối” thì phải viết bảng khác và truyền đạt khác cho người chơi.

Không lưu độc lập ba cờ `wonA`, `wonB`, `isDraw` rồi cập nhật chúng ở ba callback. Nên lưu một kết quả có miền giá trị rõ, chẳng hạn `null | "A" | "B" | "draw"`, cùng pha `playing | finished`. Việc có một kết quả duy nhất giúp tránh vừa hiển thị hòa vừa cấp phần thưởng thắng. Mô hình trạng thái và chuyển trạng thái có thể tra sâu hơn ở [State của Robert Nystrom](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown).

### 4.3. Phân biệt hòa với chưa có kết quả

- **Hòa:** luật đã kết thúc ván với kết quả bằng nhau hoặc chính sách hòa.
- **Đang chờ:** chưa đủ thông tin để giải quyết một vòng.
- **Hủy ván:** ván chấm dứt theo chính sách hủy, có thể không tính xếp hạng.
- **Không xác định do lỗi:** chưa có bằng chứng đủ tin cậy để chốt.

Nếu mất kết nối, không tự gọi là hòa trừ khi luật có chính sách đó. Nếu hai máy hiển thị khác nhau, đó chưa phải bằng chứng của hòa. Cần đối chiếu trạng thái đã được nơi có thẩm quyền chốt.

## 5. Ví dụ hoàn chỉnh: lõi vòng đồng thời “Hai trạm nạp”

### 5.1. Luật của nguyên mẫu

Đây là game giấy được mô hình hóa bằng JavaScript, không phải máy chủ mạng. Hai người A và B chọn hành động cho cùng một vòng rồi giải quyết đồng thời. Mã có thể chạy trực tiếp bằng Node.js hoặc trong môi trường JavaScript có `console`.

Dữ kiện khởi đầu và quy ước:

- Mỗi người bắt đầu với **0 điểm, 1 năng lượng**.
- Năng lượng tối đa là **2**; điểm mục tiêu là **4**.
- Có tối đa **3 vòng** được chấp nhận.
- `charge`: cần ít nhất 1 năng lượng; tiêu hao 1 và nhận 2 điểm.
- `rest`: luôn hợp lệ khi còn chơi; tăng 1 năng lượng nhưng không vượt 2; không tăng điểm.
- Nghỉ khi năng lượng đã ở mức 2 vẫn hợp lệ. Người chơi đã chọn dành vòng đó để nghỉ, dù năng lượng không tăng.
- Gói một vòng phải có đúng một lệnh cho A và một lệnh cho B, cùng mã ván và số vòng kế tiếp.
- Nếu **bất kỳ lệnh nào không hợp lệ**, toàn bộ gói vòng bị từ chối; không ai mất năng lượng, tăng điểm hay tiêu hao vòng.
- Nếu cả hai cùng đạt mục tiêu sau vòng, kết quả hòa. Nếu chỉ một người đạt thì người đó thắng.
- Nếu chưa ai đạt mục tiêu sau vòng 3, người có nhiều điểm hơn thắng; bằng điểm là hòa.
- Khi đã kết thúc, mọi gói mới đều bị từ chối. Muốn chơi lại phải tạo một ván với mã mới.

Chính sách từ chối cả gói giúp ví dụ thể hiện cập nhật nguyên khối và giữ đơn vị giải quyết là một vòng. Nó **không phải thiết kế mạng hoàn chỉnh**: nếu một người cố ý không gửi lựa chọn hoặc liên tục gửi sai, hệ thống thật cần chính sách hạn chờ, xử thua hay thay thế đã được thiết kế riêng. Không sửa được vấn đề đó chỉ bằng việc chấp nhận nửa vòng còn lại.

### 5.2. Mã tự chứa

Lưu khối dưới thành `hai-tram-nap.js` nếu muốn tự chạy. Phần kiểm tra ở cuối chỉ dùng hàm `check`, không cần thư viện ngoài.

```javascript
"use strict";

const PLAYERS = ["A", "B"];
const MAX_ENERGY = 2;
const TARGET = 4;
const MAX_ROUNDS = 3;

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function exactKeys(value, keys) {
  return isRecord(value) && Object.keys(value).length === keys.length &&
    keys.every(key => Object.prototype.hasOwnProperty.call(value, key));
}

function createGame(matchId) {
  if (typeof matchId !== "string" || matchId.length === 0) {
    throw new Error("matchId must be a non-empty string");
  }
  return {
    matchId,
    round: 0, // Số vòng đã được chấp nhận, không phải số lần gửi.
    phase: "playing",
    outcome: null,
    reason: null,
    players: {
      A: { score: 0, energy: 1 },
      B: { score: 0, energy: 1 }
    }
  };
}

function decide(players, round) {
  const hitA = players.A.score >= TARGET;
  const hitB = players.B.score >= TARGET;
  if (hitA && hitB) return { outcome: "draw", reason: "TARGET_TIE" };
  if (hitA) return { outcome: "A", reason: "TARGET_A" };
  if (hitB) return { outcome: "B", reason: "TARGET_B" };
  if (round < MAX_ROUNDS) return null;
  if (players.A.score > players.B.score) {
    return { outcome: "A", reason: "ROUND_SCORE_A" };
  }
  if (players.B.score > players.A.score) {
    return { outcome: "B", reason: "ROUND_SCORE_B" };
  }
  return { outcome: "draw", reason: "ROUND_DRAW" };
}

function resolveRound(state, packet) {
  const reject = (code, detail) => ({
    accepted: false, code, detail, state, events: []
  });

  // state phải đến từ createGame hoặc một kết quả accepted trước đó.
  // packet được xem là dữ liệu đã giải mã JSON, không phải object có getter tùy ý.
  if (!exactKeys(packet, ["matchId", "round", "commands"])) {
    return reject("BAD_PACKET", "Thiếu hoặc thừa trường ở gói vòng");
  }
  if (packet.matchId !== state.matchId) {
    return reject("WRONG_MATCH", "Gói không thuộc ván hiện tại");
  }
  if (state.phase !== "playing") {
    return reject("FINISHED", "Ván đã kết thúc");
  }
  if (!Number.isInteger(packet.round) || packet.round !== state.round + 1) {
    return reject("WRONG_ROUND", "Chỉ nhận đúng vòng kế tiếp");
  }
  if (!exactKeys(packet.commands, PLAYERS)) {
    return reject("BAD_COMMANDS", "Cần đúng một lệnh cho A và B");
  }

  // Kiểm tra toàn bộ điều kiện trên cùng state trước khi tạo bất kỳ kết quả nào.
  for (const id of PLAYERS) {
    const command = packet.commands[id];
    if (!exactKeys(command, ["type"]) ||
        !["charge", "rest"].includes(command.type)) {
      return reject("BAD_ACTION", `Lệnh của ${id} không được hỗ trợ`);
    }
    if (command.type === "charge" && state.players[id].energy < 1) {
      return reject("NO_ENERGY", `${id} cần ít nhất 1 năng lượng`);
    }
  }

  const players = {};
  for (const id of PLAYERS) {
    const old = state.players[id];
    players[id] = packet.commands[id].type === "charge"
      ? { score: old.score + 2, energy: old.energy - 1 }
      : { score: old.score, energy: Math.min(MAX_ENERGY, old.energy + 1) };
  }

  const result = decide(players, packet.round);
  const next = {
    matchId: state.matchId,
    round: packet.round,
    phase: result ? "finished" : "playing",
    outcome: result ? result.outcome : null,
    reason: result ? result.reason : null,
    players
  };
  const events = [{
    type: "RoundResolved",
    matchId: next.matchId,
    round: next.round,
    players: {
      A: { ...players.A },
      B: { ...players.B }
    }
  }];
  if (result) events.push({
    type: "GameFinished",
    matchId: next.matchId,
    outcome: result.outcome,
    reason: result.reason
  });
  return { accepted: true, code: "OK", state: next, events };
}

function packetFor(state, actionA, actionB) {
  return {
    matchId: state.matchId,
    round: state.round + 1,
    commands: { A: { type: actionA }, B: { type: actionB } }
  };
}

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function acceptedStep(state, a, b) {
  const result = resolveRound(state, packetFor(state, a, b));
  check(result.accepted, `Expected acceptance: ${result.code}`);
  return result.state;
}

// Kịch bản 1: cùng đạt mục tiêu đúng vòng cuối, hòa phải được nhận diện trước.
let tie = createGame("M01");
tie = acceptedStep(tie, "charge", "charge");
const beforeBad = JSON.stringify(tie);
const invalid = resolveRound(tie, packetFor(tie, "rest", "charge"));
check(!invalid.accepted && invalid.code === "NO_ENERGY", "Missing rejection");
check(invalid.state === tie && invalid.events.length === 0, "Partial commit");
check(JSON.stringify(tie) === beforeBad, "Input state was mutated");
tie = acceptedStep(tie, "rest", "rest");
const finalPacket = packetFor(tie, "charge", "charge");
const finalResult = resolveRound(tie, finalPacket);
tie = finalResult.state;
check(tie.round === 3 && tie.outcome === "draw", "Expected target tie");
check(tie.reason === "TARGET_TIE", "Wrong termination priority");
check(finalResult.events.filter(e => e.type === "GameFinished").length === 1,
  "Finish event must occur once for this transition");
const late = resolveRound(tie, finalPacket);
check(!late.accepted && late.code === "FINISHED" && late.events.length === 0,
  "Finished match accepted late input");

// Kịch bản 2: chỉ A đạt mục tiêu trong cùng vòng đã giải quyết.
let winA = createGame("M02");
winA = acceptedStep(winA, "charge", "rest");
winA = acceptedStep(winA, "rest", "charge");
winA = acceptedStep(winA, "charge", "rest");
check(winA.outcome === "A" && winA.reason === "TARGET_A", "Expected A win");
check(winA.players.A.score === 4 && winA.players.B.score === 2, "Wrong scores");

// Kịch bản 3: hết vòng nhưng chưa ai đạt mục tiêu, bằng điểm là hòa.
let draw = createGame("M03");
for (let i = 0; i < MAX_ROUNDS; i++) draw = acceptedStep(draw, "rest", "rest");
check(draw.outcome === "draw" && draw.reason === "ROUND_DRAW", "Expected draw");
check(draw.players.A.energy === 2 && draw.players.B.energy === 2, "Energy cap");

// Kịch bản 4: sai dạng/sai phiên/sai vòng đều không tiêu hao vòng.
const fresh = createGame("M04");
const badInputs = [
  null,
  { ...packetFor(fresh, "rest", "rest"), matchId: "M03" },
  { ...packetFor(fresh, "rest", "rest"), round: "1" },
  { ...packetFor(fresh, "rest", "rest"), round: 1.5 },
  { ...packetFor(fresh, "rest", "rest"), round: 0 },
  { ...packetFor(fresh, "rest", "rest"), round: 2 },
  packetFor(fresh, "teleport", "rest")
];
for (const packet of badInputs) {
  const result = resolveRound(fresh, packet);
  check(!result.accepted && result.state === fresh && result.events.length === 0,
    "Bad packet changed game state");
}
const firstPacket = packetFor(fresh, "rest", "rest");
const afterFirst = resolveRound(fresh, firstPacket).state;
check(resolveRound(afterFirst, firstPacket).code === "WRONG_ROUND", "Replay accepted");

console.log("PASS: target tie, single winner, round draw, invalid input and replay");
console.log(JSON.stringify({ tie, winA, draw }, null, 2));
```

### 5.3. Dấu vết của kịch bản hòa

Đơn vị của bảng là **vòng được chấp nhận**, không phải số lần gọi hàm. Ở dòng từ chối, không có vòng mới được chốt.

| Bước xử lý | Lệnh A/B | Điểm A/B sau xử lý | Năng lượng A/B | Số vòng đã chốt | Kết quả |
| --- | --- | --- | --- | --- | --- |
| Khởi tạo M01 | Chưa có | 0 / 0 | 1 / 1 | 0 | Đang chơi |
| Gói vòng 1 | Nạp / nạp | 2 / 2 | 0 / 0 | 1 | Đang chơi |
| Gói vòng 2 không hợp lệ | Nghỉ / nạp | 2 / 2 | 0 / 0 | 1 | Từ chối cả gói vì B thiếu năng lượng |
| Gửi lại lựa chọn vòng 2 | Nghỉ / nghỉ | 2 / 2 | 1 / 1 | 2 | Đang chơi |
| Gói vòng 3 | Nạp / nạp | 4 / 4 | 0 / 0 | 3 | Hòa do cùng đạt mục tiêu |
| Gói vòng 3 đến lần nữa | Nạp / nạp | 4 / 4 | 0 / 0 | 3 | Từ chối vì ván đã kết thúc |

Điểm đáng chú ý là A không được nhận thêm năng lượng từ gói vòng 2 bị từ chối, dù riêng lệnh nghỉ của A hợp lệ. Nếu cho A tăng trước rồi từ chối B, việc gửi lại có thể làm A nghỉ hai lần trong một vòng. Đây là lỗi cập nhật dở dang, không phải luật hòa.

### 5.4. Vì sao tổ chức mã theo cách này?

**Một là, kiểm tra hoàn chỉnh trước khi tạo kết quả.** Vòng lặp đầu chỉ đọc `state`; nó không trừ năng lượng. Vì vậy lệnh B bị từ chối không để lại hệ quả của A.

**Hai là, tính cả hai từ cùng dữ kiện đầu vòng.** Vòng lặp tạo `players` không đọc một bản A đã cập nhật để quyết định B. Hai hành động của ví dụ độc lập về tài nguyên. Nếu mở rộng sang tranh cùng một vật phẩm, phải thêm bước giải quyết tranh chấp riêng trước khi chốt; không chỉ đổi thứ tự duyệt.

**Ba là, tách hàm `decide` khỏi việc nhận lệnh.** Chính sách cùng đạt mục tiêu, đạt mục tiêu riêng và hết vòng nằm trong một nơi. Có thể đối chiếu trực tiếp nó với bảng quyết định.

**Bốn là, ván kết thúc có khóa trạng thái.** Hàm từ chối mọi gói sau khi `phase` khác `playing`. Nó không phát lại sự kiện kết thúc cho gói đến muộn. Khi tích hợp mạng, bên lưu hoặc xử lý sự kiện vẫn cần cơ chế không áp dụng lặp tác dụng phụ; mảng `events` của ví dụ không tự bảo đảm giao hàng đúng một lần.

**Năm là, phản hồi tách khỏi nguồn dữ kiện.** Sự kiện chứa ảnh chụp điểm và năng lượng đã chốt. Hình ảnh có thể chạy hoạt ảnh “+2” từ dữ kiện này nhưng không tự cộng thêm 2 vào trạng thái. Mã còn tạo bản sao lồng cho dữ kiện sự kiện để sửa nội dung hiển thị không vô tình sửa `next.players`.

### 5.5. Phạm vi chưa bao gồm trong ví dụ

Ví dụ không thu lựa chọn bí mật từ từng máy, không gắn đồng hồ máy chủ, không lưu cơ sở dữ liệu và không xác thực danh tính. `state` là dữ kiện nội bộ hợp lệ do `createGame` hoặc kết quả trước đó tạo ra; hàm không nhận một bản trạng thái tự khai từ người chơi. `packet` được xem là dữ liệu đã giải mã JSON, không phải object JavaScript có getter tùy ý.

Một ứng dụng thật cần thêm bộ thu lệnh theo phiên và vòng, quyền gửi lệnh của từng người, chính sách hạn chờ và hành vi sau khi nối lại. Không được cho máy khách tự gửi kết quả cuối rồi bỏ qua việc giải quyết luật. Khi thêm những phần này, giữ nguyên sự phân biệt giữa “đã nhận yêu cầu” và “đã chốt vòng”.

## 6. Lập ma trận kiểm tra từ luật đã viết

Mỗi ca kiểm tra nên ghi tối thiểu: trạng thái trước, lệnh đầu vào, trạng thái sau dự kiến, mã phản hồi và sự kiện được phép phát. Chỉ ghi “hệ thống không crash” chưa kiểm chứng được tính đúng của luật.

| Nhóm | Ca đại diện trong “Hai trạm nạp” | Điều cần xác nhận |
| --- | --- | --- |
| Chi phí | Năng lượng 0 và lệnh nạp | Cả gói bị từ chối; điểm, năng lượng, vòng đều giữ nguyên |
| Đúng ngưỡng | Năng lượng 1 và lệnh nạp | Chấp nhận, năng lượng về 0, điểm tăng đúng 2 |
| Trần | Năng lượng 2 và lệnh nghỉ | Chấp nhận vòng, năng lượng vẫn 2 |
| Mục tiêu | Chỉ một người lên 4 điểm | Chốt đúng người thắng |
| Mục tiêu đồng thời | Cả hai lên 4 điểm ở cùng vòng | Hòa, không phụ thuộc A hay B được duyệt trước |
| Hạn vòng | Sau vòng 3 chưa ai lên 4 | So điểm rồi kết thúc; không mở vòng 4 |
| Sai dạng | Số vòng là chuỗi, số lẻ hoặc thiếu lệnh | Từ chối mà không tạo sự kiện kết thúc |
| Gửi lại | Gói vòng đã được chấp nhận đến lần nữa | Không cộng điểm/năng lượng hay tăng số vòng lại |
| Ván cũ | Mã ván M01 gửi vào trạng thái M04 | Từ chối, kể cả số vòng tình cờ khớp |
| Sau kết thúc | Một gói mới đúng dạng | Từ chối, kết quả cũ không đổi |

Một số bất biến có thể kiểm tra sau **mọi** lần giải quyết hợp lệ:

- Năng lượng của mỗi người là số nguyên trong `[0, 2]`.
- Điểm không âm; trong nguyên mẫu này, điểm tăng theo bội số của 2.
- Số vòng chỉ tăng 1 khi gói được chấp nhận.
- Khi còn chơi, `outcome` và `reason` đều rỗng.
- Khi đã kết thúc, kết quả thuộc đúng một trong A, B, hòa.
- Một gói bị từ chối không phát `RoundResolved` hay `GameFinished`.

Bất biến giúp phát hiện lỗi rộng hơn từng ví dụ. Chúng vẫn không thay thế đặc tả kết quả của từng ca: giữ năng lượng không âm chưa chứng minh đã chọn đúng người thắng.

## Lỗi thường gặp và cách sửa

| Cách làm có vấn đề | Hệ quả | Cách sửa |
| --- | --- | --- |
| Trừ chi phí rồi mới kiểm tra hành động có hợp lệ không | Hành động bị từ chối vẫn mất tài nguyên hoặc phải hoàn tác nhiều nơi | Kiểm tra trên trạng thái cũ, tạo bản nháp và chỉ chốt khi đủ điều kiện |
| Chốt thắng ngay khi duyệt người đầu tiên trong vòng đồng thời | Ưu tiên ẩn theo thứ tự danh sách, bỏ sót hòa | Tính kết quả cả vòng rồi đánh giá một bảng quyết định |
| Dùng thông báo từ giao diện làm bằng chứng hành động đã hoàn tất | Hiệu ứng chậm hoặc bị hủy làm luật và màn hình lệch nhau | Chốt ở lõi luật; giao diện đọc sự kiện kết quả |
| Gửi lại lệnh cũ nhưng thay số vòng bằng vòng hiện tại | Hành động quá hạn trở thành lựa chọn mới ngoài ý muốn | Giữ ngữ cảnh gốc, từ chối hoặc tra cứu kết quả theo chính sách truyền thông |
| Gọi mọi kết quả chưa biết là hòa | Ván lỗi hoặc chưa đủ dữ kiện bị tính như kết quả hợp lệ | Tách `waiting`, `finished/draw`, hủy ván và lỗi chưa xác định |
| Chặn nút sau khi thắng rồi bỏ kiểm tra ở lõi | Callback đã xếp hàng hoặc nguồn input khác vẫn sửa trạng thái | Kiểm tra pha chơi ở nơi quyết định luật, không chỉ ở nơi vẽ nút |

Khi người chơi phản ánh “tôi bấm đúng lúc mà bị thua”, cần có dấu vết đủ để xác định phiên, vòng hoặc tick được chấp nhận, thứ tự giải quyết và lý do chốt kết quả. Không nên chỉ tăng khoảng chấp nhận đầu vào cho đến khi người thử hết phàn nàn; việc thay cửa sổ thời gian là thay luật, cần kiểm tra lại tính công bằng và độ rõ của phản hồi.

## Bài thực hành

### Bài 1. Theo dõi một vòng bị từ chối

Dùng đúng luật “Hai trạm nạp”. Sau vòng 1, A và B đều có 2 điểm, 0 năng lượng. Hệ thống nhận lần lượt ba gói cho vòng 2: `(A nghỉ, B nạp)`, `(A nghỉ, B nghỉ)`, rồi một bản sao của gói thứ hai. Hãy lập bảng mã phản hồi, điểm, năng lượng và số vòng đã chốt sau mỗi lần nhận. Không tự thay số vòng trong gói gửi lại.

### Bài 2. Phân biệt hai dạng hòa

Vẫn dùng luật trên. Chạy hai chuỗi độc lập:

- Ván X: cả hai cùng nạp ở vòng 1, nghỉ ở vòng 2, nạp ở vòng 3.
- Ván Y: cả hai cùng nghỉ ở cả ba vòng.

Nêu điểm cuối, năng lượng cuối, `outcome`, `reason` của từng ván. Giải thích tại sao cùng `outcome` nhưng khác `reason` có ích khi xem lại lịch sử chơi.

### Bài 3. Đổi chính sách kết thúc có kiểm soát

Một nguyên mẫu game lưới có 1 lượt còn lại. Nhân vật đang cạnh ô đích và hành động đi vào đích là hợp lệ, mất đúng 1 lượt. Đội thiết kế có hai lựa chọn: (a) tới đích trong lượt cuối vẫn thắng; (b) phải còn ít nhất 1 lượt sau khi tới đích mới thắng. Với mỗi lựa chọn, viết điều kiện thắng, điều kiện thua và một bảng gồm ít nhất ba ca quanh biên. Nêu câu hướng dẫn cần hiện trước khi người chơi bắt đầu. Không dùng thứ tự callback để biểu diễn khác biệt giữa hai lựa chọn.

### Bài 4. Đặc tả tranh chấp một tài nguyên chung

Đây là **nguyên mẫu độc lập**, không đổi luật “Hai trạm nạp”. A và B bắt đầu với 0 điểm, mỗi người có 1 năng lượng. Có đúng một tinh thể chung trị giá 2 điểm và chỉ một vòng đồng thời. Mỗi người chọn `claim` hoặc `wait`. `claim` cần ít nhất 1 năng lượng và tiêu hao 1; `wait` không tiêu hao năng lượng. Nếu chỉ một người chọn `claim`, người đó nhận 2 điểm. Nếu cả hai chọn `claim`, mỗi người nhận 1 điểm; tinh thể vẫn chỉ được dùng một lần. Nếu cả hai chờ, tinh thể còn nguyên. Sau vòng hợp lệ, ván luôn kết thúc: điểm cao hơn thắng, bằng điểm là hòa.

Hãy nộp một bảng quyết định cho cả bốn cặp hành động, ghi điểm, năng lượng, số tinh thể còn lại và kết quả cuối. Nêu thứ tự kiểm tra–giải quyết–chốt để không ưu tiên người được duyệt trước. Thêm một ca ngoại lệ: trên bản khởi đầu khác có năng lượng A/B = 1/0, A chờ và B nhận tinh thể; áp dụng chính sách “một lệnh trái luật làm cả gói bị từ chối, không mất vòng”. Với mỗi ca, nêu sự kiện kết thúc có được phát không và thông báo phù hợp cho người chơi. Không tự thêm ngẫu nhiên để phá hòa.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1.** Bảng ghi theo số vòng đã chốt, không theo số gói đã nhận:

| Gói nhận | Mã phản hồi | Điểm A/B | Năng lượng A/B | Số vòng đã chốt |
| --- | --- | --- | --- | --- |
| Vòng 2: nghỉ/nạp | `NO_ENERGY` | 2/2 | 0/0 | 1 |
| Vòng 2: nghỉ/nghỉ | `OK` | 2/2 | 1/1 | 2 |
| Bản sao vòng 2: nghỉ/nghỉ | `WRONG_ROUND` | 2/2 | 1/1 | 2 |

Gói thứ nhất không được làm A tăng năng lượng trước khi bị từ chối vì B. Gói thứ hai chốt đúng một vòng; bản sao còn ghi `round: 2` nên không được áp dụng lại. Nếu tự đổi bản sao sang vòng 3, nó trở thành một yêu cầu khác và không còn kiểm tra tình huống gửi lại.

**Bài 2.** Ván X kết thúc điểm 4/4, năng lượng 0/0, `outcome: "draw"`, `reason: "TARGET_TIE"`. Ván Y kết thúc điểm 0/0, năng lượng 2/2, `outcome: "draw"`, `reason: "ROUND_DRAW"`. Lý do giúp phân biệt hòa do cùng hoàn thành mục tiêu với hòa do hết số vòng; nó hỗ trợ xem lại diễn biến và không biến sự khác nhau đó thành hai kết quả xếp hạng nếu luật chưa quy định.

**Bài 3.** Với (a), sau hành động hợp lệ: ở đích thì thắng; chưa tới đích mà `remaining === 0` thì thua; còn lượt và chưa tới đích thì tiếp tục. Với (b), chỉ thắng khi ở đích và `remaining >= 1`; nếu còn 0 lượt thì thua kể cả đang ở đích; các ca chưa tới đích nhưng còn lượt tiếp tục. Ba ca quanh biên:

| Lượt trước | Hành động hợp lệ | Lượt sau | Chính sách (a) | Chính sách (b) |
| --- | --- | --- | --- | --- |
| 1 | Đi vào đích | 0 | Thắng | Thua |
| 1 | Đi ô khác, chưa tới đích | 0 | Thua | Thua |
| 2 | Đi vào đích | 1 | Thắng | Thắng |

Hướng dẫn (a): “Bạn có thể về đích bằng lượt đi cuối cùng.” Hướng dẫn (b): “Về đích khi vẫn còn ít nhất một lượt dự phòng.” Chênh lệch nằm trong điều kiện của luật chứ không nằm trong callback được chạy trước. Cả hai cần xử lý đầu vào bất hợp lệ riêng; lệnh bị từ chối không tiêu hao lượt theo giả định của bài này. Sau khi kết quả đã chốt, không nhận một bước mới để đảo ngược kết quả.

**Bài 4.** Kiểm tra dạng gói, đúng phiên/vòng, đủ hai lệnh và điều kiện năng lượng trên cùng trạng thái đầu vòng. Chỉ khi cả hai lệnh hợp lệ mới tính tập người nhận, chia tổng 2 điểm theo bảng, trừ chi phí của những người nhận, rồi chốt vòng và kết quả một lần.

| A/B | Điểm A/B | Năng lượng A/B | Tinh thể còn | Kết quả | Sự kiện kết thúc |
| --- | --- | --- | --- | --- | --- |
| `claim/claim` | 1/1 | 0/0 | 0 | Hòa | Một lần sau khi chốt vòng |
| `claim/wait` | 2/0 | 0/1 | 0 | A thắng | Một lần sau khi chốt vòng |
| `wait/claim` | 0/2 | 1/0 | 0 | B thắng | Một lần sau khi chốt vòng |
| `wait/wait` | 0/0 | 1/1 | 1 | Hòa vì hết vòng | Một lần sau khi chốt vòng |

Trong ca ngoại lệ năng lượng 1/0 và `wait/claim`, B không đủ chi phí. Giữ điểm 0/0, năng lượng 1/0, tinh thể 1 và số vòng đã chốt 0; ván vẫn đang chơi, không phát sự kiện kết thúc. Thông báo “B cần ít nhất 1 năng lượng; chưa chốt vòng” không được dùng hiệu ứng nhận tinh thể. Với bốn ca hợp lệ, thông báo lần lượt là “Cùng nhận: mỗi người 1 điểm, hòa”, “A nhận 2 điểm và thắng”, “B nhận 2 điểm và thắng”, “Cả hai chờ: 0–0, hòa do hết vòng”.

Nếu xử lý A trước rồi xóa tinh thể, B sẽ bị từ chối trong ca cùng nhận dù luật đã cho phép chia điểm. Phải giải quyết tranh chấp trên tập lựa chọn đã kiểm tra, không dùng trạng thái đã bị một nửa vòng sửa. Tổng điểm được cấp ở các ca nhận luôn là 2, không phải hai lần cấp 2. Thứ tự duyệt chỉ phục vụ tính toán, không tạo thêm quyền ưu tiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lệnh “nghỉ khi năng lượng đã đầy” có thể hợp lệ dù không làm tăng năng lượng?
2. Nếu cả hai người cùng đạt mục tiêu, có thể chọn người được duyệt trước thắng mà vẫn gọi đó là luật đồng thời không?
3. Tại sao `GameFinished` được phát một lần trong lõi luật chưa đủ bảo đảm bên nhận mạng không cấp phần thưởng hai lần?
4. Khi một gói bị từ chối, những dữ kiện nào phải giữ nguyên để kiểm chứng chính sách “không mất lượt”?
5. Vì sao gói có số vòng là một số nguyên vẫn có thể phải bị từ chối? Trong ví dụ, chuỗi `"2"` có được tự chuyển thành số 2 ở lõi luật không?

<details>
<summary>Gợi ý Câu hỏi tự kiểm tra 1–5</summary>

1. Hợp lệ do điều kiện và phạm vi hành động đã quy định, không do nó có lợi hay không. Trong ví dụ, nghỉ là lựa chọn dùng một vòng; trần chỉ ngăn năng lượng vượt 2.
2. Chỉ hợp lý nếu thứ tự ưu tiên đó là quy tắc công khai được lựa chọn có chủ đích. Với đặc tả cùng tính kết quả rồi so mục tiêu của bài này, làm vậy là triển khai sai vì bỏ trường hợp hòa.
3. Truyền lại, lưu lại hoặc bên nhận xử lý lại có thể làm tác dụng phụ lặp. Cần chính sách định danh, lưu bằng chứng và chống áp dụng lại ở nơi thực hiện tác dụng phụ; mảng sự kiện cục bộ không cung cấp bảo đảm mạng đó.
4. Điểm, năng lượng, vị trí nếu có, số vòng/lượt và kết quả đã chốt phải không đổi; đồng thời không phát sự kiện thành công giả. Giao diện có thể cập nhật thông báo từ chối, nhưng không được coi thông báo đó là một chuyển trạng thái nghiệp vụ thành công.
5. Số nguyên mới thỏa điều kiện kiểu và tính nguyên, chưa thỏa điều kiện ngữ cảnh: còn phải đúng mã ván, pha đang chơi và đúng vòng kế tiếp. Gói vòng 2 gửi lại khi đã chốt vòng 2 phải bị từ chối, dù 2 là số nguyên. Lõi ví dụ không ép chuỗi `"2"` thành số; nếu lớp giao diện cho phép nhập chữ số, nó phải kiểm tra rồi chuyển đổi trước ranh giới nhận lệnh. Làm vậy giữ hợp đồng đầu vào rõ ràng, không biến một gói sai dạng thành lựa chọn ngoài ý muốn.

</details>

## Checklist nghiệm thu luật và tình huống biên

- [ ] Ghi được miền giá trị, đơn vị và dấu so sánh của từng ngưỡng điểm, năng lượng, chỉ số hoặc thời gian.
- [ ] Phân biệt được dữ liệu sai dạng, hành động trái luật và hành động hợp lệ nhưng không tăng tiến độ.
- [ ] Chọn rõ lượt, vòng đồng thời hoặc tick làm đơn vị giải quyết; không suy đồng thời từ cùng khung hình.
- [ ] Bảng quyết định bao phủ cả hai cùng đạt mục tiêu, một người đạt, chưa ai đạt và hết hạn.
- [ ] Ca đúng ngưỡng và ca ở hai phía của ngưỡng có kết quả dự kiến, không chỉ kiểm tra không bị lỗi.
- [ ] Gói bị từ chối giữ nguyên tài nguyên, điểm, vòng và kết quả; không phát sự kiện thành công.
- [ ] Hai hành động đồng thời được kiểm tra từ cùng trạng thái đầu vòng trước khi chốt dữ kiện mới.
- [ ] Lệnh sai phiên, sai vòng và gửi lại không được tự đổi ngữ cảnh để áp dụng vào lượt hiện tại.
- [ ] Trạng thái kết thúc khóa các lệnh đến muộn và chỉ chứa một kết quả có hiệu lực.
- [ ] Phản hồi giao diện mô tả kết quả đã chốt; hiệu ứng không tự sửa điểm hoặc phát thưởng lần nữa.
- [ ] Ghi rõ giới hạn của nguyên mẫu cục bộ và không coi nó là bảo đảm giao dịch hoặc chống lặp trên mạng.

## Ghi nhớ

Hành vi tại biên là một phần của luật chơi. Chốt miền dữ liệu, đơn vị thời gian, cách giải quyết đồng thời và ưu tiên kết thúc trước khi thêm hiệu ứng. Kiểm tra trước, tính bản nháp, chốt một lần và kiểm chứng cả trạng thái lẫn sự kiện. Khi một hành động bị từ chối, trả lời rõ nó bị từ chối vì lý do gì và những gì không thay đổi.

## Tài liệu tham khảo

- [Robert Nystrom: Update Method, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/update-method.markdown): nguồn của tác giả về tổ chức cập nhật các đối tượng và các vấn đề liên quan đến thứ tự xử lý; dùng để xem sâu hơn phần vòng đồng thời của bài.
- [Robert Nystrom: State, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown): nguồn của tác giả về tổ chức hành vi theo trạng thái và giới hạn của các biểu diễn trạng thái đơn giản; dùng khi quản lý đang chơi, đã kết thúc và hành động được phép.
- [ECMAScript: Number.isInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.isinteger): đặc tả phép kiểm tra số nguyên dùng ở ranh giới số vòng; phải kết hợp với kiểm tra miền và vòng được chờ, không chỉ kiểm tra kiểu.
- [W3C: State Chart XML (SCXML)](https://www.w3.org/TR/scxml/): chuẩn tham khảo cho khái niệm trạng thái, sự kiện và chuyển trạng thái. Bài không yêu cầu triển khai XML hay coi chính sách hòa của ví dụ là quy định của chuẩn này.
