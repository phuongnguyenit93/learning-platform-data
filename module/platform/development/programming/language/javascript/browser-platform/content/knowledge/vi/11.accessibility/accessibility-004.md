# Quản lý tiêu điểm khi mở, đóng và chuyển màn hình

> **Trọng tâm bài học:** Thiết kế đường đi của tiêu điểm cho việc mở tác vụ, đóng tác vụ và chuyển màn hình, thay vì gọi `focus()` sau mọi lần cập nhật DOM. **Nguyên tắc cốt lõi:** Mỗi giao dịch chỉ có một chủ sở hữu, chỉ chọn đích còn dùng được và phải từ bỏ quyền đặt tiêu điểm khi ý định của người dùng hoặc vòng đời thành phần đã thay đổi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt tiêu điểm bàn phím, trạng thái được chọn, vị trí cuộn và vị trí đọc của công nghệ hỗ trợ.
- Chọn đích tiêu điểm phù hợp khi mở nội dung, thay vì luôn chọn ô nhập hoặc nút đầu tiên.
- Dùng hộp thoại modal gốc của HTML và bổ sung chính sách trả tiêu điểm khi luồng công việc thay đổi.
- Chuyển màn hình bằng một giao dịch có thứ tự: cập nhật DOM, trạng thái điều hướng, tiêu đề tài liệu rồi mới đặt tiêu điểm.
- Ngăn callback cũ, lần render muộn hoặc quá trình tháo component giành lại tiêu điểm.
- Lập kịch bản kiểm thử bằng bàn phím và công nghệ hỗ trợ, đồng thời phân biệt điều kiểm tra được bằng mã với điều phải quan sát trong trình duyệt thật.

**Kiến thức nền:** biết chọn phần tử DOM, lắng nghe sự kiện, dùng `hidden`, đọc thuộc tính và viết hàm JavaScript. Không cần framework.

Một giao diện có thể đổi đúng nội dung nhưng vẫn làm người dùng lạc chỗ. Nút vừa mở hộp thoại còn giữ tiêu điểm ở phía sau; hộp thoại đóng nhưng nút mở đã biến mất; màn hình mới hiện ra trong khi bàn phím vẫn đi theo vùng cũ. Đây không chỉ là chuyện thêm một lệnh `focus()`. Cần quyết định **khi nào được di chuyển tiêu điểm, chuyển đến đâu, và ai chịu trách nhiệm trả người dùng về luồng công việc**.

Bài học sử dụng JavaScript chạy trong trình duyệt, DOM và sự kiện để xây dựng một phòng thực hành nhỏ: hai màn hình nội bộ và một hộp thoại chỉnh sửa ghi chú. Ví dụ không gọi mạng, không đọc dữ liệu cá nhân, không ghi bộ nhớ trình duyệt và không gửi biểu mẫu ra máy chủ. Mục đích là quan sát đường đi của tiêu điểm trước khi tích hợp cùng router, Fetch hoặc Web Components trong ứng dụng lớn hơn.

## 1. Hiểu đúng thứ mình đang quản lý

### 1.1. Tiêu điểm không phải con trỏ chuột hoặc vùng được tô màu

Tiêu điểm bàn phím là nơi nhận đầu vào bàn phím trong ngữ cảnh hiện tại. Trong tài liệu HTML thông thường, `document.activeElement` giúp quan sát phần tử đang nắm tiêu điểm. Tuy nhiên, đây không phải máy đo toàn bộ trải nghiệm tiếp cận: khi có iframe hoặc Shadow DOM, phần tử quan sát được ở tài liệu ngoài có thể là phần tử chứa; con trỏ đọc của trình đọc màn hình cũng không đồng nhất với tiêu điểm DOM.

Hãy tách bốn câu hỏi:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tiêu điểm | Phím tiếp theo tác động ở đâu? | Nút “Lưu ghi chú” |
| Trạng thái chọn | Mục nào được ứng dụng đánh dấu hiện hành? | Màn hình “Thực hành” |
| Vị trí cuộn | Vùng nào đang ở trong khung nhìn? | Đầu nội dung màn hình mới |
| Vị trí đọc | Người dùng công nghệ hỗ trợ đang khám phá đâu? | Một đoạn mô tả bên trong hộp thoại |

Chỉ đổi màu nút điều hướng không chuyển tiêu điểm. Chỉ gọi `scrollIntoView()` cũng không chuyển tiêu điểm. Ngược lại, tiêu điểm chuyển thành công không có nghĩa mọi trình đọc màn hình sẽ đọc chính xác cùng một câu.

Ví dụ:

```js
const heading = document.querySelector("#screen-title");

// Chỉ cuộn, không thay đổi nơi nhận bàn phím.
heading.scrollIntoView({ block: "nearest" });

// Đặt tiêu điểm; heading phải là một đích có thể nhận tiêu điểm.
heading.focus();
```

Một heading thông thường không phải điểm dừng Tab. Khi cần dùng nó làm mốc định hướng do chương trình đặt, thêm `tabindex="-1"` vào chính heading đó:

```html
<h2 id="screen-title" tabindex="-1">Thực hành quản lý tiêu điểm</h2>
```

Điều này không biến heading thành nút và không yêu cầu gán `role="button"`. Nó vẫn là heading. Giá trị `-1` phù hợp cho đích lập trình, không dùng để tạo thêm một điểm dừng Tab thường xuyên. Tránh dùng các giá trị `tabindex` dương để “vá” thứ tự bố cục. Cơ chế focus và thuộc tính này được định nghĩa trong [HTML Standard: Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus).

### 1.2. Không phải mọi thay đổi đều cần chuyển tiêu điểm

Một hợp đồng hợp lý cho sản phẩm học tập:

| Tình huống | Hành vi mặc định nên cân nhắc |
|---|---|
| Mở một chi tiết bổ sung nhỏ tại chỗ | Giữ ở nút mở, để người dùng đi tiếp theo thứ tự DOM |
| Mở modal yêu cầu một tác vụ riêng | Đưa vào bên trong modal |
| Đóng modal mà công việc phía sau không đổi | Trở về nút đã mở modal nếu còn dùng được |
| Lưu một mục mới và tiếp tục chỉnh mục đó | Có thể đến mục mới, nếu đây là bước tiếp theo đã thiết kế |
| Chuyển sang màn hình nội dung khác | Đến mốc đầu nội dung mới sau khi nó sẵn sàng |
| Cập nhật số lượng kết quả hoặc nhãn “Đã lưu” | Thường giữ nguyên, thông báo trạng thái khi cần |
| Tải lại nền một phần dữ liệu | Không tự giành tiêu điểm |
| Trang tải lần đầu | Không tự đặt vào ô nhập chỉ vì ô đó tồn tại |

Đây là quyết định thiết kế theo ngữ cảnh, không phải yêu cầu rằng mọi website phải focus heading sau mọi lần render. Điều cần giữ là đường đi có thể hiểu và thao tác được. [WCAG 2.4.3: Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order) giải thích mục tiêu về thứ tự duy trì ý nghĩa và khả năng vận hành.

**Nguyên tắc ngắn:** di chuyển tiêu điểm để nối lại công việc của người dùng, không phải để chứng minh ứng dụng vừa cập nhật.

## 2. Lập hợp đồng trước khi viết handler

Với mỗi thành phần có thể mở hoặc thay màn hình, ghi rõ:

1. **Tác nhân:** người dùng kích hoạt gì? Có thực sự yêu cầu chuyển ngữ cảnh không?
2. **Đích mở:** phần tử nào cung cấp đúng thông tin hoặc tác vụ đầu tiên?
3. **Phạm vi:** đây là nội dung tại chỗ, non-modal hay modal?
4. **Đích đóng:** trở về đâu nếu người mở còn tồn tại? Nếu không còn thì sao?
5. **Quyền ghi:** callback nào còn được phép thay đổi tiêu điểm sau một lần chờ?
6. **Kết thúc:** ai hủy listener, timer hoặc ý định chờ khi component bị tháo?

Trong demo của bài:

| Sự kiện | Chính sách |
|---|---|
| Vào trang lần đầu | Giữ hành vi ban đầu của trình duyệt |
| Kích hoạt nút đổi màn hình | Focus heading của màn hình vừa bật |
| Kích hoạt lại màn hình đang xem | Không tự nhảy tiêu điểm lên đầu |
| Mở chỉnh sửa | Focus ô ghi chú trong native modal |
| Lưu hoặc hủy | Ưu tiên nút mở; nếu không dùng được, đến heading màn hình hiện tại |
| Trước khi sự kiện đóng xử lý, tiêu điểm đã đến một đích hợp lệ khác | Không giành lại |
| Component đang bị tháo | Không chạy callback trả tiêu điểm riêng của component |
| Thông báo đã lưu | Cập nhật vùng trạng thái, không focus vùng trạng thái |

Hợp đồng này nhỏ hơn việc làm một thư viện dialog tổng quát. Đó là chủ ý: biết rõ phạm vi sẽ dễ kiểm tra đúng hơn việc viết một selector rồi gọi nó là “mọi phần tử có thể focus”.

## 3. Mở nội dung: lựa chọn mức can thiệp đúng

### 3.1. Nội dung mở rộng tại chỗ

Một đoạn hướng dẫn phụ không cần khóa cả trang. Dùng phần tử HTML phù hợp trước:

```html
<details>
  <summary>Vì sao cần trả tiêu điểm?</summary>
  <p>Để người dùng tiếp tục từ nơi đã mở tác vụ phụ.</p>
</details>
```

Không thêm handler focus vào đoạn văn mỗi khi `details` mở. Nếu chỉ muốn hiện thêm nội dung bên cạnh một nút, việc giữ tiêu điểm ở nút và để nội dung nằm ngay sau nó trong DOM thường dễ đoán hơn. Mở nội dung không đồng nghĩa “đưa người dùng đến một màn hình mới”.

Một thanh bên không modal cũng không nên tự chặn Tab như modal. Nếu thiết kế cho phép rời thanh bên để dùng phần còn lại, đó là một hợp đồng khác. Không thêm `aria-modal="true"` cho một bảng điều khiển chỉ vì nó có bóng đổ.

### 3.2. Modal gốc của HTML

Trong demo, chỉnh ghi chú là một tác vụ ngắn tách khỏi nội dung chính. Ta dùng `<dialog>` và `showModal()`, không dùng `div` rồi tự chặn toàn bộ phím Tab.

Native modal cung cấp hành vi nền tảng như làm phần còn lại của tài liệu không thể tương tác trong khi modal hoạt động, quản lý tiêu điểm ban đầu và cơ chế đóng theo nền tảng. Nội dung dialog vẫn phải có tên, đích ban đầu hợp lý và nút đóng rõ ràng. [WAI Technique H102](https://www.w3.org/WAI/WCAG22/Techniques/html/H102) trình bày các lợi ích của phần tử này, bao gồm giới hạn tiêu điểm trong nội dung modal và giao diện trình duyệt, không phải khóa người dùng khỏi thanh địa chỉ.

Phân biệt:

```js
dialog.show();       // Non-modal: không tạo cùng hợp đồng khóa nền.
dialog.showModal();  // Modal.
dialog.close();      // Kết thúc dialog bằng API.
```

Không chỉ gắn thuộc tính `open` rồi coi như đã có modal. Cũng không dùng `removeAttribute("open")` thay quy trình đóng: hãy sử dụng API đóng hoặc biểu mẫu `method="dialog"` để đi qua vòng đời phù hợp. Hành vi mở, đóng và các sự kiện liên quan được mô tả trong [HTML Standard: The dialog element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element).

### 3.3. Chọn đích ban đầu theo công việc

Có ba hướng thường gặp:

- **Tác vụ nhập ngắn:** một ô có nhãn rõ ràng có thể là đích đầu.
- **Nội dung dài hoặc có nhiều cấu trúc cần đọc:** cân nhắc heading hoặc đoạn mở đầu có `tabindex="-1"`.
- **Xác nhận hậu quả khó đảo ngược:** đừng mặc nhiên focus hành động gây hậu quả lớn nhất.

Không focus cả một khối rất dài chỉ để trình đọc màn hình phải đọc toàn bộ thành một chuỗi. Trong trường hợp nhiều đoạn, danh sách hoặc bảng, cấu trúc nội dung và khả năng tự khám phá quan trọng hơn một thông báo dài. Các lựa chọn này được phân tích trong [WAI-ARIA APG: Dialog Modal Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).

Ví dụ của bài có một ô nhập đơn giản. Dùng `autofocus` **bên trong dialog** để thể hiện ý định ban đầu, thay vì đặt autofocus vào biểu mẫu chính lúc tải trang:

```html
<dialog aria-labelledby="edit-title" aria-describedby="edit-help">
  <h2 id="edit-title">Chỉnh sửa ghi chú</h2>
  <p id="edit-help">Ghi chú chỉ nằm trong bộ nhớ của trang hiện tại.</p>
  <form method="dialog">
    <label for="note">Ghi chú</label>
    <input id="note" name="note" autofocus>
    <button type="submit" value="save">Lưu ghi chú</button>
    <button type="submit" value="cancel">Hủy</button>
  </form>
</dialog>
```

Không cần gắn `tabindex` lên chính `dialog` trong ví dụ này. Không sao chép nguyên tắc “focus nút đầu tiên” sang mọi hộp thoại.

## 4. Đóng nội dung: phục hồi luồng chứ không phục hồi một con trỏ cũ

### 4.1. Lưu nút mở và kiểm tra lại khi đóng

Lưu tham chiếu đến nút kích hoạt ngay lúc mở, không truy vấn lại bằng một nhãn có thể trùng:

```js
openButton.addEventListener("click", (event) => {
  const invoker = event.currentTarget;
  // Lưu invoker vào phiên dialog của ứng dụng.
});
```

`event.currentTarget` là nút đã đăng ký handler. `event.target` có thể là icon hoặc phần tử con mà người dùng nhấn. Không dùng `target` tùy tiện làm nơi trả tiêu điểm.

Một tham chiếu vẫn có thể trỏ đến node đã rời DOM. Node còn kết nối cũng có thể đang bị ẩn hoặc vô hiệu hóa. Vì vậy, “đã lưu được đối tượng” khác với “đích này vẫn dùng được”.

Chính sách mẫu:

```mermaid
flowchart TD
  A["Callback close của ứng dụng"] --> B{"Phiên còn hiện hành và component còn sống?"}
  B -->|"Không"| Z["Dừng callback riêng"]
  B -->|"Có"| C{"Tài liệu đang có focus?"}
  C -->|"Không"| Z
  C -->|"Có"| D{"Đã có đích hợp lệ khác ngoài dialog?"}
  D -->|"Có"| P["Giữ nguyên đích hiện tại"]
  D -->|"Không"| E{"Nút mở nhận được focus?"}
  E -->|"Có"| I["Tiếp tục tại nút mở"]
  E -->|"Không"| F{"Đích dự phòng nhận được focus?"}
  F -->|"Có"| H["Tiếp tục tại mốc hiện tại"]
  F -->|"Không"| U["Báo thiếu đích hợp lệ, không chọn ngẫu nhiên"]
```

Sơ đồ mô tả **chính sách bổ sung của ứng dụng**, không thay thuật toán đóng native. Theo HTML Standard, bước đóng modal có thể phục hồi tiêu điểm trước khi sự kiện `close` được đưa đến listener; kiểm tra “đích khác” chỉ ngăn callback của ứng dụng giành lại tiêu điểm ở thời điểm nó chạy.

Không bắt lỗi rồi âm thầm focus `body` như một cách “đã xử lý”. Một đích dự phòng tốt là nơi cho phép tiếp tục công việc: heading màn hình, mục kế tiếp trong danh sách hoặc nút thêm mới khi danh sách rỗng. Lựa chọn phải được xác định trước.

### 4.2. Không trả tiêu điểm hai lần một cách mù quáng

Trình duyệt đã có xử lý trả tiêu điểm cho dialog. JavaScript của ứng dụng chỉ nên bổ sung cho chính sách nghiệp vụ, chẳng hạn nút mở đã bị xóa hoặc cần chuyển sang mục vừa tạo.

Nếu callback đóng luôn gọi `oldButton.focus()`, nó có thể kéo tiêu điểm khỏi đích mới mà một giao dịch điều hướng đã chọn. Demo xử lý ba lớp:

- Phiên dialog nhớ phiên bản màn hình lúc mở.
- Khi nhận `close`, kiểm tra phiên bản đó vẫn còn hiện hành.
- Nếu hiện có một đích hợp lệ khác ngoài dialog và khác nút mở, giữ nguyên.

Đây là chính sách của demo, không phải thuật toán thay thế mọi cơ chế focus của trình duyệt. Ứng dụng có nhiều modal lồng nhau cần một chủ sở hữu riêng cho từng lớp; không thể chỉ dùng biến “nút mở cuối cùng” cho cả ứng dụng.

### 4.3. Phân biệt yêu cầu hủy với sự kiện đã đóng

`cancel` liên quan đến yêu cầu đóng theo cơ chế nền tảng, thường qua Escape. `close` cho biết dialog đã đóng. Không buộc mọi nhánh phải đi qua một handler click “X”.

Trong demo, sự kiện `close` là điểm thu gom cho cả lưu, hủy và Escape. Không ngăn Escape và không cần listener `keydown` toàn trang để mô phỏng nó. Nếu sản phẩm thực sự có dữ liệu chưa lưu và muốn can thiệp yêu cầu đóng, phải thiết kế riêng thông báo, lối thoát và kiểm thử nền tảng; đừng ngăn mọi lần hủy mà không giải thích.

Giá trị `returnValue` cũng không tự là bằng chứng dữ liệu đã lưu. Ví dụ tách cờ `saved` trong phiên ứng dụng khỏi giá trị đóng, và đặt lại `returnValue` mỗi lần mở để không đọc nhầm giá trị còn lại từ lần trước.

## 5. Chuyển màn hình: một lần chuyển, một chủ sở hữu

### 5.1. Tại sao chỉ thay HTML là chưa đủ?

Giả sử nút “Bắt đầu thực hành” nằm trong màn hình danh sách. Bạn thay toàn bộ vùng đó bằng nội dung thực hành. Node đang có tiêu điểm bị tháo ra; lần Tab tiếp theo có thể không bắt đầu từ nơi người dùng mong đợi.

Một luồng chuyển màn hình nên thực hiện theo thứ tự dễ kiểm tra:

1. Xác nhận đây là yêu cầu chuyển mới và không bị modal đang mở chặn.
2. Cập nhật trạng thái màn hình hiện hành.
3. Làm màn hình đích hiện ra, làm màn hình cũ không còn tương tác được.
4. Cập nhật nhãn điều hướng và `document.title`.
5. Lấy đích từ DOM sau thay đổi rồi focus đúng một lần.
6. Nếu đích chính không nhận được, thử một đích dự phòng đã định nghĩa.

Demo giữ hai vùng trong DOM rồi bật/tắt bằng `hidden`. Một router thật có thể thay node hoặc chờ framework commit; nguyên tắc “đích phải tồn tại và dùng được” vẫn giữ nguyên.

Một tiêu đề tài liệu phù hợp giúp phân biệt ngữ cảnh qua tab và các cách điều hướng khác, nhưng không thay thế việc quản lý tiêu điểm. Tham khảo mục đích của [WCAG 2.4.2: Page Titled](https://www.w3.org/WAI/WCAG22/Understanding/page-titled).

### 5.2. Đây không phải tab widget

Hai nút “Danh sách bài” và “Thực hành” trong demo là điều khiển đổi vùng nội dung. Chúng **không** có `role="tab"`, không hứa giao diện bàn phím mũi tên của tablist và không gọi đây là một triển khai APG Tabs.

Trong website thực tế, nếu thao tác là điều hướng đến một địa chỉ có thể chia sẻ hoặc mở tab mới, ưu tiên liên kết có `href` hợp lệ. Tích hợp router phải tôn trọng thao tác mở tab, nút Back/Forward và phục hồi vị trí. Đoạn lab này không triển khai URL, History API, deep link hoặc phục hồi cuộn, nên không dùng nó như một router sản xuất hoàn chỉnh.

### 5.3. Chuyển màn hình khác với cập nhật nền

Sau khi chuyển màn hình, nội dung phụ tải xong không nên lại focus heading lần nữa. Một kiến trúc dễ kiểm soát là:

```text
Người dùng yêu cầu chuyển
    -> commit khung màn hình + heading
    -> focus mốc đầu đúng một lần
    -> dữ liệu phụ đến sau
    -> cập nhật phần nội dung, không giành tiêu điểm
```

Nếu dữ liệu tải xong chỉ thay nhãn trạng thái, dùng vùng thông báo phù hợp thay cho focus. `role="status"` có ngữ nghĩa thông báo trạng thái mà không cần trở thành đích bàn phím; không đặt cả trang vào live region. [WCAG 4.1.3: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages) phân biệt thông báo trạng thái với thay đổi ngữ cảnh.

## 6. Ví dụ hoàn chỉnh: hai màn hình và một native modal

### 6.1. Cách chạy và phạm vi

Tạo một tệp HTML thử nghiệm riêng trên máy của bạn, dán toàn bộ ví dụ dưới đây rồi mở bằng trình duyệt có hỗ trợ `HTMLDialogElement.showModal()`. Tệp không có thư viện ngoài và có thể dùng khi ngoại tuyến.

Ghi chú chỉ tồn tại trong bộ nhớ của tài liệu. Tải lại trang sẽ mất thay đổi. Đây không phải cơ chế đồng bộ ghi chú, không mô phỏng gửi dữ liệu thật và không cần cấp quyền nào.

Đích nhận focus của mã dưới đây chỉ gồm nút, heading đã có `tabindex="-1"` và các phần tử đang nắm focus trong cùng tài liệu. Hàm kiểm tra không phải thư viện tính toán thứ tự Tab cho Shadow DOM hoặc mọi widget HTML.

### 6.2. Đầu vào, đầu ra và mã hoàn chỉnh

**Kịch bản đầu-cuối:** Trang bắt đầu ở “Danh sách bài”, ghi chú là “Thử đóng bằng Escape rồi tiếp tục bằng Tab.” Người học mở “Chỉnh sửa ghi chú”, nhập “Ôn DOM buổi tối”, chọn Lưu rồi chuyển sang “Thực hành”. Không phát sinh request hay ghi dữ liệu bền vững.

| Mốc | Đầu ra cần đối chiếu |
|---|---|
| Mở dialog | Ô ghi chú chứa giá trị đã lưu và là đích ban đầu; nền nằm ngoài tác vụ modal |
| Lưu chuỗi mới | Ghi chú ngoài dialog hiển thị “Ôn DOM buổi tối” như văn bản; dialog đóng; callback bổ sung không giành đích hợp lệ khác |
| Không có thay đổi ngữ cảnh khác | Nút mở còn dùng được là nơi tiếp tục sau đóng; trạng thái báo đã cập nhật trong trang |
| Chuyển sang Thực hành | Màn hình cũ bị hidden, heading mới nhận focus và title là “Thực hành \| Phòng thực hành tiêu điểm” |
| Đi tiếp bằng Tab | Đến nút “Trở về danh sách bài” theo DOM trong tổ hợp trình duyệt mục tiêu |

Bảng này là tiêu chí thử, không phải kết quả đã quan sát bằng trình đọc màn hình. Phần mã dưới là toàn bộ một tệp HTML, không cần ghép với các snippet lý thuyết.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh sách bài | Phòng thực hành tiêu điểm</title>
  <style>
    * { box-sizing: border-box; }

    body {
      margin: 0;
      padding: 1.25rem;
      background: #f6f8fb;
      color: #17223b;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    .layout {
      max-width: 54rem;
      margin-inline: auto;
    }

    main, nav {
      margin-block: 1rem;
      padding: 1.25rem;
      border: 1px solid #718096;
      border-radius: .5rem;
      background: white;
    }

    nav button, form button {
      margin: .25rem .5rem .25rem 0;
    }

    button, input {
      font: inherit;
    }

    button {
      min-height: 2.75rem;
      padding: .45rem .9rem;
      color: #15233d;
      background: #edf2f7;
      border: 2px solid #52647e;
      border-radius: .3rem;
      cursor: pointer;
    }

    button[aria-current="page"] {
      font-weight: 700;
      border-color: #153f80;
      background: #dbeafe;
    }

    :focus-visible,
    .focus-target:focus {
      outline: 3px solid #a52a05;
      outline-offset: 4px;
    }

    .focus-target {
      scroll-margin-block: 1rem;
    }

    [hidden] {
      display: none !important;
    }

    label, input {
      display: block;
    }

    input {
      width: 100%;
      margin-block: .4rem 1rem;
      padding: .6rem;
      color: #17223b;
      background: white;
      border: 2px solid #52647e;
    }

    dialog {
      width: min(32rem, calc(100vw - 2rem));
      max-height: calc(100vh - 2rem);
      overflow: auto;
      padding: 1.25rem;
      color: #17223b;
      background: white;
      border: 2px solid #334155;
      border-radius: .5rem;
    }

    dialog::backdrop {
      background: rgb(15 23 42 / 65%);
    }

    #status {
      min-height: 1.6em;
    }

    .skip-link {
      display: inline-block;
      padding: .25rem;
    }
  </style>
</head>
<body>
  <div class="layout">
    <a class="skip-link" href="#app-main">Đến nội dung chính</a>

    <header>
      <h1 id="app-title" class="focus-target" tabindex="-1">
        Phòng thực hành tiêu điểm
      </h1>
      <p>Dùng bàn phím để thử mở, đóng và đổi màn hình.</p>
    </header>

    <nav aria-label="Màn hình phòng thực hành">
      <button id="go-library" type="button" aria-current="page">
        Danh sách bài
      </button>
      <button id="go-practice" type="button">
        Thực hành
      </button>
    </nav>

    <main id="app-main" tabindex="-1">
      <section id="library-screen" aria-labelledby="library-title">
        <h2 id="library-title" class="focus-target" tabindex="-1">
          Danh sách bài
        </h2>
        <p>Ghi chú hiện tại:</p>
        <p id="saved-note">Thử đóng bằng Escape rồi tiếp tục bằng Tab.</p>
        <button id="edit-note" type="button">Chỉnh sửa ghi chú</button>

        <details>
          <summary>Hướng dẫn thao tác tại chỗ</summary>
          <p>
            Mở hướng dẫn này không chuyển tiêu điểm đến đoạn văn.
            Nó cũng không khóa phần còn lại của trang.
          </p>
        </details>
      </section>

      <section id="practice-screen"
               aria-labelledby="practice-title" hidden>
        <h2 id="practice-title" class="focus-target" tabindex="-1">
          Thực hành
        </h2>
        <p>
          Sau khi đến heading, dùng Tab để tới nút tiếp theo
          theo thứ tự DOM.
        </p>
        <button id="back-to-library" type="button">
          Trở về danh sách bài
        </button>
      </section>

      <p id="status" role="status" aria-atomic="true"></p>
    </main>

    <noscript>
      <p>
        Cần JavaScript để đổi màn hình và chỉnh sửa trong phòng thực hành này.
        Nội dung danh sách ban đầu vẫn có thể đọc được.
      </p>
    </noscript>
  </div>

  <dialog id="note-dialog"
          aria-labelledby="edit-title"
          aria-describedby="edit-help">
    <h2 id="edit-title">Chỉnh sửa ghi chú</h2>
    <p id="edit-help">
      Ghi chú chỉ nằm trong bộ nhớ trang. Hủy hoặc Escape không lưu thay đổi.
    </p>
    <form id="note-form" method="dialog">
      <label for="note-input">Ghi chú, tối đa 100 ký tự nhập</label>
      <input id="note-input" name="note" maxlength="100" autofocus>
      <button type="submit" value="save">Lưu ghi chú</button>
      <button type="submit" value="cancel">Hủy</button>
    </form>
  </dialog>

  <script>
    "use strict";

    // Chỉ kiểm tra các đích đã biết trong light DOM của ví dụ.
    // Đây không phải thuật toán tìm mọi phần tử tabbable.
    function isUsableTarget(target) {
      if (!(target instanceof HTMLElement)) return false;
      if (!target.isConnected || target.ownerDocument !== document) {
        return false;
      }

      if (target.closest("[hidden], [inert], [aria-hidden='true']")) {
        return false;
      }

      if (target.matches(":disabled")) return false;
      if (target.getAttribute("aria-disabled") === "true") return false;

      const style = getComputedStyle(target);
      if (style.display === "none") return false;
      if (style.visibility === "hidden" || style.visibility === "collapse") {
        return false;
      }

      return target.getClientRects().length > 0;
    }

    function focusKnownTarget(target) {
      if (!isUsableTarget(target)) return false;

      if (document.activeElement !== target) {
        // Cho phép trình duyệt cuộn đích vào vùng nhìn thấy.
        target.focus();
      }

      // focus() không trả về boolean thành công.
      return document.activeElement === target;
    }

    function restoreFocus(invoker, fallback, dialog) {
      if (!document.hasFocus()) return "document-inactive";

      const active = document.activeElement;
      const otherUsefulTarget =
        active !== document.body &&
        active !== document.documentElement &&
        active !== invoker &&
        !dialog.contains(active) &&
        isUsableTarget(active);

      // Không kéo người dùng khỏi một đích hợp lệ khác.
      if (otherUsefulTarget) return "preserved";

      if (focusKnownTarget(invoker)) return "invoker";
      if (focusKnownTarget(fallback)) return "fallback";
      return "unresolved";
    }

    function mountFocusLab() {
      const lifetime = new AbortController();
      const listenerOptions = { signal: lifetime.signal };

      const appTitle = document.querySelector("#app-title");
      const status = document.querySelector("#status");
      const savedNote = document.querySelector("#saved-note");
      const editButton = document.querySelector("#edit-note");
      const backButton = document.querySelector("#back-to-library");
      const dialog = document.querySelector("#note-dialog");
      const form = document.querySelector("#note-form");
      const input = document.querySelector("#note-input");

      const screens = new Map([
        ["library", {
          region: document.querySelector("#library-screen"),
          heading: document.querySelector("#library-title"),
          button: document.querySelector("#go-library"),
          title: "Danh sách bài"
        }],
        ["practice", {
          region: document.querySelector("#practice-screen"),
          heading: document.querySelector("#practice-title"),
          button: document.querySelector("#go-practice"),
          title: "Thực hành"
        }]
      ]);

      let currentScreen = "library";
      let screenRevision = 0;
      let session = null;
      let disposed = false;
      let noteValue = savedNote.textContent;

      function currentHeading() {
        return screens.get(currentScreen).heading;
      }

      function switchScreen(nextKey) {
        if (disposed || dialog.open) return;
        if (!screens.has(nextKey) || nextKey === currentScreen) return;

        currentScreen = nextKey;
        screenRevision += 1;

        for (const [key, screen] of screens) {
          const isCurrent = key === currentScreen;
          screen.region.hidden = !isCurrent;

          if (isCurrent) {
            screen.button.setAttribute("aria-current", "page");
          } else {
            screen.button.removeAttribute("aria-current");
          }
        }

        const next = screens.get(currentScreen);
        document.title = next.title + " | Phòng thực hành tiêu điểm";
        status.textContent = "";

        if (!focusKnownTarget(next.heading) &&
            !focusKnownTarget(appTitle)) {
          status.textContent =
            "Không đặt được tiêu điểm. Hãy dùng liên kết đến nội dung chính.";
        }
      }

      for (const [key, screen] of screens) {
        screen.button.addEventListener("click", () => {
          switchScreen(key);
        }, listenerOptions);
      }

      backButton.addEventListener("click", () => {
        switchScreen("library");
      }, listenerOptions);

      editButton.addEventListener("click", (event) => {
        // Không mở lại trước khi phiên đóng cũ được thu gom.
        if (disposed || dialog.open || session !== null) return;

        if (typeof dialog.showModal !== "function") {
          status.textContent =
            "Trình duyệt này chưa cung cấp showModal cho ví dụ.";
          return;
        }

        const openingSession = {
          invoker: event.currentTarget,
          revision: screenRevision,
          saved: false
        };

        session = openingSession;
        input.value = noteValue;
        dialog.returnValue = "";

        try {
          dialog.showModal();
        } catch (error) {
          session = null;
          status.textContent = "Không mở được hộp thoại chỉnh sửa.";
          console.error("Mở dialog không thành công:", error);
        }
      }, listenerOptions);

      form.addEventListener("submit", (event) => {
        if (disposed || session === null) {
          event.preventDefault();
          return;
        }

        const action = event.submitter?.value ?? "save";
        if (action !== "save") return;

        // Không gửi mạng. Văn bản được đặt bằng textContent.
        noteValue = input.value.trim();
        savedNote.textContent = noteValue || "Chưa có ghi chú.";
        session.saved = true;

        // Không preventDefault: method="dialog" đóng theo hành vi gốc.
      }, listenerOptions);

      dialog.addEventListener("close", () => {
        const closingSession = session;
        session = null;

        if (disposed || closingSession === null || dialog.open) return;

        // Callback của màn hình cũ không sở hữu focus màn hình mới.
        if (closingSession.revision !== screenRevision) return;

        const heading = currentHeading();
        const fallback = isUsableTarget(heading) ? heading : appTitle;
        const result = restoreFocus(
          closingSession.invoker,
          fallback,
          dialog
        );

        if (result === "unresolved") {
          status.textContent =
            "Đã đóng hộp thoại nhưng chưa có đích tiêu điểm hợp lệ.";
          return;
        }

        status.textContent = closingSession.saved
          ? "Đã cập nhật ghi chú trong trang hiện tại."
          : "Đã đóng, không lưu thay đổi.";
      }, listenerOptions);

      // Không focus gì khi mount lần đầu.
      // Host gọi hàm này trước khi tháo component.
      return function unmountFocusLab() {
        if (disposed) return;

        disposed = true;
        session = null;
        lifetime.abort();

        if (dialog.open) {
          // Listener close riêng đã được gỡ; trình duyệt vẫn có
          // xử lý đóng native. Host chọn focus của màn hình thay thế.
          dialog.close("dispose");
        }
      };
    }

    const unmountFocusLab = mountFocusLab();
  </script>
</body>
</html>
```

### 6.3. Phân tích thiết kế: năm ranh giới trách nhiệm

**Lớp 1: HTML tạo ra hợp đồng gốc.** Nút thực sự là `button`, có thể dùng bàn phím mà không cần tự cài Enter hoặc Space. Dialog có tên từ heading và một mô tả ngắn. Các nút lưu/hủy nằm trong biểu mẫu `method="dialog"`, nên không gửi ghi chú ra một endpoint.

**Lớp 2: helper chỉ làm một việc hẹp.** `isUsableTarget()` loại các đích rõ ràng không dùng được. `focusKnownTarget()` gọi focus rồi kiểm tra kết quả. Một node vượt qua kiểm tra hình học vẫn có thể không nhận tiêu điểm: vì thế không trả về thành công chỉ vì lệnh đã được gọi. Cũng không tự thêm `tabindex` vào bất kỳ node nào để ép kết quả.

**Lớp 3: chính sách màn hình thuộc `switchScreen()`.** Chỉ nó đổi màn hình hiện hành và `screenRevision`. Không để một listener `focusin` tự đổi màn hình vì “người dùng đã chạm đến nút”. Chuyển ngữ cảnh diễn ra khi người dùng kích hoạt điều khiển, không phải khi điều khiển mới nhận tiêu điểm. Điều này phù hợp mục tiêu của [WCAG 3.2.1: On Focus](https://www.w3.org/WAI/WCAG22/Understanding/on-focus).

**Lớp 4: mỗi lần mở có một phiên.** Phiên giữ nút mở, phiên bản màn hình và việc lưu thực sự trong bộ nhớ. Nó không cố dự đoán mọi lần đóng bằng `returnValue`. Khi `close` được xử lý, lấy phiên ra rồi giải phóng nó.

**Lớp 5: vòng đời thuộc host.** Nếu nhúng lab vào một component lớn, host gọi `unmountFocusLab()` trước khi gỡ các node. Hàm này gỡ listener qua `AbortController`, đóng modal còn mở và ngừng chính sách focus của component cũ. Sau đó host chịu trách nhiệm focus mốc của màn hình thay thế. Không tự gắn cleanup vào mọi `pagehide` mà bỏ qua cách ứng dụng phục hồi trang từ bộ nhớ điều hướng.

### 6.4. Nhánh biên và giới hạn cố ý của demo

| Nhánh biên | Chính sách và lý do |
|---|---|
| Nút mở đã detached hoặc disabled khi đóng | Thử heading màn hình hiện tại, hoặc app title nếu heading không dùng được; một tham chiếu cũ không đủ làm đích tiếp tục |
| Đích hợp lệ khác đã nhận focus trước listener của ứng dụng | Giữ nguyên; callback riêng không thắng giao dịch mới |
| Màn hình đã đổi revision hoặc component đã tháo | Dừng xử lý focus của phiên cũ; host của màn hình thay thế chịu trách nhiệm |
| Không có showModal hoặc mở thất bại | Báo trạng thái không mở được và giải phóng session, không giả vờ có modal bằng cách gắn open |
| Cả đích chính lẫn dự phòng không nhận focus | Báo unresolved để sửa hợp đồng; không trả kết quả thành công chỉ vì đã gọi focus |

- Chỉ một modal, không có modal lồng nhau hoặc cửa sổ mới.
- Không có animation mở/đóng hoặc DOM được commit bất đồng bộ.
- Không có iframe, Shadow DOM, danh sách ảo hóa hoặc phần tử bị thay node sau mỗi phím gõ.
- Không tạo trap Tab bằng JavaScript; dùng hợp đồng modal gốc và kiểm tra trên các tổ hợp trình duyệt/công nghệ hỗ trợ mục tiêu.
- Không khẳng định helper phát hiện mọi trường hợp bị che khuất. Một phần tử có hình chữ nhật không rỗng vẫn có thể bị một lớp nổi che mất.
- Khi tài liệu không hoạt động, callback không chủ động đặt lại focus. Ứng dụng nhiều tab cần kiểm tra thêm trải nghiệm khi quay lại.
- Không có kiểm tra tự động nào ở đây thay cho quan sát thực tế bằng bàn phím và công nghệ hỗ trợ.

## 7. Tiêu điểm sau một lần chờ: kết quả mới chưa chắc còn quyền focus

### 7.1. Không dùng thời gian chờ làm bằng chứng DOM đã sẵn sàng

Đoạn mã sau dễ sai:

```js
showScreen();
setTimeout(() => {
  document.querySelector("h2").focus();
}, 300);
```

Ba trăm mili giây không phải hợp đồng commit DOM. Có thể heading chưa tồn tại, người dùng đã chọn màn hình khác, hoặc một modal khác đang hoạt động. Tăng thời gian chờ lên không giải quyết quyền sở hữu.

Ưu tiên hook sau commit mà framework cung cấp, một tín hiệu hoàn tất rõ ràng hoặc thao tác DOM đồng bộ như demo. `requestAnimationFrame` chỉ đặt callback theo nhịp render; tự nó không đảm bảo font, ảnh, dữ liệu hay animation đều đã hoàn tất.

### 7.2. Tách quyền hiển thị dữ liệu khỏi quyền di chuyển focus

Hai câu hỏi độc lập:

- Kết quả này có còn thuộc lần điều hướng mới nhất không?
- Người dùng có còn chờ việc đặt focus này không?

Một request tải dữ liệu có thể còn hợp lệ để cập nhật nội dung, trong khi ý định focus đã hết hiệu lực vì người dùng bắt đầu thao tác chỗ khác. Ngược lại, nếu nội dung mới sẽ xóa node đang được người dùng sử dụng, chỉ bỏ lệnh focus cũng chưa đủ: phải xem lại thời điểm commit hoặc thiết kế chuyển tiếp. Đừng để kiểm tra “không giành focus” che mất lỗi “xóa luôn nơi đang có focus”.

Ví dụ dưới đây chỉ minh họa **quyền đặt focus sau commit**, không phải router hoặc bộ quản lý tải dữ liệu. Các hàm `isUsableTarget()` và `focusKnownTarget()` là helper đã giải thích ở demo:

```js
function createDeferredFocusGate(isModalOpen) {
  const lifetime = new AbortController();
  const options = { capture: true, signal: lifetime.signal };
  let revision = 0;

  function invalidate() {
    revision += 1;
  }

  // Một ý định cũ không vượt qua thao tác hoặc thay đổi focus mới.
  document.addEventListener("pointerdown", invalidate, options);
  document.addEventListener("keydown", invalidate, options);
  document.addEventListener("focusin", invalidate, options);
  document.addEventListener("visibilitychange", invalidate, options);
  window.addEventListener("blur", invalidate, options);

  return {
    begin() {
      const ticket = ++revision;
      let consumed = false;

      // Host chỉ gọi sau khi DOM đích đã commit.
      return function focusAfterCommit(target) {
        if (consumed) return false;
        consumed = true;

        if (lifetime.signal.aborted || ticket !== revision) return false;
        if (!document.hasFocus() ||
            document.visibilityState !== "visible") return false;
        if (isModalOpen()) return false;

        return focusKnownTarget(target);
      };
    },

    cancel() {
      invalidate();
    },

    dispose() {
      invalidate();
      lifetime.abort();
    }
  };
}
```

Cách dùng về mặt hợp đồng:

```js
// Tạo một lần cho đúng vòng đời của vùng nội dung.
const gate = createDeferredFocusGate(() => noteDialog.open);

// Trong handler kích hoạt điều hướng, sau các sự kiện capture tương ứng:
const focusWhenReady = gate.begin();

// Sau commit của CHÍNH lần điều hướng đó, không phải một timer đoán:
focusWhenReady(newScreenHeading);

// Khi điều hướng bị hủy hoặc component bị tháo:
gate.dispose();
```

Ở đoạn minh họa, `noteDialog` và `newScreenHeading` là tham chiếu mà host cung cấp; đây không phải đoạn độc lập để dán chạy riêng. Nếu callback mất quyền, nó không focus. Nếu renderer hoặc một thành phần khác đã đặt focus trong lúc chờ, sự kiện `focusin` cũng làm vé cũ hết hiệu lực.

Cổng này bảo thủ: một lần nhấn phím cũng đủ hủy quyền chờ. Nó không tự hoãn đến khi người dùng “rảnh”, không tự thử vô hạn và không ngăn dữ liệu cũ được render. Ứng dụng vẫn phải hủy request không cần thiết, bỏ kết quả lỗi thời và đảm bảo chỉ một tầng chịu trách nhiệm chuyển màn hình. Các API này là công cụ thực hiện chính sách, không tự quyết định chính sách đúng cho sản phẩm.

## 8. Giữ tiêu điểm nhìn thấy được và không gây bất ngờ

### 8.1. Chỉ báo phải còn nhìn thấy sau khi focus

Không xóa outline toàn cục:

```css
/* Không dùng như một thiết lập làm đẹp chung. */
*:focus {
  outline: none;
}
```

Demo dùng `:focus-visible` cho tương tác bàn phím và thêm `.focus-target:focus` cho heading được chương trình chọn. Heading cần một dấu hiệu đủ rõ để người dùng thị giác biết mình vừa được đưa đến đâu.

Nếu trang có header cố định, thanh cookie hoặc footer nổi, phải thử ở mức phóng to và kích thước cửa sổ thực tế. `scroll-margin` là một công cụ bố trí, không phải bằng chứng focus luôn không bị che. Mức tối thiểu của [WCAG 2.4.11: Focus Not Obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum) yêu cầu thành phần đang nhận tiêu điểm bàn phím không bị nội dung do tác giả tạo che khuất hoàn toàn; thiết kế tốt nên giúp người dùng nhìn rõ cả đích và chỉ báo.

### 8.2. Cân nhắc kỹ preventScroll

`focus({ preventScroll: true })` hữu ích khi đã chủ động điều phối vị trí cuộn. Nó không làm một đích ngoài màn hình trở nên nhìn thấy.

Trong demo ta cho phép focus dùng hành vi cuộn mặc định, và không có header cố định. Nếu ứng dụng dùng `preventScroll` để tránh giật, cần thêm một bước bảo đảm đích vẫn hiện trong vùng nhìn thấy. Không chọn một điểm focus ở cuối trang rồi giữ màn hình đứng nguyên ở đầu.

### 8.3. Đừng lấy lại tiêu điểm vì người dùng rời “vùng mong muốn”

Một listener toàn cục kiểu “cứ focus ra ngoài là kéo trở vào” có thể chặn thanh địa chỉ, tương tác công nghệ hỗ trợ hoặc luồng điều hướng hợp lệ. Với native modal, không cần một trap thứ hai để sửa hành vi chưa quan sát.

Khi custom widget thực sự cần quy tắc bàn phím riêng, theo pattern tương ứng và kiểm thử đầy đủ. Hướng dẫn [APG: Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/) nhấn mạnh khả năng nhận biết vị trí và tính dự đoán được của việc di chuyển focus. Khả năng bấm Tab để đi tiếp là một phần của luồng công việc, không phải lỗi cần chặn bằng `preventDefault()`.

## 9. Kiểm thử theo đường đi, không chỉ theo lời gọi hàm

### 9.1. Chuẩn bị quan sát

1. Dùng bản HTML nguyên vẹn, không có extension can thiệp DOM nếu cần cô lập lỗi.
2. Ghi hệ điều hành, phiên bản trình duyệt và công nghệ hỗ trợ đang dùng.
3. Bắt đầu bằng bàn phím, chưa dùng chuột để “đặt sẵn” vào vị trí thuận lợi.
4. Giữ DevTools như công cụ hỗ trợ quan sát; khi chuyển vào DevTools, tài liệu có thể không còn `hasFocus()`. Quay lại trang trước khi đánh giá thao tác thực tế.
5. Ghi cả phần tử nhận tiêu điểm, vị trí cuộn và khả năng tiếp tục tác vụ.

Có thể đọc `document.activeElement` tại từng mốc, nhưng đừng coi giá trị đúng ID là điều kiện đủ. Trình duyệt, trình đọc màn hình và bố cục có thể bộc lộ vấn đề mà log không diễn tả.

### 9.2. Ma trận thử thủ công

Các hàng dưới đây là **kết quả mong đợi để kiểm tra**, không phải báo cáo rằng mọi tổ hợp trình duyệt đã vượt qua.

| Ca | Cách thực hiện | Điều cần quan sát |
|---|---|---|
| Tải lần đầu | Mở hoặc tải lại tệp | Không bị đẩy ngay vào ô ghi chú; có thể dùng liên kết đến nội dung chính |
| Thứ tự tự nhiên | Dùng Tab và Shift+Tab trên màn hình danh sách | Không đi vào vùng thực hành đang hidden |
| Mở hướng dẫn phụ | Kích hoạt summary của details | Không khóa nền hoặc nhảy vào đoạn văn |
| Mở modal | Kích hoạt “Chỉnh sửa ghi chú” | Focus vào ô có nhãn; tên và mục đích hộp thoại có thể được xác định |
| Tab trong modal | Đi tới cuối và đi ngược trong dialog | Không chuyển sang điều khiển nền; vẫn có lối tới giao diện trình duyệt theo nền tảng |
| Lưu | Đổi văn bản rồi kích hoạt Lưu | Nội dung ghi chú đổi, dialog đóng, focus trở về nơi hợp lý |
| Hủy | Đổi văn bản rồi kích hoạt Hủy | Nội dung ngoài dialog không nhận thay đổi vừa nhập |
| Escape | Mở, đổi văn bản, dùng Escape | Đóng không lưu; không bị giữ trong một vùng vô hình |
| Mở lại | Sau hủy, mở lần nữa | Ô lấy giá trị đã lưu trước đó, không dùng bản nháp bị hủy |
| Chuyển màn hình | Kích hoạt “Thực hành” | Heading thực hành nhận focus, tiêu đề tài liệu cập nhật |
| Đi tiếp | Từ heading thực hành dùng Tab | Đến nút trở về theo DOM, không quay lại nút điều hướng phía trước |
| Kích hoạt màn hình hiện tại | Focus và kích hoạt nút màn hình hiện hành | Không bị kéo về heading chỉ vì kích hoạt lại |
| Phóng to | Phóng to văn bản hoặc trang, thu hẹp cửa sổ | Nút đóng, ô nhập và chỉ báo tiêu điểm không mất khả năng tiếp cận |
| Dữ liệu như markup | Nhập chuỗi có dấu nhỏ hơn và lớn hơn rồi lưu | Hiện như văn bản, không được diễn giải thành HTML |
| Rời ứng dụng | Mở dialog rồi chuyển sang giao diện trình duyệt | Không bị handler toàn trang kéo ngược lại |

Để kiểm tra đường dự phòng, dùng **bản sao thực hành** hoặc công cụ kiểm thử, không xóa nút trên một hệ thống thật:

- Mở modal rồi làm nút mở bị disabled trước khi đóng. Đích dự phòng là heading của màn hình hiện tại.
- Mở modal rồi tháo nút mở khỏi DOM trước khi đóng. Không gọi focus vào node đã bị tháo.
- Trong một bản thử có điều phối sự kiện, đặt focus vào một nút hợp lệ khác trước callback đóng. Callback riêng không được giành lại.
- Cho host chuyển sang màn hình mới trước khi callback cũ xử lý. Phiên bản cũ không được focus heading hoặc nút của màn hình cũ.
- Gọi cleanup trước khi tháo component. Không để listener cũ tiếp tục giữ tham chiếu rồi chạy sau khi tái mount.

Không dùng thao tác sửa DOM thủ công để kết luận hành vi native trên mọi trình duyệt giống nhau. Mục tiêu là kiểm tra chính sách bổ sung và đường hỏng mà ứng dụng phải xử lý.

### 9.3. Kiểm tra bằng trình đọc màn hình

Với từng tổ hợp mục tiêu, thử cả điều hướng bàn phím và các chế độ đọc thông thường của công cụ:

- Khi mở, có xác định được đây là hộp thoại nào và ô nhập nào không?
- Có đọc được hướng dẫn ngắn mà không bị lặp một khối nội dung quá dài?
- Nội dung nền có còn bị khám phá như thể modal không tồn tại?
- Sau khi đóng, có biết mình đã trở lại đâu và có thể tiếp tục không?
- Khi chuyển màn hình, heading mới có cung cấp đủ ngữ cảnh?
- Thông báo đã lưu có được nhận biết mà không di chuyển tiêu điểm đến vùng trạng thái?
- Có bị nghe hai lần do vừa focus heading vừa phát cùng nội dung qua live region không?

Không đặt tiêu chí là một câu đọc giống hệt trên mọi trình đọc màn hình. Ghi kết quả thực tế và điều kiện tái hiện. Kiểm tra bằng mã không xác nhận được toàn bộ cây trợ năng, cách phát âm hoặc vị trí con trỏ đọc.

### 9.4. Phân lớp kiểm tra tự động

| Lớp | Có thể kiểm tra | Không chứng minh được |
|---|---|---|
| Kiểm tra tĩnh | ID trùng, nhãn tham chiếu, heading và nút tồn tại | Trải nghiệm bàn phím thực tế |
| Unit test helper | Bỏ node detached, dùng fallback, không giành đích khác | Native modal có tương tác đúng trong trình duyệt mục tiêu |
| Kiểm thử trình duyệt | activeElement, thứ tự thao tác, trạng thái hidden/open | Mọi tổ hợp công nghệ hỗ trợ đều tốt |
| Thử thủ công có AT | Luồng đọc, định hướng và khả năng hoàn thành tác vụ | Tự động bảo đảm mọi thay đổi tương lai |

Trong test tự động, ghi tên kiểm tra theo kết quả, chẳng hạn “nút mở detached thì dùng heading hiện tại”, thay vì “đã gọi focus một lần”. Một mock cho `focus()` có thể ghi nhận lời gọi ngay cả khi phần tử thật không nhận được tiêu điểm. Luôn có kiểm tra hậu điều kiện ở mức phù hợp.

## Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân cần xem | Hướng xử lý |
|---|---|---|
| Mở modal nhưng không biết đang ở đâu | Thiếu tên hoặc đích ban đầu không hợp lý | Kiểm tra aria-labelledby, cấu trúc và lựa chọn autofocus |
| Đóng xong Tab đi lạc | Invoker đã bị thay node hoặc ẩn | Kiểm tra lại đích, có fallback theo luồng |
| Màn hình mới nhưng Tab vẫn ở vùng cũ | Chỉ đổi CSS/HTML, chưa điều phối focus | Gom thay màn hình và đặt focus trong một chủ sở hữu |
| Focus nhảy lại sau một lúc | Timer, callback commit hoặc request cũ | Hủy ý định cũ, kiểm tra phiên bản và vòng đời |
| Không thể rời trang để đến thanh địa chỉ | Trap toàn cục quá mạnh | Bỏ trap thừa, dùng native modal và kiểm thử nền tảng |
| Vừa đóng lại bật hoặc giành focus | Listener focus tự mở hoặc component tái mount không cleanup | Chỉ mở do kích hoạt chủ đích, gỡ listener cũ |
| Focus có trong log nhưng không thấy | Đích bị che hoặc preventScroll sai chỗ | Kiểm tra bố cục thực, zoom và lớp nổi |
| Mỗi lần nhập ký tự lại về đầu form | Render thay node và effect focus chạy mỗi lần cập nhật | Giữ node ổn định, focus gắn với chuyển tác vụ chứ không với mọi render |
| Lưu xong nghe thông báo lặp | Cùng nội dung được focus và phát live | Chọn kênh theo mục đích, thử với AT |
| Nút mở có icon nên trả focus vào icon | Lưu event.target thay currentTarget | Lưu đúng điều khiển kích hoạt |

Một lỗi khó thường không nằm ở thiếu `focus()`, mà ở **thừa chủ sở hữu**: router, modal, form và effect của component đều muốn quyết định. Hãy xác định tầng nào thắng trong từng giao dịch, rồi để các tầng khác không can thiệp.

## Bài thực hành

Làm trên bản sao lab ngoại tuyến với dữ liệu hư cấu. Mỗi bài dưới đây bắt đầu từ lab gốc, trừ khi bài nói rõ khác đi; không cộng dồn thay đổi giữa các bài.

### Bài 1: Thêm màn hình thứ ba

**Đầu vào:** Lab có hai màn hình. Cần thêm key `results`, vùng `results-screen`, heading `results-title`, nút điều hướng `go-results` và nút `results-back`. Nhãn màn hình là “Kết quả luyện tập”. Không dùng `tabindex` dương.

**Đầu ra cần nộp:** Markup và phần cấu hình/đăng ký sự kiện bổ sung để: mỗi lần chuyển thực sự cập nhật title; chỉ màn hình hiện tại hiện; kích hoạt lại màn hình hiện tại không nhảy focus; từ heading Tab đến nút trở về. Ghi đường đi cả chiều vào và chiều trở lại danh sách. Không tạo thêm effect focus cạnh tranh với `switchScreen()`.

### Bài 2: Đích trả về không còn dùng được

**Đầu vào:** Bản sao lab gốc; công cụ thử có thể vô hiệu hóa nút `edit-note` ngay sau khi dialog mở. Chạy ba phiên độc lập: Lưu, Hủy, Escape. Sau đó chạy một ca riêng trong harness chính sách: ngay trước callback bổ sung, `document.activeElement` là một nút ngoài dialog còn hợp lệ. Không xóa tệp hoặc sửa hệ thống thật.

**Đầu ra cần nộp:** Bảng bốn ca gồm trạng thái invoker, đích hiện tại trước callback, kết quả `restoreFocus()` và lý do. Ba ca đầu phải dùng heading hiện tại nếu chưa có đích khác hợp lệ; ca cuối phải giữ đích đã có. Nêu rõ phần nào quan sát bằng trình duyệt và phần nào chỉ là mô phỏng helper.

### Bài 3: Hai lần commit đến sai thứ tự

**Đầu vào:** Trong một host thử nghiệm có kiểm soát, yêu cầu màn hình A, sau đó yêu cầu B; callback B đến trước callback A. Ở lượt thử độc lập khác, yêu cầu A rồi người dùng nhấn phím để tiếp tục tác vụ hiện tại trước callback. Dùng `createDeferredFocusGate()` và một số phiên bản riêng cho quyền render; không dùng thời gian chờ làm bằng chứng đã commit.

**Đầu ra cần nộp:** Mô tả thứ tự cập nhật revision, render và gọi callback; bảng chỉ rõ callback nào còn quyền render và callback nào còn quyền focus. B phải không bị A thay màn hình hoặc kéo focus; ở lượt người dùng đã thao tác, callback chờ không được giành focus. Nêu cách hủy khi component bị tháo.

### Bài 4: Viết biên bản kiểm thử trung thực

**Đầu vào:** Lab gốc và một tổ hợp hệ điều hành, trình duyệt, công nghệ hỗ trợ mà bạn thực sự có. Không giả định mọi người có cùng bộ công cụ.

**Đầu ra cần nộp:** Biên bản ít nhất năm hàng cho Mở, Lưu, Escape, Chuyển màn hình, Tab đi tiếp. Mỗi hàng có phiên bản/điều kiện, bước thao tác, kỳ vọng, focus quan sát được, điều nhìn/nghe được, đạt/chưa đạt và hướng sửa. Nếu chưa có AT, ghi rõ “chưa thử AT” và để kết quả nghe là “chưa quan sát”, không suy ra từ lint hoặc activeElement.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Màn hình thứ ba:** Đặt một button type=button trong nav với ID `go-results`; thêm section `results-screen` ban đầu hidden, `aria-labelledby="results-title"`, heading có `tabindex="-1"` và lớp focus-target, rồi nút `results-back` bên dưới. Bổ sung Map một entry `results` trỏ đúng region, heading, button và title “Kết quả luyện tập”. Vòng lặp đăng ký nút điều hướng đã có sẽ dùng entry mới; đăng ký riêng nút results-back bên trong mount để gọi `switchScreen("library")` với cùng listenerOptions. Không thêm handler focus thứ hai. Khi chuyển, switchScreen cập nhật hidden/aria-current/title và focus heading; nhánh nextKey bằng currentScreen giữ yên. Khi trở lại, heading Danh sách bài là mốc tiếp tục. Đối chiếu Tab trong trình duyệt vì Map đúng chưa chứng minh luồng bàn phím đúng.
2. **Invoker không dùng được:** Với từng phiên độc lập, reset lab, mở dialog rồi đặt disabled trên edit-note; không tự bật lại nó trong callback đóng để che mất tình huống cần thử. Nếu activeElement sau đóng không phải đích hữu ích khác, helper loại invoker bằng :disabled và chuyển tới heading hiện tại, trả “fallback”. Kết quả lưu chỉ đổi nội dung ở phiên Lưu; Hủy/Escape không đổi giá trị đã lưu. Ở ca có một nút khác hợp lệ ngoài dialog trước callback bổ sung, otherUsefulTarget đúng nên trả “preserved”, không gọi focus lên heading. Ba đường đóng phải thử trên trình duyệt để quan sát native; harness chỉ xác nhận nhánh của helper, không chứng minh thời điểm native hoặc câu AT đọc. Nếu native đã đưa focus tới một đích hữu ích khác, ghi nhận và giữ nguyên theo hợp đồng thay vì ép kết quả thành fallback.
3. **Quyền render và focus độc lập:** Mỗi yêu cầu mới tăng revision render và gọi gate.begin() để lấy vé focus mới. Callback B chỉ được commit nếu revision render của nó còn mới nhất; sau commit B, thử vé focus B đúng một lần. Callback A đến muộn thấy revision render cũ nên không commit; vé A cũng mất hiệu lực, vì begin của B đã tăng revision bên trong gate. Ở lượt độc lập có keydown trong lúc chờ, gate hủy vé focus A, nhưng revision render có thể vẫn cho phép dữ liệu A cập nhật phần không phá node người dùng đang thao tác. Host phải quyết định trì hoãn/thay đổi commit nếu nó sẽ xóa node đó; không chỉ bỏ lệnh focus rồi coi là đã an toàn. Khi tháo, gọi gate.dispose(), hủy công việc không cần thiết và ngừng render vào vùng đã mất. Cơ chế bỏ kết quả lỗi thời và hủy quyền focus phải cùng có mặt, không chỉ clearTimeout.
4. **Biên bản:** Năm hàng phải là năm đường đi thực sự có thể lặp lại: mở từ edit-note; sửa rồi Lưu; sửa rồi Escape; kích hoạt Thực hành; dùng Tab từ heading. Cột kỳ vọng có thể lấy từ ma trận thử của bài; cột thực tế chỉ điền điều đã nhìn/nghe trên cấu hình ghi rõ. Nếu chưa chạy, đánh dấu “chưa thử”, không điền “đạt”. Nếu không có AT thì vẫn thử bàn phím và ghi kết quả riêng, nhưng để phần đọc là “chưa quan sát”; tạo bước thử tiếp với AT thay vì tuyên bố hoàn tất. Nếu Tab đi sai hoặc focus bị che, ghi bước tái hiện cùng đích, bố cục/zoom liên quan và hướng sửa DOM/chính sách focus tương ứng. activeElement đúng chỉ là một dữ kiện, không phải toàn bộ biên bản.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao scrollIntoView hoặc đổi aria-current không tự chứng minh tiêu điểm đã chuyển đúng?
2. Heading có tabindex=-1 có mất ngữ nghĩa heading hay trở thành một nút không? Giá trị này có ý nghĩa gì với Tab thông thường?
3. Vì sao không thay dialog.close() bằng removeAttribute("open") để gom toàn bộ đường đóng?
4. Kiểm tra “đang có đích hợp lệ khác” trong listener close có ngăn mọi lần native phục hồi tiêu điểm trước đó không?
5. Vì sao “kết quả request vẫn mới nhất” chưa đủ để cho phép gọi focus sau một lần chờ?
6. focus() trả về gì, và vì sao helper phải kiểm tra activeElement cùng điều kiện tài liệu đang hoạt động?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cuộn chỉ đổi vùng nhìn, aria-current chỉ thể hiện mục hiện hành; cả hai không quyết định nơi nhận đầu vào bàn phím. Cần quan sát focus và khả năng tiếp tục thao tác, không đồng nhất ba trạng thái.
2. Không. Nó vẫn là heading; giá trị âm cho phép dùng làm đích lập trình mà không chủ ý thêm điểm dừng vào chuỗi Tab thông thường. Không cần role=button và không dùng tabindex dương để vá thứ tự DOM.
3. Xóa thuộc tính open không thay đầy đủ vòng đời của API đóng, có thể bỏ qua các bước và sự kiện mà ứng dụng trông cậy. Dùng close hoặc method=dialog đúng theo thiết kế; yêu cầu hủy và sự kiện đã đóng là hai thời điểm khác nhau.
4. Không. Native có thể phục hồi trước khi close được phát tới listener. Guard này chỉ giới hạn lần can thiệp bổ sung của ứng dụng tại thời điểm listener chạy; nó không viết lại cơ chế của trình duyệt.
5. Người dùng có thể đã thao tác nơi khác hoặc một thành phần khác đã chọn focus. Quyền dùng dữ liệu và quyền chuyển focus là hai quyền riêng; cần vé ý định/vòng đời còn hiệu lực và phải tránh commit phá node đang dùng.
6. focus() không trả boolean thành công. Helper so sánh activeElement sau lời gọi để không coi một node không nhận focus là thành công; kiểm tra tài liệu có focus giúp callback bổ sung không kéo người dùng khi họ đang ở giao diện trình duyệt hoặc ứng dụng khác. Những kiểm tra này vẫn không xác nhận vị trí cuộn hay trải nghiệm AT.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ sự kiện nào mở/đóng/chuyển tác vụ và ai là chủ sở hữu duy nhất của focus cho từng giao dịch.
- [ ] Nội dung tại chỗ và cập nhật nền không tự giành focus; không mở modal chỉ vì một nút nhận focus.
- [ ] Dialog có tên từ heading nhìn thấy, đích ban đầu phù hợp công việc và nút thoát dùng được bằng bàn phím.
- [ ] Mở modal bằng showModal, đóng qua API hoặc method=dialog; không thêm trap toàn trang cạnh tranh.
- [ ] Nút mở được lưu từ currentTarget; kiểm tra lại connected/hidden/inert/disabled trước khi dùng làm đích trả về.
- [ ] Có đích dự phòng đã xác định và kiểm tra hậu điều kiện sau focus; không coi focus body ngẫu nhiên là xử lý xong.
- [ ] Callback đóng không giành một đích hợp lệ khác và không nhận quyền của revision hoặc component cũ.
- [ ] Chuyển màn hình làm DOM đích sẵn sàng, đồng bộ hidden/aria-current/document.title rồi focus đúng một lần.
- [ ] Callback chờ mất quyền khi có yêu cầu mới, tương tác mới hoặc cleanup; quyền render cũ cũng được kiểm soát riêng.
- [ ] Heading được chọn có chỉ báo thấy được; thử Tab/Shift+Tab, zoom, vùng cuộn và trường hợp bị lớp nổi che.
- [ ] Lưu/Hủy/Escape và invoker bị vô hiệu hóa/tháo node đều có ca thử; kết quả hủy không ghi dữ liệu nháp.
- [ ] Biên bản tách kết quả tĩnh/mock, trình duyệt và AT; ghi phiên bản, giới hạn chưa thử và không báo vượt quá bằng chứng.

## 10. Tóm tắt quyết định thiết kế

Quản lý tiêu điểm tốt không phải tối đa hóa số lần gọi `focus()`. Đó là duy trì một đường đi có ý nghĩa:

- Mở tác vụ riêng thì đưa người dùng vào đúng nơi bắt đầu.
- Đóng tác vụ phụ thì nối lại công việc, có đích dự phòng nếu chỗ cũ không còn.
- Chuyển màn hình thì chọn một mốc mới sau khi DOM sẵn sàng.
- Cập nhật tại chỗ hoặc tải dữ liệu nền thì thường giữ yên.
- Callback muộn và component cũ phải biết khi nào mình không còn quyền.
- Mã, vị trí cuộn, chỉ báo nhìn thấy và trải nghiệm công nghệ hỗ trợ đều cần được kiểm tra ở đúng lớp.

Với ứng dụng trình duyệt có DOM, biểu mẫu và dữ liệu bất đồng bộ, tiêu điểm là một phần trạng thái tương tác có vòng đời. Quản lý nó như một giao dịch của người dùng, không như một hiệu ứng trang trí sau render.

## Tài liệu tham khảo

- [WHATWG HTML Standard — Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus): Tra cơ chế focus, tabindex, autofocus và API để phân biệt đích lập trình với thứ tự điều hướng.
- [WHATWG HTML Standard — The dialog element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element): Tra showModal, đóng dialog, returnValue, phục hồi native và thời điểm phát sự kiện close.
- [WAI-ARIA APG — Dialog Modal Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): Tra lựa chọn focus ban đầu, nút thoát và đích tiếp tục theo luồng công việc khi đóng.
- [WAI Technique H102 — Creating modal dialogs with the HTML dialog element](https://www.w3.org/WAI/WCAG22/Techniques/html/H102): Tra lợi ích của dialog gốc và ca kiểm tra; đây là kỹ thuật hướng dẫn, không phải điều kiện bắt buộc duy nhất để đạt WCAG.
- [WAI Understanding 2.4.3 — Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order) và [2.4.11 — Focus Not Obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum): Đối chiếu thứ tự có ý nghĩa và điều kiện đích bàn phím không bị che hoàn toàn.
- [APG — Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/) và [WAI Understanding 3.2.1 — On Focus](https://www.w3.org/WAI/WCAG22/Understanding/on-focus): Tra phân biệt focus/selection và tránh đổi ngữ cảnh ngoài dự kiến chỉ do nhận focus.
