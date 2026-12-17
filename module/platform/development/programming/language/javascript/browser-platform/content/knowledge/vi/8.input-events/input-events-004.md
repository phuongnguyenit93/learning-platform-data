# Pointer Events cho chuột, bút và màn hình cảm ứng

> **Trọng tâm bài học:** Dùng một mô hình Pointer Events để chọn giá trị bằng chuột, bút hoặc cảm ứng, đồng thời phân biệt xem trước, chốt và hủy. **Nguyên tắc cốt lõi:** Chỉ phiên đang giữ đúng pointerId được đổi trạng thái; capture không thay thế quyền cuộn của trình duyệt hay đường điều khiển không cần kéo.

## Mục tiêu học tập

- Phân biệt pointerId, isPrimary, button và buttons bằng các record có dữ kiện xác định.
- Thiết kế chuyển trạng thái xem trước–chốt–hủy với đúng một chủ sở hữu.
- Chọn pointer capture và touch-action theo hai trách nhiệm riêng.
- Tính giá trị 0–100 từ tọa độ viewport và phát hiện hình học không hợp lệ.
- Kiểm chứng kết thúc bình thường, cancel, mất capture và gỡ view bằng đầu ra quan sát được.
- Cung cấp đường dùng bằng bàn phím và bằng một pointer không cần kéo, không thu thập lịch sử đầu vào.

Một thanh chọn vị trí có thể được kéo bằng chuột trên máy tính, bằng ngón tay trên điện thoại hoặc bằng bút trên máy tính bảng. Viết ba bộ xử lý độc lập cho cùng một phép đổi giá trị thường tạo ra ba cách bắt đầu, ba cách hủy và những lỗi chỉ xuất hiện trên một thiết bị.

Pointer Events cung cấp lớp sự kiện chung cho những đầu vào trỏ này. Điều cần thống nhất không chỉ là tên sự kiện: ứng dụng phải biết lượt nào đang sở hữu tương tác, lúc nào chỉ xem trước, lúc nào chốt kết quả và phải làm gì khi trình duyệt lấy lại quyền xử lý cử chỉ.

Bài này xây dựng một vùng chọn ngang có giá trị từ 0 đến 100. Nó chỉ thay đổi dữ liệu cục bộ, không gọi mạng, không lưu lịch sử đường đi và không thu thập đặc điểm thiết bị. Người dùng có thể chọn cùng giá trị bằng điều khiển native và các nút, không bắt buộc phải kéo.

## 1. Một lớp sự kiện chung, không phải một thiết bị duy nhất

`PointerEvent` kế thừa các thông tin quen thuộc của sự kiện chuột và bổ sung dữ liệu về pointer. Chuột, đầu bút và mỗi điểm chạm có thể tham gia cùng một nhóm handler. Điều này không làm chúng có cùng khả năng: chuột có hover, nhiều màn hình cảm ứng không có; bút có thể báo lực nhấn, nhưng ứng dụng không được mặc định mọi thiết bị đều cung cấp dữ liệu giàu như nhau.

Nên tách hai tầng:

- **Tầng đầu vào:** nhận ID, tọa độ, trạng thái tiếp xúc và tín hiệu kết thúc.
- **Tầng nghiệp vụ:** chọn giá trị, xem trước, xác nhận hoặc hoàn tác.

Hàm nghiệp vụ không cần biết giá trị được chọn bằng chuột hay bút nếu yêu cầu của nó chỉ là một số trong khoảng cho phép. [MDN: Pointer events](https://developer.mozilla.org/en-US/docs/Web/API/Pointer_events)

Đừng chọn loại sự kiện dựa vào kích thước màn hình hay giả định “thiết bị này chỉ dùng cảm ứng”. Một máy có thể đồng thời có trackpad, màn hình cảm ứng và bút. `pointerType` mô tả pointer của sự kiện đang xử lý, không phải bản phân loại cố định của cả máy.

Các giá trị thông dụng của `pointerType` là `"mouse"`, `"pen"` và `"touch"`; vẫn phải có hành vi hợp lệ nếu giá trị không nằm trong ba nhãn này. Trong bài mẫu, loại pointer chỉ được dùng cho nhãn thông báo ngắn, không quyết định quyền sử dụng tính năng. [MDN: PointerEvent](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent)

### Chọn sự kiện theo ý nghĩa

| Nhu cầu | Điểm bắt đầu phù hợp |
| --- | --- |
| Kích hoạt một nút Lưu, Mở hoặc Đóng | `click` trên `button` native |
| Theo dõi vị trí khi đang chọn hoặc kéo | `pointerdown`, `pointermove`, `pointerup`, kèm đường hủy |
| Thay đổi giá trị bằng bàn phím | Điều khiển native như `input type="range"`, hoặc một hợp đồng bàn phím riêng đúng ngữ nghĩa |
| Xử lý thay đổi dữ liệu biểu mẫu | `input` hoặc `change` theo yêu cầu |

Không thay mọi `click` bằng `pointerdown`. Nếu hành động chỉ là kích hoạt một nút, `click` còn phục vụ đường sử dụng bàn phím. Bộ xử lý pointer cấp thấp được thêm vì cần theo dõi một tương tác liên tục, không phải để tự xây lại mọi điều khiển trình duyệt.

## 2. Đọc đúng những trường cần thiết

Một handler không cần dùng toàn bộ dữ liệu thiết bị. Bắt đầu bằng bộ thông tin nhỏ phục vụ thuật toán:

| Trường | Câu hỏi nó trả lời | Điều không nên suy ra |
| --- | --- | --- |
| `pointerId` | Sự kiện này thuộc pointer nào trong các pointer đang xét? | Danh tính lâu dài của người hoặc thiết bị |
| `pointerType` | Loại đầu vào trỏ được báo cho lượt này là gì? | Máy chỉ hỗ trợ một cách nhập |
| `isPrimary` | Đây có phải pointer chính của loại đầu vào ấy? | Chỉ có một pointer chính trên toàn hệ thống |
| `clientX`, `clientY` | Vị trí theo hệ tọa độ viewport là bao nhiêu? | Tọa độ đã nằm trong phần tử hoặc trong pixel bitmap |
| `button` | Nút hoặc tiếp xúc nào thay đổi ở sự kiện này? | Toàn bộ các nút đang được giữ |
| `buttons` | Những nút nào đang ở trạng thái nhấn? | Một số thứ tự nút đơn lẻ |
| `pressure` | Mức lực chuẩn hóa được nền tảng báo là bao nhiêu? | Thiết bị chắc chắn có cảm biến lực chính xác |
| `width`, `height` | Kích thước vùng tiếp xúc theo CSS pixel được báo là bao nhiêu? | Kích thước vật lý thật của ngón tay |

`pointerId` là khóa ghép các sự kiện của pointer, không phải mã hồ sơ. Không giả định ID bắt đầu từ 1, tăng liên tục hoặc luôn dùng một hằng số cho chuột. Ví dụ chỉ giữ ID trong thời gian tương tác đang hoạt động, rồi bỏ. [MDN: pointerId](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/pointerId)

`isPrimary` được xét theo từng loại pointer. Chuột chính và một điểm chạm chính có thể cùng tồn tại. Vì vậy, kiểm tra `isPrimary` không thay cho biến khóa tương tác của ứng dụng. Nếu một thanh chọn chỉ nhận một lượt tại một thời điểm, cần thêm điều kiện `active === null`. [MDN: isPrimary](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/isPrimary)

### Phân biệt button và buttons

Ở thao tác bắt đầu thông thường bằng nút chính hoặc tiếp xúc đầu bút/ngón tay, `button` bằng 0. Trong lúc di chuyển mà trạng thái nút không đổi, `button` của Pointer Event có thể bằng -1. Vì vậy mã sau không phải cách kiểm tra đang giữ nút chính trong `pointermove`:

```js
function notEnoughForDragging(event) {
  // Sai nếu dùng điều kiện này để quyết định mọi lần đang kéo.
  return event.button === 0;
}

function primaryContactIsHeld(event) {
  // buttons là bitmask; bit 1 biểu thị nút/tiếp xúc chính.
  return (event.buttons & 1) !== 0;
}
```

`buttons === 1` chỉ đúng khi duy nhất bit đó đang bật. Biểu thức `(buttons & 1) !== 0` vẫn nhận trường hợp nút chính được giữ cùng một nút khác. Chính sách của bài mẫu là bắt đầu bằng tiếp xúc chính và hủy nếu bit ấy biến mất trong lúc xử lý move. Nó không hỗ trợ chế độ vẽ bằng tẩy bút.

Với chuột, `pointerdown` xảy ra khi chuyển từ không giữ nút nào sang giữ ít nhất một nút; `pointerup` khi chuyển về không giữ nút nào. Bấm thêm hoặc thả bớt trong một tổ hợp nút không nhất thiết tạo thêm cặp down/up tương ứng như mô hình sự kiện chuột. Đó là lý do cần kiểm tra `buttons`, không chỉ chờ `pointerup`. [W3C: Button states](https://www.w3.org/TR/pointerevents3/#button-states)

### Dữ liệu bút là tùy chọn của trải nghiệm

`pressure` nằm trong khoảng chuẩn hóa từ 0 đến 1. Thiết bị không có cảm biến lực có thể báo giá trị quy ước khi đang hoạt động; một số đọc khác 0 không chứng minh đã đo được lực vật lý. Nếu làm công cụ vẽ, hãy có độ dày nét mặc định dùng được ngay cả khi dữ liệu lực không hữu ích. Bài chọn vị trí không cần đọc lực hoặc góc bút. [MDN: pressure](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/pressure)

## 3. Thiết kế vòng đời trước khi cập nhật giao diện

Một tương tác đơn giản vẫn có ít nhất ba kết quả: thành công, bị hủy và bị thành phần chủ sở hữu chấm dứt.

Sơ đồ dưới mô tả **chính sách của demo**, không khẳng định mọi thiết bị phát cùng số lượng move. Một lượt không được tự chuyển từ nhánh hủy sang chốt chỉ vì một up đến muộn.

```mermaid
flowchart TD
    A["Down hợp lệ trên track khi chưa có phiên"] --> B["Giữ đúng pointerId và yêu cầu capture"]
    B --> C{"Capture được giữ?"}
    C -->|Không| X["Bỏ phiên và giữ committed"]
    C -->|Có| D["Tính preview từ hình học hiện tại"]
    D --> E{"Tín hiệu tiếp theo của đúng ID?"}
    E -->|Move hợp lệ| F["Đổi preview và xếp tối đa một frame"]
    F --> E
    E -->|Up hợp lệ| G["Đọc vị trí cuối rồi chép vào committed"]
    E -->|Cancel, lost hoặc gián đoạn| X
    E -->|Hình học sai hoặc mất tiếp xúc chính| X
    G --> H["Xóa active và hủy frame đang chờ"]
    X --> H
    H --> I["Thả capture nếu còn, render trạng thái nghỉ"]
    J["Nút hoặc range native"] --> K["Kết thúc phiên cũ rồi áp dụng giá trị"]
    K --> I
    L["Chủ sở hữu dispose"] --> X
    L --> M["Abort listener, hủy frame và khóa điều khiển"]
```


| Tín hiệu | Cách dùng trong bài mẫu |
| --- | --- |
| `pointerdown` hợp lệ | Tạo một phiên, giữ ID và bắt đầu xem trước |
| `pointermove` đúng ID | Tính giá trị xem trước mới nhất |
| `pointerup` đúng ID | Đọc vị trí cuối và chốt giá trị |
| `pointercancel` đúng ID | Bỏ xem trước, giữ giá trị đã chốt |
| `lostpointercapture` khi phiên còn hoạt động | Hủy phiên vì không còn đường nhận sự kiện như đã thiết kế |
| Escape ở vùng đang giữ focus | Người dùng chủ động hủy |
| Cửa sổ mất focus hoặc tài liệu bị ẩn | Chính sách bảo thủ: hủy phần đang xem trước |
| Chủ sở hữu gỡ demo | Hủy phiên, frame và listener thuộc demo |

Không coi `pointercancel` là `pointerup` có tên khác. Trình duyệt có thể hủy luồng khi bắt đầu cuộn/zoom, khi môi trường nhập bị gián đoạn hoặc khi không thể tiếp tục cung cấp luồng pointer đó. Tín hiệu này yêu cầu ứng dụng kết thúc phần đang dang dở, không tự động xác nhận ý định chọn giá trị. [MDN: pointercancel](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event)

`pointerout` và `pointerleave` mô tả ranh giới, không phải chứng nhận nút đã được thả. Một pointer còn nhấn có thể đi ra ngoài phần tử; ngược lại, thiết bị không hover có thể phát các sự kiện rời ranh giới sau khi kết thúc tiếp xúc. Không dùng chúng làm tín hiệu duy nhất để chốt dữ liệu.

Hai biến riêng giúp tránh nhầm:

- `committed`: giá trị người dùng đã chốt.
- `preview`: giá trị đang thử, có thể bị bỏ.

Trong khi đang kéo từ 40 sang 80, giao diện có thể vẽ mốc tại 80 nhưng dữ liệu đã chốt vẫn là 40. Nếu có cancel thì trả về 40; nếu up hợp lệ thì đổi giá trị đã chốt thành vị trí cuối. Đây là chính sách ứng dụng của ví dụ, không phải hành vi tự động do Pointer Events lưu hộ.

## 4. Pointer capture và touch-action giải quyết hai vấn đề khác nhau

### Giữ nơi nhận sự kiện cho đúng pointer

`element.setPointerCapture(pointerId)` đặt phần tử nhận các sự kiện pointer tiếp theo của ID đó thay cho việc chọn đích hoàn toàn theo vị trí hit-test thông thường. Nó hữu ích khi người dùng kéo ra ngoài vùng nhỏ nhưng ứng dụng vẫn phải nhận move và kết thúc.

Pointer capture:

- Có phạm vi theo ID được truyền.
- Không có nghĩa giữ focus bàn phím.
- Không phải tùy chọn `capture: true` của `addEventListener`.
- Không khóa con trỏ vào một khu vực.
- Không bảo đảm sẽ không có `pointercancel`.

`setPointerCapture()` có thể thất bại, ví dụ ID không còn tương ứng pointer hoạt động. Bài mẫu thử giữ capture ngay trong down hợp lệ; nếu không giữ được, nó hủy phần đang thử thay vì âm thầm chạy với một hợp đồng nhận sự kiện khác. [MDN: setPointerCapture](https://developer.mozilla.org/en-US/docs/Web/API/Element/setPointerCapture)

Một số đầu vào thao tác trực tiếp có implicit pointer capture. Không vì thử trên điện thoại thấy kéo ngoài vẫn chạy mà kết luận mọi đầu vào tự có hành vi giống nhau. Lời gọi tường minh trong ví dụ làm chính sách rõ cho các loại đầu vào được hỗ trợ.

Sau up hoặc cancel, trình duyệt giải phóng capture theo vòng đời nền tảng. Khi ứng dụng tự kết thúc sớm, nó có thể giải phóng bằng `releasePointerCapture()`. Sự kiện `lostpointercapture` cũng xảy ra sau kết thúc bình thường; handler phải biết phiên đã được xử lý hay chưa, tránh hoàn tác một kết quả vừa chốt. [MDN: lostpointercapture](https://developer.mozilla.org/en-US/docs/Web/API/Element/lostpointercapture_event)

Trong mã dưới đây, `active = null` được gán **trước** khi giải phóng capture. Nếu thông báo mất capture được giao sau đó, handler không còn phiên để hủy thêm.

### Khai báo quyền cuộn và zoom

`touch-action` cho trình duyệt biết những thao tác trực tiếp nào được phép trên vùng tương tác. Với thanh chọn ngang, bài dùng:

```css
#track {
  touch-action: pan-y pinch-zoom;
}
```

Ý định là dành thao tác ngang cho ví dụ nhưng vẫn cho phép cuộn dọc và pinch zoom. Nếu trình duyệt chọn xử lý một cử chỉ được phép, luồng pointer của ứng dụng có thể kết thúc bằng cancel. Điều này là một đường đi hợp lệ, không phải lý do “bắt” lại quyền cuộn.

Giá trị của các phần tử tổ tiên cũng tham gia quyết định. Thay `touch-action` sau khi cử chỉ đã bắt đầu không phải cách điều chỉnh lại cử chỉ hiện hành. Kiểm tra CSS của vùng chứa khi tích hợp, không chỉ CSS của chính track. [MDN: touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action)

Không thêm `touch-action: none` cho toàn trang để làm cho demo có vẻ dễ điều khiển. Nó có thể loại bỏ hành vi zoom quan trọng đối với người dùng. Cũng đừng coi `preventDefault()` trong một handler pointer bất kỳ là thay thế đầy đủ cho khai báo này.

## 5. Đổi tọa độ mà không trộn hệ quy chiếu

`clientX` và `getBoundingClientRect().left` cùng lấy viewport làm mốc. Trong một vùng ngang không có transform, phần trăm vị trí được tính bằng:

```js
function toPercent(clientX, rect) {
  if (
    !Number.isFinite(clientX) ||
    !Number.isFinite(rect.left) ||
    !Number.isFinite(rect.width) ||
    rect.width <= 0
  ) {
    return null;
  }

  const ratio = (clientX - rect.left) / rect.width;
  return Math.round(Math.max(0, Math.min(1, ratio)) * 100);
}
```

Ví dụ dữ kiện độc lập: track bắt đầu tại `left = 100`, rộng `400` CSS pixel.

| clientX | Tỷ lệ chưa giới hạn | Kết quả |
| --- | --- | --- |
| 100 | 0 | 0 |
| 200 | 0.25 | 25 |
| 300 | 0.5 | 50 |
| 500 | 1 | 100 |
| 560 | 1.15 | 100 |

Giới hạn về 0–100 là quyết định của thanh chọn: kéo quá mép vẫn chọn mép gần nhất. Nó không có nghĩa pointer vẫn nằm trong track.

`getBoundingClientRect()` trả về hình chữ nhật bao gồm border/padding và vị trí thay đổi khi trang cuộn. Bài mẫu đặt track không có border/padding, dùng outline để trang trí; nhờ đó hình chữ nhật được đo cũng là vùng ngang đang ánh xạ. Nó đo lại khi nhận mẫu mới thay vì giữ mãi một `left` từ lần tải trang. [MDN: getBoundingClientRect](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect)

Phép tính này không phải công thức tổng quát cho mọi hệ tọa độ:

- Không lấy `pageX` trừ một `left` theo viewport.
- Không lấy `offsetX` làm tọa độ của một root bất kỳ khi target có thể là phần tử con.
- Nếu xoay hoặc nghiêng track bằng CSS transform, phải có phép ánh xạ phù hợp thay vì coi bounding rectangle là trục tương tác.
- Nếu vẽ trên canvas, còn phải xét quan hệ CSS pixel với kích thước bitmap; bài này không dùng canvas.
- Nếu hướng tăng là phải sang trái theo nghiệp vụ, cần đổi tỷ lệ một cách tường minh. Ví dụ cố định trục ngang vật lý từ trái sang phải.

Chiều rộng bằng 0 là đầu vào không hợp lệ để chia. Thay vì ghi `NaN` vào trạng thái, mã trả `null` và hủy phiên đang thử.

## 6. Ví dụ hoàn chỉnh: chọn một mốc ngang bằng ba loại đầu vào

### Phạm vi và cách chạy

Tạo một file `pointer-demo.html`, chép nguyên nội dung sau và mở trong trình duyệt hiện đại có JavaScript. Không cần tài khoản, thư viện, tài nguyên mạng hay lưu trữ.

Dữ kiện ban đầu:

- Giá trị đã chốt bằng 40.
- Nhận tối đa một pointer của vùng demo tại một thời điểm.
- Chỉ bắt đầu từ pointer chính và nút/tiếp xúc chính.
- Down/move chỉ đổi xem trước; up chốt tại vị trí cuối.
- Cancel, mất capture ngoài dự kiến, Escape hoặc gián đoạn hiển thị bỏ phần xem trước.
- Nút giảm/tăng, nút về 40 và thanh range native luôn có đường sử dụng riêng.
- “Gỡ demo” kết thúc hành vi, không xóa nội dung HTML và không xóa file.

Đây là **thanh thử ánh xạ vị trí**, không phải mẫu thay thế toàn bộ `input type="range"` bằng một custom slider. Điều khiển range native là đường chỉnh giá trị bằng bàn phím; các nút giảm/tăng cũng cho đường thao tác không cần kéo.

### Hợp đồng đầu vào và đầu ra để nghiệm thu

Với phép thử logic cố định track tại left 100, width 400 CSS pixel, mỗi hàng dưới là **một ca mới**, khởi đầu committed = preview = 40. Các mốc tọa độ phục vụ tính toán; khi thử trình duyệt thật phải đo lại rect, không lấy số này làm vị trí màn hình cố định.

| Đầu vào / đường đi | Đầu ra bắt buộc |
| --- | --- |
| Down ID 12 tại clientX 180, tiếp xúc chính | active giữ ID 12, committed 40, preview 20 |
| Sau down trên, move ID 12 tại 360 rồi up tại 392 | Move chỉ thử 65; up chốt 73 và không còn phiên |
| Sau down trên, move tới 360 rồi cancel ID 12 | Bỏ preview 65, cả hai giá trị trở lại 40 |
| Trong phiên 12, pointer chính loại khác có ID 29 gửi move/up | Không đổi preview, committed hoặc ID sở hữu |
| Yêu cầu capture ném lỗi hoặc không giữ được | Không tiếp tục một phiên thiếu hợp đồng nhận; giá trị vẫn 40 |
| Rect có width 0 khi move của phiên tới | Hủy phiên, giữ 40; không render NaN |
| Kích hoạt Tăng 10 hai lần, không có lượt kéo | committed và preview bằng 60 |
| Chủ sở hữu dispose trong lúc có preview/frame chờ | Giữ committed, không còn phiên/frame/listener thuộc instance |

**Biên capture:** hasPointerCapture có thể báo true ngay sau yêu cầu, trước gotpointercapture; demo kiểm tra quyền đang chờ ấy, không chờ một event khác rồi mới ghi active. **Biên hình học:** ví dụ đo lại rect cho từng mẫu; nếu bố cục thay đổi giữa lượt thì cùng tọa độ viewport có thể ra tỷ lệ khác. Sản phẩm cần giữ mốc hình học cố định hoặc hủy khi layout đổi phải định nghĩa chính sách riêng, không suy ra demo đang làm điều đó.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử Pointer Events theo một phiên</title>
  <style>
    body {
      font: 1rem/1.55 system-ui, sans-serif;
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem 4rem;
      color: #172033;
      background: #fff;
    }
    button, input { font: inherit; }
    button {
      min-height: 2.75rem;
      padding: .45rem .8rem;
      margin: .2rem;
    }
    .track-wrap { padding: 1rem; }
    #track {
      position: relative;
      height: 6rem;
      width: 100%;
      padding: 0;
      border: 0;
      outline: 2px solid #49637e;
      background: linear-gradient(90deg, #eef5ff, #c6e3ff);
      touch-action: pan-y pinch-zoom;
      user-select: none;
      cursor: ew-resize;
    }
    #track:focus-visible {
      outline: 4px solid #8a3700;
      outline-offset: 4px;
    }
    #marker {
      position: absolute;
      left: 40%;
      top: 0;
      width: .65rem;
      height: 100%;
      background: #173f77;
      transform: translateX(-50%);
      pointer-events: none;
    }
    #track[data-active="true"] { background: #fff1bd; }
    #track[aria-disabled="true"] {
      opacity: .65;
      cursor: default;
      touch-action: auto;
    }
    #range { width: min(100%, 30rem); }
    #readout { font-variant-numeric: tabular-nums; }
  </style>
</head>
<body>
  <h1>Chọn mốc 0–100</h1>
  <p id="help">
    Nhấn rồi kéo ngang và thả để chốt. Escape hủy khi vùng kéo giữ focus.
    Vuốt dọc và pinch zoom được dành cho trình duyệt.
    Bạn cũng có thể dùng các nút hoặc thanh giá trị native bên dưới.
  </p>

  <section id="demo" aria-label="Thử chọn mốc">
    <div class="track-wrap">
      <div id="track" tabindex="0" role="group"
           aria-label="Vùng thử chọn mốc bằng pointer"
           aria-describedby="help">
        <span id="marker" aria-hidden="true"></span>
      </div>
    </div>
    <p id="readout">Đã chốt: 40; đang xem: 40.</p>
    <p>
      <label for="range">Giá trị bằng điều khiển native:</label><br>
      <input id="range" type="range" min="0" max="100" step="1" value="40">
    </p>
    <p>
      <button id="minus" type="button">Giảm 10</button>
      <button id="plus" type="button">Tăng 10</button>
      <button id="reset" type="button">Về 40</button>
      <button id="stop" type="button">Gỡ demo</button>
    </p>
    <p id="status" role="status">Sẵn sàng.</p>
  </section>

  <script>
    (() => {
      const root = document.querySelector("#demo");
      const track = root.querySelector("#track");
      const marker = root.querySelector("#marker");
      const readout = root.querySelector("#readout");
      const range = root.querySelector("#range");
      const minus = root.querySelector("#minus");
      const plus = root.querySelector("#plus");
      const reset = root.querySelector("#reset");
      const stop = root.querySelector("#stop");
      const status = root.querySelector("#status");
      const lifetime = new AbortController();
      const options = { signal: lifetime.signal };

      let committed = 40;
      let preview = 40;
      let active = null;
      let frame = null;
      let disposed = false;

      const clamp = value => Math.max(0, Math.min(100, Math.round(value)));

      function toPercent(clientX, rect) {
        if (
          !Number.isFinite(clientX) ||
          !Number.isFinite(rect.left) ||
          !Number.isFinite(rect.width) ||
          rect.width <= 0
        ) {
          return null;
        }
        return clamp(((clientX - rect.left) / rect.width) * 100);
      }

      function valueAt(event) {
        return toPercent(event.clientX, track.getBoundingClientRect());
      }

      function render() {
        marker.style.left = preview + "%";
        track.dataset.active = String(active !== null);
        readout.textContent =
          "Đã chốt: " + committed + "; đang xem: " + preview + ".";
        range.value = String(preview);
      }

      function cancelFrame() {
        if (frame !== null) {
          cancelAnimationFrame(frame);
          frame = null;
        }
      }

      function scheduleRender() {
        if (frame !== null) return;
        frame = requestAnimationFrame(() => {
          frame = null;
          if (!disposed) render();
        });
      }

      function release(id) {
        try {
          if (track.hasPointerCapture(id)) track.releasePointerCapture(id);
        } catch {
          // Pointer có thể đã kết thúc; quyền phiên vẫn được thu hồi.
        }
      }

      function endSession(accept, message) {
        const session = active;
        if (session === null) return;
        active = null;
        cancelFrame();
        if (accept) committed = preview;
        else preview = committed;
        release(session.id);
        render();
        status.textContent = message + " Giá trị đã chốt: " + committed + ".";
      }

      function matches(event) {
        return !disposed && active !== null && event.pointerId === active.id;
      }

      function onDown(event) {
        if (!pointerReady || disposed || active !== null || !event.isPrimary || event.button !== 0) {
          return;
        }
        const value = valueAt(event);
        if (value === null) {
          status.textContent = "Vùng chọn chưa có kích thước hợp lệ.";
          return;
        }

        active = { id: event.pointerId };
        try {
          track.setPointerCapture(event.pointerId);
          if (!track.hasPointerCapture(event.pointerId)) {
            throw new Error("Không giữ được pointer capture");
          }
        } catch {
          endSession(false, "Không bắt đầu được phiên pointer.");
          return;
        }

        track.focus({ preventScroll: true });
        preview = value;
        render();
        const label = ["mouse", "pen", "touch"].includes(event.pointerType)
          ? event.pointerType
          : "pointer khác";
        status.textContent = "Đang xem trước bằng " + label + "; chưa chốt.";
      }

      function onMove(event) {
        if (!matches(event)) return;
        if ((event.buttons & 1) === 0) {
          endSession(false, "Tiếp xúc chính đã kết thúc ngoài đường chốt.");
          return;
        }
        const value = valueAt(event);
        if (value === null) {
          endSession(false, "Kích thước vùng chọn không còn hợp lệ.");
          return;
        }
        preview = value;
        scheduleRender();
      }

      function onUp(event) {
        if (!matches(event)) return;
        const value = valueAt(event);
        if (value === null) {
          endSession(false, "Không đọc được vị trí cuối.");
          return;
        }
        preview = value;
        endSession(true, "Đã chốt từ vị trí thả.");
      }

      function onCancel(event) {
        if (matches(event)) endSession(false, "Trình duyệt đã hủy lượt pointer.");
      }

      function onLostCapture(event) {
        if (matches(event)) endSession(false, "Đã mất pointer capture giữa phiên.");
      }

      function applyValue(value, message) {
        if (disposed || !Number.isFinite(value)) return;
        endSession(false, "Bỏ phần xem trước để dùng điều khiển khác.");
        committed = clamp(value);
        preview = committed;
        render();
        status.textContent = message + " Giá trị đã chốt: " + committed + ".";
      }

      track.addEventListener("pointerdown", onDown, options);
      track.addEventListener("pointermove", onMove, options);
      track.addEventListener("pointerup", onUp, options);
      track.addEventListener("pointercancel", onCancel, options);
      track.addEventListener("lostpointercapture", onLostCapture, options);
      track.addEventListener("keydown", event => {
        if (event.key === "Escape" && active !== null) {
          event.preventDefault();
          endSession(false, "Bạn đã hủy phần xem trước.");
        }
      }, options);

      range.addEventListener("input", () => {
        applyValue(Number(range.value), "Đã chọn bằng điều khiển native.");
      }, options);
      minus.addEventListener("click", () => {
        applyValue(committed - 10, "Đã giảm.");
      }, options);
      plus.addEventListener("click", () => {
        applyValue(committed + 10, "Đã tăng.");
      }, options);
      reset.addEventListener("click", () => {
        applyValue(40, "Đã trở về mốc ban đầu.");
      }, options);

      window.addEventListener("blur", () => {
        endSession(false, "Cửa sổ mất focus; đã hủy phần xem trước.");
      }, options);
      document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
          endSession(false, "Trang bị ẩn; đã hủy phần xem trước.");
        }
      }, options);
      window.addEventListener("pagehide", () => {
        endSession(false, "Trang chuyển đi; đã hủy phần xem trước.");
      }, options);

      function dispose() {
        if (disposed) return;
        endSession(false, "Đã hủy phiên trước khi gỡ.");
        disposed = true;
        cancelFrame();
        lifetime.abort();
        for (const control of [range, minus, plus, reset, stop]) {
          control.disabled = true;
        }
        track.removeAttribute("tabindex");
        track.setAttribute("aria-disabled", "true");
        status.textContent = "Đã gỡ demo; giữ giá trị " + committed + ".";
      }

      stop.addEventListener("click", dispose, options);
      const pointerReady =
        "PointerEvent" in window &&
        typeof track.setPointerCapture === "function" &&
        typeof track.hasPointerCapture === "function" &&
        typeof track.releasePointerCapture === "function";

      if (!pointerReady) {
        track.removeAttribute("tabindex");
        track.setAttribute("aria-disabled", "true");
        status.textContent =
          "Không có đường Pointer Events đầy đủ; hãy dùng các điều khiển native.";
      }
      render();
    })();
  </script>
</body>
</html>
```

### Những quyết định quan trọng trong mã

**Một khóa ứng dụng bên cạnh isPrimary.** `active` nhận đúng một ID. Pointer thứ hai không được đổi ID đang giữ dù nó là pointer chính của một loại khác. Mọi move, up, cancel và mất capture đều phải qua `matches()`.

**Chốt dữ liệu không phụ thuộc frame kế tiếp.** Move lưu `preview` ngay, frame chỉ vẽ. Up lại đọc vị trí cuối, hủy frame đang chờ rồi chốt và render ngay. Vì vậy thả nhanh giữa hai frame không làm dữ liệu bị chốt tại vị trí cũ chỉ vì màn hình chưa kịp vẽ.

**Hủy là một đường riêng.** Cancel không dùng tọa độ cuối để chốt. `endSession(false, ...)` lấy lại giá trị đã chốt và xóa phiên trước khi thả capture. Thông báo mất capture sau kết thúc bình thường bị bỏ vì không còn phiên khớp.

**Giữ native cho tác vụ rời rạc.** Ba nút thay đổi giá trị dùng `click`, không dùng pointerdown. Range dùng `input`. Cùng một `applyValue()` giữ giới hạn và kết thúc phần xem trước còn dang dở trước khi dùng điều khiển khác. Không có callback click trên track để vô tình chốt lần hai sau up.

**Giới hạn CSS có chủ đích.** Chỉ track có `user-select: none` và `touch-action` riêng. Nội dung hướng dẫn vẫn chọn được. Phần tử marker không nhận hit-test; nó chỉ minh họa giá trị. Vùng focus có outline rõ, không bị giấu để làm giao diện trông sạch hơn.

**Vòng đời của tài liệu khác vòng đời một phiên.** Pagehide chỉ hủy phiên, không abort toàn bộ listener; tài liệu có thể được khôi phục và tiếp tục dùng các điều khiển. Gỡ demo mới abort lifetime. Nếu đưa vào một router, chủ sở hữu view phải gọi logic dispose tương đương khi tháo view; đừng chỉ remove node rồi hy vọng mọi listener Window/Document tự biến mất.

### Đường thiếu hỗ trợ

Kiểm tra tính năng không phải giấy bảo đảm cho mọi tổ hợp phần cứng. Nhánh thiếu API trong bài giữ range và các nút thay vì đưa thêm mouse/touch fallback cạnh Pointer Events.

Trong thiết kế sản phẩm, chỉ gắn bộ handler pointer khi những API bắt buộc sẵn có; phần rời rạc phải hoạt động độc lập. Mã ví dụ vẫn gắn các listener tên pointer nhưng onDown kiểm tra pointerReady trước khi bắt đầu; nhánh thiếu API thông báo rõ và bỏ track khỏi thứ tự focus. Các điều khiển khác không phụ thuộc việc track nhận sự kiện.

## 7. Kiểm thử bằng những đường kết thúc khác nhau

Mỗi ca dưới đây bắt đầu bằng tải lại trang, trừ khi nêu rõ tiếp tục trong cùng ca. Các giá trị phần trăm là vị trí theo track; không cần giả định chiều rộng màn hình cụ thể.

| Ca | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Khởi tạo | Chưa tương tác | Đã chốt 40, đang xem 40 |
| Chốt bằng pointer | Nhấn gần 20%, kéo tới gần 70%, thả | Trong lúc giữ, đã chốt còn 40; sau thả cả hai gần 70 |
| Kéo quá mép | Kéo sang ngoài mép phải rồi thả | Nếu luồng tiếp tục đến up, kết quả 100; không có số lớn hơn 100 |
| Hủy chủ động | Giữ tại gần 80%, nhấn Escape khi track đang focus | Trở lại 40; thả sau đó không chốt lại |
| Cuộn dọc bằng cảm ứng | Bắt đầu trên vùng track rồi thực hiện cử chỉ cuộn dọc | Khi trình duyệt nhận cử chỉ và cancel, bỏ xem trước; không coi đó là chọn thành công |
| Mất focus | Đang thử thì chuyển sang cửa sổ khác | Phiên bị hủy theo chính sách của demo |
| Thêm điểm chạm | Khi một điểm đang giữ phiên, thêm điểm khác | Điểm khác không thay ID sở hữu; pinch zoom vẫn có thể khiến nền tảng hủy luồng |
| Điều khiển khác | Bấm Tăng 10 từ trạng thái ban đầu | Đã chốt 50; không cần có pointer session |
| Bàn phím | Tab tới range rồi dùng phím điều chỉnh native | Giá trị thay đổi theo range; không phải mô phỏng pointer |
| Gỡ | Bấm Gỡ demo | Các điều khiển bị vô hiệu hóa; không nhận lượt mới |

Không đặt yêu cầu “mọi lần vuốt dọc phải có chính xác từng sự kiện theo cùng một thứ tự trên mọi máy”. Nhận dạng cử chỉ, cách báo hover và khả năng phần cứng phụ thuộc nền tảng. Tiêu chí ứng dụng cần giữ là: nếu bị cancel hoặc chấm dứt thì không còn phiên bị kẹt, và không chốt dữ liệu từ một lượt đã bị bỏ.

Để kiểm tra riêng đường mất capture, có thể viết bộ kiểm thử gọi hàm xử lý với trạng thái giả lập có ID đang hoạt động. Phép thử logic đó xác minh việc hoàn tác, không chứng minh trình duyệt đã thực sự chuyển capture. Tương tự, tự phát một `PointerEvent` không tạo một pointer vật lý đang hoạt động để `setPointerCapture()` nhận như thao tác thật.

Kiểm thử thực tế cần thiết bị hoặc môi trường nhập phù hợp:

- Chuột: bắt đầu, ra mép, tổ hợp nút và mất focus.
- Cảm ứng: cuộn dọc, hai điểm chạm, gián đoạn và khả năng zoom.
- Bút nếu có: tiếp xúc thông thường, hover nếu thiết bị hỗ trợ và kết thúc tiếp xúc.
- Bàn phím: range và các nút vẫn dùng được, focus có thể rời demo.
- Trình đọc màn hình: tên điều khiển, trạng thái chốt/hủy và tránh đọc lại mọi chuyển động.

Không tuyên bố đã kiểm thử cảm ứng chỉ vì cửa sổ giả lập có kích thước điện thoại.

## 8. Chỉ vẽ thứ cần thiết trong move

Move có thể đến thường xuyên; không nên gửi yêu cầu mạng, tạo một hàng DOM mới hoặc đọc toàn bộ bố cục ứng dụng cho mỗi mẫu. Bài mẫu chỉ lưu số phần trăm cuối và xếp tối đa một frame cập nhật.

`requestAnimationFrame()` là lịch vẽ một lần, không phải hẹn giờ đảm bảo đúng một số mili giây. Nhiều callback move trước frame dùng chung một lượt render. Khi kết thúc, mã hủy frame và vẽ trạng thái cuối trực tiếp. [MDN: requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame)

Đối với thanh chọn, mẫu cuối thường đủ. Đối với công cụ vẽ nét tự do, bỏ mọi mẫu trung gian có thể làm nét kém mượt. `getCoalescedEvents()` cho phép lấy các mẫu được gộp ở môi trường hỗ trợ; cần kiểm tra API và có phương án dùng sự kiện hiện tại khi không có. Không vừa xử lý toàn bộ danh sách gộp vừa thêm cùng mẫu lần nữa một cách vô tình. [MDN: getCoalescedEvents](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/getCoalescedEvents)

Hai bài toán này không cần cùng cách lưu:

- Chọn vị trí: một số mới nhất là đủ để vẽ.
- Vẽ nét: có thể cần một đoạn mẫu theo thứ tự để dựng đường.
- Xác nhận một tác vụ: cần kết quả nghiệp vụ, không cần giữ toàn bộ Event.

Không lưu Event hoặc các đặc điểm bút vào một nhật ký không giới hạn. Nếu chỉ cần mốc 0–100, lưu mốc đó. Việc thống nhất nhiều đầu vào không đòi hỏi nhận diện người dùng bằng đầu vào.

## 9. Khả năng tiếp cận là một đường sử dụng, không phải một thuộc tính thêm sau

Một chức năng có đường kéo cần xét cách thực hiện không phải kéo. Trong ví dụ, nút Giảm/Tăng làm cùng phép đổi giá trị bằng lần kích hoạt đơn; range phục vụ cách điều chỉnh quen thuộc, đặc biệt bằng bàn phím. Không bắt người dùng phải giữ chính xác một điểm nhỏ để dùng tính năng. [W3C WAI: Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)

Tách xem trước và chốt giúp người dùng sửa ý định trước khi hoàn tất. Escape hoặc gián đoạn có đường quay lại. Trong ứng dụng thật, thao tác quan trọng còn có thể cần Undo rõ ràng sau khi đã hoàn tất; đừng đổi một bài thử kéo thành hành động xóa không thể phục hồi ngay tại down. [W3C WAI: Pointer Cancellation](https://www.w3.org/WAI/WCAG22/Understanding/pointer-cancellation.html)

Một số điểm cần giữ khi điều chỉnh ví dụ:

- Không cấm pinch zoom toàn trang.
- Không dùng màu làm dấu hiệu duy nhất của trạng thái.
- Giữ tên control rõ và outline focus nhìn thấy.
- Không đặt live region cho mỗi mẫu move; vùng status chỉ báo bắt đầu và kết thúc.
- Không giả định `pointerType === "mouse"` đồng nghĩa người đó có thể kéo chính xác.
- Không buộc đường bàn phím phải phát sự kiện pointer tổng hợp để dùng chung logic.
- Khi dùng custom slider thật, cần triển khai ngữ nghĩa, tên, giá trị và hợp đồng bàn phím tương ứng; một `div tabindex="0"` tự nó chưa là slider hoàn chỉnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Ra ngoài track rồi không nhận được đường kết thúc | Chỉ dựa hit-test, không có capture hoặc không xử lý mất capture | Yêu cầu capture cho ID đang active; nếu thất bại thì hủy; lọc ID cho cả lost và cancel |
| Pointer thứ hai làm giật giá trị | Dùng isPrimary như một khóa toàn hệ thống, trong khi primary theo loại | Giữ một active riêng và yêu cầu pointerId khớp trước mọi move/up/cancel |
| Vừa chốt xong lại về số cũ | lostpointercapture cuối lượt được xử lý như mất bất ngờ của phiên còn sống | Xóa active trước release; lost chỉ hủy khi còn phiên khớp |
| Cuộn dọc làm trạng thái kẹt | Chỉ dọn trong up, bỏ qua cancel do nền tảng nhận cử chỉ | Khai báo touch-action đúng vùng/tổ tiên; cancel phải hoàn tác và kết thúc phiên |
| Chờ hover bằng ngón tay mới khởi tạo dữ liệu | Giả định thiết bị nào cũng có chuyển động trước tiếp xúc | Tạo trạng thái cần thiết ở down hợp lệ; hover chỉ là phần bổ sung |
| Giữ nhiều nút chuột làm kéo sai | Dùng button bằng 0 để kiểm tra trạng thái mọi move, hoặc chờ từng cặp up | Đọc bit của buttons; demo hủy khi bit tiếp xúc chính không còn |
| Tỷ lệ lệch sau cuộn hoặc thêm viền | Trộn page/client, giữ rect cũ hoặc coi border box là lòng track | Dùng clientX cùng rect viewport hiện tại; kiểm soát padding/border và từ chối width không hợp lệ |
| Một thao tác chạy nghiệp vụ hai lần | Cùng chốt ở pointerup và click hoặc gắn thêm handler mouse/touch cho cùng việc | Chỉ một đường sở hữu việc chốt; nút native dùng click riêng cho lệnh rời rạc |
| Gỡ view rồi vẫn render | Abort chỉ gỡ listener, không xóa frame đã xếp hay công việc do callback tạo | Thu hồi active, cancel frame và kiểm tra disposed; chủ view gọi dispose trước khi bỏ node |
| Chuột dùng được nhưng cảm ứng/đường thay thế khó dùng | Chỉ kiểm tra JS, bỏ kích thước vùng, cuộn/zoom và cách không kéo | Thử từng loại đầu vào phù hợp; giữ tên/focus, nút native, thao tác không kéo và quyền zoom |

## Bài thực hành

Mỗi bài dùng một bản demo mới, không cộng dồn trạng thái từ bài trước. Ghi đầu ra dự đoán trước khi chạy và phân biệt kiểm thử logic với kiểm thử phần cứng.

### Bài 1. Ánh xạ và giới hạn

Dùng hàm `toPercent()` với `left = 80`, `width = 240`. Tính kết quả cho `clientX` lần lượt là 80, 140, 200, 320 và 380. Sau đó thử width bằng 0.

Đầu ra cần nộp là bảng số hoặc `null`, kèm lý do vì sao số ngoài track không làm giá trị vượt khoảng. Bài này không cần tạo PointerEvent.

### Bài 2. Trình tự xem trước và chốt

Giá trị đã chốt ban đầu 40. Mẫu down ở 20%, move ở 65%, up ở 73%, không có frame render xen giữa move và up.

Hãy mô tả `committed`, `preview`, `active` sau từng bước và giải thích vì sao kết quả cuối không phụ thuộc việc frame đã chạy. Lặp lại trong một ca riêng nhưng thay up bằng cancel.

### Bài 3. Quyền sở hữu của hai pointer

Một pointer chuột chính có ID 12 bắt đầu phiên. Sau đó một pointer touch chính có ID 29 phát down, move và up trong lúc phiên 12 chưa kết thúc.

Chỉ ra sự kiện nào được phép đổi preview, sự kiện nào bị bỏ và vì sao chỉ kiểm tra `isPrimary` không đáp ứng yêu cầu “một phiên”. Không cần giả lập thiết bị toàn cục; có thể dùng các object đầu vào cho một bộ kiểm thử logic.

### Bài 4. Điều khiển thay thế và cleanup

Dùng các nút để đưa giá trị từ 40 lên 60 mà không kéo. Sau đó bắt đầu một lượt xem trước mới rồi gỡ demo bằng cách điều khiển phù hợp của bộ kiểm thử hoặc chủ sở hữu view.

Yêu cầu đầu ra: không còn phiên, không còn frame thuộc demo, các điều khiển không đổi giá trị sau dispose, dữ liệu đã chốt trước phần xem trước vẫn còn. Nếu tách hàm mount/dispose để thử, không thêm một controller toàn cục dùng chung giữa nhiều phiên bản demo.

### Bài 5. Thay chính sách trục

Thiết kế một phiên bản chọn dọc nhưng không chép nguyên phép chia ngang. Nêu trục tọa độ, kích thước cần đo, hướng tăng và hành vi cuộn nào muốn dành cho trình duyệt. Cung cấp một bộ số nhỏ có điểm đầu, giữa, cuối để kiểm tra.

Không dùng `touch-action: none` toàn trang như một bước mặc định. Nếu thiết kế thực sự cần một vùng thao tác hai chiều riêng, hãy giải thích phạm vi, đường thay thế và ảnh hưởng đến zoom.


<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| clientX / width | Kết quả |
| --- | --- |
| 80 / 240 | 0 |
| 140 / 240 | 25 |
| 200 / 240 | 50 |
| 320 / 240 | 100 |
| 380 / 240 | 100 |
| Bất kỳ clientX hữu hạn / 0 | null |

Lấy clientX trừ 80 rồi chia 240 cho tỷ lệ, giới hạn về 0–1 trước khi đổi sang phần trăm. Điểm 380 nằm ngoài track nhưng hợp đồng chọn giá trị giới hạn ở mép. Width 0 bị từ chối trước phép chia, không được biến thành một giá trị trạng thái.

### Đáp án bài 2

| Bước | committed | preview | active |
| --- | --- | --- | --- |
| Ban đầu | 40 | 40 | null |
| Down 20% | 40 | 20 | ID phiên |
| Move 65% | 40 | 65 | cùng ID |
| Up 73% | 73 | 73 | null |

Preview được đổi trong handler, không phải chờ frame. Up đọc lại tọa độ 73%, hủy frame chưa chạy rồi chốt và render đồng bộ; vì vậy không chốt nhầm 65. Trong ca mới thay up bằng cancel, hàng cuối là 40, 40, null: cancel bỏ phần thử thay vì lấy tọa độ kết thúc làm ý định xác nhận.

### Đáp án bài 3

ID 12 được nhận lúc chưa có active; mọi move của 12 còn hợp lệ được đổi preview và chỉ up của 12 được chốt. Down của 29 bị trả sớm vì đã có phiên; move/up của 29 không qua matches nên không có quyền ghi hoặc kết thúc phiên 12. Primary của touch không cạnh tranh được với khóa ứng dụng dù primary của mouse đang tồn tại. Sau khi 12 kết thúc, một down hợp lệ mới của 29 mới có thể mở phiên; up cũ không tự khởi tạo lại nó.

### Đáp án bài 4

Hai lần kích hoạt Tăng 10 cho 40 → 50 → 60. Khi down mới làm preview khác 60, committed vẫn là 60. Dispose gọi đường hủy khi còn phiên, trả preview về 60, xóa active và frame, abort lifetime rồi khóa control; gọi lại dispose không phát sinh công việc. Phép thử phải giữ hàm dispose của đúng instance khi tách mount, không dựa vào việc nút disabled như bằng chứng duy nhất đã gỡ listener. Phát callback đã chụp trong harness sau dispose cũng không được thay đổi kết quả. Đây là kiểm tra logic cleanup; không thay thế việc thử capture thật.

### Đáp án bài 5

Một thiết kế hợp lệ chọn **trên xuống dưới tăng 0–100**. Lấy clientY cùng rect.top, chia rect.height hữu hạn và dương; giới hạn 0–1 rồi nhân 100 và làm tròn. Với top 50, height 300: clientY 50 → 0; 200 → 50; 350 → 100; 410 → 100. Nếu muốn dưới lên tăng, đổi bằng 100 trừ tỷ lệ đã quy đổi, không đổi tên biến mà giữ công thức ngang.

Vùng chọn dọc có thể dùng touch-action: pan-x pinch-zoom để dành pan ngang và zoom cho trình duyệt, đồng thời nhận trách nhiệm cho cử chỉ dọc ở đúng vùng đó. Đây là lựa chọn sản phẩm cần cân nhắc vì nó cạnh tranh với cuộn dọc của trang; nếu cuộn dọc quan trọng hơn, giữ cuộn native và dùng range/nút thay vì ép custom drag. Vẫn phải có cancel và đường thao tác không kéo; không áp dụng none cho toàn trang.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao pointerId phù hợp ghép một lượt tương tác nhưng không phù hợp làm mã người dùng?
2. Một mouse và một touch cùng báo isPrimary có mâu thuẫn không? Điều gì trong demo giữ chỉ một phiên?
3. Capture của listener, pointer capture và touch-action khác nhau ở trách nhiệm nào?
4. Vì sao lostpointercapture sau up không được tự động hoàn tác giá trị vừa chốt?
5. Chỉ gom render vào requestAnimationFrame có đồng nghĩa đã loại bỏ mọi lần đọc layout trong move không?
6. Có đường bàn phím đã đủ kết luận đạt yêu cầu không-kéo bằng một pointer chưa? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. ID nối các sự kiện của pointer trong phạm vi tương tác đang xét, không có hợp đồng định danh lâu dài. Demo chỉ giữ ID đang active và không lập hồ sơ từ dữ liệu đầu vào.
2. Không mâu thuẫn vì primary theo từng loại pointer. Khóa active và phép so sánh ID mới giới hạn một phiên của ứng dụng, không phải isPrimary đứng riêng.
3. Capture của listener chọn lượt phân phối DOM; pointer capture đổi đích nhận cho một ID; touch-action khai báo phần cử chỉ trực tiếp dành cho trình duyệt. Thay một cái không tự tạo chức năng của hai cái kia.
4. Mất capture cũng là hậu quả bình thường khi lượt kết thúc. Xóa active trước release khiến callback lost sau đó không còn phiên để hủy; nếu phiên vẫn sống mới coi đó là mất ngoài dự kiến.
5. Không. Demo vẫn đo getBoundingClientRect khi nhận mẫu; frame chỉ gom các lần ghi giao diện. Tối ưu thêm phải đo nhu cầu thực tế và vẫn giữ đúng hình học, không tuyên bố đã loại bỏ chi phí layout.
6. Chưa. Bàn phím và single-pointer không kéo là hai yêu cầu khác nhau. Phải thử cách click/tap không giữ kéo để đạt cùng chức năng; trong demo có thể nhấn–thả tại vị trí track và dùng các điều khiển native phù hợp. Nút bước 10 chỉ cho các bước thô, không tự đại diện cho mọi số nguyên.

</details>

## Checklist trước khi xuất bản

- [ ] Chọn click native cho nút rời rạc; không gắn thêm pointerdown gây chạy trùng lệnh.
- [ ] Chỉ mở phiên khi chưa có active và đầu vào thỏa chính sách chính/nút chính.
- [ ] Move/up/cancel/lost đều lọc đúng pointerId của phiên.
- [ ] Thử button -1 ở move với buttons còn bit chính; không nhầm trạng thái với chuyển nút.
- [ ] Dữ kiện left 100, width 400 cho clientX 392 ra 73; width 0 không ghi NaN.
- [ ] Up đọc vị trí cuối và chốt được dù frame move chưa chạy.
- [ ] Cancel/mất capture bất ngờ/ẩn trang giữ committed và xóa preview dang dở.
- [ ] Lost sau kết thúc không hủy lại giá trị vừa chốt.
- [ ] Dispose hủy frame, thu hồi phiên và gỡ listener của đúng instance; gọi lặp an toàn.
- [ ] Track có touch-action theo phạm vi; cuộn dọc và pinch zoom được thử trên môi trường phù hợp.
- [ ] Kiểm tra riêng bàn phím lẫn click/tap không kéo; focus rời demo được và trạng thái không chỉ bằng màu.
- [ ] Không lưu Event/đường di chuyển/đặc điểm bút; ghi rõ kiểm thử nào chỉ là mock, chưa phải bằng chứng thiết bị thật.

## 10. Mô hình nên mang sang ứng dụng thật

Một bộ handler Pointer Events đáng tin không bắt đầu bằng ba câu hỏi “chuột dùng gì, bút dùng gì, cảm ứng dùng gì”. Nó bắt đầu bằng một hợp đồng: pointer nào đang được nhận, trạng thái nào là tạm thời, tín hiệu nào xác nhận và ai chịu trách nhiệm khi lượt ấy chấm dứt.

Giữ ba ranh giới rõ:

1. Pointer capture chọn nơi nhận; touch-action khai báo phần cử chỉ dành cho nền tảng.
2. Vị trí mới nhất phục vụ xem trước; đường kết thúc quyết định chốt hay hoàn tác.
3. Tài nguyên của phiên phải dừng theo phiên; hành vi native và đường thay thế phải dùng được mà không cần giả làm một thiết bị khác.

Khi các ranh giới ấy rõ ràng, một lần cancel, một điểm chạm phụ hay một lần gỡ view trở thành nhánh được thiết kế sẵn, thay vì ngoại lệ chỉ phát hiện sau khi đưa lên điện thoại.

## Tài liệu tham khảo

- [W3C Pointer Events Level 3](https://www.w3.org/TR/pointerevents3/): chuẩn để đối chiếu vòng đời pointer, trạng thái nút, capture và quyền thao tác trực tiếp.
- [MDN: Pointer events](https://developer.mozilla.org/en-US/docs/Web/API/Pointer_events): tổng quan cách dùng nhiều loại đầu vào trong một mô hình.
- [MDN: PointerEvent](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent): các thuộc tính và giới hạn khi đọc dữ liệu pointer.
- [MDN: pointerId](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/pointerId) và [isPrimary](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/isPrimary): ghép đúng luồng và hiểu primary theo loại đầu vào.
- [MDN: pressure](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/pressure): lực chuẩn hóa và giá trị quy ước khi không có cảm biến phù hợp.
- [MDN: setPointerCapture](https://developer.mozilla.org/en-US/docs/Web/API/Element/setPointerCapture) và [lostpointercapture](https://developer.mozilla.org/en-US/docs/Web/API/Element/lostpointercapture_event): vòng đời nơi nhận, lỗi và tín hiệu kết thúc capture.
- [MDN: pointercancel](https://developer.mozilla.org/en-US/docs/Web/API/Element/pointercancel_event): các đường nền tảng hủy luồng mà ứng dụng phải xử lý.
- [MDN: touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/touch-action): giá trị CSS, tổ tiên tham gia quyết định và ảnh hưởng tới khả năng zoom.
- [MDN: getBoundingClientRect](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect): border box và hệ quy chiếu viewport.
- [MDN: requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) và [getCoalescedEvents](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent/getCoalescedEvents): tách lịch vẽ với dữ liệu mẫu tùy nhu cầu.
- [W3C WAI: Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html) và [Pointer Cancellation](https://www.w3.org/WAI/WCAG22/Understanding/pointer-cancellation.html): lý do cần đường thao tác không kéo và cơ chế hủy/hoàn tác.
