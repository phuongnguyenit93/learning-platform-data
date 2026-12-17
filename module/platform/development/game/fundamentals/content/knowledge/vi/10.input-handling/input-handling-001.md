# Đọc bàn phím, chuột, tay cầm và cảm ứng

> **Trọng tâm bài học:** đọc và hợp nhất tín hiệu bàn phím, chuột, tay cầm và cảm ứng thành dữ liệu có vòng đời rõ trước khi đưa vào mô phỏng. **Nguyên tắc cốt lõi:** thiết bị chỉ tạo ý định hoặc trạng thái đầu vào; luật chơi xác nhận hệ quả, còn mất tiêu điểm, hủy tiếp xúc và ngắt thiết bị phải vô hiệu hóa đúng nguồn cũ.

## Mục tiêu học tập

- Phân biệt sự kiện vừa xảy ra, trạng thái đang giữ và giá trị liên tục cần lấy mẫu.
- Đọc bàn phím, con trỏ, tay cầm và nhiều tiếp xúc mà không gộp nhầm danh tính.
- Đổi tọa độ con trỏ từ vùng hiển thị sang không gian của bản thử.
- Xóa hoặc vô hiệu hóa đầu vào khi mất tiêu điểm, hủy tiếp xúc và ngắt thiết bị.
- Xây một bản thử có thể chạy, nêu rõ quy tắc hợp nhất nguồn và bằng chứng còn phải kiểm tra trên thiết bị thật.

Một thiết bị không gửi thẳng ý định “đi tới trạm” hay “nhặt kiện”. Nó cung cấp phím, nút, trục, tọa độ hoặc các tiếp xúc đang thay đổi. Công việc đầu tiên của hệ thống đầu vào là đọc những dữ kiện ấy, giữ đúng vòng đời của chúng và chuyển thành một đầu vào mà mô phỏng có thể kiểm tra.

Bài này xây một phòng thử nhỏ trên trình duyệt để nhìn thấy đường đi ấy cho bốn nhóm thiết bị. Các chính sách như ưu tiên nguồn, vùng chết và việc phải nhấn Tiếp tục sau khi chuyển tab là lựa chọn của nguyên mẫu, không phải quy định chung cho mọi game. Các bài về ánh xạ hành động, đổi phím hay điều chỉnh cảm giác sẽ mở rộng chúng; ở đây cần đọc đúng và không để thiết bị quyết định luật chơi.

## 1. Đọc thiết bị là một ranh giới dữ liệu

### 1.1. Ba dạng dữ kiện có cách sử dụng khác nhau

| Dữ kiện | Câu hỏi nó trả lời | Ví dụ | Cách giữ trong nguyên mẫu |
| --- | --- | --- | --- |
| Cạnh sự kiện | Điều gì vừa đổi? | Phím mới nhấn, một ngón bắt đầu chạm, thiết bị ngắt | Cập nhật bộ đọc hoặc thêm một yêu cầu một lần |
| Trạng thái | Điều gì còn đang được giữ? | Trái còn giữ, ngón 17 còn sở hữu nút phải | Giữ tới khi có kết thúc/hủy hợp lệ |
| Giá trị liên tục | Hướng/mức/vị trí hiện tại là bao nhiêu? | Trục cần, vị trí chuột, tọa độ tiếp xúc | Lấy mẫu và chuẩn hóa trước khi mô phỏng dùng |

Nếu coi mỗi `keydown` lặp là một bước di chuyển, tốc độ sẽ gắn với cơ chế lặp của hệ điều hành. Nếu chỉ hỏi phím có đang giữ ở cuối khung, có thể bỏ mất một lần nhấn–thả ngắn. Do đó, bản thử dùng hai đường riêng: trạng thái giữ tạo vector chuyển động; cạnh nhấn tạo yêu cầu nhặt.

Một sự kiện đến không có nghĩa luật đã chấp nhận hành động. Adapter chỉ nói “có yêu cầu nhặt”; mô phỏng kiểm tra vị trí, mục tiêu và trạng thái ván. Đổi từ Space sang nút tay cầm không được mở thêm khoảng cách nhặt hoặc bỏ qua điều kiện kết thúc.

### 1.2. Một ảnh chụp đầu vào có thể giải thích được

Trong ví dụ, mô phỏng chỉ nhận:

```js
const input = {
  move: { x: 0, y: 0 }, // Vector dài không quá 1; Y dương hướng xuống.
  collectCount: 0       // Số cạnh yêu cầu đã nhận, tối đa 4 mỗi lần tiêu thụ.
};
```

Vector không mang tên thiết bị. `collectCount` là một hàng chờ có giới hạn, không phải số lần được cấp điểm. Dữ liệu con trỏ để quan sát tọa độ đi thẳng tới lớp trình bày, vì luật của phòng thử không có hành động ngắm. Nếu muốn click để đi, cần thêm một hợp đồng đích đến; không nên lén coi vị trí màn hình là vận tốc.

```mermaid
flowchart LR
    K["Sự kiện bàn phím"] --> H["Bộ đọc theo nguồn và vòng đời"]
    P["Chuột và các pointerId cảm ứng"] --> H
    G["Lấy mẫu tay cầm đang kết nối"] --> H
    H --> N["Chuẩn hóa đơn vị và loại giá trị"]
    N --> A["Áp chính sách hợp nhất nguồn"]
    A --> S["Ảnh chụp đầu vào và yêu cầu một lần"]
    S --> M["Mô phỏng kiểm tra luật"]
    M --> V["Trạng thái và phản hồi"]
    L["Mất tiêu điểm hoặc hủy"] --> H
```

Ranh giới này cũng giúp gỡ lỗi. Có thể đối chiếu lần lượt: thiết bị đã xuất hiện chưa, adapter đọc được gì, vector sau hợp nhất là gì, luật nhận đầu vào nào và vì sao kết quả thay đổi. Không cần sửa tốc độ nhân vật để che một trục bị đọc ngược.

## 2. Đọc từng nhóm thiết bị theo đúng ý nghĩa

### 2.1. Bàn phím: vị trí phím khác ký tự

Với điều khiển theo vị trí, `KeyboardEvent.code` giúp gọi tên phím vật lý; nó không phải ký tự chắc chắn được in khi người dùng gõ. Bản thử dùng `KeyW`, `KeyA`, `KeyS`, `KeyD` cùng các phím mũi tên, còn giao diện phải nói rõ đó là cấu hình mẫu. Khi làm ô nhập tên hay trò chuyện, cần một đường xử lý văn bản riêng, không dựng văn bản bằng các mã điều khiển. Đối chiếu giới hạn hỗ trợ của `code` trên trình duyệt đích trước khi phát hành. [MDN: KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code)

Bản thử giữ một tập phím đang xuống. `keyup` chỉ bỏ đúng phím ấy. Hai phím cùng chỉ sang phải không cộng thành tốc độ gấp đôi; các hướng đối nhau triệt tiêu theo chính sách đã chốt. `keydown` lặp bị bỏ qua, nên giữ Space chỉ gửi một yêu cầu tới khi thả và nhấn lại. Nút Nhặt HTML còn chặn lặp Enter/Space để việc giữ Enter không kích hoạt lặp theo bàn phím.

Tiêu điểm là điều kiện nhận điều khiển. Không nên chặn Space hoặc mũi tên trên toàn trang khi người dùng đang chọn một nút khác, cuộn trang hay nhập dữ liệu. Trong ví dụ, phím gameplay chỉ được đọc khi vùng chơi có tiêu điểm; những nút HTML còn lại giữ vai trò giao diện của chúng.

### 2.2. Chuột: tọa độ nào, nút nào, chủ sở hữu nào?

Cần phân biệt vị trí tuyệt đối, độ dời tương đối và trạng thái nút. Bài không dùng khóa con trỏ; khi chuột nhấn/kéo trong canvas, điểm hiển thị được đổi sang tọa độ của bảng. Hướng di chuyển bằng chuột vẫn có thể thực hiện qua các nút giữ trên màn hình.

Giả sử bảng logic rộng 480, cao 280 nhưng đang được CSS thu nhỏ. Với hình chữ nhật hiển thị không có phép xoay/skew, đổi tọa độ như sau:

\[
x_{bảng}=\frac{clientX-left}{width_{CSS}}\cdot480,\qquad
y_{bảng}=\frac{clientY-top}{height_{CSS}}\cdot280.
\]

Ví dụ vùng hiển thị bắt đầu tại `(100, 50)`, rộng 240, cao 140. Con trỏ ở `(220, 120)` tương ứng `(240, 140)` trên bảng. Không nhân thêm `devicePixelRatio` vào công thức này: mẫu đã chọn không gian luật cố định và kích thước bitmap bằng 480 × 280. Nếu chuyển sang canvas độ phân giải cao, phải tách rõ bitmap với không gian luật.

Mẫu đặt border trên phần tử bao, không đặt border/padding trên canvas, để công thức trên dùng đúng vùng vẽ. Trong lúc kéo có capture, điểm ra ngoài được kẹp vào cạnh bảng để dễ quan sát; đây không phải phép kiểm tra hit-test cho mọi vùng giao diện. Nếu canvas bị biến đổi CSS phức tạp hoặc có vùng letterbox, công thức cần được thay bằng phép đổi phù hợp; không có một phép chia duy nhất áp dụng cho mọi layout.

### 2.3. Cảm ứng: nhiều tiếp xúc, không có một “ngón hiện tại” toàn cục

Pointer Events cung cấp chung mô hình sự kiện cho chuột, bút và cảm ứng. Mỗi đường tương tác cần gắn với `pointerId`, theo dõi kết thúc hoặc hủy; sự kiện hủy không phải một lần xác nhận thao tác. Chỉ dùng một họ sự kiện cho cùng hành động để tránh vừa đọc pointer vừa đọc touch/mouse tương thích thành hai lần. [MDN: Pointer events](https://developer.mozilla.org/en-US/docs/Web/API/Pointer_events)

Trong phòng thử, mỗi ngón giữ một nút hướng có bản ghi riêng. Thả ngón trái không xóa bản ghi ngón phải; hai ngón giữ cùng một hướng cũng không làm nhân vật nhanh hơn. Khi một ngón rời khỏi nút trong lúc giữ, mẫu vẫn coi nó sở hữu nút ban đầu tới khi kết thúc. Đó là chính sách “giữ theo điểm bắt đầu”, không phải kiểu trượt qua nút nào chọn nút ấy.

Pointer capture giúp tiếp tục nhận dòng tương tác tại phần tử đã nhận nó; phải dọn quyền giữ khi `pointerup`, `pointercancel` hoặc mất capture. `touch-action: none` chỉ đặt trên các vùng điều khiển trực tiếp của game. Phần giải thích và vùng ngoài vẫn có thể cuộn; không vô hiệu hóa thao tác trình duyệt trên toàn tài liệu. [W3C: Pointer Events Level 3](https://www.w3.org/TR/pointerevents3/)

### 2.4. Tay cầm: sự kiện kết nối không phải toàn bộ trạng thái điều khiển

Danh sách từ `navigator.getGamepads()` có thể chứa chỗ trống; không lấy phần tử 0 làm một tay cầm chắc chắn tồn tại. Mẫu gọi API trong mỗi khung đang chạy, xử lý trường hợp API không có hoặc bị chính sách trang chặn, và cho phép tiếp tục dùng thiết bị khác. [MDN: Navigator.getGamepads()](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/getGamepads)

Chỉ khi `mapping === "standard"`, ví dụ mới đọc stick trái từ hai trục đầu và nút số 0 theo bố cục chuẩn. Tay cầm khác bị báo chưa được ánh xạ, không bị đoán nút theo tên thương hiệu. Ký hiệu in trên nút có thể khác nhau; giao diện của sản phẩm thật cần chọn hình gợi ý tương ứng thay vì luôn ghi “A”. [MDN: Gamepad.mapping](https://developer.mozilla.org/en-US/docs/Web/API/Gamepad/mapping)

Trục dùng giá trị có dấu, nút có dữ kiện nhấn và giá trị tương tự. Mẫu lọc vùng chết tròn rồi co lại miền còn lại về `[0, 1]`; vì vậy nghiêng nhẹ vẫn có thể đi chậm. Khi nối hoặc tiếp tục, người chơi phải đưa stick về giữa và thả nút hành động trước khi nhận lượt mới. Sự kiện kết nối/ngắt được dùng để xóa lịch sử cạnh, tránh dùng trạng thái của thiết bị trước đó. [W3C: Gamepad](https://w3c.github.io/gamepad/)

Việc thiết bị đã cắm không bảo đảm trang được phép thấy nó ngay. Tùy trình duyệt, người dùng cần tương tác với tay cầm/trang; còn có giới hạn môi trường bảo mật và chính sách nhúng. Dùng HTTPS hoặc môi trường phát triển cục bộ được trình duyệt coi là tin cậy, thử cả trường hợp không có tay cầm và hiển thị đường thay thế. [MDN: Using the Gamepad API](https://developer.mozilla.org/en-US/docs/Web/API/Gamepad_API/Using_the_Gamepad_API)

## 3. Chốt chính sách hợp nhất và vòng đời

### 3.1. Không cộng mọi thiết bị vào nhau một cách vô điều kiện

Ví dụ dùng quy tắc nhỏ, có thể dự đoán:

1. Gộp bàn phím với các nút hướng trên màn hình bằng trạng thái đúng/sai của từng hướng.
2. Hướng đối nhau triệt tiêu; vector chéo bị giới hạn độ dài về 1.
3. So vector đó với vector tay cầm sau vùng chết. Nguồn có độ lớn lớn hơn được dùng; khi bằng nhau ưu tiên nhóm bàn phím/nút màn hình.
4. Các yêu cầu nhặt từ Space, nút màn hình và cạnh nút tay cầm dùng chung bộ đếm tối đa 4. Yêu cầu vượt giới hạn bị bỏ và có thông báo; không tăng hàng chờ vô hạn.

Đây không phải cách chia thiết bị cho nhiều người chơi. Chỉ có một nhân vật, một tay cầm chuẩn được chọn và các nguồn có thể tranh nhau theo quy tắc trên. Một sản phẩm chơi nhiều người cần xác nhận ghép thiết bị–người chơi, đổi thiết bị và quyền sở hữu riêng; chỉ số tay cầm không phải tài khoản.

### 3.2. Dừng nhận và xóa trạng thái là hai thao tác cùng cần thiết

Nếu chỉ bỏ qua cập nhật lúc game mất tiêu điểm nhưng giữ tập phím cũ, khi quay lại nhân vật có thể tiếp tục đi dù người dùng đã thả phím ở cửa sổ khác. Ngược lại, nếu chỉ xóa tập giữ mà vẫn cho nhận sự kiện trong nền, trạng thái có thể bị lấp lại.

Phòng thử chuyển sang trạng thái ngừng nhận, xóa các nguồn giữ, xóa yêu cầu nhặt chưa tiêu thụ, xóa dấu con trỏ và lịch sử tay cầm. Người dùng phải chọn Bắt đầu/Tiếp tục để nhận lại. Thời gian vắng mặt không được lấy làm `dt` của lần cập nhật kế tiếp. Kết quả nhặt đã được mô phỏng xác nhận không bị hoàn tác vì sau đó ngón chạm bị hủy.

| Tình huống | Xử lý trong bản thử | Điều không được suy ra |
| --- | --- | --- |
| Cửa sổ mất tiêu điểm hoặc trang bị ẩn | Dừng nhận, xóa nguồn và hàng chờ | Không xem phím còn giữ từ lượt trước là lệnh mới |
| Tiêu điểm rời khỏi toàn vùng chơi | Dừng tương tự | Không bắt thao tác từ nút/trang khác |
| Một pointer bị hủy | Bỏ đúng quyền giữ của pointer đó | Không phát thêm yêu cầu nhặt |
| Tay cầm bị ngắt | Reset lịch sử tay cầm, các nguồn khác vẫn dùng được | Không giữ vector cuối cùng vô thời hạn |
| Tiếp tục khi nút tay cầm đang giữ | Chờ về trạng thái trung tính | Không phát cạnh nhấn ma |
| Ván kết thúc | Dừng nhận; chỉ reset mới tạo ván mới | Đầu vào muộn không đổi điểm cũ |

## 4. Ví dụ hoàn chỉnh: phòng đọc đầu vào “Ba kiện sáng”

### 4.1. Luật và cách sử dụng

Một nhân vật hình vuông bắt đầu tại `(40, 140)` trên bảng 480 × 280. Ba kiện lần lượt ở `(80, 140)`, `(240, 140)` và `(400, 140)`. Tốc độ tối đa 120 đơn vị/giây. Nhấn Nhặt khi cách kiện hiện tại không quá 24 đơn vị sẽ nhận đúng một kiện. Nhận đủ ba kiện kết thúc ván; không có nhặt tự động khi đang giữ nút.

- Chọn Bắt đầu/Tiếp tục. Khi vùng chơi có viền tiêu điểm, dùng mũi tên hoặc vị trí WASD để đi, Space để nhặt.
- Giữ nút hướng trên màn hình bằng chuột hoặc ngón tay; chạm/click nút Nhặt để gửi một yêu cầu. Có thể dùng hai ngón cho hai hướng.
- Các nút hướng cũng nhận giữ Space/Enter khi chúng có tiêu điểm bằng Tab. Muốn dùng WASD/mũi tên toàn vùng, chọn lại Bắt đầu/Tiếp tục hoặc chạm bảng.
- Nhấn/kéo trong bảng bằng chuột, bút hoặc ngón tay để quan sát điểm đã đổi sang tọa độ bảng. Dấu cộng không điều khiển luật nhặt và không tự kéo nhân vật.
- Với tay cầm chuẩn: stick trái để đi, nút số 0 để nhặt. Thả nút và đưa stick về giữa sau khi nối/tiếp tục. Bản thử chọn tay cầm chuẩn đầu tiên được liệt kê, không phải trình ghép nhiều người chơi.
- Escape hoặc Tạm dừng dừng nhận; Bắt đầu lại đặt lại cả ván lẫn đầu vào.

Lưu toàn bộ khối sau thành `ba-kien-sang.html`, mở bằng trình duyệt hỗ trợ các API tương ứng. Phần bàn phím/chuột/cảm ứng không phụ thuộc thư viện. Để thử tay cầm, dùng HTTPS hoặc máy chủ phát triển cục bộ và kiểm tra chính sách của trình duyệt; trang nhúng có thể bị chặn. Không cần gửi dữ liệu lên máy chủ.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ba kiện sáng — phòng đọc đầu vào</title>
<style>
  body { font: 1rem/1.55 system-ui,sans-serif; margin: 1.2rem auto;
         max-width: 42rem; padding: 0 1rem; color: #17213a; }
  button { font: inherit; padding: .65rem .9rem; min-width: 3.5rem;
           min-height: 3.2rem; margin: .2rem; }
  #arena { padding: .6rem; border: 2px solid #667; border-radius: .5rem; }
  #arena:focus { outline: 3px solid #246ad1; outline-offset: 3px; }
  canvas { display: block; width: 100%; height: auto; background: #eef2f7;
           touch-action: none; }
  [data-dir] { touch-action: none; user-select: none; }
  #controls { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem; }
  output { display: block; overflow-wrap: anywhere; }
</style>
<h1>Ba kiện sáng</h1>
<p>Đi tới kiện có số, nhấn Nhặt trong tầm 24. Mũi tên/WASD + Space,
   nút trên màn hình hoặc tay cầm chuẩn. Kéo bảng để kiểm tra tọa độ.</p>
<section id="arena" tabindex="0" aria-label="Vùng chơi và bộ điều khiển">
  <button id="start" type="button">Bắt đầu / Tiếp tục</button>
  <button id="pause" type="button">Tạm dừng</button>
  <button id="reset" type="button">Bắt đầu lại</button>
  <canvas id="board" width="480" height="280" aria-label="Bảng ba kiện sáng">
    Dùng bảng số liệu và các nút bên dưới nếu không thấy vùng vẽ.
  </canvas>
  <div id="controls" aria-label="Nút điều khiển">
    <button type="button" data-dir="left" aria-label="Giữ để đi trái">←</button>
    <button type="button" data-dir="up" aria-label="Giữ để đi lên">↑</button>
    <button type="button" data-dir="down" aria-label="Giữ để đi xuống">↓</button>
    <button type="button" data-dir="right" aria-label="Giữ để đi phải">→</button>
    <button id="collect" type="button">Nhặt</button>
  </div>
  <p id="message" role="status">Chưa nhận đầu vào. Chọn Bắt đầu.</p>
  <output id="telemetry" aria-label="Vị trí và dữ liệu đầu vào"></output>
</section>
<script>
"use strict";
const $ = id => document.getElementById(id);
const arena = $("arena"), canvas = $("board");
const ctx = canvas.getContext("2d");
const targets = [{x:80,y:140},{x:240,y:140},{x:400,y:140}];
const clamp = (v,a,b) => Math.max(a,Math.min(b,v));
function limit(x,y) {
  const n = Math.hypot(x,y);
  return n > 1 ? {x:x/n,y:y/n} : {x,y};
}
function deadzone(x,y,d=.18) {
  x = Number.isFinite(x) ? clamp(x,-1,1) : 0;
  y = Number.isFinite(y) ? clamp(y,-1,1) : 0;
  const n = Math.hypot(x,y);
  if (n <= d) return {x:0,y:0};
  const length = (Math.min(n,1)-d)/(1-d);
  return {x:x/n*length,y:y/n*length};
}
function worldPoint(clientX,clientY,r) {
  if (![clientX,clientY,r.left,r.top,r.width,r.height].every(Number.isFinite)
      || r.width <= 0 || r.height <= 0) return null;
  return {x:clamp((clientX-r.left)/r.width*480,0,480),
          y:clamp((clientY-r.top)/r.height*280,0,280)};
}
function initialGame() { return {x:40,y:140,score:0,phase:"play"}; }
function simulate(state,input,dt) {
  if (!Number.isFinite(dt) || dt < 0 || dt > .05)
    throw new RangeError("dt ngoài hợp đồng");
  if (![input.move.x,input.move.y].every(Number.isFinite)
      || !Number.isInteger(input.collectCount)
      || input.collectCount < 0 || input.collectCount > 4)
    throw new TypeError("đầu vào ngoài hợp đồng");
  if (state.phase !== "play") return {state:{...state},note:null};
  const m = limit(input.move.x,input.move.y);
  const next = {...state, x:clamp(state.x+m.x*120*dt,10,470),
                        y:clamp(state.y+m.y*120*dt,10,270)};
  let note = null;
  for (let i=0; i<input.collectCount && next.phase==="play"; i++) {
    const t = targets[next.score];
    if (Math.hypot(next.x-t.x,next.y-t.y) <= 24) {
      next.score++;
      next.phase = next.score===targets.length ? "won" : "play";
      note = next.phase==="won" ? "Đã nhận đủ ba kiện." : "Đã nhận một kiện.";
    } else note = "Chưa trong tầm kiện hiện tại; yêu cầu không tăng điểm.";
  }
  return {state:next,note};
}
function makePadReader() {
  let token=null,ready=false,held=false;
  const reset = () => { token=null; ready=false; held=false; };
  function read(list) {
    const p = Array.from(list || []).find(g => g && g.connected
      && g.mapping==="standard" && g.axes?.length>=2 && g.buttons?.length>=1);
    if (!p) { reset(); return {move:{x:0,y:0},fire:false,note:"Chưa thấy tay cầm chuẩn"}; }
    const nextToken = String(p.index)+":"+p.id;
    if (token!==nextToken) { reset(); token=nextToken; }
    const move = deadzone(p.axes[0],p.axes[1]);
    const down = p.buttons[0]?.pressed===true;
    if (!ready) {
      if (move.x===0 && move.y===0 && !down) ready=true;
      return {move:{x:0,y:0},fire:false,note:"Tay cầm: đưa stick về giữa và thả nút 0"};
    }
    const fire = down && !held;
    held=down;
    return {move,fire,note:"Tay cầm chuẩn ở slot "+p.index};
  }
  return {read,reset};
}
const padReader=makePadReader();
const keys=new Set(), pointerHolds=new Map(), buttonKeys=new Set();
const keyDirections={ArrowLeft:"left",KeyA:"left",ArrowRight:"right",KeyD:"right",
                     ArrowUp:"up",KeyW:"up",ArrowDown:"down",KeyS:"down"};
let game=initialGame(), running=false, pending=0, lastTime=null;
let aimId=null,point=null,padNote="Chưa lấy mẫu",lastMove={x:0,y:0};
function clearInputs() {
  keys.clear(); buttonKeys.clear(); pending=0; padReader.reset();
  const old=[...pointerHolds.entries()];
  pointerHolds.clear();
  for (const [id,entry] of old) {
    try { entry.node.releasePointerCapture(id); } catch (_) {}
  }
  const id=aimId; aimId=null; point=null;
  if (id!==null) { try { canvas.releasePointerCapture(id); } catch (_) {} }
  lastTime=null; lastMove={x:0,y:0};
}
function pause(reason) {
  running=false; clearInputs(); $("message").textContent=reason;
}
function requestCollect() {
  if (!running) return;
  if (pending < 4) pending++;
  else $("message").textContent="Hàng chờ đủ 4 yêu cầu; đã bỏ yêu cầu thêm.";
}
$("start").addEventListener("click",() => {
  if (game.phase!=="play") { pause("Ván đã kết thúc; chọn Bắt đầu lại."); return; }
  clearInputs(); arena.focus(); running=true;
  $("message").textContent="Đang nhận đầu vào. Escape để tạm dừng.";
});
$("pause").addEventListener("click",() => pause("Đã tạm dừng."));
$("reset").addEventListener("click",() => {
  game=initialGame(); pause("Ván mới sẵn sàng. Chọn Bắt đầu.");
});
$("collect").addEventListener("click",requestCollect);
$("collect").addEventListener("keydown",e => {
  if (e.repeat && ["Space","Enter"].includes(e.code)) e.preventDefault();
});
arena.addEventListener("keydown",e => {
  if (!running) return;
  if (e.code==="Escape") { e.preventDefault(); pause("Đã tạm dừng."); return; }
  if (e.target!==arena) return;
  if (!keyDirections[e.code] && e.code!=="Space") return;
  e.preventDefault();
  if (e.repeat || e.isComposing || e.ctrlKey || e.altKey || e.metaKey) return;
  const was=keys.has(e.code); keys.add(e.code);
  if (e.code==="Space" && !was) requestCollect();
});
window.addEventListener("keyup",e => keys.delete(e.code));
for (const node of document.querySelectorAll("[data-dir]")) {
  const dir=node.dataset.dir;
  node.addEventListener("pointerdown",e => {
    if (!running || e.button!==0 || pointerHolds.has(e.pointerId)) return;
    e.preventDefault(); arena.focus();
    try { node.setPointerCapture(e.pointerId); }
    catch (_) { $("message").textContent="Không giữ được pointer; hãy thử lại."; return; }
    pointerHolds.set(e.pointerId,{dir,node});
  });
  const end=e => pointerHolds.delete(e.pointerId);
  node.addEventListener("pointerup",end);
  node.addEventListener("pointercancel",end);
  node.addEventListener("lostpointercapture",end);
  node.addEventListener("keydown",e => {
    if (!running || !["Space","Enter"].includes(e.code)) return;
    e.preventDefault(); if (!e.repeat) buttonKeys.add(dir);
  });
  node.addEventListener("keyup",e => {
    if (["Space","Enter"].includes(e.code)) { e.preventDefault(); buttonKeys.delete(dir); }
  });
  node.addEventListener("blur",() => buttonKeys.delete(dir));
}
function updatePoint(e) {
  point=worldPoint(e.clientX,e.clientY,canvas.getBoundingClientRect());
}
canvas.addEventListener("pointerdown",e => {
  if (!running || e.button!==0 || aimId!==null) return;
  e.preventDefault(); arena.focus();
  try { canvas.setPointerCapture(e.pointerId); } catch (_) { return; }
  aimId=e.pointerId; updatePoint(e);
});
canvas.addEventListener("pointermove",e => {
  if (running && e.pointerId===aimId) updatePoint(e);
});
function endAim(e) { if (e.pointerId===aimId) aimId=null; }
canvas.addEventListener("pointerup",endAim);
canvas.addEventListener("pointercancel",e => {
  if (e.pointerId===aimId) { aimId=null; point=null; }
});
canvas.addEventListener("lostpointercapture",endAim);
window.addEventListener("blur",() => pause("Mất tiêu điểm; cần Tiếp tục."));
document.addEventListener("visibilitychange",() => {
  if (document.hidden) pause("Trang đã ẩn; cần Tiếp tục.");
});
window.addEventListener("pagehide",() => pause("Trang đã rời; cần Tiếp tục."));
arena.addEventListener("focusout",() => queueMicrotask(() => {
  if (!arena.contains(document.activeElement)) pause("Tiêu điểm đã rời vùng chơi.");
}));
window.addEventListener("gamepadconnected",() => padReader.reset());
window.addEventListener("gamepaddisconnected",() => padReader.reset());
function readInput() {
  let pads=[],accessNote=null;
  try {
    if (typeof navigator.getGamepads==="function") pads=navigator.getGamepads();
    else accessNote="Trình duyệt không có getGamepads";
  } catch (_) { accessNote="Trang chưa được phép đọc tay cầm"; }
  const pad=padReader.read(pads);
  padNote=accessNote || pad.note;
  if (pad.fire) requestCollect();
  const dirs=new Set(buttonKeys);
  for (const code of keys) if (keyDirections[code]) dirs.add(keyDirections[code]);
  for (const entry of pointerHolds.values()) dirs.add(entry.dir);
  const digital=limit(Number(dirs.has("right"))-Number(dirs.has("left")),
                      Number(dirs.has("down"))-Number(dirs.has("up")));
  const move=Math.hypot(pad.move.x,pad.move.y)>Math.hypot(digital.x,digital.y)
    ? pad.move : digital;
  const collectCount=pending; pending=0;
  return {move,collectCount};
}
function paint() {
  if (ctx) {
    ctx.clearRect(0,0,480,280);
    ctx.font="16px system-ui"; ctx.textAlign="center";
    targets.forEach((t,i) => {
      ctx.strokeStyle=i===game.score ? "#a24a00" : "#8290a5";
      ctx.setLineDash(i===game.score ? [] : [4,4]);
      ctx.beginPath(); ctx.arc(t.x,t.y,24,0,Math.PI*2); ctx.stroke();
      ctx.fillStyle="#27354d"; ctx.fillText(i<game.score ? "✓" : String(i+1),t.x,t.y-32);
    });
    ctx.setLineDash([]); ctx.fillStyle="#235bb7";
    ctx.fillRect(game.x-8,game.y-8,16,16);
    if (point) {
      ctx.strokeStyle="#7b2287"; ctx.beginPath();
      ctx.moveTo(point.x-6,point.y); ctx.lineTo(point.x+6,point.y);
      ctx.moveTo(point.x,point.y-6); ctx.lineTo(point.x,point.y+6); ctx.stroke();
    }
  }
  const t=targets[game.score];
  $("telemetry").textContent=
    `${running?"RUN":"PAUSE"} | vị trí (${game.x.toFixed(1)},${game.y.toFixed(1)})`+
    ` | kiện ${game.score}/3 | đích ${t?`(${t.x},${t.y})`:"xong"}`+
    ` | vector (${lastMove.x.toFixed(2)},${lastMove.y.toFixed(2)})`+
    ` | pointer ${point?`(${point.x.toFixed(1)},${point.y.toFixed(1)})`:"không"}`+
    ` | ${padNote}${ctx?"":" | Canvas không khả dụng; dùng số liệu"}`;
}
function frame(now) {
  if (running && (document.hidden || !document.hasFocus()))
    pause("Trang không hoạt động; cần Tiếp tục.");
  if (running) {
    const dt=lastTime===null ? 0 : clamp((now-lastTime)/1000,0,.05);
    lastTime=now;
    const input=readInput(); lastMove=input.move;
    const result=simulate(game,input,dt); game=result.state;
    if (result.note) $("message").textContent=result.note;
    if (game.phase==="won") pause("Đã nhận đủ ba kiện. Chọn Bắt đầu lại.");
  } else lastTime=null;
  paint(); requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</html>
```

### 4.2. Vì sao bản thử được thiết kế như vậy?

**Thứ nhất, mọi thiết bị chỉ cung cấp dữ liệu, không cấp điểm.** `simulate` là nơi duy nhất đổi `score`. Nhấn ba thiết bị ở xa kiện vẫn không có điểm. Cách chia này cho phép thử cùng một luật bằng đầu vào giả lập trước khi kiểm tra phần cứng.

**Thứ hai, chuyển động lấy mẫu khác yêu cầu nhặt.** Bộ đếm yêu cầu được lấy ra rồi xóa mỗi khung đang chạy. Việc giữ một nút không làm hàng chờ lớn dần. Tuy nhiên, đây không phải hàng đợi có timestamp theo tick, không lưu replay và không bảo đảm tái lập giữa mọi lịch render; nếu cần mạng hoặc mô phỏng cố định phải chọn ranh giới thời gian tương ứng.

**Thứ ba, chuẩn hóa không làm mất mọi mức analog.** Vector số bị giới hạn về độ dài tối đa 1, không phải mọi vector đều bị chuẩn hóa thành 1. `deadzone(0.59, 0)` với `d = 0.18` cho mức 0.5, nên di chuyển chậm vẫn tồn tại. Vector hai hướng số có độ dài 1 sau giới hạn, tránh đi chéo nhanh hơn.

**Thứ tư, lỗi một khả năng không làm mất các đường điều khiển khác.** Tay cầm không hiện/không đúng mapping được bỏ qua có thông báo. Canvas không có context vẫn còn số liệu và nút; đây chỉ là phương án quan sát tối thiểu, không phải bằng chứng giao diện đã tiếp cận đầy đủ với mọi công cụ hỗ trợ.

**Thứ năm, vòng đời được chốt rõ.** Một lần mất tiêu điểm xóa cả trạng thái giữ và hàng chờ. Pointer hủy chỉ xóa quyền giữ tương ứng. Tay cầm được đọc lại thay vì giữ một vector cuối từ lúc cắm. Không dùng tên thiết bị làm tên người chơi và không xuất chuỗi định danh tay cầm ra bảng số liệu.

### 4.3. Phạm vi kỹ thuật và trường hợp biên

Mẫu giới hạn `dt` mỗi khung ở 0,05 giây để một khung muộn không làm nhân vật nhảy xa. Phần thời gian bị giới hạn không được bù lại, nên khi khựng game có thể chậm hơn thời gian thực. Đây là chính sách an toàn của phòng thử đọc đầu vào, không phải thuật toán mô phỏng hoàn chỉnh. Không được dùng kết quả ở đây để kết luận mọi game đã độc lập tốc độ khung hình.

Ở lần chuyển động đầu tiên sau Bắt đầu, `dt = 0`; việc nhặt vẫn có thể được luật kiểm tra trên vị trí hiện tại. Các yêu cầu ở cùng khung được xử lý sau chuyển động. Nếu một yêu cầu nhặt hợp lệ đổi sang kiện tiếp theo, các yêu cầu còn lại phải xét khoảng cách tới kiện mới; không có quy tắc “một click tự lấy cả ba”.

Khi hai tiếp xúc cùng giữ phải, thả một tiếp xúc vẫn còn đi phải. Khi một tiếp xúc giữ trái và một tiếp xúc giữ phải, chuyển động ngang bằng 0. Hai hướng lên/phải tạo vector `(1/√2, -1/√2)` sau giới hạn. Hành vi này có thể được kiểm tra bằng bảng số liệu trước khi đánh giá cảm giác.

Lần đầu tay cầm xuất hiện mà stick đang lệch/nút 0 đang giữ, adapter trả 0 và chờ trung tính. Kể cả khi về trung tính ở một lần lấy mẫu, lần đó vẫn trả 0; lần lấy mẫu sau mới dùng dữ liệu bình thường. Khi chưa có lần lấy mẫu trung tính, bấm nút khác không phải cách bỏ qua bước này.

### 4.4. Một lượt nghiệm thu có đầu vào và đầu ra rõ

| Bước | Thực hiện | Kết quả cần quan sát |
| --- | --- | --- |
| 1 | Bắt đầu, chưa giữ gì | Vector `(0, 0)`, điểm 0, vị trí `(40, 140)` |
| 2 | Giữ phải khoảng 0,25 giây ở lịch khung đều | Đi khoảng 30 đơn vị, không phải một khoảng theo số sự kiện lặp |
| 3 | Tới gần `(80, 140)`, nhấn và giữ Space | Chỉ một yêu cầu nhặt; nếu đủ tầm thì điểm 1 |
| 4 | Tiếp tục giữ Space | Không tự nhận kiện tiếp theo |
| 5 | Dùng hai ngón giữ phải rồi thả một ngón | Vẫn đi phải tới khi ngón cuối kết thúc |
| 6 | Giữ hướng, chuyển sang cửa sổ khác, thả rồi quay lại | Đang pause; không tiếp tục di chuyển trước khi chọn Tiếp tục |
| 7 | Tiếp tục, nối tay cầm khi đang giữ nút 0 | Không phát yêu cầu nhặt ma; phải thả và nhấn lại sau khi trung tính |
| 8 | Thu đủ ba kiện | Ván dừng, yêu cầu muộn không đổi điểm; reset mới trở về 0 |

Thử các bước trên riêng với chuột, màn hình cảm ứng thật và tay cầm thật. Giả lập sự kiện/đơn vị kiểm tra được phần hợp đồng, nhưng không chứng minh pointer capture, tiêu điểm, vùng chạm và bố cục tay cầm hoạt động trên mọi thiết bị. Ghi phiên bản trình duyệt, hệ điều hành, cách kết nối và loại khả năng đã dùng khi lưu kết quả thử.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả dễ quan sát | Cách sửa trong phạm vi bài |
| --- | --- | --- |
| Dịch chuyển ngay trong mỗi `keydown` | Tốc độ thay theo lặp phím, không theo thời gian mô phỏng | Dùng sự kiện để cập nhật tập giữ, mô phỏng tiêu thụ vector |
| Chỉ có một biến `touchDown` cho cả màn hình | Thả một ngón làm ngón khác mất điều khiển, hoặc giữ bị kẹt | Gắn quyền giữ với từng `pointerId` và xử lý hủy |
| Gắn cả `touchstart`, `mousedown`, `pointerdown` cho cùng hành động | Một thao tác có thể thành nhiều yêu cầu | Chọn một đường pointer cho vùng điều khiển, kiểm tra cả đường kích hoạt nút giao diện |
| Dùng `clientX` làm tọa độ thế giới | Tương tác lệch khi bảng đổi kích thước/vị trí | Đổi qua hình chữ nhật hiển thị và không gian luật đã chọn |
| Giữ đối tượng tay cầm lúc kết nối rồi chỉ đọc bản đó | Dữ liệu có thể không phản ánh lần lấy mẫu mong muốn; mất thiết bị không được xử lý | Lấy lại danh sách trong nhịp đọc và reset lịch sử theo vòng đời |
| Đoán nút 0 luôn mang cùng ký hiệu trên mọi thiết bị | Gợi ý sai hoặc hành động không đúng | Kiểm tra mapping; với thiết bị chưa hỗ trợ, không đoán và nêu đường thay thế |
| Chuẩn hóa mọi cần lệch thành vector đơn vị | Nghiêng nhẹ cũng chạy hết tốc độ | Chỉ giới hạn khi vượt 1 và chọn vùng chết có giữ mức analog |
| Mất tiêu điểm chỉ đặt `paused = true` | Khi tiếp tục còn phím/nút và yêu cầu cũ | Chặn nhận, xóa nguồn giữ/hàng chờ, đặt lại lịch sử thời gian |

Một kiểm tra quan trọng là **không có đầu vào cũng là một đầu vào hợp lệ**. Game cần đứng yên và tiếp tục hiển thị hướng dẫn khi không có tay cầm, khi tay cầm chưa được cho thấy hoặc khi không có ngón chạm. Không nên coi mọi dữ kiện thiếu là lỗi khiến vòng chơi dừng hẳn.

## Bài thực hành

### Bài 1. Dấu vết hai ngón và một phím

Đầu vào đang chạy, không có tay cầm. Ban đầu mọi nguồn trống. Các sự kiện lần lượt là: pointer 11 giữ phải; pointer 12 cũng giữ phải; `KeyW` xuống; pointer 11 bị `pointercancel`; pointer 12 thả; `KeyW` thả. Không có bước mô phỏng xen giữa ngoài các lần lấy mẫu sau từng sự kiện.

Lập bảng vector sau mỗi sự kiện. Giải thích vì sao hủy pointer 11 không được xóa pointer 12 và vì sao giai đoạn hai hướng không có độ dài `√2`.

### Bài 2. Tọa độ và vùng đích

Một canvas logic 480 × 280 có hình chữ nhật hiển thị `left = 30`, `top = 20`, `width = 360`, `height = 210`, không border/padding/biến đổi CSS. Pointer ở `(210, 125)`; nhân vật ở `(220, 140)` và kiện hiện tại ở `(240, 140)`.

Tính điểm bảng. Cho biết thao tác đánh dấu điểm có tự nhặt kiện không; sau đó nếu có đúng một yêu cầu Nhặt với `dt = 0`, kết quả điểm thay đổi ra sao. Tính thêm kết quả `worldPoint` khi `width = 0`, và giải thích vì sao không chia tiếp.

### Bài 3. Nối tay cầm và chuyển tab

Các lần lấy mẫu của cùng một tay cầm chuẩn có stick luôn trung tính, nút số 0 lần lượt là: `true, true, false, true, true, false, true`. Bộ đọc bắt đầu mới. Sau đó trang mất tiêu điểm và tất cả đầu vào được xóa; người dùng chọn Tiếp tục trong lúc nút 0 vẫn giữ. Ba mẫu tiếp theo là `true, false, true`.

Lập hai dãy `fire`. Nêu số yêu cầu có thể vào hàng chờ trước và sau lần chuyển tab, nhưng không suy số điểm nếu chưa biết vị trí. Nếu API bị chặn, nêu hai đường điều khiển còn dùng được trong mẫu.

### Bài 4. Đối soát đầu vào hỗn hợp qua lần tạm dừng

Dùng đúng chính sách và hàm của “Ba kiện sáng”, nhưng đặt trạng thái bắt đầu riêng cho bài này là `{x:60,y:140,score:0,phase:"play"}`. Vùng chơi đang chạy, mọi nguồn trống và bộ đọc tay cầm vừa reset. Mỗi dòng dưới đây có đúng một lần gọi `readInput`, tiếp theo là `simulate` với `dt` đã cho; giữa các dòng không có lần lấy mẫu hay cập nhật nào khác. Khi dừng, không gọi hai hàm đó. Các pointer nói tới đều ở nút hướng phải; tín hiệu tay cầm có mapping chuẩn, luôn cùng slot và danh tính.

| Dòng | Sự kiện trước lần lấy mẫu | Mẫu tay cầm `(axisX, axisY, button0)` | `dt` |
| --- | --- | --- | --- |
| 1 | `KeyA` xuống, pointer 21 và 22 cùng giữ phải | `(1, 0, true)` | 0,05 |
| 2 | `KeyA` thả, pointer 21 bị hủy; pointer 22 còn giữ | `(0, 0, false)` | 0,05 |
| 3 | Pointer 22 thả; nút Nhặt được kích hoạt sáu lần trước khi lấy mẫu | `(0.59, 0, false)` | 0,05 |
| 4 | Cửa sổ mất tiêu điểm; trong lúc dừng có một yêu cầu Nhặt và pointer 23 cố giữ phải | Không lấy mẫu | Không cập nhật |
| 5 | Chọn Tiếp tục; không nguồn số nào được nhấn lại | `(0, 0, true)` | 0 |
| 6 | Không thêm sự kiện | `(0, 0, false)` | 0,05 |
| 7 | Không thêm sự kiện | `(0.59, 0, true)` | 0,05 |

Lập bảng sau từng dòng: quyền giữ pointer còn hiệu lực, vector đưa vào luật, số yêu cầu được tiêu thụ, vị trí và điểm. Ghi riêng số yêu cầu bị bỏ vì đầy hàng chờ. Giải thích vì sao không được cộng số click thành điểm, vì sao dòng 5 chưa phát cạnh và đưa ra bốn ca hồi quy tối thiểu cho bộ đọc này. Không cần tạo lại giao diện.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Dấu vết theo quy tắc của bản thử:

| Sau sự kiện | Hướng còn hiệu lực | Vector |
| --- | --- | --- |
| Pointer 11 giữ phải | Phải | `(1, 0)` |
| Pointer 12 giữ phải | Phải | `(1, 0)` |
| `KeyW` xuống | Phải + lên | `(1/√2, -1/√2)` |
| Pointer 11 bị hủy | Pointer 12 còn phải, `KeyW` còn lên | `(1/√2, -1/√2)` |
| Pointer 12 thả | Chỉ còn lên | `(0, -1)` |
| `KeyW` thả | Không hướng | `(0, 0)` |

Nguồn vật lý có danh tính riêng nhưng hướng được gộp bằng sự có mặt, không cộng số ngón. Hủy một quyền giữ không phải lệnh reset toàn hệ thống. `limit` giữ độ dài vector không vượt 1 nên chéo không làm tăng tốc độ tối đa.

**Bài 2.** `x = (210−30)/360 × 480 = 240`; `y = (125−20)/210 × 280 = 140`. Điểm bảng là `(240, 140)`. Đánh dấu chỉ đổi lớp quan sát con trỏ, không phát Nhặt. Một yêu cầu Nhặt sau đó với `dt = 0` kiểm tra khoảng cách `20 ≤ 24`, nên nhận một kiện và tăng điểm đúng một. Với `width = 0`, hàm trả `null` vì vùng hiện tại không có phép đổi tỷ lệ hợp lệ; không sinh số vô hạn rồi đưa vào luật.

**Bài 3.** Trước chuyển tab, dãy `fire` là `false, false, false, true, false, false, true`. Hai mẫu đầu chưa trung tính nên không được trang bị nhận cạnh; mẫu thứ ba trang bị nhưng chưa phát. Có hai cạnh yêu cầu hợp lệ, chưa biết có được cấp điểm hay không.

Sau reset do vòng đời, dãy là `false, false, true`: đang giữ không thành lần nhấn mới; thả để trung tính rồi nhấn mới phát. Hàng chờ chưa tiêu thụ trước khi mất tiêu điểm đã bị xóa. Nếu API tay cầm bị chặn, vẫn có thể dùng bàn phím hoặc chuột/cảm ứng trên các nút màn hình. Không đổi sang dữ liệu tay cầm giả có nút luôn giữ.

**Bài 4.** Ở dòng 1, hai hướng số đối nhau nên triệt tiêu, còn tay cầm mới thấy chưa về trung tính nên chưa được dùng. Dòng 2 chỉ hủy pointer 21, vì vậy pointer 22 vẫn tạo hướng phải. Mẫu trung tính trang bị bộ đọc tay cầm nhưng bản thân mẫu đó vẫn trả vector 0 và không phát cạnh.

| Dòng | Pointer còn giữ phải | Vector vào luật | Yêu cầu tiêu thụ | `x` | Điểm / kiện đang xét |
| --- | --- | --- | --- | --- | --- |
| 1 | 21, 22 | `(0,0)` | 0 | 60 | 0 / kiện tại 80 |
| 2 | 22 | `(1,0)` | 0 | 66 | 0 / kiện tại 80 |
| 3 | Không | `(0.5,0)` | 4 | 69 | 1 / kiện tại 240 |
| 4 | Không; 23 không được nhận | Không có lần đưa vào luật | Không tiêu thụ | 69 | 1 / kiện tại 240 |
| 5 | Không | `(0,0)` | 0 | 69 | 1 / kiện tại 240 |
| 6 | Không | `(0,0)` | 0 | 69 | 1 / kiện tại 240 |
| 7 | Không | `(0.5,0)` | 1 | 72 | 1 / kiện tại 240 |

Vùng chết cho `(0.59,0)` tạo mức `(0.59−0.18)/(1−0.18)=0.5`. Mỗi cập nhật 0,05 giây ở mức này tiến `0.5 × 120 × 0.05 = 3` đơn vị. Dòng 3 chỉ xếp được bốn trong sáu yêu cầu, bỏ hai vì đầy; chuyển động được áp dụng trước nên kiểm tra nhặt tại 69. Yêu cầu đầu đủ tầm kiện 80, tăng điểm lên 1; ba yêu cầu còn lại xét kiện mới ở 240 nên đều bị từ chối. Thông báo cuối của khung nói chưa trong tầm, không phủ nhận việc yêu cầu đầu đã được xác nhận. Việc phát thông báo tổng hợp cho nhiều yêu cầu là một cải tiến trình bày riêng, không phải lý do cấp thêm điểm.

Dòng 4 xóa nguồn giữ, bộ đếm, baseline và lịch sử tay cầm nhưng không hoàn tác điểm đã ghi. Nhặt trong lúc dừng bị bỏ do không đang nhận đầu vào, khác với hai yêu cầu vượt dung lượng ở dòng 3. Dòng 5 phải chờ trung tính nên nút đang giữ không tạo lần nhấn mới; dòng 6 trang bị, dòng 7 mới phát đúng một cạnh. Ở dòng 7 khoảng cách đến kiện tiếp theo là 168 nên điểm vẫn 1.

Bốn ca hồi quy có điều kiện đạt rõ: (a) hai pointer giữ phải, hủy một vẫn phải; (b) sáu kích hoạt trước một mẫu chỉ tạo bốn yêu cầu và hai lần bỏ do đầy, không được cấp điểm từ bộ đếm; (c) mất focus rồi có tín hiệu đến muộn không khôi phục nguồn giữ hoặc giữ lại yêu cầu; (d) sau reset, chuỗi nút `true,false,true` cho cạnh `false,false,true`, và chỉ luật đang chạy mới được đổi điểm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `KeyboardEvent.code` phù hợp để mô tả vị trí điều khiển nhưng không đủ để dựng văn bản người dùng đang gõ?
2. Hai ngón cùng giữ phải có khác một ngón giữ phải không? Hủy một ngón phải thay đổi những dữ kiện nào?
3. Vì sao không được mặc định phần tử 0 từ `getGamepads()` luôn là tay cầm chuẩn sẵn sàng dùng?
4. Vì sao một hành động đã nhặt thành công không bị hoàn tác khi pointer phát `pointercancel` ở thời điểm sau?
5. Tại sao công thức đổi tọa độ của mẫu không nhân thêm `devicePixelRatio`, và vì sao công thức ấy chưa đủ cho canvas xoay bằng CSS?
6. Vì sao có bốn yêu cầu Nhặt trong cùng khung vẫn có thể chỉ tăng một điểm, và việc giữ tay cầm khi tiếp tục không được tự tạo yêu cầu thứ năm?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. `code` gọi tên vị trí phím vật lý, không bảo đảm cùng ký tự với mọi bố cục hoặc phương thức nhập. Đường điều khiển có thể dùng vị trí đó; đường nhập văn bản phải theo cơ chế văn bản/soạn thảo phù hợp, không nối các mã WASD thành chữ.
2. Trong chính sách mẫu, cả hai đều cho một hướng phải và cùng tốc độ. Tuy nhiên phải lưu hai quyền giữ riêng; hủy một chỉ xóa `pointerId` ấy, để quyền còn lại tiếp tục hiệu lực. Chỉ khi không còn nguồn phải nào, thành phần phải mới biến mất.
3. Danh sách có thể có chỗ trống, thiết bị đã ngắt, mapping khác hoặc dữ liệu chưa được trang cho thấy. Cần kiểm tra kết nối, mapping và trục/nút, lấy lại trong nhịp đọc; mẫu còn phải thấy trạng thái trung tính trước khi dùng cạnh mới. Sự kiện cắm thiết bị không thay thế bước lấy mẫu.
4. `pointercancel` kết thúc quyền giữ của một luồng đầu vào, không phải giao dịch bù của luật. Điểm đã được mô phỏng xác nhận thuộc trạng thái ván; chỉ tín hiệu giữ/yêu cầu chưa tiêu thụ trong phạm vi cần dọn mới bị vô hiệu hóa. Phải tách “hủy tương tác đang chờ” khỏi “đảo kết quả đã chốt”.
5. `clientX/clientY` và hình chữ nhật hiển thị cùng dùng đơn vị CSS; tỷ số của chúng được đổi thẳng sang bảng logic 480 × 280. Nhân DPR lần nữa làm sai không gian. Một hình chữ nhật bao sau xoay không cung cấp phép nghịch đảo đầy đủ; cần xét transform và vùng vẽ thực thay vì giữ nguyên công thức chia theo hai cạnh.
6. Bộ đếm là ý định, không phải số phần thưởng. Sau mỗi lần nhận, yêu cầu tiếp theo phải kiểm tra vị trí với kiện hiện tại mới, nên có thể bị từ chối. Khi tiếp tục, lịch sử bị reset và nút đang giữ phải qua một mẫu trung tính rồi mới nhận cạnh; việc giữ không thể tự thêm một lần nhấn mới.

</details>

## Checklist nghiệm thu đọc đầu vào

- [ ] Tách được dữ kiện cạnh nhấn, mức giữ và giá trị trục trong dấu vết thử.
- [ ] `keydown` lặp không làm tốc độ thay đổi hoặc tự thêm yêu cầu Nhặt.
- [ ] Hủy/thả một pointer chỉ kết thúc quyền giữ tương ứng, không xóa ngón khác.
- [ ] Hai nguồn số cùng hướng không tăng tốc gấp đôi; chéo và hướng đối nhau đúng chính sách.
- [ ] Đổi tọa độ qua đúng vùng canvas CSS; kích thước không hợp lệ trả `null`.
- [ ] Tay cầm thiếu/chưa chuẩn/API bị chặn không làm mất bàn phím hoặc nút màn hình.
- [ ] Tay cầm sau nối/tiếp tục phải qua trung tính rồi mới dùng cạnh nút mới.
- [ ] Hàng chờ giới hạn bốn yêu cầu và được lấy ra/xóa đúng một lần trước mô phỏng.
- [ ] Mất focus/ẩn trang xóa nguồn, yêu cầu và baseline; tiếp tục không bù thời gian đã vắng.
- [ ] Điểm chỉ thay đổi do mô phỏng xác nhận đúng tầm; ván đã thắng bỏ qua yêu cầu muộn.
- [ ] Ghi riêng bằng chứng kiểm thử giả lập với kết quả thật trên chuột, cảm ứng và tay cầm đích.

## Ghi nhớ trước khi ghép vào một game lớn hơn

Thiết bị cho biết tín hiệu; bộ đọc quyết định tín hiệu nào còn hiệu lực; lớp hợp nhất tạo ảnh chụp; luật mới quyết định hệ quả. Để gỡ lỗi, phải quan sát được các ranh giới này mà không dùng chúng làm lý do ghi dữ liệu định danh phần cứng không cần thiết.

Sau khi bản đọc đúng trên các thiết bị đích, mới mở rộng ánh xạ hành động, cấu hình người chơi, đổi phím, deadzone theo thiết bị hay cơ chế dự đoán mạng. Không thêm tất cả vào phòng thử đầu tiên. Một kết quả tốt ở bước này là giải thích được từng lệnh đã đến từ đâu, vì sao chỉ được nhận một lần và điều gì xảy ra khi nguồn đó không còn tồn tại.

## Tài liệu tham khảo

- [MDN — KeyboardEvent.code](https://developer.mozilla.org/en-US/docs/Web/API/KeyboardEvent/code): tra sự khác nhau giữa vị trí phím và ký tự, cùng giới hạn hỗ trợ trước khi chọn cấu hình bàn phím.
- [MDN — Pointer events](https://developer.mozilla.org/en-US/docs/Web/API/Pointer_events): tra luồng pointer, loại thiết bị và các trạng thái kết thúc/hủy khi dùng chung chuột, bút và cảm ứng.
- [W3C — Pointer Events Level 3](https://www.w3.org/TR/pointerevents3/): đặc tả chính thống cho pointer capture, hủy và quan hệ với hành vi cảm ứng mặc định.
- [MDN — Navigator.getGamepads()](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/getGamepads): tra danh sách có chỗ trống và trường hợp tính năng bị chính sách trang chặn.
- [MDN — Gamepad.mapping](https://developer.mozilla.org/en-US/docs/Web/API/Gamepad/mapping): tra nghĩa của layout `standard`, không tự áp bố cục này cho thiết bị chưa ánh xạ.
- [W3C — Gamepad](https://w3c.github.io/gamepad/): đối chiếu hợp đồng nút/trục, trạng thái kết nối và bố cục chuẩn; kiểm tra phiên bản đặc tả/khả năng triển khai khi tích hợp.
- [MDN — Using the Gamepad API](https://developer.mozilla.org/en-US/docs/Web/API/Gamepad_API/Using_the_Gamepad_API): tra cách trang thấy thiết bị, cập nhật trạng thái và giới hạn thực tế của môi trường trình duyệt.
