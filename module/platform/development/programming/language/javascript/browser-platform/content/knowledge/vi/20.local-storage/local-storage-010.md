# Chọn dữ liệu được phép lưu và xóa dữ liệu theo phiên người dùng

> **Trọng tâm bài học:** Thiết kế một hợp đồng dữ liệu tối thiểu, có chủ sở hữu và có điểm kết thúc rõ ràng trước khi chọn nơi lưu. **Nguyên tắc cốt lõi:** Kết thúc phiên phải thu hồi quyền ghi và bỏ trạng thái đang hiển thị trước, sau đó dọn đúng dữ liệu thuộc phạm vi đã nhận trách nhiệm; không đánh đồng việc ngừng sử dụng với bằng chứng đã xóa mọi bản sao.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập danh sách dữ liệu được phép lưu theo mục đích, kiểu, vòng đời, người được thấy và cách kết thúc, thay vì sao chép cả object giao diện.
2. Phân biệt phiên nghiệp vụ của ứng dụng, vòng đời một tab và một cơ chế xác thực; không dùng một nhãn trong JavaScript để suy ra quyền tài khoản.
3. Tách tùy chọn dùng chung của bản demo khỏi dữ liệu chỉ có ý nghĩa trong một lượt làm việc giả định.
4. Chặn một lệnh ghi đã chuẩn bị trước khi kết thúc phiên, kể cả sau khi một lượt làm việc mới bắt đầu.
5. Dọn theo một danh sách khóa cố định, bảo toàn khóa không thuộc phạm vi và báo trung thực khi chưa xác nhận được kết quả.
6. Kiểm thử các bất biến bằng fixture RAM hữu hạn, tách kết quả kiểm thử logic khỏi hành vi lưu trữ và xóa dữ liệu của trình duyệt thật.

## 1. Bài toán: một giao diện sạch chưa đủ

Một màn hình luyện tập có hai lựa chọn: chủ đề đang xem và cách trình bày danh sách. Người học chọn DOM, chuyển sang dạng thẻ rồi giữ một lệnh lưu để thực hiện sau. Trước khi lệnh chạy, họ bấm **Kết thúc lượt**. Giao diện trở về trống. Một lượt mới bắt đầu với chủ đề mặc định.

Nếu lệnh cũ vẫn ghi xuống kho, lần hiển thị tiếp theo có thể lấy lại lựa chọn của lượt trước. Khi đó, nút kết thúc chỉ thay ảnh chụp trên màn hình; nó chưa kết thúc quyền tác động của công việc cũ. Ngược lại, nếu chương trình xử lý bằng cách xóa toàn bộ vùng lưu trữ, một tùy chọn dùng chung hoặc một tính năng khác có thể mất dữ liệu không liên quan.

Bài học này xây dựng một phòng thí nghiệm nhỏ để nhìn thấy cả hai vấn đề mà không đụng dữ liệu thật:

- Hai khóa phiên, chứa lựa chọn tổng hợp và một bản xem trước tổng hợp.
- Một khóa tùy chọn chung, chỉ chứa enum mật độ hiển thị.
- Một khóa giả định của tính năng khác, dùng làm vật chứng phải còn nguyên.
- Một lệnh ghi có thể được giữ lại, rồi chạy trước hoặc sau khi kết thúc lượt.
- Một lỗi dọn dẹp phát ra theo cờ cố định, không gây thiếu dung lượng hay thay quyền trình duyệt.

Mọi thứ tồn tại trong `Map` của trang học tập. Không có `localStorage`, `sessionStorage`, IndexedDB, Cache API, cookie, tài khoản, token, yêu cầu mạng hay tệp người dùng. Từ **phiên** trong mô hình chỉ nghĩa là một lượt làm việc do controller quản lý trong RAM. Nó không phải phiên đăng nhập và không cấp hoặc thu hồi quyền trên máy chủ.

### 1.1. Sản phẩm đầu ra cần quan sát

Sau khi chạy demo, bạn cần giải thích được bốn kết quả độc lập:

1. **Lượt cũ đã mất quyền:** lệnh đã giữ không thể ghi sau khi kết thúc.
2. **View chính đã bỏ dữ liệu lượt cũ:** `draft` và `saved` trở về `null` ngay cả khi dọn kho mô phỏng chưa xong.
3. **Dọn có phạm vi:** chỉ hai khóa phiên được gửi tới `removeItem`, khóa chung và khóa khác còn nguyên.
4. **Mức chắc chắn được nói đúng:** khi có lỗi, nhãn là `CLEANUP_REQUIRED`, không phải “đã xóa hết”.

Bốn câu trên là hợp đồng của demo. Chúng không phải kết luận rằng byte đã biến mất khỏi thiết bị, bộ nhớ của runtime, bản sao lưu, thiết bị khác hoặc hệ thống ngoài trang. Không có phép kiểm tra RAM nào trong bài chứng nhận được các điều đó.

### 1.2. Vì sao chọn dữ liệu trước khi chọn API?

Câu hỏi “dùng local hay session?” đến quá sớm nếu chưa trả lời được “được phép lưu cái gì?”. Một chuỗi nhỏ vẫn có thể không phù hợp để giữ lại. Một object nhìn tiện lợi vẫn có thể mang theo field không cần thiết. Một tùy chọn vốn dùng chung có thể trở thành dữ liệu riêng khi sản phẩm gắn nó với một người cụ thể.

Trong bài, ta cố tình bỏ tên người, địa chỉ liên hệ, văn bản tự do, lịch sử ngoài lab và mã định danh. Không có nhu cầu nào của bài toán đòi hỏi chúng. Ta cũng không tạo một ID để nối các lượt với nhau. Bộ đếm thế hệ chỉ tồn tại trong controller nhằm kiểm thử quyền sở hữu; nó không được tuần tự hóa vào bản ghi.

Đó là một quyết định thiết kế tối thiểu cho fixture này, không phải một phép phân loại pháp lý. Sản phẩm thực cần đánh giá dữ liệu và kỳ vọng người dùng theo bối cảnh cụ thể. Không suy rằng mọi giá trị thuộc cùng kiểu enum đều vô hại trong mọi sản phẩm.

## 2. Hợp đồng dữ liệu: ít field hơn, ít điều phải bảo vệ hơn

### 2.1. Bảng quyết định cho đúng bài toán

| Dữ liệu giả định | Mục đích trực tiếp | Dạng được phép | Vòng đời trong demo | Kết thúc lượt làm gì? |
| --- | --- | --- | --- | --- |
| Chủ đề đang xem | Hiển thị một chủ đề luyện tập | `dom`, `events` hoặc `forms` | Trong lượt đang hoạt động | Bỏ khỏi view, dọn bản ghi phiên |
| Cách trình bày | Hiển thị cùng chủ đề theo list/grid | `list` hoặc `grid` | Trong lượt đang hoạt động | Bỏ khỏi view, dọn bản ghi phiên |
| Bản xem trước | Minh họa khóa phiên thứ hai | Cùng hai enum, thêm `kind: preview` | Trong lượt đang hoạt động | Dọn đúng khóa preview |
| Mật độ chung | Người học chủ động chọn cách nhìn demo | `comfortable` hoặc `compact` | Qua nhiều lượt trong chính lab RAM | Giữ nguyên |
| Khóa của tính năng khác | Kiểm chứng không dọn nhầm | Chuỗi cố định `keep-me` | Ngoài trách nhiệm của controller | Không đọc để dựng view, không xóa |
| Tên, email, bí mật đăng nhập | Không phục vụ bài toán | Không có field | Không thu thập | Không tạo từ đầu |
| Lịch sử hành vi của người thật | Không cần cho đầu ra | Không thu thập | Không giữ | Không có telemetry hoặc log nội dung |

Mock có trace thao tác cổng trong RAM chỉ gồm tên thao tác và một trong bốn khóa cố định, dành cho assertion. Trace không chứa payload, thời gian, danh tính hay hoạt động ngoài lab; nó không được ghi ra kho hoặc gửi đi. Đây là công cụ kiểm chứng fixture, không phải đề xuất bổ sung telemetry vào sản phẩm.

Cột “vòng đời” là chính sách của mô hình. Thay đổi chính sách cần thay hợp đồng, mã và test cùng lúc. Đổi tên một khóa từ `session` sang `local` không tự thay được trách nhiệm của tính năng.

### 2.2. Allowlist khác với xóa vài field sau khi sao chép

Allowlist ở đây là danh sách **được phép có**, không phải danh sách vài field bị cấm. Mỗi bản ghi được dựng mới từ hai enum đã kiểm tra. Chương trình không nhận một object tùy ý rồi spread vào bản ghi, và không nhận đường dẫn khóa từ người học.

Bản ghi phiên của fixture có đúng hình dạng sau:

```json
{"schema":1,"kind":"draft","topic":"dom","layout":"list"}
```

Không có `userId`, `sessionId`, thời điểm truy cập hay bản sao cả form. `schema` mô tả hình dạng dữ liệu; `kind` phân biệt hai bản ghi do demo sở hữu. Hai field đó không chứng minh ai có quyền đọc. Việc bỏ chúng khỏi payload cũng không biến một dữ liệu thực thành dữ liệu ẩn danh.

Ba tầng cần phân biệt:

- **Dữ liệu vào:** enum do control cố định cung cấp, vẫn được controller kiểm tra.
- **Bản ghi:** object mới chỉ gồm field cần cho mục đích đã nêu.
- **Quyền ghi:** object riêng trong RAM, không nằm trong JSON và không được suy ngược từ chuỗi lưu.

Việc JSON có thể biểu diễn một giá trị không phải lý do để sản phẩm giữ giá trị đó. `JSON.stringify()` làm nhiệm vụ biểu diễn theo thuật toán ngôn ngữ, không thay quyết định về vòng đời hay người được thấy. Có thể đối chiếu cơ chế tuần tự hóa tại [ECMAScript, JSON.stringify](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify). Phần allowlist và quyền ghi dưới đây là thiết kế riêng của bài, không phải hành vi được `stringify()` tự cung cấp.

### 2.3. Giữ tùy chọn chung phải là một quyết định riêng

Giữ mật độ hiển thị sau khi kết thúc lượt là hợp lý trong **lab** vì người học chủ động chọn và nó không mô tả một hồ sơ. Nhưng việc giữ không được lan sang mọi field “có vẻ là tùy chọn”. Một tên chủ đề tùy chọn trong sản phẩm thật có thể liên quan đến thông tin mà người dùng không muốn người tiếp theo nhìn thấy.

Bài này dùng sự khác nhau giữa `PREF` và `DRAFT` để buộc người thiết kế nêu lý do, không để cung cấp một quy tắc “preferences luôn được giữ”. Nếu sản phẩm có máy dùng chung, chế độ khách hoặc kỳ vọng xóa khác, bảng quyết định phải phản ánh điều đó. UI cũng phải nói rõ đâu là cài đặt dùng chung, đâu là dữ liệu thuộc lượt hiện tại.

## 3. Ba ranh giới dễ bị nhập làm một

### 3.1. Phiên nghiệp vụ không phải vòng đời tab

Một lượt làm việc có thể kết thúc mà tab vẫn mở. Một tab có thể tải lại mà người dùng vẫn muốn tiếp tục một công việc. Do đó, controller cần một sự kiện kết thúc rõ ràng; không dùng việc “đã chọn sessionStorage” làm bằng chứng rằng chính sách nghiệp vụ đã được thực hiện.

Web Storage cung cấp các thao tác trên cặp tên–giá trị; `removeItem(key)` nhắm một khóa, còn `clear()` làm rỗng map liên quan. Tài liệu cũng khuyên tác giả không giả định có khóa đồng bộ cho trạng thái local chia sẻ. Đó là lý do bài không biến một chuỗi đọc–sửa–ghi thành transaction nhiều tác nhân. Xem [WHATWG HTML, Web storage](https://html.spec.whatwg.org/multipage/webstorage.html).

Đặc tả Storage mô tả việc kết thúc vùng session gắn với vòng đời ngữ cảnh duyệt, có lưu ý riêng khi trình duyệt phục hồi ngữ cảnh. Không coi đóng tab là cơ chế kết thúc nghiệp vụ có cùng thời điểm trong mọi tình huống. Xem [WHATWG Storage, Management](https://storage.spec.whatwg.org/#management). Demo không mở, đóng hay phục hồi tab thật.

### 3.2. Phiên nghiệp vụ không phải xác thực

Nút “Bắt đầu lượt” chỉ tạo một object quyền sở hữu trong controller. Người học có thể bấm nó vì đây là mô phỏng. Không có danh tính và không có xác minh từ dịch vụ. Một chuỗi như `active` trong RAM không thể thay cơ chế cấp quyền của hệ thống thực.

Khi ứng dụng thực có chức năng đăng xuất, việc kết thúc trạng thái giao diện và dọn dữ liệu trình duyệt chỉ là một phần trách nhiệm. Phạm vi bài này không thiết kế xác thực, không lưu bí mật và không mô phỏng một máy chủ. Không gọi kết quả `ENDED` của lab là “đã đăng xuất khỏi mọi thiết bị”.

Điểm cần mang theo là cách đặt biên: mỗi thành phần chỉ công bố điều nó kiểm chứng được. Controller biết nó đã bỏ owner cũ và thử dọn các khóa do nó sở hữu. Nó không biết trạng thái bên ngoài cổng được tiêm vào.

### 3.3. Ngừng dùng khác với xóa vật lý

Một view không hiển thị dữ liệu cũ không chứng minh rằng bản ghi không còn. Một `removeItem()` hoàn tất trong mock không chứng minh xóa vật lý. Một bản ghi vắng tại lần đọc hiện tại không chứng minh tính năng khác sẽ không ghi lại sau đó.

Ta dùng hai câu trả lời tách biệt:

- **Có còn cho phép công việc cũ công bố kết quả không?** Không, sau khi owner bị thu hồi.
- **Có xác nhận được hai khóa đang vắng ở cổng mock không?** Có khi cleanup trả `CLEAN`; nếu chưa, giữ `CLEANUP_REQUIRED`.

Không dùng một cờ `loggedOut = true` để trả lời cả hai. Cũng không giữ dữ liệu cũ trong nhãn lỗi chỉ để “dễ debug”. Trong demo, view chính bỏ `draft` và `saved` ngay khi kết thúc; bảng kiểm chứng chỉ cho biết khóa có hay vắng, không in payload cũ.

## 4. Mô hình trạng thái của phòng thí nghiệm

### 4.1. Bốn trạng thái đủ dùng

| Trạng thái | Có thể bắt đầu lượt? | Có thể sửa/lưu phiên? | Trách nhiệm còn lại |
| --- | --- | --- | --- |
| `blocked` | Không | Không | Dọn và xác nhận đúng các khóa còn pending |
| `idle` | Có | Không | Chờ hành động bắt đầu |
| `active` | Không tạo chồng lượt | Có | Mọi lệnh phải thuộc owner hiện tại |
| `disposed` | Không | Không | View đã tháo, không tiếp tục vận hành |

Controller khởi tạo ở `blocked`, ngay cả khi mock chưa có bản ghi phiên. Đây là một lựa chọn bảo thủ của lab: thực hiện một lượt dọn có phạm vi trước khi cho bắt đầu. Nó tránh việc tự nhận một bản ghi phiên còn sót là dữ liệu của lượt mới. Nó không phải yêu cầu mọi sản phẩm phải xóa dữ liệu khi tải trang.

Trong sản phẩm cần khôi phục công việc, chính sách có thể khác. Nhưng sự khôi phục phải có chủ sở hữu, quyền truy cập và kiểm tra dữ liệu thích hợp với sản phẩm đó; không thể thêm bằng cách tự đọc bản ghi cũ trong `begin()` rồi bỏ qua phần thiết kế này.

```mermaid
flowchart TD
  A[Controller mới] --> B[blocked: hai khóa cần kiểm tra]
  B --> C[Dọn đúng các khóa pending]
  C --> D{Xác nhận đều vắng?}
  D -- Không --> B
  D -- Có --> E[idle]
  E --> F[Bắt đầu lượt]
  F --> G[active: owner chỉ trong RAM]
  G --> H[Chuẩn bị snapshot và lệnh một lần]
  H --> I{Owner và revision còn đúng?}
  I -- Có --> J[Ghi một khóa mock]
  I -- Không --> K[Từ chối, không ghi]
  G --> L[Kết thúc lượt]
  L --> M[Thu hồi owner, bỏ draft và saved]
  M --> N[Vô hiệu lệnh còn giữ, bỏ snapshot]
  N --> B
  G --> O[Tháo view]
  E --> O
  O --> P[disposed, không render thêm]
```

### 4.2. Bất biến quan trọng hơn tên trạng thái

Mô hình được đánh giá bằng các điều luôn đúng trên đường đã kiểm thử:

1. Ngoài `active`, `draft` và `saved` đều không chứa dữ liệu phiên.
2. Lệnh từ owner cũ không gọi `setItem`, kể cả khi phase hiện tại đã trở lại `active` với owner mới.
3. Sửa bản nháp sau khi chuẩn bị lệnh làm lệnh đó trở nên lỗi thời; nó không lặng lẽ ghi đè lựa chọn mới.
4. Một lệnh chỉ thực thi một lần; thất bại ghi cũng không biến nó thành lệnh có thể chạy lại vô hạn.
5. Cleanup chỉ thử những khóa nằm trong danh sách cố định của hai bản ghi phiên.
6. Cleanup có lỗi không khôi phục owner đã kết thúc.
7. Không bắt đầu lượt mới khi chưa xác nhận hết các khóa pending.
8. Snapshot đưa ra ngoài không phải object mà controller đang dùng nội bộ.

Tập bất biến này có phạm vi một controller, một mock đồng bộ, một tác nhân trong lab. Không có phép khóa nhiều tab, đồng thuận máy chủ hay transaction nhiều kho. Nếu thay cổng bằng hoạt động bất đồng bộ, phải xác định thêm điểm commit, cách hủy và cách phối hợp chủ sở hữu trước khi áp dụng.

## 5. Ví dụ hoàn chỉnh: một lượt kết thúc, không dọn nhầm

### 5.1. Cách chạy và sáu kịch bản nên thử

Lưu nguyên khối HTML sau thành một trang học tập riêng. Trang không tải tài nguyên ngoài. Không dán mã vào DevTools của một website đang giữ dữ liệu thật. Không thay `makeMock()` bằng một API lưu trữ thật để mở rộng kết luận của bài.

Mỗi kịch bản dưới đây độc lập: tải mới trang lab, bấm **Dọn/kiểm tra RAM** rồi **Bắt đầu lượt** trước khi thực hiện các bước của riêng ca đó.

1. Đổi hai enum, bấm **Áp dụng lựa chọn**, rồi **Lưu ngay** với đích draft. Chỉ khóa draft xuất hiện.
2. Chọn đích preview, bấm **Giữ lệnh**, **Kết thúc lượt**, rồi **Chạy lệnh đã giữ**. Kết quả phải là `STALE`, hai khóa phiên vắng.
3. Bấm **Giữ lệnh**, **Kết thúc lượt**, **Bắt đầu lượt**, rồi **Chạy lệnh đã giữ**. Lệnh cũ vẫn `STALE`, dù view mới đang active.
4. Bấm **Giữ lệnh**, đổi chủ đề, bấm **Áp dụng lựa chọn**, rồi **Chạy lệnh đã giữ**. Kết quả `EDIT_CHANGED`, không ghi snapshot đã cũ.
5. Chọn đích preview và **Lưu ngay**. Chọn lỗi xóa preview, bấm **Áp dụng lỗi** rồi **Kết thúc lượt**. View chính trống, phase `blocked`, chỉ preview pending và nút bắt đầu bị khóa. Chọn Không lỗi, bấm **Áp dụng lỗi**, **Dọn/kiểm tra RAM**; lúc này mới bắt đầu được.
6. Chọn mật độ `compact`, bấm **Lưu mật độ chung** rồi **Kết thúc lượt**. Mật độ và khóa khác vẫn còn trong mock.

Nút chạy bộ kiểm thử dùng một mock mới cho từng nhóm ca, không làm thay đổi lab đang quan sát. Bảng khóa không in nội dung phiên, chỉ cho biết có bản ghi và độ dài chuỗi tổng hợp. Các độ dài chuỗi, thao tác xóa và lỗi trong trang đều thuộc mô hình RAM; độ dài được hiển thị không phải phép đo dung lượng lưu trữ native.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lab allowlist và kết thúc lượt trong RAM</title>
<style>
  body { font: 1rem/1.6 system-ui; max-width: 72rem; margin: auto; padding: 1.2rem; }
  h1 { line-height: 1.25; }
  fieldset { margin-block: 1rem; }
  button, select { font: inherit; margin: .25rem; padding: .3rem .5rem; }
  button:focus-visible, select:focus-visible { outline: .2rem solid #2457a7; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f4f7; padding: 1rem; }
  table { border-collapse: collapse; width: 100%; }
  th, td { border: 1px solid #bac3ca; text-align: left; padding: .4rem; }
  .notice { border-inline-start: .3rem solid #2457a7; padding: .6rem 1rem; }
</style>
<h1>Chọn đúng dữ liệu, kết thúc đúng lượt</h1>
<p class="notice">Mô phỏng RAM: không đọc hay ghi storage, cookie, tài khoản hoặc mạng thật.</p>
<div id="lab">
  <fieldset>
    <legend>Vòng đời lượt giả định</legend>
    <button type="button" data-do="clean">Dọn/kiểm tra RAM</button>
    <button type="button" data-do="begin">Bắt đầu lượt</button>
    <button type="button" data-do="end">Kết thúc lượt</button>
  </fieldset>
  <fieldset>
    <legend>Hai enum được phép có trong lượt</legend>
    <label>Chủ đề
      <select data-field="topic">
        <option value="dom">DOM</option><option value="events">Events</option><option value="forms">Forms</option>
      </select>
    </label>
    <label>Trình bày
      <select data-field="layout"><option value="list">List</option><option value="grid">Grid</option></select>
    </label>
    <label>Khóa đích của fixture
      <select data-field="kind"><option value="draft">Draft</option><option value="preview">Preview</option></select>
    </label>
    <button type="button" data-do="edit">Áp dụng lựa chọn</button>
    <button type="button" data-do="save">Lưu ngay</button>
    <button type="button" data-do="hold">Giữ lệnh</button>
    <button type="button" data-do="run">Chạy lệnh đã giữ</button>
  </fieldset>
  <fieldset>
    <legend>Tùy chọn chung và lỗi mô phỏng</legend>
    <label>Mật độ chung
      <select data-field="density"><option value="comfortable">Comfortable</option><option value="compact">Compact</option></select>
    </label>
    <button type="button" data-do="pref">Lưu mật độ chung</button>
    <label>Lỗi cố định
      <select data-field="fault">
        <option value="none">Không lỗi</option><option value="read">Lỗi đọc kiểm chứng</option>
        <option value="write">Lỗi ghi</option><option value="remove-preview">Lỗi xóa preview</option>
      </select>
    </label>
    <button type="button" data-do="fault">Áp dụng lỗi</button>
    <button type="button" data-do="test">Chạy kiểm thử độc lập</button>
  </fieldset>
  <p data-out="message" role="status" aria-live="polite">Chưa có thao tác.</p>
  <h2>View chính của controller</h2>
  <pre data-out="state"></pre>
  <h2>Bằng chứng có/vắng trong mock</h2>
  <table><thead><tr><th>Khóa cố định</th><th>Quan sát</th></tr></thead><tbody data-out="rows"></tbody></table>
  <p>Bảng trên không hiển thị payload của lượt đã kết thúc.</p>
</div>
<script>
"use strict";
globalThis.sessionLesson = (() => {
  const KEYS = Object.freeze({
    draft: "lesson-lab:turn:draft", preview: "lesson-lab:turn:preview",
    pref: "lesson-lab:shared:density", other: "other-lab:keep"
  });
  const SESSION_KEYS = Object.freeze([KEYS.draft, KEYS.preview]);
  const ALL_KEYS = Object.freeze([...SESSION_KEYS, KEYS.pref, KEYS.other]);
  const TOPICS = Object.freeze(["dom", "events", "forms"]);
  const LAYOUTS = Object.freeze(["list", "grid"]);
  const DENSITIES = Object.freeze(["comfortable", "compact"]);
  const KINDS = Object.freeze(["draft", "preview"]);
  const result = (code, extra = {}) => Object.freeze({code, ...extra});
  function validChoice(value) {
    if (value === null || typeof value !== "object" || Array.isArray(value)
      || Object.getPrototypeOf(value) !== Object.prototype || Reflect.ownKeys(value).length !== 2) return false;
    const topic = Object.getOwnPropertyDescriptor(value, "topic");
    const layout = Object.getOwnPropertyDescriptor(value, "layout");
    return topic !== undefined && layout !== undefined
      && Object.hasOwn(topic, "value") && Object.hasOwn(layout, "value")
      && TOPICS.includes(topic.value) && LAYOUTS.includes(layout.value);
  }
  function makeMock() {
    const map = new Map([
      [KEYS.pref, JSON.stringify({schema: 1, density: "comfortable"})],
      [KEYS.other, "keep-me"]
    ]);
    let fault = "none";
    const calls = [];
    const check = key => {
      if (!ALL_KEYS.includes(key)) throw new TypeError("KEY_OUTSIDE_FIXTURE");
    };
    return Object.freeze({
      getItem(key) {
        check(key); calls.push({op: "get", key});
        if (fault === "read") throw new Error("MOCK_READ");
        return map.has(key) ? map.get(key) : null;
      },
      setItem(key, value) {
        check(key); calls.push({op: "set", key});
        if (typeof value !== "string" || value.length > 256) throw new TypeError("SMALL_STRING_ONLY");
        if (fault === "write") throw new Error("MOCK_WRITE");
        map.set(key, value);
      },
      removeItem(key) {
        check(key); calls.push({op: "remove", key});
        if (fault === "remove-preview" && key === KEYS.preview) throw new Error("MOCK_REMOVE");
        map.delete(key);
      },
      setFault(next) {
        if (!["none", "read", "write", "remove-preview"].includes(next)) throw new TypeError("BAD_FAULT");
        fault = next;
      },
      rows() {
        return ALL_KEYS.map(key => ({key, present: map.has(key), length: map.get(key)?.length ?? 0}));
      },
      inspect(key) { check(key); return map.get(key) ?? null; },
      calls() { return calls.map(entry => ({...entry})); }
    });
  }
  function makeController(port) {
    let phase = "blocked";
    let owner = null;
    let generation = 0;
    let revision = 0;
    let draft = null;
    let saved = null;
    let density = "comfortable";
    let pending = [...SESSION_KEYS];
    const jobs = new Set();
    function dropJobs() {
      for (const cell of jobs) { cell.owner = null; cell.snapshot = null; }
      jobs.clear();
    }
    function retryCleanup() {
      if (phase === "disposed") return result("DISPOSED");
      if (owner !== null) return result("ACTIVE_TURN");
      const failed = [];
      for (const key of pending) {
        try {
          port.removeItem(key);
          if (port.getItem(key) !== null) failed.push(key);
        } catch { failed.push(key); }
      }
      pending = failed;
      phase = pending.length === 0 ? "idle" : "blocked";
      return result(pending.length === 0 ? "CLEAN" : "CLEANUP_REQUIRED", {remaining: pending.length});
    }
    function begin() {
      if (phase === "disposed") return result("DISPOSED");
      if (phase === "active") return result("ACTIVE_TURN");
      if (phase !== "idle" || pending.length !== 0) return result("CLEANUP_REQUIRED");
      generation += 1;
      owner = Object.freeze({generation});
      revision = 0;
      draft = {topic: "dom", layout: "list"};
      saved = {draft: null, preview: null};
      phase = "active";
      return result("BEGUN");
    }
    function edit(value) {
      if (phase !== "active") return result(phase === "disposed" ? "DISPOSED" : "NO_TURN");
      if (!validChoice(value)) return result("INVALID_CHOICE");
      draft = {topic: value.topic, layout: value.layout};
      revision += 1;
      return result("EDITED");
    }
    function prepare(kind = "draft") {
      if (phase !== "active") return result(phase === "disposed" ? "DISPOSED" : "NO_TURN");
      if (!KINDS.includes(kind)) return result("INVALID_KIND");
      if (jobs.size >= 4) return result("TOO_MANY_JOBS");
      const cell = {owner, revision, snapshot: {...draft}, kind, used: false};
      jobs.add(cell);
      function run() {
        if (cell.used) return result("USED");
        cell.used = true;
        jobs.delete(cell);
        try {
          if (phase !== "active" || cell.owner !== owner || cell.snapshot === null) return result("STALE");
          if (cell.revision !== revision) return result("EDIT_CHANGED");
          const record = {schema: 1, kind: cell.kind, topic: cell.snapshot.topic, layout: cell.snapshot.layout};
          try { port.setItem(KEYS[cell.kind], JSON.stringify(record)); }
          catch { return result("WRITE_FAILED"); }
          saved[cell.kind] = {...cell.snapshot};
          return result("SAVED_IN_MOCK", {kind: cell.kind});
        } finally {
          cell.owner = null; cell.snapshot = null;
        }
      }
      return result("PREPARED", {run});
    }
    function saveNow(kind = "draft") {
      const prepared = prepare(kind);
      return prepared.code === "PREPARED" ? prepared.run() : prepared;
    }
    function end() {
      if (phase === "disposed") return result("DISPOSED");
      if (owner === null) return result(phase === "idle" ? "ALREADY_IDLE" : "CLEANUP_REQUIRED");
      owner = null;
      draft = null;
      saved = null;
      revision += 1;
      dropJobs();
      phase = "blocked";
      pending = [...SESSION_KEYS];
      const cleanup = retryCleanup();
      return result(cleanup.code === "CLEAN" ? "ENDED" : "CLEANUP_REQUIRED", {remaining: pending.length});
    }
    function setPreference(value) {
      if (phase === "disposed") return result("DISPOSED");
      if (!DENSITIES.includes(value)) return result("INVALID_DENSITY");
      try { port.setItem(KEYS.pref, JSON.stringify({schema: 1, density: value})); }
      catch { return result("PREFERENCE_FAILED"); }
      density = value;
      return result("PREFERENCE_SAVED_IN_MOCK");
    }
    function snapshot() {
      return {
        phase, generation, revision, density, pending: [...pending], queued: jobs.size,
        draft: draft === null ? null : {...draft},
        saved: saved === null ? null : {
          draft: saved.draft === null ? null : {...saved.draft},
          preview: saved.preview === null ? null : {...saved.preview}
        }
      };
    }
    function dispose() {
      if (phase === "disposed") return result("DISPOSED");
      const outcome = owner === null ? retryCleanup() : end();
      owner = null; draft = null; saved = null; dropJobs();
      phase = "disposed";
      return result("DISPOSED", {cleanup: outcome.code, remaining: pending.length});
    }
    return Object.freeze({begin, edit, prepare, saveNow, end, retryCleanup, setPreference, snapshot, dispose});
  }
  function runTests() {
    let checks = 0;
    const assert = (ok, name) => { checks += 1; if (!ok) throw new Error("FAIL: " + name); };
    const fresh = () => { const port = makeMock(); return {port, c: makeController(port)}; };
    const started = () => { const x = fresh(); x.c.retryCleanup(); x.c.begin(); return x; };
    {
      const {port, c} = fresh();
      assert(c.snapshot().phase === "blocked", "startup blocks");
      assert(c.begin().code === "CLEANUP_REQUIRED", "startup cannot begin");
      assert(c.retryCleanup().code === "CLEAN", "scoped startup cleanup");
      assert(c.begin().code === "BEGUN", "begin after clean");
      assert(c.begin().code === "ACTIVE_TURN", "no overlapping turn");
      assert(c.snapshot().draft.topic === "dom", "default synthetic choice");
      assert(port.inspect(KEYS.other) === "keep-me", "unrelated preserved at startup");
    }
    {
      const {port, c} = started();
      assert(c.edit({topic: "forms", layout: "grid"}).code === "EDITED", "allowlisted edit");
      assert(c.saveNow().code === "SAVED_IN_MOCK", "draft save");
      const record = JSON.parse(port.inspect(KEYS.draft));
      assert(Object.keys(record).join(",") === "schema,kind,topic,layout", "minimal record keys");
      assert(record.topic === "forms" && record.layout === "grid", "correct two enums");
      assert(c.saveNow("preview").code === "SAVED_IN_MOCK", "preview separate key");
      assert(JSON.parse(port.inspect(KEYS.preview)).kind === "preview", "preview record kind");
      assert(c.edit({topic: "forms", layout: "grid", extra: "ignored?"}).code === "INVALID_CHOICE", "reject extra field");
      assert(c.edit({topic: "unknown", layout: "grid"}).code === "INVALID_CHOICE", "reject unknown enum");
      assert(c.prepare("other").code === "INVALID_KIND", "cannot select unrelated target");
    }
    {
      const {port, c} = started();
      const held = c.prepare().run;
      c.edit({topic: "events", layout: "grid"});
      const before = port.calls().filter(x => x.op === "set").length;
      assert(held().code === "EDIT_CHANGED", "old revision rejected");
      assert(port.calls().filter(x => x.op === "set").length === before, "old revision no write");
      assert(held().code === "USED", "one-shot after rejection");
      const once = c.prepare().run;
      assert(once().code === "SAVED_IN_MOCK", "fresh job success");
      assert(once().code === "USED", "one-shot after success");
    }
    {
      const {port, c} = started();
      c.saveNow(); c.saveNow("preview");
      const held = c.prepare().run;
      c.setPreference("compact");
      const shared = port.inspect(KEYS.pref);
      assert(c.end().code === "ENDED", "end success");
      assert(c.snapshot().draft === null && c.snapshot().saved === null, "view reset");
      assert(c.snapshot().queued === 0, "job cells dropped");
      assert(port.inspect(KEYS.draft) === null && port.inspect(KEYS.preview) === null, "both turn keys absent");
      assert(port.inspect(KEYS.pref) === shared, "shared preference retained");
      assert(port.inspect(KEYS.other) === "keep-me", "unrelated retained");
      assert(c.begin().code === "BEGUN", "next turn allowed");
      assert(held().code === "STALE", "old owner rejected during new active turn");
      assert(port.inspect(KEYS.draft) === null, "no resurrection by held job");
      assert(c.snapshot().draft.topic === "dom", "new turn independent default");
    }
    {
      const {port, c} = started();
      c.saveNow(); c.saveNow("preview");
      const held = c.prepare("preview").run;
      port.setFault("remove-preview");
      assert(c.end().code === "CLEANUP_REQUIRED", "partial cleanup reported");
      assert(c.snapshot().phase === "blocked", "failure blocks next turn");
      assert(c.snapshot().draft === null && c.snapshot().saved === null, "failure cannot restore view");
      assert(c.snapshot().pending.join() === KEYS.preview, "only failed key pending");
      assert(port.inspect(KEYS.draft) === null && port.inspect(KEYS.preview) !== null, "partial deletion observable");
      assert(c.begin().code === "CLEANUP_REQUIRED", "cannot skip pending");
      assert(held().code === "STALE", "cleanup failure no old authority");
      const before = port.calls().length;
      port.setFault("none");
      assert(c.retryCleanup().code === "CLEAN", "explicit bounded retry");
      const removed = port.calls().slice(before).filter(x => x.op === "remove");
      assert(removed.length === 1 && removed[0].key === KEYS.preview, "retry only pending key");
      assert(c.begin().code === "BEGUN", "begin after confirmed cleanup");
    }
    {
      const {port, c} = started();
      c.saveNow();
      const before = port.inspect(KEYS.draft);
      c.edit({topic: "events", layout: "grid"});
      port.setFault("write");
      assert(c.saveNow().code === "WRITE_FAILED", "write failure explicit");
      assert(port.inspect(KEYS.draft) === before, "mock old record unchanged");
      assert(c.snapshot().saved.draft.topic === "dom", "saved not advanced on failed write");
      assert(c.snapshot().draft.topic === "events", "current draft retained in active turn");
      port.setFault("read");
      assert(c.end().code === "CLEANUP_REQUIRED", "cannot confirm without read");
      assert(port.inspect(KEYS.draft) === null, "raw mock may already be empty");
      assert(c.snapshot().pending.length === 2, "uncertainty tracked not hidden");
      port.setFault("none");
      assert(c.retryCleanup().code === "CLEAN", "recheck after read recovery");
    }
    {
      const {port, c} = started();
      const held = Array.from({length: 4}, () => c.prepare());
      assert(held.every(x => x.code === "PREPARED"), "four bounded cells");
      assert(c.prepare().code === "TOO_MANY_JOBS", "bounded queue");
      const snap = c.snapshot(); snap.draft.topic = "forms"; snap.pending.push("other");
      assert(c.snapshot().draft.topic === "dom", "snapshot not live draft");
      assert(c.snapshot().pending.length === 0, "snapshot not live pending");
      const outcome = c.dispose();
      assert(outcome.code === "DISPOSED", "disposal terminal");
      assert(c.begin().code === "DISPOSED" && c.setPreference("compact").code === "DISPOSED", "disposed no actions");
      assert(held[0].run().code === "STALE", "disposed stale job");
      assert(port.calls().filter(x => x.op === "remove").every(x => SESSION_KEYS.includes(x.key)), "all removal scope");
    }
    return result("TESTS_PASS", {assertions: checks});
  }
  return Object.freeze({KEYS, SESSION_KEYS, makeMock, makeController, validChoice, runTests});
})();
</script>
<script>
"use strict";
(() => {
  const root = document.getElementById("lab");
  const L = globalThis.sessionLesson;
  const port = L.makeMock();
  const c = L.makeController(port);
  let held = null;
  let alive = true;
  const field = name => root.querySelector('[data-field="' + name + '"]');
  const output = name => root.querySelector('[data-out="' + name + '"]');
  const button = name => root.querySelector('[data-do="' + name + '"]');
  const actions = {
    clean: () => c.retryCleanup(),
    begin: () => c.begin(),
    end: () => c.end(),
    edit: () => c.edit({topic: field("topic").value, layout: field("layout").value}),
    save: () => c.saveNow(field("kind").value),
    hold: () => {
      if (held !== null) return {code: "ONE_HELD_JOB_IN_UI"};
      const prepared = c.prepare(field("kind").value);
      if (prepared.code === "PREPARED") held = prepared.run;
      return {code: prepared.code};
    },
    run: () => {
      if (held === null) return {code: "NO_HELD_JOB"};
      const job = held; held = null;
      return job();
    },
    pref: () => c.setPreference(field("density").value),
    fault: () => { port.setFault(field("fault").value); return {code: "FAULT_APPLIED"}; },
    test: () => L.runTests()
  };
  function render(outcome) {
    if (!alive) return;
    const state = c.snapshot();
    output("state").textContent = JSON.stringify(state, null, 2);
    output("message").textContent = JSON.stringify(outcome);
    const tbody = output("rows");
    tbody.replaceChildren();
    for (const row of port.rows()) {
      const tr = document.createElement("tr");
      for (const text of [row.key, row.present ? "Có bản ghi mock: " + row.length + " ký tự" : "Vắng trong mock"]) {
        const td = document.createElement("td"); td.textContent = text; tr.append(td);
      }
      tbody.append(tr);
    }
    const active = state.phase === "active";
    for (const name of ["edit", "save", "hold"]) button(name).disabled = !active || (name === "hold" && held !== null);
    button("run").disabled = held === null;
    button("begin").disabled = state.phase !== "idle";
    button("end").disabled = !active;
    button("clean").disabled = active;
    for (const name of ["topic", "layout", "kind"]) field(name).disabled = !active;
    if (!active) { field("topic").value = "dom"; field("layout").value = "list"; }
  }
  const listeners = [];
  for (const [name, action] of Object.entries(actions)) {
    const target = button(name);
    const listener = () => {
      if (!alive) return;
      try { render(action()); } catch { render({code: "LAB_ERROR"}); }
    };
    target.addEventListener("click", listener);
    listeners.push(() => target.removeEventListener("click", listener));
  }
  globalThis.sessionLabView = Object.freeze({
    dispose() {
      if (!alive) return;
      const outcome = c.dispose();
      render(outcome);
      alive = false;
      held = null;
      for (const remove of listeners) remove();
    }
  });
  render({code: "START_BLOCKED", note: "Dọn/kiểm tra RAM trước khi bắt đầu"});
})();
</script>
</html>
```

### 5.2. Cách đọc kết quả mà không tự hứa quá mức

`SAVED_IN_MOCK` chỉ nói cổng ghi của mô hình đã nhận chuỗi đúng phạm vi mà không ném lỗi. Nó không nói dữ liệu bền vững qua tải lại trang. Mọi dữ liệu của lab biến mất theo vòng đời RAM của trang thử. Bài không cố kiểm tra việc đóng tab hay xóa trong cài đặt trình duyệt.

`CLEAN` có nghĩa mọi khóa đang pending được lệnh dọn xử lý và được `getItem` xác nhận là `null` ở cổng mock trong lần thử đó. Nó không phải chứng nhận pháp lý, xóa vật lý hay cơ chế ngăn mọi tác nhân khác ghi lại. Chính vì vậy view chính dùng tên code cụ thể thay vì thông điệp “mọi dữ liệu của bạn đã bị xóa vĩnh viễn”.

`STALE` không phải một lỗi cần retry tự động. Công việc đã mất quyền và phải bị bỏ. Nếu người học muốn lưu lựa chọn của lượt mới, họ cần tạo một lệnh mới từ lượt mới. Không được thay owner trong lệnh cũ bằng owner hiện tại để làm test xanh.

`EDIT_CHANGED` bảo vệ một chính sách khác: không lưu snapshot đã cũ khi người học đã sửa form. Có sản phẩm muốn lưu snapshot dù có sửa tiếp, nhưng khi đó UI phải ghi nhận đúng snapshot và không báo bản nháp mới nhất đã được lưu. Demo chọn từ chối để điểm đối chiếu đơn giản.

### 5.3. Ba quyết định thiết kế cần giữ khi đọc ví dụ

**Thu hồi trước, dọn sau.** Nếu dọn lỗi ngay ở khóa đầu, lệnh cũ vẫn không được ghi. Đảo thứ tự sẽ biến lỗi dọn thành lý do vô tình giữ quyền cũ.

**Danh sách khóa nhỏ và cố định.** `SESSION_KEYS` là toàn bộ phạm vi đã nhận. Không xóa theo một chuỗi prefix tùy ý, không duyệt tất cả kho, không gọi `clear()`. Khi có phiên bản dữ liệu cũ, phải thêm một danh sách di trú được xem xét riêng, không mở rộng phạm vi ngầm.

**Cổng ghi đồng bộ, job trì hoãn bằng tay.** Nút giữ lệnh tạo ra một điểm xen kẽ quan sát được mà không dùng timer. Khi job thực sự chạy, nó kiểm tra quyền ngay trước lần ghi đồng bộ. Cách này làm test rõ ràng; nó không giả vờ rằng một Promise ghi bất kỳ có thể được hoàn tác bằng cách đổi biến trong RAM.

## 6. Đọc sâu các đoạn quyết định

### 6.1. `end()` đặt điểm không thể quay lại ở đâu?

Hãy đọc thứ tự trong `end()`, không chỉ dòng gọi cleanup:

1. Bỏ `owner` hiện tại.
2. Bỏ `draft` và `saved` mà view chính có thể lấy.
3. Tăng revision và vô hiệu các cell của lệnh chưa chạy.
4. Đặt phase về `blocked`, đưa đúng hai khóa vào pending.
5. Thử dọn, rồi trả một mã có mức chắc chắn phù hợp.

Khi cleanup lỗi, hàm không quay lại bước 1 để phục hồi owner. Người học đã yêu cầu kết thúc. Việc lưu trữ chưa xác nhận được không phải lý do để controller tiếp tục coi lượt đó là active.

Đây là một lựa chọn của hợp đồng sản phẩm: có thể còn bản ghi ở mock, nhưng không có view phiên đang hoạt động. Một ứng dụng thực cần cân nhắc nội dung thông báo tiếp theo và cách người dùng yêu cầu hỗ trợ; không nên đẩy họ trở lại màn hình cũ chỉ để che một lỗi dọn.

### 6.2. Tại sao chỉ kiểm tra `phase === active` là chưa đủ?

Giả sử công việc A được chuẩn bị, lượt A kết thúc, rồi lượt B bắt đầu. Nếu điều kiện duy nhất là active, công việc A sẽ thấy phase mới đang active và được ghi. Ta cần so sánh **cùng một object owner**, không chỉ một trạng thái có cùng chữ.

`cell.owner !== owner` trả lời liệu lệnh thuộc đúng lượt hiện tại trong controller này. Khi kết thúc, `dropJobs()` còn bỏ tham chiếu owner và snapshot trong cell. Closure cũ vẫn có thể được gọi từ UI, nhưng không còn payload để công bố và chỉ trả `STALE`.

Sự giống nhau của hai payload không quan trọng. A và B cùng chọn `dom/list` vẫn là hai lượt khác nhau. Không dùng so sánh nội dung để suy quyền sở hữu. Cũng không tuần tự hóa owner để mong khôi phục lại quyền sau tải trang: quyền trong mô hình được tạo theo lifecycle, không phải dữ liệu được đọc từ kho.

### 6.3. Đã bỏ tham chiếu có nghĩa đã xóa sạch RAM không?

Không. Mã đặt `cell.snapshot = null` và bỏ các tham chiếu mà controller quản lý. Nó không kiểm soát bộ nhớ vật lý, bản sao tạm của runtime, công cụ phát triển hay mọi đoạn mã ngoài controller. Fixture chỉ dùng enum tổng hợp chính vì ta không cần nội dung nhạy cảm để chứng minh quyền công bố.

Trong code review, câu đúng là “controller không còn giữ snapshot qua các cell pending của nó”, không phải “không còn byte nào”. Khi một API trả snapshot cho caller, caller có thể giữ bản sao riêng; controller không thể thu hồi object đó bằng cách đổi biến nội bộ. Do đó, thiết kế dữ liệu tối thiểu và giới hạn nơi phát tán quan trọng ngay từ đầu.

Test có thể chứng minh `snapshot().draft === null`, job cũ không ghi và tập job đang quản lý rỗng. Nó không chứng minh không còn một bản sao ở bất kỳ nơi nào khác. Không biến công cụ kiểm tra logic thành một phép đo bí mật của bộ nhớ.

### 6.4. Tại sao cleanup có cả remove và read?

Cổng của mô hình có thể phát lỗi dọn theo kịch bản cố định. Sau một lần `removeItem`, controller hỏi lại đúng khóa. Nếu không xác nhận `null`, khóa vẫn pending. Việc này tạo ra bốn kết quả khác nhau để người học phân biệt:

| Lệnh remove | Đọc kiểm chứng | Kết luận của controller |
| --- | --- | --- |
| Hoàn tất | `null` | Khóa đó đã xác nhận vắng tại cổng mock |
| Ném lỗi | Chưa đọc | Chưa xác nhận, giữ pending |
| Hoàn tất | Ném lỗi | Có thể đã vắng, nhưng chưa xác nhận, giữ pending |
| Hoàn tất | Vẫn có chuỗi | Chưa đạt hợp đồng, giữ pending |

`removeItem` trong một mock không tự đại diện mọi lỗi của API native. Cờ `remove-preview` là lỗi của cổng học tập, không phải lời khẳng định rằng native `Storage.removeItem` có một chế độ lỗi tương ứng. Getter hoặc adapter thực cũng có thể có cách thất bại khác; bài không kết nối adapter đó.

Đọc lại một khóa không tạo transaction với tác nhân khác. Nếu sau này có nhiều tab hoặc nhiều nguồn ghi, cần một thiết kế phối hợp khác. Đặc biệt, không lấy việc “đã đọc thấy null” làm lời bảo đảm rằng khóa sẽ mãi vắng.

### 6.5. Retry chỉ những gì chưa xác nhận

Khi draft dọn được còn preview lỗi, pending chỉ còn preview. Lần retry không mở rộng tới khóa chung. Nó cũng không bắt đầu lại cả lifecycle bằng cách khôi phục draft cũ. Bản ghi cũ không được đọc để dựng view trong phase blocked.

Danh sách pending là dữ liệu điều khiển nhỏ. Snapshot của nó được sao chép trước khi đưa ra ngoài, nên caller thêm một chuỗi vào mảng snapshot không thể khiến controller xóa khóa mới. Đây là một chi tiết thường bị bỏ sót: một “danh sách khóa an toàn” sẽ không còn an toàn về phạm vi nếu view nhận được chính mảng nội bộ rồi sửa nó.

Không có vòng retry tự động trong demo. Người học thay cờ lỗi rồi bấm dọn lại một lần. Cách này làm tiến trình quan sát được và tránh tạo hoạt động lặp không giới hạn. Sản phẩm thật có thể có chính sách retry khác, nhưng cần giới hạn và cơ chế dừng tương ứng.

### 6.6. Lỗi ghi không được tiến `saved`

Trong một lượt active, sửa form không đồng nghĩa đã ghi. `draft` và `saved` được giữ riêng. Khi mock phát `write`, `saveNow()` trả `WRITE_FAILED`, draft đang sửa vẫn tồn tại, còn saved vẫn là lần thành công trước.

Phần này bảo vệ sự trung thực của UI. Nó không phải lý do giữ dữ liệu sau khi người học kết thúc lượt. Sau `end()`, cả draft và saved đều bỏ, dù lần ghi ngay trước đó thất bại. Cần đọc các bất biến theo trạng thái: “giữ draft khi ghi lỗi trong lượt active” và “bỏ draft khi kết thúc lượt” không mâu thuẫn.

### 6.7. Hạn mức lệnh đang giữ là giới hạn mô hình

Controller cho tối đa bốn cell pending, UI chỉ cho giữ một. Điều này ngăn một bài tập nhỏ vô tình trở thành hàng đợi tăng mãi. Nó không phải ước lượng tài nguyên native và không liên quan quota lưu trữ thật.

Một cell được xóa khỏi tập ngay khi chạy, bất kể thành công hay bị từ chối. Sau đó `finally` bỏ snapshot và owner. Nếu lần ghi lỗi, người học có thể sửa nguyên nhân rồi tạo lệnh mới; không tái dùng cell cũ. Một lời gọi thứ hai vào cùng closure trả `USED`, giúp test phát hiện việc vô tình thực thi hai lần.

## 7. Kết nối với ứng dụng trình duyệt mà không suy diễn từ mock

### 7.1. Từ allowlist tới cấu trúc chương trình

Một cổng lưu trữ nên nhận một DTO đã được quyết định, không nhận toàn bộ store UI. Trong mô hình này, controller chỉ dựng bốn field, khóa đích do enum `kind` ánh xạ. View không truyền tên khóa và không có nút “xóa tất cả”.

Khi làm tính năng thực, người đọc code nên tìm được ba chỗ tách biệt:

- Nơi mô tả field nào phục vụ mục đích nào.
- Nơi biến trạng thái dùng trong UI thành bản ghi tối thiểu.
- Nơi thực thi lifecycle và kết thúc quyền của công việc cũ.

Nếu ba việc bị trộn vào một listener dài, test dễ chỉ kiểm đường thành công. Nếu cổng được truyền khắp nơi, một đoạn callback có thể vượt khỏi controller và ghi lại dữ liệu sau khi view đã dọn. Bài dùng một chủ sở hữu để làm trách nhiệm đó nhìn thấy được.

### 7.2. Hủy công việc không thay kiểm tra quyền công bố

Trong ứng dụng bất đồng bộ, hủy công việc đang chạy có thể giúp giảm hoạt động không cần thiết. Nhưng ý định hủy và công việc đã hoàn tất không phải cùng một thời điểm. DOM Standard mô tả `AbortSignal` như tín hiệu về ý định hủy; API quan sát nó có thể không còn tác dụng để hủy nếu việc đã hoàn tất. Xem [WHATWG DOM, aborting activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities).

Demo không dùng `AbortController`, vì không có hoạt động nền thực cần hủy. Nó minh họa một điều bổ sung: dù caller còn có thể gọi callback, quyền công bố phải được kiểm tra ở điểm thích hợp. Nếu thêm async adapter, phải thiết kế lại đường commit và cleanup, không chỉ thêm một `abort()` vào nút kết thúc rồi bỏ điều kiện owner.

Không có lệnh hoàn tác chung cho mọi API. Một thao tác đã được hệ thống khác chấp nhận không thể được đảo ngược chỉ bằng cách đặt `owner = null` trong trang. Đây là ranh giới kiến trúc, không phải ngoại lệ nhỏ có thể bỏ qua trong thông báo UI.

### 7.3. Chỉ dọn điều mình sở hữu

Hai khóa phiên được khai báo cố định. Nếu sản phẩm có nhiều phiên bản schema hoặc nhiều loại kho, hãy lập một danh mục trách nhiệm tương ứng. Danh mục đó cần nói rõ phiên bản nào, tính năng nào, dữ liệu nào dùng chung và điều kiện nào cho phép loại bỏ.

Không dùng sự giống nhau của prefix như quyền xóa mọi khóa trông liên quan. Trong lab, khóa `other-lab:keep` là một vật chứng đơn giản; trong hệ thống thật, tác động không liên quan có thể khó thấy hơn. Cách bảo vệ phù hợp là thu hẹp hợp đồng và kiểm chứng tập thao tác, không chỉ chụp một giao diện trông còn chạy.

Bài không cung cấp công cụ dọn toàn site hoặc xóa tài khoản. Đó là những phạm vi khác. Khi người dùng yêu cầu một hành động rộng hơn, cần xác định rõ những hệ thống liên quan và mức xác nhận; không suy rằng xóa hai khóa JavaScript đã hoàn thành toàn bộ.

### 7.4. Tối thiểu hóa và kỳ vọng của con người

W3C Privacy Principles nêu định hướng giới hạn dữ liệu theo mục tiêu và mong muốn của người dùng, đồng thời nhấn mạnh việc giảm dữ liệu không chỉ dành cho những field vốn được xem là nhạy cảm. Xem [Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization).

Trong bài, ta cụ thể hóa định hướng đó bằng một bảng field, không có lịch sử ngoài lab, không có định danh và một hành động kết thúc dễ quan sát. Các lựa chọn cụ thể là thiết kế của lab. Tài liệu nguyên tắc không tự quyết định thay sản phẩm rằng field nào nên lưu hay thời hạn bao lâu.

Một thông báo hữu ích nói được phạm vi mà không bắt người học giải mã chi tiết nội bộ. Ví dụ, trong lab có thể nói “Lượt đã kết thúc; còn một khóa mô phỏng chưa xác nhận dọn xong”. Không cần in payload hay stack trace để giải thích. Không che lỗi bằng một biểu tượng thành công toàn phần.

## 8. Ma trận kiểm chứng và bằng chứng giới hạn

### 8.1. Những đường đi phải có test

| Ca độc lập | Thao tác chính | Kết quả và vật chứng |
| --- | --- | --- |
| Khởi tạo | Thử bắt đầu trước cleanup | Bị chặn; chưa có owner |
| Ghi hợp lệ | Sửa enum, lưu draft | Bản ghi có đúng bốn field |
| Field thừa | Gửi object thêm một field | `INVALID_CHOICE`, không thêm field vào kho |
| Đổi bản nháp | Giữ lệnh, sửa, chạy | `EDIT_CHANGED`, số lần set không tăng |
| Chủ cũ | Giữ lệnh, kết thúc, bắt đầu, chạy | `STALE`, không tái tạo bản ghi |
| Dọn một phần | Lỗi xóa preview | View trống, chỉ preview pending |
| Không xác nhận được | Remove xong nhưng đọc lỗi | Không báo CLEAN dù raw mock có thể đã vắng |
| Ghi lỗi | Cờ write | Bản cũ và saved không tiến |
| Snapshot sửa từ ngoài | Sửa mảng/object trả về | Controller không đổi |
| Kết thúc nhiều lần | Gọi end khi idle | `ALREADY_IDLE`, không tạo owner mới |
| Dọn lặp | Tắt lỗi rồi retry | Chỉ thử khóa pending |
| Tháo view | Dispose rồi gọi lệnh giữ | `STALE`, không render mới qua listener đã tháo |

Một test chỉ nhìn code trả về có thể bỏ sót tác dụng phụ. Ví dụ, lệnh cũ trả `STALE` nhưng vẫn gọi set trước đó là một lỗi. Vì thế, các ca đối chiếu cả mã và số lần hoặc tập khóa của cổng. Một test chỉ nhìn số lần cũng chưa đủ nếu nó không kiểm đúng bản ghi.

### 8.2. Bộ kiểm thử công bố nằm trong demo

`sessionLesson.runTests()` dùng mock mới cho mỗi nhóm ca. Nó không truy cập DOM, mạng hay storage native. Các assertion kiểm tra nội dung tối thiểu, owner, revision, cleanup pending, tính một lần và snapshot. Có thể gọi sau khi tải demo, hoặc trích script lõi trong một môi trường JavaScript kiểm thử riêng.

Không chỉnh cờ lỗi của lab chính để chạy test, vì như vậy kết quả còn phụ thuộc lịch bấm trước đó. Hàm `fresh()` là một đường cắt quan trọng: mỗi nhóm độc lập có trạng thái xác định, không được hưởng kết quả dọn của nhóm trước.

Con số assertion chỉ mô tả bộ kiểm thử đang công bố, không xếp hạng chất lượng. Một assertion thiếu tác dụng phụ có thể yếu hơn một assertion kiểm đúng bất biến. Đừng tăng số ca bằng cách lặp hàng nghìn bản ghi; bốn khóa cố định đã đủ để nhìn ra lỗi phạm vi trong bài này.

**Bằng chứng thực thi của bản đã lưu:** Node v24.24.0 chạy bộ công bố **57 assertions PASS**, thêm **125 assertions logic độc lập PASS** và **24 assertions DOM/event-shim PASS**. Hai script HTML, năm khối JavaScript lời giải và JSON parse hợp lệ; cả năm lời giải được thực thi. Kiểm tra độc lập bao gồm sáu tổ hợp enum, field ẩn/symbol, data property, job một lần, lượt mới active, cổng remove không đổi dữ liệu, lỗi ghi/đọc, dispose và listener cleanup. Các bẫy truy cập storage native hoặc primitive mạng không bị gọi. Đây là bằng chứng của mô hình, không phải chứng nhận trình duyệt thật.

**Rà soát độc lập Phase 2:** chạy lại đúng script lõi trích từ bản Markdown đã lưu trên Node v24.24.0 cho **57 assertions công bố PASS**, thêm **193 assertions logic/biên độc lập PASS** và **39 assertions DOM/event-shim PASS**. Các ca độc lập kiểm đủ sáu tổ hợp enum, field thừa/ẩn/symbol và accessor không được gọi, hàng đợi bốn cell, revision thay đổi, job một lần, A kết thúc rồi B active, lỗi ghi, dọn một phần, remove không thay dữ liệu và snapshot không sửa được phạm vi. Cả năm lời giải được thực thi; hai script HTML và năm khối JavaScript compile, JSON parse hợp lệ. Bẫy truy cập storage/cookie hoặc primitive mạng được giữ ở **0 lượt gọi**. UI shim kiểm cả nhãn/pending, nút bị khóa, thử lại có chủ động và tháo toàn bộ listener; không chứng nhận focus hoặc công nghệ hỗ trợ. Các đối chiếu độc lập với HTML, Storage, DOM, ECMAScript và W3C Privacy Principles chỉ hỗ trợ diễn giải cơ chế/nguyên tắc; owner, allowlist, cleanup hai khóa và kết quả test vẫn là hợp đồng riêng của lab.

### 8.3. Những gì không được suy từ kết quả Node hoặc shim

- Node chạy được `Map`, JSON và closure không chứng minh vòng đời lưu trữ của một tab.
- DOM shim kiểm listener/nhãn không chứng minh focus, bàn phím, đọc màn hình hay rendering CSS.
- Cờ lỗi của mock không mô phỏng đầy đủ cách trình duyệt từ chối truy cập hoặc xử lý quota.
- Việc không gọi primitive mạng trong test không chứng minh một website lớn không có tác nhân khác gửi dữ liệu.
- `inspect()` là cổng quan sát fixture dành cho test, không phải đường đọc kho native và không phải API nên đưa vào UI sản phẩm.
- Các kiểm tra pending và owner thuộc một controller; không chứng nhận điều phối nhiều tab, worker hoặc thiết bị.
- Kết quả vắng trong mock không đo xóa vật lý, bản sao lưu hoặc sự thu hồi dữ liệu từ các hệ thống bên ngoài.

Bài này chủ động giữ ranh giới hẹp để bằng chứng có nghĩa. Không cần kết nối API thật để làm minh họa thuyết phục hơn. Đổi adapter là một thay đổi thiết kế và chiến lược kiểm thử, không chỉ thay tên hàm.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Kết thúc lượt rồi dữ liệu cũ xuất hiện lại | Callback cũ vẫn có đường ghi | Kiểm owner ở điểm ghi, thu hồi và bỏ snapshot pending |
| Lệnh cũ ghi được khi lượt mới active | Chỉ kiểm phase, không kiểm chủ sở hữu | So danh tính owner trong RAM; test A kết thúc rồi B bắt đầu |
| Tính năng khác mất dữ liệu | Dọn toàn bộ vùng hoặc prefix quá rộng | Danh sách hai khóa cố định, assertion tập remove |
| UI trống nên báo xóa vĩnh viễn | Đồng nhất view với mọi bản sao | Tách ngừng dùng, pending và quan sát ở cổng mock |
| JSON chứa field không định lưu | Spread cả object UI | Dựng DTO từ enum allowlist, từ chối field thừa |
| Lỗi dọn khiến lượt cũ active trở lại | Cleanup chạy trước thu hồi | Thu hồi trước, không rollback owner khi cleanup lỗi |
| Lượt mới đọc bản ghi còn sót | Cho bắt đầu dù pending chưa rỗng | Chặn begin đến khi xác nhận các khóa thuộc phạm vi |
| `saved` hiển thị lựa chọn chưa ghi được | Cập nhật saved trước khi cổng trả kết quả | Chỉ tiến saved sau set thành công trong mock |
| Retry lệnh cũ nhiều lần | Job chưa có trạng thái đã dùng | Cell một lần; tạo job mới cho ý định mới |
| Caller sửa được danh sách khóa dọn | Trả mảng pending nội bộ | Snapshot sao chép; test mutation không đổi controller |
| Log giữ nguyên dữ liệu sau kết thúc | Quan sát phục vụ debug thành một kho phụ | Chỉ hiển thị trạng thái và khóa cố định, không payload |
| Cho rằng sessionStorage tự theo đăng nhập | Nhầm lifecycle nền tảng với nghiệp vụ | Xác định sự kiện kết thúc riêng, không dùng tên API làm chính sách |

Khi sửa lỗi, nên viết một ca khiến bản sửa sai hợp lý nhất bị bắt. Chẳng hạn, nếu bỏ `cell.owner !== owner` mà chỉ giữ phase, ca A→end→B→run phải thất bại. Nếu đổi cleanup sang `clear()`, cổng mock không có phương thức đó và assertion giữ khóa khác phải phát hiện việc mở rộng phạm vi.

Không áp dụng cách “sửa test” bằng cách tự xóa luôn khóa khác trong expected. Chính khóa ngoài phạm vi là vật chứng của hợp đồng. Khi hợp đồng thật sự thay đổi, cần một quyết định có lý do, không chỉ một chỉnh sửa để kết quả chạy qua.

## Bài thực hành

Mỗi bài dùng một mock mới trong RAM. Không thêm dữ liệu cá nhân, không chuyển cổng sang storage thật, không tạo tải lớn và không gọi mạng. Làm phần đề trước rồi mở lời giải. Các kết quả `SAVED_IN_MOCK` và `CLEAN` giữ nguyên phạm vi đã định nghĩa.

### Bài 1. Chứng minh allowlist, không chỉ nhìn chuỗi JSON

Tạo controller mới, dọn, bắt đầu. Thử hai đầu vào: `{topic: "forms", layout: "grid"}` và cùng object có thêm `note: "sample"`. Viết hàm kiểm tra đầu vào hợp lệ được lưu đúng bốn field, đầu vào thừa bị từ chối và không làm tăng số lần set.

**Tiêu chí:** ngoài mã trả về, cần kiểm tập field của JSON và số lần gọi cổng. Không tự bỏ field thừa rồi báo như đã nhận toàn bộ object.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
(() => {
  const L = globalThis.sessionLesson, port = L.makeMock(), c = L.makeController(port);
  const must = (ok, label) => { if (!ok) throw Error(label); };
  c.retryCleanup(); c.begin();
  must(c.edit({topic: "forms", layout: "grid"}).code === "EDITED", "valid");
  must(c.saveNow().code === "SAVED_IN_MOCK", "save");
  const fields = Object.keys(JSON.parse(port.inspect(L.KEYS.draft))).sort();
  must(fields.join() === ["kind", "layout", "schema", "topic"].join(), "four fields");
  const before = port.calls().filter(x => x.op === "set").length;
  must(c.edit({topic: "forms", layout: "grid", note: "sample"}).code === "INVALID_CHOICE", "extra rejected");
  must(port.calls().filter(x => x.op === "set").length === before, "no extra write");
  return "Bài 1 PASS";
})();
```

Validator của lab dành cho object dữ liệu thường do control tạo; nó từ chối field thừa, kể cả field ẩn/symbol, và đòi hai field là data property. Nó không phải bộ xử lý tổng quát cho proxy từ nguồn không tin cậy. Quyền ghi vẫn do controller giữ; kết quả validate không cấp quyền mới.

</details>

### Bài 2. Lượt mới active nhưng lệnh cũ vẫn phải bị từ chối

Giữ một job trong lượt thứ nhất. Kết thúc, bắt đầu lượt thứ hai, rồi gọi job cũ. Kiểm `STALE`, draft mới mặc định và không có thêm lần set do job cũ. Gọi lại cùng job để đối chiếu tính một lần.

**Tiêu chí:** ca kiểm tra phải có lượt mới ở trạng thái active; chỉ thử khi idle chưa đủ để phát hiện lỗi so owner.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
(() => {
  const L = globalThis.sessionLesson, port = L.makeMock(), c = L.makeController(port);
  const must = (ok, label) => { if (!ok) throw Error(label); };
  c.retryCleanup(); c.begin();
  c.edit({topic: "events", layout: "grid"});
  const old = c.prepare().run;
  must(c.end().code === "ENDED", "end");
  must(c.begin().code === "BEGUN", "new turn active");
  const before = port.calls().filter(x => x.op === "set").length;
  must(old().code === "STALE", "old owner");
  must(port.calls().filter(x => x.op === "set").length === before, "no stale write");
  must(c.snapshot().draft.topic === "dom", "new draft");
  must(old().code === "USED", "one shot");
  return "Bài 2 PASS";
})();
```

Lệnh không được “nhận chủ mới” để tiếp tục. Nó biểu diễn ý định tại lúc chuẩn bị, không phải một nút lưu có thể tự gắn vào bất cứ lượt nào đang mở.

</details>

### Bài 3. Dọn lỗi một phần nhưng không khôi phục view cũ

Lưu cả draft và preview. Giữ một job khác, bật lỗi xóa preview rồi kết thúc. Chứng minh draft/saved của view đều null, preview còn pending, lượt mới bị chặn. Tắt lỗi rồi retry; kiểm lần retry chỉ remove preview và giữ nguyên khóa chung lẫn khóa khác.

**Tiêu chí:** có cả bất biến ngừng sử dụng lẫn bất biến phạm vi xóa; không báo đã dọn hết khi vẫn pending.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
(() => {
  const L = globalThis.sessionLesson, port = L.makeMock(), c = L.makeController(port);
  const must = (ok, label) => { if (!ok) throw Error(label); };
  c.retryCleanup(); c.begin(); c.saveNow(); c.saveNow("preview");
  const held = c.prepare().run;
  const shared = port.inspect(L.KEYS.pref), other = port.inspect(L.KEYS.other);
  port.setFault("remove-preview");
  must(c.end().code === "CLEANUP_REQUIRED", "partial outcome");
  must(c.snapshot().draft === null && c.snapshot().saved === null, "view gone");
  must(c.snapshot().pending.join() === L.KEYS.preview, "exact pending");
  must(c.begin().code === "CLEANUP_REQUIRED", "no new turn");
  must(held().code === "STALE", "old job revoked");
  const before = port.calls().length;
  port.setFault("none");
  must(c.retryCleanup().code === "CLEAN", "retry");
  const removes = port.calls().slice(before).filter(x => x.op === "remove");
  must(removes.length === 1 && removes[0].key === L.KEYS.preview, "only pending removed");
  must(port.inspect(L.KEYS.pref) === shared && port.inspect(L.KEYS.other) === other, "outside scope intact");
  return "Bài 3 PASS";
})();
```

Tình trạng còn bản ghi không làm lượt cũ sống lại. Tuy nhiên, cổng mock còn giá trị nghĩa là chưa được nói “đã xác nhận vắng”. Cả hai thông tin phải cùng đúng trong thông báo và test.

</details>

### Bài 4. Không xác nhận được khác với chưa thực hiện

Bật lỗi đọc trước khi kết thúc một lượt đã lưu. Trong mock này, `removeItem` vẫn có thể thành công, nhưng `getItem` ném lỗi. Viết ca kiểm tra cho thấy raw fixture đã vắng mà controller vẫn giữ pending. Sau khi tắt lỗi, dọn/kiểm tra lại rồi mới cho bắt đầu.

**Tiêu chí:** không dùng `inspect()` để làm controller “bỏ qua” lỗi đọc. `inspect()` chỉ dùng như vật chứng trong test, không tham gia quyết định nghiệp vụ.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
(() => {
  const L = globalThis.sessionLesson, port = L.makeMock(), c = L.makeController(port);
  const must = (ok, label) => { if (!ok) throw Error(label); };
  c.retryCleanup(); c.begin(); c.saveNow();
  port.setFault("read");
  must(c.end().code === "CLEANUP_REQUIRED", "uncertain");
  must(port.inspect(L.KEYS.draft) === null, "mock deletion occurred");
  must(c.snapshot().pending.length === 2, "not confirmed by operational port");
  must(c.begin().code === "CLEANUP_REQUIRED", "no shortcut");
  port.setFault("none");
  must(c.retryCleanup().code === "CLEAN", "now confirmed");
  must(c.begin().code === "BEGUN", "new turn after confirmation");
  return "Bài 4 PASS";
})();
```

Ở sản phẩm thật, một đường chẩn đoán có thể không sẵn có hoặc không có quyền cao hơn. Không xây giao diện thành công dựa trên một phép kiểm mà thành phần vận hành không thực hiện được.

</details>

### Bài 5. Chọn chính sách mới mà không âm thầm đổi phạm vi

Một người review đề xuất: “Kết thúc lượt thì xóa cả mật độ chung cho chắc”. Hãy viết một test diễn đạt **hợp đồng hiện tại** là mật độ còn nguyên, và một bảng quyết định ngắn cho biết cần thay gì nếu sản phẩm thật muốn reset mật độ. Không sửa core của lab cho bài này.

**Tiêu chí:** phân biệt thay đổi yêu cầu sản phẩm với sửa lỗi kỹ thuật. Không dùng đề xuất đó để xóa khóa khác hoặc truy cập kho thật.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
(() => {
  const L = globalThis.sessionLesson, port = L.makeMock(), c = L.makeController(port);
  const must = (ok, label) => { if (!ok) throw Error(label); };
  c.retryCleanup(); c.begin();
  must(c.setPreference("compact").code === "PREFERENCE_SAVED_IN_MOCK", "explicit preference");
  const expected = port.inspect(L.KEYS.pref);
  c.end();
  must(port.inspect(L.KEYS.pref) === expected, "shared preference retained by current contract");
  must(!port.calls().some(x => x.op === "remove" && x.key === L.KEYS.pref), "not in turn cleanup");
  must(port.inspect(L.KEYS.other) === "keep-me", "other feature intact");
  return "Bài 5 PASS";
})();
```

| Nếu yêu cầu thay đổi | Việc cần làm rõ trước khi sửa |
| --- | --- |
| Mật độ thuộc người đang dùng, không dùng chung | Đổi bảng vòng đời và nhãn UI để phản ánh kỳ vọng |
| Chỉ reset theo một hành động riêng | Tách ý định reset cài đặt khỏi kết thúc lượt |
| Muốn thêm mật độ vào cleanup của tính năng | Xác định quyền sở hữu khóa, thêm test và kết quả lỗi tương ứng |
| Có khóa của tính năng khác | Không tự đưa vào phạm vi chỉ vì đang dọn “cho chắc” |

Không có một chính sách giữ/xóa đúng cho mọi sản phẩm. Điều cần giữ là quyết định phải rõ, có phạm vi và kiểm chứng được, thay vì mở rộng tác động âm thầm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `phase === active` không đủ để cho một job đã giữ từ lượt trước được ghi?
2. Trong demo, đâu là dữ liệu được tuần tự hóa và đâu là quyền chỉ có trong RAM?
3. Nếu xóa một khóa thành công nhưng đọc kiểm chứng thất bại, vì sao vẫn giữ khóa đó trong pending?
4. Tại sao có thể giữ draft khi ghi lỗi nhưng lại bỏ draft ngay khi kết thúc lượt?
5. Tại sao sửa object từ `snapshot()` không được phép thay đổi phạm vi cleanup?
6. Kết quả `CLEAN` trong lab không chứng minh được những điều gì ở trình duyệt hoặc hệ thống thực?

<details>
<summary>Mở đáp án và giải thích Câu 1–6</summary>

1. Một lượt mới cũng có thể đang active. Job cũ phải thuộc đúng owner hiện tại và đúng revision, không chỉ nhìn một nhãn trạng thái giống nhau.
2. Bản ghi chỉ có schema, kind và hai enum của mục đích cụ thể. Owner, cell pending và quyền chạy job thuộc controller, không được tái tạo từ JSON.
3. Controller chỉ được công bố điều cổng vận hành xác nhận. Việc test có đường `inspect` không làm thay đổi mức bằng chứng mà controller nhận được. Pending biểu diễn sự chưa xác nhận, không khẳng định remove chắc chắn chưa làm gì.
4. Khi vẫn active, giữ draft giúp người học quyết định tiếp sau lỗi ghi. Khi kết thúc, ý định là chấm dứt lượt; giữ quyền hiển thị hoặc ghi cũ vì một lỗi dọn sẽ làm sai ý định đó.
5. Caller cần dữ liệu để render, không được nhận quyền thay danh sách khóa nội bộ. Vì thế snapshot sao chép mảng/object, và test mutation phải chứng minh không có thay đổi ngầm.
6. Nó không đo xóa vật lý, không xóa bản sao ngoài phạm vi, không phối hợp mọi tab/tác nhân, không xác nhận trạng thái tài khoản hay máy chủ và không ngăn một hệ thống khác ghi dữ liệu về sau. Nó chỉ xác nhận những khóa pending đang vắng tại cổng mock ở checkpoint đã định nghĩa.

</details>

## Checklist trước khi xuất bản

- [ ] Có bảng mục đích, field, dạng dữ liệu, vòng đời và hành động kết thúc cho từng loại dữ liệu.
- [ ] Dữ liệu không cần cho bài toán bị loại từ đầu, không giữ cả object rồi cố dọn vài field về sau.
- [ ] Không có định danh, bí mật hoặc văn bản tự do trong payload; trace kiểm thử chỉ có op/khóa cố định, không chứa nội dung phiên.
- [ ] Phân biệt phiên nghiệp vụ, vòng đời tab và xác thực, không dùng một cờ UI thay quyền của hệ thống khác.
- [ ] Quyền công bố của công việc cũ bị thu hồi trước khi cleanup có thể thất bại.
- [ ] Có ca A kết thúc, B bắt đầu, job A chạy và không gọi set.
- [ ] Lệnh một lần và snapshot revision được kiểm tra; không ghi snapshot cũ như thể là lựa chọn mới.
- [ ] Tập khóa cleanup cố định, có assertion giữ nguyên khóa chung và khóa không thuộc phạm vi.
- [ ] View chính bỏ dữ liệu lượt cũ khi kết thúc; log và bảng chẩn đoán không trở thành kho phụ chứa payload.
- [ ] Pending thể hiện cả lỗi dọn lẫn việc chưa xác nhận được, không bị che bằng thông báo thành công toàn phần.
- [ ] Kết quả Node, mock và DOM shim được ghi tách khỏi hành vi native browser, lưu trữ, nhiều tab, bàn phím và AT.
- [ ] Không dùng kết quả vắng trong mock để hứa xóa vĩnh viễn, đăng xuất mọi nơi hoặc thu hồi mọi bản sao.

## Tổng kết

Điểm bắt đầu của một thiết kế lưu trữ tốt không phải tên API, mà là hợp đồng dữ liệu. Trong lab này, hai enum đủ phục vụ mục đích, hai khóa đủ cho dữ liệu lượt và một owner RAM đủ để kiểm quyền trong phạm vi một controller. Khi lượt kết thúc, quyền bị thu hồi trước; cleanup có phạm vi chạy sau và giữ phần chưa xác nhận ở trạng thái rõ ràng.

Hai sai lầm đối lập đều tránh được bằng cách tách trách nhiệm: không giữ quyền cũ vì dọn lỗi, và không dọn cả kho vì muốn trông có vẻ chắc chắn. Một giao diện trung thực nói được cái gì đã dừng, cái gì đã xác nhận vắng và cái gì nằm ngoài bằng chứng. Đó là điều các test cần bảo vệ, không chỉ một chuỗi thông báo thành công.

## Tài liệu tham khảo

Nguồn chuẩn được đối chiếu khi soạn ngày **17/12/2026**. Các quyết định allowlist, owner, pending và fixture là thiết kế học tập của bài, không phải thuật toán chuẩn được sao chép nguyên trạng. Không có trích dẫn dài hoặc ví dụ có dữ liệu thực.

1. [WHATWG HTML, Web storage](https://html.spec.whatwg.org/multipage/webstorage.html): cơ chế cặp tên–giá trị, thao tác một khóa/toàn map và giới hạn giả định phối hợp.
2. [WHATWG Storage, Management](https://storage.spec.whatwg.org/#management): bối cảnh quản lý vùng lưu trữ và vòng đời session, không đồng nhất với lượt nghiệp vụ.
3. [W3C Privacy Principles, Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization): định hướng giảm dữ liệu theo mục tiêu và mong muốn của người dùng; không phải tư vấn pháp lý.
4. [ECMAScript, JSON.stringify](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.stringify): biểu diễn object thành JSON, không tự quyết định mục đích hay quyền lưu.
5. [WHATWG DOM, Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): phân biệt tín hiệu hủy với việc mọi công việc đã được hoàn tác.
