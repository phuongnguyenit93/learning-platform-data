# Đánh giá độ trễ đầu vào và khả năng tiếp cận điều khiển

> **Trọng tâm bài học:** đo đúng đoạn đường từ đầu vào tới hệ quả, đồng thời kiểm tra người chơi có tự hoàn thành nhiệm vụ bằng đường điều khiển phù hợp hay không. **Nguyên tắc cốt lõi:** giữ mốc đo, mẫu số và các lần không hoàn thành tách biệt; một proxy nội bộ nhanh không thể thay cho bằng chứng đầu vào–photon hoặc khả năng sử dụng đầu-cuối.

Một điều khiển có thể phản hồi nhanh nhưng vẫn không sử dụng được nếu người chơi phải giữ quá lâu, bấm đồng thời hoặc không thể vào màn cài đặt bằng thiết bị đang có. Ngược lại, cung cấp đổi phím không tự làm đường xử lý đầu vào bớt trễ. Bài học này tách hai câu hỏi để kiểm tra chúng trên cùng một nguyên mẫu: **hệ thống xác nhận hành động khi nào**, và **người chơi có thể thực hiện hành động ấy theo cách phù hợp hay không**.

## Mục tiêu học tập

- Đặt tên và đơn vị cho các mốc từ tín hiệu đầu vào tới trạng thái, lệnh dựng hình và phản hồi nhìn thấy.
- Phân biệt số đo bên trong ứng dụng với phép đo đầu vào–photon và thời gian hoàn thành nhiệm vụ của người chơi.
- Thiết kế phép so sánh có phiên bản, điều kiện thử, mẫu số và cách xử lý lần hủy hoặc không hoàn thành rõ ràng.
- Nhận diện rào cản về thời gian, độ chính xác, giữ phím, phối hợp nhiều thao tác và khả năng điều hướng cài đặt.
- Dùng dấu vết của nguyên mẫu để quyết định sửa đường xử lý, bổ sung cách điều khiển hay cần thu thêm bằng chứng.

## 1. Đặt đúng câu hỏi trước khi nhìn một con số mili giây

### 1.1. Một đường đi có nhiều mốc

Với một thao tác tạo phản hồi hình ảnh, mô hình làm việc có thể là:

```mermaid
flowchart LR
    P["Thao tác vật lý"] --> E["Thiết bị và hệ điều hành tạo sự kiện"]
    E --> H["Handler của ứng dụng bắt đầu"]
    H --> Q["Lệnh chờ được mô phỏng tiêu thụ"]
    Q --> S["Luật chốt trạng thái mới"]
    S --> R["Ứng dụng ghi dữ liệu dựng hình"]
    R --> D["Trình bày khung và quét màn hình"]
    D --> V["Người chơi nhận ra phản hồi"]
    V --> P
```

Đây là mô hình phân tích, không khẳng định mọi nền tảng có cùng hàng chờ hoặc mọi bước đều tuần tự trên một luồng. Cần gắn công cụ đo vào các mốc mà nền tảng thực sự cung cấp.

| Mốc | Ý nghĩa trong một phép thử | Không được tự suy ra |
| --- | --- | --- |
| `P` | Tiếp điểm hoặc chuyển động vật lý được thiết bị đo ngoài ghi nhận | Không có chỉ vì handler vừa chạy |
| `E` | Timestamp của sự kiện ở ranh giới nền tảng | Không mặc định chính là lúc ngón tay bắt đầu chuyển động |
| `H` | Lúc mã nhận sự kiện bắt đầu xử lý | Không bao gồm phần handler chưa được gọi nếu chỉ lấy `H` làm gốc |
| `A` | Lúc luật chấp nhận và chốt hành động | Không đồng nghĩa hoạt ảnh đã hiện |
| `R` | Lúc ứng dụng hoàn tất lệnh cập nhật DOM hoặc dữ liệu vẽ đang được ghi đo | Không phải photon đã tới mắt |
| `D` | Mốc hiển thị thực tế của phần hình ảnh được chọn | Cần công cụ phù hợp, không có từ phép gán biến |
| `V` | Lúc người thử nhận ra ý nghĩa phản hồi | Còn phụ thuộc khả năng đọc, chú ý và cách trình bày |

Trong phần mềm, `A - H` có thể tăng do hàng chờ, tick mô phỏng hoặc một điều kiện giữ có chủ đích. Trong phần cứng, `D - P` còn liên quan tới thiết bị, truyền tải, hệ điều hành, CPU/GPU, bộ đệm và màn hình. Không cộng các số từ hai máy hoặc hai đồng hồ chưa đồng bộ rồi gọi kết quả là độ trễ đầu cuối.

### 1.2. Độ đáp ứng, yêu cầu thời gian và thời gian phản ứng khác nhau

- **Độ đáp ứng của hệ thống:** sau khi có đầu vào phù hợp, bao lâu một hệ quả được xác nhận hoặc trình bày?
- **Yêu cầu thời gian của cơ chế:** phải giữ 500 ms, nhấn trong một cửa sổ, hay thực hiện hai thao tác sát nhau?
- **Thời gian thực hiện của người chơi:** mất bao lâu để đọc, chọn, thao tác, sửa sai và hoàn thành nhiệm vụ?

Một cửa yêu cầu giữ 500 ms có thể nhận tín hiệu ngay, hiển thị tiến trình đúng, nhưng chỉ mở sau mốc do luật đặt. Không nên báo phần 500 ms ấy là toàn bộ lỗi hiệu năng. Tuy vậy, yêu cầu giữ vẫn có thể là rào cản cần có cách thay thế.

Một người hoàn thành sau 8 giây thay vì 5 giây cũng không chứng minh thiết bị của họ trễ thêm 3 giây. Có thể họ mất thời gian tìm nút, phải điều chỉnh tư thế, đọc nhãn hoặc chọn chiến lược khác. Chỉ số hoàn thành và timestamp kỹ thuật trả lời các lớp câu hỏi khác nhau.

### 1.3. FPS không đủ để kết luận độ trễ

Ở 60 Hz, một chu kỳ danh nghĩa dài khoảng `1000 / 60 ≈ 16,67 ms`. Con số đó không bảo đảm mọi thao tác đều được phản hồi sau 16,67 ms. Thao tác đến ngay trước hoặc sau điểm lấy mẫu có thể chờ khác nhau; hàng chờ dài hoặc tác vụ chặn còn làm đuôi phân phối tăng.

Hai cấu hình cùng FPS trung bình vẫn có thể khác nhau ở độ dài hàng đợi, tick nhận lệnh, cách giới hạn khung, đường xuất hình và xử lý nền. Khi đổi giới hạn FPS để so sánh, ghi cả chế độ hiển thị, đồng bộ, tải, thiết bị và phương pháp đo. Không biến một kết quả của một cấu hình thành xếp hạng chung cho engine hoặc loại tay cầm.

## 2. Đo cái gì, giữ cái gì và loại cái gì?

### 2.1. Đo trong ứng dụng với cùng miền thời gian

Trong trang Web ở cùng một `Window`, `performance.now()` cung cấp thời gian mili giây tương đối với time origin. `Event.timeStamp` của sự kiện trong ngữ cảnh phù hợp cũng dùng thời gian tương đối ấy, nhưng độ phân giải có thể được làm thô. Cần kiểm tra tính hữu hạn, thứ tự và nguồn timestamp; giá trị thiếu hoặc không cùng miền phải được đánh dấu không biết, không ép thành số 0. Xem tài liệu [Performance.now](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now) và [Event.timeStamp](https://developer.mozilla.org/en-US/docs/Web/API/Event/timeStamp).

Một bản ghi nội bộ nên giữ các mốc thô trước khi tính chênh lệch:

```json
{
  "run": "probe-03",
  "sample": 12,
  "source": "key-down",
  "mode": "tap",
  "configuredDelayMs": 0,
  "eventMs": 1000,
  "handlerMs": 1003,
  "acceptedMs": 1015,
  "domWrittenMs": 1015.4,
  "result": "committed",
  "measurement": "event-to-dom-write-proxy"
}
```

Dữ kiện trên là ví dụ giả định. Ta tính được `H-E = 3 ms`, `A-H = 12 ms`, `R-A = 0,4 ms`, `R-E = 15,4 ms`. Chưa biết `D-P`, chưa biết thời gian nhận ra kết quả. Một phép lấy log ở đầu callback không cho biết callback đã kết thúc khi nào; một mốc sau ghi DOM cũng không cho biết trình duyệt đã trình bày nó khi nào.

Không dùng `Date.now()` trộn với `performance.now()`. Với worker hoặc cửa sổ khác, cần thiết kế quy đổi qua time origin và kiểm tra giới hạn của phép so sánh, thay vì lấy hai số đều có đơn vị ms làm bằng chứng chúng cùng gốc.

### 2.2. `requestAnimationFrame` không phải cảm biến màn hình

Callback `requestAnimationFrame` chạy trước một lần repaint mà trình duyệt lên lịch. Mã trong callback có thể cập nhật DOM hoặc Canvas, nhưng còn công việc dựng và trình bày sau đó. Callback thường bị ngừng khi tab chạy nền. Vì vậy:

- Dùng nó để quan sát thời điểm ứng dụng được chạy công việc liên quan tới khung.
- Không ghi timestamp callback thành `photonTime`.
- Không dùng hai callback liên tiếp làm giấy chứng nhận “đã hiện trên màn hình”.
- Tách mẫu bị ẩn nền, mất focus và mẫu tương tác bình thường; ghi sự kiện hủy thay vì để lệnh cũ bất ngờ chạy khi quay lại.

Đây là ranh giới của API, được mô tả trong [MDN: requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame). Mẫu ở phần sau cố ý đặt tên `DOM write`, không đặt tên `display latency`.

### 2.3. Khi cần đo đầu vào–photon

Một phép đo ngoài có thể ghi đồng thời một chỉ báo gắn với thao tác và vùng hình ảnh đáp ứng, bằng camera tốc độ cao hoặc thiết bị đo chuyên dụng. Hồ sơ phải nêu rõ mốc bắt đầu và kết thúc, vị trí vùng đo, tốc độ lấy mẫu, cách căn chỉnh, số lần lặp và độ bất định. Chỉ báo sáng do thiết bị bật không tự chứng minh cùng thời điểm ngón tay bắt đầu chuyển động.

Ví dụ, video 240 hình/giây có khoảng khung danh nghĩa khoảng 4,17 ms. Một chênh lệch đếm được 7 khung tương ứng khoảng 29,2 ms theo cách đếm đã chọn, nhưng biên xác định trong mỗi khung vẫn tạo bất định. Không xuất số như `29,166666 ms` để tạo cảm giác chính xác vượt công cụ. Không yêu cầu người thử tự chế thiết bị điện; dùng thiết bị và quy trình an toàn đã có của nhóm đo nếu cần phép đo này.

Một phép đo nội bộ hữu ích để khoanh vùng mã. Một phép đo ngoài hữu ích để kiểm chứng cả chuỗi. Chúng hỗ trợ nhau, không thay thế lẫn nhau.

### 2.4. Phân phối, mẫu số và lần không hoàn thành

Độ trễ thường không ổn định hoàn toàn. Ngoài số mẫu `n`, nên báo trung vị, một phân vị cao đã định nghĩa và số lần bỏ/hủy. Với dãy đã sắp xếp tăng `x[0..n-1]`, bài này dùng **nearest-rank**: phân vị `p` lấy phần tử có vị trí `ceil(p*n)-1`. Đây là quy ước dạy học của báo cáo, không phải mọi công cụ đều dùng cùng thuật toán.

Dãy giả định `8, 9, 9, 10, 10, 11, 12, 13, 17, 40 ms` có P50 = 10 ms và P95 = 40 ms theo quy ước trên. Với chỉ 10 mẫu, P95 trùng cực đại và rất không ổn định. Báo số mẫu và phạm vi thử quan trọng hơn việc dùng tên phân vị cho có vẻ khoa học.

Đừng chỉ giữ lần thành công nhanh:

| Hiện tượng | Cách lưu | Vì sao không bỏ im lặng |
| --- | --- | --- |
| Hủy giữ trước hạn | `cancelled` và lý do | Có thể là gánh nặng thao tác, không phải không có input |
| Hàng chờ đầy | `busy` hoặc `overflow` | Các mẫu nhanh còn lại không đại diện toàn bộ trải nghiệm |
| Timestamp sai miền | `eventMs: null` | Không được biến thiếu chứng cứ thành độ trễ 0 |
| Tác vụ không hoàn thành | Trạng thái và điểm dừng | Không thể so trung bình thời gian chỉ của người hoàn thành rồi gọi cấu hình tốt hơn |
| Mất focus | Một điều kiện thử riêng | Không trộn phần tạm ngưng vào phân phối tương tác foreground |

Log nhiều ngay trong handler cũng có thể làm thay đổi phép thử. Mẫu dưới đây giữ bộ đệm nhỏ trong bộ nhớ, không gửi mạng; báo cáo cập nhật theo sự kiện tương tác thay vì từng khung, không ghi console cho từng khung.

## 3. Kiểm tra khả năng tiếp cận bằng nhiệm vụ đầu-cuối

### 3.1. Đổi phím là một lựa chọn, không phải toàn bộ giải pháp

Các chiều cần đánh giá gồm số ngón hoặc thao tác đồng thời, lực/độ giữ, tần suất lặp, yêu cầu ngắm chính xác, kiểu thiết bị và thời gian phải phản ứng. [XAG 107: Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input) nhấn mạnh các cách thay thế ngoài remapping, như giảm yêu cầu giữ/lặp và cung cấp đường thao tác khác. Mỗi hành động quan trọng cần được kiểm tra từ màn bắt đầu, qua cài đặt và gameplay tới thoát; không chỉ kiểm tra một nút trong màn chơi.

Bảng sau là bộ câu hỏi tự xây để tổ chức phép thử của nguyên mẫu:

| Nhiệm vụ | Rào cản cần quan sát | Một phương án để thử |
| --- | --- | --- |
| Vào cài đặt | Chỉ chuột mới tới được mục đổi phím | Điều hướng bàn phím có focus nhìn rõ và đường quay lại |
| Di chuyển liên tục | Phải giữ lâu hoặc giữ hai nút cùng lúc | Chế độ bật/tắt, tự di chuyển hoặc thao tác rời rạc nếu phù hợp |
| Tương tác | Bắt buộc nhấn nhanh nhiều lần | Một lần xác nhận hoặc tùy chọn giảm lặp |
| Chọn vị trí | Chỉ kéo chính xác được | Chọn đối tượng rồi chọn đích bằng các lần bấm riêng |
| Đổi thiết bị | Input cũ còn giữ sau ngắt kết nối | Hủy trạng thái cũ và yêu cầu trung tính trước nhận lại |
| Hiểu kết quả | Chỉ đổi màu hoặc phát âm | Chữ/biểu tượng có ý nghĩa tương đương, không phụ thuộc một kênh |

Không khẳng định tất cả phương án trên phù hợp mọi game. Hãy chỉ rõ trải nghiệm cốt lõi cần giữ, rào cản ngoài chủ đích cần bỏ và cách kiểm tra tính tương đương của phương án thay thế. Tránh đặt nhãn như “chế độ người yếu”; dùng tên hành vi cụ thể như “Bấm một lần”, “Giữ để xác nhận”, “Tự động lặp”.

### 3.2. Tốc độ xử lý không thay thế độ rộng cửa sổ thao tác

Giảm `H -> A` từ 40 xuống 15 ms không nhất thiết giúp người không thể thực hiện một tổ hợp ba nút. Mở rộng cửa sổ xác nhận cũng không sửa được lỗi mất lệnh khi hai sự kiện tới trong một khung. Có thể phải làm cả hai, nhưng cần hai loại bằng chứng:

1. **Bằng chứng hệ thống:** không mất/nhân đôi lệnh, kết quả đúng, trace đáp ứng ngân sách đã chọn.
2. **Bằng chứng sử dụng:** người thử hoàn thành nhiệm vụ qua đường họ chọn, biết khi nào lệnh được nhận, có thể sửa sai và tự vào cài đặt.

Người thử nên dùng thiết bị/cách tương tác quen thuộc nếu phép thử cần đánh giá hỗ trợ cho cách ấy. Hỏi về nhu cầu điều khiển, không cần thu chẩn đoán sức khỏe. Cho phép dừng, nghỉ và bỏ nhiệm vụ; không diễn giải việc dừng do khó chịu thành thất bại cá nhân. Một nhóm nhỏ tìm được rào cản có giá trị, nhưng không đại diện mọi người chơi.

### 3.3. Với giao diện Web, tra tiêu chí cụ thể thay vì tự cấp nhãn đạt chuẩn

[WCAG 2.2](https://www.w3.org/TR/WCAG22/) có các tiêu chí về bàn phím, focus, điều khiển con trỏ và thời gian. Bài này dùng chúng để gợi câu hỏi kiểm tra cho giao diện Web; không đưa ra chứng nhận tuân thủ cho game native hoặc nguyên mẫu chỉ vì có nút lớn.

Các nút trong mẫu dùng HTML native, nhãn chữ, focus rõ và không yêu cầu kéo. Đó là những quyết định thiết kế của bài. Vẫn cần thử thực tế với điều hướng, phóng to, công cụ hỗ trợ và thiết bị đích. Kích thước theo CSS px không tự bằng cùng kích thước vật lý trên mọi màn hình; không lấy một số pixel trong demo làm quy định phổ quát.

## 4. Ví dụ hoàn chỉnh: phòng thử “Bốn dấu nhận thư”

### 4.1. Câu hỏi, luật và giới hạn

Ta cần kiểm tra: **một đường xác nhận có làm người chơi chờ ngoài ý muốn hoặc phải giữ phím không cần thiết không?**

Luật thử tự xây:

- Mỗi hành động được mô phỏng chấp nhận tăng một dấu; đủ bốn dấu thì hoàn thành.
- Không có thời hạn ván, không có thưởng thêm khi thao tác nhanh.
- Luôn có nút native “Thêm một dấu” dùng bằng chuột, chạm hoặc kích hoạt bàn phím của trình duyệt.
- Khi focus nằm trong vùng thử, phím tắt F hoặc J có thể hoạt động theo **bấm** hoặc **giữ 500 ms**. Chế độ giữ chỉ là điều kiện đối chứng tự chọn, không là mặc định.
- Có thể thêm trễ 80 ms bằng điều kiện thời gian, không dùng vòng lặp bận làm treo trang. Đây là trễ **cố ý được chèn**, không mô phỏng đầy đủ tải CPU hoặc thiết bị.
- Chỉ một yêu cầu đang chờ. Yêu cầu mới khi bận bị đếm riêng, không âm thầm dồn.
- Mất focus, ẩn tab, đổi cấu hình hoặc chơi lại hủy yêu cầu chờ. Phím tắt cần được nhấn rồi thả để sẵn sàng lại; nút native không bị khóa theo cổng phím ấy.

Phép đo ghi `E`, `H`, `A`, `R`. `R` là sau khi mẫu đã ghi trạng thái chữ vào DOM trong callback khung, không phải lúc người dùng nhìn thấy hình. `R-E` chỉ có khi sự kiện tin cậy có timestamp hợp lệ; `R-H` vẫn là proxy nội bộ ngay cả khi không có `E`.

### 4.2. Một tệp HTML tự chứa

Lưu đoạn dưới thành `input-probe.html`, mở trong trình duyệt. Không cần thư viện hoặc mạng. Mẫu không đọc tệp cá nhân, không ghi máy chủ và không lưu dữ liệu qua lần tải trang; phần JSON cuối trang để người thử chủ động chọn/copy khi cần. Đo trên đúng trình duyệt/thiết bị rồi ghi điều kiện ở phiếu thử; con số hiện ra không phải benchmark phần cứng đã được hiệu chuẩn.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bốn dấu nhận thư</title>
<style>
  body { font: 1.05rem/1.6 system-ui, sans-serif; max-width: 56rem;
         margin: 1.5rem auto; padding: 0 1rem; }
  button, select { font: inherit; min-height: 3rem; padding: .5rem .8rem; }
  button, select, #play, textarea { border: 2px solid #555; border-radius: .35rem; }
  :focus-visible { outline: 4px solid #0756c9; outline-offset: 4px; }
  .row { display: flex; flex-wrap: wrap; gap: 1rem; align-items: end; }
  label { display: grid; gap: .3rem; }
  #play { padding: 1rem; margin-top: 1.5rem; }
  #board { font-size: 1.3rem; font-weight: 700; }
  #status { min-height: 3em; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  textarea { box-sizing: border-box; width: 100%; min-height: 10rem; font: .9rem monospace; }
</style>
<h1>Bốn dấu nhận thư</h1>
<p>Thêm bốn dấu để hoàn thành. Không giới hạn thời gian. Nút bên dưới luôn là
một lần kích hoạt; chế độ bấm/giữ chỉ áp dụng cho phím tắt trong vùng thử.</p>
<div class="row">
  <label>Phím tắt
    <select id="key"><option value="KeyF">F</option><option value="KeyJ">J</option></select>
  </label>
  <label>Cách dùng phím tắt
    <select id="mode"><option value="tap">Bấm một lần</option>
      <option value="hold">Giữ ít nhất 500 ms</option></select>
  </label>
  <label>Trễ chèn có chủ đích
    <select id="delay"><option value="0">0 ms</option><option value="80">80 ms</option></select>
  </label>
  <button id="restart" type="button">Chơi lại, giữ báo cáo</button>
</div>
<section id="play" tabindex="0" aria-label="Vùng dùng phím tắt" aria-describedby="hint">
  <p id="hint"></p>
  <p id="board"></p>
  <button id="act" type="button">Thêm một dấu</button>
</section>
<p id="status" role="status" aria-live="polite"></p>
<h2>Báo cáo nội bộ</h2>
<p>Đơn vị ms. Các số dưới đây kết thúc ở thao tác ghi DOM, không đo photon.
Phân vị nearest-rank; tối đa 200 mẫu gần nhất, chia nhóm theo nguồn/chế độ/trễ chèn.</p>
<pre id="report"></pre>
<label>JSON để chọn và sao chép
  <textarea id="raw" readonly spellcheck="false"></textarea>
</label>
<script>
"use strict";
// CORE_BEGIN
function rank(values, p) {
  if (!values.length) return null;
  const x = [...values].sort((a, b) => a - b);
  return x[Math.ceil(p * x.length) - 1];
}
function eventOriginMs(event, handlerMs) {
  const t = event.timeStamp;
  return event.isTrusted === true && Number.isFinite(t) && t >= 0 && t <= handlerMs
    ? t : null;
}
class Probe {
  constructor() {
    this.run = 1; this.step = 0; this.pending = null; this.id = 0;
    this.rows = []; this.queued = 0; this.busy = 0; this.blocked = 0;
    this.cancelled = 0; this.evicted = 0; this.notes = [];
  }
  cancel(reason) {
    if (!this.pending) return false;
    this.cancelled++;
    this.notes.push({ id: this.pending.id, run: this.pending.run, result: "cancelled", reason });
    if (this.notes.length > 20) this.notes.shift();
    this.pending = null;
    return true;
  }
  restart() {
    this.cancel("restart");
    this.run++; this.step = 0;
  }
  offer({ E, H, source, mode, delayMs }) {
    if (!Number.isFinite(H) || H < 0 ||
        (E !== null && (!Number.isFinite(E) || E < 0 || E > H)) ||
        !["key-down", "native-click"].includes(source) ||
        !["tap", "hold"].includes(mode) || ![0, 80].includes(delayMs) ||
        (source === "native-click" && mode !== "tap")) {
      throw new Error("Invalid input record");
    }
    if (this.step === 4) { this.blocked++; return "finished"; }
    if (this.pending) { this.busy++; return "busy"; }
    const holdMs = mode === "hold" ? 500 : 0;
    this.pending = { id: ++this.id, run: this.run, E, H, source, mode,
      delayMs, holdMs, holdUntil: H + holdMs, readyAt: H + holdMs + delayMs };
    this.queued++;
    return "queued";
  }
  release(now) {
    if (!Number.isFinite(now) || now < 0) throw new Error("Invalid release time");
    const q = this.pending;
    if (q && q.source === "key-down" && q.mode === "hold" && now < q.holdUntil) {
      return this.cancel("released-before-hold-deadline");
    }
    return false;
  }
  tick(A, writeDOM) {
    if (!Number.isFinite(A) || A < 0) throw new Error("Invalid tick time");
    const q = this.pending;
    if (!q || A < q.readyAt) return null;
    this.pending = null;
    if (q.run !== this.run) { this.cancelled++; return null; }
    this.step++;
    let R = null, renderError = false;
    try {
      const t = writeDOM({ run: this.run, step: this.step });
      if (Number.isFinite(t) && t >= A) R = t;
    } catch { renderError = true; }
    const row = { ...q, A, R, result: "committed", renderError,
      eventToHandlerMs: q.E === null ? null : q.H - q.E,
      handlerToAcceptMs: A - q.H,
      acceptToDOMMs: R === null ? null : R - A,
      handlerToDOMMs: R === null ? null : R - q.H,
      eventToDOMMs: R === null || q.E === null ? null : R - q.E,
      step: this.step, measurement: "DOM-write-proxy-not-photon" };
    this.rows.push(row);
    if (this.rows.length > 200) { this.rows.shift(); this.evicted++; }
    return row;
  }
  groups() {
    const groups = new Map();
    for (const r of this.rows) {
      const name = `${r.source}/${r.mode}/delay=${r.delayMs}`;
      if (!groups.has(name)) groups.set(name, []);
      groups.get(name).push(r);
    }
    return [...groups].map(([name, rows]) => {
      const h = rows.map(r => r.handlerToDOMMs).filter(Number.isFinite);
      const e = rows.map(r => r.eventToDOMMs).filter(Number.isFinite);
      return { name, committed: rows.length, validH: h.length, validE: e.length,
        hP50: rank(h, .50), hP95: rank(h, .95),
        eP50: rank(e, .50), eP95: rank(e, .95) };
    });
  }
}
// CORE_END
const $ = id => document.getElementById(id);
const probe = new Probe();
let armed = true, down = false, alive = true, raf = null, repeats = 0;
function say(s) { $("status").textContent = s; }
function draw() {
  $("board").textContent = `Phiên ${probe.run}: ${probe.step}/4 dấu` +
    (probe.step === 4 ? " — Hoàn thành." : ".");
  return performance.now();
}
function hint() {
  const key = $("key").selectedOptions[0].textContent;
  $("hint").textContent = `Focus vùng này để dùng ${key}. ` +
    (armed ? "Phím tắt sẵn sàng." : "Nhấn rồi thả phím đã chọn một lần để sẵn sàng; lần đó không thêm dấu.");
}
function report() {
  const fmt = x => x === null ? "không biết" : x.toFixed(2);
  $("report").textContent = [
    `Đã nhận vào chờ: ${probe.queued}; đã commit giữ trong bộ đệm: ${probe.rows.length}; đã bỏ mẫu cũ: ${probe.evicted}.`,
    `Bận: ${probe.busy}; sau hoàn thành: ${probe.blocked}; hủy: ${probe.cancelled}; repeat bỏ qua: ${repeats}.`,
    ...probe.groups().map(g => `${g.name}: commit=${g.committed}; valid H=${g.validH}, valid E=${g.validE}; ` +
      `H→DOM P50/P95=${fmt(g.hP50)}/${fmt(g.hP95)}; E→DOM P50/P95=${fmt(g.eP50)}/${fmt(g.eP95)}`)
  ].join("\n");
  $("raw").value = JSON.stringify({ build: "input-probe-1", counts: {
    queued: probe.queued, busy: probe.busy, blocked: probe.blocked,
    cancelled: probe.cancelled, evicted: probe.evicted, repeats },
    cancelledNotesLast20: probe.notes, samplesLast200: probe.rows }, null, 2);
}
function cancel(reason) {
  const did = probe.cancel(reason);
  down = false; armed = false; hint();
  if (did) { say("Đã hủy yêu cầu chờ: " + reason); report(); }
}
function submit(event, source, H) {
  const mode = source === "native-click" ? "tap" : $("mode").value;
  const result = probe.offer({ E: eventOriginMs(event, H), H, source, mode,
    delayMs: Number($("delay").value) });
  say(result === "queued" ? (mode === "hold" ? "Giữ tới mốc 500 ms; sau đó chờ xác nhận." : "Đã nhận yêu cầu, chờ xác nhận.") :
    result === "busy" ? "Đang có một yêu cầu chờ; lần mới không được xếp thêm." : "Đã đủ bốn dấu; chọn Chơi lại.");
  report();
}
$("act").addEventListener("click", event => {
  const H = performance.now();
  if (!alive || document.hidden || !document.hasFocus()) return;
  submit(event, "native-click", H);
});
window.addEventListener("keydown", event => {
  const H = performance.now();
  if (!alive || document.hidden || !document.hasFocus() || event.target !== $("play") || event.code !== $("key").value ||
      event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  if (event.repeat || down) { repeats++; return; }
  down = true;
  if (!armed) { say("Thả phím để sẵn sàng; chưa gửi hành động."); return; }
  submit(event, "key-down", H);
});
window.addEventListener("keyup", event => {
  if (event.code !== $("key").value) return;
  down = false; armed = true; hint();
  if (probe.release(performance.now())) {
    say("Đã hủy vì thả trước mốc giữ. Không mất dấu; có thể chọn Bấm một lần.");
    report();
  }
});
$("play").addEventListener("focusout", event => {
  if (!$("play").contains(event.relatedTarget)) cancel("left-play-area");
});
for (const id of ["key", "mode", "delay"]) {
  $(id).addEventListener("change", () => {
    cancel("settings-changed");
    say("Đã đổi cấu hình. Nút vẫn dùng được; nhấn rồi thả phím mới để sẵn sàng phím tắt.");
    report();
  });
}
$("restart").addEventListener("click", () => {
  probe.restart(); down = false; armed = false;
  draw(); hint(); report();
  say("Phiên mới. Báo cáo các phiên cũ vẫn còn, tối đa 200 mẫu gần nhất.");
});
window.addEventListener("blur", () => cancel("window-blur"));
document.addEventListener("visibilitychange", () => {
  if (document.hidden) cancel("document-hidden");
});
window.addEventListener("pagehide", () => {
  alive = false; probe.cancel("pagehide");
  if (raf !== null) cancelAnimationFrame(raf);
  raf = null;
});
function frame() {
  if (!alive) return;
  if (!document.hidden && document.hasFocus()) {
    const row = probe.tick(performance.now(), draw);
    if (row) {
      say(row.renderError ? "Luật đã commit nhưng ghi giao diện lỗi; không báo một độ trễ DOM giả." :
        `Đã xác nhận dấu ${row.step}/4.` + (row.step === 4 ? " Hoàn thành." : ""));
      report();
    }
  }
  raf = requestAnimationFrame(frame);
}
draw(); hint(); report();
say("Sẵn sàng. Dùng nút hoặc Tab tới vùng thử để dùng phím tắt.");
raf = requestAnimationFrame(frame);
</script>
</html>
```

### 4.3. Cách chạy một phiên thử có thể đọc lại

1. Để mặc định **Bấm một lần/0 ms**, dùng Tab tới vùng thử, gửi bốn hành động rời nhau. Nhãn kết quả phải tăng lần lượt 1–4; bấm sau hoàn thành không tăng thêm.
2. Chơi lại; nhấn rồi thả F một lần để mở cổng phím. Thử hai lần nhấn nhanh hơn tốc độ hệ thống xác nhận: nếu yêu cầu trước còn chờ, bộ đếm `busy` tăng. Không so phân phối chỉ của lần commit rồi quên số lần bị bận.
3. Chọn **Giữ 500 ms**. Nhấn/thả một lần để sẵn sàng sau đổi cấu hình. Giữ một lần khoảng ngắn rồi thả trước hạn: tăng `cancelled`, không thêm dấu. Giữ quá hạn mới cho phép commit. Nếu thả sau mốc giữ nhưng trước phần delay chèn kết thúc, lệnh vẫn hợp lệ; chính sách này đã được chốt trong `release`.
4. Chọn 80 ms, dùng lại cùng đường phím bấm một lần. Số `H -> A` gồm phần trễ cố ý; thời điểm callback tạo độ lượng tử theo lịch khung. Không kỳ vọng mọi mẫu đúng chính xác 80,00 ms.
5. Khi đang có yêu cầu, chuyển focus ra ngoài vùng thử hoặc sang tab khác. Sau trở lại, không được thêm một dấu từ yêu cầu đã hủy. Nhấn/thả phím để sẵn sàng lại, hoặc dùng nút.
6. Đổi F thành J. Nhãn phải đổi; F không còn là phím tắt. Việc đổi không làm lệnh cũ áp dụng dưới cấu hình mới.

Mỗi cấu hình cần đủ số lần thử cho mục tiêu của nhóm và có lần làm quen tách khỏi dữ liệu. Bốn dấu chỉ là một nhiệm vụ, không phải cỡ mẫu đủ cho một báo cáo phân vị ổn định. Chơi lại giữ báo cáo; nhóm phải tách phiên và ghi điều kiện ngoài trang. Không dùng tự động hóa phát hàng nghìn sự kiện JavaScript làm bằng chứng thiết bị thật có cùng độ trễ: những sự kiện đó không đi qua cùng chuỗi phần cứng, và mẫu để `E` không biết khi `isTrusted` không đúng.

### 4.4. Những quyết định thiết kế và ca biên đáng chú ý

**Một lệnh chờ:** giúp nhìn rõ mỗi thao tác dẫn tới một commit. Nó cũng có thể là chính sách không phù hợp game cần nhận liên tiếp nhiều lệnh; số `busy` cho thấy chi phí của lựa chọn này. Muốn tăng queue phải đặc tả giới hạn, thứ tự và điều kiện hủy, không chỉ thay một hằng số.

**Luật tách ghi giao diện:** `step` tăng ở `tick`; callback ghi DOM chỉ nhận snapshot. Khi callback ném lỗi, luật không được cấp lại dấu bằng một lần retry tùy tiện. Bản ghi để mốc `R` không biết và `renderError` đúng. Đây là lỗi cần sửa, không phải mẫu độ trễ 0.

**Giữ có thời hạn rõ:** mốc giữ được tính từ handler nhận keydown, không từ lúc ngón tay chạm phím ở phần cứng. Vì vậy nó minh họa yêu cầu giữ của ứng dụng; không chứng minh giữ thực tế đủ 500 ms tới micro giây.

**Mất focus là hủy:** việc chờ tab trở lại có thể rất dài và không còn thể hiện ý định hiện tại. Mẫu hủy pending, khóa phím tắt tới khi thả và giữ đường nút native. Không biến focus trở lại thành một lần nhấn mới.

**Bộ đệm hữu hạn:** giữ 200 mẫu commit và 20 ghi chú hủy cuối. Báo số đã bị đẩy khỏi bộ đệm. Đối với nghiên cứu dài, cần cơ chế lưu dữ liệu đã được chấp thuận; không tuyên bố báo cáo cuối bao phủ toàn phiên nếu bộ đệm đã tràn.

**Không có đèn chớp hoặc âm thanh bắt buộc:** mẫu phản hồi bằng chữ trạng thái. Điều đó giữ bài thử tập trung vào nhận/xác nhận hành động, không tự chứng minh khả năng dùng với mọi trình đọc màn hình, mọi kích thước màn hoặc mọi công cụ hỗ trợ.

## 5. Từ dấu vết tới quyết định cải tiến

### 5.1. Một báo cáo minh họa có hai bảng khác nhau

Các số sau hoàn toàn giả định để luyện đọc, không phải kết quả chạy mẫu hoặc bằng chứng so sánh người dùng thật.

| Điều kiện | Lệnh nhận vào chờ | Commit | Hủy | Bận | H→DOM P50/P95 của commit |
| --- | ---: | ---: | ---: | ---: | --- |
| Bấm phím, 0 ms | 24 | 24 | 0 | 0 | 9/18 ms |
| Bấm phím, chèn 80 ms | 24 | 24 | 0 | 3 | 89/100 ms |
| Giữ phím, 0 ms | 24 | 16 | 8 | 0 | 509/520 ms |

Ở hàng hai, có 27 lần gọi thử: 24 được xếp chờ và ba lần bị bận. Mẫu số không phải 24 cho mọi tỷ lệ. Ở hàng ba, phần lớn `H -> A` là thời gian giữ do thiết kế. Không thể nói engine chậm hơn 500 ms chỉ bằng bảng ấy. Tám lần hủy là tín hiệu cần điều tra cùng quan sát: người chơi muốn hủy, không hiểu yêu cầu, hay khó giữ? Log không tự trả lời.

| Nhiệm vụ của người thử | Đường họ chọn | Kết quả cần ghi |
| --- | --- | --- |
| Từ trang mở vào cấu hình | Chỉ bàn phím | Có tới được mọi mục, focus có bị mất và có quay lại được không |
| Hoàn thành bốn dấu | Bấm nút một lần | Số thử, sửa sai, có cần người hướng dẫn, nhận ra xác nhận lúc nào |
| So cùng nhiệm vụ bằng giữ | Phím quen thuộc, nghỉ giữa lượt | Có tự chọn tham gia; lần hủy; nhận xét về nỗ lực, không ép thử tới mỏi |
| Đổi phím rồi tiếp tục | Chỉ đường input đã chọn | Nhãn khớp, không chạy lệnh tồn đọng, biết cách tiếp tục sau đổi |

Không gộp hai bảng thành một điểm tổng “accessibility 92/100” thiếu định nghĩa. Một đường có rào cản chặn hoàn thành không nên được che bằng trung bình tốt của những người hoặc điều kiện khác.

### 5.2. Chọn can thiệp theo lớp bằng chứng

| Bằng chứng quan sát được | Giả thuyết cần kiểm tra | Can thiệp nhỏ có thể đánh giá |
| --- | --- | --- |
| `H-E` tăng nhưng `A-H` ổn định | Handler được gọi muộn, hoặc timestamp/điều kiện ghi chưa đúng | Đối chiếu profiler và workload foreground, xác minh clock trước tối ưu |
| `A-H` thành nhiều tick dù không có hold/delay | Queue hoặc điểm tiêu thụ lệnh tạo chờ | Ghi độ dài queue, kiểm tra thứ tự input–tick; thay một chính sách rồi hồi quy |
| `R-A` nhỏ nhưng người thử vẫn không nhận ra | Phản hồi mơ hồ hoặc phần trình bày sau mốc `R` chưa được đo | Làm rõ nhãn/xác nhận; nếu cần đo ngoài chuỗi hiển thị |
| Hold thường bị hủy, đường bấm hoàn thành được | Yêu cầu giữ có thể là rào cản | Giữ tùy chọn bấm hoặc bật/tắt; kiểm tra lại từ menu tới gameplay |
| Chỉ thao tác đầu sau đổi thiết bị bị mất | Cổng trung tính/đổi context chưa được giải thích hoặc triển khai sai | Kiểm tra state handoff, nhãn hướng dẫn và dấu vết cancel/arm |

Một bản sửa chỉ được kết luận trong phạm vi dữ liệu. “Giảm P95 của proxy nội bộ trên máy thử” khác “mọi người chơi phản hồi nhanh hơn”. “Ba người thử dùng được đường bấm” khác “đã đạt mọi yêu cầu tiếp cận”.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gọi thời gian từ lúc mục tiêu hiện tới khi người thử bấm là độ trễ input driver. | Khoảng này trộn nhận biết, quyết định và thao tác của người thử với đường hệ thống; tối ưu sai lớp. | Đặt tên là thời gian phản ứng hoặc thực hiện nhiệm vụ theo đúng mốc; ghi riêng các timestamp kỹ thuật. |
| Ghi timestamp rAF hoặc sau gán DOM thành mốc photon. | Trình duyệt và màn hình còn việc sau callback; báo một độ trễ đầu cuối chưa được đo. | Giữ nhãn `DOM-write-proxy`; khi cần đầu vào–photon, dùng phép đo ngoài với mốc và bất định rõ. |
| Chèn trễ bằng vòng lặp bận rồi coi đó là tải phần cứng thực. | Vòng lặp chặn cả trang, làm sai điều kiện thử và có thể cản người thử thoát. | Dùng điều kiện chờ hữu hạn như mẫu hoặc dữ liệu giả lập; nói rõ phần nào được chèn và giữ đường hủy. |
| Chỉ so phân vị của commit và bỏ lượt hủy, bận hoặc nhiệm vụ không hoàn thành. | Chọn mẫu theo thành công che khuất chính rào cản cần tìm. | Báo riêng số lần gọi, vào chờ, commit, hủy, bận và hoàn thành nhiệm vụ; không điền latency 0 cho lần không commit. |
| Đổi binding nhưng quên nhãn hoặc không vào được cài đặt bằng bàn phím. | Tính năng remap có trong mã nhưng đường sử dụng bị đứt; người cần nó không thể áp dụng. | Thử từ mở trang, vào cài đặt, đổi, quay lại gameplay tới thoát bằng đúng đường điều khiển ấy. |
| Xác nhận thành công ngay khi nhận keydown để số đo trông nhanh hơn. | Bỏ qua điều kiện luật hoặc queue; giao diện hứa một kết quả chưa xảy ra. | Phân biệt phản hồi “đã nhận” với “đã chấp nhận”; chốt dấu ở `tick` rồi mới trình bày kết quả. |
| In nhiều chữ số sau dấu phẩy rồi suy ra độ chính xác cao. | Định dạng không phục hồi độ phân giải hoặc đồng bộ thiếu; kết luận vượt bằng chứng. | Báo công cụ, phạm vi, độ phân giải và bất định; làm tròn phù hợp thay vì diễn giải độ dài chuỗi số. |
| Ghi `R=0` khi callback trình bày ném lỗi, hoặc cho retry cấp lại một dấu. | Thiếu mốc bị biến thành mẫu nhanh giả; retry còn có thể nhân đôi hệ quả đã commit. | Giữ `R=null` và `renderError=true`, giữ nguyên commit; dựng lại từ snapshot mà không gọi lại đường cấp dấu. |

## Bài thực hành

### Bài 1. Đọc đúng các mốc

Một bản ghi cùng `Window` có `E=2000`, `H=2004`, `A=2020`, `R=2021` ms. Một camera ngoài cho kết quả `D-P` trong khoảng 29–34 ms theo cách đánh dấu của nhóm. Không có phép đồng bộ timestamp giữa camera và ứng dụng.

Hãy tính bốn chênh lệch nội bộ của phần 2.1; đặt tên chính xác cho chúng. Có thể lấy 29 trừ 21 để kết luận phần thiết bị mất 8 ms hay không? Nêu một thứ nhóm cần giữ khi so sánh bản dựng sau.

### Bài 2. Lần giữ không được lén trở thành một mẫu nhanh

Dùng chính sách của lớp `Probe`, phím tắt chế độ hold, chèn 80 ms. Giả sử `H=1000`, `E=998` ms, phiên chưa hoàn thành và chưa có pending. Các callback tick diễn ra ở 1200, 1490, 1520 và 1600 ms. Trong ca A, keyup tới ở 1400 ms. Trong ca B độc lập, keyup tới ở 1510 ms. Callback ghi DOM khi commit trả `R=A+0,5` ms.

Với mỗi ca, nêu khi nào lệnh hợp lệ, có commit không, `step` tăng hay không và mẫu latency nào được báo. Tại sao không được điền độ trễ 0 cho ca A?

### Bài 3. Đọc báo cáo mà không che rào cản

Hai cấu hình cùng tác vụ không có thời hạn được thử bằng dữ liệu giả định sau:

- A: 20 lần bắt đầu nhiệm vụ, 20 hoàn thành; các proxy `H -> DOM` của thao tác đã commit có P50=12 ms, P95=25 ms.
- B: 20 lần bắt đầu nhiệm vụ, 12 hoàn thành, tám dừng vì không thể thực hiện tổ hợp bắt buộc; proxy của thao tác đã commit có P50=8 ms, P95=18 ms.
- Chưa có phép đo ngoài đầu vào–photon; chưa thử đường menu chỉ bằng bàn phím.

Viết kết luận không quá bốn câu, nêu một thay đổi điều khiển cần thử và một nhiệm vụ đầu-cuối còn thiếu. Có nên dùng chỉ hai cặp phân vị để kết luận B tốt hơn cho mọi người không?

### Bài 4. Đối soát mẫu thiếu, lỗi trình bày và mẫu số

Dùng một `Probe` mới, `run=1`, `step=0`, bộ đệm chưa tràn. Mọi lần `offer` đều có `source="native-click"`, `mode="tap"`, `delayMs=0`; không có lời gọi nào khác ngoài bảng. Các mốc có đơn vị ms và cùng miền thời gian. `E=null` nghĩa là timestamp sự kiện chưa được chấp nhận làm bằng chứng, không phải sự kiện tới ở thời điểm 0. Callback `writeDOM` không gọi ngược vào `Probe`.

| Thứ tự | Thao tác |
| --- | --- |
| 1 | `offer` với `E=100`, `H=104`; `tick(112)` ghi DOM thành công và trả `R=113`. |
| 2 | `offer` với `E=null`, `H=120`; `tick(128)` trả `R=129`. |
| 3 | `offer` với `E=140`, `H=142`; trước khi tick, gọi thêm `offer` với `E=143`, `H=144`. |
| 4 | `cancel("left-play-area")`; sau đó `tick(150)` không có pending. |
| 5 | `offer` với `E=160`, `H=162`; `tick(176)` có callback ghi DOM ném lỗi. |
| 6 | `offer` với `E=180`, `H=182`; `tick(192)` trả `R=194`. |
| 7 | `offer` với `E=200`, `H=202` sau khi nhiệm vụ đã hoàn thành. |

Lập bảng gồm `step`, kết quả lời gọi, số mẫu commit và pending sau mỗi hàng. Đối soát `queued`, `busy`, `blocked`, `cancelled`, `evicted` cuối ca; liệt kê `H→DOM` và `E→DOM` hợp lệ để tính P50/P95 nearest-rank cùng số mẫu của từng phép đo. Đề xuất cách khôi phục giao diện sau hàng 5 mà không cộng lại dấu; nêu vì sao báo cáo này vẫn chưa chứng minh người thử dùng được toàn bộ đường cài đặt.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** `H-E=4 ms` là chênh lệch từ timestamp sự kiện tới đầu handler; `A-H=16 ms` là chờ/xử lý tới commit của luật; `R-A=1 ms` là từ commit tới sau ghi DOM; `R-E=21 ms` là proxy sự kiện–ghi DOM. Không lấy 29−21 để kết luận phần thiết bị, vì hai phép đo có mốc/miền và độ bất định khác nhau, chưa có phép ghép sự kiện/căn chỉnh phù hợp. Một điều kiện cần giữ là cùng cấu hình hiển thị, thiết bị và tải, đồng thời ghi đúng build và phương pháp; chỉ giữ tên tác vụ là chưa đủ.

**Bài 2.** Mốc giữ là 1500 ms, readyAt là 1580 ms. Ca A thả ở 1400, trước mốc giữ nên bị hủy. Các tick sau không commit yêu cầu đó; `step` không tăng, tăng bộ đếm hủy, không có mẫu commit. Không có phép đo hoàn thành không đồng nghĩa hệ thống hoàn thành trong 0 ms. Ca B thả ở 1510, sau mốc giữ nên yêu cầu vẫn hợp lệ trong phần delay; tick1520 chưa đủ1580, tick1600 commit. `A-H=600 ms`, `R-A=0,5 ms`, `H->DOM=600,5 ms`, `E->DOM=602,5 ms`. Phần 500 ms giữ và 80 ms chèn là có chủ đích, phần chờ tới tick1600 là lịch tiếp nhận trong ca này.

**Bài 3.** Có thể viết: “B có proxy nội bộ thấp hơn trong những thao tác đã commit ở điều kiện thử này, nhưng tám trong 20 nhiệm vụ không hoàn thành vì yêu cầu tổ hợp. Chưa có bằng chứng để kết luận độ trễ đầu cuối hoặc khả năng dùng tốt hơn cho mọi người. Cần thử hành động thay thế bằng một lần bấm, giữ cùng luật kết quả và ghi cả hoàn thành/hủy/trợ giúp. Còn thiếu nhiệm vụ từ mở menu đến đổi điều khiển và quay lại chơi chỉ bằng bàn phím.” Không dùng hai cặp phân vị để xóa bỏ mẫu số không hoàn thành.

**Bài 4.** Dấu và mẫu commit đi theo luật, không phụ thuộc việc lấy đủ timestamp hoặc trình bày thành công:

| Sau hàng | Kết quả chính | `step` | Mẫu commit giữ lại | Pending |
| --- | --- | ---: | ---: | --- |
| 1 | `queued`, rồi commit có `R=113` | 1 | 1 | Không |
| 2 | `queued`, rồi commit có `R=129`, `E` không biết | 2 | 2 | Không |
| 3 | Lần đầu `queued`, lần sau `busy` | 2 | 2 | Lệnh `H=142` |
| 4 | Hủy thành công; tick không commit | 2 | 2 | Không |
| 5 | Commit vẫn xảy ra; `R=null`, `renderError=true` | 3 | 3 | Không |
| 6 | Commit có `R=194`, hoàn thành | 4 | 4 | Không |
| 7 | `finished`, không vào chờ | 4 | 4 | Không |

Cuối ca: `queued=5`, `busy=1`, `blocked=1`, `cancelled=1`, `evicted=0`. Bảy lần gọi `offer` gồm năm lần được xếp, một lần bận và một lần sau hoàn thành. Năm lệnh vào chờ được đối soát bằng bốn commit cộng một hủy, không còn pending. Không được lấy bốn mẫu commit làm mẫu số cho tỷ lệ bận của tất cả lần gọi.

Một nhóm `native-click/tap/delay=0` có `committed=4`, nhưng `validH=3` với dãy `9, 9, 12 ms`: P50=9 ms, P95=12 ms. `validE=2` với dãy `13, 14 ms`: P50=13 ms, P95=14 ms. Lượt `H=120` vẫn có proxy từ handler tới DOM dù thiếu `E`; lượt ghi DOM lỗi không có proxy kết thúc tại `R`. Riêng lượt lỗi vẫn giữ `A-H=14 ms`, vì mốc commit đã biết; không xóa toàn bộ dữ kiện chỉ vì một mốc bị thiếu.

Sau hàng 5, sửa nguyên nhân render và vẽ lại `run/step` từ trạng thái hiện tại mà không gửi lại `offer`, không tăng `step`, cũng không lấp `R` cũ bằng timestamp lần vẽ sửa. Phải ghi lần sửa giao diện thành loại dấu vết khác nếu cần đo nó. Các con số của ca là dữ liệu giả lập, cỡ mẫu nhỏ và chưa có người thử; cần nhiệm vụ riêng đi từ menu, đổi điều khiển, quay lại chơi và thoát bằng đường họ chọn trước khi kết luận về khả năng tiếp cận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một game giữ FPS ổn định vẫn có thể có các thao tác được chấp nhận rất muộn?
2. Một sự kiện tổng hợp có `isTrusted=false` nhưng handler chạy được: tại sao mẫu vẫn có thể giữ `H→DOM` mà không báo `E→DOM`?
3. Với thao tác giữ 500 ms rồi chèn thêm 80 ms, phần thời gian nào là điều kiện chủ đích và phần nào còn cần xem lịch callback?
4. Vì sao một lựa chọn “Bấm một lần” phải được kiểm tra từ màn cài đặt tới gameplay, không chỉ bằng cách gọi trực tiếp hàm đổi chế độ?
5. Nếu nhóm chỉ giữ 200 mẫu cuối của phiên dài, cần báo gì và không được tuyên bố gì về phân phối toàn phiên?
6. Callback ghi DOM ném lỗi sau commit: vì sao gọi lại đường cấp dấu vừa làm sai luật vừa làm báo cáo độ trễ khó tin?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. FPS chỉ mô tả một nhịp hình ảnh, không xác định thời điểm lấy input, độ dài queue hoặc điểm luật nhận lệnh. Một queue chậm vẫn có thể được vẽ đều; cần đối chiếu mốc sự kiện, handler và commit của cùng thao tác.
2. Timestamp của sự kiện không được mẫu chấp nhận làm bằng chứng đường thiết bị, nhưng handler và ghi DOM vẫn có thể được đo bằng cùng đồng hồ nội bộ. Giữ `E=null` để không trộn sự kiện tổng hợp với sự kiện người dùng; proxy còn lại không chứng minh độ trễ phần cứng.
3. Mẫu chủ đích yêu cầu giữ tới `H+500` và chờ tới `H+580`. Commit chỉ xảy ra ở tick đủ điều kiện tiếp theo, nên phần từ readyAt tới tick phụ thuộc lịch; `R-A` lại là khoảng tới sau ghi DOM, chưa phải trình bày màn hình.
4. Người cần tùy chọn có thể bị chặn bởi focus, đường menu hoặc yêu cầu thiết bị trước khi tới được nó. Gọi hàm thành công chỉ chứng minh đường mã hẹp, chưa chứng minh khả năng tự chọn và dùng phương án thay thế đầu-cuối.
5. Phải nêu phạm vi 200 mẫu gần nhất, số mẫu đã bị đẩy, cách nhóm điều kiện và các lần hủy/bận. Không gọi P95 của phần đuôi bộ đệm là P95 của toàn phiên; muốn kết luận rộng hơn phải có dữ liệu và quy trình lưu phù hợp.
6. Luật đã tăng `step` nên gửi lại như một hành động mới có thể cấp dấu hai lần. Việc đo lần retry còn thay đổi mốc đầu/cuối của cùng kết quả; giữ lỗi và mốc thiếu, rồi dựng lại từ snapshot mà không sửa lịch sử commit.

</details>

## Checklist nghiệm thu phép đánh giá điều khiển

- [ ] Ghi tên từng mốc `E/H/A/R` cùng đơn vị và miền đồng hồ; mốc không biết được giữ `null`.
- [ ] Đặt tên proxy ghi DOM khác với đầu vào–photon và thời gian hoàn thành nhiệm vụ.
- [ ] Giữ cấu hình, build, thiết bị, đường nhập, mode và trễ chèn khi so hai điều kiện.
- [ ] Kiểm tra ngưỡng giữ và tick đủ điều kiện; không gán toàn bộ thời gian giữ thành lỗi hiệu năng.
- [ ] Đối soát lần gọi, vào chờ, bận, hủy, commit và sau hoàn thành bằng mẫu số phù hợp.
- [ ] Báo số mẫu hợp lệ của từng loại proxy, quy tắc phân vị và số bị đẩy khỏi bộ đệm.
- [ ] Xác nhận mất focus, đổi cấu hình và chơi lại không làm lệnh đã hủy commit về sau.
- [ ] Xác nhận render lỗi không cấp lại dấu, không biến timestamp thiếu thành 0 và không sửa lịch sử bằng lần vẽ phục hồi.
- [ ] Thử từ mở cài đặt, đổi phím/chế độ, quay lại gameplay tới thoát bằng đường điều khiển đã chọn.
- [ ] Kiểm tra nhãn, focus, đường bấm thay giữ và cách biết hành động đã nhận/đã chấp nhận mà không ép người thử tiếp tục khi khó chịu.
- [ ] Ghi rõ điều gì mới là giả lập hoặc proxy, điều gì đã thử thực tế và điều gì chưa đủ chứng cứ để kết luận.

## Ghi nhớ khi đưa đánh giá vào vòng chơi thử

Bắt đầu bằng hành vi cần kiểm chứng, không bằng một ngưỡng độ trễ sao chép từ game khác. Đặt mốc đo theo bằng chứng có thật; giữ các lần hủy và không hoàn thành; kiểm tra đường thay thế qua cả cài đặt lẫn gameplay. Sau mỗi thay đổi, xác minh lại rằng một ý định chỉ sinh đúng số hệ quả luật cho phép, rồi mới đối chiếu độ đáp ứng và trải nghiệm sử dụng.

## Tài liệu tham khảo

- [MDN — Event.timeStamp](https://developer.mozilla.org/en-US/docs/Web/API/Event/timeStamp): đối chiếu thời điểm tạo sự kiện, time origin và giới hạn độ chính xác; không suy timestamp này thành mốc ngón tay vật lý.
- [MDN — Performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now): tra đồng hồ tương đối và đơn vị dùng trong phép đo nội bộ của mẫu.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra thời điểm callback, tính một lần và hành vi thường gặp khi chạy nền; dùng để giữ ranh giới giữa ghi DOM và trình bày.
- [Xbox Accessibility Guideline 107 — Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input): hướng dẫn chính thức về cơ chế nhập thay thế, đổi ánh xạ, thời gian giữ, chuỗi thao tác và điều hướng; các luật và số liệu của demo là thiết kế riêng của bài.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): tra tiêu chí Web cụ thể về bàn phím, focus, thời gian và thao tác con trỏ; việc dùng một số thực hành trong mẫu không phải tuyên bố tuân thủ toàn bộ chuẩn.
- [W3C — Event Timing API, bản thảo](https://www.w3.org/TR/event-timing/): tham khảo phép phân rã sự kiện thành chờ xử lý, thời gian handler và phần trình bày do trình duyệt quan sát. Đây là tài liệu đang phát triển; khi dùng API cần kiểm tra hỗ trợ và độ lượng tử, không coi nó là cảm biến phần cứng đầu vào–photon.
