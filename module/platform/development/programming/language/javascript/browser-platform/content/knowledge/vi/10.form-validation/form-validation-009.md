# Liên kết thông báo lỗi với trường nhập và chuyển tiêu điểm phù hợp

> **Trọng tâm bài học:** Liên kết câu lỗi bằng văn bản với đúng điều khiển, đồng bộ trạng thái lỗi và cung cấp đường sửa bằng bàn phím. **Nguyên tắc cốt lõi:** Render đầy đủ trước khi chuyển tiêu điểm, và chỉ chuyển theo một hành động có chủ đích của người dùng chứ không giành tiêu điểm trong lúc họ sửa.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tên điều khiển, hướng dẫn, câu lỗi và bản tóm tắt theo trách nhiệm của từng thành phần.
- Thiết lập quan hệ nhãn và mô tả bằng ID ổn định; thêm, gỡ đúng token lỗi mà không mất hướng dẫn khác.
- Đồng bộ câu lỗi hiển thị, `aria-invalid` và quan hệ mô tả qua cả lúc xuất hiện lẫn lúc dọn lỗi.
- Áp dụng một chính sách focus nhất quán cho Kiểm tra, sửa lựa chọn, liên kết lỗi và Bắt đầu lại.
- Giải thích khi nào dùng vùng trạng thái thay cho việc phát thông báo trùng với đích focus.
- Kiểm chứng luồng ngoại tuyến bằng thuộc tính DOM, thao tác bàn phím và kế hoạch thử công nghệ hỗ trợ, không đánh đồng các loại bằng chứng.

Một biểu mẫu có thể phát hiện đúng mọi giá trị sai nhưng vẫn khiến người dùng không biết phải sửa ở đâu. Viền đỏ không giúp người không nhìn thấy màu. Một thông báo ở đầu trang không tự trở thành mô tả của trường nằm cuối trang. Gọi `focus()` liên tục lại có thể làm người dùng mất vị trí đang thao tác.

Bài này thuộc phần xác thực biểu mẫu của JavaScript trong trình duyệt. Trọng tâm là nối ba lớp lại với nhau: **lỗi bằng văn bản**, **quan hệ có thể xác định bằng chương trình** và **đường đi sửa lỗi bằng bàn phím**. Ta không xây bộ kiểm tra dữ liệu tổng quát, không gọi API và không gửi biểu mẫu.

Ví dụ xuyên suốt là một bảng chọn **kế hoạch học minh họa** hoàn toàn ngoại tuyến. Nó chỉ có những lựa chọn giả lập có sẵn; không yêu cầu tên, tài khoản, liên hệ hay dữ liệu thật. Mã không ghi nhật ký lựa chọn, không lưu trữ, không truyền dữ liệu và không có đường gửi biểu mẫu.

## Lỗi cần trả lời những câu hỏi nào?

Xét một giao diện gồm hai trường: “Chủ đề minh họa” và “Thời lượng minh họa”. Khi cả hai còn ở lựa chọn trống, dòng “Dữ liệu không hợp lệ” chưa đủ hữu ích. Người dùng cần biết:

1. Trường nào cần sửa?
2. Vì sao trạng thái hiện tại chưa được chấp nhận?
3. Có thể sửa bằng cách nào?
4. Làm sao đến đúng trường đó mà không phải dò lại cả trang?

WCAG 3.3.1 đề cập việc xác định mục bị lỗi và mô tả lỗi bằng văn bản. WCAG 3.3.3 bổ sung việc đưa gợi ý sửa khi đã biết và không gây ảnh hưởng đến an toàn hay mục đích nội dung. Các tiêu chí này không quy định rằng mọi trang đều phải dùng cùng một bố cục thông báo. Xem [Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html) và [Error Suggestion](https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion.html).

Trong thiết kế của bài, mỗi lỗi có hai cách tiếp cận:

- **Lỗi tại trường:** ngay cạnh điều khiển, giải thích cụ thể điều cần sửa.
- **Bản tóm tắt:** phía trước nhóm điều khiển, liệt kê các trường lỗi và có liên kết đến từng trường.

Hai vị trí dùng chung một mô hình lỗi, không chạy hai bộ quy tắc riêng. Nếu bản tóm tắt báo hai lỗi nhưng chỉ một trường còn mang trạng thái lỗi, giao diện đang tự mâu thuẫn.

### Phân biệt các nhiệm vụ

| Thành phần | Nhiệm vụ trong bài | Không tự làm được |
| --- | --- | --- |
| Nhãn `<label>` | Cho biết trường là gì | Giải thích mọi lỗi phát sinh |
| Hướng dẫn | Nêu cách chọn trước khi có lỗi | Thay thế nhãn |
| Văn bản lỗi | Nêu lỗi và cách sửa | Tự liên kết với điều khiển chỉ vì đứng cạnh |
| `aria-invalid` | Biểu đạt trạng thái đã kiểm tra và đang sai | Chạy quy tắc xác thực hoặc chặn hành động |
| `aria-describedby` | Nối điều khiển với mô tả bổ sung | Tự chuyển tiêu điểm |
| Bản tóm tắt | Cho cái nhìn toàn bộ và đường đến trường | Thay thế hoàn toàn lỗi tại trường |
| `focus()` | Đổi nơi nhận thao tác bàn phím | Đảm bảo mọi trình đọc màn hình đọc cùng một câu |

Đây là cách chia trách nhiệm cho ví dụ, không phải một thuộc tính ARIA duy nhất có thể giải quyết tất cả. Ta kiểm tra từng trách nhiệm riêng rồi mới đánh giá trải nghiệm toàn luồng.

## Bắt đầu bằng nhãn, hướng dẫn và ID ổn định

Một trường nên có tên rõ ràng trước khi bàn đến thông báo lỗi:

```html
<label for="sample-topic">Chủ đề minh họa (bắt buộc)</label>
<p id="sample-topic-hint">Chọn một chủ đề trong danh sách có sẵn.</p>
<select id="sample-topic" required
        aria-describedby="sample-topic-hint">
  <option value="">Chưa chọn</option>
  <option value="dom">DOM</option>
  <option value="events">Sự kiện</option>
</select>
<p id="sample-topic-error" hidden></p>
```

`for` của nhãn trỏ đúng `id` của điều khiển. ID của hướng dẫn và ID của lỗi khác nhau. Không dùng một ID lặp cho nhiều trường. Không thay tên trường thành nguyên đoạn lỗi, vì người dùng vẫn cần nhận ra điều khiển “Chủ đề minh họa” khi sửa.

Khi lỗi được hiển thị, ví dụ sẽ có dạng:

```html
<select id="sample-topic" required
        aria-invalid="true"
        aria-describedby="sample-topic-hint sample-topic-error">
  <option value="">Chưa chọn</option>
  <option value="dom">DOM</option>
  <option value="events">Sự kiện</option>
</select>
<p id="sample-topic-error">
  Lỗi: Chọn DOM hoặc Sự kiện trong danh sách.
</p>
```

Hướng dẫn cũ vẫn còn trong danh sách mô tả; ta chỉ thêm tham chiếu lỗi khi cần. Các ID trong `aria-describedby` được phân cách bằng khoảng trắng, không phải dấu phẩy. Quan hệ này có thể được công nghệ hỗ trợ sử dụng khi người dùng tiếp cận trường. Hướng dẫn về nhãn và chỉ dẫn nằm trong [WAI Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/).

### Chỉ đánh dấu lỗi sau thời điểm phù hợp

Một lựa chọn bắt buộc còn trống lúc trang vừa mở chưa có nghĩa là người dùng vừa thất bại. Trong bài, chỉ sau khi họ bấm **Kiểm tra lựa chọn**, giao diện mới đánh dấu các trường sai. Những lần thay đổi sau đó sẽ cập nhật kết quả để họ biết lỗi đã được sửa.

Kỹ thuật [W3C ARIA21](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA21.html) minh họa việc dùng `aria-invalid` cùng quan hệ mô tả, đồng thời lưu ý không đặt `aria-invalid="true"` trước khi xác thực. Xóa thuộc tính khi hết lỗi là một cách trở về trạng thái không lỗi; đặt nó thành `"false"` cũng biểu đạt trạng thái không lỗi.

Chú ý sự khác biệt giữa hai câu sau:

- “Không có lỗi được trình bày” có thể là **chưa kiểm tra**.
- “Đã kiểm tra và không có lỗi” là một **kết quả của hành động**.

Vì vậy, ví dụ giữ một cờ `hasChecked`, thay vì suy ra lịch sử tương tác chỉ từ sự vắng mặt của `aria-invalid`.

## Chọn cơ chế liên kết thông báo

### Cách dùng trong bài: `aria-describedby`

Bài sử dụng hướng dẫn và lỗi như các mô tả của điều khiển. Một hàm nhỏ chỉ thêm hoặc xóa **token ID lỗi thuộc quyền quản lý của nó**, không ghi đè các mô tả khác:

```js
function updateDescriptionToken(control, token, enabled) {
  const tokens = new Set(
    (control.getAttribute("aria-describedby") ?? "")
      .split(/\s+/)
      .filter(Boolean)
  );

  if (enabled) tokens.add(token);
  else tokens.delete(token);

  if (tokens.size > 0) {
    control.setAttribute("aria-describedby", [...tokens].join(" "));
  } else {
    control.removeAttribute("aria-describedby");
  }
}
```

Ví dụ trạng thái trước là `"topic-hint shared-note"`:

| Thao tác | Kết quả |
| --- | --- |
| Thêm `topic-error` | `topic-hint shared-note topic-error` |
| Thêm lần nữa | Không nhân đôi `topic-error` |
| Bỏ `topic-error` | `topic-hint shared-note` |

Nếu một thành phần khác thêm `shared-note` khi giao diện đang hoạt động, hàm vẫn đọc danh sách hiện tại rồi chỉnh đúng token của mình. Cách này tốt hơn việc khôi phục một chuỗi hướng dẫn đã chụp ở lúc khởi tạo, vì chuỗi cũ có thể không còn đầy đủ.

### Khi cân nhắc `aria-errormessage`

`aria-errormessage` dành riêng cho thông điệp lỗi. Theo WAI-ARIA 1.2, nó đi cùng `aria-invalid`; khi lỗi có hiệu lực, nội dung được tham chiếu phải không bị ẩn. Khi không còn phù hợp, phải ẩn nội dung hoặc bỏ quan hệ lỗi. `aria-describedby` nhận một danh sách ID, còn `aria-errormessage` trong phiên bản 1.2 tham chiếu một ID. Xem [định nghĩa `aria-describedby`](https://www.w3.org/TR/wai-aria-1.2/#aria-describedby) và [định nghĩa `aria-errormessage`](https://www.w3.org/TR/wai-aria-1.2/#aria-errormessage).

Đây là phương án thay thế về quan hệ, không phải lệnh đọc to. Đừng mặc định gắn cùng một đoạn lỗi vào cả hai thuộc tính rồi cho rằng sẽ được đọc tốt hơn. Trong một sản phẩm cần hỗ trợ nhiều tổ hợp trình duyệt và công nghệ hỗ trợ, hãy kiểm tra tổ hợp mục tiêu trước khi đổi mẫu liên kết. Ví dụ hoàn chỉnh dưới đây chọn một cơ chế nhất quán: hướng dẫn và lỗi dùng `aria-describedby`, không đồng thời thêm `aria-errormessage`.

Đối với một lỗi đang hoạt động, thiết kế bài giữ ba thay đổi đồng bộ:

```text
Có nội dung lỗi hiển thị
+ có aria-invalid="true" trên đúng điều khiển
+ có token mô tả lỗi trên đúng điều khiển
```

Khi hết lỗi, ta xóa token mô tả lỗi, xóa trạng thái lỗi và dọn nội dung cũ. Không để trường hết lỗi vẫn mô tả một câu “Lỗi: …” bị bỏ quên.

## Quyết định chuyển tiêu điểm trước khi viết mã

Tiêu điểm bàn phím là nơi nhận thao tác tiếp theo. Nó không đồng nhất với vị trí cuộn trang hay con trỏ đọc của mọi trình đọc màn hình. Bởi vậy, cuộn đến một khối đỏ không có nghĩa là bàn phím đã đến trường cần sửa.

HTML phân biệt khả năng nhận tiêu điểm bằng chương trình với tham gia điều hướng tuần tự. Trong ví dụ, tiêu đề tóm tắt có `tabindex="-1"` để gọi `focus()` mà không thêm một điểm Tab thường trực. `focus()` mặc định có thể cuộn phần tử vào tầm nhìn; `preventScroll: true` ngăn việc cuộn đó. Bài không bật tùy chọn này vì cần người dùng nhìn thấy đích vừa được đưa đến. Xem [HTML Standard về tiêu điểm](https://html.spec.whatwg.org/multipage/interaction.html#focus-management-apis) và [thuộc tính `tabindex`](https://html.spec.whatwg.org/multipage/interaction.html#the-tabindex-attribute).

### Hai chiến lược thường gặp, không chạy cả hai liên tiếp

| Chiến lược | Hợp với trường hợp nào? | Điều phải giữ |
| --- | --- | --- |
| Đưa đến trường lỗi đầu tiên | Ít trường, người dùng cần sửa ngay | Lỗi tại trường đã xuất hiện và được liên kết trước khi focus |
| Đưa đến tiêu đề tóm tắt | Nhiều lỗi, cần xem toàn cảnh | Có danh sách liên kết rõ ràng từ tóm tắt đến trường |

Ví dụ chọn **tiêu đề tóm tắt**. Một lần bấm Kiểm tra bị lỗi chỉ có một điểm đến chủ động. Không gọi `summary.focus()` rồi `firstInvalid.focus()` ngay sau đó: lệnh thứ hai làm mất mục đích của lệnh thứ nhất.

Bản tóm tắt là một lựa chọn thiết kế, không phải yêu cầu rằng mọi lỗi đều phải kéo tiêu điểm lên đầu trang. [WAI User Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/) trình bày các cách phản hồi tổng quát, lỗi tại trường và đường liên kết đến điều khiển. Bài dùng các thành phần đó nhưng chọn chính sách thông báo phù hợp với việc tập trung vào tóm tắt, thay vì chồng nhiều thông báo khẩn lên cùng nội dung.

### Bảng chính sách của ví dụ

| Sự kiện | Cập nhật lỗi? | Chuyển tiêu điểm? |
| --- | --- | --- |
| Trang vừa mở | Chưa hiển thị lỗi | Không |
| Bấm Kiểm tra, có lỗi | Tất cả trường và tóm tắt | Đến tiêu đề tóm tắt |
| Bấm Kiểm tra, không lỗi | Dọn lỗi, báo kết quả | Không, giữ tại nút |
| Đổi lựa chọn trước lần kiểm tra đầu | Chưa hiển thị lỗi | Không |
| Đổi lựa chọn sau lần kiểm tra đầu | Trường vừa đổi và tóm tắt | Không |
| Kích hoạt liên kết trong tóm tắt | Không chạy lại quy tắc | Đến trường đích |
| Bấm Bắt đầu lại | Xóa kết quả đã kiểm tra | Không, giữ tại nút |

Không bắt `Tab`, không tạo vòng `Tab` riêng và không dùng `tabindex` dương để “ưu tiên” trường lỗi. Trình tự điều hướng cần giữ ý nghĩa và khả năng thao tác theo [WCAG 2.4.3 Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html). Một liên kết lỗi cung cấp đường tắt do người dùng chọn; nó không thay thế thứ tự bàn phím của cả trang.

### Sơ đồ quyền cập nhật và quyền chuyển tiêu điểm

Hai hành động có thể dùng chung phần render nhưng không có cùng quyền chuyển focus. Nhánh thay đổi lựa chọn chưa từng kiểm tra dừng trước khi tạo lỗi; nhánh sửa sau kiểm tra không đi đến lệnh focus.

```mermaid
flowchart TD
  A["Bấm Kiểm tra"] --> B["Kiểm tra tất cả trường"]
  B --> C["Cập nhật lỗi tại trường và quan hệ mô tả"]
  C --> D["Dựng tóm tắt từ Map lỗi"]
  D --> E{"Đang xử lý hành động nào?"}
  E -->|"Kiểm tra còn lỗi"| F["Hiện tóm tắt rồi focus tiêu đề"]
  E -->|"Kiểm tra không lỗi"| G["Báo trạng thái và không gọi focus"]
  H["Đổi lựa chọn"] --> I{"Đã kiểm tra lần đầu?"}
  I -->|"Chưa"| J["Không hiện lỗi và không đổi focus"]
  I -->|"Rồi"| K["Kiểm tra trường vừa đổi"]
  K --> C
  E -->|"Thay đổi lựa chọn"| L["Giữ focus và chỉ báo nếu lỗi thay đổi"]
```

## Thông báo thay đổi mà không nói lặp

Một dòng “Đã kiểm tra, không còn lỗi” cần được nhận biết dù tiêu điểm vẫn ở nút. Ví dụ để sẵn một vùng `role="status"` rồi cập nhật văn bản của nó. Ngược lại, ở nhánh có lỗi, ta đã đưa tiêu điểm đến tiêu đề tóm tắt nên không đồng thời biến toàn bộ danh sách thành `role="alert"`.

Tài liệu [WCAG 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) phân biệt thông báo trạng thái không nhận tiêu điểm với thay đổi ngữ cảnh có chuyển tiêu điểm. Điều này giúp lựa chọn kênh phản hồi, thay vì luôn thêm một vùng live khẩn cấp cho mọi câu.

Quy ước riêng của ví dụ:

- Lần kiểm tra có lỗi: tiêu đề nhận focus, vùng trạng thái được dọn để tránh cạnh tranh thông báo.
- Lần kiểm tra không lỗi: không đổi focus, vùng trạng thái nhận câu kết quả ngắn.
- Khi sửa: chỉ báo khi thông điệp lỗi của trường thật sự thay đổi, không báo lại cùng một nội dung cho mọi sự kiện.
- Khi số lỗi về không do sửa: nói đã hết lỗi trong lượt đang kiểm tra, không nói “đã gửi thành công”. Không hề có bước gửi.

Đây là chính sách giảm trùng lặp của một bài thực hành, không phải bảo đảm từng từ sẽ được đọc giống nhau trên mọi công nghệ hỗ trợ. Việc một thuộc tính xuất hiện đúng trong DOM không thay thế kiểm thử trải nghiệm thực tế.

## Ví dụ hoàn chỉnh: kiểm tra lựa chọn minh họa ngoại tuyến

Chép toàn bộ khối sau vào một tệp HTML để mở trong trình duyệt. Tệp không phụ thuộc thư viện hoặc tài nguyên mạng. Nó cố ý dùng một `<section>` có điều khiển thay vì `<form>`: bài chỉ luyện phản hồi và tiêu điểm, không tạo hành vi gửi, kể cả gửi ngầm khi nhấn Enter trong một biểu mẫu thật.

Có hai nhóm lựa chọn cố định. Nút Kiểm tra không tạo hồ sơ, không thu thập thông tin cá nhân và không gửi điều gì. JavaScript chỉ đọc lựa chọn hiện tại để xác định thông điệp trong chính trang; mô hình lưu lâu hơn trong bộ nhớ chỉ gồm trạng thái đã kiểm tra và các mã trường đang lỗi.

### Đầu vào, đầu ra và quyết định thiết kế

Đầu vào chỉ là hai lựa chọn trong trang: Chủ đề thuộc `dom` hoặc `events`, Thời lượng thuộc `10` hoặc `20`; chuỗi trống là chưa chọn. Đầu ra là **giao diện phản hồi trong cùng tệp HTML**, không phải hồ sơ hoặc yêu cầu mạng:

| Đầu vào và hành động | Đầu ra tại trường và tóm tắt | Đích focus do mã chủ động đặt |
| --- | --- | --- |
| Cả hai trống, bấm Kiểm tra | Hai câu lỗi, hai trường mang trạng thái sai, hai liên kết trong tóm tắt | Tiêu đề tóm tắt |
| Sau lượt trên, chọn DOM | Chủ đề hết lỗi nhưng còn hướng dẫn; tóm tắt chỉ còn Thời lượng | Không đổi khỏi điều khiển đang sửa |
| Tiếp tục chọn 10 phút | Cả hai hết lỗi, tóm tắt ẩn, trạng thái nói đã sửa và chưa gửi gì | Không đổi khỏi điều khiển đang sửa |

Ba quyết định thiết kế cần đối chiếu với sản phẩm chạy được bên dưới:

1. **Một mô hình lỗi:** cả lỗi tại trường lẫn tóm tắt lấy từ `errors`; thứ tự mục lấy từ `fields` để không thay đổi theo thời điểm lỗi tái xuất hiện.
2. **Giữ node điều khiển và mô tả khác:** render chỉ sửa câu lỗi, token thuộc quyền sở hữu và trạng thái của trường. Không thay cả điều khiển đang nhận focus, cũng không ghi đè hướng dẫn do thành phần khác thêm.
3. **Tách thông báo khỏi điều hướng:** kiểm tra thất bại render xong mới focus tiêu đề; khi sửa chỉ cập nhật và báo ngắn khi trạng thái thay đổi. Nhờ vậy, người dùng có thể đi tiếp bằng Tab bình thường thay vì bị kéo về đầu.

Hai biên đáng thử là **chọn lại giá trị trống sau khi đã sửa hết** (một lỗi quay lại, không focus tự động) và **Bắt đầu lại khi đang có lỗi** (dọn cả mô hình, quan hệ và lịch sử kiểm tra). Ở trạng thái chưa kiểm tra, trường trống vẫn chưa bị gắn `aria-invalid="true"`; đó không phải kết quả kiểm tra hợp lệ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Liên kết lỗi và tiêu điểm: ví dụ ngoại tuyến</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.6;
      margin: 0;
      padding: 1.25rem;
      color: #17212b;
      background: #fff;
    }
    main { max-width: 45rem; margin-inline: auto; }
    .field { margin-block: 1.5rem; }
    label { display: block; font-weight: 700; }
    select, button { font: inherit; padding: .6rem; max-width: 100%; }
    select { min-width: 15rem; border: 2px solid #586575; }
    .hint { margin-block: .3rem; }
    .error { color: #8f1414; font-weight: 700; margin-block: .4rem; }
    [aria-invalid="true"] { border: 3px solid #8f1414; }
    .summary { border: 3px solid #8f1414; padding: 1rem; }
    .summary h2 { margin-block-start: 0; }
    .actions { display: flex; gap: .75rem; flex-wrap: wrap; }
    :focus-visible, .summary h2:focus {
      outline: 3px solid #004e9a;
      outline-offset: 4px;
    }
    [hidden] { display: none !important; }
    #lab-status { min-height: 1.6em; }
    a { color: #004e9a; }
  </style>
</head>
<body>
<main id="error-link-lab">
  <h1>Kế hoạch học minh họa</h1>
  <p>Chỉ chọn dữ liệu giả lập có sẵn. Trang không lưu hoặc gửi lựa chọn.</p>
  <p>Hãy thử bấm Kiểm tra khi chưa chọn gì, rồi dùng bàn phím sửa lỗi.</p>

  <section id="lab-summary" class="summary" hidden
           aria-labelledby="lab-summary-title">
    <h2 id="lab-summary-title" tabindex="-1"></h2>
    <p>Dùng liên kết bên dưới để đến trường cần sửa.</p>
    <ul id="lab-summary-list"></ul>
  </section>

  <section aria-labelledby="lab-choices-title">
    <h2 id="lab-choices-title">Lựa chọn giả lập</h2>
    <div class="field">
      <label for="lab-topic">Chủ đề minh họa (bắt buộc)</label>
      <p id="lab-topic-hint" class="hint">Chọn DOM hoặc Sự kiện.</p>
      <select id="lab-topic" required aria-describedby="lab-topic-hint">
        <option value="">Chưa chọn</option>
        <option value="dom">DOM</option>
        <option value="events">Sự kiện</option>
      </select>
      <p id="lab-topic-error" class="error" hidden></p>
    </div>

    <div class="field">
      <label for="lab-duration">Thời lượng minh họa (bắt buộc)</label>
      <p id="lab-duration-hint" class="hint">Chọn 10 hoặc 20 phút giả lập.</p>
      <select id="lab-duration" required
              aria-describedby="lab-duration-hint">
        <option value="">Chưa chọn</option>
        <option value="10">10 phút giả lập</option>
        <option value="20">20 phút giả lập</option>
      </select>
      <p id="lab-duration-error" class="error" hidden></p>
    </div>

    <div class="actions">
      <button id="lab-check" type="button">Kiểm tra lựa chọn</button>
      <button id="lab-restart" type="button">Bắt đầu lại</button>
    </div>
  </section>

  <p id="lab-status" role="status" aria-atomic="true">Chưa kiểm tra.</p>
  <p><a href="#lab-notes">Đến ghi chú sau phần thực hành</a></p>
  <section id="lab-notes">
    <h2>Ghi chú</h2>
    <p>Tab và Shift+Tab vẫn hoạt động bình thường, không có bẫy bàn phím.</p>
  </section>
</main>
<script>
(() => {
  "use strict";

  const root = document.getElementById("error-link-lab");
  const summary = root.querySelector("#lab-summary");
  const summaryTitle = root.querySelector("#lab-summary-title");
  const summaryList = root.querySelector("#lab-summary-list");
  const status = root.querySelector("#lab-status");
  const checkButton = root.querySelector("#lab-check");
  const restartButton = root.querySelector("#lab-restart");

  const fields = [
    {
      key: "topic",
      label: "Chủ đề minh họa",
      control: root.querySelector("#lab-topic"),
      error: root.querySelector("#lab-topic-error")
    },
    {
      key: "duration",
      label: "Thời lượng minh họa",
      control: root.querySelector("#lab-duration"),
      error: root.querySelector("#lab-duration-error")
    }
  ];
  const fieldsByKey = new Map(fields.map(field => [field.key, field]));
  const errors = new Map(); // Chỉ giữ mã trường và câu lỗi, không giữ lựa chọn.
  let hasChecked = false;

  function errorFor(key, value) {
    if (key === "topic") {
      return ["dom", "events"].includes(value)
        ? ""
        : "Chọn DOM hoặc Sự kiện trong danh sách.";
    }
    if (key === "duration") {
      return ["10", "20"].includes(value)
        ? ""
        : "Chọn 10 hoặc 20 phút giả lập trong danh sách.";
    }
    throw new Error("Mã trường không thuộc ví dụ.");
  }

  function updateDescriptionToken(control, token, enabled) {
    const tokens = new Set(
      (control.getAttribute("aria-describedby") ?? "")
        .split(/\s+/)
        .filter(Boolean)
    );
    if (enabled) tokens.add(token);
    else tokens.delete(token);

    if (tokens.size > 0) {
      control.setAttribute("aria-describedby", [...tokens].join(" "));
    } else {
      control.removeAttribute("aria-describedby");
    }
  }

  function renderField(field) {
    const message = errors.get(field.key) ?? "";
    if (message) {
      field.error.textContent = `Lỗi: ${message}`;
      field.error.hidden = false;
      updateDescriptionToken(field.control, field.error.id, true);
      field.control.setAttribute("aria-invalid", "true");
    } else {
      updateDescriptionToken(field.control, field.error.id, false);
      field.control.removeAttribute("aria-invalid");
      field.error.hidden = true;
      field.error.textContent = "";
    }
  }

  function evaluateField(field) {
    const message = errorFor(field.key, field.control.value);
    if (message) errors.set(field.key, message);
    else errors.delete(field.key);
    renderField(field);
  }

  function renderSummary() {
    summaryList.replaceChildren();
    for (const field of fields) {
      const message = errors.get(field.key);
      if (!message) continue;

      const item = document.createElement("li");
      const link = document.createElement("a");
      link.href = `#${field.control.id}`;
      link.dataset.field = field.key;
      link.textContent = `${field.label}: ${message}`;
      item.append(link);
      summaryList.append(item);
    }
    summaryTitle.textContent = errors.size
      ? `Có ${errors.size} trường cần sửa`
      : "";
    summary.hidden = errors.size === 0;
  }

  checkButton.addEventListener("click", () => {
    hasChecked = true;
    for (const field of fields) evaluateField(field);
    renderSummary();

    if (errors.size > 0) {
      status.textContent = "";
      // Tất cả nội dung lỗi đã tồn tại trước lệnh chuyển tiêu điểm này.
      summaryTitle.focus();
    } else {
      status.textContent = "Đã kiểm tra: không có lỗi. Không có dữ liệu nào được gửi.";
      // Không chuyển focus đi khỏi nút Kiểm tra.
    }
  });

  for (const field of fields) {
    field.control.addEventListener("change", () => {
      if (!hasChecked) return;
      const previous = errors.get(field.key) ?? "";
      evaluateField(field);
      renderSummary();
      const current = errors.get(field.key) ?? "";

      if (previous !== current) {
        status.textContent = current
          ? `${field.label}: cần sửa. Còn ${errors.size} trường lỗi.`
          : errors.size > 0
            ? `${field.label}: đã sửa lỗi. Còn ${errors.size} trường lỗi.`
            : "Các lỗi đã được sửa. Không có dữ liệu nào được gửi.";
      }
      // Không gọi focus() khi người dùng đang thay đổi lựa chọn.
    });
  }

  summaryList.addEventListener("click", event => {
    if (!(event.target instanceof Element)) return;
    const link = event.target.closest("a[data-field]");
    if (!link || !summaryList.contains(link)) return;
    // Giữ hành vi liên kết thông thường khi có phím bổ trợ.
    if (event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey) return;

    const field = fieldsByKey.get(link.dataset.field);
    if (!field || !errors.has(field.key)) return;
    const target = field.control;
    // Ví dụ sở hữu các điều khiển tĩnh, đang hiển thị, không nằm trong dialog.
    if (!root.contains(target) || !target.isConnected || target.disabled) return;
    target.focus();
    if (document.activeElement === target) {
      event.preventDefault();
    }
  });

  restartButton.addEventListener("click", () => {
    hasChecked = false;
    errors.clear();
    for (const field of fields) {
      field.control.selectedIndex = 0;
      renderField(field);
    }
    renderSummary();
    status.textContent = "Đã bắt đầu lại. Chưa kiểm tra.";
    // Nút vẫn tồn tại và không bị vô hiệu hóa; không cần kéo focus về đầu.
  });
})();
</script>
</body>
</html>
```

### Những gì nên quan sát

1. Lúc mới mở, cả hai lựa chọn trống nhưng chưa có khung lỗi tại trường.
2. Bấm **Kiểm tra lựa chọn**: tóm tắt xuất hiện với hai liên kết; tiêu đề tóm tắt nhận tiêu điểm và có viền nhận biết.
3. Bấm Tab từ tiêu đề để đến liên kết lỗi theo thứ tự DOM, rồi Enter trên liên kết đến trường tương ứng. Thiết lập bàn phím của hệ điều hành và trình duyệt có thể ảnh hưởng những loại phần tử được đưa vào điều hướng Tab; hãy bật chế độ điều hướng bàn phím thích hợp khi thử.
4. Chọn một giá trị hợp lệ: lỗi của trường đó được dọn; focus vẫn ở điều khiển vừa dùng. Nếu có lỗi khác, tóm tắt còn lại một mục.
5. Sửa hết: tóm tắt được ẩn và vùng trạng thái báo kết quả. Không có thông báo giả rằng đã lưu hoặc gửi.
6. Chọn lại “Chưa chọn” sau khi đã kiểm tra: lỗi của đúng trường xuất hiện lại, không có lệnh focus tự động.
7. Bấm **Bắt đầu lại**: lựa chọn về trống, lỗi biến mất và quay về trạng thái chưa kiểm tra. Nút Bắt đầu lại không bị thay thế nên vẫn là điểm tương tác hiện tại.

## Đọc luồng xử lý theo các bất biến

### Bất biến 1: Mô hình lỗi chỉ có một nguồn

`errors` là `Map` từ mã trường sang câu thông báo. Các lựa chọn không được chép vào tóm tắt, thuộc tính dữ liệu hay nhật ký. `evaluateField()` cập nhật mô hình; `renderField()` và `renderSummary()` chỉ trình bày mô hình đó.

Điều này giúp tránh hai lỗi thường gặp:

- Tóm tắt đếm từ một bộ chọn CSS, trong khi lỗi tại trường lại lấy từ một biến khác.
- Dùng nội dung `textContent` hiện tại của một đoạn lỗi để quyết định quy tắc nghiệp vụ.

Quy tắc trong ví dụ rất nhỏ để việc liên kết và chuyển tiêu điểm nổi bật. Các giá trị hợp lệ được liệt kê rõ trong `errorFor()`. Không được coi mã phía trình duyệt là biện pháp bảo vệ một hệ thống thật; ở đây không có hệ thống tiếp nhận dữ liệu và cũng không có tuyên bố xác thực phía máy chủ.

### Bất biến 2: Chưa render xong thì chưa focus

Trong nhánh kiểm tra có lỗi, thứ tự là:

```text
đọc lựa chọn giả lập
→ tính mô hình lỗi
→ cập nhật lỗi tại trường và quan hệ mô tả
→ cập nhật nội dung, liên kết và trạng thái ẩn của tóm tắt
→ đưa tiêu điểm đến tiêu đề tóm tắt
```

Không gọi `focus()` khi phần tử còn `hidden`. Không chuyển đến trường rồi mới gắn mô tả lỗi trong một tác vụ trễ không rõ thời điểm. Trong ví dụ thuần DOM đồng bộ, không cần `setTimeout()` hay `requestAnimationFrame()` để chờ đoạn HTML vừa cập nhật. Nếu dùng một framework render bất đồng bộ, điểm đặt lệnh focus phải theo cơ chế hoàn tất render của framework đó, không sao chép một thời gian chờ tùy ý từ bài này.

### Bất biến 3: Lượt chỉnh sửa không chiếm tiêu điểm

Sự kiện `change` phù hợp với hai `<select>` ở bài thực hành. Không nên bê nguyên chính sách này sang mọi kiểu nhập rồi tuyên bố rằng kiểm tra trên `change` luôn là lựa chọn tốt nhất. Với ô văn bản, còn phải cân nhắc nhập bằng bộ gõ, dán, tự động điền và thời điểm người dùng hoàn tất một đơn vị nhập.

Bất kể dùng sự kiện nào, tách câu hỏi **“có cập nhật lỗi không?”** khỏi **“có quyền đổi focus không?”**. Ở đây quyền đổi focus chỉ được cấp bởi hành động Kiểm tra bị lỗi hoặc kích hoạt liên kết lỗi. Việc sửa một trường không cấp quyền lôi người dùng đến trường khác.

### Bất biến 4: Thứ tự lỗi theo bố cục có ý nghĩa

`renderSummary()` duyệt `fields`, không duyệt thứ tự thêm của `Map`. Nếu người dùng sửa trường đầu rồi làm nó sai lại, mục lỗi vẫn đứng đúng thứ tự trường trong ví dụ, không nhảy xuống cuối vì thời điểm phát sinh mới hơn.

Trong giao diện động, thứ tự nghiệp vụ và thứ tự DOM có thể thay đổi. Đừng giả định danh sách khai báo từ lúc khởi tạo luôn còn đúng. Ví dụ này chỉ sở hữu hai trường tĩnh và nói rõ giới hạn đó.

### Bất biến 5: Liên kết đến đúng điều khiển, không phải đoạn lỗi

Các liên kết có `href="#lab-topic"` hoặc `href="#lab-duration"`. Đích là điều khiển để người dùng có thể sửa ngay. Trình xử lý `click` chỉ bổ sung việc focus đúng đích và chỉ hủy hành vi mặc định sau khi xác nhận `document.activeElement` đúng.

Liên kết vẫn có đích fragment thực, không dùng `href="#"` kèm một vùng click giả. Khi có phím bổ trợ, mã không giành hành vi liên kết của trình duyệt. Mã cũng không chặn Enter hoặc Tab toàn trang. Phần nội dung tóm tắt dùng `textContent`, không ghép HTML từ thông báo.

## Nếu chọn chiến lược trường lỗi đầu tiên

Trong một bảng chọn rất ngắn, có thể muốn bỏ bước đọc toàn bộ tóm tắt và đưa thẳng đến trường đầu cần sửa. Khi áp dụng, thay **đúng nhánh focus** sau khi render, không thêm một lệnh focus thứ hai bên cạnh chiến lược cũ:

```js
const firstInvalid = fields.find(field => errors.has(field.key));
if (firstInvalid) {
  firstInvalid.control.focus();
}
```

Đoạn này chỉ minh họa việc chọn đích trong mô hình hai trường tĩnh. Nó không tự xử lý điều khiển nằm trong tab đang ẩn, bước chưa mở hay thành phần đã bị tháo khỏi DOM. Trong một hệ thống phức tạp hơn, trước hết phải bảo đảm trường còn thuộc bước hiện tại, đang hiển thị và có thể nhận tương tác.

Cũng cần thiết kế lại phản hồi tổng quát cho chiến lược mới. Nếu chỉ nói lỗi của trường đang nhận focus, người dùng có thể chưa biết còn lỗi khác; bản tóm tắt vẫn có ích. Ngược lại, không nên phát đọc khẩn toàn bộ danh sách dài mỗi lần họ tiếp cận một trường. Hãy kiểm thử toàn luồng với người dùng và các công nghệ hỗ trợ mục tiêu, thay vì coi đoạn `find()` là giải pháp hoàn chỉnh.

### Khi lỗi không thuộc một trường cụ thể

“Phần minh họa hiện không khả dụng” không phải lỗi của lựa chọn Chủ đề. Không gắn lỗi đó vào một trường ngẫu nhiên chỉ để có chỗ đặt `aria-invalid`. Trong sản phẩm có tác vụ thật, thông báo hệ thống thuộc vùng phản hồi chung; lỗi ở trường thuộc trường. Bài ngoại tuyến này không mô phỏng lỗi mạng hay máy chủ vì không có tác vụ như vậy.

### Khi có kết quả đến muộn

Nếu mở rộng thành kiểm tra bất đồng bộ, đừng để một kết quả cũ kéo focus khỏi nơi người dùng đã chuyển đến. Cần xác định lượt kiểm tra còn hiệu lực, thành phần còn được gắn và chính sách chuyển tiêu điểm còn được người dùng cho phép ở thời điểm áp dụng. Hủy công việc cũ và loại bỏ kết quả lỗi thời là phần cần thiết của thiết kế đó. Ví dụ hiện tại không tạo yêu cầu, bộ hẹn giờ hoặc tác vụ nền nên không có nhánh đua bất đồng bộ để xử lý.

## Lỗi thường gặp và cách sửa

| Cách làm có vấn đề | Điều người dùng gặp | Điều chỉnh trong phạm vi bài |
| --- | --- | --- |
| Chỉ đổi viền thành đỏ | Không có lời giải thích bằng chữ | Có câu lỗi và nhãn trường rõ ràng |
| Dùng `placeholder` làm nhãn | Không có nhãn ổn định | Dùng `<label>` liên kết với điều khiển |
| Ghi đè `aria-describedby` bằng ID lỗi | Mất hướng dẫn hoặc ghi chú khác | Chỉnh đúng token lỗi đang sở hữu |
| Dọn câu lỗi nhưng giữ token và trạng thái sai | Mô tả, trạng thái và hình ảnh không khớp | Cập nhật cùng một hàm render |
| Focus vào phần tử còn ẩn | Lệnh không đưa được người dùng đến nơi cần đến | Hiện tóm tắt trước khi focus |
| Focus ngay mỗi khi lựa chọn chưa hợp lệ | Đang sửa cũng bị kéo đi | Chỉ chuyển theo chính sách hành động rõ ràng |
| Dùng `tabindex="1"`, `"2"` cho các lỗi | Thứ tự bàn phím dễ rối | Giữ điều khiển tự nhiên và thứ tự DOM hợp lý |
| Dùng alert, status và focus cho cùng toàn bộ lỗi | Có thể lặp hoặc tranh thông báo | Chọn kênh chính cho từng nhánh |
| Lỗi xuất hiện ngay khi trang vừa mở | Giao diện báo thất bại trước hành động kiểm tra | Phân biệt chưa kiểm tra với đã kiểm tra |
| Tạo HTML bằng cách chèn thông điệp vào `innerHTML` | Tăng bề mặt lỗi khi nguồn thông điệp thay đổi | Tạo nút và dùng `textContent` |
| Tái dựng cả khối chứa trường đang dùng | Focus có thể mất vì node bị thay thế | Giữ node điều khiển, chỉ cập nhật phần lỗi |
| Gọi “đã gửi thành công” sau kiểm tra cục bộ | Mô tả sai hành động thực tế | Nói đúng là đã kiểm tra, chưa gửi gì |

Đừng dùng `outline: none` chỉ để làm ảnh chụp đẹp hơn. Khi focus chuyển bằng chương trình, người nhìn màn hình cũng cần tìm ra đích. Ví dụ cố ý có quy tắc `.summary h2:focus` để tiêu đề tóm tắt có dấu hiệu rõ ngay cả khi khác biệt về cơ chế hiển thị focus của trình duyệt ảnh hưởng `:focus-visible`.

## Kiểm thử theo hành trình, không chỉ nhìn DOM

Một phép kiểm tra tự động có thể xác nhận ID tồn tại hoặc thuộc tính được xóa, nhưng không thay thế việc nghe và thao tác thực tế. Đặc biệt, việc thông báo live được đọc vào thời điểm nào phụ thuộc công nghệ hỗ trợ và thiết lập của người dùng.

### Ma trận thao tác tối thiểu

| Ca | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Chưa kiểm tra | Mở trang, đi qua hai trường bằng bàn phím | Nhãn và hướng dẫn có sẵn; chưa có lỗi được đánh dấu |
| Hai lỗi | Để cả hai trống rồi bấm Kiểm tra | Hai lỗi tại trường, hai liên kết, tiêu đề tóm tắt nhận focus |
| Đến lỗi thứ hai | Kích hoạt liên kết Thời lượng trong tóm tắt | `document.activeElement.id` là `lab-duration`; có thể chọn ngay |
| Sửa một lỗi | Chọn 10 phút sau lần kiểm tra | Lỗi thời lượng được dọn; focus không nhảy; tóm tắt còn chủ đề |
| Sửa hết | Chọn DOM | Tóm tắt ẩn, không còn trạng thái lỗi, có phản hồi đã sửa |
| Lỗi tái xuất hiện | Chọn lại Chưa chọn ở Chủ đề | Chỉ chủ đề lỗi; focus vẫn ở Chủ đề |
| Kiểm tra không lỗi | Chọn đủ hai giá trị rồi bấm Kiểm tra | Không chuyển focus; báo không lỗi và không gửi dữ liệu |
| Bắt đầu lại | Bấm Bắt đầu lại từ trạng thái có lỗi | Về lựa chọn trống, không lỗi được đánh dấu, trạng thái chưa kiểm tra |
| Lặp nhiều lượt | Kiểm tra, sửa, làm sai, kiểm tra lại | Không nhân đôi ID mô tả hoặc mục tóm tắt |
| Ra khỏi ví dụ | Dùng Tab và Shift+Tab qua các liên kết và nút | Đi qua được, không mắc vòng lặp nhân tạo |

### Các kiểm tra có thể thực hiện trong DevTools

Sau lần kiểm tra có hai lỗi, có thể chạy các biểu thức **chỉ đọc** sau trong Console:

```js
// Đích focus sau khi bấm Kiểm tra với lựa chọn còn trống.
document.activeElement.id; // "lab-summary-title"

// ID mô tả của trường phải gồm cả hướng dẫn và lỗi.
document.getElementById("lab-topic").getAttribute("aria-describedby");
// "lab-topic-hint lab-topic-error"

// Đếm điều khiển đang được đánh dấu, không đếm các đoạn văn màu đỏ.
document.querySelectorAll(
  '#error-link-lab select[aria-invalid="true"]'
).length; // 2
```

Sau khi chọn DOM, kiểm tra lại trường Chủ đề:

```js
const control = document.getElementById("lab-topic");
control.hasAttribute("aria-invalid"); // false
control.getAttribute("aria-describedby"); // "lab-topic-hint"
document.getElementById("lab-topic-error").hidden; // true
```

Không đưa lựa chọn thật, thông tin cá nhân hay nội dung nhạy cảm vào Console. Ví dụ chỉ dùng dữ liệu giả lập và cũng không cần in giá trị điều khiển để kiểm tra quan hệ lỗi.

### Kiểm tra với công nghệ hỗ trợ và chế độ hiển thị

Cần tự thử ít nhất một tổ hợp trình duyệt và trình đọc màn hình phù hợp với sản phẩm định hỗ trợ. Ghi rõ tổ hợp và thiết lập đã thử, không chỉ ghi “hỗ trợ trình đọc màn hình”. Những câu hỏi nên ghi nhận:

- Khi đến một trường lỗi, có nhận ra nhãn, hướng dẫn và câu lỗi không?
- Sau lần Kiểm tra bị lỗi, có nhận ra vị trí tóm tắt và số trường cần sửa không?
- Liên kết có đưa đến điều khiển sửa được không?
- Khi sửa, có bị ngắt hoặc nghe lặp đến mức khó thao tác không?
- Ở mức thu phóng lớn, đích focus có nằm trong tầm nhìn và có dễ phân biệt không?
- Khi dùng màu tương phản cao hoặc màu hệ thống, còn nhận ra focus và câu lỗi bằng chữ không?

Bài cung cấp kịch bản kiểm thử, không khẳng định ví dụ đã được kiểm chứng trên mọi trình đọc màn hình. Việc kiểm tra cú pháp JavaScript hay kiểm tra thuộc tính DOM chỉ là những lớp bằng chứng khác nhau.

## Bài thực hành

Các bài sau dùng lại đúng dữ liệu giả lập và hoạt động hoàn toàn trong trang. Không thêm tác vụ gửi, lưu trữ hay thu thập dữ liệu thật.

### Bài 1: Giữ mô tả do thành phần khác thêm

Giả sử trường Chủ đề đang có `aria-describedby="lab-topic-hint extra-note"`, trong đó `extra-note` là ID của một ghi chú có thật trong trang. Hãy mô tả kết quả sau hai lần thêm token `lab-topic-error` rồi một lần gỡ token đó.

Yêu cầu: không nhân đôi token, không mất `extra-note`, không để thuộc tính chứa các dấu cách thừa khi danh sách trống. Không cần thay đổi tệp ví dụ để giải bằng tay.

### Bài 2: Đổi chính sách focus

Trong một bản sao luyện tập, chọn chiến lược trường lỗi đầu tiên. Chỉ sửa điểm chuyển focus của lượt Kiểm tra bị lỗi và cách phản hồi tổng quát nếu cần. Không thêm focus vào sự kiện thay đổi lựa chọn.

Tiêu chí: khi cả hai sai, đích là Chủ đề; khi chỉ Thời lượng sai, đích là Thời lượng; khi không lỗi, focus ở nút Kiểm tra. Mỗi nhánh có nhiều nhất một lần chuyển focus chủ động.

### Bài 3: Truy vết một lỗi tái xuất hiện

Lập bảng trạng thái cho chuỗi: mở trang → Kiểm tra → chọn DOM → chọn 10 phút → đưa Chủ đề về Chưa chọn → Bắt đầu lại.

Với mỗi bước, ghi `hasChecked`, số mục lỗi, trạng thái ẩn của tóm tắt và lý do có hoặc không chuyển focus. Không suy số lỗi từ màu của phần tử.

### Bài 4: Tìm lỗi trong đoạn mã

```js
function showProblem(control, message) {
  control.setAttribute("aria-invalid", "true");
  control.setAttribute("aria-describedby", "one-error");
  document.getElementById("one-error").textContent = message;
  control.focus();
}
```

Giả sử hàm được gọi sau mỗi lần người dùng thay đổi lựa chọn. Hãy chỉ ra ít nhất bốn vấn đề thiết kế hoặc dữ kiện còn thiếu để quyết định hàm có dùng an toàn được không. Phân biệt lỗi chắc chắn trong bối cảnh đã cho với điều còn phải kiểm tra trong HTML.

### Bài 5: Viết một ca kiểm thử hồi quy

Chọn lỗi “gỡ lỗi làm mất hướng dẫn”. Viết đủ trạng thái ban đầu, thao tác, kỳ vọng tại trường, kỳ vọng ở tóm tắt và kỳ vọng tiêu điểm. Ca kiểm thử phải làm thất bại một triển khai dùng `removeAttribute("aria-describedby")` vô điều kiện.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–5 sau khi tự giải</summary>

**Bài 1.** Kết quả theo thứ tự thao tác:

| Thời điểm | Giá trị `aria-describedby` |
| --- | --- |
| Ban đầu | `lab-topic-hint extra-note` |
| Thêm lần 1 | `lab-topic-hint extra-note lab-topic-error` |
| Thêm lần 2 | `lab-topic-hint extra-note lab-topic-error` |
| Gỡ lỗi | `lab-topic-hint extra-note` |

`Set` loại token trùng; `delete` chỉ gỡ token lỗi. Hàm đọc danh sách hiện tại ở mỗi lần gọi, nên không làm mất ghi chú khác được thêm trong lúc chạy. Nếu danh sách thực sự không còn token nào, gỡ thuộc tính thay vì ghi một chuỗi dấu cách; riêng dữ kiện bài này vẫn còn hai token hợp lệ.

**Bài 2.** Sau `renderSummary()` ở nhánh kiểm tra có lỗi, lấy `fields.find(field => errors.has(field.key))` rồi focus điều khiển của kết quả đó, **thay cho** `summaryTitle.focus()`. Cả hai sai thì tìm thấy Chủ đề trước; Chủ đề đúng, Thời lượng sai thì tìm thấy Thời lượng. Nhánh không lỗi vẫn chỉ cập nhật status, nên không có lệnh focus rời nút Kiểm tra khi kích hoạt bằng bàn phím.

Giữ tóm tắt và liên kết cho người cần xem toàn bộ lỗi; không focus cả tóm tắt lẫn trường, không thêm focus vào `change`. Lỗi tại trường phải được render trước để đích đã có quan hệ mô tả khi nhận focus. Việc có cần bổ sung thông báo số lỗi hay không phải được kiểm thử với tổ hợp công nghệ hỗ trợ mục tiêu; không tự chồng thêm alert cho toàn bộ danh sách.

**Bài 3.** Số mục dưới đây là `errors.size` trong mô hình, không phải số lựa chọn trống. Giả sử người dùng đang thao tác điều khiển/nút tương ứng bằng bàn phím:

| Bước | `hasChecked` | Số lỗi | `summary.hidden` | Chính sách tiêu điểm |
| --- | --- | --- | --- | --- |
| Mở trang | `false` | 0 | `true` | Không focus chủ động; chưa kiểm tra |
| Kiểm tra | `true` | 2 | `false` | Đến tiêu đề tóm tắt sau render |
| Chọn DOM | `true` | 1 | `false` | Giữ ở Chủ đề vì đang sửa |
| Chọn 10 phút | `true` | 0 | `true` | Giữ ở Thời lượng; báo đã sửa |
| Chủ đề về Chưa chọn | `true` | 1 | `false` | Giữ ở Chủ đề dù lỗi quay lại |
| Bắt đầu lại | `false` | 0 | `true` | Không gọi focus; nút Bắt đầu lại vẫn còn |

Hai hàng có 0 lỗi ở đầu và cuối là **chưa kiểm tra**, khác với hàng 0 lỗi sau khi chọn đủ. Vì thế không thể thay `hasChecked` bằng phép kiểm tra `errors.size === 0`.

**Bài 4.** Các vấn đề chắc chắn của chính sách đã cho là: (1) ghi đè toàn bộ danh sách mô tả thay vì bảo toàn token khác; (2) gọi focus sau mọi thay đổi, trái với chính sách không giành focus khi sửa; (3) không có nhánh dọn token, nội dung và trạng thái khi hết lỗi. Ngoài ra, dùng mã lỗi cố định `one-error` cho một hàm nhận nhiều điều khiển có thể khiến nhiều trường cùng tham chiếu nội dung bị ghi đè, không còn câu lỗi riêng.

Những dữ kiện phải kiểm tra trong HTML là: phần tử `one-error` có tồn tại và ID có duy nhất không, nó có đang hiện khi lỗi có hiệu lực không, nhãn có đúng không và điều khiển có thể nhận focus không. Đoạn JavaScript **chưa chứng minh** rằng DOM trùng ID; nó chỉ cho thấy một ID được dùng cố định. Thứ tự cập nhật cũng chưa thể bảo đảm lỗi đã hiện vì không có lệnh bỏ `hidden`. `textContent` tự nó không phải lỗi chèn HTML; cách sửa là tách cập nhật trạng thái khỏi quyết định điều hướng, dùng phần tử lỗi riêng và hàm quản lý token.

**Bài 5.** Ca hồi quy có thể viết như sau:

- **Cho trước:** cả hai trường trống, bấm Kiểm tra; Chủ đề có `aria-invalid="true"`, mô tả gồm hint và error; tóm tắt có hai mục.
- **Khi:** đưa focus đến Chủ đề bằng liên kết lỗi, chọn DOM để phát sinh `change`.
- **Thì tại trường:** `aria-invalid` được gỡ; `lab-topic-error` ẩn và có nội dung rỗng; `aria-describedby` chỉ còn `lab-topic-hint`, không còn token lỗi.
- **Thì toàn luồng:** tóm tắt chỉ còn Thời lượng và liên kết đúng đích; `document.activeElement` vẫn là Chủ đề. Không phát thông báo đã lưu hay đã gửi.

Biến thể hỏng gọi `removeAttribute("aria-describedby")` vô điều kiện sẽ làm thất bại kỳ vọng **hint còn**, dù màu lỗi đã biến mất. Kiểm tra riêng focus ngăn một bản sửa làm đúng thuộc tính nhưng lại kéo người dùng ra khỏi trường.

</details>

## Câu hỏi tự kiểm tra

1. Chỉ đặt `aria-invalid="true"` có thực thi quy tắc hoặc ngăn một hành động được không?
2. Vì sao tiêu đề tóm tắt dùng `tabindex="-1"` thay vì một số dương?
3. Trong WAI-ARIA 1.2, `aria-describedby` và `aria-errormessage` khác nhau về mục đích và quan hệ với trạng thái lỗi thế nào?
4. Vì sao mẫu không đồng thời đặt `role="alert"` cho toàn bộ tóm tắt ngay lúc focus tiêu đề của nó?
5. Nếu một kết quả kiểm tra bất đồng bộ cũ trả về sau khi người dùng chuyển sang việc khác, chỉ kiểm tra nó có lỗi đã đủ để gọi focus chưa?
6. Một bài kiểm tra DOM báo mọi ID và thuộc tính đúng có đủ để kết luận trình đọc màn hình đọc thông báo đúng thứ tự không?

<details>
<summary>Mở đáp án tự kiểm tra 1–6</summary>

1. **Không.** Thuộc tính biểu đạt trạng thái lỗi đã xác định, không tự tính quy tắc, tạo câu lỗi hay chặn hành động. Trong ví dụ, `errorFor()` quyết định lỗi và hàm render cập nhật trạng thái tương ứng.
2. **Để nhận focus bằng chương trình mà không chủ động thêm một điểm Tab thường trực.** Số dương can thiệp thứ tự điều hướng, không phải công cụ đánh dấu mức ưu tiên của lỗi. Vẫn phải kiểm thử hành vi theo thiết lập trình duyệt/hệ điều hành và giữ các liên kết, trường tự nhiên trong thứ tự có ý nghĩa.
3. **`aria-describedby` trỏ danh sách ID mô tả bổ sung, có thể gồm hướng dẫn lẫn lỗi; `aria-errormessage` trong phiên bản 1.2 trỏ một phần tử cung cấp lỗi và dùng cùng `aria-invalid`.** Khi lỗi có hiệu lực, nội dung lỗi được tham chiếu phải hiện; khi không còn phù hợp thì ẩn nó hoặc bỏ quan hệ lỗi. Không cơ chế nào là lệnh focus hay bảo đảm phát âm giống nhau trên mọi tổ hợp.
4. **Để tránh hai kênh tranh hoặc lặp thông báo cho cùng lượt kiểm tra.** Mẫu chọn focus tóm tắt cho nhánh có lỗi, còn status báo kết quả khi giữ focus ở nút hoặc trường. Đây là chính sách của ví dụ, không phải lệnh cấm mọi live region trong mọi biểu mẫu.
5. **Chưa.** Phải xác nhận lượt kiểm tra còn hiệu lực, thành phần còn tồn tại và việc chuyển focus vẫn phù hợp với tương tác hiện tại; loại kết quả lỗi thời thay vì áp dụng nó. Một lỗi đúng về nội dung không tự cấp quyền giành tiêu điểm về giao diện cũ.
6. **Không.** DOM đúng là bằng chứng về cấu trúc, không đo được lời đọc, thời điểm phát live region hay sự ngắt lời khi thao tác. Cần thử bằng bàn phím trong trình duyệt thật và nghe trên tổ hợp công nghệ hỗ trợ mục tiêu, ghi rõ phần đã thử và chưa thử.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra mỗi điều khiển có nhãn liên kết bằng `for`/`id`; mọi ID của hint, error và đích liên kết đều duy nhất, có thật.
- [ ] Mở mới ví dụ: trường trống nhưng chưa gắn `aria-invalid="true"` và chưa có lỗi hiện; trạng thái nói chưa kiểm tra.
- [ ] Kiểm tra khi cả hai trống: mỗi trường có câu lỗi cụ thể, trạng thái sai và token mô tả đúng; tóm tắt có đúng hai mục theo thứ tự trường.
- [ ] Xác nhận tiêu đề tóm tắt đã hiện và có nội dung trước lệnh focus; chỉ một đích focus được chọn cho lượt kiểm tra thất bại.
- [ ] Sửa một trường: lỗi, token lỗi và trạng thái sai cùng được dọn, các token hướng dẫn khác còn nguyên, focus không rời điều khiển đang sửa.
- [ ] Thử thêm token lỗi nhiều lần rồi gỡ: không trùng token, không xóa mô tả khác; danh sách rỗng thực sự thì thuộc tính được gỡ.
- [ ] Dùng Enter trên từng liên kết lỗi để đến đúng điều khiển; Tab/Shift+Tab đi qua và rời được ví dụ, không bị chặn hoặc tạo vòng riêng.
- [ ] Kiểm tra viền focus nhận ra được ở tiêu đề và điều khiển; không chỉ dùng màu để nói lỗi, đối chiếu cả thu phóng và chế độ màu hệ thống.
- [ ] Thử sửa hết, làm sai lại và Bắt đầu lại: số mục tóm tắt, trạng thái ẩn và `hasChecked` đúng; không giữ câu lỗi cũ.
- [ ] Kiểm tra nhánh không lỗi không gọi focus ra khỏi nút; câu trạng thái không tuyên bố đã gửi/lưu và không có alert lặp toàn bộ tóm tắt.
- [ ] Kiểm tra tệp ví dụ không có gửi biểu mẫu, yêu cầu mạng, lưu trữ hay ghi nhật ký lựa chọn; chỉ dùng dữ liệu giả lập đã nêu.
- [ ] Ghi rõ tổ hợp trình duyệt, bàn phím và công nghệ hỗ trợ đã thử cùng kết quả nghe/nhìn; để riêng kiểm thử tự động, mô phỏng DOM và phần chưa kiểm chứng.

## Điểm cần mang theo

Một câu lỗi hiệu quả không chỉ đứng gần trường: nó có nội dung đủ dùng, có quan hệ xác định được với đúng điều khiển và có đường sửa thuận tiện. Một chính sách focus tốt không chỉ đưa người dùng đến lỗi: nó còn biết **khi nào không nên chuyển**.

Trong mẫu đã xây, trình tự cốt lõi là **tính lỗi → cập nhật thông báo và quan hệ → cập nhật tóm tắt → chỉ chuyển tiêu điểm theo hành động đã chọn**. Giữ điều khiển tự nhiên, giữ hướng dẫn khi thêm lỗi, dọn đủ trạng thái khi hết lỗi và kiểm thử bằng bàn phím lẫn công nghệ hỗ trợ mục tiêu.

## Tài liệu tham khảo

- [WAI Forms Tutorial: User Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/): các dạng phản hồi tổng quát và tại trường.
- [WAI Forms Tutorial: Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/): tổ chức chỉ dẫn cho điều khiển.
- [W3C ARIA21](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA21.html): trạng thái lỗi và mô tả liên kết.
- [WAI-ARIA 1.2: `aria-describedby`](https://www.w3.org/TR/wai-aria-1.2/#aria-describedby) và [`aria-errormessage`](https://www.w3.org/TR/wai-aria-1.2/#aria-errormessage): ý nghĩa của các quan hệ ARIA dùng để đối chiếu trong bài.
- [HTML Standard: Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus): mô hình và API tiêu điểm của nền tảng.
- [WCAG: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html), [Error Suggestion](https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion.html), [Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html) và [Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): mục tiêu tiếp cận cần đánh giá, không phải chứng nhận tự động cho một đoạn mã.
