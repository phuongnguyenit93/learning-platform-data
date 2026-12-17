# Kiểm tra tên điều khiển, thông báo và thao tác biểu mẫu bằng trình đọc màn hình Orca trên Ubuntu

## 1. Mục tiêu và phạm vi

Một giao diện máy trạm chưa dùng được chỉ vì các nút đều hiện rõ. Người dùng cần biết mình đang ở đâu, điều khiển có tác dụng gì, thao tác đã thành công hay chưa và phải sửa lỗi nhập liệu ở chỗ nào.

Sau bài này, bạn có thể:

- Kiểm tra tên truy cập, vai trò, giá trị và trạng thái của điều khiển bằng Orca.
- Phân biệt đọc nội dung với nhập dữ liệu vào biểu mẫu.
- Kiểm tra thông báo mà không dựa vào màu sắc hoặc vị trí xuất hiện.
- Ghi lại một lỗi đủ rõ để quản trị viên hoặc nhóm phát triển tái hiện.

Bối cảnh thực hành là **Ubuntu Desktop 24.04 LTS, GNOME, Orca và Firefox** trong phiên đồ họa của người dùng thường. Bản Ubuntu, bản Orca, ngôn ngữ giao diện và cách gán phím có thể làm lời đọc khác nhau. Đây là bài quản trị và chẩn đoán máy trạm Linux, không phải hướng dẫn dùng Orca trong một phiên SSH thuần văn bản. Không cần đổi nhân, cấu hình mạng, nâng cấp LTS hay cài lại APT/Snap để thực hiện phép kiểm tra này.

## 2. Orca đang nhận thông tin gì?

Trên Ubuntu, AT-SPI cung cấp giao diện để công nghệ hỗ trợ lấy tên, vai trò, trạng thái của đối tượng và nhận sự kiện. Orca sử dụng thông tin trợ năng từ ứng dụng để trình bày giao diện bằng lời nói hoặc chữ nổi; không nên hình dung phép kiểm tra này là chỉ đọc chữ từ ảnh chụp màn hình. Xem [kiến trúc trợ năng của Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/24.04/explanation/accessibility-stack/).

Mô hình chẩn đoán đơn giản:

```text
Ứng dụng / nội dung web
        ↓ thông tin trợ năng và sự kiện
Bộ công cụ giao diện / trình duyệt → AT-SPI
        ↓
Orca → giọng đọc / màn hình chữ nổi
```

Một nút có biểu tượng đẹp nhưng thiếu tên truy cập vẫn có thể được đọc như một nút không rõ mục đích. Ngược lại, nghe được tên nút chưa chứng minh rằng bạn có thể kích hoạt nó bằng bàn phím. Hai phép kiểm tra cần được thực hiện riêng.

### Bốn thông tin cốt lõi

| Thông tin | Câu hỏi khi nghe Orca |
| --- | --- |
| Tên truy cập, accessible name | Tôi có biết điều khiển này làm gì không? |
| Vai trò, role | Đây là ô nhập, nút hay ô đánh dấu? |
| Trạng thái, state | Đang chọn, bắt buộc, không hợp lệ hay bị vô hiệu hóa? |
| Giá trị, value | Nội dung hoặc lựa chọn hiện tại là gì? |

Tên không đồng nghĩa với `id` trong mã nguồn. Vai trò cũng không nên được suy ra từ hình dáng. Đây là các khía cạnh được giải thích trong [WCAG: Name, Role, Value](https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html).

## 3. Chuẩn bị phiên kiểm tra

### Bật Orca và xác nhận có tiếng nói

1. Lưu công việc đang mở, đặt âm lượng vừa nghe và kiểm tra đúng thiết bị đầu ra.
2. Nếu Orca chưa bật, nhấn **Super + Alt + S**. Super thường là phím mang biểu tượng Windows.
3. Có thể bật qua Settings → Accessibility → Seeing → Screen Reader. Tên mục có thể được dịch.
4. Nếu Firefox đã chạy trước khi bật Orca, lưu công việc trong trình duyệt rồi đóng và mở lại Firefox.

Ubuntu Desktop cài Orca mặc định; bản cài tùy biến có thể không có. Hãy giải quyết việc thiếu gói bằng quy trình quản lý phần mềm của máy trước khi kiểm tra, thay vì coi đó là lỗi biểu mẫu. Các bước bật và khởi động lại Firefox dựa trên [hướng dẫn Ubuntu 24.04](https://ubuntu.com/desktop/docs/en/24.04/how-to/accessibility/orca/read-screen-aloud/).

**Không nhấn liên tục tổ hợp bật/tắt để “thử cho chắc”.** Bạn có thể vừa bật rồi lại tắt Orca. Trước tiên hãy nghe phản hồi hoặc kiểm tra trạng thái Screen Reader.

### Xác định phím Orca Modifier

Trong bài, ký hiệu **Orca** trong tổ hợp phím nghĩa là **Orca Modifier**, không phải một phím có chữ Orca:

- Bố cục Desktop mặc định: `Insert` hoặc `KP_Insert` trên bàn phím số.
- Bố cục Laptop mặc định: `CapsLock`.

Bố cục phím Orca là một thiết lập riêng; dùng máy tính xách tay không đảm bảo Orca đang ở bố cục Laptop. Có thể đã tồn tại cấu hình cá nhân khác với mặc định. Tham khảo [The Orca Modifier](https://help.gnome.org/orca/howto_the_orca_modifier.html).

| Nhu cầu | Phím thông dụng |
| --- | --- |
| Vào Learn Mode để nghe chức năng phím | Orca + H |
| Thoát Learn Mode | Esc |
| Mở Orca Preferences | Orca + Space |

Learn Mode giúp khám phá lệnh mà không dùng chúng như một thao tác kiểm tra thật. **Thoát chế độ này trước khi điền biểu mẫu.** Xem [Learn Mode](https://help.gnome.org/orca/howto_learn_modes.html). Có thể xem hoặc chỉnh phím trong thẻ Key Bindings của Preferences; không cần gán lại toàn bộ phím cho bài này. Xem [Keybindings](https://help.gnome.org/orca/howto_key_bindings.html).

Trước khi bắt đầu, ghi Ubuntu, loại phiên Wayland/Xorg, phiên bản Orca và Firefox, bố cục Orca, ngôn ngữ và mức chi tiết lời đọc. Đây là điều kiện tái hiện, không phải lý do để loại bỏ phản ánh của người dùng.

## 4. Đọc tài liệu và thao tác điều khiển là hai việc khác nhau

Trong nội dung web:

- **Browse mode** phục vụ đọc và di chuyển theo cấu trúc tài liệu.
- **Focus mode** cho phép tương tác với điều khiển, chẳng hạn gõ vào ô nhập.

`Tab` và `Shift + Tab` di chuyển qua các đối tượng nhận focus. Khi cần dùng lệnh di chuyển theo cấu trúc, hãy ở browse mode; `Orca + A` chuyển giữa browse và focus. Orca có thể tự chuyển chế độ tùy ứng dụng và thiết lập. Xem [Filling out forms](https://help.gnome.org/orca/howto_forms.html).

Một số lệnh mặc định trong nội dung hỗ trợ structural navigation:

| Phím | Mục đích |
| --- | --- |
| H / Shift + H | Đến tiêu đề tiếp / trước |
| F / Shift + F | Đến trường biểu mẫu tiếp / trước |
| B / Shift + B | Đến nút tiếp / trước |

Đây là lệnh Orca trong tài liệu phù hợp, **không phải phím điều hướng chung cho mọi cửa sổ GNOME**. Xem [Structural Navigation Commands](https://help.gnome.org/orca/commands_structural_navigation.html).

Nếu nhấn `F` mà chữ “f” xuất hiện trong ô nhập, đừng vội kết luận trường không truy cập được. Hãy kiểm tra chế độ và focus. Với biểu mẫu đơn giản, có thể tiếp tục bằng `Tab` thay vì dùng structural navigation. Trong ứng dụng desktop bản địa, ưu tiên phím điều hướng của chính ứng dụng, như Tab, Shift + Tab và phím mũi tên trong nhóm lựa chọn.

## 5. Tiêu chí quan sát trước khi thực hành

### 5.1. Tên điều khiển phải giúp hiểu mục đích

Trên web, nhãn `label` liên kết với ô nhập giúp công nghệ hỗ trợ xác định đúng tên. Thuộc tính `for` phải trùng với `id` của điều khiển được gắn nhãn. Nút có chữ rõ nghĩa cũng dễ hiểu hơn nút chỉ có biểu tượng. Xem [W3C WAI: Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/).

Khi kiểm tra, đừng chỉ hỏi “có phát âm thanh không?”. Hãy thử trả lời mà không nhìn bố cục: **đây là dữ liệu gì và cần nhập như thế nào?** Hướng dẫn định dạng hoặc yêu cầu bắt buộc cần được cung cấp cho người nhập. Xem [WCAG: Labels or Instructions](https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html).

### 5.2. Đọc được không đồng nghĩa với thao tác được

Cần tự nhập, sửa và kích hoạt điều khiển bằng bàn phím. Với các phần tử HTML chuẩn trong ví dụ bên dưới, Space đổi trạng thái ô đánh dấu; Enter hoặc Space kích hoạt nút khi nút đang nhận focus. Không dùng chuột thay cho bước bị kẹt. Nguyên tắc vận hành bằng bàn phím được giải thích trong [WCAG: Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html).

Đồng thời ghi thứ tự focus. Thứ tự cần giữ được ý nghĩa và khả năng thao tác, không nhất thiết trùng từng tọa độ trên màn hình. Đừng thêm `tabindex` dương chỉ để “chữa” một thứ tự khó hiểu. Xem [WCAG: Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html).

### 5.3. Phân biệt ba loại phản hồi

| Loại | Điều cần xác nhận |
| --- | --- |
| Trạng thái điều khiển | Sau khi đổi lựa chọn, người dùng biết đang chọn hay bỏ chọn |
| Thông báo trong trang | Kết quả mới được thông báo mà không buộc người dùng đi tìm bằng mắt |
| Thông báo desktop | Có thể nhận biết thông tin của ứng dụng/hệ thống ngoài nội dung trang |

Đối với web, thông báo trạng thái như kết quả thao tác có thể cần được trình bày **không nhận focus**. Đừng tự chuyển focus tới mọi câu “hoàn tất”. Xem [WCAG: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

Với ví dụ này, `role="status"` phù hợp cho kết quả xem trước không khẩn cấp. Vai trò này có ngữ nghĩa live region với mức `polite` và tính nguyên khối `atomic` mặc định: thông tin được đề nghị đọc khi phù hợp, không nhằm ngắt mọi lời nói đang có. Không thay bằng `alert` chỉ để làm tiếng đọc mạnh hơn. Xem [WAI-ARIA 1.2: status](https://www.w3.org/TR/wai-aria-1.2/#status).

## 6. Ví dụ thực hành duy nhất: biểu mẫu xem trước hồ sơ máy trạm

### 6.1. Đề bài và giới hạn an toàn

Bạn cần kiểm tra một biểu mẫu có:

- Ô tên hồ sơ bắt buộc.
- Ô đánh dấu hồ sơ ưu tiên.
- Nút xem trước.
- Lỗi nhập thiếu dữ liệu và thông báo kết quả.

Đây là **mô phỏng do bài học xây dựng**, chạy trong một tệp HTML cục bộ. Nó không đổi tên máy, không ghi cấu hình Ubuntu, không gửi mạng và không lưu hồ sơ vào cơ sở dữ liệu. Chỉ dùng dữ liệu giả. Không cần `sudo`, máy chủ web hay thư viện ngoài.

Tạo tệp văn bản UTF-8 tên `orca-lab.html` trong thư mục Home bằng trình soạn thảo bạn sử dụng được. Dán toàn bộ nội dung dưới đây. Bảo đảm đuôi tệp là `.html`, không phải `.html.txt`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Kiểm tra Orca: hồ sơ máy trạm</title>
</head>
<body>
<main>
  <h1>Xem trước hồ sơ máy trạm</h1>
  <p>Bài mô phỏng cục bộ. Không lưu hoặc đổi cấu hình hệ thống.</p>

  <form id="profile-form" novalidate>
    <p>
      <label for="profile-name">Tên hồ sơ (bắt buộc)</label><br>
      <input id="profile-name" type="text" required
             autocomplete="off"
             aria-describedby="name-help name-error">
    </p>
    <p id="name-help">Dùng tên giả, ví dụ May-tram-lab.</p>
    <p id="name-error"></p>

    <p>
      <input id="priority" type="checkbox">
      <label for="priority">Hồ sơ ưu tiên</label>
    </p>
    <button type="submit" aria-controls="result">Xem trước hồ sơ</button>
  </form>

  <p id="result" role="status" aria-atomic="true"></p>
</main>
<script>
  const form = document.getElementById("profile-form");
  const nameInput = document.getElementById("profile-name");
  const priority = document.getElementById("priority");
  const error = document.getElementById("name-error");
  const result = document.getElementById("result");
  let previewCount = 0;

  nameInput.addEventListener("input", () => {
    if (nameInput.value.trim()) {
      nameInput.removeAttribute("aria-invalid");
      error.textContent = "";
    }
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const name = nameInput.value.trim();
    if (!name) {
      result.textContent = "";
      nameInput.setAttribute("aria-invalid", "true");
      error.textContent = "Tên hồ sơ đang trống. Hãy nhập một tên giả.";
      nameInput.focus();
      return;
    }

    nameInput.removeAttribute("aria-invalid");
    error.textContent = "";
    previewCount += 1;
    result.textContent =
      "Lần xem trước " + previewCount + ". Tên hồ sơ: " + name +
      ". Ưu tiên: " + (priority.checked ? "có" : "không") +
      ". Đây là mô phỏng, chưa lưu cấu hình.";
  });
</script>
</body>
</html>
```

Dùng Firefox mở tệp qua `Ctrl + O`. Nếu trình duyệt chỉ hiển thị mã, kiểm tra loại tệp và phần mở rộng. Tệp này không cần được tải lên website nào.

### 6.2. Thực hiện phép kiểm tra

**Lượt 1: nhận diện và thứ tự điều khiển**

1. Đưa điểm đọc vào nội dung trang. Ở browse mode, đọc tiêu đề rồi dùng `F` tìm ô tên hồ sơ.
2. Nghe tên, vai trò ô nhập, yêu cầu bắt buộc và phần hướng dẫn. Không yêu cầu Orca đọc đúng một câu cố định.
3. Dùng `Tab` đi đến ô đánh dấu rồi nút xem trước; dùng `Shift + Tab` đi ngược lại.
4. Ghi xem có điều khiển vô danh hoặc bước nhảy focus khó hiểu không. Không đếm số lần Tab từ thanh địa chỉ, vì đó còn là giao diện trình duyệt.

**Lượt 2: đường đi lỗi**

1. Giữ ô tên trống. Đi tới nút “Xem trước hồ sơ” bằng Tab và nhấn Enter.
2. Xác nhận focus quay về ô tên.
3. Nghe thông tin lỗi: ô nào thiếu dữ liệu và cần làm gì. Nếu chỉ nghe trạng thái không hợp lệ mà chưa rõ nội dung lỗi, đọc phần mô tả hoặc vùng văn bản liên quan và ghi chính xác điều còn thiếu.

Lỗi không được chỉ thể hiện bằng màu đỏ. Khi phát hiện lỗi nhập liệu, cần xác định trường lỗi và mô tả lỗi bằng văn bản. Xem [WCAG: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html).

**Lượt 3: đường đi thành công**

1. Nhập `May-tram-lab` vào ô tên trong focus mode.
2. Tab đến “Hồ sơ ưu tiên”. Nhấn Space một lần; nghe trạng thái đã chọn.
3. Tab đến nút xem trước, nhấn Enter rồi ngừng gõ để nghe phản hồi.
4. Xác nhận có thông tin tên, ưu tiên “có” và lời nhắc đây chỉ là mô phỏng. Focus không bị mã của trang chuyển sang đoạn kết quả.
5. Khi vẫn ở nút, kích hoạt lần nữa. Số lần xem trước tăng để tạo một cập nhật nội dung mới, thay vì trông đợi đọc lại một chuỗi hoàn toàn không đổi.
6. Quay lại ô đánh dấu, bỏ chọn và xem trước lần nữa. Đối chiếu kết quả ưu tiên “không”.

Lời đọc mong đợi là **nội dung và trạng thái có ý nghĩa tương đương**, không phải một bản chép âm tiết. Các kết quả trên là tiêu chí để bạn kiểm chứng trên máy, không phải tuyên bố đã chạy thử mọi tổ hợp phiên bản.

### 6.3. Tự đối chiếu sau khi làm

| Điểm kiểm tra | Kết quả dự kiến của ví dụ |
| --- | --- |
| Tên ô nhập | Nghe được “Tên hồ sơ”, không chỉ “text” hoặc “entry” |
| Giá trị | Có thể nhập, đọc lại và sửa May-tram-lab |
| Ô đánh dấu | Nghe được “Hồ sơ ưu tiên” và phân biệt chọn/bỏ chọn |
| Nút | Có tên “Xem trước hồ sơ”, kích hoạt được bằng bàn phím |
| Nhập trống | Không tạo kết quả thành công; trở lại ô tên, có văn bản lỗi |
| Nhập hợp lệ | Thông báo kết quả được trình bày, không cưỡng ép focus sang kết quả |
| Điều hướng | Đi xuôi và ngược giữa ba điều khiển mà không bị mắc kẹt |

Trong mã, `novalidate` tắt hộp kiểm tra hợp lệ tự động của trình duyệt để bài tập dùng một đường xử lý lỗi rõ ràng. Thuộc tính `required` vẫn mô tả yêu cầu của ô. Lỗi được nối qua `aria-describedby` và trạng thái `aria-invalid`; kết quả thành công dùng vùng status đã tồn tại từ khi trang mở. Không biến mọi đoạn văn thành điểm Tab.

Đóng tab khi kết thúc. Tệp thực hành có thể được giữ hoặc xóa như tệp cá nhân thông thường; không có thay đổi cấu hình hệ thống cần hoàn tác.

## 7. Khi thông báo bị bỏ lỡ

Live region trong trang web và lịch sử thông báo desktop không phải cùng một danh sách. Orca có khả năng điều chỉnh hỗ trợ live region, mức ưu tiên và xem lại các thông điệp live region gần đây. Nếu thông báo trong ví dụ im lặng, kiểm tra thiết lập hỗ trợ live region trước khi kết luận trang không phát sự kiện. Xem [Orca: Live Regions](https://help.gnome.org/orca/howto_live_regions.html).

Đối với thông báo GNOME, tiếp tục gõ hoặc đổi focus có thể ngắt lời đọc. Orca cung cấp lệnh xem thông báo gần nhất, trước đó và danh sách thông báo; tài liệu GNOME nêu các lệnh xem lại này mặc định chưa được gán phím. Tìm trong Key Bindings thay vì thử một tổ hợp đoán được. Đây không phải bằng chứng rằng thông báo web sẽ xuất hiện trong lịch sử desktop. Xem [Orca: Notifications](https://help.gnome.org/orca/howto_notifications.html).

Trong kiểm tra thực tế, ghi riêng:

- Thông báo có xuất hiện và có được đọc tự động không?
- Nếu lời đọc bị ngắt, có cách tìm lại nội dung không?
- Focus đang ở đâu trước và sau thông báo?
- Nội dung có đủ để biết cần làm gì tiếp theo không?

Không kiểm tra bằng cách tạo cảnh báo pin yếu, ngắt mạng hoặc thực hiện thay đổi quản trị có rủi ro.

## 8. Khoanh vùng vấn đề mà không sửa hệ thống tùy tiện

| Hiện tượng | Bước kiểm tra tiếp theo |
| --- | --- |
| Không nghe Orca ở bất cứ cửa sổ nào | Kiểm tra Screen Reader, âm lượng và đầu ra âm thanh; thử Learn Mode |
| Đọc được desktop nhưng không đọc nội dung Firefox | Lưu công việc, đóng Firefox; bật Orca trước rồi mở lại Firefox |
| Phím Orca không hoạt động ổn định | Xác nhận modifier và bố cục; kiểm tra có đang ở Learn Mode không |
| Gõ chữ thay vì di chuyển theo cấu trúc | Kiểm tra focus mode/browse mode và vị trí focus |
| Chỉ một điều khiển bị thiếu tên | So sánh với điều khiển khác; ghi đúng điều khiển và lời đọc |
| Có chữ kết quả nhưng không nghe cập nhật | Ngừng thao tác, kiểm tra live region và khả năng đọc trực tiếp nội dung |

Ubuntu có ghi nhận hạn chế của CapsLock modifier trong một số trường hợp trên 24.04, cùng vấn đề ứng dụng phải được mở sau khi bật Orca. Nếu đã xác định đúng triệu chứng, tham khảo [Improve screen reader usability](https://ubuntu.com/desktop/docs/en/24.04/how-to/troubleshoot/improve-screen-reader-usability/) để chọn biện pháp phù hợp. Không tự đổi phiên đồ họa, gỡ ứng dụng, đổi dạng gói Snap/deb hay cài lại desktop như bước đầu tiên.

Kết quả từ một ứng dụng không đại diện cho toàn bộ Ubuntu. Một lần không nghe thấy cũng chưa xác định được lỗi nằm ở ứng dụng, trình duyệt, thông tin trợ năng hay cấu hình Orca. Ghi bằng chứng trước, thay một yếu tố mỗi lần và thử lại đúng đường đi.

## 9. Ghi nhận kết quả và giới hạn kết luận

Mẫu ghi chép tối thiểu:

```text
Môi trường: Ubuntu ..., GNOME ..., Wayland/Xorg ...
Orca: ..., bố cục ..., modifier ..., ngôn ngữ ...
Ứng dụng/trình duyệt: ..., phiên bản ..., dạng gói nếu biết
Đối tượng kiểm tra: ...
Trạng thái ban đầu: ...
Các phím đã nhấn theo thứ tự: ...
Mong đợi: ...
Thực tế nghe được / không nghe được: ...
Focus trước và sau thao tác: ...
Tái hiện khi thử lại: có / không / chưa rõ
Kết luận: đạt / lỗi tái hiện / chưa kết luận
```

Không ghi “Orca không hoạt động” nếu thực tế chỉ một ô nhập không được đặt tên. Không ghi “đạt trợ năng toàn diện” chỉ vì biểu mẫu mẫu vượt qua các bước trên. Phép kiểm tra còn chưa bao phủ mọi hộp thoại, thành phần tùy biến, ngôn ngữ, thiết bị chữ nổi và nhu cầu sử dụng.

Khi ghi âm hoặc chụp màn hình để báo lỗi, chỉ dùng dữ liệu giả, xin phép nếu có người khác và che thông tin cá nhân. Một báo cáo tốt giúp bên nhận tái hiện đường đi, thay vì buộc họ đoán giao diện trông như thế nào.

## 10. Ghi nhớ

Kiểm tra bằng Orca là kiểm tra **khả năng hiểu và hoàn thành công việc**, không chỉ kiểm tra có tiếng đọc. Hãy tách tên/vai trò/trạng thái, đường đi bàn phím, lỗi nhập liệu và thông báo kết quả thành các quan sát riêng. Với máy trạm Ubuntu, cấu hình phiên và phiên bản ứng dụng là một phần của bằng chứng; sửa chữa chỉ nên bắt đầu sau khi đã khoanh vùng.

