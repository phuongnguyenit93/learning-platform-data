# Phân biệt logic đồng bộ, tác vụ bất đồng bộ và coroutine

> **Trọng tâm bài học:** phân biệt công việc hoàn tất trong một lời gọi, kết quả đến sau và chuỗi được tiếp tục qua nhiều nhịp game. **Nguyên tắc cốt lõi:** mọi lần tiếp diễn phải có người sở hữu, điểm áp dụng và đồng hồ rõ ràng; từ khóa `async` hoặc `yield` không tự bảo đảm chạy nhẹ, chạy song song hay còn quyền sửa màn hiện tại.

## Mục tiêu học tập

- Phân loại công việc theo thời điểm hoàn tất, nơi chờ và quyền cập nhật trạng thái.
- Phân biệt bất đồng bộ, không chặn, đồng thời và song song bằng tình huống game.
- Mô tả ai tiếp tục một `async function` và ai tiếp tục một generator dùng như coroutine.
- Giữ vòng cập nhật ngắn, không chờ I/O trong phép chuyển trạng thái của một nhịp.
- Thiết kế quyền sở hữu, hủy và loại bỏ kết quả đến muộn khi đổi màn hoặc đóng phiên.

Một nhân vật đi thêm một ô, một gói tài nguyên đang được tải và một lời nhắc xuất hiện trong vài nhịp chơi đều là công việc của game. Tuy nhiên, chúng không có cùng điều kiện hoàn tất, không được tiếp tục bởi cùng một bộ điều phối và không nên nắm cùng quyền sửa trạng thái. Chọn sai cơ chế có thể khiến game đứng hình, kết quả của màn cũ ghi vào màn mới hoặc một hiệu ứng còn chạy sau khi đối tượng đã bị thu hồi.

Bài học này đặt ba cơ chế trong cùng một nguyên mẫu: **logic luật chơi chạy đồng bộ**, **kết quả tải đến bất đồng bộ**, và **chuỗi hướng dẫn được một bộ lập lịch tiếp tục qua nhiều nhịp bằng generator**. Ví dụ dùng JavaScript để nhìn rõ thứ tự thực thi, không yêu cầu engine hoặc dịch vụ bên ngoài. Đây là mô hình dạy học, không phải một bộ tải tài nguyên hay hệ thống coroutine dùng ngay cho mọi dự án.

## 1. Ba cơ chế trả lời những câu hỏi khác nhau

### 1.1. Logic đồng bộ: hoàn tất một lần gọi trước khi bên gọi đi tiếp

Một hàm đồng bộ thực hiện công việc của lần gọi đó rồi trả kết quả hoặc ném lỗi về bên gọi. Trong một đoạn xử lý tuần tự, câu lệnh sau lời gọi dùng được kết quả ngay khi hàm trả về.

```javascript
function applyMove(state, direction) {
  if (state.phase !== "playing") return state;
  if (direction !== -1 && direction !== 1) return state;
  const nextX = Math.max(0, Math.min(3, state.x + direction));
  return { ...state, x: nextX };
}

const before = { phase: "playing", x: 1 };
const after = applyMove(before, 1);
console.log(after.x); // 2: lần gọi đã tạo xong kết quả.
```

Đồng bộ không đồng nghĩa với nhanh. Một phép cập nhật bốn dòng có thể rất ngắn; một vòng lặp duyệt hàng triệu phần tử cũng có thể là đồng bộ. Cả hai đều giữ luồng gọi cho đến khi công việc của chúng hoàn tất. Đồng bộ cũng không có nghĩa là mọi hàm trong toàn chương trình đều chỉ chạy trên một luồng: một hệ thống đa luồng vẫn có các lời gọi đồng bộ bên trong từng luồng.

Đối với lõi luật nhỏ, tính tuần tự là lợi thế. Có thể kiểm tra điều kiện, tạo trạng thái kế tiếp và kết quả của cùng một hành động trong một lần gọi. Không phải giữ một nửa giao dịch đang dở trong lúc đợi mạng. Nếu cần xác nhận từ máy chủ, nên mô hình hóa trạng thái “đang chờ xác nhận”, sau đó tiếp nhận một kết quả hợp lệ ở một lần chuyển khác, thay vì giả định một lời gọi đã hoàn tất toàn bộ nghiệp vụ.

### 1.2. Tác vụ bất đồng bộ: kết quả có thể đến sau

Một API bất đồng bộ cho phép bên gọi đăng ký hoặc nhận một đại diện cho kết quả tương lai, rồi tiếp tục theo hợp đồng của API. Kết quả có thể thành công, thất bại hoặc bị hủy. Callback, Promise, task và signal là những cách biểu đạt khác nhau; không phải mọi API đều có đủ cả ba kết cục hoặc cùng quy tắc hủy.

Trong JavaScript, `async function` trả về Promise. Phần thân trước điểm tạm dừng vẫn được thực hiện khi hàm được gọi. `await` giúp diễn đạt sự phụ thuộc vào kết quả theo kiểu tuần tự, nhưng không tự đưa phần tính toán nặng sang một worker. Cần đọc đúng API được gọi, không suy hiệu năng từ từ khóa. [MDN: async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function)

```javascript
async function prepareLabel() {
  console.log("Bắt đầu");
  const text = await Promise.resolve("Đã sẵn sàng");
  console.log(text);
}

prepareLabel();
console.log("Bên gọi vẫn tiếp tục");
```

Trong ví dụ JavaScript này, dòng cuối xuất hiện trước phần sau `await`, dù Promise được tạo với giá trị có sẵn. `await` tạm dừng riêng phần tiếp diễn của hàm chứa nó, không phải lệnh dừng cả chương trình. Cách xử lý lỗi và tiếp diễn này được giải thích trong [MDN: await](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await).

Điều quan trọng với game không phải “có `await` hay chưa”, mà là: **lúc kết quả đến, ai còn có quyền sử dụng nó?** Một yêu cầu tải bản đồ có thể được khởi tạo trong màn A, hoàn tất khi người chơi đã sang màn B. Kết quả tải đúng vẫn có thể là kết quả không còn phù hợp để áp dụng.

### 1.3. Coroutine: giữ vị trí tiếp diễn qua những điểm nhường quyền

Coroutine là cách tổ chức một công việc có thể tạm dừng và tiếp tục từ vị trí đã giữ. Trong game, nó thường giúp diễn đạt chuỗi “bật gợi ý → đợi → tắt gợi ý” theo một mạch, thay vì rải các cờ và bộ đếm khắp nhiều callback.

Nhưng coroutine không phải một loại CPU khác. Đoạn giữa hai điểm nhường quyền vẫn phải chạy xong khi được tiếp tục. Nếu đoạn đó quá nặng, nó vẫn làm trễ vòng cập nhật trên luồng đang thực thi.

Một JavaScript generator cung cấp một cơ chế giữ trạng thái lặp và tiếp tục bằng `next()`. Chỉ tạo generator không khiến nó tự chạy theo khung hình. Trong bài này, một scheduler do ta viết sẽ gọi `next()` ở những nhịp đã định; chính hợp đồng của scheduler biến generator thành chuỗi công việc trải qua thời gian game. [MDN: Generator](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Generator)

```javascript
function* showHint() {
  console.log("Bật gợi ý");
  yield { ticks: 2 };
  console.log("Tắt gợi ý");
}
```

Đối tượng `{ ticks: 2 }` không có quyền năng chờ sẵn trong JavaScript. Nó chỉ là dữ liệu mà scheduler của ví dụ sẽ hiểu. Nếu một bên khác gọi `next()` ngay hai lần liên tiếp, cả hai lệnh in có thể xảy ra trong cùng lượt thực thi. Vì vậy, đọc code coroutine mà bỏ qua bộ điều phối sẽ đọc thiếu một nửa cơ chế.

### 1.4. Không đặt ba nhãn vào một hàng loại trừ nhau

| Góc phân biệt | Điều cần xác định | Ví dụ trong nguyên mẫu |
| --- | --- | --- |
| Đồng bộ hay bất đồng bộ | Bên gọi nhận kết quả cuối trong lần gọi hay qua một lần tiếp diễn? | `applyMove` trả trạng thái ngay; tải tài nguyên có kết quả sau |
| Chặn hay không chặn | Trong khi chờ hoặc xử lý, luồng cần phục vụ công việc khác có bị giữ lại không? | Chờ bận trên main thread làm game không nhận đầu vào |
| Đồng thời hay song song | Nhiều công việc đang cùng có tiến trình, hay thực sự thực thi cùng lúc? | Hai yêu cầu tải cùng chờ có thể đồng thời mà không có hai đoạn JavaScript chạy song song |
| Coroutine hay chuỗi callback | Vị trí tiếp diễn của một công việc được biểu diễn thế nào? | Generator giữ biến cục bộ giữa các nhịp |
| Luồng sở hữu trạng thái | Nơi nào được phép quyết định trạng thái của game? | Chỉ đầu nhịp cập nhật nhận kết quả tải vào màn hiện hành |

Một coroutine có thể đợi một thao tác bất đồng bộ. Một hàm bất đồng bộ có những đoạn đồng bộ bên trong. Một worker tính toán song song vẫn cần gửi kết quả về và kiểm tra nó có thuộc phiên hiện tại không. Các nhãn mô tả những trục khác nhau, không phải ba ngăn “chỉ được chọn một”.

## 2. Bảo vệ vòng cập nhật trước khi lựa chọn cú pháp

### 2.1. Luật của một nhịp không nên nửa xong, nửa đang chờ

Giả sử game nhận lệnh “đi sang phải” tại nhịp 120. Một thiết kế rõ ràng là:

1. Chốt những kết quả bên ngoài đủ điều kiện áp dụng ở đầu nhịp.
2. Đọc trạng thái hiện tại và ý định đầu vào của nhịp này.
3. Áp dụng luật đồng bộ, tạo trạng thái sau nhịp.
4. Chạy một phần ngắn của các chuỗi thời gian đến hạn.
5. Tạo dữ liệu trình bày từ trạng thái đã chốt.

Nếu chen `await loadMap()` giữa bước kiểm tra va chạm và bước cập nhật vị trí, phần còn lại có thể tiếp tục sau nhiều nhịp hoặc sau khi đổi màn. Khi ấy “trạng thái đã kiểm tra” không còn là “trạng thái đang được sửa”. Không phải mọi `await` đều sai, nhưng **đặt điểm tạm dừng vào giữa một hợp đồng nguyên khối** cần có thiết kế phiên bản và kiểm tra lại rõ ràng.

Thay vì vậy, hãy tách hai loại chuyển:

- `RequestMap`: chuyển sang `loading`, khởi tạo công việc bên ngoài.
- `MapLoaded` hoặc `MapFailed`: được hàng chờ chuyển vào vòng cập nhật, xác nhận đúng chủ sở hữu rồi tạo trạng thái kế tiếp.

Game có thể hiển thị màn chờ, cho phép hủy hoặc tiếp tục một phần giao diện trong thời gian đó. Đó là lựa chọn sản phẩm được biểu diễn thành trạng thái, không phải một luồng xử lý bị quên giữa chừng.

### 2.2. “Bất đồng bộ” không cứu một đoạn tính toán chặn

Ví dụ sau chưa làm giảm thời gian giữ luồng của phép tính:

```javascript
async function calculateScore(samples) {
  let total = 0;
  for (const value of samples) total += value * value;
  return total;
}
```

Phép duyệt vẫn xảy ra trước khi bên gọi nhận được quyền chạy tiếp sau lời gọi. Đổi tên thành `async` chủ yếu đổi giao diện kết quả. Có ba hướng xử lý khác nhau, tùy phép đo:

- Giảm khối lượng hoặc thay thuật toán, tránh tính lại phần không đổi.
- Chia thành các phần nhỏ, lưu tiến độ và nhường quyền theo ngân sách của scheduler.
- Chuyển phần phù hợp sang worker hoặc hệ job của engine, dùng dữ liệu đầu vào/đầu ra có ranh giới rõ.

Chia việc qua nhiều nhịp làm giảm thời gian của từng phần, nhưng có thể tăng độ trễ từ lúc bắt đầu tới lúc có kết quả đầy đủ. Thực thi ở worker có thêm chi phí truyền dữ liệu, phối hợp và đồng bộ. Không chọn theo khẩu hiệu “đa luồng nhanh hơn”; đo đúng cảnh, số lượng dữ liệu và thiết bị mục tiêu. Nguyên tắc tránh giữ event loop quá lâu được trình bày trong [Node.js: Don't Block the Event Loop](https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop).

Một bẫy khác là liên tiếp `await Promise.resolve()` rồi nghĩ trình duyệt chắc chắn đã có một khung hình để vẽ. Trong JavaScript, việc tiếp diễn Promise và cơ hội render không phải cùng một cam kết. Muốn phân bổ theo frame hoặc thời gian game, phải dùng cơ chế lập lịch thực sự thích hợp của môi trường, không dùng tên `await` làm đồng hồ.

## 3. Khi nào tiếp tục, và khi tiếp tục thì dữ liệu nào còn đúng?

### 3.1. Hoàn tất không đồng nghĩa được phép áp dụng

Mỗi công việc vượt ra ngoài một lần gọi nên có tối thiểu các thông tin sau:

| Thông tin | Câu hỏi phải trả lời |
| --- | --- |
| Chủ sở hữu | Màn, thực thể hay phiên nào tạo công việc? |
| Định danh lần chạy | Hai lần yêu cầu cùng tên tài nguyên có bị nhầm là một không? |
| Điều kiện kết thúc | Thành công, lỗi, timeout và hủy được nhận biết thế nào? |
| Điểm áp dụng | Kết quả được đưa vào game ở đâu? |
| Chính sách kết quả cũ | Bỏ qua, cache an toàn hay áp dụng theo phiên bản? |
| Dọn tài nguyên | Ai gỡ listener, giải phóng handle và đóng chuỗi chờ? |

Nguyên mẫu dùng `epoch`, một số nguyên tăng mỗi lần mở màn hoặc đóng phiên. Nó không phải thời gian và cũng không phải mã người chơi. Hai lần mở cùng màn vẫn có `epoch` khác nhau. Kết quả chỉ được chấp nhận nếu `owner === currentEpoch` và trạng thái còn `loading`.

Đây là cơ chế loại bỏ kết quả lỗi thời trong phạm vi một đối tượng game. Nó không phải khóa phân tán, chữ ký xác thực mạng hay thay thế cho phiên bản dữ liệu trên máy chủ. Nếu lưu trạng thái lâu dài, quy tắc đồng thời và quyền ghi phải được thiết kế ở hệ thống sở hữu dữ liệu đó.

### 3.2. Hủy việc và từ chối kết quả là hai lớp bảo vệ

Hủy chủ động giúp tiết kiệm công việc không còn cần thiết. Tuy nhiên, có thể đã quá muộn: thao tác vừa hoàn tất, completion đã được xếp hàng hoặc API chỉ hỗ trợ yêu cầu hủy hợp tác. Vì vậy, khi đổi màn thường cần cả hai:

1. Yêu cầu dừng thao tác bên ngoài và dọn phần sở hữu cục bộ.
2. Đổi định danh lần chạy, rồi kiểm tra lại định danh khi nhận kết quả.

`AbortController` và `AbortSignal` là ví dụ về cơ chế truyền yêu cầu hủy cho các API có hỗ trợ. Một signal không tự hủy mọi Promise hay hoàn tác tác dụng phụ mà công việc đã gây ra. Cần nối signal vào đúng thao tác và xử lý kết cục theo hợp đồng của API. [MDN: AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)

Trong loader giả lập ở sản phẩm mẫu, `cancel()` chỉ đánh dấu đã yêu cầu hủy. Bộ kiểm thử vẫn có thể giao kết quả sau đó để chứng minh lớp kiểm tra `epoch` hoạt động. Thiết kế cố ý yếu này không nên bị đọc thành một bộ tải đã giải phóng xong toàn bộ I/O. Với API thật, adapter còn phải ngắt yêu cầu nếu được hỗ trợ và trả các tài nguyên không còn sử dụng.

### 3.3. Coroutine cũng cần một người sở hữu

Một chuỗi đợi hai nhịp rồi tắt gợi ý không nên tìm lại “gợi ý hiện tại” một cách vô điều kiện sau hai nhịp. Người chơi có thể đã đổi màn. Scheduler cần biết task thuộc epoch nào; thao tác viết của chuỗi cũng phải tôn trọng chủ sở hữu.

`finally` hữu ích để dọn trạng thái mà coroutine đã tạo, nhưng đừng giả định mọi scheduler hoặc engine đều dừng coroutine theo cùng cách. Scheduler nhỏ trong bài gọi `return()` trên generator của task bị hủy. Các `finally` trong ví dụ không `yield` và không mở thêm công việc. Chúng dọn một cờ gợi ý của đúng owner. Đây là hợp đồng chủ động của code này, không phải lời bảo đảm về mọi hệ coroutine. Một generator bị hủy trước lần `next()` đầu tiên chưa đi vào thân hàm: `finally` bên trong chưa được thiết lập và không chạy chỉ vì gọi `return()`. Vì vậy tài nguyên được cấp ở bên ngoài generator vẫn phải do bên tạo/owner chịu trách nhiệm thu hồi, không dựa hoàn toàn vào `finally` của một chuỗi có thể chưa bắt đầu.

## 4. Đồng hồ và bộ điều phối là một phần của đặc tả

### 4.1. Đợi một nhịp, một frame hay một giây?

Ba yêu cầu sau khác nhau:

- “Tắt hướng dẫn sau hai **nhịp mô phỏng đang chạy**.”
- “Tắt sau hai **lần vẽ màn hình**.”
- “Tắt sau hai **giây thời gian thực**, kể cả game tạm dừng.”

Bài dùng nhịp game rời rạc để kết quả kiểm thử không phụ thuộc tốc độ máy. Mỗi lần `step()` khi màn `ready` và không pause sẽ tăng đồng hồ scheduler một đơn vị. Không có quy đổi mặc định một tick bằng bao nhiêu mili giây. Khi tích hợp engine, phải chốt fixed timestep, thời gian co giãn và quy tắc pause rồi mới đổi thời lượng sang tick hoặc dùng bộ đếm thời gian phù hợp.

Trong ví dụ, `yield waitTicks(2)` ở tick 1 được tiếp tục ở tick 3, không phải sau hai lần gọi `next()` bất kỳ. Một task mới được thêm sẽ chạy lần đầu khi scheduler được `advance()` tiếp theo. Mỗi task được tiếp tục tối đa một lần trong một lượt `advance()`. Nhờ quy tắc này, một chuỗi nhiều lệnh đợi không tự nuốt hết thời gian của cùng một nhịp.

### 4.2. Tạm dừng không nhất thiết dừng mọi lớp

Nguyên mẫu chọn chính sách sau:

| Lớp | Khi pause |
| --- | --- |
| Completion tải đã tới | Vẫn được tiếp nhận ở đầu lần `step()` |
| Di chuyển theo luật | Không áp dụng |
| Đồng hồ scheduler và chuỗi gợi ý | Không tiến |
| Loader bên ngoài | Không bị giả định đã dừng |
| Đổi màn hoặc đóng phiên | Vẫn có thể được chủ ứng dụng yêu cầu |

Do đó màn có thể tải xong trong lúc pause nhưng người chơi không di chuyển và gợi ý chưa bắt đầu. Một game khác có thể muốn gợi ý UI chạy theo thời gian không co giãn. Cần đưa nó vào scheduler/đồng hồ khác, thay vì vô tình dùng cùng biến thời gian rồi sửa cục bộ từng coroutine.

### 4.3. Đọc đúng engine, không dịch từ khóa từng chữ

- **Unity:** coroutine cho phép tách công việc qua nhiều frame, nhưng phần đồng bộ của nó vẫn chạy trên main thread. Điều kiện tiếp tục phụ thuộc yield instruction và vòng đời của đối tượng. Không nên diễn giải `StartCoroutine` thành “tạo thread nền”. Đối chiếu đúng phiên bản ở [Unity: Write and run coroutines](https://docs.unity3d.com/6000.0/Documentation/Manual/coroutines.html).
- **Godot/GDScript:** `await` signal hoặc coroutine trả quyền cho bên gọi rồi tiếp tục khi điều kiện được đáp ứng. Nó không có cùng hợp đồng với JavaScript `await` trên mọi giá trị; vì vậy không chép nguyên quy tắc microtask của JavaScript sang GDScript. Xem mục *Awaiting signals or coroutines* trong [GDScript reference](https://docs.godotengine.org/en/stable/tutorials/scripting/gdscript/gdscript_basics.html#awaiting-signals-or-coroutines).
- **Generator của bài này:** chỉ biết `{ ticks }`; không hiểu Promise, signal, đợi vật lý hay đợi render. Muốn thêm một kiểu đợi phải mở rộng giao thức và kiểm tra lỗi, không chỉ `yield` một object mới rồi hy vọng nó hoạt động.

Phần đối chiếu nhằm giữ đúng mô hình tư duy. Ví dụ chính bên dưới chạy bằng Node, không phải dự án Unity hoặc Godot đã được kiểm thử.

## 5. Ví dụ hoàn chỉnh: đổi màn và lời nhắc hai nhịp

### 5.1. Đầu vào, đầu ra và các quy tắc của mô hình

Một nguyên mẫu có hành lang gồm các vị trí nguyên `0..3`. Mỗi màn bắt đầu tại 0. `RIGHT` và `LEFT` dịch một ô khi màn đã sẵn sàng; `WAIT` không đổi vị trí. Mục tiêu của sản phẩm mẫu là kiểm chứng **thứ tự thực thi và vòng đời công việc**, không phải thiết kế một game có thử thách hoàn chỉnh.

Quy tắc:

1. `open(name)` tạo epoch mới và khởi động một yêu cầu tải, không chờ tải xong.
2. Trong `loading` hoặc `error`, đầu vào không làm nhân vật đi.
3. Completion chỉ đưa dữ kiện vào hàng chờ, không trực tiếp dịch chuyển nhân vật hay gắn tài nguyên vào màn.
4. Đầu `step()` nhận các completion của đúng epoch; kết quả cũ bị bỏ qua.
5. Khi nhận tải thành công, màn sang `ready` và tạo một chuỗi gợi ý.
6. Ở lần tiếp tục đầu tiên, gợi ý xuất hiện; sau hai tick game nó tắt; sau một tick nữa chuỗi kết thúc.
7. Pause cho phép nhận kết quả tải nhưng không chạy di chuyển hoặc tăng đồng hồ gợi ý.
8. Đổi màn hủy chuỗi cũ, yêu cầu hủy tải cũ và tăng epoch. Đóng phiên từ chối mọi completion về sau.
9. Lỗi trong một coroutine được scheduler thu lại, task đó kết thúc; lỗi không được biến thành thành công.

Sơ đồ luồng của mô hình:

```mermaid
flowchart TD
    O["Mở màn và tăng epoch"] --> L["Loader trả ticket cùng Promise"]
    L --> F["Bên gọi tiếp tục các nhịp game"]
    L --> C["Completion tới sau"]
    C --> Q["Đưa kết quả và owner vào inbox"]
    Q --> V["Đầu step kiểm tra epoch và phase"]
    V -->|"Cũ hoặc đã đóng"| D["Bỏ qua kết quả"]
    V -->|"Đúng và thành công"| R["Chốt ready và thêm coroutine"]
    R --> S["Di chuyển đồng bộ rồi tiếp tục task đến hạn"]
    F --> V
    S --> P["Snapshot để trình bày hoặc kiểm thử"]
    V -->|"Đúng nhưng thất bại"| E["Chốt error không chạy gameplay"]
```

### 5.2. Chương trình tự chứa

Lưu toàn bộ code sau thành `async-game.cjs`, chạy bằng `node async-game.cjs`. Chương trình chỉ dùng module assertion có sẵn của Node và loader điều khiển bằng tay; không truy cập mạng, không đọc tài nguyên thật, không cần thư viện cài thêm. Các lần `await flushCompletion()` trong bài kiểm thử chỉ dành cho Promise trực tiếp của adapter giả lập, không phải công thức “đợi mọi async trong ứng dụng”.

```javascript
"use strict";
const assert = require("node:assert/strict");

function makeLoader() {
  let nextId = 1;
  const pending = new Map();

  function request(scene) {
    let resolve, reject;
    const promise = new Promise((ok, fail) => {
      resolve = ok;
      reject = fail;
    });
    const job = { scene, resolve, reject, cancelRequested: false };
    const id = nextId++;
    pending.set(id, job);
    return {
      id,
      promise,
      // Cố ý chỉ yêu cầu hủy: completion vẫn có thể tới muộn.
      cancel() { job.cancelRequested = true; }
    };
  }

  function settle(id, failed) {
    const job = pending.get(id);
    if (!job) return false;
    pending.delete(id);
    if (failed) job.reject(new Error(`Không tải được ${job.scene}`));
    else job.resolve({ scene: job.scene, spawnX: 0 });
    return true;
  }

  return {
    request,
    succeed: id => settle(id, false),
    fail: id => settle(id, true),
    get pendingCount() { return pending.size; }
  };
}

function waitTicks(ticks) {
  if (!Number.isSafeInteger(ticks) || ticks < 1) {
    throw new RangeError("ticks phải là số nguyên dương an toàn");
  }
  return Object.freeze({ ticks });
}

class TickScheduler {
  constructor() {
    this.tick = 0;
    this.nextId = 1;
    this.tasks = new Map();
    this.errors = [];
  }

  start(iterator, owner) {
    if (!iterator || typeof iterator.next !== "function") {
      throw new TypeError("Cần một iterator");
    }
    const id = this.nextId++;
    this.tasks.set(id, { iterator, owner, wakeAt: this.tick + 1 });
    return id;
  }

  advance(owner) {
    this.tick += 1;
    // Snapshot: task sinh thêm trong lượt này không chạy ngay.
    for (const [id, task] of [...this.tasks]) {
      if (!this.tasks.has(id) || task.owner !== owner) continue;
      if (task.wakeAt > this.tick) continue;
      try {
        const result = task.iterator.next();
        if (result.done) {
          this.tasks.delete(id);
          continue;
        }
        const instruction = result.value;
        if (!instruction || !Number.isSafeInteger(instruction.ticks)
            || instruction.ticks < 1) {
          throw new TypeError("Scheduler chỉ nhận waitTicks(n)");
        }
        task.wakeAt = this.tick + instruction.ticks;
      } catch (error) {
        this.tasks.delete(id);
        this.errors.push({ owner: task.owner, error: String(error) });
        // Đóng generator để chạy cleanup ngắn, không yield.
        try { task.iterator.return?.(); }
        catch (cleanupError) {
          this.errors.push({ owner: task.owner, error: String(cleanupError) });
        }
      }
    }
  }

  cancelOwner(owner) {
    for (const [id, task] of [...this.tasks]) {
      if (task.owner !== owner) continue;
      this.tasks.delete(id);
      try { task.iterator.return?.(); }
      catch (error) {
        this.errors.push({ owner, error: String(error) });
      }
    }
  }

  get size() { return this.tasks.size; }
}

class Game {
  constructor(loader) {
    this.loader = loader;
    this.scheduler = new TickScheduler();
    this.epoch = 0;
    this.scene = "";
    this.phase = "idle";
    this.x = 0;
    this.hint = null;
    this.paused = false;
    this.disposed = false;
    this.ticket = null;
    this.inbox = [];
    this.ignored = 0;
    this.log = [];
  }

  open(scene) {
    if (this.disposed) throw new Error("Phiên đã đóng");
    if (typeof scene !== "string" || scene.trim() === "") {
      throw new TypeError("Tên màn phải có nội dung");
    }
    this.scheduler.cancelOwner(this.epoch);
    this.ticket?.cancel();
    this.epoch += 1;
    this.scene = scene;
    this.phase = "loading";
    this.x = 0;
    this.hint = null;
    const owner = this.epoch;
    const ticket = this.loader.request(scene);
    this.ticket = ticket;
    const deliver = event => {
      if (!this.disposed) this.inbox.push(event);
    };
    // Cả hai kết cục được quan sát từ lúc khởi tạo.
    ticket.promise.then(
      assets => deliver({ kind: "loaded", owner, assets }),
      error => deliver({ kind: "failed", owner, message: String(error.message) })
    );
    return ticket.id;
  }

  *hintSequence(owner) {
    const record = event => this.log.push({
      owner, event, tick: this.scheduler.tick
    });
    try {
      if (owner !== this.epoch || this.disposed) return;
      this.hint = "Thử đi sang phải";
      record("hint-on");
      yield waitTicks(2);
      if (owner !== this.epoch || this.disposed) return;
      this.hint = null;
      record("hint-off");
      yield waitTicks(1);
      if (owner !== this.epoch || this.disposed) return;
      record("hint-finished");
    } finally {
      // Không dọn nhầm gợi ý của owner khác.
      if (owner === this.epoch) this.hint = null;
      record("hint-closed");
    }
  }

  step(command = "WAIT") {
    if (!["LEFT", "RIGHT", "WAIT"].includes(command)) {
      throw new TypeError("Lệnh không hợp lệ");
    }
    if (this.disposed) return this.snapshot();

    const batch = this.inbox;
    this.inbox = [];
    for (const event of batch) {
      if (event.owner !== this.epoch || this.phase !== "loading") {
        this.ignored += 1;
        continue;
      }
      this.ticket = null;
      if (event.kind === "failed") {
        this.phase = "error";
        this.log.push({ owner: event.owner, event: "load-failed" });
      } else if (event.assets.scene === this.scene
                 && event.assets.spawnX === 0) {
        this.phase = "ready";
        this.scheduler.start(this.hintSequence(event.owner), event.owner);
      } else {
        this.phase = "error";
        this.log.push({ owner: event.owner, event: "invalid-assets" });
      }
    }

    if (this.phase === "ready" && !this.paused) {
      const delta = command === "RIGHT" ? 1 : command === "LEFT" ? -1 : 0;
      this.x = Math.max(0, Math.min(3, this.x + delta));
      this.scheduler.advance(this.epoch);
    }
    return this.snapshot();
  }

  setPaused(value) {
    if (typeof value !== "boolean") throw new TypeError("Cần boolean");
    if (!this.disposed) this.paused = value;
  }

  close() {
    if (this.disposed) return;
    this.scheduler.cancelOwner(this.epoch);
    this.ticket?.cancel();
    this.ticket = null;
    this.epoch += 1;
    this.disposed = true;
    this.phase = "disposed";
    this.hint = null;
    this.inbox = [];
  }

  snapshot() {
    return {
      scene: this.scene, phase: this.phase, x: this.x,
      paused: this.paused, hint: this.hint, epoch: this.epoch,
      gameTick: this.scheduler.tick, liveTasks: this.scheduler.size,
      queued: this.inbox.length, ignored: this.ignored
    };
  }
}

async function flushCompletion() {
  // Chỉ dùng với Promise trực tiếp đã settle của loader giả lập.
  await Promise.resolve();
}

async function main() {
  const loader = makeLoader();
  const game = new Game(loader);
  const a = game.open("A");
  game.step("RIGHT");
  assert.equal(game.x, 0); // loading: không đi.
  loader.succeed(a);
  game.step("RIGHT");
  assert.equal(game.phase, "loading"); // callback chưa được tiếp diễn.
  await flushCompletion();
  const first = game.step("RIGHT");
  assert.equal(first.phase, "ready");
  assert.equal(first.x, 1);
  assert.equal(first.gameTick, 1);
  assert.equal(first.hint, "Thử đi sang phải");

  game.setPaused(true);
  game.step("RIGHT");
  assert.equal(game.x, 1);
  assert.equal(game.scheduler.tick, 1);
  game.setPaused(false);
  game.step(); // tick 2: còn đợi.
  assert.notEqual(game.hint, null);
  game.step(); // tick 3: tắt gợi ý.
  assert.equal(game.hint, null);
  game.step(); // tick 4: hoàn tất chuỗi.
  assert.equal(game.scheduler.size, 0);
  assert.deepEqual(
    game.log.filter(e => e.owner === 1).map(e => [e.event, e.tick]),
    [["hint-on", 1], ["hint-off", 3], ["hint-finished", 4], ["hint-closed", 4]]
  );

  const b = game.open("B");
  loader.succeed(b); // Đã settle, nhưng handler còn chờ chạy.
  const c = game.open("C");
  loader.succeed(c);
  await flushCompletion();
  game.step("RIGHT");
  assert.equal(game.scene, "C");
  assert.equal(game.phase, "ready");
  assert.equal(game.x, 1);
  assert.equal(game.ignored, 1); // Completion B không ghi vào C.
  const ownerC = game.epoch;
  const d = game.open("D"); // Hủy gợi ý C đang đợi.
  const finishedBefore = game.log.filter(
    e => e.owner === ownerC && e.event === "hint-finished"
  ).length;
  loader.fail(d);
  await flushCompletion();
  for (let i = 0; i < 5; i++) game.step("RIGHT");
  assert.equal(game.phase, "error");
  assert.equal(game.x, 0);
  assert.equal(game.hint, null);
  assert.equal(game.scheduler.size, 0);
  assert.equal(game.log.filter(
    e => e.owner === ownerC && e.event === "hint-finished"
  ).length, finishedBefore);

  const e = game.open("E");
  game.close();
  const closed = game.snapshot();
  loader.succeed(e); // API giả lập vẫn có thể giao sau yêu cầu hủy.
  await flushCompletion();
  assert.deepEqual(game.step(), closed);
  assert.equal(loader.pendingCount, 0);
  assert.equal(game.scheduler.errors.length, 0);
  console.log("PASS: sync step, async completion, coroutine, pause và đổi màn");
  console.log(JSON.stringify(closed));
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
```

Khi chạy đúng, chương trình in một dòng `PASS` và snapshot cuối có `phase: "disposed"`, `liveTasks: 0`, `queued: 0`. Bộ kiểm tra dùng các điều kiện chứ không phụ thuộc người đọc canh đồng hồ hoặc chờ mạng ngẫu nhiên.

### 5.3. Dấu vết cần quan sát

| Mốc | Lớp đang làm việc | Kết quả quan sát được |
| --- | --- | --- |
| Gọi `open("A")` | Đồng bộ khởi tạo yêu cầu | Có ticket ngay, màn vẫn `loading` |
| `step("RIGHT")` trong khi tải | Logic đồng bộ | Vị trí giữ ở 0 |
| Gọi `succeed(a)` rồi `step()` trong cùng lượt | Promise đã settle, handler chưa chạy | Vẫn `loading` |
| Nhường cho continuation rồi `step("RIGHT")` | Inbox → luật → scheduler | `ready`, x = 1, tick 1, gợi ý bật |
| Pause và gọi `step()` | Inbox vẫn được nhận; gameplay không tiến | x = 1, đồng hồ vẫn 1 |
| Tiếp tục tick 2, 3, 4 | Coroutine được scheduler gọi khi đến hạn | Đợi, tắt, hoàn tất |
| B hoàn tất rồi mở C trước handler B | Kiểm tra quyền áp dụng | Kết quả B bị bỏ, C hoạt động |
| Đổi C sang D khi gợi ý đang đợi | Hủy task có owner | Gợi ý C được dọn, không hoàn tất sau đó |
| Tải D thất bại | Kết quả bất đồng bộ thất bại | `error`, không di chuyển |
| Đóng E trước khi completion tới | Hủy logic và loại kết quả | Snapshot đã đóng không bị thay đổi |

Không có phép tính nào trong `Game.step()` tự động chạy trên thread nền. Việc tải “song song với chơi” ở đây là mô hình tiến trình của hai công việc, không phải phép đo hai CPU thực thi cùng lúc. Loader được điều khiển bằng tay nên không mô phỏng băng thông, giải nén, tải GPU hoặc cơ chế hủy của hệ điều hành.

### 5.4. Vì sao chọn các ranh giới này?

**Thứ nhất, completion không quyết định trực tiếp thế giới game.** Nó chỉ chuyển kết quả vào inbox. Nhờ vậy, test xác định được điểm nhận dữ kiện bên ngoài: đầu `step()`. Sau khi nhận xong batch, phép di chuyển của nhịp không bị chia đôi bởi một `await`.

**Thứ hai, tên màn không được dùng làm định danh lần chạy.** Nếu người chơi mở A lần hai, một completion A từ lần đầu vẫn phải bị từ chối. `epoch` phân biệt hai lần đó ngay cả khi cùng dùng tên tài nguyên. Tương tự, đối tượng trong pool cần generation hoặc định danh đời sống nếu callback có thể sống lâu hơn đối tượng cũ.

**Thứ ba, scheduler không dùng đồng hồ thực.** Bài kiểm tra chạy nhanh hoặc chậm đều có cùng tick 1 → 3 → 4. Đây là lợi thế cho logic có thời gian rời rạc, không phải lý do mọi hiệu ứng hình ảnh đều nên đếm tick game. Renderer có thể nội suy phần trình bày mà không nắm quyền thay đổi kết quả luật.

**Thứ tư, hủy là hành vi có thể kiểm tra.** Khi đổi màn, task được lấy khỏi tập sở hữu trước khi đóng generator. Dữ liệu mà `finally` dọn được giới hạn theo owner. Nếu cleanup lỗi, lỗi được ghi lại riêng, không khiến scheduler tuyên bố task đã chạy thành công.

**Thứ năm, đường thất bại được quan sát từ đầu.** `then` gắn cả nhánh thành công lẫn thất bại ngay lúc yêu cầu được tạo. Không để một Promise reject không ai theo dõi, cũng không biến lỗi tải thành tài nguyên rỗng để gameplay tiếp tục trong trạng thái không xác định.

### 5.5. Các giới hạn cần giữ rõ khi mở rộng

- Code không đưa ra ngân sách mili giây cho từng lần `next()`. Một generator không chịu nhường quyền vẫn có thể chặn cả scheduler. Muốn phát hiện cần đo thời gian và giới hạn khối lượng công việc; không thể cưỡng ép ngắt một vòng lặp JavaScript đang chiếm luồng chỉ bằng kiểm tra ở ngoài nó.
- Hàng chờ và lịch sử log chưa có giới hạn sản xuất. Nếu tiếp nhận nhiều completion, cần giới hạn số công việc đang bay, giới hạn dữ liệu và chính sách quá tải. Không được cắt tùy tiện một kết quả nghiệp vụ cần đối soát.
- Các object của lớp game được để dễ quan sát cho việc học. Một dự án lớn cần đóng gói quyền ghi, tránh code UI sửa trực tiếp `phase`, `epoch` hoặc `scheduler.tasks`.
- `cancel()` của loader là cờ mô phỏng; nó không giải phóng yêu cầu chưa settle. Test đã settle tất cả yêu cầu mình tạo. Adapter thật cần theo dõi và thu hồi tài nguyên chờ khi đóng ứng dụng.
- Generator cleanup trong bài ngắn và không `yield`. Nếu cleanup muốn chờ async, phải thiết kế một hợp đồng đóng khác; không giả định một lần `return()` đã hoàn tất chuỗi dọn nhiều bước.
- Logic một người chơi cục bộ này chưa có xác thực mạng, đồng bộ nhiều máy, retry idempotent hay lưu bền. Không dùng `epoch` cục bộ làm bằng chứng một phần thưởng máy chủ chưa được cấp lần nào.

## 6. Chọn cơ chế theo hợp đồng của công việc

| Công việc | Hướng mặc định hợp lý | Điều phải kiểm tra thêm |
| --- | --- | --- |
| Áp dụng một lệnh đi và kiểm tra biên | Hàm đồng bộ ngắn | Trạng thái đầu vào, bất biến và thứ tự luật |
| Chờ tải tệp hoặc phản hồi dịch vụ | API bất đồng bộ có quan sát kết cục | Chủ sở hữu, hủy, kết quả cũ, lỗi và timeout |
| Hiện gợi ý qua ba mốc thời gian game | Coroutine hoặc state machine có scheduler | Đồng hồ, pause, thứ tự tiếp tục và dọn khi đổi màn |
| Tính đường trên dữ liệu lớn | Đo trước; tối ưu, chia việc hoặc job/worker | Ngân sách, phiên bản bản đồ, quyền áp dụng kết quả |
| Hiệu ứng mỗi khung hình phụ thuộc đầu vào hiện tại | Update hoặc mô hình trạng thái rõ | Không sinh thêm một task trùng mỗi frame |
| Cảnh nhiều nhánh, có lưu/khôi phục giữa chừng | State machine có trạng thái tường minh có thể phù hợp hơn | Khả năng kiểm tra, lưu trạng thái và đường thoát |

Coroutine giúp dễ đọc một chuỗi có thứ tự, nhưng biến cục bộ đang treo không phải lúc nào cũng là dạng lưu game tốt. Nếu cần mở menu để thấy nhiệm vụ đang ở bước nào, cần phục hồi sau đóng ứng dụng hoặc cần chỉnh sửa trình tự bằng công cụ, một mô hình trạng thái tường minh có thể dễ quản lý hơn. Hai cách có thể cùng tồn tại: trạng thái nghiệp vụ lưu rõ, coroutine chỉ dàn dựng phần trình bày của trạng thái đó.

Cũng không nên khởi động một yêu cầu async mới mỗi lần update khi công việc cũ chưa xong. Ví dụ “tải icon còn thiếu” cần cache, đánh dấu đang tải và giới hạn concurrency. “Hủy yêu cầu cũ rồi tạo mới mỗi frame” có thể làm không yêu cầu nào có cơ hội hoàn tất. Chính sách gộp, thay thế và hàng chờ phải bám vào ý nghĩa của dữ liệu.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc kết luận sai | Hệ quả trong game | Hướng sửa |
| --- | --- | --- |
| Thêm `async` vào vòng tính toán dài rồi gọi từ update | Frame vẫn bị giữ bởi phần tính toán đồng bộ | Đo, giảm việc, chia lát hoặc chuyển phần phù hợp ra worker |
| Chờ bận `while (!loaded)` trên cùng luồng nhận completion | Completion không có cơ hội cập nhật cờ, game mất đáp ứng | Đăng ký kết quả và trở về vòng lặp, biểu diễn `loading` rõ ràng |
| Coroutine có `yield` ở cuối nên mọi phần trước đó đều nhẹ | Một lần tiếp tục vẫn tốn hàng chục mili giây | Giới hạn phần giữa hai điểm nhường quyền, không chỉ đếm số `yield` |
| Chỉ kiểm tra tên tài nguyên trước khi áp dụng | Lần mở A cũ ghi vào lần mở A mới | Dùng định danh lần chạy/generation và kiểm tra ở điểm nhận kết quả |
| Yêu cầu hủy rồi bỏ mọi kiểm tra completion | Callback đã xếp hàng vẫn ghi sai màn | Kết hợp yêu cầu dừng với từ chối kết quả không còn chủ sở hữu |
| Sửa vị trí hoặc cấp điểm trong coroutine hiệu ứng | Tắt hiệu ứng có thể đổi kết quả luật | Luật chốt kết quả; coroutine chỉ trình bày kết quả hoặc gửi ý định có kiểm tra |
| Dùng thời gian thực cho mọi chuỗi khi pause | Hướng dẫn kết thúc hoặc sự kiện gameplay xảy ra ngoài ý muốn | Chọn đồng hồ theo mục đích, có chính sách pause riêng |
| Không quan sát lỗi của task đã “bắn rồi quên” | Màn chờ không thoát hoặc lỗi biến mất khỏi log | Gắn owner và nơi giám sát kết cục, đưa trạng thái lỗi về đúng lớp |

Trong nguyên mẫu, nhánh `error` dừng di chuyển của màn đó chứ không báo chương trình đã chết. Một game thật cần đưa cho người chơi hành động khả thi như thử lại hoặc quay về sảnh; mỗi lần thử lại phải có owner mới hoặc mã lần yêu cầu rõ ràng. Không giữ nguyên completion cũ rồi coi nó là kết quả của lượt thử sau.

## Bài thực hành

### Bài 1. Tách ba công việc của một cửa vào màn

Một màn có ba yêu cầu: tính phí mở cổng từ số chìa hiện có; tải bản đồ có thể mất nhiều nhịp; hiển thị dòng “Đã mở cổng” trong ba tick game khi vào thành công. Viết bảng gồm nơi chạy, thời điểm có kết quả, owner và đường thất bại cho từng công việc. Phí chỉ được trừ khi điều kiện nghiệp vụ của việc mở cổng đã được xác nhận. Không dùng completion của hiệu ứng làm bằng chứng trừ chìa.

Dữ kiện của bài: tài khoản có 3 chìa, phí là 2 chìa; chỉ trừ khi kết quả tải của giao dịch hiện hành đã được luật chấp nhận để vào màn. Tải thất bại thì chưa trừ; một lần nhấn lại khi cùng giao dịch đang pending không tạo lần mở mới.

Đầu ra cần có: một thứ tự chuyển trạng thái từ `idle` tới kết quả cuối, bảng số chìa cho hai đường tải thành công/thất bại, và cách tránh trừ phí lần hai khi người chơi nhấn lại trong lúc đang tải. Có thể chọn khóa nút theo trạng thái nhưng phải nêu thêm kiểm tra ở luật; chỉ đổi màu nút không bảo vệ nghiệp vụ.

### Bài 2. Dự đoán thời điểm tiếp tục

Dùng scheduler trong sản phẩm mẫu. Một generator được thêm khi `scheduler.tick === 4`, và có thân sau:

```javascript
function* sequence(trace) {
  trace.push("A");
  yield waitTicks(3);
  trace.push("B");
  yield waitTicks(1);
  trace.push("C");
}
```

Game gọi `advance(owner)` ở các tick mới 5 và 6, rồi pause trong hai lần `step()`, sau đó tiếp tục các tick 7, 8, 9. Lập bảng tick, giá trị mới thêm vào `trace` và số task còn sống. Giải thích vì sao hai lần `step()` khi pause không đẩy B đến sớm hơn.

### Bài 3. Hai lần mở cùng tên

Giả sử owner hiện tại là 20. Gọi `open("Forest")` tạo yêu cầu F1, sau đó gọi `open("Forest")` lần nữa tạo F2. Loader giả lập cho F2 thành công trước, F1 thất bại sau. Mỗi completion đều đã có cơ hội chạy handler trước lần `step()` kế tiếp.

Viết bảng gồm owner từng yêu cầu, trạng thái trước/sau mỗi lần `step()` và số completion bị bỏ. Nêu hai assertion để chứng minh lỗi F1 không biến màn Forest lần hai thành `error`. Sau đó thay thứ tự thành F1 thành công và F2 thất bại; kết quả hợp lệ của lần mở thứ hai phải là gì?

### Bài 4. Tải xong khi pause và hủy hai thời điểm của coroutine

Dùng đúng các lớp của sản phẩm mẫu, bắt đầu từ một `Game` và loader mới. Thực hiện lần lượt các bước dưới đây; khi có `flushCompletion()` thì phải đợi nó xong trước bước kế tiếp:

1. `game.setPaused(true)`, sau đó `a = game.open("A")`.
2. `loader.succeed(a)`; đợi `flushCompletion()`; gọi `game.step("RIGHT")`.
3. Gọi thêm `game.step("WAIT")` trong khi vẫn pause.
4. `game.setPaused(false)`; gọi `game.step("RIGHT")`.
5. `b = game.open("B")`; gọi `game.step("RIGHT")` khi B còn tải.
6. `loader.fail(b)`; đợi `flushCompletion()`; gọi `game.step("RIGHT")`.
7. `c = game.open("C")`; `game.setPaused(true)`; `loader.succeed(c)`; đợi `flushCompletion()`; gọi `game.step("LEFT")`.
8. Gọi `game.close()` trước khi bỏ pause hoặc chạy một nhịp của C.

Nộp bảng sau mỗi bước với `epoch, phase, x, gameTick, liveTasks, hint`. Liệt kê các sự kiện gợi ý của owner A và C, giải thích khác biệt giữa hủy chuỗi đã bắt đầu và chưa bắt đầu. Viết ít nhất bốn assertion bảo vệ việc không di chuyển khi pause, không tăng tick khi tải lỗi, không còn task sau đóng và không ghi nhận C đã chạy xong. Đây là kiểm thử thứ tự thực thi; không quy đổi tick thành giây.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Phép tính phí và kiểm tra số dư phù hợp với hàm đồng bộ ngắn. Yêu cầu tải dùng adapter async có owner của lần mở. Hiển thị ba tick là công việc có scheduler riêng, không được quyết định tài khoản đã trừ bao nhiêu. Một phương án là `idle → opening/pending → entered` hoặc `failed`; luật không nhận một lần mở mới cho cùng giao dịch khi đang pending. Theo dữ kiện đã chốt, chỉ trừ 2 chìa ở điểm chấp nhận vào màn thành công; tải thất bại giữ nguyên 3 chìa. Một sản phẩm chọn giữ phí trước rồi hoàn phải đặc tả giao dịch khác, không áp chính sách đó vào ca đang giải. Không vừa trừ ở callback tải, vừa trừ khi hiệu ứng xong. Nếu là tài nguyên máy chủ, cần định danh nghiệp vụ và quyền quyết định ở máy chủ, không chỉ owner UI.

Theo chính sách dữ kiện của bài, ba công việc cùng điểm chốt có hợp đồng sau:

| Công việc | Nơi và lúc có kết quả | Owner / thất bại |
| --- | --- | --- |
| Kiểm tra đủ 2 chìa và nhận yêu cầu mở | Lõi luật đồng bộ, ngay trong lệnh mở | Giao dịch hiện hành; thiếu chìa thì giữ `idle`, không khởi tạo tải |
| Tải bản đồ | Adapter async; completion đưa vào hàng chờ | Mã giao dịch/epoch của lần mở; lỗi sang `failed`, chưa trừ chìa |
| Chốt vào màn | Đầu nhịp nhận completion thành công hợp lệ | Kiểm tra còn pending và đúng owner, trừ một lần 3 → 1 rồi sang `entered` |
| Hiển thị thông báo 3 tick | Scheduler tiếp tục một chuỗi trình bày | Owner màn đã vào; đổi màn thì dọn, không sửa số chìa |

Nhấn lại trong `pending` bị luật từ chối nên số chìa vẫn 3 và chỉ có một yêu cầu tải. Đường thành công là `idle(3) → pending(3) → entered(1)`; đường lỗi là `idle(3) → pending(3) → failed(3)`. Completion trùng sau `entered` không qua điều kiện pending nên không trừ thêm. Nếu số chìa có thể bị công việc khác thay đổi trong lúc tải, phải kiểm tra lại khả năng trả phí tại điểm chốt hoặc thiết kế giữ chỗ có định danh; bài không tự suy ra một giao dịch đa hệ thống từ owner UI.

**Bài 2.** Tick 5 thêm A, task đợi tới 8. Tick 6 và 7 không thêm gì. Tick 8 thêm B, task đợi tới 9. Tick 9 thêm C rồi generator trả `done`, task bị xóa. Số task còn sống là 1 sau tick 5, 6, 7, 8 và 0 sau tick 9. Hai lần step lúc pause không gọi advance nên không làm thay đổi tick hoặc wakeAt. Không có số mili giây nào được suy ra từ dữ kiện này.

| Sau thao tác | Tick | Mục mới trong trace | Task còn sống |
| --- | ---: | --- | ---: |
| Thêm task khi tick đang 4 | 4 | Không có | 1 |
| Advance thứ nhất | 5 | A | 1 |
| Advance thứ hai | 6 | Không có | 1 |
| Hai lần step khi pause | 6 | Không có | 1 |
| Tiếp tục | 7 | Không có | 1 |
| Tiếp tục | 8 | B | 1 |
| Tiếp tục | 9 | C | 0 |

**Bài 3.** F1 có owner 21, F2 có owner 22. Sau khi F2 thành công được nhận, màn là Forest, `ready`, epoch 22. F1 thất bại có owner 21 nên lần step sau bỏ sự kiện đó; `phase` vẫn ready, `ignored` tăng một. Hai assertion có thể là `phase === "ready"` và `epoch === 22` sau khi nhận lỗi F1; thêm kiểm tra `ignored` để chứng minh nhánh loại bỏ thực sự đã chạy. Nếu F1 thành công còn F2 thất bại, F1 vẫn phải bị bỏ và lần mở hiện hành phải sang error. Không được dùng một bản tải thành công lỗi thời để che lỗi của yêu cầu mới, trừ khi sản phẩm có chính sách cache/fallback được thiết kế tường minh khác.

Với chuỗi F2 thành công trước F1 thất bại, lấy `ignored = 0` ở đầu ca:

| Mốc | Trước nhận kết quả | Sau step | ignored |
| --- | --- | --- | ---: |
| Mở F1 rồi F2 | epoch 20, màn cũ | Chưa step; epoch 22, Forest/loading | 0 |
| F2 thành công, handler chạy rồi step | epoch 22, loading | epoch 22, ready | 0 |
| F1 thất bại, handler chạy rồi step | epoch 22, ready | epoch 22, ready | 1 |

Nếu đổi thành F1 thành công trước F2 thất bại, lần step nhận F1 giữ epoch 22/loading và tăng `ignored` lên 1; lần step nhận lỗi F2 đưa epoch 22 sang `error`, số bị bỏ vẫn 1. `phase` trước/sau phụ thuộc completion nào đã thực sự được giao cho step, không phụ thuộc tên Forest giống nhau.

**Bài 4.** Các giá trị được đọc sau thao tác cuối của mỗi bước:

| Bước | epoch | phase | x | gameTick | liveTasks | hint |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| 1 | 1 | loading | 0 | 0 | 0 | null |
| 2 | 1 | ready | 0 | 0 | 1 | null |
| 3 | 1 | ready | 0 | 0 | 1 | null |
| 4 | 1 | ready | 1 | 1 | 1 | Thử đi sang phải |
| 5 | 2 | loading | 0 | 1 | 0 | null |
| 6 | 2 | error | 0 | 1 | 0 | null |
| 7 | 3 | ready | 0 | 1 | 1 | null |
| 8 | 4 | disposed | 0 | 1 | 0 | null |

Owner 1 có `hint-on` ở tick 1, rồi `hint-closed` ở tick 1 khi mở B; không có `hint-off` hay `hint-finished`. Owner 3 không có sự kiện gợi ý nào: task được xếp nhưng chưa được gọi `next()`; `return()` trước lần bắt đầu không đi vào `try/finally`. Scheduler vẫn xóa task, và `close()` dọn trường của Game tường minh. Điều này chứng minh không nên giao cleanup tài nguyên bên ngoài cho thân coroutine chưa chắc chạy.

Các assertion cần đặt tại đúng mốc, không phải chỉ ở cuối ca:

```javascript
// Sau bước 2:
assert.equal(game.phase, "ready");
assert.equal(game.x, 0);
assert.equal(game.scheduler.tick, 0);
// Sau bước 6:
assert.equal(game.phase, "error");
assert.equal(game.scheduler.tick, 1);
// Sau bước 8:
assert.equal(game.scheduler.size, 0);
assert.equal(game.phase, "disposed");
assert.equal(game.log.some(e => e.owner === 3), false);
assert.equal(game.log.some(e => e.owner === 1 && e.event === "hint-finished"), false);
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai Promise cùng đang chờ không chứng minh có hai đoạn JavaScript đang chạy song song?
2. Điểm khác nhau giữa `yield { ticks: 2 }` và một API có sẵn hiểu “đợi hai tick” nằm ở đâu?
3. Vì sao phải kiểm tra owner ngay khi áp dụng kết quả, kể cả đã gọi cancel lúc đổi màn?
4. Nếu gợi ý tắt sau hai giây thực nhưng game pause, cần quyết định điều gì trước khi sửa code?
5. Vì sao liên tiếp `await Promise.resolve()` không phải hợp đồng cho phép trình duyệt vẽ một frame giữa hai phần tính toán?
6. Khi cần lưu rồi khôi phục một nhiệm vụ nhiều bước qua lần đóng ứng dụng, vì sao trạng thái nghiệp vụ tường minh thường phù hợp hơn chỉ dựa vào biến cục bộ đang treo trong coroutine?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Chúng mô tả hai công việc chưa kết thúc, không mô tả số luồng hoặc thời gian CPU thực thi cùng lúc. Cần biết runtime và phần việc nền của từng API mới kết luận về song song.
2. Generator chỉ trả ra giá trị và giữ vị trí tiếp diễn. Scheduler phải diễn giải giá trị, chọn đồng hồ và gọi tiếp đúng thời điểm; object tự nó không làm thread ngủ hoặc nhường một frame.
3. Completion có thể đã tới hoặc đã vào hàng chờ trước khi yêu cầu hủy có hiệu lực. Kiểm tra owner là điều kiện sử dụng dữ liệu, độc lập với việc tiết kiệm tài nguyên bằng hủy.
4. Chốt gợi ý thuộc thời gian gameplay hay UI/thời gian không co giãn, và pause có dừng nó không. Sau đó dùng đúng đồng hồ; đổi một hằng số thời lượng không giải quyết sự khác biệt về hợp đồng.
5. Continuation của Promise đi qua cơ chế microtask của JavaScript; hoàn tất một microtask không cam kết có một lượt render ở giữa. Nếu mục tiêu là phân bổ CPU theo frame, phải dùng cơ chế lập lịch của môi trường cùng ngân sách đo được; không thay điều đó bằng một Promise đã resolve.
6. Một generator còn giữ vị trí thực thi và biến cục bộ trong bộ nhớ, không tự cung cấp schema lưu bền hay cách khởi tạo lại sau cập nhật phiên bản. Lưu tên bước, dữ liệu nhiệm vụ và phiên bản rõ ràng cho phép kiểm tra/khôi phục có chủ đích; coroutine có thể dàn dựng trình bày của trạng thái ấy nhưng không thay thế hợp đồng lưu game.

</details>

## Checklist nghiệm thu công việc qua nhiều nhịp

- [ ] Mỗi công việc đã ghi rõ đồng bộ hay có kết quả về sau, không suy từ tên hàm.
- [ ] Không có điểm `await` chia đôi một phép cập nhật luật mà thiếu kiểm tra lại trạng thái.
- [ ] Phần CPU giữa hai điểm nhường quyền có ngân sách hoặc lý do đủ nhỏ được kiểm chứng.
- [ ] Completion chỉ được áp dụng tại điểm nhận đã chọn, theo đúng owner và trạng thái hiện hành.
- [ ] Hai lần mở cùng tên tài nguyên vẫn có định danh đời sống khác nhau.
- [ ] Cả thành công và thất bại của thao tác bên ngoài đều có nơi giám sát.
- [ ] Đã kiểm tra kết quả đến muộn sau hủy và sau đóng phiên không sửa màn mới.
- [ ] Mỗi kiểu đợi ghi rõ dùng tick game, frame hay thời gian thực và hành vi khi pause.
- [ ] Đã kiểm tra hủy coroutine trước lần bắt đầu, trong lúc đợi và khi cleanup ném lỗi.
- [ ] Không dùng completion hiệu ứng làm bằng chứng cấp điểm, trừ phí hoặc chốt kết quả luật.
- [ ] Bộ kiểm thử có dấu vết thứ tự xác định, không cần dựa vào việc canh mạng hay đồng hồ ngẫu nhiên.

## Ghi nhớ

Điều cần mang sang nguyên mẫu tiếp theo là một chuỗi câu hỏi: **công việc hoàn tất ở đâu, ai tiếp tục nó, nó thuộc đời sống nào và ai có quyền áp dụng kết quả?** Trả lời rõ bốn câu này thường có giá trị hơn việc dùng nhiều cú pháp async. Bắt đầu bằng luật đồng bộ ngắn; thêm tác vụ bên ngoài và coroutine với các ranh giới sở hữu có thể kiểm tra; chỉ chuyển sang chia lát hoặc song song khi dữ liệu đo cho thấy cần thiết.

## Tài liệu tham khảo

- [MDN — async function](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/async_function): tra giao diện Promise và phần thân của hàm async; không diễn giải từ khóa thành việc tự tạo worker.
- [MDN — await](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/await): tra quy tắc tạm dừng, tiếp diễn và truyền lỗi trong JavaScript; đối chiếu riêng với engine khác.
- [MDN — Generator](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Generator): tra `next`, `return` và giao thức iterator làm cơ sở cho scheduler nhỏ trong bài.
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController): tra signal hủy cho thao tác hỗ trợ; phân biệt yêu cầu dừng công việc với kiểm tra quyền sử dụng kết quả.
- [Node.js — Don't Block the Event Loop](https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop): tra tác động của công việc giữ event loop và các hướng phân chia/offload; ví dụ bài này không phải phép đo hiệu năng Node.
- [Unity 6.0 Manual — Write and run coroutines](https://docs.unity3d.com/6000.0/Documentation/Manual/coroutines.html): tra coroutine qua nhiều frame và hợp đồng của engine; cần dùng đúng tài liệu cho phiên bản dự án.
- [Godot — GDScript reference, Awaiting signals or coroutines](https://docs.godotengine.org/en/stable/tutorials/scripting/gdscript/gdscript_basics.html#awaiting-signals-or-coroutines): tra điểm nhường quyền khi đợi signal/coroutine trong GDScript; không áp nguyên quy tắc JavaScript cho GDScript.
