# Khái niệm trò chơi, tương tác và trải nghiệm người chơi

> **Trọng tâm bài học:** phân tích mối quan hệ giữa luật chơi, hành động, phản hồi và trải nghiệm của người tham gia. **Nguyên tắc cốt lõi:** một chương trình phản hồi đúng thao tác chưa bảo đảm tạo ra trải nghiệm mong muốn; phải kiểm tra cả trạng thái hệ thống lẫn cách người chơi hiểu hệ quả của lựa chọn.

## Mục tiêu học tập

- Phân biệt trò chơi, chơi tự do và phần mềm tương tác bằng hành động, ràng buộc và hệ quả.
- Mô tả một vòng tương tác từ quan sát của người chơi đến phản hồi của hệ thống.
- Phân biệt thao tác đầu vào, hành động trong game và quyết định có ý nghĩa.
- Phân tích nguyên mẫu đoán số theo luật, trạng thái, quyền tác động và trải nghiệm dự kiến.
- Thiết kế một phép chơi thử tách biệt ý định thiết kế, hành vi quan sát và lời giải thích của người chơi.

Một nhân vật di chuyển trên màn hình mới chứng minh rằng chương trình có thể nhận đầu vào và vẽ kết quả. Để trở thành một trải nghiệm chơi có chủ đích, hệ thống còn cần tạo ra điều người chơi muốn làm, các khả năng hành động, hệ quả có thể nhận biết và lý do để tiếp tục lựa chọn.

Bài học này xây dựng cách nhìn trò chơi như một hệ thống có người tham gia. Trọng tâm là nối ba câu hỏi: **hệ thống cho phép điều gì, người chơi thực sự làm gì, và họ cảm nhận điều gì từ việc đó**. Đây là nền tảng để về sau lựa chọn cách điều khiển, vòng lặp cập nhật, vật lý, hình ảnh, âm thanh và cách kiểm thử nguyên mẫu.

## 1. Nhận diện trò chơi bằng một mô hình làm việc

Trong phạm vi bài học, có thể phân tích một trò chơi như **một hệ thống tương tác trong đó người chơi hành động theo những khả năng và ràng buộc nhất định, nhận hệ quả, rồi điều chỉnh hành vi để theo đuổi trải nghiệm hoặc mục tiêu**. Đây là định nghĩa làm việc phục vụ thiết kế, không phải khẳng định rằng mọi tác phẩm được gọi là trò chơi đều phải vượt qua cùng một bộ tiêu chí tuyệt đối.

Một trò chơi thường có những thành phần sau:

| Thành phần | Câu hỏi cần trả lời | Ví dụ trong trò chơi đoán số |
| :--- | :--- | :--- |
| Người tham gia | Ai hành động, quan sát hoặc phối hợp? | Một người đoán, hệ thống giữ số cần tìm |
| Trạng thái | Hệ thống đang ở tình huống nào? | Số bí mật, lượt còn lại, các số đã đoán |
| Hành động | Người chơi được làm gì lúc này? | Chọn một số chưa đoán trong phạm vi cho phép |
| Quy tắc | Hành động nào hợp lệ và làm thay đổi điều gì? | Mỗi lần đoán hợp lệ tiêu tốn một lượt |
| Mục tiêu hoặc động lực | Người chơi đang hướng đến điều gì? | Tìm đúng số trước khi hết lượt |
| Thông tin và phản hồi | Người chơi biết gì sau mỗi hành động? | Số cần tìm lớn hơn, nhỏ hơn hoặc bằng số đã chọn |
| Tiến triển và kết thúc | Tình huống thay đổi hoặc khép lại như thế nào? | Phạm vi suy đoán thu hẹp; người chơi thắng hoặc hết lượt |

Không nên biến bảng này thành yêu cầu rằng mọi game phải có điểm số, đồng hồ, kẻ địch và màn thắng. Một trò chơi xây dựng tự do có thể để người chơi tự đặt mục tiêu. Một trải nghiệm khám phá có thể tập trung vào việc tìm hiểu thế giới thay vì đánh bại đối thủ. Các ràng buộc, khả năng hành động và hệ quả vẫn là những điểm hữu ích để phân tích.

### Trò chơi, chơi tự do và phần mềm tương tác

- **Chơi tự do** có thể bắt đầu từ việc thử, tưởng tượng hoặc khám phá mà chưa có mục tiêu cố định. Người chơi có thể tự đặt thêm luật trong quá trình chơi.
- **Một trò chơi có luật rõ ràng** thường quy định cụ thể khả năng hành động, giới hạn và cách đánh giá tiến triển. Luật có thể được máy tính thực thi hoặc do người chơi cùng tuân thủ.
- **Phần mềm tương tác** phản hồi thao tác của người dùng, nhưng sự phản hồi đó tự nó chưa đủ để giải thích tính chất trò chơi. Nút gửi biểu mẫu và nút chọn hành động đều có thể đổi trạng thái; điều cần phân tích thêm là ý nghĩa của hành động trong hệ thống và trải nghiệm mà nó tạo ra.

Ranh giới giữa các nhóm không phải lúc nào cũng rõ. Với nguyên mẫu, câu hỏi hữu ích hơn việc tranh luận nhãn gọi là: **người dùng có đang đưa ra lựa chọn, nhận thấy hệ quả và có lý do để tiếp tục tham gia không?**

## 2. Tương tác là một vòng trao đổi có thể học được

Tương tác bao gồm cả phía người chơi lẫn phía hệ thống. Người chơi quan sát, diễn giải thông tin, hình thành ý định, thực hiện thao tác rồi xem hệ thống có phản hồi như dự kiến hay không.

```mermaid
flowchart LR
    A["Quan sát tình huống"] --> B["Diễn giải thông tin"]
    B --> C["Chọn ý định"]
    C --> D["Thực hiện thao tác"]
    D --> E["Hệ thống áp dụng quy tắc"]
    E --> F["Phản hồi hệ quả"]
    F --> A
```

Ví dụ, người chơi muốn vượt qua một khoảng trống:

1. Họ nhìn thấy khoảng trống và vị trí nhân vật.
2. Họ ước lượng rằng một cú nhảy có thể đưa nhân vật sang bờ bên kia.
3. Họ chọn hướng và thời điểm nhảy.
4. Họ nhấn nút.
5. Hệ thống kiểm tra nhân vật có thể nhảy hay không, sau đó cập nhật chuyển động.
6. Hình ảnh, âm thanh hoặc chỉ báo cho biết nhân vật đã nhảy, bị chặn hay rơi xuống.

Nếu nút đã được nhận nhưng người chơi không thấy khác biệt nào, vòng trao đổi bị đứt ở phía phản hồi. Nếu phản hồi rõ nhưng quy tắc thay đổi tùy tiện, người chơi khó hình thành cách dự đoán. Nếu luật nhất quán nhưng thao tác không phù hợp với khả năng vận động của họ, họ có thể hiểu cách chơi mà vẫn không thể thực hiện ý định.

### Phân biệt thao tác, hành động và quyết định

| Tầng | Ý nghĩa | Ví dụ |
| :--- | :--- | :--- |
| Thao tác đầu vào | Sự kiện từ bàn phím, chuột, tay cầm hoặc cảm ứng | Nhấn nút bên trái |
| Hành động trong game | Cách hệ thống diễn giải thao tác trong ngữ cảnh | Di chuyển sang trái, chọn ô bên trái hoặc đóng bảng chọn |
| Quyết định của người chơi | Lý do lựa chọn hành động ở tình huống hiện tại | Đi đường dài để tránh nguy hiểm |

Một thao tác không nhất thiết tương ứng với một hành động duy nhất trong mọi trạng thái. Cùng một nút có thể dùng để bắt đầu, tương tác hoặc xác nhận. Khi dùng chung nút, cần làm rõ ngữ cảnh để người chơi biết hệ quả sắp xảy ra.

Ngược lại, một hành động nên có thể được ánh xạ sang nhiều phương thức nhập nếu thiết kế cho phép. Người dùng tay cầm và người dùng bàn phím đều có thể thực hiện hành động “xác nhận”, dù thao tác vật lý khác nhau.

## 3. Quyền tác động và lựa chọn có ý nghĩa

**Quyền tác động của người chơi**, thường được gọi là *agency*, thể hiện ở việc họ có thể đưa ra lựa chọn và nhận biết lựa chọn ấy ảnh hưởng đến quá trình chơi. Số lượng nút bấm không phải thước đo trực tiếp của quyền tác động.

Một lựa chọn đáng phân tích thường có ba đặc điểm:

1. **Có khác biệt về hệ quả:** hai lựa chọn không chỉ đổi dòng chữ rồi dẫn đến cùng một tình huống không phân biệt được.
2. **Có thông tin để suy luận:** người chơi không nhất thiết biết toàn bộ kết quả, nhưng có cơ sở để cân nhắc thay vì chọn ngẫu nhiên vì giao diện không giải thích gì.
3. **Có phản hồi giúp liên hệ nguyên nhân và kết quả:** sau lựa chọn, người chơi nhận ra điều gì thay đổi hoặc học được thông tin mới.

Điều này không có nghĩa mọi lựa chọn đều phải thay đổi cốt truyện hay tạo hậu quả lâu dài. Quyết định chọn góc rẽ trong một màn đua, giữ một vật phẩm cho tình huống sau hoặc thử một cách trang trí mới đều có thể quan trọng trong trải nghiệm tương ứng.

### Không đánh đồng bất định với ngẫu nhiên

Người chơi có thể chưa biết kết quả vì nhiều nguyên nhân:

- Hệ thống dùng yếu tố ngẫu nhiên.
- Một phần trạng thái bị ẩn, chẳng hạn lá bài chưa lật hoặc số cần đoán.
- Đối thủ có thể chọn hành động khác nhau.
- Người chơi chưa nắm đủ kỹ năng hoặc kiến thức để dự đoán chính xác.

Trò chơi đoán số vẫn có sự bất định đối với người chơi ngay cả khi số bí mật được giữ cố định. Ngược lại, thêm một lần tung xúc xắc vào mọi thao tác không tự động tạo ra quyết định hay. Cần xem người chơi có thể sử dụng thông tin và phản hồi để thay đổi cách chơi hay không.

### Thử thay đổi một quy tắc

Giả sử game cho phép đoán số vô hạn nhưng không trả lời “lớn hơn” hay “nhỏ hơn”. Người chơi có thể thử tuần tự cho đến khi đúng. Nếu giới hạn lượt và bổ sung phản hồi so sánh, việc lựa chọn số tiếp theo trở thành bài toán sử dụng thông tin. Nếu giới hạn lượt quá thấp so với phạm vi số, kết quả lại có thể phụ thuộc nhiều vào may mắn.

Như vậy, trải nghiệm không nằm ở riêng nút “Đoán”. Nó xuất hiện từ quan hệ giữa phạm vi số, thông tin phản hồi, số lượt và cách người chơi suy luận.

## 4. Vòng lặp chơi và vòng lặp cập nhật là hai góc nhìn khác nhau

**Vòng lặp chơi** mô tả hoạt động lặp có ý nghĩa đối với người chơi, chẳng hạn quan sát đường đi → chọn hướng → di chuyển → nhận thông tin mới. Một vòng lặp có thể kéo dài vài giây, vài phút hoặc nhiều phiên.

**Vòng lặp cập nhật kỹ thuật** mô tả cách chương trình xử lý đầu vào, thay đổi mô phỏng và trình bày kết quả. Game thời gian thực thường cần cập nhật liên tục. Game theo lượt có thể chờ một hành động hợp lệ rồi mới thay đổi trạng thái luật chơi.

Không nên suy ra rằng mọi game đều cần một hàm cập nhật chạy liên tục do người học tự viết. Nguyên mẫu đoán số ở phần sau có vòng lặp chơi rõ ràng, nhưng mã luật chỉ chạy khi người dùng bấm nút. Trình duyệt vẫn có cơ chế hiển thị riêng; đó không phải vòng lặp quyết định của game.

Ở đầu dự án, nên viết vòng lặp chơi bằng động từ mà người chơi nhận ra trước. Sau đó mới quyết định hệ thống kỹ thuật nào cần hỗ trợ vòng lặp ấy.

## 5. Từ hệ thống được xây dựng đến trải nghiệm được cảm nhận

Một khung tham chiếu hữu ích là MDA: **Mechanics** chỉ các thành phần và quy tắc được xây dựng; **Dynamics** chỉ hành vi nảy sinh khi hệ thống vận hành cùng người chơi; **Aesthetics** chỉ trải nghiệm cảm xúc được hướng tới, không chỉ vẻ đẹp hình ảnh. Khung này giúp trao đổi giữa góc nhìn thiết kế và góc nhìn người chơi. Xem nghiên cứu gốc của [Hunicke, LeBlanc và Zubek](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/).

Trong ví dụ đoán số, có thể phân tích: giới hạn lượt là một quy tắc; chia nhỏ phạm vi số là cách người chơi ứng xử với quy tắc; cảm giác suy luận có hiệu quả là một trải nghiệm mong muốn. Đây là cách vận dụng khung vào ví dụ, không phải kết luận đã được kiểm chứng về mọi người chơi.

### Ý định thiết kế chưa phải kết quả kiểm thử

“Muốn người chơi cảm thấy hồi hộp” là một ý định. “Người chơi do dự trước lần đoán cuối” là một quan sát. “Họ do dự vì hồi hộp” là một cách diễn giải cần kiểm tra thêm: nguyên nhân cũng có thể là họ không hiểu phản hồi hoặc không biết nút nào còn dùng được.

Vì vậy, nên tách ba loại ghi chép:

| Loại ghi chép | Ví dụ | Cách sử dụng |
| :--- | :--- | :--- |
| Ý định | Người chơi thấy mỗi lần đoán cung cấp thông tin hữu ích | Dùng để quyết định thiết kế ban đầu |
| Hành vi quan sát | Sau gợi ý “lớn hơn 4”, người chơi chọn 2 | Tìm dấu hiệu hiểu sai hoặc chưa dùng được thông tin |
| Lời giải thích của người chơi | “Tôi tưởng lớn hơn là số tôi vừa bấm lớn hơn đáp án” | Làm rõ cách diễn giải giao diện |

Số liệu hoàn thành, số lần thử hoặc thời gian chơi hỗ trợ đặt câu hỏi, nhưng không tự chứng minh trò chơi thú vị. Một người có thể chơi lâu vì đang khám phá hoặc vì đang mắc kẹt.

### Khả dụng và khả năng tiếp cận

Người chơi cần đọc được thông tin, nhận biết hành động hợp lệ và hiểu phản hồi trước khi có thể tập trung vào thử thách chủ đích của game. Khó đọc chữ hoặc không phân biệt được hai chỉ báo màu không phải là thử thách suy luận mà ví dụ này muốn tạo ra.

Không nên dùng màu làm phương tiện duy nhất cho thông tin thiết yếu. Chẳng hạn, trạng thái thắng nên có chữ “Đã tìm đúng” thay vì chỉ đổi nền sang xanh. Đây cũng là hướng dẫn trực tiếp trong [Game Accessibility Guidelines về thông tin màu](https://gameaccessibilityguidelines.com/ensure-no-essential-information-is-conveyed-by-a-fixed-colour-alone/). Với mỗi thiết kế cụ thể, vẫn cần xem xét thêm kích thước chữ, thiết bị nhập, thông báo trạng thái và cách kiểm thử cùng người dùng có nhu cầu khác nhau.

## 6. Sản phẩm mẫu: đoán số trong ba lượt

### Đặc tả trước khi viết mã

Nguyên mẫu này là ví dụ tự xây dựng cho bài học, không phải game cân bằng hoàn chỉnh hay kết quả nghiên cứu người chơi.

- Phạm vi số nguyên từ **1 đến 7**, tính cả hai đầu.
- Số bí mật của bản minh họa là **6** để có thể lặp lại cùng một tình huống khi kiểm tra.
- Mỗi phiên bắt đầu với **3 lượt**.
- Một lần đoán hợp lệ tiêu tốn một lượt, kể cả lần đoán đúng.
- Sau lần đoán sai còn lượt, hệ thống cho biết số cần tìm lớn hơn hoặc nhỏ hơn số vừa chọn.
- Đoán đúng chuyển sang trạng thái thắng; đoán sai khi hết lượt chuyển sang trạng thái thua.
- Không cho chọn lại số đã đoán. Đầu vào ngoài phạm vi không đổi trạng thái và không mất lượt.
- Sau khi kết thúc, chỉ có thể bắt đầu lại; không tiếp tục sửa kết quả của phiên cũ.

Với phạm vi 1–7 và phản hồi so sánh chính xác, một chiến lược chia đôi thích hợp có thể tìm đúng trong tối đa ba lần đoán. Điều này không có nghĩa mọi chuỗi ba lựa chọn đều thắng. Ví dụ chọn liên tiếp 1, 2 và 3 sẽ không tìm được đáp án 6.

### Bản HTML tự chứa

Lưu nội dung dưới đây thành `doan-so.html`, sau đó mở tệp bằng trình duyệt. Không cần thư viện, máy chủ hoặc tài nguyên hình ảnh. Đây là mã minh họa để người học tự chạy; phần bài học không yêu cầu thay đổi hệ thống triển khai của dự án.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Đoán số trong ba lượt</title>
<style>
  body { font: 1.1rem/1.6 system-ui, sans-serif; max-width: 42rem;
         margin: 2rem auto; padding: 0 1rem; }
  #choices { display: flex; flex-wrap: wrap; gap: .6rem; }
  button { font: inherit; min-width: 3rem; min-height: 3rem; }
  #restart { margin-top: 1rem; }
</style>
<h1>Đoán số trong ba lượt</h1>
<p>Tìm số nguyên từ 1 đến 7. Mỗi số chỉ được đoán một lần.</p>
<p id="progress"></p>
<div id="choices" role="group" aria-label="Chọn số để đoán"></div>
<p id="message" role="status" aria-live="polite"></p>
<button id="restart" type="button">Bắt đầu lại</button>
<script>
  const secret = 6;
  const choices = document.querySelector("#choices");
  const progress = document.querySelector("#progress");
  const message = document.querySelector("#message");
  const restart = document.querySelector("#restart");
  let state;

  function start() {
    state = { phase: "playing", remaining: 3, guessed: new Set() };
    message.textContent = "Hãy chọn số đầu tiên.";
    render();
  }

  function guess(value) {
    if (state.phase !== "playing") return;
    if (!Number.isInteger(value) || value < 1 || value > 7) return;
    if (state.guessed.has(value)) return;

    state.guessed.add(value);
    state.remaining -= 1;

    if (value === secret) {
      state.phase = "won";
      message.textContent = `Đã tìm đúng số ${secret}!`;
    } else if (state.remaining === 0) {
      state.phase = "lost";
      message.textContent = `Đã hết lượt. Số cần tìm là ${secret}.`;
    } else {
      const direction = value < secret ? "lớn hơn" : "nhỏ hơn";
      message.textContent = `Số cần tìm ${direction} ${value}.`;
    }
    render();
  }

  for (let value = 1; value <= 7; value += 1) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = String(value);
    button.addEventListener("click", () => guess(value));
    choices.append(button);
  }

  function render() {
    const labels = { playing: "Đang chơi", won: "Thắng", lost: "Thua" };
    progress.textContent = `${labels[state.phase]}. Còn ${state.remaining} lượt.`;
    for (const button of choices.querySelectorAll("button")) {
      const value = Number(button.textContent);
      button.disabled = state.phase !== "playing" || state.guessed.has(value);
    }
  }

  restart.addEventListener("click", start);
  start();
</script>
</html>
```

### Đọc nguyên mẫu qua ba lớp

**Lớp trạng thái và luật:** `state.phase` phân biệt đang chơi, thắng và thua. `remaining` lưu tài nguyên lượt; `guessed` ghi các số đã chọn. Tách ba thành phần này giúp kiểm tra từng điều kiện thay vì suy trạng thái từ chữ trên màn hình. Hàm `guess` kiểm tra điều kiện trước khi thay đổi những dữ liệu này. Điều kiện đoán đúng được xét trước điều kiện hết lượt để lần đoán cuối cùng đúng vẫn thắng.

**Lớp tương tác:** các nút biểu diễn hành động đang được phép. Số đã đoán bị vô hiệu hóa; khi phiên kết thúc, mọi nút đoán bị khóa. Cách hiển thị này giảm thao tác không hợp lệ, nhưng hàm xử lý vẫn kiểm tra trạng thái, vì điều kiện của luật không nên chỉ nằm trong cách hiển thị nút.

**Lớp trải nghiệm dự kiến:** câu phản hồi ghi rõ đối tượng so sánh là “số cần tìm” để tránh nhầm giữa số vừa chọn và đáp án. Dùng chữ thay vì chỉ đổi màu cũng giữ thông tin thiết yếu đọc được mà không cần phân biệt màu. Người chơi có thể loại bỏ một phần phạm vi rồi ra quyết định tiếp theo. Muốn biết họ có thật sự sử dụng thông tin ấy hay không vẫn cần quan sát phiên chơi.

Số bí mật nằm trong mã phía trình duyệt nên người biết đọc mã có thể xem được. Mục đích ở đây là minh họa tương tác và trạng thái, không phải bảo vệ thông tin trước người cố tình gian lận. Số cố định cũng làm mất bất định khi chơi lại; giữ nó cố định chỉ phục vụ việc tái hiện ví dụ. Chưa nên dùng kết quả chơi lại bản này để đánh giá độ khó.

### Hai dấu vết trạng thái để tự đối chiếu

| Thao tác | Trạng thái sau thao tác | Phản hồi cần thấy |
| :--- | :--- | :--- |
| Bắt đầu | `playing`, còn 3 lượt | Yêu cầu chọn số đầu tiên |
| Chọn 4 | `playing`, còn 2 lượt | Số cần tìm lớn hơn 4 |
| Chọn 6 | `won`, còn 1 lượt | Đã tìm đúng số 6 |
| Cố chọn thêm sau khi thắng | Giữ `won`, còn 1 lượt | Các nút đoán đã bị vô hiệu hóa |

Với phiên khác, chọn **1 → 2 → 3** sẽ chuyển lần lượt qua 2, 1 rồi 0 lượt và kết thúc ở `lost`. Chọn **1 → 2 → 6** phải kết thúc ở `won` dù số lượt còn lại bằng 0. Hai đường này giúp kiểm tra sự khác nhau giữa “hết lượt và sai” với “đúng ở lượt cuối”.

## 7. Quan sát người chơi thay vì chỉ quan sát mã chạy

Một lần chơi thử ngắn có thể tập trung vào giả thuyết: **người mới hiểu phản hồi so sánh và sử dụng nó cho lựa chọn tiếp theo**.

1. Cho người thử biết mục đích của buổi thử và hỏi họ có đồng ý tham gia không. Không cần thu tên hoặc thông tin cá nhân để kiểm tra giả thuyết này.
2. Đưa phần hướng dẫn giống nhau cho từng người. Tránh giải thích thêm chiến lược ngay trước lần chọn đầu tiên.
3. Ghi các số họ chọn, phản hồi hệ thống và tình huống họ yêu cầu trợ giúp. Ghi hành vi trước, không tự gán động cơ.
4. Sau phiên, hỏi: “Bạn hiểu câu lớn hơn vừa rồi như thế nào?” và “Bạn dựa vào đâu để chọn số tiếp theo?”.
5. Nếu thay câu phản hồi, chỉ thay yếu tố cần kiểm tra rồi thử lại với người chưa biết đáp án. Người đã nhìn thấy số 6 không còn là người chơi mới của tình huống này.

Nếu một người chọn số ngoài phạm vi còn có thể đúng, chưa thể lập tức kết luận họ không biết suy luận. Có thể họ không đọc thông báo, hiểu ngược câu so sánh hoặc chỉ đang thử xem nút bị xử lý thế nào. Cách quan sát và câu hỏi tiếp theo cần phân biệt các khả năng đó.

Không đặt mục tiêu rằng ai cũng phải thắng ngay. Người chơi có thể thất bại mà vẫn hiểu nguyên nhân, muốn thử lại và thấy luật công bằng. Điều cần tránh là thất bại do thông tin thiết yếu không thể nhận biết hoặc do quy tắc thực tế khác với điều đã thông báo.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Vấn đề gây ra | Cách tiếp cận tốt hơn |
| :--- | :--- | :--- |
| Có chuyển động và hiệu ứng tức là đã có lối chơi | Đội phát triển tối ưu phần trình diễn khi chưa xác định người chơi làm gì | Mô tả hành động, thông tin và hệ quả của một vòng chơi ngắn |
| Thêm nhiều nút sẽ làm game có chiều sâu | Gánh nặng điều khiển tăng nhưng lựa chọn vẫn có thể giống nhau | So sánh các hệ quả và sự đánh đổi giữa hành động |
| Quy tắc phải khó đoán mới tạo thử thách | Người chơi nhầm lỗi giao diện với thử thách chủ đích | Giữ luật nhất quán; tạo thử thách bằng tình huống và giới hạn rõ |
| Không có chiến thắng nghĩa là không có mục tiêu | Bỏ qua khám phá, sáng tạo và mục tiêu tự đặt | Xác định điều người chơi muốn đạt, kể cả khi không có điểm số |
| Người chơi ở lại lâu nghĩa là họ thích | Không nhận ra việc mắc kẹt hoặc không tìm thấy cách thoát | Kết hợp quan sát hành vi với câu hỏi sau phiên |
| Trải nghiệm dự kiến sẽ tự xuất hiện nếu mã đúng | Nguyên mẫu đáp ứng chức năng nhưng không tạo trải nghiệm mong muốn | Kiểm tra cả trạng thái hệ thống lẫn cách người chơi hiểu và phản ứng |

## Bài thực hành

Các dữ kiện dưới đây được đặt riêng cho từng bài, không phải kết quả khảo sát thực tế. Làm độc lập từng bài và trình bày lý do, không chỉ ghi kết luận.

### Bài 1. Nhận diện hệ thống chơi

Một nguyên mẫu có bảng 2 × 2, tọa độ `(x, y)` với mỗi giá trị từ 1 đến 2; đi phải tăng `x`, đi xuống tăng `y`. Nhân vật bắt đầu tại `(1, 1)`, vỏ sò ở `(2, 2)`, có 3 lượt di chuyển. Mỗi bước trái/phải/lên/xuống hợp lệ tiêu tốn 1 lượt; bước ra ngoài bảng bị từ chối và không mất lượt. Khi đến vỏ sò, người chơi thắng ngay; nếu hết lượt mà chưa đến thì thua. Giao diện hiển thị vị trí, lượt còn lại và thông báo kết thúc.

Lập bảng bảy thành phần của hệ thống như phần 1, sau đó ghi trạng thái cho chuỗi **phải → xuống**. Giải thích vì sao hình ảnh tĩnh của chính bảng này chưa cung cấp cùng loại tương tác.

### Bài 2. Kiểm tra hành động ở biên

Dùng đúng luật của sản phẩm đoán số: số bí mật 6, phạm vi 1–7, bắt đầu với 3 lượt. Xét chuỗi giá trị gửi vào `guess`: **4 → 4 → 8 → 1 → 6 → 3**. Hai giá trị 4 liên tiếp mô phỏng việc gọi hàm trực tiếp; không giả định rằng nút đang bị khóa vẫn có thể được bấm bằng giao diện thông thường.

Lập bảng sau từng lời gọi gồm: chấp nhận hay bỏ qua, tập số đã đoán, lượt còn lại và `phase`. Chỉ ra kết quả nếu lập trình viên xét “hết lượt” trước “đoán đúng”, và nêu thứ tự kiểm tra cần giữ để tránh lỗi đó.

### Bài 3. Tách ý định khỏi bằng chứng

Nhóm thiết kế muốn người chơi “thấy mỗi lượt đoán đem lại thông tin hữu ích”. Trong 5 phiên thử minh họa, có 3 người giải thích câu “lớn hơn” theo hướng ngược với ý định; cả 3 đều tiếp tục chọn số ngoài phạm vi còn có thể đúng. Chưa có dữ liệu về mức độ thích game. Bản hiện tại chỉ ghi “lớn hơn”, không ghi đối tượng so sánh.

Viết ba dòng phân biệt **ý định**, **quan sát** và **diễn giải cần kiểm tra**. Đề xuất một thay đổi thông báo, một câu hỏi sau phiên và hai dữ kiện cần ghi cho lần thử tiếp theo. Nêu một kết luận không được rút ra từ năm phiên này.

### Bài 4. Thiết kế vòng chơi không bắt buộc có màn thắng

Với hoạt động chăm sóc một khu vườn nhỏ, cho hai chậu A và B đang trống, 2 hạt giống và 2 đơn vị nước. Gieo vào chậu trống tốn 1 hạt; tưới chậu đã gieo và chưa nở tốn 1 nước rồi làm chậu đó nở hoa. Không có đồng hồ, điểm số hoặc màn thắng; người chơi tự đặt mục tiêu bố trí vườn. Thao tác không hợp lệ không tiêu hao tài nguyên. Người chơi nhìn thấy tài nguyên còn lại, hình dạng cây và thông báo bằng chữ.

Chưa cần viết mã, hãy mô tả:

- Một trạng thái bắt đầu với dữ liệu cụ thể.
- Hai loại hành động mà người chơi có thể thực hiện.
- Một ràng buộc tạo ra khác biệt giữa hai lựa chọn.
- Phản hồi giúp người chơi nhận ra hệ quả.
- Một thay đổi hành vi mà bạn muốn quan sát khi họ đã học được quy tắc.

Ghi thêm một dấu vết **gieo A → tưới A → tưới A lần nữa**, kèm tài nguyên sau mỗi bước. Sau đó bỏ giới hạn nước và dự đoán cách chơi sẽ thay đổi thế nào. Ghi dự đoán dưới dạng giả thuyết, không viết như kết quả đã quan sát. Hoạt động này giúp nối ý tưởng trải nghiệm với những thay đổi có thể thực hiện trong nguyên mẫu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Một bảng phân tích hợp lệ:

| Thành phần | Áp dụng vào nguyên mẫu |
| :--- | :--- |
| Người tham gia | Một người chọn hướng; hệ thống thực thi luật |
| Trạng thái | Vị trí nhân vật, vị trí vỏ sò, lượt còn lại và `playing/won/lost` |
| Hành động | Đi một ô theo một trong bốn hướng khi còn đang chơi |
| Quy tắc | Không ra ngoài bảng; bước hợp lệ mất 1 lượt; đến sò thì thắng |
| Mục tiêu | Đến `(2, 2)` trong số lượt cho phép |
| Phản hồi | Vị trí và bộ đếm cập nhật, thông báo thắng/thua hoặc bước bị từ chối |
| Tiến triển và kết thúc | Sau phải: `(2, 1)`, còn 2; sau xuống: `(2, 2)`, còn 1, thắng |

Ảnh tĩnh có thể truyền đạt bối cảnh hoặc luật, nhưng không nhận hành động rồi cập nhật hệ quả theo chuỗi này. Việc nó trông giống màn chơi không tự tạo vòng tương tác của nguyên mẫu.

**Bài 2.** Trước chuỗi gọi: tập rỗng, còn 3, `playing`.

| Lời gọi | Xử lý | Tập đã đoán | Còn lượt | `phase` |
| :--- | :--- | :--- | :--- | :--- |
| `guess(4)` | Chấp nhận | `{4}` | 2 | `playing` |
| `guess(4)` | Bỏ qua vì trùng | `{4}` | 2 | `playing` |
| `guess(8)` | Bỏ qua vì ngoài phạm vi | `{4}` | 2 | `playing` |
| `guess(1)` | Chấp nhận | `{4, 1}` | 1 | `playing` |
| `guess(6)` | Chấp nhận và thắng | `{4, 1, 6}` | 0 | `won` |
| `guess(3)` | Bỏ qua vì phiên đã kết thúc | `{4, 1, 6}` | 0 | `won` |

Nếu sau khi trừ lượt mà xét hết lượt trước đoán đúng, lần chọn 6 có thể bị gán thua dù đáp án đúng. Thứ tự là: kiểm tra phiên còn chơi → kiểm tra miền giá trị và trùng → ghi lựa chọn, trừ lượt → xét đúng → xét sai và hết lượt → phản hồi so sánh. Nhờ vậy đầu vào không hợp lệ không tiêu hao lượt, còn đáp án đúng ở lượt cuối vẫn thắng.

**Bài 3.** Ý định: mỗi lượt tạo thông tin giúp chọn lượt tiếp. Quan sát: ba trong năm người giải thích ngược và tiếp tục chọn ngoài phạm vi khả dĩ. Diễn giải cần kiểm tra: thông báo thiếu chủ ngữ có thể gây hiểu nhầm; chưa chứng minh đây là nguyên nhân duy nhất. Đổi thành “Số cần tìm lớn hơn 4”, giữ nguyên luật và số lượt để tập trung kiểm tra cách hiểu. Sau phiên hỏi “Bạn hiểu câu vừa rồi nói gì về số cần tìm?”. Ghi số được chọn sau thông báo và lời người thử giải thích thông báo đó. Không kết luận “game không thú vị” hay “mọi người đều hiểu sai”; dữ kiện hiện có chỉ chỉ ra vấn đề cần kiểm tra trong nhóm thử nhỏ.

**Bài 4.** Ban đầu A/B trống, hạt = 2, nước = 2. Hai loại hành động là gieo và tưới. Chọn gieo A hay B tạo khác biệt vị trí; sau khi gieo cả hai, có thể chọn thứ tự chăm sóc theo bố cục mong muốn. Phản hồi phải cho thấy chậu nào đổi và tài nguyên nào giảm, không chỉ đổi màu nút.

| Bước | A | B | Hạt | Nước |
| :--- | :--- | :--- | :--- | :--- |
| Bắt đầu | Trống | Trống | 2 | 2 |
| Gieo A | Đã gieo, chưa nở | Trống | 1 | 2 |
| Tưới A | Nở hoa | Trống | 1 | 1 |
| Tưới A lần nữa | Nở hoa, không đổi | Trống | 1 | 1 |

Lần tưới lặp không hợp lệ nên chỉ thông báo “Chậu A đã nở hoa”, không mất nước. Một dấu hiệu học được luật là người chơi chuyển sang chậu chưa nở thay vì tưới lặp. Giả thuyết khi nước vô hạn: người chơi ít cân nhắc việc tiết kiệm nước hơn; vẫn còn giới hạn hai chậu và hai hạt nên không suy ra toàn bộ lựa chọn biến mất. Không có màn thắng không có nghĩa không có mục tiêu: bố cục khu vườn là mục tiêu người chơi tự đặt. Với dữ kiện này, nước đủ làm nở cả hai chậu, nên không được mô tả việc chọn một chậu là buộc từ bỏ chậu kia.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nút làm nhân vật chuyển động chưa đủ chứng minh nguyên mẫu tạo ra trải nghiệm chơi có chủ đích?
2. Cùng một phím Enter dùng để mở màn chơi rồi xác nhận một lựa chọn: thao tác và hành động khác nhau ở đâu?
3. Vì sao nhiều nút hơn chưa chắc làm tăng quyền tác động của người chơi?
4. Trong ví dụ đoán số cố định, bất định có nhất thiết đến từ việc sinh số ngẫu nhiên không?
5. “Giới hạn ba lượt”, “người chơi chia đôi phạm vi” và “cảm giác suy luận hiệu quả” lần lượt thuộc lớp nào của MDA?
6. Nếu tất cả phép chuyển trạng thái đều đúng, có thể bỏ bước quan sát người chơi không? Vì sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nút đó mới chứng minh khả năng nhận đầu vào và phản hồi. Còn phải xác định mục tiêu hoặc động lực, các ràng buộc và hệ quả để người chơi có lý do lựa chọn và tiếp tục tham gia.
2. Enter là thao tác vật lý; mở màn và xác nhận là hai hành động được hệ thống diễn giải theo trạng thái. Làm rõ ngữ cảnh giúp người chơi dự đoán đúng hệ quả của cùng một phím.
3. Nếu các nút dẫn tới cùng hệ quả hoặc người chơi không nhận biết được khác biệt, thêm nút chỉ tăng gánh nặng điều khiển. Quyền tác động gắn với lựa chọn và ảnh hưởng có thể nhận biết, không phải số nút.
4. Không. Người chơi mới chưa biết đáp án dù nó cố định; thông tin bị ẩn cũng tạo bất định. Khi đã biết số 6 từ lần chơi trước, dùng lại tình huống cố định không còn kiểm tra được cùng mức bất định.
5. Giới hạn lượt là **Mechanics**; cách chia đôi phạm vi khi chơi là **Dynamics**; cảm giác mong muốn là **Aesthetics**. Lớp cuối cần kiểm tra qua trải nghiệm thực, không suy ra chắc chắn từ hai lớp trước.
6. Không. Trạng thái đúng không bảo đảm thông báo dễ hiểu, cách điều khiển phù hợp hoặc cảm xúc đúng ý định. Quan sát và hỏi sau phiên giúp phân biệt lỗi hiểu phản hồi với thử thách do luật chơi chủ đích tạo ra.

</details>

## Checklist trước khi xuất bản

- [ ] Mô tả được người chơi, trạng thái, hành động, luật và mục tiêu hoặc động lực của nguyên mẫu.
- [ ] Chỉ ra một vòng quan sát → quyết định → thao tác → hệ quả → phản hồi có thể theo dõi thực tế.
- [ ] Tách được thao tác đầu vào khỏi hành động được diễn giải theo trạng thái hiện tại.
- [ ] Nêu được ít nhất hai lựa chọn có hệ quả phân biệt được, thay vì chỉ thêm nút giống nhau.
- [ ] Kiểm tra số sai, số trùng và thao tác sau khi kết thúc không tiêu hao lượt hoặc sửa kết quả đã chốt.
- [ ] Xác nhận đoán đúng ở lượt cuối cho kết quả thắng, còn đoán sai ở lượt cuối cho kết quả thua.
- [ ] Phản hồi thiết yếu có chữ hoặc ký hiệu dễ hiểu, không chỉ dựa vào màu.
- [ ] Ghi rõ số 6 cố định phục vụ tái hiện, không dùng lượt chơi lại để tuyên bố độ khó đã được kiểm chứng.
- [ ] Tách ghi chép ý định thiết kế, hành vi quan sát và diễn giải cần kiểm tra trong kế hoạch chơi thử.
- [ ] Kiểm tra thao tác bắt đầu lại khôi phục 3 lượt, xóa tập số đã đoán và mở lại các lựa chọn.

## Ghi nhớ

Trò chơi không chỉ là tập hợp tài nguyên và chức năng. Cần nhìn cùng lúc vào luật, trạng thái, hành động, thông tin và người tham gia. Tương tác có chất lượng giúp người chơi hình thành ý định, thực hiện hành động và nhận biết hệ quả. Trải nghiệm cảm nhận là kết quả cần tìm hiểu thông qua người chơi, chứ không thể được bảo đảm chỉ bằng một danh sách tính năng.

Khi bắt đầu nguyên mẫu, hãy viết được một vòng chơi rõ ràng trước khi tăng độ phức tạp kỹ thuật. Một ví dụ nhỏ, có luật nhất quán và phản hồi kiểm tra được, cung cấp nền tảng tốt hơn một cảnh trình diễn lớn nhưng chưa biết đang kiểm chứng điều gì.

## Tài liệu tham khảo

- [Hunicke, LeBlanc và Zubek: MDA: A Formal Approach to Game Design and Game Research](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/) — nguồn gốc khung Mechanics, Dynamics và Aesthetics để phân tích quan hệ giữa hệ thống và trải nghiệm.
- [Godot Engine: Your first 2D game](https://docs.godotengine.org/en/stable/getting_started/first_2d_game/) — tài liệu chính thức cho một ví dụ triển khai game nhỏ; phù hợp để học tiếp cách đưa ý tưởng thành nguyên mẫu sau phần khái niệm.
- [Game Accessibility Guidelines: Ensure no essential information is conveyed by a fixed colour alone](https://gameaccessibilityguidelines.com/ensure-no-essential-information-is-conveyed-by-a-fixed-colour-alone/) — hướng dẫn dùng thêm chữ, hình dạng hoặc phương tiện khác khi truyền đạt thông tin thiết yếu bằng màu.
