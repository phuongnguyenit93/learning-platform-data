# Cập nhật lạc quan và khôi phục khi máy chủ từ chối

> **Trọng tâm bài học:** Hiển thị thay đổi lạc quan mà vẫn tách rõ dự đoán, xác nhận và kết quả chưa xác định của từng mục. **Nguyên tắc cốt lõi:** Chỉ khôi phục đúng snapshot còn thuộc thao tác khi có bằng chứng từ chối; nếu mất khả năng quan sát thì giữ nhãn chưa rõ và đối chiếu, không tự coi là chưa lưu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt giá trị được xác nhận, giá trị hiển thị lạc quan và kết quả chưa xác định.
- Chụp đủ trạng thái trước thao tác để khôi phục đúng một mục.
- Chỉ cho phép kết quả còn sở hữu thao tác cập nhật giao diện.
- Giải thích vì sao HTTP không thành công, lỗi đọc JSON hoặc hủy chờ không tự chứng minh thao tác chưa được áp dụng.
- Dùng một lần đọc đối chiếu để giải quyết bất định mà không tự gửi lại thao tác ghi.
- Kiểm tra các trình tự hoàn tất khác nhau bằng fixture ngoại tuyến có thể điều khiển.

Khi người học bấm đánh dấu một bản nháp là đã hoàn thành, giao diện có thể đổi ngay thay vì chờ phản hồi. Cảm giác nhanh hơn ấy đến từ việc hiển thị một dự đoán có kiểm soát, không phải từ việc máy chủ đã lưu nhanh hơn. Phần khó của cập nhật lạc quan nằm ở lúc dự đoán sai, hoặc lúc ứng dụng không còn đủ bằng chứng để biết nó đúng hay sai.

Bài này thiết kế một danh sách ba bản nháp giả. Mỗi mục có trạng thái hoàn thành và phiên bản. Người dùng có thể thao tác trên hai mục khác nhau, chủ động giao kết quả theo thứ tự khác nhau, gặp từ chối nghiệp vụ, xung đột phiên bản, mất phản hồi hoặc dữ liệu phản hồi không đọc được. Toàn bộ hoạt động nằm trong một tệp HTML và bộ nhớ của trang; không có yêu cầu mạng hay tác động tới dịch vụ thật.

## 1. Bối cảnh và kiến thức cần có

Bạn cần đọc được hàm bất đồng bộ, Promise, Map, object sao chép nông, Request, Response và sự kiện DOM. Không cần cài thư viện quản lý trạng thái. Mã mẫu chỉ dùng constructor và bộ đọc của nền tảng; không gọi hàm gửi mạng.

### Tình huống có lợi và tình huống nên chờ

Một dấu đánh dấu hoàn thành của bản nháp cá nhân có thể phù hợp với cách hiển thị lạc quan: ý định nhỏ, dễ giải thích và có thể đối chiếu. Ngược lại, giao diện xác nhận một giao dịch thật hoặc một hành động khó đảo ngược thường cần thông báo chờ xác nhận rõ ràng hơn. Tốc độ cảm nhận không phải lý do để ghi “đã lưu” khi mới bắt đầu gửi.

Quy tắc sản phẩm trong bài là:

1. Đổi dấu ngay nhưng ghi “Đang chờ xác nhận”.
2. Khi có bằng chứng chấp nhận hợp lệ, thay dự đoán bằng bản được xác nhận.
3. Khi có bằng chứng từ chối chắc chắn, khôi phục snapshot của đúng mục.
4. Khi chưa biết kết quả, giữ dấu tạm có nhãn và yêu cầu đối chiếu; không khôi phục mù, không tự gửi lại.

Đây là chính sách của bài, không phải hành vi tự có của Fetch API.

## 2. Đừng trộn ba lớp trạng thái

Giả sử mục n1 đang có done = false, version = 1. Người dùng muốn done = true.

| Lớp | Nội dung | Ai có quyền khẳng định? |
| --- | --- | --- |
| Bản được xác nhận | done false, version 1 | Một lần đọc hoặc phản hồi ghi đã được kiểm tra |
| Ý định hiện tại | Muốn done true, dựa trên version 1 | Lượt thao tác do người dùng tạo |
| Hình ảnh đang hiển thị | done true, có nhãn đang chờ | Chính sách giao diện lạc quan |

Trong khi chờ, không tăng version cục bộ lên 2 để giả làm bản đã xác nhận. Version trong giao diện vẫn là phiên bản nền của snapshot. Chỉ phản hồi được kiểm tra mới có thể thay phiên bản đó.

Một object tối giản của thao tác gồm:

- id của mục.
- before: bản xác nhận trước thao tác, sao chép riêng.
- desired: trạng thái người dùng muốn.
- token: căn cước của lượt; hai lượt có dữ liệu giống nhau vẫn là hai lượt.
- phase: đang gửi, chưa rõ kết quả, xung đột hoặc đang đối chiếu.

Snapshot không nên là tham chiếu tới object sẽ bị thay đổi tiếp. Trong bài, mọi trường dữ liệu đều là primitive nên sao chép nông đủ cho một hàng. Nếu hàng có mảng lồng nhau, cần quyết định sao chép hay bất biến ở mức sâu hơn theo hợp đồng; dấu ba chấm một lớp không tự tạo bản sao sâu.

### Xác nhận là dữ kiện, không phải màu sắc

Dấu màu xanh, biểu tượng tích hoặc spinner chỉ biểu diễn trạng thái. Chúng không tạo ra bằng chứng. Một mục được tô như đã hoàn thành nhưng còn ghi “Chưa rõ kết quả” vẫn là một dự đoán chưa được xác nhận.

Không chỉ dùng màu để báo lỗi. Cần có chữ để phân biệt đang chờ, đã xác nhận, bị từ chối và cần đối chiếu. Phần thực hành giữ nút và nhãn theo từng hàng, đồng thời có một vùng thông báo chung.

## 3. Xác định loại thất bại trước khi khôi phục

### 3.1. Bằng chứng từ chối chắc chắn

Hợp đồng giả định của dịch vụ trong bài quy định:

- HTTP 422 kèm envelope hợp lệ code RULE, applied false và đúng id: thao tác này bị từ chối, không thay dữ liệu.
- HTTP 409 kèm envelope hợp lệ code VERSION, applied false và đúng id: thao tác này không được áp dụng do phiên bản nền không còn khớp.

Căn cứ để khôi phục là hợp đồng applied false đã được kiểm tra, không phải chỉ một con số HTTP. Một ứng dụng khác có thể dùng mã và envelope khác; cần đọc hợp đồng của chính ứng dụng đó.

RFC 9110 mô tả 409 là xung đột với trạng thái hiện tại của tài nguyên. Nó không cung cấp thuật toán khôi phục giao diện cho bạn. [RFC 9110, mục 15.5.10](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10).

Với RULE, snapshot cũ có thể trở lại trạng thái được phép thao tác. Với VERSION, thao tác của mình chắc chắn không áp dụng nhưng snapshot cũ có thể đã lỗi thời. Bài khôi phục hình ảnh cũ rồi đánh dấu xung đột, giữ khóa của mục tới khi đọc đối chiếu. Không gọi snapshot đó là “dữ liệu mới nhất”.

### 3.2. Lỗi quan sát, chưa biết đã lưu hay chưa

Các trường hợp dưới đây không đủ để kết luận “chưa lưu”:

- Không nhận được phản hồi.
- Đã nhận metadata nhưng không đọc được body.
- JSON hoặc cấu trúc phản hồi không đúng hợp đồng.
- Đã hủy chờ ở phía người dùng.
- Một mã HTTP không có cam kết rõ về việc thao tác đã được áp dụng hay chưa.

Promise trả về và Promise đọc body là những ranh giới riêng trong Fetch. Phản hồi HTTP nhận được không tự bảo đảm dữ liệu đã đọc, hiểu hoặc chấp nhận ở tầng nghiệp vụ. [WHATWG Fetch, Fetch methods và Body mixin](https://fetch.spec.whatwg.org/#fetch-method).

Trong bài, hai fixture cùng ném TypeError có thể khác tác động:

- lost-before: không thay dữ liệu rồi không giao được phản hồi.
- lost-after: đã thay dữ liệu, sau đó không giao được phản hồi.

Client nhận cùng một loại thất bại. Nó phải đưa cả hai tới “chưa rõ”, chứ không suy đoán tác động từ tên ngoại lệ. Bảng kho giả hiển thị sự khác nhau cho người học, nhưng controller không có quyền nhìn vào bảng đó để ra quyết định.

### 3.3. Hủy chờ không phải một thao tác hoàn tác

AbortSignal hỗ trợ phối hợp yêu cầu dừng ở các API có dùng signal. Nó không tạo một giao dịch đảo ngược cho thay đổi đã xảy ra ở phía dịch vụ. [WHATWG DOM, Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities).

Đó là lý do demo không có nút “Hủy để chắc chắn chưa lưu”. Nút Đặt lại trong demo khởi tạo lại toàn bộ phòng thử ngoại tuyến; nó không phải mẫu giao diện hủy một thay đổi thật.

Nếu sản phẩm cần hoàn tác sau khi đã xác nhận, đó là một ý định nghiệp vụ mới. Nó cần hợp đồng, kiểm tra quyền và kết quả riêng. Việc gán lại một biến ở client không gửi một thao tác hoàn tác lên dịch vụ.

## 4. Chọn phạm vi sở hữu nhỏ và có thể giải thích

### 4.1. Một thao tác chưa giải quyết trên mỗi mục

Bài cho phép n1 và n2 chờ cùng lúc nhưng không nhận ý định thứ hai trên n1 khi ý định trước còn đang gửi, chưa rõ hoặc xung đột. Nhờ vậy:

- Snapshot before của n1 không bị một lượt mới trên n1 thay thế.
- Khi n1 bị từ chối, khôi phục n1 không làm mất kết quả của n2.
- Giao diện thể hiện rõ mục nào đang bị khóa và tại sao.

Giới hạn này là lựa chọn thiết kế, không phải hạn chế của Promise. Một sản phẩm cho phép nhiều sửa đổi chồng nhau trên cùng mục sẽ cần hàng đợi hoặc mô hình lớp dự đoán rồi tính lại. Không thể thêm tùy tiện nút bấm đồng thời mà vẫn dùng thuật toán khôi phục đơn giản của bài.

### 4.2. Không hoàn tác cả danh sách

Cách làm dễ sai là chụp toàn bộ mảng, đổi một hàng rồi khi thất bại gán lại cả mảng. Trong khoảng chờ, hàng khác có thể đã được xác nhận. Gán lại mảng cũ sẽ xóa kết quả mới của hàng đó.

Demo lưu snapshot theo id và chỉ thay đúng hàng sở hữu thao tác. Mỗi kết quả kiểm tra lại:

- Controller còn hoạt động hay đã dispose?
- pending.get(id) còn đúng object thao tác không?

Một số token tăng dần dùng để nhận diện lượt. Giá trị done giống nhau không phải bằng chứng về cùng lượt. So sánh object sở hữu trong Map là điều kiện thực thi chính; token giúp đọc nhật ký và giảng giải.

### 4.3. Khôi phục dữ liệu không đồng nghĩa dựng lại mọi DOM

Thay giá trị dữ liệu là một việc; xóa rồi dựng lại toàn bộ hàng đang có tiêu điểm là việc khác. Mã mẫu tạo sẵn ba hàng và cập nhật chữ, thuộc tính, trạng thái nút tại chỗ. Nó không chủ động chuyển focus sau mọi phản hồi.

Điều đó chưa chứng minh trải nghiệm bàn phím hay trình đọc màn hình đã tốt. Đặc biệt, thay đổi disabled của nút đang được dùng cần thử trong trình duyệt mục tiêu. Vùng role status giúp cung cấp thông báo không bắt buộc nhận focus; hiệu quả thực tế vẫn cần kiểm tra. [W3C WAI, Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

### Sơ đồ quyền công bố và khôi phục

Sơ đồ mô tả chính sách của controller trong phòng thử, không phải thuật toán giao dịch của HTTP. Mỗi nhánh kết quả đều kiểm tra lại quyền sở hữu; một lần đọc đối chiếu thành công chốt bản hiện tại chứ không chứng minh lịch sử tác động.

```mermaid
flowchart TD
    A["Ý định đổi một mục"] --> B{"Controller còn hoạt động và mục không khóa?"}
    B -->|Không| C["Không tạo thao tác mới"]
    B -->|Có| D["Chụp before và đăng ký op theo id"]
    D --> E["Hiển thị desired, pending, version nền"]
    E --> F["Chờ adapter phân loại phản hồi"]
    F --> G{"Còn sở hữu op?"}
    G -->|Không| H["Không công bố kết quả cũ"]
    G -->|Có| I{"Kết quả đã kiểm tra là gì?"}
    I -->|Accepted| J["Thay hàng bằng bản xác nhận, bỏ khóa"]
    I -->|RULE| K["Khôi phục before đúng id, bỏ khóa"]
    I -->|VERSION| L["Khôi phục before, nhãn conflict, giữ khóa"]
    I -->|Không đọc hoặc hiểu được| M["Giữ dấu tạm, nhãn unknown, giữ khóa"]
    L --> N["Người dùng chủ động đối chiếu"]
    M --> N
    N --> O["Chuyển syncing, chờ adapter đọc"]
    O --> P{"Còn sở hữu op?"}
    P -->|Không| H
    P -->|Có| Q{"Có hàng đối chiếu hợp lệ?"}
    Q -->|Có| R["Thay đúng id bằng bản đã đọc, bỏ khóa"]
    Q -->|Không| S["Trở về unknown hoặc conflict, giữ khóa"]
    S --> N
    J --> T["Hiển thị trạng thái đã phân loại"]
    K --> T
    R --> T
```

## 5. Hợp đồng của phòng thử bản nháp

Ba mục ban đầu:

| id | Tiêu đề | done | version |
| --- | --- | --- | --- |
| n1 | Đọc DOM | false | 1 |
| n2 | Ôn Fetch | false | 1 |
| n3 | Tập kiểm thử | true | 1 |

Các địa chỉ example.test chỉ là chuỗi nhãn trong Request do constructor tạo. Không mở chúng. Không thay adapter bằng hàm gửi thật để thử bài.

Request mô tả thay đổi dùng PATCH, Content-Type JSON, credentials omit, body gồm done và baseVersion. Ý nghĩa “đặt giá trị tuyệt đối, so phiên bản rồi áp dụng” do fixture định nghĩa; chỉ nhìn phương thức PATCH không đủ suy ra hợp đồng đó.

Fixture có sáu chế độ:

| Chế độ | Kho giả làm gì khi giao kết quả? | Điều client biết sau đó |
| --- | --- | --- |
| ok | Áp dụng, tăng version, trả hàng hợp lệ | Được xác nhận |
| rule | Không áp dụng, trả 422/RULE/applied false | Từ chối chắc chắn |
| conflict | Tạo một thay đổi bên ngoài rồi trả 409/VERSION/applied false | Lượt của mình không áp dụng; snapshot cần đối chiếu |
| lost-before | Không áp dụng, từ chối Promise | Chưa rõ tác động |
| lost-after | Áp dụng rồi từ chối Promise | Chưa rõ tác động |
| bad-after | Áp dụng rồi trả body JSON không đọc được | Chưa rõ tác động |

Khi áp dụng thành công n1, kho chuẩn hóa tiêu đề thành “Đọc DOM API”. Client nhận bản xác nhận thay vì ghép một trường done vào object cũ rồi bỏ qua dữ liệu được chuẩn hóa.

Bộ mô phỏng không có nhiều người dùng thật, cơ sở dữ liệu bền vững, giao dịch phân tán hay đồng hồ mạng. “Thay đổi bên ngoài” chỉ là một nhánh xác định giúp kiểm tra chính sách xung đột. Mỗi mục nhận tối đa một thao tác chưa giải quyết, hàng giao tối đa ba mục, dữ liệu chỉ ba hàng. Không có vòng lặp tự thử lại.

## 6. Ví dụ hoàn chỉnh: đổi ngay, xác nhận sau, khôi phục có điều kiện

**Hành trình nghiệm thu đầu-cuối:** từ bản mới, chọn n1 ở chế độ `lost-after`: ngay sau bấm đổi, client phải hiển thị true/pending/version 1 trong khi kho còn false/version 1. Sau Giao kết quả đầu, kho đã true/version 2 nhưng client chỉ biết true/unknown/version 1 và vẫn khóa; đọc đối chiếu thất bại không mở khóa. Chuyển lần đọc sang thành công rồi Đối chiếu n1: client nhận true/confirmed/version 2, tiêu đề “Đọc DOM API” và mở khóa. Với `lost-before`, phần trước lần đọc thành công giống nhau nhưng bản đối chiếu là false/version 1.

**Năm quyết định thiết kế cần kiểm chứng:** snapshot riêng theo id tránh hoàn tác hàng khác; object op giữ quyền công bố; adapter xác nhận HTTP lẫn envelope; phản hồi hợp lệ thay toàn bộ dữ liệu hàng để nhận chuẩn hóa; nhánh unknown khóa ghi nhưng cho phép đọc đối chiếu. Các mục 6.1–6.5 dưới mã phân tích từng lựa chọn và giới hạn.

Lưu toàn bộ khối sau thành một tệp HTML của riêng bạn. Mở bằng trình duyệt có Request, Response, Map, async/await. Trang không cần thư viện, máy chủ hoặc kết nối Internet. Các Promise của thao tác ghi chỉ hoàn tất khi bạn bấm giao một kết quả trong phòng thử; nhờ đó việc đổi thứ tự không phụ thuộc may rủi của timer.

Nhánh đối chiếu là một lần đọc mô phỏng, không phải gửi lại thay đổi. Chọn đối chiếu thất bại để quan sát mục vẫn còn khóa và vẫn giữ nhãn chưa giải quyết.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'">
<title>Phòng thử cập nhật lạc quan</title>
<style>
  body { font: 1rem/1.55 system-ui,sans-serif; max-width: 64rem;
    margin: 2rem auto; padding: 0 1rem; color: #182230; }
  button,select { font: inherit; margin: .25rem; }
  button:focus-visible,select:focus-visible { outline: 3px solid #155eef;
    outline-offset: 3px; }
  li { border: 1px solid #b8c1cc; border-radius: .5rem;
    padding: .8rem; margin: .7rem 0; }
  .note { display: block; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere;
    background: #f2f4f7; padding: .75rem; }
  #notice { min-height: 3em; }
</style>
</head>
<body>
<h1>Cập nhật lạc quan trong bộ nhớ</h1>
<p>Không có yêu cầu mạng. Dấu hoàn thành đang chờ hoặc chưa rõ
không được coi là đã lưu. Ba hàng là dữ liệu giả.</p>

<label for="mode">Kết quả mô phỏng cho lượt đổi kế tiếp</label>
<select id="mode">
  <option value="ok">Chấp nhận</option>
  <option value="rule">Từ chối theo quy tắc</option>
  <option value="conflict">Xung đột phiên bản</option>
  <option value="lost-before">Mất phản hồi, chưa áp dụng</option>
  <option value="lost-after">Mất phản hồi, đã áp dụng</option>
  <option value="bad-after">Đã áp dụng, body không đọc được</option>
</select>

<label for="read-mode">Kết quả khi bấm Đối chiếu</label>
<select id="read-mode">
  <option value="ok">Đọc được bản trong kho</option>
  <option value="fail">Không đọc được bản trong kho</option>
</select>

<p id="notice" role="status" aria-atomic="true">Chưa có thao tác.</p>
<ul id="drafts">
  <li>
    <strong id="title-n1">Đọc DOM</strong>
    <span id="value-n1"></span>
    <span class="note" id="note-n1"></span>
    <button id="toggle-n1" type="button" aria-pressed="false">Hoàn thành n1</button>
    <button id="read-n1" type="button">Đối chiếu n1</button>
  </li>
  <li>
    <strong id="title-n2">Ôn Fetch</strong>
    <span id="value-n2"></span>
    <span class="note" id="note-n2"></span>
    <button id="toggle-n2" type="button" aria-pressed="false">Hoàn thành n2</button>
    <button id="read-n2" type="button">Đối chiếu n2</button>
  </li>
  <li>
    <strong id="title-n3">Tập kiểm thử</strong>
    <span id="value-n3"></span>
    <span class="note" id="note-n3"></span>
    <button id="toggle-n3" type="button" aria-pressed="true">Hoàn thành n3</button>
    <button id="read-n3" type="button">Đối chiếu n3</button>
  </li>
</ul>

<h2>Bàn điều khiển fixture, không phải dữ liệu client đã xác nhận</h2>
<p>Các nút giao dùng chỉ số trong hàng chờ, bắt đầu từ 0.
Giao thứ hai giúp kiểm tra hai mục hoàn tất trái thứ tự.</p>
<button id="deliver-first" type="button">Giao kết quả đầu</button>
<button id="deliver-second" type="button">Giao kết quả thứ hai</button>
<button id="reset" type="button">Đặt lại toàn bộ phòng thử</button>
<pre id="lab"></pre>
<button id="check" type="button">Chạy tự kiểm logic riêng</button>
<pre id="checks"></pre>

<script>
"use strict";

const IDS = Object.freeze(["n1", "n2", "n3"]);
const MODES = Object.freeze([
  "ok", "rule", "conflict", "lost-before", "lost-after", "bad-after"
]);
const BASE = "https://drafts.example.test/drafts/";

function initialRows() {
  return [
    { id: "n1", title: "Đọc DOM", done: false, version: 1 },
    { id: "n2", title: "Ôn Fetch", done: false, version: 1 },
    { id: "n3", title: "Tập kiểm thử", done: true, version: 1 }
  ];
}
function copyRow(row) {
  return { id: row.id, title: row.title,
    done: row.done, version: row.version };
}
function validRow(row, id) {
  return row !== null && typeof row === "object" &&
    !Array.isArray(row) && row.id === id && IDS.includes(id) &&
    typeof row.title === "string" && row.title.length > 0 &&
    row.title.length <= 60 && typeof row.done === "boolean" &&
    Number.isSafeInteger(row.version) && row.version >= 1;
}
function jsonResponse(value, status = 200) {
  return new Response(JSON.stringify(value), {
    status, headers: { "Content-Type": "application/json" }
  });
}
function requestFor(id, init) {
  if (!IDS.includes(id)) throw new TypeError("ID ngoài fixture");
  return new Request(BASE + id, { credentials: "omit", ...init });
}

/* Kho giả chỉ được adapter và bàn điều khiển phòng thử sử dụng. */
function makeFixture() {
  const rows = new Map(initialRows().map(row => [row.id, row]));
  const queue = [];
  let closed = false;

  function idFrom(request, method) {
    const id = IDS.find(key => request.url === BASE + key);
    if (!id || request.method !== method ||
        request.credentials !== "omit") {
      throw new TypeError("Request ngoài hợp đồng fixture");
    }
    return id;
  }
  function schedule(request, mode) {
    if (closed || !MODES.includes(mode) || queue.length >= IDS.length) {
      return Promise.reject(new TypeError("Fixture không nhận lượt"));
    }
    return new Promise((resolve, reject) => {
      queue.push({ request, mode, resolve, reject });
    });
  }
  async function deliver(index = 0) {
    if (!Number.isInteger(index) || index < 0 || index >= queue.length) {
      return false;
    }
    const task = queue.splice(index, 1)[0];
    try {
      if (closed) throw new TypeError("Fixture đã đóng");
      const id = idFrom(task.request, "PATCH");
      if (task.request.headers.get("Content-Type") !== "application/json") {
        throw new TypeError("Sai loại nội dung của fixture");
      }
      const input = await task.request.json();
      if (input === null || typeof input !== "object" ||
          Array.isArray(input) ||
          Object.keys(input).sort().join(",") !== "baseVersion,done" ||
          typeof input.done !== "boolean" ||
          !Number.isSafeInteger(input.baseVersion) ||
          input.baseVersion < 1) {
        throw new TypeError("Sai payload của fixture");
      }
      if (closed) throw new TypeError("Fixture đã đóng");
      let current = rows.get(id);
      if (task.mode === "conflict") {
        current = { ...current, done: !current.done,
          version: current.version + 1 };
        rows.set(id, current);
      }
      if (task.mode === "rule") {
        task.resolve(jsonResponse({ id, applied: false, code: "RULE" }, 422));
        return true;
      }
      if (current.version !== input.baseVersion) {
        task.resolve(jsonResponse({
          id, applied: false, code: "VERSION"
        }, 409));
        return true;
      }
      if (task.mode === "lost-before") {
        throw new TypeError("Không giao được phản hồi giả");
      }
      const next = {
        ...current,
        title: id === "n1" ? "Đọc DOM API" : current.title,
        done: input.done,
        version: current.version + 1
      };
      rows.set(id, next);
      if (task.mode === "lost-after") {
        throw new TypeError("Không giao được phản hồi giả");
      }
      if (task.mode === "bad-after") {
        task.resolve(new Response("{", {
          status: 200, headers: { "Content-Type": "application/json" }
        }));
        return true;
      }
      task.resolve(jsonResponse(next));
      return true;
    } catch (error) {
      task.reject(error);
      return true;
    }
  }
  function lookup(request, mode) {
    try {
      if (closed || !["ok", "fail"].includes(mode)) {
        throw new TypeError("Không nhận lần đọc");
      }
      const id = idFrom(request, "GET");
      if (mode === "fail") throw new TypeError("Không đọc được kho giả");
      return Promise.resolve(jsonResponse(copyRow(rows.get(id))));
    } catch (error) {
      return Promise.reject(error);
    }
  }
  function close() {
    closed = true;
    for (const task of queue.splice(0)) {
      task.reject(new TypeError("Phòng thử đã đặt lại"));
    }
  }
  return {
    schedule, deliver, lookup, close,
    pending: () => queue.map(task => ({
      id: IDS.find(id => task.request.url === BASE + id),
      mode: task.mode
    })),
    peek: () => [...rows.values()].map(copyRow)
  };
}

/* Adapter dựng/đọc đối tượng HTTP; tuyệt đối không gọi transport mạng. */
function makeAPI(fixture) {
  async function decodeChange(promise, id, desired, baseVersion) {
    const response = await promise;
    if (response.headers.get("Content-Type") !== "application/json") {
      throw new TypeError("Không đọc được hợp đồng phản hồi");
    }
    const body = await response.json();
    if (response.status === 200 && validRow(body, id) &&
        body.done === desired && body.version > baseVersion) {
      return { kind: "accepted", row: copyRow(body) };
    }
    if (body !== null && typeof body === "object" &&
        !Array.isArray(body) && body.id === id && body.applied === false &&
        ((response.status === 422 && body.code === "RULE") ||
         (response.status === 409 && body.code === "VERSION"))) {
      return { kind: "rejected", code: body.code };
    }
    throw new TypeError("Kết quả ngoài hợp đồng thay đổi");
  }
  return {
    change({ id, desired, baseVersion, mode }) {
      const request = requestFor(id, {
        method: "PATCH",
        headers: { "Content-Type": "application/json",
          "Accept": "application/json" },
        body: JSON.stringify({ done: desired, baseVersion })
      });
      return decodeChange(
        fixture.schedule(request, mode), id, desired, baseVersion
      );
    },
    async read(id, mode) {
      const response = await fixture.lookup(requestFor(id, {
        method: "GET", headers: { "Accept": "application/json" }
      }), mode);
      if (response.status !== 200 ||
          response.headers.get("Content-Type") !== "application/json") {
        throw new TypeError("Không có bản đối chiếu hợp lệ");
      }
      const row = await response.json();
      if (!validRow(row, id)) throw new TypeError("Sai bản đối chiếu");
      return copyRow(row);
    }
  };
}

function makeController({ initial, api, view }) {
  if (!Array.isArray(initial) || initial.length !== IDS.length ||
      new Set(initial.map(row => row.id)).size !== IDS.length ||
      initial.some(row => !validRow(row, row.id))) {
    throw new TypeError("Sai dữ liệu khởi tạo");
  }
  const rows = new Map(initial.map(row => [
    row.id, { ...copyRow(row), phase: "confirmed", note: "Bản khởi tạo" }
  ]));
  const pending = new Map();
  let sequence = 0;
  let disposed = false;
  let notice = "Chưa có thao tác.";
  function snapshot() {
    return {
      rows: IDS.map(id => ({ ...rows.get(id) })),
      notice, disposed
    };
  }
  function emit() {
    if (!disposed) view(snapshot());
  }
  function owns(id, op) {
    return !disposed && pending.get(id) === op;
  }
  async function toggle(id, mode) {
    if (disposed || !IDS.includes(id) || !MODES.includes(mode) ||
        pending.has(id)) return false;
    const before = copyRow(rows.get(id));
    const op = {
      token: ++sequence, before, desired: !before.done, phase: "sending"
    };
    pending.set(id, op);
    rows.set(id, {
      ...before, done: op.desired, phase: "pending",
      note: "Đang chờ xác nhận; phiên bản nền " + before.version
    });
    notice = id + ": đã hiển thị tạm, chưa xác nhận.";
    emit();

    let result;
    try {
      result = await api.change({
        id, desired: op.desired, baseVersion: before.version, mode
      });
    } catch (_) {
      if (!owns(id, op)) return false;
      op.phase = "unknown";
      rows.set(id, {
        ...rows.get(id), phase: "unknown",
        note: "Chưa rõ đã áp dụng hay chưa. Cần đối chiếu."
      });
      notice = id + ": không đủ bằng chứng; không tự gửi lại.";
      emit();
      return true;
    }
    if (!owns(id, op)) return false;
    if (result.kind === "accepted") {
      rows.set(id, {
        ...copyRow(result.row), phase: "confirmed",
        note: "Đã xác nhận từ phản hồi hợp lệ."
      });
      pending.delete(id);
      notice = id + ": đã xác nhận.";
    } else if (result.code === "RULE") {
      rows.set(id, {
        ...before, phase: "rejected",
        note: "Bị từ chối; đã khôi phục bản trước thao tác."
      });
      pending.delete(id);
      notice = id + ": không áp dụng, đã khôi phục đúng mục.";
    } else {
      op.phase = "conflict";
      rows.set(id, {
        ...before, phase: "conflict",
        note: "Lượt này không áp dụng. Bản cũ có thể lỗi thời; cần đối chiếu."
      });
      notice = id + ": xung đột, không coi snapshot là bản mới nhất.";
    }
    emit();
    return true;
  }
  async function reconcile(id, mode) {
    const op = pending.get(id);
    if (disposed || !op ||
        !["unknown", "conflict"].includes(op.phase) ||
        !["ok", "fail"].includes(mode)) return false;
    const resumePhase = op.phase;
    op.phase = "reading";
    rows.set(id, {
      ...rows.get(id), phase: "syncing",
      note: "Đang đọc đối chiếu; chưa gửi lại thay đổi."
    });
    notice = id + ": đang đối chiếu.";
    emit();
    let row;
    try {
      row = await api.read(id, mode);
    } catch (_) {
      if (!owns(id, op)) return false;
      op.phase = resumePhase;
      rows.set(id, {
        ...rows.get(id), phase: resumePhase,
        note: "Đối chiếu chưa được. Giữ khóa và nhãn chưa giải quyết."
      });
      notice = id + ": chưa giải quyết; có thể chủ động đối chiếu lại.";
      emit();
      return true;
    }
    if (!owns(id, op)) return false;
    rows.set(id, {
      ...copyRow(row), phase: "confirmed",
      note: "Đã đối chiếu bản hiện tại; không suy nguồn gốc thay đổi."
    });
    pending.delete(id);
    notice = id + ": đã có bản hiện tại từ lần đọc.";
    emit();
    return true;
  }
  function dispose() {
    disposed = true;
    pending.clear();
  }
  emit();
  return { toggle, reconcile, snapshot, dispose };
}

/* Bộ tự kiểm dùng fixture mới, không tác động danh sách đang thao tác. */
async function runChecks() {
  let count = 0;
  const assert = (condition, label) => {
    if (!condition) throw new Error("Không đạt: " + label);
    count++;
  };
  const setup = () => {
    const fixture = makeFixture();
    const events = [];
    const controller = makeController({
      initial: initialRows(), api: makeAPI(fixture),
      view: state => events.push(state)
    });
    return { fixture, controller, events };
  };
  const rowOf = (controller, id) =>
    controller.snapshot().rows.find(row => row.id === id);

  {
    const { fixture: f, controller: c } = setup();
    const old = c.snapshot();
    const p = c.toggle("n1", "ok");
    assert(rowOf(c, "n1").done === true, "đổi ngay");
    assert(rowOf(c, "n1").version === 1, "chưa tăng version");
    assert(rowOf(c, "n1").phase === "pending", "nhãn đang chờ");
    assert(f.peek()[0].done === false, "kho chưa thay đổi");
    await f.deliver();
    await p;
    const row = rowOf(c, "n1");
    assert(row.phase === "confirmed", "xác nhận thành công");
    assert(row.version === 2 && row.title === "Đọc DOM API", "nhận bản chuẩn");
    assert(old.rows[0].done === false, "snapshot cũ không đổi");
  }
  {
    const { fixture: f, controller: c } = setup();
    const p = c.toggle("n1", "rule");
    assert(await c.toggle("n1", "ok") === false, "khóa cùng mục");
    assert(f.pending().length === 1, "không gửi trùng");
    await f.deliver();
    await p;
    assert(rowOf(c, "n1").done === false, "khôi phục RULE");
    assert(rowOf(c, "n1").phase === "rejected", "nhãn từ chối");
    assert(f.peek()[0].version === 1, "RULE không áp dụng");
    const next = c.toggle("n1", "ok");
    assert(f.pending().length === 1, "RULE mở lại mục");
    await f.deliver();
    await next;
  }
  {
    const { fixture: f, controller: c } = setup();
    const p = c.toggle("n1", "conflict");
    await f.deliver();
    await p;
    assert(rowOf(c, "n1").done === false, "conflict khôi phục snapshot");
    assert(rowOf(c, "n1").phase === "conflict", "conflict không báo mới nhất");
    assert(f.peek()[0].done === true && f.peek()[0].version === 2,
      "thay đổi ngoài fixture");
    assert(await c.toggle("n1", "ok") === false, "giữ khóa conflict");
    await c.reconcile("n1", "ok");
    assert(rowOf(c, "n1").done === true, "nhận bản khi đối chiếu");
    assert(rowOf(c, "n1").version === 2, "nhận version đối chiếu");
  }
  for (const mode of ["lost-before", "lost-after", "bad-after"]) {
    const { fixture: f, controller: c } = setup();
    const p = c.toggle("n1", mode);
    await f.deliver();
    await p;
    assert(rowOf(c, "n1").phase === "unknown", mode + " chưa rõ");
    assert(rowOf(c, "n1").done === true, mode + " không rollback mù");
    assert(await c.toggle("n1", "ok") === false, mode + " khóa ghi");
    await c.reconcile("n1", "fail");
    assert(rowOf(c, "n1").phase === "unknown", mode + " đọc lỗi vẫn chưa rõ");
    assert(rowOf(c, "n1").done === true, mode + " đọc lỗi giữ dấu tạm");
    await c.reconcile("n1", "ok");
    assert(rowOf(c, "n1").phase === "confirmed", mode + " đọc được");
    assert(rowOf(c, "n1").done === (mode !== "lost-before"),
      mode + " dùng dữ liệu đọc được");
  }
  {
    const { fixture: f, controller: c } = setup();
    const a = c.toggle("n1", "rule");
    const b = c.toggle("n2", "ok");
    assert(f.pending().length === 2, "hai mục độc lập");
    await f.deliver(1);
    await b;
    assert(rowOf(c, "n2").done === true, "n2 xác nhận trước");
    await f.deliver(0);
    await a;
    assert(rowOf(c, "n1").done === false, "n1 khôi phục");
    assert(rowOf(c, "n2").done === true &&
      rowOf(c, "n2").version === 2, "không khôi phục cả danh sách");
  }
  {
    const { fixture: f, controller: c, events } = setup();
    const p = c.toggle("n1", "ok");
    const before = events.length;
    c.dispose();
    await f.deliver();
    await p;
    assert(events.length === before, "dispose chặn công bố");
    assert(f.peek()[0].done === true, "dispose không hoàn tác kho");
    assert(await c.toggle("n2", "ok") === false, "dispose chặn ý định mới");
    assert(await c.reconcile("n1", "ok") === false, "dispose chặn đọc mới");
  }
  {
    const { fixture: f, controller: c } = setup();
    assert(await c.toggle("n9", "ok") === false, "chặn ID lạ");
    assert(await c.toggle("n1", "other") === false, "chặn mode lạ");
    assert(await c.reconcile("n1", "ok") === false, "không đọc vô cớ");
    assert(await f.deliver(4) === false, "không giao chỉ số lạ");
    const request = requestFor("n1", {
      method: "PATCH", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ done: true, baseVersion: 1 })
    });
    assert(request.credentials === "omit", "không dùng credential");
    const body = await request.json();
    assert(body.done === true && body.baseVersion === 1, "payload JSON");
  }
  return { passed: count, networkCallsInDemo: 0 };
}

/* DOM_BINDING_START */
const elements = {
  mode: document.getElementById("mode"),
  readMode: document.getElementById("read-mode"),
  notice: document.getElementById("notice"),
  lab: document.getElementById("lab"),
  checks: document.getElementById("checks"),
  check: document.getElementById("check")
};
let fixture;
let controller;
const rowElements = new Map(IDS.map(id => [id, {
  title: document.getElementById("title-" + id),
  value: document.getElementById("value-" + id),
  note: document.getElementById("note-" + id),
  toggle: document.getElementById("toggle-" + id),
  read: document.getElementById("read-" + id)
}]));
const labels = {
  confirmed: "đã xác nhận", pending: "đang chờ",
  rejected: "bị từ chối", conflict: "xung đột",
  unknown: "chưa rõ kết quả", syncing: "đang đối chiếu"
};
function renderLab() {
  elements.lab.textContent = JSON.stringify({
    hangGiaoKetQua: fixture.pending(),
    khoGiaChoNguoiHocQuanSat: fixture.peek()
  }, null, 2);
}
function renderClient(state) {
  let waiting = 0;
  let unresolved = 0;
  for (const row of state.rows) {
    const nodes = rowElements.get(row.id);
    const locked = ["pending", "unknown", "conflict", "syncing"]
      .includes(row.phase);
    nodes.title.textContent = row.title;
    nodes.value.textContent = " | " + (row.done ? "Hoàn thành" : "Chưa xong") +
      " | version nền/đã đọc " + row.version;
    nodes.note.textContent = labels[row.phase] + ". " + row.note;
    nodes.toggle.textContent = "Hoàn thành " + row.id;
    nodes.toggle.setAttribute("aria-pressed", String(row.done));
    nodes.toggle.disabled = locked;
    nodes.read.disabled = !["unknown", "conflict"].includes(row.phase);
    if (row.phase === "pending" || row.phase === "syncing") waiting++;
    if (row.phase === "unknown" || row.phase === "conflict") unresolved++;
  }
  elements.notice.textContent = waiting + " mục đang chờ; " + unresolved +
    " mục chưa giải quyết. " + state.notice;
}
function reportUnexpected() {
  elements.notice.textContent =
    "Có lỗi tổ chức giao diện của phòng thử. Chưa kết luận lại tác động.";
}
function reset() {
  if (controller) controller.dispose();
  if (fixture) fixture.close();
  fixture = makeFixture();
  controller = makeController({
    initial: initialRows(), api: makeAPI(fixture), view: renderClient
  });
  renderLab();
}
for (const id of IDS) {
  const nodes = rowElements.get(id);
  nodes.toggle.addEventListener("click", async () => {
    const current = controller;
    const promise = current.toggle(id, elements.mode.value);
    renderLab();
    try { await promise; } catch (_) { reportUnexpected(); }
    renderLab();
  });
  nodes.read.addEventListener("click", async () => {
    const current = controller;
    try { await current.reconcile(id, elements.readMode.value); }
    catch (_) { reportUnexpected(); }
    renderLab();
  });
}
for (const [buttonId, index] of [
  ["deliver-first", 0], ["deliver-second", 1]
]) {
  document.getElementById(buttonId).addEventListener("click", async () => {
    const currentFixture = fixture;
    await currentFixture.deliver(index);
    renderLab();
  });
}
document.getElementById("reset").addEventListener("click", reset);
elements.check.addEventListener("click", async () => {
  elements.check.disabled = true;
  elements.checks.textContent = "Đang tự kiểm logic với fixture riêng.";
  try {
    elements.checks.textContent = JSON.stringify(await runChecks(), null, 2);
  } catch (_) {
    elements.checks.textContent = "Tự kiểm không đạt; chưa kết luận phần chưa thử.";
  } finally {
    elements.check.disabled = false;
  }
});
reset();
</script>
</body>
</html>
```

### 6.1. Vì sao đọc JSON trước khi phân loại kết quả của thay đổi?

Adapter cần kiểm tra cả HTTP lẫn envelope cam kết. Nếu chỉ thấy 422 rồi khôi phục, một phản hồi sai id hoặc body không đọc được vẫn bị coi như bằng chứng. Trong fixture, các phản hồi nhỏ đều là JSON theo hợp đồng nên adapter đọc một lần rồi phân nhánh.

Đây không phải bộ đọc HTTP tổng quát: nó không hỗ trợ mọi media type, không giới hạn byte mạng, không đọc định dạng lỗi tùy ý và không xử lý 204. Loại nội dung được so chính xác vì fixture chỉ tạo đúng chuỗi application/json. Với dịch vụ thật, parser loại nội dung và chính sách status phải theo hợp đồng thực, không chép điều kiện này sang một API khác rồi mặc định đúng.

Nếu adapter không thể trả một trong hai kết quả đã kiểm tra, controller chọn chưa rõ. Nó không lấy message ngoại lệ để quyết định đã lưu hay chưa.

### 6.2. Vì sao xử lý lỗi render nằm ngoài ranh giới transport?

Nhánh try quanh api.change chỉ bao lấy điều có thể thất bại khi nhận và đọc kết quả. Việc emit sau phân loại diễn ra ngoài nhánh đó. Nếu renderer hỏng, không được đổi kết quả đã xác nhận thành “lỗi mạng” rồi khôi phục dữ liệu.

Hàm reportUnexpected chỉ thông báo lỗi tổ chức giao diện; nó không giả lập lại kết quả nghiệp vụ. Sản phẩm thật cần một chiến lược phục hồi giao diện riêng và ghi chẩn đoán phù hợp, không đưa stack trace hoặc body thô ra màn hình.

### 6.3. Vì sao bản phản hồi được thay toàn bộ?

Khi n1 thành công, kho trả tiêu đề đã chuẩn hóa và version 2. Controller thay dữ liệu hàng bằng copyRow(result.row), rồi thêm trạng thái trình bày. Nó không chỉ đặt phase confirmed lên object dự đoán cũ.

Như vậy, client không đánh mất dữ liệu được xác nhận và không lẫn trường trình bày vào payload. Các nhãn phase/note không được gửi tới kho giả.

### 6.4. Vì sao đọc đối chiếu không trả lời mọi câu hỏi lịch sử?

Sau lost-after, đọc được done true chỉ xác nhận trạng thái tại lần đọc trong mô hình. Với một dịch vụ nhiều người dùng thật, trạng thái đó có thể còn chịu ảnh hưởng của thao tác khác. Một lần GET không tự chứng minh tác giả, thời điểm hoặc chính xác ý định nào tạo ra giá trị.

Thông báo của demo cố ý nói “đã đối chiếu bản hiện tại”, không nói “đã chứng minh chính lần ghi trước thành công”. Khi cần theo dõi riêng trạng thái một thao tác, API có thể phải cung cấp căn cước và điểm đọc trạng thái nghiệp vụ phù hợp. Bài không triển khai cơ chế ấy.

### 6.5. Vì sao không thử lại thay đổi sau mọi catch?

Một lỗi giao phản hồi không cho biết đã áp dụng hay chưa. Gửi lại có thể tạo hiệu ứng ngoài dự kiến trong hợp đồng khác. Demo chỉ cho đối chiếu dữ liệu, rồi để người dùng tạo ý định mới sau khi có bản hiện tại.

Ngay cả khi muốn đặt một trường boolean, kiểm tra phiên bản vẫn ảnh hưởng kết quả của lần gửi lại. “Đặt cùng giá trị” không có nghĩa là mọi thứ, kể cả version, thông báo và tác động phụ, hoàn toàn giống nhau. Cần đọc hợp đồng nghiệp vụ chứ không chỉ tên phương thức HTTP.

## 7. Các hành trình cần chạy độc lập

Mỗi hành trình bắt đầu bằng Đặt lại toàn bộ phòng thử. Không cộng dồn trạng thái giữa các hàng của bảng.

| Hành trình | Thao tác | Kết quả client cần thấy |
| --- | --- | --- |
| Xác nhận chuẩn hóa | Chọn Chấp nhận, đổi n1, giao đầu | Dấu đổi ngay; sau giao có title Đọc DOM API, done true, version 2 |
| Từ chối chắc chắn | Chọn Từ chối, đổi n1, giao đầu | Trở về done false/version 1, ghi bị từ chối, nút đổi mở lại |
| Xung đột | Chọn Xung đột, đổi n1, giao đầu | Trở về snapshot false/version 1 nhưng khóa; đối chiếu được thì true/version 2 |
| Mất trước áp dụng | Chọn Mất phản hồi chưa áp dụng, đổi n1, giao đầu | Dấu tạm true/chưa rõ; sau đối chiếu thành công trở về false/version 1 |
| Mất sau áp dụng | Chọn Mất phản hồi đã áp dụng, đổi n1, giao đầu | Dấu tạm true/chưa rõ; sau đối chiếu là true/version 2 |
| Body không đọc được | Chọn body không đọc được, đổi n1, giao đầu | Không khôi phục mù; đối chiếu nhận true/version 2 |
| Đọc đối chiếu thất bại | Tạo một ca chưa rõ, chọn đọc thất bại rồi đối chiếu | Vẫn khóa, vẫn chưa rõ; không tạo thêm lượt ghi |
| Hai mục hoàn tất ngược | n1 chế độ từ chối, n2 chấp nhận, giao thứ hai rồi đầu | n2 giữ true/version 2 sau khi n1 khôi phục false |
| Trùng cùng mục | Bắt đầu n1, thử kích hoạt lại trước giao | Chỉ một phần tử n1 trong hàng chờ, không có snapshot thứ hai |

Bảng kho giả là công cụ giảng giải. Khi quan sát lost-before và lost-after, bạn biết fixture đã làm gì nhưng client chỉ biết đường phản hồi của nó. Đừng sửa controller để gọi peek cho nhanh; làm vậy xóa chính ranh giới bài đang muốn kiểm tra.

### Thử lại việc đọc, không lén thử lại việc ghi

Với một ca unknown:

1. Chọn đọc đối chiếu thất bại.
2. Bấm Đối chiếu n1.
3. Xác nhận nút đổi vẫn bị khóa, không có phần tử PATCH mới.
4. Chuyển đọc đối chiếu sang thành công.
5. Bấm Đối chiếu n1 lần nữa.

Sau bước cuối, controller nhận bản được đọc và mở lại thao tác. Đây là hai lần đọc có chủ ý, không phải một vòng retry nền. Nếu nguồn thật có chi phí hoặc giới hạn, chính sách đọc lại cũng cần ngân sách riêng.

## 8. Kiểm thử bất biến, không chỉ ảnh chụp thành công

Nút tự kiểm chạy runChecks với các instance fixture riêng. Nó không thao tác controller mà người dùng đang xem. Một assertion đạt chỉ xác nhận điều kiện cụ thể trong môi trường thực thi đó.

Các bất biến đáng kiểm tra:

1. Trước khi giao kết quả, UI đã đổi nhưng kho chưa đổi.
2. Version không được tăng chỉ vì dự đoán.
3. Một mục không có hai thao tác chưa giải quyết.
4. Khôi phục n1 không thay n2.
5. RULE mở lại mục; VERSION yêu cầu đối chiếu.
6. lost-before và lost-after cùng là unknown từ phía client.
7. Đọc đối chiếu thất bại không biến unknown thành rejected.
8. Bản phản hồi chuẩn hóa được dùng thay bản dự đoán.
9. Controller đã dispose không công bố kết quả, dù kho giả vẫn có thể áp dụng.
10. Dữ liệu của snapshot trả ra không bị lần cập nhật sau sửa ngược.

### Tách ba lớp bằng chứng

| Lớp kiểm tra | Có thể khẳng định | Không được suy ra |
| --- | --- | --- |
| Kiểm tra cú pháp JS/HTML script | Đoạn JavaScript có thể phân tích cú pháp trong engine đã dùng | Giao diện đã chạy đúng trên mọi trình duyệt |
| Request/Response và controller với fixture | Hợp đồng nhỏ, đường phân loại, quyền công bố và rollback theo id | HTTP thật, phía dịch vụ thật hoặc giao dịch cơ sở dữ liệu |
| DOM giả và sự kiện do harness gọi | Logic gán chữ/disabled và nối callback theo giả định harness | Focus thật, keyboard, layout hoặc thông báo của trình đọc màn hình |

Để báo đã thử trình duyệt, cần mở trang, thực hiện hành trình, ghi trình duyệt/phiên bản và kết quả thực tế. Để báo khả năng tiếp cận, cần thao tác bàn phím và công nghệ hỗ trợ phù hợp. Bài không tự coi cấu trúc role status là chứng chỉ đạt WCAG.

Bộ tự kiểm không mô phỏng đầy đủ Fetch, parser HTML, luồng sự kiện trình duyệt, mất mạng thật hay nhiều tiến trình. Trong fixture, giao kết quả được điều khiển bằng thao tác thủ công; không có cam kết về thời lượng.

### Một ca kiểm soát quyền công bố khi bỏ trang

Ca dispose trong runChecks tạo một lượt n1, dispose controller, rồi mới giao kết quả. Kho giả vẫn áp dụng nhưng số lần gọi view không tăng. Nó chứng minh rằng “không cập nhật giao diện cũ” khác với “đã ngăn tác động”.

Không xóa assertion về kho trong ca này. Nếu chỉ kiểm rằng view không đổi, người đọc có thể hiểu nhầm dispose là rollback ở phía dịch vụ.

## Lỗi thường gặp và cách sửa

### Khôi phục trong mọi catch

Biểu hiện: n1 trở lại chưa xong ngay khi mất phản hồi, nhưng sau đọc lại lại thành hoàn thành.

Nguyên nhân: ngoại lệ quan sát bị coi là bằng chứng chưa áp dụng. Với lost-after, điều ấy sai ngay trong fixture.

Hướng sửa: chỉ rollback khi adapter trả nhánh từ chối đã kiểm tra theo hợp đồng; còn lại đánh dấu unknown và đối chiếu.

### Gán lại cả mảng snapshot

Biểu hiện: n2 vừa được xác nhận thì mất dấu khi n1 thất bại.

Nguyên nhân: snapshot toàn danh sách bị dùng để hoàn tác một thay đổi cục bộ.

Hướng sửa: lưu before theo mục; kiểm tra quyền sở hữu rồi thay đúng id. Nếu nghiệp vụ là sửa cả tập như một giao dịch, phải thiết kế hợp đồng khác thay vì vay rollback theo hàng.

### Chỉ dùng tên mục hoặc giá trị done để nhận diện lượt

Biểu hiện: một kết quả cũ được chấp nhận vì nó có cùng id và done với ý định mới.

Nguyên nhân: dữ liệu trùng không đồng nghĩa cùng thao tác.

Hướng sửa: căn cước thao tác riêng; kiểm tra object sở hữu/token trước mọi nhánh thành công, từ chối, unknown và đọc đối chiếu. Trong bài, còn có khóa cùng mục để không tạo nhiều lớp dự đoán.

### Dùng dữ liệu phản hồi mà không kiểm tra

Biểu hiện: phản hồi status 200 nhưng id khác hoặc thiếu version vẫn làm mục chuyển sang đã lưu.

Nguyên nhân: status thành công bị dùng thay schema và tương quan thao tác.

Hướng sửa: kiểm tra id, done mong muốn, version mới và các trường cần dùng trước khi trả accepted. Hợp đồng thật có thể cần điều kiện khác; việc tăng version không phải bảo đảm phổ quát cho mọi API.

### Tự mở khóa sau một timeout

Biểu hiện: sau một khoảng chờ, người dùng lại đổi cùng mục dù kết quả trước chưa rõ.

Nguyên nhân: giới hạn thời gian chờ bị coi như kết thúc ý định nghiệp vụ.

Hướng sửa: tách vòng đời việc chờ khỏi tình trạng đã giải quyết. Có thể hết chờ mà vẫn unknown. Bài không dùng timer chính vì muốn người học thấy ranh giới bằng thao tác rõ ràng trước.

### Gọi snapshot cũ là bản mới nhất sau conflict

Biểu hiện: báo “đã khôi phục thành công” rồi cho người dùng tiếp tục với version cũ.

Nguyên nhân: biết thao tác của mình không áp dụng bị nhầm thành biết dữ liệu hiện tại là gì.

Hướng sửa: đánh dấu snapshot có thể lỗi thời và đọc đối chiếu. Xung đột không yêu cầu tự động ghi đè trạng thái bên kia.

### Coi bảng kho giả là API phụ của client

Biểu hiện: controller gọi peek để xác định lost-after đã lưu.

Nguyên nhân: dùng khả năng quan sát của harness làm khả năng quan sát của ứng dụng.

Hướng sửa: giữ peek ở bàn điều khiển và assertion; client chỉ đi qua api.change và api.read. Khi đưa sang dịch vụ thật, điểm đọc đối chiếu cũng phải nằm trong quyền truy cập bình thường của người dùng.

### Xử lý lỗi giao diện như lỗi ghi

Biểu hiện: renderer ném lỗi sau accepted rồi code catch hoàn tác dữ liệu.

Nguyên nhân: phạm vi try quá rộng, trộn kết quả nghiệp vụ với lỗi trình bày.

Hướng sửa: phân loại kết quả trước, cập nhật state theo hợp đồng rồi xử lý việc hiển thị ở ranh giới riêng. Không đổi một thay đổi đã được xác nhận thành “không lưu” vì DOM hỏng.

## Bài thực hành

Năm bài độc lập, tăng từ dự đoán một lượt tới kiểm tra xung đột, hai mục, ranh giới adapter và vòng đời đọc. Mỗi bài bắt đầu từ một bản sao HTML gốc, không cộng dồn sửa đổi. Không thay URL nhãn thành dịch vụ thật, không thêm dữ liệu cá nhân hay hàm gửi mạng. Các hàm lời giải cần đặt trong cùng script với core hoặc trong harness cùng scope.

### Bài 1. Viết bảng trước khi nhìn kho

Với n1 ban đầu false/version 1, dự đoán done, phase, khóa ghi và version của client sau từng bước:

1. Bắt đầu lost-before.
2. Giao kết quả.
3. Đọc đối chiếu thất bại.
4. Đọc đối chiếu thành công.

Làm lại bốn bước với lost-after. Nêu bước đầu tiên hai chuỗi có thể khác nhau từ phía client. Không dùng peek trong lời giải về khả năng biết của client.

### Bài 2. Đối chiếu về trạng thái đã thay đổi bên ngoài

Chạy conflict trên n3 đang true/version 1. Viết các giá trị dự đoán:

- Hình ảnh lạc quan trước giao.
- Snapshot được khôi phục khi nhận conflict.
- Bản của kho sau thay đổi bên ngoài.
- Bản client sau đối chiếu.

Thêm một assertion kiểm tra n1 không bị đổi bởi toàn bộ hành trình này. Không sửa controller để tự ưu tiên ý định cũ lên trên bản đối chiếu.

### Bài 3. Chứng minh rollback không xóa kết quả hàng khác

Tạo n1 bị RULE và n2 thành công. Giao n2 trước rồi n1.

Viết một hàm async dùng makeFixture, makeAPI và makeController, không dùng DOM. Nếu n2 cuối cùng không phải true/version 2 hoặc n1 không phải false/version 1, hàm phải ném lỗi. Kiểm tra cả trạng thái đang chờ trước lần giao đầu tiên.

### Bài 4. Kiểm tra phản hồi có đúng mục không

Không sửa kho giả. Dùng một adapter bọc để thay kết quả của change cho n1 bằng một phản hồi JSON 200 có hàng n2, done true/version 2; vẫn đưa phản hồi qua cùng logic kiểm tra của adapter gốc.

Bạn có thể tách decodeChange ra ngoài makeAPI trong bản sao để gọi lại, hoặc tạo một fixture bọc schedule để trả Response sai id. Kết quả n1 phải là unknown chứ không confirmed hay rejected. Đọc đối chiếu thật từ fixture gốc phải giải quyết lại n1.

Nêu vì sao không được coi “có status 200” là đủ.

### Bài 5. Một lần đọc cũ không được công bố sau dispose

Dùng adapter đọc có Promise do bạn giữ resolve. Trước hết tạo unknown, bắt đầu reconcile, sau đó dispose controller rồi mới giải quyết lần đọc bằng một hàng hợp lệ.

Viết hàm trả số lần view tăng thêm sau dispose; kết quả phải bằng 0. Phân biệt điều đó với việc dữ liệu bên nguồn có thể đã thay đổi. Không thêm một lời gọi hoàn tác để làm kiểm thử đạt.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho cả 5 bài thực hành</summary>

### Bài 1

Lost-before: sau bắt đầu là true/pending/version 1 và khóa; sau giao là true/unknown/version 1; sau đọc lỗi vẫn true/unknown/version 1; sau đọc được là false/confirmed/version 1, mở khóa.

Lost-after có ba bước đầu nhìn từ client giống như vậy. Khi đọc thành công mới nhận true/confirmed/version 2 và tiêu đề chuẩn hóa. Hai nhánh thất bại cùng loại không cho client phân biệt tác động trước lần đọc.

### Bài 2

Trước giao, n3 hiển thị false/pending/version 1. Fixture đổi bên ngoài từ true sang false/version 2; thao tác của mình không áp dụng. Controller nhận conflict nên khôi phục snapshot true/version 1 và khóa, không khẳng định nó mới nhất. Sau đối chiếu, n3 là false/confirmed/version 2.

Giá trị false lúc dự đoán và false sau đối chiếu giống nhau nhưng khác căn cứ. N1 luôn false/version 1 trong ca độc lập này.

```javascript
async function checkConflictOnThirdRow() {
  const fixture = makeFixture();
  const controller = makeController({
    initial: initialRows(), api: makeAPI(fixture), view() {}
  });
  const get = id => controller.snapshot().rows.find(row => row.id === id);
  const task = controller.toggle("n3", "conflict");
  if (get("n3").done !== false) throw new Error("Sai dự đoán");
  await fixture.deliver();
  await task;
  if (get("n3").done !== true || get("n3").phase !== "conflict") {
    throw new Error("Sai snapshot conflict");
  }
  await controller.reconcile("n3", "ok");
  if (get("n3").done !== false || get("n3").version !== 2 ||
      get("n1").done !== false || get("n1").version !== 1) {
    throw new Error("Đối chiếu chạm sai hàng");
  }
  return true;
}
```

### Bài 3

Đặt hàm dưới đây trong cùng script với các hàm core hoặc harness cùng scope. Nó tạo fixture riêng, không thay danh sách đang hiển thị.

```javascript
async function checkIndependentRollback() {
  const fixture = makeFixture();
  const controller = makeController({
    initial: initialRows(), api: makeAPI(fixture), view() {}
  });
  const get = id => controller.snapshot().rows.find(row => row.id === id);
  const first = controller.toggle("n1", "rule");
  const second = controller.toggle("n2", "ok");
  if (get("n1").phase !== "pending" || get("n2").phase !== "pending" ||
      fixture.pending().length !== 2) {
    throw new Error("Không có hai mục chờ độc lập");
  }
  await fixture.deliver(1);
  await second;
  if (!get("n2").done || get("n2").version !== 2) {
    throw new Error("n2 chưa được xác nhận");
  }
  await fixture.deliver(0);
  await first;
  if (get("n1").done !== false || get("n1").version !== 1 ||
      get("n2").done !== true || get("n2").version !== 2) {
    throw new Error("Rollback đã chạm sai phạm vi");
  }
  return true;
}
```

### Bài 4

Fixture bọc chỉ đổi bề mặt phản hồi. Không có thao tác áp dụng ở kho thật của fixture, nên lần đọc sau sẽ nhận n1 false/version 1. Điều đó không được dùng làm giả định cho mọi lỗi schema ngoài đời.

```javascript
async function checkWrongResponseIdentity() {
  const fixture = makeFixture();
  const wrongFixture = {
    schedule() {
      return Promise.resolve(jsonResponse({
        id: "n2", title: "Ôn Fetch", done: true, version: 2
      }));
    },
    lookup: fixture.lookup
  };
  const controller = makeController({
    initial: initialRows(), api: makeAPI(wrongFixture), view() {}
  });
  const get = () => controller.snapshot().rows.find(row => row.id === "n1");
  await controller.toggle("n1", "ok");
  if (get().phase !== "unknown" || get().done !== true) {
    throw new Error("Đã tin phản hồi sai mục");
  }
  await controller.reconcile("n1", "ok");
  if (get().phase !== "confirmed" || get().done !== false) {
    throw new Error("Đối chiếu không giải quyết bằng bản hiện tại");
  }
  return true;
}
```

### Bài 5

Ở đây adapter đọc được giữ để kiểm tra quyền công bố, không phải để mô phỏng một hệ thống mạng hoàn chỉnh.

```javascript
async function checkLateReadAfterDispose() {
  let resolveRead;
  let renders = 0;
  const api = {
    change() { return Promise.reject(new TypeError("Kết quả chưa rõ")); },
    read() {
      return new Promise(resolve => { resolveRead = resolve; });
    }
  };
  const controller = makeController({
    initial: initialRows(), api, view() { renders++; }
  });
  await controller.toggle("n1", "ok");
  const readTask = controller.reconcile("n1", "ok");
  const beforeDispose = renders;
  controller.dispose();
  resolveRead({ id: "n1", title: "Đọc DOM API", done: true, version: 2 });
  await readTask;
  const added = renders - beforeDispose;
  if (added !== 0) throw new Error("Lần đọc cũ đã công bố");
  return added;
}
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao version vẫn bằng 1 khi n1 đã hiển thị done true ở trạng thái pending?
2. Một HTTP 409 có tự đủ để controller áp dụng thuật toán rollback của bài không? Cần kiểm tra thêm điều gì?
3. Khi done sau đối chiếu giống giá trị đã dự đoán, có thể kết luận chính lần ghi trước đã tạo ra nó không?
4. Vì sao không mở khóa cùng mục chỉ vì Promise chờ bị hủy hoặc không đọc được JSON?
5. Snapshot sao chép nông trong bài đủ độc lập vì điều kiện nào? Điều gì thay đổi nếu hàng có mảng lồng nhau?
6. Vì sao lỗi renderer sau accepted không được biến kết quả nghiệp vụ thành rejected, và dispose có ngăn được tác động trong kho không?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Version biểu diễn bản nền đã biết, còn done true là ý định đang được hiển thị tạm. Chưa có phản hồi hợp lệ nên tự tăng version sẽ làm lẫn dự đoán với xác nhận.
2. Không. Cần phản hồi theo đúng hợp đồng, đúng id, body đọc được, `applied: false` và code VERSION phù hợp; 409 chỉ có ngữ nghĩa xung đột chung, không tự mang snapshot hoặc thuật toán UI của bài.
3. Không. Lần đọc xác nhận trạng thái tại lần quan sát trong mô hình; ngoài đời còn có thao tác khác, độ trễ và hợp đồng nhất quán. Vì vậy thông báo là “đã đối chiếu bản hiện tại”, không gán nguồn gốc lịch sử.
4. Hai lỗi quan sát không chứng minh chưa áp dụng. Mở khóa và tạo ý định mới có thể chồng lên tác động chưa rõ; bài giữ nhãn unknown và chỉ cho đọc đối chiếu có chủ ý.
5. Mọi trường dữ liệu hàng là primitive và `copyRow` tạo object mới nên thay một hàng không sửa ngược snapshot. Với cấu trúc lồng nhau, phải định nghĩa bất biến hoặc sao chép đúng độ sâu, không mặc định spread tạo bản sao sâu.
6. Kết quả accepted đã được phân loại trước emit; lỗi DOM thuộc ranh giới trình bày, không phủ định xác nhận. Dispose chỉ thu hồi quyền công bố và nhận ý định mới của controller; fixture vẫn có thể áp dụng một tác vụ đã nhận, như assertion trong `runChecks` cho thấy.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt dữ liệu đã xác nhận, desired và hình ảnh lạc quan bằng nhãn, không chỉ màu.
- [ ] Giữ version nền khi pending; chỉ dùng version từ kết quả hoặc lần đọc đã kiểm tra.
- [ ] Chụp before độc lập theo đúng id; khôi phục n1 không ghi đè n2 vừa được xác nhận.
- [ ] Đăng ký op/khóa cùng mục trước await, chặn ý định lặp ở controller chứ không chỉ disabled.
- [ ] Kiểm tra quyền sở hữu còn hiệu lực trước mọi kết quả ghi và đọc đối chiếu; dispose không công bố kết quả cũ.
- [ ] Accepted kiểm tra status, loại nội dung, schema, id, desired và phiên bản theo đúng hợp đồng fixture.
- [ ] Chỉ RULE/VERSION có applied false hợp lệ đi qua nhánh từ chối; không suy từ status hoặc tên ngoại lệ đơn lẻ.
- [ ] Lost-before, lost-after và bad-after đều giữ unknown, không rollback hoặc tự gửi lại mù.
- [ ] Conflict khôi phục snapshot nhưng giữ khóa/nhãn cần đối chiếu; không gọi snapshot là bản mới nhất.
- [ ] Đọc đối chiếu thất bại giữ trạng thái chưa giải quyết; đọc thành công thay đúng hàng bằng bản đã kiểm tra.
- [ ] Lỗi render không bị phân loại thành lỗi thay đổi dữ liệu; hiển thị bằng textContent và thông báo cố định.
- [ ] Giữ fixture hữu hạn/ngoại tuyến, không thêm endpoint thật; báo riêng syntax, logic/shim và các mục browser/HTTP/keyboard/AT chưa thử.

## Chốt lại phạm vi và cách áp dụng

Cập nhật lạc quan không phải “đổi trước rồi catch hoàn tác”. Đó là một hợp đồng giữa dự đoán, bằng chứng xác nhận, quyền sở hữu và cách báo cho người dùng khi chưa đủ thông tin.

Mô hình trong bài cố ý chọn một thao tác chưa giải quyết trên mỗi mục, rollback theo id và một lần đọc đối chiếu có chủ ý. Những lựa chọn đó giữ ví dụ nhỏ, kiểm tra được và không che trạng thái bất định.

Nếu mang tư duy này vào sản phẩm, cần xác định lại:

- Loại thao tác nào phù hợp để dự đoán; loại nào phải chờ xác nhận.
- Phản hồi nào chứng minh không áp dụng và phản hồi nào chỉ cho biết quan sát thất bại.
- Snapshot có đủ độc lập và còn hiệu lực hay không.
- Nguồn trạng thái hiện tại có thẩm quyền tới mức nào, có thể chậm hoặc chứa thay đổi khác ra sao.
- Cùng một mục được phép có bao nhiêu ý định chờ, và ai sở hữu kết quả từng ý định.
- Cách thông báo đang chờ, bị từ chối, xung đột và chưa rõ mà không dùng màu hoặc chữ “đã lưu” gây hiểu nhầm.

Bài không cung cấp cơ chế giao dịch, lưu bền vững, chống trùng phân tán, đồng bộ nhiều tab, ETag/If-Match hay endpoint trạng thái thao tác. Version ở đây là trường ứng dụng và phép so sánh trong fixture, không phải một triển khai điều kiện HTTP. Những phần ấy cần hợp đồng và kiểm thử riêng.

## Tài liệu tham khảo

- [WHATWG Fetch, Fetch methods](https://fetch.spec.whatwg.org/#fetch-method): ranh giới Promise và phản hồi; không phải thuật toán cập nhật lạc quan.
- [WHATWG Fetch, Body mixin](https://fetch.spec.whatwg.org/#body-mixin): các thao tác đọc body và khả năng thất bại sau khi có phản hồi.
- [WHATWG DOM, Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): tín hiệu hủy hoạt động; không phải hoàn tác nghiệp vụ.
- [RFC 9110, HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): tra status và điều kiện HTTP; envelope applied false và version của demo là hợp đồng tự định nghĩa.
- [W3C WAI, Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): hướng dẫn diễn giải thông báo không đổi focus; là tài liệu giải thích, không thay kiểm thử khả năng tiếp cận thực tế.
