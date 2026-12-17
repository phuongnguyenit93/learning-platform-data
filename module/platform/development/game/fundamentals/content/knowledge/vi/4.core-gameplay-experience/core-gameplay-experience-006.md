# Thiết kế phản hồi hình ảnh, âm thanh và rung theo hành động

> Phản hồi có ích khi người chơi nhận ra hành động nào đã được nhận, điều gì thật sự thay đổi và họ có thể làm gì tiếp theo. Nguyên tắc cốt lõi là xuất phát từ kết quả của luật chơi, rồi chọn cách diễn đạt phù hợp trên từng kênh; không để hiệu ứng đẹp, âm thanh lớn hoặc rung mạnh thay thế thông tin chính xác.

## Mục tiêu học tập

- Tách phản hồi tiếp nhận đầu vào, phản hồi kết quả và phản hồi tiến triển trong một hành động.
- Viết bảng ánh xạ sự kiện sang hình ảnh, âm thanh và rung, có phương án khi một kênh bị tắt hoặc không được hỗ trợ.
- Tổ chức luồng phát phản hồi không tự thay đổi luật, không phát lại kết quả cũ và không phụ thuộc thời lượng hoạt ảnh.
- Chọn nhịp, mức độ nổi bật và quyền tùy chỉnh theo ý nghĩa của sự kiện thay vì dùng cùng một hiệu ứng cho mọi trường hợp.
- Kiểm chứng một nguyên mẫu trong điều kiện tắt tiếng, không rung, giảm chuyển động và thực hiện hành động liên tiếp.

## 1. Bắt đầu bằng thông tin cần truyền, không bắt đầu bằng hiệu ứng

Trong một game giao hàng nhỏ, người chơi nhấn **Nộp kiện**. Nút lún xuống chứng minh giao diện nhận thao tác, nhưng chưa chứng minh kiện đã được chấp nhận. Nếu nhân vật không đủ pin, luật phải từ chối. Nếu đủ pin, số kiện đã giao tăng. Nếu đó là kiện cuối, phiên chuyển sang hoàn tất. Ba kết quả này không nên dùng cùng một tiếng chuông “thành công” chỉ vì cùng đến từ một nút.

Một cách đặc tả có thể dùng ngay là viết câu mà người chơi cần hiểu:

| Thời điểm | Câu hỏi của người chơi | Thông tin phải có | Không được suy ra sai |
| --- | --- | --- | --- |
| Trước hành động | Tôi đang chọn gì? | Đối tượng, chi phí, điều kiện và khả năng thực hiện | Nhìn sáng không có nghĩa chắc chắn được chấp nhận |
| Khi tiếp nhận | Thao tác của tôi đã tới chưa? | Nút được nhấn hoặc trạng thái đang chờ | Đã nhận không đồng nghĩa đã thành công |
| Sau khi luật xử lý | Điều gì đã xảy ra? | Kết quả được chấp nhận hoặc lý do từ chối | Không cho hiệu ứng tự tạo kết quả |
| Sau kết quả | Tôi tiến gần mục tiêu ra sao? | Số kiện, pin, mục tiêu hoặc trạng thái mới | Âm thanh vui không thay được dữ liệu tiến độ |
| Trước quyết định tiếp | Tôi nên làm gì bây giờ? | Có thể nộp tiếp, cần nạp pin hay bắt đầu phiên mới | Không buộc người chơi đoán từ màu hoặc độ rung |

Phản hồi tiếp nhận thường thuộc lớp điều khiển: trạng thái nhấn của nút, con trỏ hoặc thay đổi nhỏ trên đối tượng đang tương tác. Phản hồi kết quả thuộc lớp sự kiện đã được luật xác nhận. Phản hồi tiến triển giúp kết quả riêng lẻ có ý nghĩa trong mục tiêu rộng hơn. Có thể chúng xuất hiện gần nhau, nhưng cần phân biệt để không báo thành công quá sớm.

Trong game nhiều người, khoảng cách giữa “đã gửi yêu cầu” và “máy chủ chấp nhận” còn quan trọng hơn. Có thể trình bày trạng thái **Đang gửi**, nhưng không tăng vật phẩm chính thức chỉ vì hoạt ảnh đã kết thúc. Nếu dùng dự đoán phía máy khách, phải đặc tả cách xác nhận hoặc điều chỉnh khi kết quả chính thức khác dự đoán. Bài này dùng nguyên mẫu cục bộ để tập trung vào hợp đồng phản hồi, không triển khai giao thức mạng.

### Một hợp đồng phản hồi ngắn

Với mỗi sự kiện, chốt năm điều:

1. **Nguồn xác nhận:** luật nào đã quyết định kết quả?
2. **Thông điệp:** người chơi phải biết điều gì, với dữ kiện cụ thể nào?
3. **Đối tượng và vị trí:** thông điệp thuộc nhân vật, vật phẩm, vùng chơi hay toàn phiên?
4. **Thời điểm và tuổi thọ:** bắt đầu khi nào, giữ bao lâu, điều gì có quyền hủy?
5. **Phương án thay thế:** nếu không có âm thanh, rung hoặc chuyển động thì thông tin còn nhận ra được không?

Các giá trị thời lượng trong ví dụ dưới đây là thông số dạy học, không phải ngưỡng phổ quát cho mọi game, thiết bị hay người chơi.

## 2. Phối hợp các kênh bằng cùng một ý nghĩa

### Hình ảnh: từ tín hiệu tức thời tới bằng chứng còn đọc được

Một thay đổi rõ ràng thường cần hai lớp. Lớp ngắn giúp nhận ra **có việc vừa xảy ra**; lớp bền giúp trả lời **việc gì và trạng thái hiện tại là gì**. Chẳng hạn thẻ kiện nhích nhẹ một lần, nhưng số `Đã giao: 2/3` và dòng `Đã nộp kiện; còn 0 pin` vẫn có mặt sau khi chuyển động kết thúc.

Hình ảnh không chỉ là đổi màu. Có thể dùng vị trí, hình dạng, đường viền, chữ, biểu tượng có nhãn, hướng hoặc độ đầy của thanh. Mỗi yếu tố cần có vai trò: chữ nêu lý do, bộ đếm nêu số lượng, đường viền tạo điểm nhấn. Đổi toàn bộ màn hình sang một màu khác rồi không nêu lý do sẽ để người chơi tự diễn giải một tín hiệu quá rộng.

Không nên dùng hiệu ứng che khuất thông tin mà người chơi cần cho quyết định kế tiếp. Trong game quan sát nhanh, một cụm hạt che mục tiêu trong lúc nhận thưởng có thể làm giảm khả năng chơi dù trông giàu năng lượng. Trong game theo lượt, một thông báo ngắn có thể đủ nếu còn nhật ký để đọc lại. Khi giảm chuyển động, giữ lại nhãn kết quả và thay đổi trạng thái; không xóa luôn thông tin vì đã tắt hoạt ảnh.

### Âm thanh: nêu sự khác biệt, không chỉ nêu cường độ

Âm báo nộp thành công nên phân biệt được với âm báo từ chối. Có thể khác về đường nét cao độ, nhịp hoặc chất âm, không nhất thiết biến lỗi thành tiếng rất lớn. Nộp kiện thường xuyên có thể dùng âm ngắn và ít nổi bật; hoàn tất mục tiêu có thể có mô-típ riêng. Mô-típ chỉ có nghĩa khi dùng nhất quán, được người chơi học và không bị các âm khác che lấp.

Cần nghĩ tới khoảng trống giữa các âm. Phát lại cùng một âm theo mỗi khung hình của trạng thái `đang thiếu pin` sẽ tạo tiếng liên tục. Tốt hơn là có phản hồi tại lần thử bị từ chối, kèm giới hạn nhịp trình bày khi người chơi giữ nút. Đừng dùng việc ngăn âm lặp làm cách ngăn giao dịch lặp: luật vẫn phải kiểm tra riêng.

Âm cảnh báo quan trọng cần tồn tại trong cách chơi không dùng loa. Ngược lại, chỉ thêm chữ vào tín hiệu thị giác không tự làm nguyên mẫu sử dụng được bởi người không nhìn thấy màn hình. Cần chọn kênh phi thị giác phù hợp, như thuyết minh hoặc tín hiệu âm có ý nghĩa, và kiểm tra với công nghệ hỗ trợ. Hộp thông báo có ngữ nghĩa trên web giúp hỗ trợ việc đọc, nhưng không thay cho kiểm thử người dùng và thiết bị thực.

### Rung: kênh bổ sung có giới hạn phần cứng

Rung có thể xác nhận một tác động hoặc phân biệt một vài nhóm sự kiện, nhưng người chơi có thể không cầm thiết bị đang rung. Cùng một mẫu cũng có thể cho cảm giác khác nhau giữa điện thoại, tay cầm và các thiết bị hỗ trợ. Không mặc định chuột/bàn phím có mô-tơ, không mặc định API của điện thoại điều khiển được tay cầm.

Hãy cho phép tắt rung và bảo đảm luật không thay đổi theo tùy chọn đó. Khi rời cảnh, mất tiêu điểm hoặc tạm dừng, không để một mẫu rung cũ tiếp tục. Nếu một kênh không hoạt động, coi đó là tình huống đã dự kiến chứ không phải lý do chặn hành động hợp lệ.

Trên web, Vibration API chỉ có ở một số môi trường. Có thể kiểm tra `typeof navigator.vibrate === "function"`, nhưng điều đó không chứng minh người chơi cảm nhận được rung. Giá trị trả về cũng không phải phép đo hoạt động cơ học. Nguyên mẫu vì vậy vẫn có nhãn chữ và bộ đếm đầy đủ dù lời gọi bị bỏ qua.

### Bảng ánh xạ cho cùng một hành động

| Sự kiện đã xác nhận | Hình ảnh và chữ | Âm thanh tùy chọn | Rung tùy chọn | Thông tin còn lại khi tắt hiệu ứng |
| --- | --- | --- | --- | --- |
| `delivered` | Nhãn **NHẬN**, số kiện tăng, pin giảm | Một âm ngắn trung-cao | Một xung ngắn | Số kiện, số pin và câu nêu kết quả |
| `charged` | Nhãn **NẠP**, số pin tăng | Một âm ngắn khác cao độ | Một xung nhẹ | Số pin mới và giới hạn tối đa |
| `rejected` vì thiếu pin | Nhãn **KHÔNG NHẬN**, lý do cần nạp | Âm ngắn thấp hơn, không quá lớn | Không bắt buộc | Pin không đổi; hướng dẫn nạp |
| `won` | Nhãn **HOÀN TẤT**, đủ 3 kiện | Âm cao hơn một lần | Mẫu ngắn có khoảng nghỉ | Trạng thái hoàn tất và nút bắt đầu lại |
| Kết quả trùng hoặc thuộc phiên cũ | Không phát thêm | Không phát thêm | Không phát thêm | Trạng thái hiện tại không đổi |

Không cần dùng hết ba kênh cho mọi sự kiện. Mục tiêu là có hệ thống ngữ nghĩa rõ và phương án thay thế, không phải số lượng kích thích tối đa.

## 3. Nhịp, mức ưu tiên và vòng đời của phản hồi

### Đồng bộ về ý nghĩa trước, đồng bộ về mili giây sau

Một thao tác nhấn có thể phản hồi thị giác ngay, nhưng âm báo giao thành công chỉ được phát khi kết quả được chấp nhận. Nếu cố làm mọi kênh bắt đầu cùng lúc bằng cách phát âm thành công tại `pointerdown`, game có thể nói sai. Điểm cần đồng bộ là **cùng một sự kiện đã xác nhận**; sau đó mới đo độ lệch giữa hình, âm và rung trên thiết bị đích.

Cũng không nên đợi mọi hiệu ứng xong mới cho phép luật tiến tiếp, trừ khi khoảng khóa ấy là phần được đặc tả của lối chơi. Thay clip âm thanh dài hơn không được tự làm hành động nộp kiện tốn thêm thời gian. Nếu game có animation lock, hãy mô tả nó trong điều kiện nhận hành động, đừng để nó tình cờ xuất hiện do lời gọi phát hoạt ảnh.

### Khi nhiều kết quả cùng xuất hiện

Ví dụ kiện thứ ba vừa được nhận đồng thời mục tiêu hoàn tất. Có hai cách hợp lệ nếu đặc tả rõ:

- Gửi hai sự kiện khác nhau nhưng tổng hợp ở lớp trình bày, để nhãn nộp và âm hoàn tất không tranh nhau.
- Gửi một sự kiện `won` chứa thông tin kiện cuối đã nhận, như nguyên mẫu của bài.

Trong cả hai cách, số kiện phải tăng đúng một lần. Không tự phát thêm “thành công” tại cả nút, nhân vật và bộ đếm. Các thành phần có thể nghe cùng sự kiện, nhưng cần phân công thành phần nào sở hữu âm, rung và thông báo toàn cục.

Nếu một game có nhiều nguồn phản hồi, có thể phân tầng ưu tiên: kết quả toàn phiên, nguy cơ cần phản ứng, hành động của người chơi, thông tin môi trường. Đây là ví dụ tổ chức chứ không phải thứ tự bắt buộc. Khi bỏ bớt hiệu ứng thấp ưu tiên, giữ lại dữ kiện có thể cần tra cứu; không để hệ thống âm thanh tự quyết định sự kiện nghiệp vụ nào được ghi nhận.

### Lưu dấu vết để tránh phát nhầm

Một bản ghi phản hồi nên có định danh sự kiện và phạm vi phiên hoặc cảnh. Nguyên mẫu cục bộ dưới đây có `round` và `seq`: trong cùng một phiên, lệnh được xử lý đồng bộ theo thứ tự tăng dần, nên `seq` đã trình bày rồi sẽ bị bỏ qua. Bắt đầu lại tạo `round` mới để kết quả của phiên trước không xen vào phiên sau.

Quy tắc “bỏ mọi số thứ tự nhỏ hơn hoặc bằng số cuối” chỉ đúng với giả định luồng đồng bộ có thứ tự của ví dụ. Trong hệ thống thật có gói tới lệch thứ tự hoặc nhiều luồng độc lập, cần cơ chế sắp thứ tự, bù thiếu hoặc sổ định danh phù hợp. Không chép nguyên một biến `lastPresented` rồi cho rằng đã giải quyết toàn bộ vấn đề đồng bộ mạng.

```mermaid
flowchart TD
    A["Người chơi chọn hành động"] --> B["Luật kiểm tra điều kiện"]
    B --> C["Chấp nhận và cập nhật trạng thái"]
    B --> D["Từ chối, giữ dữ kiện trò chơi"]
    C --> E["Sự kiện có phiên và số thứ tự"]
    D --> E
    E --> F["Kiểm tra trùng và phiên hiện hành"]
    F --> G["Chữ, bộ đếm và trạng thái hình ảnh"]
    F --> H["Âm tùy chọn khi đã sẵn sàng"]
    F --> I["Rung tùy chọn nếu hỗ trợ"]
    G --> J["Người chơi hiểu để chọn tiếp"]
    H --> J
    I --> J
```

## 4. Ví dụ hoàn chỉnh: quầy giao kiện ba kênh

### 4.1. Luật và giới hạn của nguyên mẫu

Đây là nguyên mẫu tự xây dựng để học cách ánh xạ phản hồi, không phải một game đã qua kiểm thử khả năng tiếp cận đầy đủ.

- Mỗi phiên có mục tiêu giao **3 kiện**, khởi đầu **2 pin**, sức chứa **2 pin**.
- **Nộp kiện** tốn 1 pin và tăng số kiện đã giao lên 1 khi còn đang chơi và đủ pin.
- **Nạp pin** tăng 1 pin, nhưng không vượt 2; nạp khi đầy bị từ chối.
- Kiện thứ ba chuyển phiên sang `won`. Nộp hoặc nạp sau đó đều không đổi dữ kiện.
- **Phát lại sự kiện cuối** chỉ thử gửi lại kết quả cũ tới lớp phản hồi. Nó không chạy lại lệnh và không được cộng thêm kiện hay phát lại các kênh.
- **Bắt đầu lại** tạo mã phiên mới, xóa trạng thái trình bày của phiên cũ và khôi phục 2 pin.
- Không có hiệu ứng chớp toàn màn hình hay rung bắt buộc. Chuyển động của thẻ có thể bị tắt; chữ và bộ đếm luôn có mặt.
- Âm thanh mặc định tắt. Việc bật âm là lựa chọn của người chơi. Nếu trình duyệt chưa cho phát, âm của sự kiện đó bị bỏ qua, không xếp hàng phát muộn ở một hành động khác.

Một dấu vết kiểm tra chính:

| Lần chọn | Đã giao | Pin | Trạng thái | Phản hồi chính |
| --- | ---: | ---: | --- | --- |
| Bắt đầu | 0 | 2 | `playing` | Hướng dẫn mục tiêu |
| Nộp | 1 | 1 | `playing` | NHẬN |
| Nộp | 2 | 0 | `playing` | NHẬN |
| Nộp | 2 | 0 | `playing` | KHÔNG NHẬN, cần nạp pin |
| Nạp | 2 | 1 | `playing` | NẠP |
| Nộp | 3 | 0 | `won` | HOÀN TẤT |
| Phát lại sự kiện cuối | 3 | 0 | `won` | Không phát thêm |
| Nộp sau hoàn tất | 3 | 0 | `won` | KHÔNG NHẬN, phiên đã kết thúc |

### 4.2. Bản HTML tự chứa

Lưu mã dưới đây thành `quay-giao-kien.html`, rồi mở bằng trình duyệt. Các nút HTML dùng được bằng chuột, cảm ứng hoặc Tab rồi Enter/Space; không cần tải hình ảnh hay âm thanh. Nếu môi trường không cho dùng âm hoặc rung, phần luật và chữ vẫn hoạt động. Hãy thử âm ở mức nhỏ trước; thanh âm lượng là mức tương đối của ví dụ, không phải phép đo độ lớn thực tế tại tai người chơi.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quầy giao kiện: phản hồi ba kênh</title>
<style>
  body { font: 1.05rem/1.6 system-ui, sans-serif; max-width: 48rem;
    padding: 1rem; margin: auto; color: #20252b; background: #fafafa; }
  button, input { font: inherit; }
  button { min-height: 2.8rem; padding: .5rem .8rem; margin: .2rem; }
  button:focus-visible, input:focus-visible { outline: 3px solid #173b96;
    outline-offset: 3px; }
  fieldset { margin: 1rem 0; }
  label { display: inline-block; margin: .3rem .8rem .3rem 0; }
  #card { border: 3px solid #59636c; border-radius: .5rem; padding: 1rem; }
  #card[data-kind="rejected"] { border-style: dashed; }
  #card[data-kind="won"] { border-style: double; border-width: 5px; }
  #kind { font-weight: 800; letter-spacing: .08em; }
  .pulse { animation: acknowledge 140ms ease-out; }
  @keyframes acknowledge { 50% { transform: translateY(-2px); } }
  @media (prefers-reduced-motion: reduce) { .pulse { animation: none; } }
  body.no-motion .pulse { animation: none; }
  #support, #debug { font-size: .95rem; }
</style>
</head>
<body>
<h1>Quầy giao kiện</h1>
<p>Giao đủ 3 kiện. Một kiện tốn 1 pin; sức chứa là 2 pin.</p>
<section id="card" aria-label="Trạng thái quầy giao kiện" data-kind="ready">
  <p id="counters"></p>
  <p id="kind">SẴN SÀNG</p>
  <p id="message" role="status" aria-live="polite" aria-atomic="true">
    Chọn Nộp kiện để bắt đầu.
  </p>
</section>
<div>
  <button id="deliver" type="button">Nộp kiện</button>
  <button id="charge" type="button">Nạp pin</button>
  <button id="replay" type="button">Phát lại sự kiện cuối</button>
  <button id="reset" type="button">Bắt đầu lại</button>
</div>
<fieldset>
  <legend>Tùy chọn phản hồi của nguyên mẫu</legend>
  <label><input id="sound" type="checkbox"> Bật âm</label>
  <label>Âm lượng <input id="volume" type="range" min="0" max="0.15"
    step="0.01" value="0.05"></label>
  <label><input id="haptic" type="checkbox"> Bật rung nếu hỗ trợ</label>
  <label><input id="motion" type="checkbox" checked> Cho phép thẻ nhích nhẹ</label>
</fieldset>
<p id="support"></p>
<p id="debug">Chưa có sự kiện được trình bày.</p>
<script>
"use strict";
const byId = id => document.getElementById(id);
const ui = Object.fromEntries([
  "card", "counters", "kind", "message", "sound", "volume", "haptic",
  "motion", "support", "debug"
].map(id => [id, byId(id)]));
let state = { round: 1, delivered: 0, energy: 2, phase: "playing" };
let sequence = 0;
let lastPresented = 0;
let lastEvent = null;
let context = null;
let master = null;
let audioFailed = false;
let presentedCount = 0;
const voices = new Set();

const cues = {
  delivered: { label: "NHẬN", hz: 660, duration: 0.07, vibration: 20 },
  charged: { label: "NẠP", hz: 440, duration: 0.07, vibration: 12 },
  rejected: { label: "KHÔNG NHẬN", hz: 220, duration: 0.06, vibration: 0 },
  won: { label: "HOÀN TẤT", hz: 880, duration: 0.14,
    vibration: [25, 35, 25] }
};

function capabilities() {
  const audioText = audioFailed ? "Âm chưa dùng được trong môi trường này."
    : "Âm chỉ phát khi đã bật và bộ phát sẵn sàng.";
  const vibrationText = typeof navigator.vibrate === "function"
    ? "Có API rung; cần thử thực tế trên thiết bị."
    : "Không có API rung; game vẫn dùng đầy đủ bằng chữ.";
  ui.support.textContent = audioText + " " + vibrationText;
}

function renderState() {
  ui.counters.textContent = `Phiên ${state.round}. Đã giao: `
    + `${state.delivered}/3. Pin: ${state.energy}/2. `
    + (state.phase === "won" ? "Phiên hoàn tất." : "Đang chơi.");
}

function command(action) {
  let kind = "rejected";
  let text;
  if (state.phase !== "playing") {
    text = "Phiên đã kết thúc; chọn Bắt đầu lại để chơi tiếp.";
  } else if (action === "deliver" && state.energy === 0) {
    text = "Thiếu pin. Cần nạp 1 pin trước khi nộp kiện.";
  } else if (action === "deliver") {
    state = { ...state, delivered: state.delivered + 1,
      energy: state.energy - 1 };
    if (state.delivered === 3) {
      state = { ...state, phase: "won" };
      kind = "won";
      text = "Đã nhận kiện cuối: hoàn tất 3/3 kiện.";
    } else {
      kind = "delivered";
      text = `Đã nhận 1 kiện. Tổng ${state.delivered}/3; còn ${state.energy} pin.`;
    }
  } else if (action === "charge" && state.energy === 2) {
    text = "Pin đang đầy 2/2; không nạp thêm và không thay đổi số kiện.";
  } else if (action === "charge") {
    state = { ...state, energy: state.energy + 1 };
    kind = "charged";
    text = `Đã nạp 1 pin; hiện có ${state.energy}/2 pin.`;
  } else {
    text = "Hành động không được nhận diện; trạng thái không đổi.";
  }
  return Object.freeze({ round: state.round, seq: ++sequence, kind, text });
}

function setVolume() {
  if (master && context) {
    const value = ui.sound.checked ? Number(ui.volume.value) : 0;
    master.gain.setValueAtTime(value, context.currentTime);
  }
}

function armAudioFromGesture() {
  if (!ui.sound.checked || document.hidden) return;
  try {
    if (!context) {
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (!Audio) throw new Error("No AudioContext");
      context = new Audio();
      master = context.createGain();
      master.connect(context.destination);
    }
    setVolume();
    if (context.state === "suspended") {
      context.resume().catch(() => { audioFailed = true; capabilities(); });
    }
  } catch {
    audioFailed = true;
    capabilities();
  }
}

function tone(cue) {
  if (!ui.sound.checked || !context || context.state !== "running"
      || document.hidden || Number(ui.volume.value) === 0) return;
  try {
    const oscillator = context.createOscillator();
    const envelope = context.createGain();
    const now = context.currentTime;
    oscillator.type = "sine";
    oscillator.frequency.setValueAtTime(cue.hz, now);
    envelope.gain.setValueAtTime(0, now);
    envelope.gain.linearRampToValueAtTime(1, now + 0.008);
    envelope.gain.linearRampToValueAtTime(0, now + cue.duration);
    oscillator.connect(envelope);
    envelope.connect(master);
    voices.add(oscillator);
    oscillator.onended = () => {
      voices.delete(oscillator);
      oscillator.disconnect();
      envelope.disconnect();
    };
    oscillator.start(now);
    oscillator.stop(now + cue.duration + 0.01);
  } catch {
    audioFailed = true;
    capabilities();
  }
}

function vibrate(pattern) {
  if (!ui.haptic.checked || document.hidden
      || typeof navigator.vibrate !== "function" || !pattern) return;
  try { navigator.vibrate(pattern); } catch { /* Kênh tùy chọn, không đổi luật. */ }
}

function stopOutputs() {
  ui.card.classList.remove("pulse");
  for (const voice of [...voices]) {
    try { voice.stop(); } catch { /* Nút âm có thể đã kết thúc. */ }
  }
  if (typeof navigator.vibrate === "function") {
    try { navigator.vibrate(0); } catch { /* Không có rung vẫn tiếp tục. */ }
  }
}

function present(event) {
  if (!event || event.round !== state.round || event.seq <= lastPresented) {
    ui.debug.textContent = "Bỏ qua phản hồi trùng hoặc thuộc phiên cũ.";
    return false;
  }
  lastPresented = event.seq;
  presentedCount += 1;
  const cue = cues[event.kind];
  ui.card.dataset.kind = event.kind;
  ui.kind.textContent = cue.label;
  ui.message.textContent = `Phản hồi ${event.seq}: ${event.text}`;
  ui.debug.textContent = `Đã trình bày ${presentedCount} sự kiện trong phiên này.`;
  ui.card.classList.remove("pulse");
  if (ui.motion.checked && !document.hidden) {
    void ui.card.offsetWidth;
    ui.card.classList.add("pulse");
  }
  tone(cue);
  vibrate(cue.vibration);
  return true;
}

function run(action) {
  if (document.hidden) return;
  armAudioFromGesture();
  const event = command(action);
  lastEvent = event;
  renderState();
  present(event);
}

function resetRound() {
  stopOutputs();
  state = { round: state.round + 1, delivered: 0, energy: 2, phase: "playing" };
  sequence = 0;
  lastPresented = 0;
  presentedCount = 0;
  lastEvent = null;
  renderState();
  ui.card.dataset.kind = "ready";
  ui.kind.textContent = "SẴN SÀNG";
  ui.message.textContent = `Phiên ${state.round}: giao 3 kiện, bắt đầu với 2 pin.`;
  ui.debug.textContent = "Chưa có sự kiện được trình bày trong phiên mới.";
}

byId("deliver").addEventListener("click", () => run("deliver"));
byId("charge").addEventListener("click", () => run("charge"));
byId("replay").addEventListener("click", () => present(lastEvent));
byId("reset").addEventListener("click", resetRound);
ui.card.addEventListener("animationend", () => ui.card.classList.remove("pulse"));
ui.sound.addEventListener("change", () => {
  setVolume();
  if (ui.sound.checked) armAudioFromGesture();
  else stopOutputs();
});
ui.volume.addEventListener("input", setVolume);
ui.haptic.addEventListener("change", () => {
  if (!ui.haptic.checked) stopOutputs();
});
ui.motion.addEventListener("change", () => {
  document.body.classList.toggle("no-motion", !ui.motion.checked);
  if (!ui.motion.checked) ui.card.classList.remove("pulse");
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    stopOutputs();
    if (context && context.state === "running") {
      context.suspend().catch(() => {});
    }
  }
});
window.addEventListener("pagehide", stopOutputs);
renderState();
capabilities();
</script>
</body>
</html>
```

### 4.3. Vì sao tổ chức như vậy?

**Luật tạo sự kiện sau khi cập nhật.** `command` chỉ làm việc với trạng thái và trả mô tả kết quả; nó không gọi loa hay rung. `renderState` hiển thị dữ kiện hiện tại. Đổi chất âm, tắt âm hoặc thay hoạt ảnh vì thế không thay chi phí nộp kiện. Nút thử phát lại chỉ đi vào `present`, không quay lại `command`.

**Một chủ sở hữu cho phản hồi toàn cục.** `present` là nơi sở hữu nhãn, âm và rung cho sự kiện. Kết quả `won` đã bao hàm việc kiện cuối được nhận, nên không phát một âm nộp khác chồng ngay lên âm hoàn tất. Bộ đếm vẫn chứng minh kiện đã tăng.

**Phần mềm không hứa thay phần cứng.** `capabilities` nói rõ phát hiện API rung không phải bằng chứng rung thật. Với Web Audio, ví dụ tạo hoặc đánh thức bộ phát từ tương tác của người dùng và cho phép tắt/đổi âm lượng. Nếu bộ phát còn `suspended`, sự kiện không giữ âm chờ tới lúc khác. Đây là lựa chọn để tránh một kết quả cũ bất ngờ vang lên sau khi người chơi đã chuyển hành động.

**Mức tối thiểu vẫn có ý nghĩa.** Khi bỏ tiếng và rung, chữ ghi nhận chính xác kết quả, pin và số kiện vẫn đọc được; khi giảm chuyển động, không cần suy luận từ việc thẻ nhích lên. Ví dụ có `role="status"` để thông báo thay đổi theo ngữ nghĩa, nhưng cần thử đọc với trình đọc màn hình thực. Chỉ thấy thuộc tính ARIA trong mã chưa đủ chứng minh trải nghiệm tiếp cận hoàn chỉnh.

**Đầu ra có vòng đời.** `stopOutputs` ngăn mẫu rung hoặc nốt đang phát tiếp tục khi bắt đầu lại hay ẩn trang. Lớp luật không chờ nốt kết thúc. Kết quả thuộc `round` cũ bị từ chối ngay cả khi số thứ tự của nó lớn hơn số của phiên mới.

### 4.4. Các nhánh biên phải thử riêng

1. **Không có `AudioContext`:** bật âm rồi nộp một kiện. Game vẫn tăng đúng kiện, giảm đúng pin và nêu kết quả bằng chữ; kênh âm báo chưa dùng được.
2. **Không có `navigator.vibrate`:** bật rung rồi nạp hoặc nộp. Không được có lỗi chặn hoặc yêu cầu cài thêm thiết bị để hoàn thành mục tiêu.
3. **Pin đầy:** nạp khi pin là 2; phải nêu rõ không nhận, không tạo hiệu ứng thành công và giữ số pin.
4. **Đầu vào sau hoàn tất:** nhấn nạp hoặc nộp. Bộ đếm không đổi; lý do từ chối khác với thiếu pin.
5. **Sự kiện phát lại:** nhấn nút thử sau một lần nộp. Nhãn kết quả chính không đổi, số sự kiện đã trình bày không tăng và không có nốt hay rung mới.
6. **Phiên cũ:** giữ một sự kiện trong môi trường kiểm thử, bắt đầu lại rồi đưa sự kiện ấy vào `present`. Nó phải bị bỏ qua mà không làm mất hướng dẫn của phiên mới.
7. **Tắt âm giữa nốt:** bus âm lượng về 0 và các nốt hiện tại được dừng; không đợi tới hành động tiếp mới áp dụng lựa chọn.
8. **Chuyển tab:** đầu ra tùy chọn dừng; khi quay lại, không phát dồn những âm của lúc ẩn trang. Lần tương tác tiếp có thể đánh thức âm trở lại.

Đây là phép thử chức năng của nguyên mẫu, không phải chứng nhận rằng mức rung, âm lượng, tương phản hoặc thông báo đều phù hợp với mọi người chơi. Phải kiểm tra hiển thị, chính sách trình duyệt, thiết bị đầu ra và cách người chơi diễn giải tín hiệu trên môi trường sử dụng thật.

## 5. Từ nguyên mẫu tới một game có nhiều hệ thống

Khi tích hợp vào engine, giữ ranh giới ý nghĩa rồi thay bộ phát phù hợp: sprite hoặc animator cho hình ảnh, bus âm thanh cho tiếng, API tay cầm cho rung. Không gắn logic tăng tài nguyên vào cuối clip. Một `DeliveryAccepted` có thể được nhiều thành phần quan sát, nhưng mỗi thành phần cần biết nó chỉ trình bày, không tự diễn giải lại chi phí.

Một bảng tài sản phản hồi có thể có cột `event`, `priority`, `visual`, `audio`, `haptic`, `fallback`, `cancelOnSceneExit` và `owner`. Không nhất thiết biến mọi thứ thành một hệ thống dữ liệu phức tạp ngay. Lợi ích trước mắt của bảng là phát hiện: cùng một nhãn có bị dùng cho hai ý nghĩa trái nhau không; có sự kiện quan trọng nào chỉ nghe thấy bằng tiếng không; có hai đối tượng cùng phát một âm toàn cục không.

### Nhiều người chơi và hướng phản hồi

Trong game cùng màn hình, phải chỉ rõ kiện của ai được nhận. Một thông báo ở giữa không có tên hoặc điểm neo có thể làm cả hai người tưởng mình được thưởng. Rung cũng cần đúng tay cầm: mã thiết bị chỉ là nơi phát, không phải danh tính nghiệp vụ. Nếu người chơi đổi tay cầm, cập nhật ánh xạ đầu ra mà không thay chủ sở hữu điểm.

Trong game mạng, một sự kiện được phát cho người xem có thể khác sự kiện riêng của người thực hiện. Đừng gửi cho máy khách dữ kiện bí mật chỉ để dựng một hiệu ứng rồi cho rằng không vẽ lên là đã giữ bí mật. Chọn tải sự kiện theo thông tin được phép biết; bộ phản hồi chỉ chuyển dữ kiện hợp lệ thành tín hiệu cho đúng người.

### Hiệu năng và giới hạn phát

Một cảnh có hàng chục sự kiện liên tiếp cần ngân sách cho hạt, âm đồng thời, nhãn nổi và rung. Gộp các khoản nhận gần nhau có thể giúp dễ đọc, nhưng phải giữ tổng đúng và đủ dấu vết để người chơi không tưởng phần thưởng biến mất. Việc gộp hiệu ứng không được làm gộp các giao dịch không liên quan.

Nguyên mẫu chỉ phát các nốt rất ngắn theo lần nhấn. Trong sản phẩm, nên giới hạn số tiếng cùng lúc và quyết định tiếng nào được thay thế. Tải nặng có thể làm phản hồi muộn; hãy đo từ lúc nhận thao tác, lúc luật xác nhận tới lúc đầu ra bắt đầu trên thiết bị đích. Không kết luận độ trễ cảm nhận đã đạt chỉ vì thời gian chạy một hàm rất thấp: còn có thiết bị nhập, lịch dựng hình, âm thanh và màn hình.

## 6. Thử độ rõ của phản hồi thay vì chỉ hỏi “có đã không?”

Một buổi thử nhỏ có thể bắt đầu với ba nhiệm vụ: nộp tới lúc hết pin, giải thích vì sao lần tiếp bị từ chối, rồi tự hoàn thành phiên. Không dạy trước tiếng nào là thành công. Ghi lại người thử nhìn vào đâu, có nhấn lặp vì không nhận ra kết quả hay không, và họ nêu đúng số pin hiện tại không.

So sánh từng điều kiện có mục đích:

| Điều kiện | Câu hỏi kiểm chứng | Dữ kiện nên ghi | Điều không được kết luận quá mức |
| --- | --- | --- | --- |
| Có chữ, không âm/rung | Lý do từ chối có tự hiểu được không? | Câu giải thích và hành động tiếp theo | Một người làm được không chứng minh mọi nhu cầu tiếp cận đã đáp ứng |
| Bật âm mức nhỏ | Âm có củng cố cùng ý nghĩa với chữ không? | Có nhầm nạp với nộp hoặc thành công với từ chối không | Âm to hơn không tự tốt hơn |
| Không chuyển động | Người chơi có nhận ra kết quả mà không cần thẻ nhích? | Có bỏ sót bộ đếm hoặc nhãn không | Tắt hiệu ứng không có nghĩa tắt thông tin |
| Thiết bị không rung | Luật và hướng dẫn có còn đầy đủ? | Có phụ thuộc mẫu rung để hoàn thành không | Có API không chứng minh rung cảm nhận được |
| Nhấn nhanh và thử phát lại | Có âm hoặc phần thưởng lặp ngoài ý muốn? | Số lệnh, số sự kiện trình bày, số kiện | Chống lặp trình bày không thay kiểm tra luật |

Khi thử nhiều phiên bản, nêu rõ bản nào đã thay nhãn, bản nào đổi âm và bản nào đổi luật. Nếu vừa tăng tài nguyên, vừa làm âm lớn, vừa thêm chuyển động, khó quy thay đổi hành vi cho một yếu tố. Có thể cần phép thử tổng thể, nhưng khi đó chỉ kết luận về gói thay đổi đã thử.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Phát âm thành công ngay khi nhấn, trước kiểm tra pin | Người chơi nghe được nhận dù luật từ chối | Dùng phản hồi nhấn trung tính; âm kết quả nghe sự kiện đã chấp nhận |
| Cộng kiện trong callback kết thúc hoạt ảnh | Tắt hoặc ngắt hoạt ảnh có thể làm mất kiện; callback lặp có thể cộng hai lần | Cập nhật kiện ở lõi luật; hoạt ảnh chỉ quan sát dữ kiện và sự kiện |
| Chỉ đổi đỏ/xanh, không có nhãn hoặc lý do | Người chơi phải đoán nghĩa và có thể không phân biệt màu | Thêm chữ/biểu tượng có nghĩa; giữ dữ kiện chính bền sau hiệu ứng |
| Phát âm “thiếu pin” mỗi frame khi pin bằng 0 | Cảnh báo liên tục dù người chơi chưa thử làm gì | Phát theo lần thử hoặc chuyển trạng thái đã đặc tả; kiểm soát nhịp trình bày |
| Giữ âm của sự kiện cũ để phát sau khi mở khóa loa | Tiếng thành công tới muộn, có thể bị gán cho hành động khác | Bỏ âm đã quá ngữ cảnh hoặc có cơ chế tuổi thọ rõ; không xếp dồn tùy tiện |
| Dùng rung như bằng chứng duy nhất của kết quả | Máy không có mô-tơ hoặc người không cầm thiết bị bỏ lỡ thông tin | Có kênh thay thế, tùy chọn tắt và kiểm tra đúng thiết bị |
| Bật giảm chuyển động bằng cách giấu cả dòng kết quả | Người chơi mất thông tin chứ không chỉ bớt hiệu ứng | Tắt chuyển động trang trí, giữ chữ, bộ đếm và trạng thái |

## Bài thực hành

### Bài 1. Viết bảng phản hồi cho một lần nộp

Một quầy nhận gỗ khởi đầu có 1 gỗ, cần giao đủ 2 gỗ, mỗi lần nộp cần 1 gỗ. Không có cơ chế tự kiếm gỗ trong bài. Người chơi nhấn nộp hai lần liên tiếp. Hãy viết hai kết quả, số gỗ còn lại, số đã nộp và tín hiệu hình/âm/rung tùy chọn cho mỗi kết quả. Không được dùng âm thành công cho lần thứ hai. Nêu một cách để người tắt tiếng vẫn biết cần làm gì.

### Bài 2. Phát lại và đổi phiên

Trong nguyên mẫu, giả sử `lastPresented = 3`, phiên hiện tại là 4. Bộ trình bày lần lượt nhận:

| Sự kiện | `round` | `seq` | Loại |
| --- | ---: | ---: | --- |
| A | 4 | 3 | `delivered` |
| B | 3 | 99 | `won` |
| C | 4 | 4 | `rejected` |
| D | 4 | 4 | `rejected` |

Không chạy lại luật cho bất kỳ sự kiện nào. Chỉ ra sự kiện nào được trình bày, giá trị `lastPresented` cuối và tại sao chỉ so sánh `seq` là chưa đủ.

### Bài 3. Âm chưa sẵn sàng

Người chơi đã bật âm, nhưng bộ phát đang `suspended`. Lần Nộp kiện hợp lệ tạo sự kiện số 1; sau đó bộ phát mới chuyển `running`; người chơi tiếp tục Nạp pin hợp lệ tạo sự kiện số 2. Theo chính sách của bài, hãy mô tả chữ, dữ kiện và tiếng được nghe ở mỗi thời điểm. Nêu một điều cần đo thêm trên thiết bị thật mà phép kiểm tra hàm `tone` không chứng minh được.

### Bài 4. Bàn giao phản hồi giữa hai cảnh và hai tay cầm

Một game hợp tác giả định có P1 dùng tay cầm A, P2 dùng tay cầm B. Cảnh **Bến**, phiên 7 đang hiện hành; bộ trình bày của P2 đã nhận tới số 11. P2 tắt âm, bật rung và tắt chuyển động trang trí. Thông tin kết quả bằng chữ và bộ đếm vẫn phải hiện. Luật đã xử lý các sự kiện trước khi bàn giao, nên bộ phản hồi không được chạy lại luật hoặc cộng lại kiện.

| Bước | Dữ kiện đã xác nhận | Điều kiện lúc nhận |
| --- | --- | --- |
| 1 | E12: cảnh Bến, phiên 7, P2, số 12; kiện cuối đã nhận, tổng 3/3, pin còn 1; loại kết quả hoàn tất | Cảnh Bến, phiên 7 còn hiện hành; tay cầm B còn thuộc P2 |
| 2 | E12 gửi lại, dữ liệu giống bước 1 | Chưa đổi cảnh; không có giao dịch mới |
| 3 | Chuyển sang cảnh Bản đồ, phiên 8; tay cầm B được gán lại cho P1 | Phải hủy đầu ra cũ trước khi dùng ánh xạ mới |
| 4 | E13 tới muộn: cảnh Bến, phiên 7, P2, số 13; loại đã nhận kiện | Cảnh Bản đồ, phiên 8 đang hiện hành |

Nộp bảng cho bốn bước, có cột quyết định nhận/bỏ, chữ và dữ kiện, âm, rung, cùng lý do. Chốt đầu ra nào bị hủy ở bước 3 và vì sao không được định tuyến E13 bằng ánh xạ tay cầm mới. Nêu hai ca thử để chứng minh không phát trùng và không làm thay đổi tài nguyên. Không được chỉ dùng số 13 lớn hơn 12 để chấp nhận E13; phạm vi cảnh, phiên và đối tượng nhận là dữ kiện bắt buộc.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Lần thứ nhất nhận 1 gỗ: tồn kho 0, đã nộp 1/2, chưa hoàn tất. Có thể dùng nhãn “Đã nhận 1 gỗ”, bộ đếm, âm ngắn xác nhận và một xung tùy chọn. Lần thứ hai bị từ chối: tồn kho vẫn 0, đã nộp vẫn 1/2. Dòng “Không đủ gỗ; cần thêm 1 gỗ để nộp tiếp” nêu nguyên nhân; âm từ chối hoặc không âm đều được nếu đã đặc tả, không phát mô-típ chiến thắng. Không tự bịa cách kiếm gỗ cho mô hình chưa khai báo; chỉ ghi cần bổ sung 1 gỗ trước khi có thể tiếp tục, hoặc báo nhóm rằng vòng chơi còn thiếu nguồn cung.

**Bài 2.** A bị bỏ qua vì `seq` 3 đã trình bày. B bị bỏ qua vì thuộc phiên 3, dù 99 lớn hơn 3. C được trình bày và đặt `lastPresented` thành 4. D bị bỏ qua vì trùng. Giá trị cuối là 4. Nếu chỉ so sánh số thứ tự, B có thể chiếm nhãn hoàn tất của phiên 4 và làm những sự kiện hợp lệ tiếp theo bị chặn. Kiểm tra này không đổi số kiện hay pin vì không gọi `command`.

**Bài 3.** Sự kiện 1 vẫn cập nhật luật, bộ đếm và chữ; không có âm khi context chưa `running`. Khi âm sẵn sàng sau đó, không phát bù sự kiện 1. Sự kiện 2 dùng phản hồi nạp và chỉ phát âm nạp nếu các tùy chọn, âm lượng, trạng thái context và trạng thái trang đều cho phép. Không được nghe tiếng nhận kiện số 1 xen vào lần nạp số 2. Cần đo khả năng nghe phân biệt hai âm ở mức âm lượng thực, độ lệch âm–hình hoặc độ trễ đầu-cuối trên thiết bị; trạng thái `running` không phải bằng chứng những cảm nhận đó đã đạt.


**Bài 4.** Một bản bàn giao nhất quán:

| Bước | Nhận/bỏ | Chữ và dữ kiện | Âm | Rung | Lý do |
| --- | --- | --- | --- | --- | --- |
| 1 | Nhận E12 một lần cho P2 | Ghi P2 hoàn tất 3/3, còn 1 pin; giữ thông tin sau nhấn mạnh | Không âm vì P2 đã tắt | Có thể phát một mẫu hoàn tất đã đặc tả trên tay cầm B | Đây là kiện cuối nên dùng kết quả hoàn tất, không phát thêm một tín hiệu nộp riêng |
| 2 | Bỏ bản sao E12 | Không thay kết quả chính hoặc bộ đếm | Không | Không | Cùng định danh và phạm vi đã trình bày; có thể ghi dấu vết kiểm thử riêng |
| 3 | Kết thúc phạm vi Bến/7 | Dựng hướng dẫn của Bản đồ/8, không giữ thông báo cũ như kết quả mới | Hủy tiếng còn sống của phạm vi cũ nếu có | Hủy mẫu còn chạy trên B trước khi đổi ánh xạ | Vòng đời đầu ra phải kết thúc trước khi quyền sử dụng thiết bị thay đổi |
| 4 | Bỏ E13 cũ | Không ghi đè thông tin Bản đồ/8 | Không | Không | Số lớn hơn không làm sự kiện Bến/7 trở thành kết quả của Bản đồ/8 |

Tắt chuyển động nghĩa là không nhích, rung màn hình hay phóng thẻ; không xóa dòng hoàn tất hoặc số pin. Rung vẫn là tùy chọn: lời gọi tới B không chứng minh phần cứng thật có rung. Nếu không có API hoặc người chơi tắt rung, nội dung chữ của bước 1 vẫn hợp lệ. Hủy ở bước 3 là xử lý vòng đời, không phải thưởng hay hoàn tác tài nguyên.

Hai ca nghiệm thu: (a) gửi E12 hai lần, ghi số lượt trình bày và số lượt phát rung: chỉ lượt đầu có thể phát, tổng kiện vẫn đúng 3 và pin vẫn 1; (b) sau chuyển cảnh và đổi chủ tay cầm, gửi E13: không có lần phát mới trên A hoặc B, thông báo Bản đồ/8 không đổi và trạng thái luật trước/sau gọi bộ phản hồi giống hệt. Nếu tự tăng số kiện trong lớp phản hồi, cả hai phép thử đã sai dù giao diện có vẻ hợp lý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nút lún xuống khi nhấn chưa đủ để phát tiếng “đã nhận kiện”?
2. Có thuộc tính màu, chữ và `role="status"` trong HTML đã đủ chứng minh mọi người chơi tiếp nhận được kết quả chưa? Cần phân biệt điều gì?
3. Tại sao không giữ âm của sự kiện bị bỏ khi bộ phát chưa sẵn sàng rồi phát bù ở hành động tiếp theo?
4. Biến `lastPresented` có thay thế được kiểm tra giao dịch lặp và giải quyết mọi luồng mạng tới lệch thứ tự không? Vì sao?
5. Khi kiện cuối vừa được nhận vừa hoàn tất mục tiêu, làm sao phản hồi rõ mà không tạo hai phần thưởng hoặc hai âm tranh nhau?
6. Phát hiện có API rung, gọi thành công hàm phát âm và nhìn thấy thời gian chạy hàm thấp chứng minh được những gì; còn điều gì phải kiểm tra trên thiết bị thật?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nút lún xác nhận lớp giao diện nhận thao tác, không xác nhận đủ pin, đúng phiên hoặc còn được nộp. Chỉ kết quả được luật chấp nhận mới mang ngữ nghĩa nhận kiện; phản hồi nhấn trước đó nên trung tính để không báo thành công sai.
2. Chưa. Màu cần kênh diễn đạt thêm; chữ có thể không đọc được nếu kích thước, tương phản hoặc bố cục chưa phù hợp; thuộc tính ngữ nghĩa chỉ tạo cơ sở cho công nghệ hỗ trợ. Phải tách dữ liệu/ngữ nghĩa trong mã khỏi khả năng nhận biết thực tế, rồi thử phóng chữ, tương phản, điều hướng và trình đọc màn hình khi chúng nằm trong phạm vi hỗ trợ.
3. Âm tới muộn có thể bị gán cho hành động khác hoặc vang sau đổi cảnh, làm sai quan hệ nhân quả. Chính sách nguyên mẫu bỏ âm không đúng thời điểm nhưng vẫn giữ chữ và dữ kiện; nếu sản phẩm muốn có hàng đợi thì phải định nghĩa tuổi thọ, quyền hủy và ngữ cảnh, không mặc định phát bù.
4. Không. Trong ví dụ đồng bộ có thứ tự, nó chỉ chặn trình bày lại số đã thấy trong một phiên. Luật vẫn phải kiểm soát giao dịch lặp riêng; luồng mạng lệch thứ tự hoặc nhiều nguồn có thể cần sắp thứ tự, chờ/bù thiếu hoặc sổ định danh theo phạm vi. Dùng một số cuối cùng có thể bỏ nhầm sự kiện hợp lệ đến sau.
5. Có thể dùng một sự kiện hoàn tất chứa cả kết quả kiện cuối, hoặc hai sự kiện với lớp tổng hợp có chủ sở hữu phản hồi. Dù chọn cách nào, luật chỉ tăng kiện một lần; phần trình bày cập nhật tiến độ và ưu tiên tín hiệu hoàn tất, không chạy lại giao dịch hoặc để nhiều thành phần cùng phát âm toàn cục.
6. Chúng lần lượt chứng minh khả năng phát hiện một giao diện lập trình, kết quả của lời gọi trong điều kiện kiểm tra và chi phí xử lý được đo. Chúng không chứng minh mô-tơ rung, mức nghe phù hợp, khả năng phân biệt tín hiệu hay độ trễ cảm nhận đầu-cuối. Cần thử thiết bị, tùy chọn, trình duyệt và người sử dụng thực; lỗi hoặc thiếu kênh tùy chọn không được làm thay đổi luật.

</details>

## Checklist nghiệm thu phản hồi đa kênh

- [ ] Mỗi tín hiệu kết quả trỏ được tới sự kiện đã xác nhận; tín hiệu nhận thao tác không tự mang nghĩa thành công.
- [ ] Nhãn, số kiện và pin khớp trạng thái luật trong đường đi nộp–từ chối–nạp–hoàn tất.
- [ ] Kết quả nộp thường, nạp, từ chối và hoàn tất có ý nghĩa phân biệt được, không chỉ khác đỏ/xanh.
- [ ] Tắt âm và thiếu API rung không chặn hành động hoặc xóa thông tin thiết yếu đã được cam kết.
- [ ] Bật giảm chuyển động chỉ bỏ chuyển động trang trí, vẫn giữ kết quả, tiến độ và lý do từ chối.
- [ ] Sự kiện trùng và sự kiện thuộc phiên cũ không tăng số lần trình bày hay phát thêm âm/rung.
- [ ] Tắt âm, bắt đầu lại, ẩn trang và rời cảnh hủy đầu ra cũ theo vòng đời đã đặc tả.
- [ ] Kiện cuối chỉ được tính một lần; phản hồi hoàn tất không bị âm nhận kiện riêng che hoặc phát chồng ngoài chủ đích.
- [ ] Khi có nhiều người, danh tính nhận kết quả và ánh xạ thiết bị đầu ra được đối chiếu trước khi phát.
- [ ] Chính sách âm chưa sẵn sàng được kiểm tra: bỏ đúng âm cũ, không phát dồn sau khi bộ phát hoạt động.
- [ ] Báo cáo tách kiểm tra mã/DOM giả lập khỏi kết quả thử trình duyệt, công nghệ hỗ trợ, âm và rung trên phần cứng thật.

## Ghi nhớ khi bàn giao phản hồi

Bàn giao một sự kiện không chỉ là tên file âm hoặc clip hoạt ảnh. Cần có kết quả của luật, thông điệp mà người chơi phải hiểu, đối tượng nhận, quyền tùy chỉnh, vòng đời và điều kiện bỏ qua. Khi một kênh vắng mặt, thông tin thiết yếu phải còn có cách tiếp nhận phù hợp; khi một hiệu ứng hỏng, dữ kiện trò chơi không được hỏng theo.

Hãy kiểm tra hai chiều: **luật đúng có được trình bày đúng không**, và **trình bày có vô tình thay đổi luật không**. Sau đó mới tinh chỉnh độ nổi bật, nhịp và cảm giác. Một hệ thống phản hồi tốt giúp người chơi học mối quan hệ nhân quả, không chỉ làm màn hình nhiều chuyển động hơn.

## Tài liệu tham khảo

- [Microsoft XAG 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues) — hướng dẫn chính thức về biểu đạt tín hiệu bằng nhiều kênh, tránh phụ thuộc riêng màu sắc, hình ảnh hoặc âm thanh; dùng để rà phương án tiếp nhận thông tin thiết yếu.
- [MDN: Web Audio API best practices](https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API/Best_practices) — tra cách tạo/đánh thức audio context từ tương tác người dùng, điều khiển âm lượng và lập lịch tham số; các âm tổng hợp trong bài là lựa chọn minh họa riêng.
- [MDN: Vibration API](https://developer.mozilla.org/en-US/docs/Web/API/Vibration_API) — tra giới hạn hỗ trợ, mẫu rung và cách hủy; không coi việc phát hiện API là bằng chứng thiết bị đã rung thực tế.
- [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion) — tra cách phản ứng với lựa chọn giảm chuyển động của hệ thống, đồng thời giữ thông tin khi bỏ chuyển động trang trí.
