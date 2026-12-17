# Phân biệt tốc độ khung hình và tần suất mô phỏng

> **Trọng tâm bài học:** phân biệt nhịp tạo hoặc trình bày hình ảnh với nhịp hệ thống luật tiến giữa các trạng thái. **Nguyên tắc cốt lõi:** đặt tên đúng đồng hồ, đơn vị và lớp chịu trách nhiệm trước khi dùng một con số như “60” để điều khiển chuyển động, đo hiệu năng hay kết luận về độ mượt.

## Mục tiêu học tập

- Phân biệt khung hình được dựng, hình được trình bày, chu kỳ làm tươi màn hình và bước mô phỏng.
- Quy đổi FPS, Hz và thời lượng theo đúng khoảng đo; không suy tần suất thực thi từ cấu hình mục tiêu.
- Giải thích vì sao giữa hai lần dựng hình có thể có không bước, một bước hoặc nhiều bước mô phỏng.
- Theo dõi riêng thời gian thực, thời gian mô phỏng và thời gian còn nợ khi xuất hiện một khoảng gián đoạn.
- Kiểm chứng cùng chuỗi lệnh theo tick trên nhiều lịch dựng hình mà không dùng số khung hình làm đơn vị luật chơi.

Bài học dùng vật đánh dấu di chuyển trên một trục để tách rõ các nhịp. Nó không mô phỏng toàn bộ GPU, màn hình hoặc độ trễ thiết bị thật. Từ một mô hình đúng về thời gian, ta mới có cơ sở lựa chọn vòng cập nhật, điều khiển, vật lý và cách trình bày trong nguyên mẫu game 2D hay 3D.

## 1. Một con số “60” có thể mô tả nhiều hợp đồng

Game không có duy nhất một đồng hồ hoặc một loại lần cập nhật. Cần hỏi rõ **đếm sự kiện nào, trong khoảng thời gian nào, tại đâu trong đường đi của dữ liệu**.

| Đại lượng | Sự kiện được đếm | Đơn vị thường dùng | Không tự chứng minh điều gì? |
| --- | --- | --- | --- |
| Nhịp callback dựng hình | Callback phục vụ chuẩn bị hình được gọi | Lần/giây | GPU đã hoàn tất hoặc người chơi đã thấy hình |
| Tốc độ dựng khung hình | Khung hình được tạo hoặc hoàn tất ở điểm đo đã chọn | FPS | Mọi khung đều được trình bày trên màn hình |
| Nhịp trình bày | Hình mới được hệ thống hiển thị đưa ra theo điểm đo xác định | Hình/giây | Hình chứa trạng thái mô phỏng mới hơn |
| Tần số làm tươi màn hình | Chu kỳ làm tươi của thiết bị | Hz | Ứng dụng cung cấp hình mới cho mọi chu kỳ |
| Tần suất mô phỏng | Bước cập nhật trạng thái theo hợp đồng luật/vật lý | Tick/giây hoặc Hz | Thời gian thực giữa hai lần thực thi luôn bằng bước cấu hình |
| Tần suất gửi dữ liệu mạng | Lần gửi hoặc lấy mẫu ở một kênh | Lần/giây | Đồng nhất với tick máy chủ, tick máy khách hay FPS |

Trong báo cáo nguyên mẫu, “FPS” phải có mô tả điểm đo. Bộ đếm ở đầu vòng lặp, công cụ GPU và số liệu trình bày có thể không đếm cùng sự kiện. Không cần đổi thuật ngữ của mọi công cụ; cần lưu định nghĩa của con số dùng để so sánh.

**Ví dụ giả định:** mô phỏng cấu hình 50 tick/giây, ứng dụng yêu cầu dựng khoảng 120 khung/giây, màn hình hoạt động ở 60 Hz. Đây là ba thông tin khác nhau. Một số lần dựng có thể dùng cùng cặp trạng thái mô phỏng; một số hình không trở thành hình mới mà người chơi quan sát. Không thể kết luận nhân vật phải có 120 lần chuyển trạng thái luật trong mỗi giây.

### Tick không đồng nghĩa với một luồng riêng

Tách tần suất là tách **hợp đồng thời gian**, không mặc định tạo nhiều luồng CPU. Một luồng chính có thể thu thập đầu vào, thực thi không hoặc nhiều bước mô phỏng, chuẩn bị một hình rồi trả quyền điều khiển cho engine hoặc nền tảng.

Nếu engine chạy một phần vật lý trên luồng khác, việc trao đổi dữ liệu cần cơ chế phù hợp. Tuy nhiên, không được suy điều đó chỉ từ tên “fixed update”. Một coroutine hoặc tác vụ bất đồng bộ cũng không tự làm mô phỏng chạy ở tần suất khác.

Game còn có các nhịp khác: tìm đường có thể cập nhật ít thường xuyên hơn chuyển động; giao diện có thể hoạt động khi phiên bị pause; âm thanh có cơ chế bộ đệm riêng. Bài chỉ tách hai nhịp cơ bản nhất, không ép tất cả vào một bộ đếm FPS. Không dùng nhịp dựng hình làm đồng hồ cho âm thanh hoặc thời hạn mạng khi chúng có hợp đồng riêng.

## 2. Tần suất, thời lượng và chi phí không phải cùng một số

Nếu các khoảng đều nhau:

- Thời lượng một khung: \(T_f = 1 / f_r\).
- Bước mô phỏng: \(h = 1 / f_s\).
- Quy đổi sang mili giây: \(T_{\text{ms}} = 1000 / f_{\text{Hz}}\).

| Nhịp | Thời lượng tương ứng khi đều |
| --- | --- |
| 30 lần/giây | Khoảng 33,33 ms |
| 50 lần/giây | 20 ms |
| 60 lần/giây | Khoảng 16,67 ms |
| 120 lần/giây | Khoảng 8,33 ms |
| 144 lần/giây | Khoảng 6,94 ms |

Đây là phép đổi đơn vị, không phải bằng chứng hệ thống đã duy trì được nhịp đó. Cấu hình 60 FPS không bảo đảm mọi khoảng khung là 16,67 ms. Cấu hình mô phỏng 50 Hz không bảo đảm CPU được gọi đúng mỗi 20 ms thời gian thực.

### Bước mô phỏng khác thời gian CPU dùng để tính bước ấy

Giả sử một tick đại diện **20 ms thời gian trong game**, nhưng CPU mất **2 ms** để thực hiện:

- 20 ms được đưa vào phương trình chuyển trạng thái.
- 2 ms là chi phí xử lý quan sát được ở một lần đo.
- 50 tick mỗi giây, mỗi tick trung bình 2 ms, tương ứng khoảng 100 ms công việc CPU cho riêng phần đó trong một giây, theo giả định các chi phí này cộng được trên cùng đường thực thi.

Không được vì máy mạnh tính xong trong 2 ms mà cho luật chỉ tiến 2 ms. Cũng không được vì tick đại diện 20 ms mà suy nó chiếm đúng 20 ms CPU.

Nếu một bước 20 ms thường tốn 25 ms CPU trên đường xử lý cần hoàn tất trước bước kế tiếp, hệ thống không thể duy trì tốc độ thực mà không đổi chi phí hoặc chính sách. Bộ đếm “target 50 Hz” không sửa được thiếu hụt ấy. Ngân sách dựng hình, đầu vào và công việc khác còn phải đo riêng.

### FPS trung bình có thể che một khung gián đoạn

Hai khoảng khung giả định là 10 ms và 30 ms:

- Tổng thời gian là 40 ms.
- Hai khoảng trong 0,04 giây tương ứng \(2 / 0,04 = 50\) lần/giây.
- Trung bình hai nghịch đảo 100 và 33,33 không phải cách tính tốc độ chung của cửa sổ.

Trung bình 50 vẫn không nói rõ khoảng dài 30 ms nằm ở đâu. Với điều khiển và chuyển động, thứ tự và phân bố thời lượng có thể quan trọng hơn một con số trung bình. Khi thử nguyên mẫu, lưu khoảng đo, số lần cập nhật và dãy thời lượng hoặc thống kê phù hợp.

Không đọc percentile từ vài khung rồi xem đó là đại diện toàn phiên. Ví dụ ngắn của bài chỉ dùng để tính chính xác các lịch đã đặt, không ước lượng chất lượng hiệu năng của một game thật.

## 3. Hai nhịp không cần trùng từng lần thực thi

Giả sử mô phỏng dùng \(h = 20\) ms, callback hình theo lịch 120 lần/giây. Trong một giây bình thường, mô phỏng có thể thực hiện 50 bước, còn lớp trình bày có 120 khoảng cơ hội cập nhật.

| Thời điểm callback xấp xỉ | Số tick đã thực hiện trong vòng tích lũy đơn giản | Thời gian mô phỏng hoàn tất |
| --- | --- | --- |
| 0 ms | 0 | 0 ms |
| 8,33 ms | 0 | 0 ms |
| 16,67 ms | 0 | 0 ms |
| 25 ms | 1 | 20 ms |
| 33,33 ms | 1 | 20 ms |
| 41,67 ms | 2 | 40 ms |
| 50 ms | 2 | 40 ms |

Tick đại diện khoảng 0–20 ms được tính ở callback đầu tiên có đủ thời gian tích lũy, ở đây khoảng 25 ms. **Thời điểm CPU thực thi** và **mốc logic của trạng thái** không nhất thiết trùng.

Ở lịch dựng hình thấp hơn hoặc sau một khoảng khựng, một callback có thể xử lý nhiều tick. Nếu mỗi khoảng hình là 40 ms và mô phỏng cần bước 20 ms, một callback có thể thực hiện hai bước trước khi dựng một hình. Hai tick không bắt buộc xuất hai hình trung gian.

```mermaid
flowchart TD
    A["Timestamp thời gian thực"] --> B["Tính thời gian từ callback trước"]
    B --> C["Cộng vào bộ tích lũy"]
    C --> D{"Đủ một bước mô phỏng?"}
    D -- "Có và còn ngân sách" --> E["Đọc lệnh của tick"]
    E --> F["Tiến luật đúng một bước h"]
    F --> G["Giảm thời gian tích lũy"]
    G --> D
    D -- "Chưa đủ hoặc hết ngân sách" --> H["Tạo dữ liệu trình bày từ snapshot"]
    H --> I["Dựng một hình và ghi số liệu"]
    I --> A
```

Sơ đồ không đòi ứng dụng tự cài vòng lặp khi engine đã cung cấp nó. Nó giúp đọc dấu vết: một callback hình bao quanh một số bước mô phỏng, thay vì đồng nhất hai bộ đếm.

### Ghi đơn vị vào biến và hợp đồng

Trong mã minh họa, hậu tố `Us` là microsecond; `Ms` là millisecond. Chuyển động dùng giây khi nhân với tốc độ đơn vị/giây. Cách ghi này tránh ba lỗi:

- Dùng timestamp mili giây như số giây.
- Dùng số tick như thời gian thực đã trôi.
- Dùng thời gian CPU tính toán thay cho thời gian luật cần tiến.

Không trộn đồng hồ đơn điệu dùng đo khoảng thời gian với giờ lịch dùng hiển thị ngày tháng. Thay đổi giờ hệ thống không nên làm nhân vật đi ngược.

## 4. Trạng thái mô phỏng và trạng thái nhìn thấy

Nếu mỗi lần dựng hình chỉ vẽ vị trí mô phỏng mới nhất, nhiều hình liên tiếp có thể cho cùng vị trí. Tick mới đến thì vị trí nhảy sang mốc kế tiếp. Điều này dễ thấy khi mô phỏng thấp, vật di chuyển nhanh hoặc camera bám sát vật.

Một cách trình bày giữ hai trạng thái xác nhận:

- `previous`: trước bước mô phỏng mới nhất.
- `current`: sau bước mô phỏng mới nhất.
- `alpha`: thời gian lẻ còn lại chia cho độ dài một bước.

Với vị trí một chiều:

\[
x_{\text{view}} = x_{\text{previous}}
+ (x_{\text{current}} - x_{\text{previous}})\alpha.
\]

Đây là **nội suy cho trình bày**, không phải thêm bước luật. Không ghi `x_view` ngược vào vị trí mô phỏng rồi dùng nó xét nhặt vật phẩm hoặc tính điểm.

Ví dụ tại 300 ms trong chương trình bên dưới:

- Tick đã tiến tới 300 ms, vị trí luật là 1,20 đơn vị.
- Bộ tích lũy không còn phần lẻ nên `alpha = 0`.
- Nội suy giữa trạng thái 280 và 300 ms cho vị trí nhìn thấy là 1,12.

Cách dùng cặp trước–hiện tại này chủ ý trình bày trễ khoảng một bước so với đường thời gian thực lý tưởng khi mô phỏng theo kịp. Nó có thể tạo chuỗi hình dễ đọc hơn, nhưng không xóa trễ đầu vào, hàng chờ GPU hoặc thời gian quét màn hình. Không gán “độ trễ toàn hệ thống” bằng đúng `h`; đây chỉ là một thành phần của một cách trình bày cụ thể.

### Khi còn nợ nhiều tick

Nếu giới hạn công việc làm bộ tích lũy vẫn chứa hơn một bước, phép chia có thể cho giá trị lớn hơn hoặc bằng 1. Dùng nó như nội suy giữa hai trạng thái sẽ đẩy vị trí ra ngoài khoảng, chưa có luật xác nhận phần ấy.

Mẫu của bài chọn:

- Đã xử lý hết tick đến hạn: nội suy với `0 <= alpha < 1`.
- Còn nợ ít nhất một tick: đánh dấu còn nợ, trình bày trạng thái xác nhận hiện tại.
- Bù nợ hoặc bỏ thời gian là chính sách tách biệt, phải ghi vào số liệu.

Nội suy cũng cần xử lý riêng khi dịch chuyển tức thời, đổi scene hoặc khởi động lại. Trộn vị trí phiên trước với vị trí đầu phiên mới có thể làm vật lướt qua quãng không tồn tại trong luật. Cần chốt lại cặp trạng thái trình bày thay vì giữ lịch sử sai ngữ cảnh.

## 5. Khi nhịp dựng thay đổi, luật cần giữ điều gì?

Điều cần bảo vệ không phải “mọi thứ hoàn toàn giống nhau trên mọi máy”. Với nguyên mẫu nhỏ, hãy viết mệnh đề kiểm tra được:

> Với cùng trạng thái đầu, cùng chuỗi lệnh gắn vào cùng số tick và cùng số bước mô phỏng hoàn tất, thay lịch dựng hình không được tự thay kết quả của lõi luật.

Mệnh đề có ba giới hạn:

1. **Lệnh phải cùng mốc mô phỏng.** Người thật bấm phím với lịch hiển thị khác nhau có thể tạo đầu vào hoặc mốc lấy mẫu khác nhau. Đó là bài toán đầu vào/độ trễ, không phải phản ví dụ cho phép thử giữ lệnh cố định.
2. **Số bước hoàn tất phải tương đương.** Nếu một chính sách bỏ 160 ms thời gian thực còn chính sách kia giữ, hai mô phỏng có thể chưa đi cùng đoạn tại cùng giờ thực.
3. **Phụ thuộc của lõi phải được kiểm soát.** Bước cố định không tự bảo đảm tái lập giữa mọi nền tảng. Thứ tự xử lý, số thực, ngẫu nhiên và dữ liệu bên ngoài vẫn có thể ảnh hưởng.

### Lỗi quãng đường mỗi khung

Lệnh `x += 4 / 60` trong mỗi callback giả định có đúng 60 callback mỗi giây. Nếu thực tế 120, vật đi 8 đơn vị thay vì 4. Đây không phải “máy mạnh phản hồi tốt hơn”, mà là luật di chuyển gắn vào nhịp trình bày.

Nhân với thời gian phù hợp hoặc tiến theo bước mô phỏng xác định giải quyết loại phụ thuộc này. Nhưng chỉ thêm `deltaTime` không sửa mọi vấn đề: bước quá dài có thể bỏ qua sự kiện hoặc làm tích phân/vật lý thay đổi. Phân biệt FPS với tick giúp đặt đúng câu hỏi trước khi chọn giải pháp.

### Cấu hình mô phỏng là một quyết định riêng

Máy nhanh đạt 144 FPS không phải lý do tự chuyển vật lý từ 50 lên 144 Hz. Đổi tần suất mô phỏng là đổi độ phân giải thời gian, chi phí và đôi khi hành vi thuật toán. Cần mục tiêu, phép thử và ngân sách.

Ngược lại, mô phỏng 50 Hz không bắt cả giao diện, camera và hiệu ứng chỉ cập nhật hình 50 lần/giây. Lớp trình bày có thể dùng nhịp riêng nếu giữ thẩm quyền và hợp đồng dữ liệu.

## 6. Ví dụ hoàn chỉnh: phòng đo hai nhịp của “Xe thư một chiều”

### Hợp đồng thí nghiệm

Ta tạo chương trình dòng lệnh, không cần engine hoặc tài nguyên hình ảnh:

- Một giây thực giả lập, từ 0 tới 1.000.000 microsecond.
- Mô phỏng 50 Hz, tức 20.000 microsecond mỗi bước.
- Vật có tốc độ 4 đơn vị/giây, bắt đầu ở vị trí 0.
- Từ tick 0, đi phải; từ tick 30, đi trái; từ tick 45, đứng yên.
- Lệnh áp trước bước của tick ấy. Tick 0 đại diện khoảng mô phỏng 0–20 ms.
- Cùng lịch lệnh dùng trong mọi ca, không đọc bàn phím thật.
- Mỗi callback tạo một bản ghi trình bày; không đo CPU/GPU hoặc màn hình thật.

Hoàn tất 50 bước nghĩa là 30 bước phải, 15 bước trái và 5 bước đứng yên. Vị trí cuối theo luật: \(30 \times 0,08 - 15 \times 0,08 = 1,20\).

Ta so năm ca:

1. Callback đều 60 lần/giây.
2. Callback đều 120 lần/giây.
3. Lịch 60 lần/giây nhưng không có callback giữa 300 và 550 ms, cho phép xử lý hết tick đến hạn.
4. Cùng gián đoạn, tối đa bốn tick/callback và **giữ nợ**.
5. Cùng giới hạn, nhưng **bỏ thời gian còn nợ nguyên tick** sau khi chạm giới hạn.

Ca thứ năm là chính sách học tập để quan sát hậu quả, không phải khuyến nghị cho mọi game. Không được tự áp nó vào một phiên đồng bộ mạng. Nó không nhảy chỉ số lệnh lên tương lai; nó loại một phần thời gian thực khỏi đồng hồ mô phỏng của ví dụ.

### Mã tự chứa

Lưu nguyên khối thành `two-rates.cjs` và chạy bằng một bản Node.js còn được hỗ trợ:

```sh
node two-rates.cjs
```

Lịch thí nghiệm dùng số nguyên microsecond để không phụ thuộc sai số tích lũy của bộ đếm thời gian. Vị trí vẫn dùng số thực với dung sai riêng. Đây không phải yêu cầu mọi game đều dùng microsecond nguyên.

```javascript
"use strict";
const assert = require("node:assert/strict");

const SECOND_US = 1_000_000;
const STEP_US = 20_000;
const SPEED = 4;
const SCRIPT = Object.freeze([
  Object.freeze({ tick: 0, axis: 1 }),
  Object.freeze({ tick: 30, axis: -1 }),
  Object.freeze({ tick: 45, axis: 0 })
]);

function close(actual, expected, label) {
  assert.ok(Math.abs(actual - expected) < 1e-10,
    label + ": " + actual + " != " + expected);
}

function regularFrames(hz) {
  if (!Number.isSafeInteger(hz) || hz < 1 || hz > 1000) {
    throw new RangeError("hz phai la so nguyen trong 1..1000");
  }
  return Array.from({ length: hz + 1 },
    (_, index) => Math.round(index * SECOND_US / hz));
}

function withHitch(frames) {
  // Khong co callback giua 300 ms va 550 ms.
  return frames.filter(time => time <= 300_000 || time >= 550_000);
}

function validateFrames(frames) {
  if (!Array.isArray(frames) || frames.length < 2 ||
      frames[0] !== 0 || frames.at(-1) !== SECOND_US) {
    throw new TypeError("lich phai bat dau 0 va ket thuc 1.000.000 us");
  }
  frames.forEach((time, index) => {
    if (!Number.isSafeInteger(time) || time < 0 ||
        (index > 0 && time <= frames[index - 1])) {
      throw new RangeError("timestamp phai tang nghiem ngat");
    }
  });
}

function simulate(frames, { maxSteps = Infinity, policy = "keep" } = {}) {
  validateFrames(frames);
  if (!(maxSteps === Infinity ||
      (Number.isSafeInteger(maxSteps) && maxSteps > 0))) {
    throw new RangeError("maxSteps khong hop le");
  }
  if (policy !== "keep" && policy !== "drop") {
    throw new RangeError("policy chi nhan keep hoac drop");
  }

  let lastUs = 0;
  let accumulatorUs = 0;
  let droppedUs = 0;
  let ticks = 0;
  let nextCommand = 0;
  let axis = 0;
  let x = 0;
  let previousX = 0;
  let peakSteps = 0;
  let largestGapUs = 0;
  const rows = [];

  for (const nowUs of frames) {
    const elapsedUs = nowUs - lastUs;
    lastUs = nowUs;
    accumulatorUs += elapsedUs;
    largestGapUs = Math.max(largestGapUs, elapsedUs);
    let stepsThisFrame = 0;

    while (accumulatorUs >= STEP_US && stepsThisFrame < maxSteps) {
      // Command 0 ap dung cho khoang sim [0, 20 ms).
      if (nextCommand < SCRIPT.length &&
          SCRIPT[nextCommand].tick === ticks) {
        axis = SCRIPT[nextCommand].axis;
        nextCommand += 1;
      }
      previousX = x;
      x += axis * SPEED * STEP_US / SECOND_US;
      ticks += 1;
      accumulatorUs -= STEP_US;
      stepsThisFrame += 1;
    }

    if (policy === "drop" && accumulatorUs >= STEP_US) {
      const removedUs = accumulatorUs -
        accumulatorUs % STEP_US;
      droppedUs += removedUs;
      accumulatorUs -= removedUs;
    }

    const backlogTicks = Math.floor(accumulatorUs / STEP_US);
    const alpha = backlogTicks === 0
      ? accumulatorUs / STEP_US
      : null;
    // Neu con no nguyen tick, khong ngoai suy voi alpha > 1.
    const viewX = alpha === null
      ? x
      : previousX + (x - previousX) * alpha;
    peakSteps = Math.max(peakSteps, stepsThisFrame);
    rows.push({
      wallMs: nowUs / 1000,
      ticks,
      simMs: ticks * STEP_US / 1000,
      stepsThisFrame,
      backlogTicks,
      alpha,
      simX: x,
      viewX
    });
  }

  // Bao toan thoi gian cua mo hinh: wall = sim + no + bo.
  assert.equal(SECOND_US,
    ticks * STEP_US + accumulatorUs + droppedUs);

  return {
    intervals: frames.length - 1,
    ticks,
    simMs: ticks * STEP_US / 1000,
    pendingMs: accumulatorUs / 1000,
    droppedMs: droppedUs / 1000,
    peakSteps,
    maxGapMs: largestGapUs / 1000,
    finalX: x,
    rows
  };
}

function summary(name, result) {
  return {
    name,
    callbackIntervals: result.intervals,
    simTicks: result.ticks,
    simMs: result.simMs,
    pendingMs: result.pendingMs,
    droppedMs: result.droppedMs,
    peakSteps: result.peakSteps,
    maxGapMs: result.maxGapMs,
    finalX: Number(result.finalX.toFixed(6))
  };
}

const frames60 = regularFrames(60);
const hitch60 = withHitch(frames60);
const cases = [
  ["60 Hz callbacks", simulate(frames60)],
  ["120 Hz callbacks", simulate(regularFrames(120))],
  ["60 Hz + hitch, keep", simulate(hitch60)],
  ["hitch, cap 4, keep", simulate(hitch60,
    { maxSteps: 4, policy: "keep" })],
  ["hitch, cap 4, drop", simulate(hitch60,
    { maxSteps: 4, policy: "drop" })]
];

for (const [, result] of cases.slice(0, 4)) {
  assert.equal(result.ticks, 50);
  close(result.finalX, 1.2, "script cuoi");
}
assert.equal(cases[4][1].ticks, 42);
assert.equal(cases[4][1].droppedMs, 160);
close(cases[4][1].finalX, 1.44, "drop doi thoi gian sim");

const hitchRow = cases[2][1].rows.find(row => row.wallMs === 550);
const cappedRow = cases[3][1].rows.find(row => row.wallMs === 550);
assert.equal(hitchRow.stepsThisFrame, 12);
assert.equal(cappedRow.stepsThisFrame, 4);
assert.equal(cappedRow.backlogTicks, 8);
assert.equal(cappedRow.alpha, null);
assert.ok(cases[1][1].rows.some(row => row.stepsThisFrame === 0));
assert.ok(cases[0][1].rows.every(row =>
  row.alpha >= 0 && row.alpha < 1));

const sample = cases[0][1].rows.find(row => row.wallMs === 300);
assert.equal(sample.ticks, 15);
close(sample.simX, 1.2, "sim tai 300 ms");
close(sample.viewX, 1.12, "view tai 300 ms");

// Thi nghiem rieng: giu huong phai, cong 4/60 moi callback.
const bad60 = (frames60.length - 1) * SPEED / 60;
const bad120 = (regularFrames(120).length - 1) * SPEED / 60;
close(bad60, 4, "bad 60");
close(bad120, 8, "bad 120");

assert.throws(() => simulate([0, 0, SECOND_US]));
assert.throws(() => simulate(frames60, { maxSteps: 0 }));
assert.throws(() => simulate(frames60, { policy: "guess" }));

console.table(cases.map(([name, result]) => summary(name, result)));
console.log("Tai 550 ms:",
  { unlimited: hitchRow, capKeep: cappedRow });
console.log("Sai khi cong quang duong moi callback:",
  { bad60, bad120 });
console.log("PASS: lich ve va tick mo phong la hai hop dong khac nhau.");

```

### Kết quả cần đối chiếu

Tên cột có ý nghĩa cụ thể:

- `callbackIntervals` đếm số khoảng giữa các timestamp. Lịch 60 có 61 timestamp kể cả mốc đầu 0, nhưng chỉ 60 khoảng trong một giây.
- `simTicks` là số lần bước luật thực sự hoàn tất.
- `simMs` là thời gian logic đã tiến, không phải thời gian CPU chạy.
- `pendingMs` là thời gian còn trong bộ tích lũy tại cuối phép thử.
- `droppedMs` là thời gian bị chính sách loại bỏ.
- `peakSteps` là số tick lớn nhất xử lý trong một callback.
- `maxGapMs` là khoảng callback lớn nhất của lịch giả lập, không phải thời gian GPU.
- `finalX` là vị trí xác nhận cuối, không phải giá trị nội suy được dùng để vẽ.

| Ca | Khoảng callback | Tick hoàn tất | Thời gian sim | Thời gian bỏ | Nhiều tick nhất/callback | Vị trí cuối |
| --- | --- | --- | --- | --- | --- | --- |
| Lịch 60 | 60 | 50 | 1.000 ms | 0 ms | 1 | 1,20 |
| Lịch 120 | 120 | 50 | 1.000 ms | 0 ms | 1 | 1,20 |
| Lịch 60 bị khựng, giữ toàn bộ | 46 | 50 | 1.000 ms | 0 ms | 12 | 1,20 |
| Khựng, chặn 4, giữ nợ | 46 | 50 | 1.000 ms | 0 ms | 4 | 1,20 |
| Khựng, chặn 4, bỏ nợ nguyên tick | 46 | 42 | 840 ms | 160 ms | 4 | 1,44 |

`pendingMs` cuối cùng bằng 0 trong năm ca cụ thể này. Điều đó không có nghĩa ca “giữ nợ” không từng bị chậm. Tại 550 ms:

| Chính sách | Tick hoàn tất lũy kế | Tick trong callback này | Thời gian sim | Nợ nguyên tick | Alpha |
| --- | --- | --- | --- | --- | --- |
| Không chặn số bước | 27 | 12 | 540 ms | 0 | 0,5 |
| Chặn 4, giữ nợ | 19 | 4 | 380 ms | 8 | Không dùng |

Ca chặn 4 còn 170 ms tích lũy: tám bước đủ 20 ms và 10 ms lẻ. Các callback tiếp theo của lịch này cho phép nó bắt kịp ở 600 ms. Nếu các callback sau vẫn quá chậm hoặc chi phí tính mỗi bước tăng, không có bảo đảm bắt kịp như vậy.

**Vì sao bỏ thời gian lại cho vị trí 1,44, lớn hơn 1,20?** Tại 840 ms thời gian mô phỏng mới hoàn tất 42 bước: 30 bước đi phải và 12 bước đi trái. Nó chưa tới lệnh dừng ở tick 45. So vị trí lớn hơn rồi kết luận “chạy nhanh hơn” sẽ sai: quỹ đạo đang quay về, và hai trạng thái thuộc hai mốc mô phỏng khác nhau.

### Năm lựa chọn thiết kế cần nhìn thấy

1. **Giữ đầu vào ở cùng tick để tách biến đang thử.** Thử này chỉ đổi lịch callback. Nó không khẳng định đầu vào bàn phím thực sẽ được lấy mẫu giống nhau ở mọi tốc độ dựng.
2. **Đếm sự kiện, không chỉ lưu giá trị mục tiêu.** Chương trình xuất cả số khoảng callback và tick hoàn tất, nên phát hiện được trường hợp hình thường xuyên hơn nhưng mô phỏng không tăng.
3. **Có sổ đối soát thời gian.** Bất biến `wall = sim + pending + dropped` giúp phân biệt còn nợ với đã bỏ. Trong mô hình này không có pause hoặc thời gian trước mốc 0; nếu thêm chúng phải bổ sung đúng hạng mục.
4. **Nội suy không thay thẩm quyền.** Biến `viewX` được tính để quan sát; bước tiếp theo chỉ bắt đầu từ `x`. Không có điểm thưởng hay va chạm được quyết định từ vị trí trình bày.
5. **Chặn công việc phải công khai hậu quả.** Chặn bốn bước hạn chế khối công việc trong callback, nhưng không làm số thời gian thiếu biến mất. Hai chính sách keep/drop được ghi riêng để tránh che một sự thay đổi luật thời gian.

### Những ca biên của phòng đo

- **Timestamp lặp hoặc đi ngược:** bị từ chối thay vì cho một bước có thời gian âm. Trong ứng dụng thực, cần tìm đúng nguồn timestamp và không trộn time origin.
- **Không đủ một tick:** vẫn có thể tạo bản ghi hình; không ép thêm một bước để “cho đủ”.
- **Khoảng callback dài:** được quan sát qua `maxGapMs` và số bước xử lý; không lặng lẽ đổi `h` thành 250 ms.
- **Giới hạn bằng 0 hoặc tên chính sách sai:** bị từ chối. Cấu hình không hợp lệ không được tự hiểu thành pause hoặc bỏ toàn bộ thời gian.
- **Đầu vào đổi ở tick 30:** áp đúng trước bước số 30, dù bước đó được thực thi trong callback có bao nhiêu tick. Đổi quy ước “trước/sau” mà không đổi đặc tả có thể lệch một bước.
- **Khởi động phép thử khác:** mọi trạng thái, con trỏ lệnh và bộ tích lũy được tạo lại trong hàm; ca sau không thừa hưởng vị trí của ca trước.

Mã cũng cố tình từ chối một lịch không kết thúc đúng một giây. Đây là ràng buộc của phòng đo để bảng kết quả có cùng mẫu số, không phải yêu cầu của mọi vòng lặp game. Muốn khảo sát thời lượng khác phải sửa hợp đồng này cùng các kiểm tra tương ứng, không bỏ assertion chỉ để một ca chạy qua.

## 7. Đưa cách phân biệt hai nhịp vào một nguyên mẫu thật

### Đo ở nhiều ranh giới, ghi đúng nhãn

Một bản ghi tối thiểu cho vòng callback nên nối được:

| Trường | Câu hỏi mà nó trả lời |
| --- | --- |
| Mã phiên và bản dựng | Có đang so cùng nội dung và cùng cấu hình không? |
| Chỉ số callback, timestamp | Khoảng thực giữa hai lần phục vụ hình là bao nhiêu? |
| Tick đầu/cuối callback | Callback chứa những bước mô phỏng nào? |
| Bước cấu hình và số tick hoàn tất | Mô phỏng được yêu cầu tiến theo nhịp nào, thực tế làm được bao nhiêu? |
| Thời gian đang nợ/đã bỏ | Có theo kịp đồng hồ tham chiếu không? |
| Chi phí CPU của phần mô phỏng | Ngân sách xử lý có đủ hay không? |
| Chi phí dựng ở điểm đo đã chọn | Phần trình bày có đang là nút thắt không? |
| Mốc lệnh và snapshot | Kết quả khác do lịch lấy mẫu hay do luật chạy khác? |

Các cột thời gian CPU phải được đo bằng công cụ tương ứng. Không dùng `simMs` của phòng đo giả lập để điền vào cột CPU. Việc tạo log cũng có chi phí; cần giữ cách đo nhất quán, tránh in lượng lớn thông tin mỗi tick rồi kết luận bản game vốn bị chậm.

Khi so hai cấu hình, giữ cùng nội dung cảnh, thiết bị, chế độ nguồn, bản dựng và lộ trình thao tác. Lưu mức giới hạn khung, VSync, bước mô phỏng và chính sách xử lý khựng. Không trộn dữ liệu từ editor với bản phân phối rồi gán toàn bộ khác biệt cho engine hoặc tần suất mô phỏng.

### FPS cao chưa chắc input-to-display thấp

Đường từ phím đến hình có thể đi qua lấy mẫu đầu vào, chờ tick, luật, chuẩn bị hình, hàng chờ kết xuất và màn hình. Tăng nhịp dựng có thể thay một số phần nhưng không bảo đảm rút ngắn mọi phần. Hệ thống có thể tạo nhiều hình từ trạng thái cũ hoặc xếp hàng quá nhiều.

Vì vậy:

- Muốn biết luật có tiến sai tốc độ: so timestamp, tick và dấu vết trạng thái.
- Muốn biết có khựng: xem phân bố thời lượng khung và điều kiện xuất hiện.
- Muốn biết thao tác tới hình trễ bao nhiêu: cần phép đo đầu-cuối thích hợp, không thay bằng FPS trung bình.
- Muốn biết CPU/GPU đang nghẽn ở đâu: dùng profiler với điểm đo rõ ràng, không suy từ phép chia `1000 / FPS`.

Không cộng tùy tiện mọi số CPU và GPU trên màn profiler thành thời lượng khung: các giai đoạn có thể chồng lấp hoặc chờ nhau. Phải đọc ý nghĩa của từng vùng đo và đường phụ thuộc trong công cụ.

### Pause và quay lại từ nền là một hợp đồng khác

Trong trình duyệt, `requestAnimationFrame` là yêu cầu callback trước lần repaint kế tiếp, không phải một bộ hẹn giờ vật lý 60 Hz. Nó cần được yêu cầu lại cho các lần sau và có thể ngừng phục vụ khi tab ở nền. Một khoảng timestamp dài khi quay lại không tự mang nghĩa “người chơi muốn game tiến toàn bộ quãng vắng mặt”.

Nguyên mẫu cần chốt một trong các hướng có chủ đích:

- Phiên dừng khi không hoạt động: làm mới mốc thời gian phục vụ vòng lặp theo chính sách pause/resume; không coi khoảng vắng mặt là nợ gameplay.
- Thế giới vẫn tiến theo một nguồn có thẩm quyền: tải/đối chiếu trạng thái đúng thay vì chạy mù hàng nghìn tick trên máy khách.
- Cho phép tiếp tục có giới hạn: ghi rõ phần thời gian nhận vào, phần chờ hoặc bỏ, cùng tác động tới luật.

Các hướng này không thể thay cho nhau chỉ bằng một lệnh clamp. Phòng đo của bài không triển khai pause; nó chỉ giúp nhìn rõ vì sao việc nhận hoặc loại thời gian là một quyết định riêng.

### Nhận biết cách tách trong engine

Nhiều engine có callback theo khung và callback theo bước vật lý. Khi dùng chúng:

- Đặt trạng thái thẩm quyền vào đường cập nhật đã chọn cho cơ chế ấy.
- Đừng đồng thời áp cùng chuyển động trong cả hai callback.
- Tách lấy mẫu một lần nhấn khỏi việc giữ phím; nếu một khung chứa nhiều tick, cùng cạnh nhấn không nên vô tình tiêu nhiều lượt.
- Đọc snapshot cho trình bày và xem engine có sẵn hỗ trợ nội suy không trước khi làm thêm một lớp nội suy trùng.
- Kiểm tra ý nghĩa thời gian đã scaled/unscaled, giới hạn bù thời gian và hành vi pause trong đúng phiên bản engine.

Tên hàm giống “Update” không có nghĩa giống nhau giữa mọi sản phẩm. Lưu phiên bản và đối chiếu tài liệu của công cụ đang dùng. Ví dụ trong bài là một mô hình độc lập để hiểu hợp đồng, không phải bản sao lịch nội bộ của Unity, Godot hoặc trình duyệt.

## Lỗi thường gặp và cách sửa

| Cách hiểu hoặc cách làm | Hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| “Màn hình 144 Hz nên luật chạy 144 bước/giây” | Tốc độ gameplay có thể đổi theo thiết bị hoặc thiết lập hình | Ghi riêng nhịp màn hình, callback, dựng hình và tick hoàn tất |
| Cộng một quãng cố định mỗi khung | Vật đi xa gấp đôi khi số khung tăng gấp đôi | Dùng thời gian theo hợp đồng hoặc bước mô phỏng cố định; đối chiếu cùng chuỗi lệnh |
| “Tick 20 ms nghĩa là CPU phải làm đủ 20 ms” | Nhầm thời gian ảo với chi phí; không nhận diện quá tải | Đo CPU riêng, giữ bước luật có đơn vị rõ |
| Chạy một tick cho mọi callback bất kể khoảng thời gian | Lịch khựng làm game chậm hoặc đổi mốc hành động | Đếm tick đến hạn hoặc dùng cơ chế engine đã thiết kế cho hợp đồng ấy |
| Bỏ thời gian nhưng vẫn báo “sim theo kịp” | Hai trạng thái khác mốc được so như cùng một thời điểm | Lưu thời gian sim, nợ và bỏ, cùng chính sách xử lý |
| Dùng nội suy để cập nhật dữ liệu luật | Kết quả phụ thuộc số lần dựng và sai nguồn thẩm quyền | Chỉ tạo dữ liệu trình bày; bước luật đọc trạng thái xác nhận |
| So vị trí cuối giống nhau rồi kết luận trải nghiệm giống nhau | Bỏ qua khựng giữa phiên, độ trễ và các quỹ đạo khác | So dấu vết theo tick lẫn thời gian khung, không chỉ một giá trị cuối |
| Thấy CPU còn nợ thì tăng tần suất mô phỏng | Thêm công việc có thể làm nợ tăng nhanh hơn | Đo chi phí, giảm tải hoặc đổi yêu cầu/chính sách qua phép thử có căn cứ |

Những cách sửa này không khẳng định mọi game đều phải dùng cùng một tần suất. Điều được giữ là khả năng giải thích và kiểm chứng quyết định thời gian.

## Bài thực hành

### Bài 1. Kiểm tra bảng báo cáo nhịp

Một nguyên mẫu chạy đúng 2 giây thời gian thực. Mô phỏng cấu hình 50 Hz, không pause, không bỏ thời gian và bắt đầu với bộ tích lũy rỗng. Hai lần thử nhận cùng lệnh theo tick và đều xử lý hết tick đến hạn ở cuối:

- Lần A có 60 khoảng callback đều.
- Lần B có 288 khoảng callback đều.
- Trong một mẫu đo riêng, chi phí CPU trung bình của mỗi tick là 2 ms.

Lập bảng gồm số tick, thời gian mô phỏng, nhịp callback trung bình và tổng công việc CPU ước tính cho phần mô phỏng. Nêu vì sao không được viết “mô phỏng A chạy 30 Hz, B chạy 144 Hz”. Không dùng số callback kể cả mốc đầu để cộng thêm một khoảng thời gian.

### Bài 2. Theo dấu một lịch không đều

Giữ hướng phải ở tốc độ 4 đơn vị/giây. Mô phỏng dùng bước 20 ms, không giới hạn số tick/callback, vị trí ban đầu 0 và cặp snapshot ban đầu đều là 0. Callback tới tại 0, 10, 45 và 100 ms.

Lập bảng tại mỗi callback: thời gian mới nhận, số bước trong callback, tick lũy kế, thời gian còn lẻ, vị trí mô phỏng, alpha và vị trí nội suy. Không cập nhật luật từ kết quả nội suy.

### Bài 3. Phân biệt giữ nợ với bỏ nợ

Một phòng đo khác dùng bước 10 ms, tối đa năm tick trong một callback. Timestamp lần lượt là 0, 30, 280 và 300 ms. Ban đầu chưa có tick, chưa có thời gian nợ.

Lập hai bảng:

- Chính sách K: giữ nguyên mọi phần nợ sau khi chạm giới hạn.
- Chính sách D: sau khi chạm giới hạn, loại toàn bộ nợ nguyên tick, chỉ giữ phần lẻ nhỏ hơn 10 ms.

Mỗi bảng cần tick của callback, tick lũy kế, thời gian mô phỏng, thời gian đang nợ và thời gian đã bỏ. Đối soát tại cuối 300 ms và nêu vì sao hai ca không còn tương đương tại cùng giờ thực.

### Bài 4. Một lần nhấn giữa hai callback

Một mô hình độc lập dùng bước mô phỏng **25 ms**, không giới hạn bù và không bỏ thời gian. Callback tại **0, 10, 60, 70 và 100 ms**. Ban đầu vị trí và hai snapshot đều bằng 0; nhân vật luôn đi phải ở **2 đơn vị/giây**. Mỗi callback chỉ trình bày một hình sau khi đã chạy hết tick đến hạn.

Nút “đóng dấu” được nhấn ở 12 ms, thả ở 18 ms; cả hai sự kiện đã được lớp đầu vào nhận trước callback 60 ms. Hợp đồng của mô hình là:

- Một cạnh nhấn hợp lệ thêm đúng một lệnh vào hàng chờ; thả nút không xóa lệnh đang chờ.
- Callback 60 ms chuyển lệnh ấy cho **tick chưa xử lý đầu tiên** trong callback; tick đó tiêu thụ và xóa lệnh một lần. Không gán lại nó cho mọi tick chạy bù.
- Đóng dấu chỉ tăng bộ đếm dấu thêm 1; không đổi chuyển động. Trình bày chỉ đọc snapshot và bộ đếm.
- Tick được đánh số từ 0, trước mỗi lần thực hiện; đây là chính sách gán đầu vào của bài, không phải phép đo thời điểm người chơi nhìn thấy phản hồi.

Lập bảng cho năm callback: số tick vừa chạy, tick lũy kế, thời gian lẻ, vị trí luật, alpha, vị trí nội suy và số dấu. Viết giả mã cho vòng tiêu thụ lệnh. Đối chiếu hai cách sai: chỉ hỏi “nút có đang giữ không?” ở callback 60 ms; hoặc chuyển một cờ nhấn không được xóa cho cả hai tick chạy bù. Nêu hai điều phải được kiểm tra hồi quy để lần nhấn không mất và không bị nhân đôi.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Ca | Tick hoàn tất | Thời gian mô phỏng | Khoảng callback/giây | Công việc CPU mô phỏng ước tính |
| --- | --- | --- | --- | --- |
| A | 100 | 2.000 ms | 30 | 200 ms |
| B | 100 | 2.000 ms | 144 | 200 ms |

Mỗi ca có \(2 \times 50 = 100\) bước; mỗi bước đại diện 20 ms. Số callback thay đổi không đổi bước luật hoặc tổng số tick trong giả định đã nêu. Chi phí 200 ms là ước tính từ chi phí tick trung bình của mẫu đo, không phải thời lượng toàn phiên hoặc dự báo FPS. Nó chưa gồm chi phí dựng, chờ, đầu vào và công việc khác.

**Bài 2.**

| Callback | Thời gian mới | Bước vừa chạy | Tick lũy kế | Phần lẻ | Vị trí sim | Alpha | Vị trí view |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 ms | 0 ms | 0 | 0 | 0 ms | 0,00 | 0 | 0,00 |
| 10 ms | 10 ms | 0 | 0 | 10 ms | 0,00 | 0,5 | 0,00 |
| 45 ms | 35 ms | 2 | 2 | 5 ms | 0,16 | 0,25 | 0,10 |
| 100 ms | 55 ms | 3 | 5 | 0 ms | 0,40 | 0 | 0,32 |

Tại 45 ms, trước bước cuối vị trí là 0,08, sau bước là 0,16. Nội suy bằng \(0,08 + (0,16 - 0,08)\times0,25 = 0,10\). Tại 100 ms, nội suy chọn mốc trước là 0,32; không phải vị trí luật bị mất 0,08. Lần tiếp theo vẫn bắt đầu mô phỏng từ 0,40.

**Bài 3.**

Chính sách K:

| Mốc | Tick callback | Tick lũy kế | Thời gian sim | Đang nợ | Đã bỏ |
| --- | --- | --- | --- | --- | --- |
| 0 ms | 0 | 0 | 0 ms | 0 ms | 0 ms |
| 30 ms | 3 | 3 | 30 ms | 0 ms | 0 ms |
| 280 ms | 5 | 8 | 80 ms | 200 ms | 0 ms |
| 300 ms | 5 | 13 | 130 ms | 170 ms | 0 ms |

Chính sách D:

| Mốc | Tick callback | Tick lũy kế | Thời gian sim | Đang nợ | Đã bỏ |
| --- | --- | --- | --- | --- | --- |
| 0 ms | 0 | 0 | 0 ms | 0 ms | 0 ms |
| 30 ms | 3 | 3 | 30 ms | 0 ms | 0 ms |
| 280 ms | 5 | 8 | 80 ms | 0 ms | 200 ms |
| 300 ms | 2 | 10 | 100 ms | 0 ms | 200 ms |

Cuối ca K: \(300 = 130 + 170 + 0\) ms. Cuối ca D: \(300 = 100 + 0 + 200\) ms. D không có nợ không có nghĩa đã mô phỏng đủ 300 ms; nó đã loại 200 ms. K còn khả năng xử lý nợ ở các callback sau nếu đủ công suất. So sánh trạng thái phải giữ đúng mốc mô phỏng và chính sách, không chỉ kiểm tra cột nợ bằng 0.

**Bài 4.**

Một bước đi được 2 × 0,025 = 0,05 đơn vị. Chỉ callback 60 và 100 ms có đủ thời gian chạy tick trong lịch đã cho.

| Callback | Tick vừa chạy | Tick lũy kế | Thời gian lẻ | Vị trí luật | Alpha | Vị trí nội suy | Số dấu |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 ms | 0 | 0 | 0 ms | 0,00 | 0 | 0,00 | 0 |
| 10 ms | 0 | 0 | 10 ms | 0,00 | 0,4 | 0,00 | 0 |
| 60 ms | 2 | 2 | 10 ms | 0,10 | 0,4 | 0,07 | 1 |
| 70 ms | 0 | 2 | 20 ms | 0,10 | 0,8 | 0,09 | 1 |
| 100 ms | 2 | 4 | 0 ms | 0,20 | 0 | 0,15 | 1 |

Ở callback 60 ms, cặp snapshot là 0,05 và 0,10; 0,05 + (0,10 − 0,05) × 0,4 = 0,07. Ở 70 ms không có tick mới nhưng phần lẻ tăng, nên hình có thể đổi từ 0,07 tới 0,09 trong khi vị trí luật vẫn 0,10. Ở 100 ms, cặp snapshot là 0,15 và 0,20; alpha bằng 0 nên view là 0,15, không phải mất một phần quãng đường luật.

Giả mã sau giữ việc nhận cạnh nhấn tách khỏi nhịp mô phỏng và trình bày:

```text
khi nhận cạnh nhấn hợp lệ:
    thêm một lệnh STAMP vào hàng chờ

khi nhận sự kiện thả:
    cập nhật trạng thái giữ nút
    không xóa hàng chờ lệnh

mỗi callback:
    cộng thời gian mới vào bộ tích lũy
    trong khi đủ 25 ms:
        previousX = currentX
        nếu hàng chờ có STAMP:
            lấy và xóa đúng một STAMP
            stamps = stamps + 1
        currentX = currentX + 2 * 0,025
        ticks = ticks + 1
        giảm bộ tích lũy 25 ms
    tính alpha và view từ hai snapshot
    trình bày, không tăng stamps tại đây
```

Giả mã đang xử lý một nút và chính sách tối đa một lệnh STAMP mỗi tick. Nếu cho phép nhiều lần nhấn nhanh, cần giữ hàng chờ các cạnh riêng, chốt sức chứa và chính sách xử lý; không thay tất cả bằng một boolean rồi tuyên bố bảo toàn mọi lần nhấn.

Chỉ đọc trạng thái giữ ở 60 ms cho kết quả false vì nút đã thả, nên mất lần nhấn dù lớp đầu vào từng nhận nó. Ngược lại, dùng lại cờ cạnh nhấn trong hai tick mà không tiêu thụ sẽ ghi hai dấu. Hai ca hồi quy tối thiểu:

1. Nhấn rồi thả trọn vẹn giữa callback 10 và 60 ms vẫn cho **đúng một dấu**; thả không hủy lệnh đã nhận.
2. Callback 60 ms chạy hai tick và callback 70 ms không chạy tick vẫn giữ tổng **một dấu**; dựng thêm hình không cấp dấu, và tick thứ hai không tiêu lệnh cũ lần nữa.

Kết quả chỉ khẳng định chính sách gán lệnh đã mô tả. Nó không đo độ trễ đầu-cuối hoặc bảo đảm mọi lịch lấy mẫu thiết bị đều bắt được cùng cạnh nhấn.

</details>

## Câu hỏi tự kiểm tra

1. Màn hình 60 Hz, ứng dụng tạo hình trung bình 30 FPS và mô phỏng 50 tick/giây có phải cấu hình mâu thuẫn không?
2. Tại sao không thể suy chi phí CPU của một tick bằng cách lấy nghịch đảo tần suất mô phỏng?
3. Hai lần thử có cùng vị trí cuối và cùng số tick. Có thể kết luận chúng có cùng độ mượt hoặc độ trễ không?
4. Vì sao không được dùng vị trí nội suy để xét điều kiện nhặt vật phẩm của lõi luật?
5. Giới hạn bốn tick/callback có tự bảo đảm mô phỏng bắt kịp thời gian thực không? Cần ghi thêm dữ kiện nào?
6. Tại sao callback đầu tiên sau khi quay lại từ tab nền không được mặc định đưa toàn bộ khoảng vắng mặt vào mô phỏng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Không. Chúng mô tả ba sự kiện khác nhau. Có thể có chu kỳ màn hình không nhận hình mới, và một khoảng dựng chứa nhiều tick hoặc không chứa tick mới. Cần đọc cơ chế trình bày và số liệu thực, không gộp chúng thành một tần suất.
2. Nghịch đảo cho bước thời gian mà luật đại diện, không phải thời gian CPU cần để tính. Chi phí còn phụ thuộc dữ liệu, thuật toán và phần cứng; phải đo ở ranh giới xử lý.
3. Không. Một ca có thể khựng 250 ms rồi bắt kịp, ca kia đều. Vị trí cuối không lưu phân bố thời gian hoặc đường input-to-display. Ngay cả số tick giống nhau cũng không chứng minh đầu vào của hai người thử giống nhau.
4. Nội suy phụ thuộc thời điểm trình bày. Nếu dùng nó quyết định luật, thay lịch dựng có thể đổi mốc nhận vật phẩm hoặc trạng thái tiếp theo. Luật cần đọc vị trí xác nhận theo hợp đồng mô phỏng; hình ảnh giải thích kết quả đó.
5. Không. Giới hạn chỉ chặn số bước phục vụ trong một callback. Nếu tick đến hạn nhanh hơn công suất phục vụ, nợ tiếp tục tăng; nếu bỏ nợ thì thời gian mô phỏng không còn tiến bằng toàn bộ giờ thực. Cần lưu tick hoàn tất, bước h, thời gian còn nợ/đã bỏ và lịch callback; chi phí CPU phải đo riêng.
6. Khoảng vắng mặt là thời gian thực, chưa phải thời gian gameplay được chấp nhận. Phiên có thể đã pause hoặc thế giới có nguồn thẩm quyền khác. Cần áp chính sách resume đã chọn: đặt lại mốc/loại phần pause, đối chiếu trạng thái hoặc nhận thời gian có giới hạn; không để một lần quay lại tự gây hàng nghìn tick, vượt thời hạn hoặc cấp sự kiện ngoài ý muốn.

</details>

## Checklist nghiệm thu hai nhịp

- [ ] Bộ đếm FPS/callback ghi rõ sự kiện và ranh giới đang đo, không tự gọi là hình đã lên màn hình.
- [ ] Mỗi timestamp, bước và tốc độ có đơn vị; phép đổi ms/us sang giây được kiểm tra bằng số liệu cụ thể.
- [ ] Đếm số khoảng giữa timestamp, không cộng mốc đầu 0 thành một khoảng thời gian.
- [ ] Đo chi phí CPU tách khỏi thời gian ảo mà mỗi tick đại diện.
- [ ] Giữ cùng trạng thái đầu và cùng lệnh theo tick khi thử thay lịch callback.
- [ ] Có ca một callback chạy 0 tick, một tick và nhiều tick; tổng tick được đối chiếu với thời gian nhận vào.
- [ ] Có sổ thời gian gồm mô phỏng, còn nợ và đã bỏ; thêm phần pause nếu mô hình có pause.
- [ ] Giới hạn bù có chính sách giữ/bỏ rõ ràng và không báo “bắt kịp” chỉ vì nợ bị xóa.
- [ ] Nội suy chỉ đọc cặp snapshot; xử lý riêng khi còn nợ nguyên tick, dịch chuyển tức thời hoặc đổi phiên.
- [ ] Cạnh nhấn ngắn giữa hai callback không mất và không bị tiêu thụ lại khi một callback chạy nhiều tick.
- [ ] Báo cáo phân biệt lịch giả lập với phép đo CPU/GPU/màn hình thật và ghi đúng giới hạn bằng chứng.

## Ghi nhớ

Điều cần nhớ là hai câu hỏi riêng: **thế giới game đã tiến bao nhiêu bước hợp lệ?** và **người chơi được cung cấp hình mới vào những thời điểm nào?** Một nguyên mẫu đáng tin cần trả lời được cả hai trước khi tối ưu hoặc tăng nhịp.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu chính thống được đối chiếu khi soạn bài. Các lịch một giây, giới hạn bốn bước, vật di chuyển và phép tính trong “Xe thư một chiều” là mô hình dạy học riêng, không phải benchmark hoặc chính sách mặc định của nhà cung cấp.

- [Godot Engine — Introduction to physics interpolation](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html): đối chiếu hai nhịp physics tick/rendered frame và lý do giữ trạng thái trước–hiện tại để trình bày; nhánh stable có thể thay đổi nên dự án cần đối chiếu đúng phiên bản engine.
- [Unity 6.0 — Handling variation in time](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/time-handling-variations): tra ý nghĩa thời gian game/thực, biến động khung và chính sách giới hạn ảnh hưởng của khoảng gián đoạn. Không suy chính sách của Unity từ mô hình keep/drop của ví dụ.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra callback trước repaint, yêu cầu lại callback, timestamp và hành vi phục vụ khi tab ở nền; không coi callback là bằng chứng trình bày vật lý.
- [MDN — Performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now): tra đơn vị timestamp và đồng hồ đơn điệu khi thiết kế phép đo khoảng thời gian; độ phân giải và hành vi nền tảng phải được kiểm chứng trong môi trường thật.

