# File System Access API, quyền người dùng và cách thay thế

> **Trọng tâm bài học:** Tách dữ liệu `File`, handle, quyền hiện tại và kết quả ghi đã hoàn tất để giao diện không hứa quá bằng chứng. **Nguyên tắc cốt lõi:** Chỉ tiếp tục theo hành động chủ động và quyền tối thiểu của người dùng, giữ bản nháp khi thất bại, và ghi nhận đúng snapshot đã được chốt thay vì nội dung mới gõ.

## Mục tiêu học tập

1. Phân biệt `File`, file handle, picker của `Window` và vùng lưu trữ riêng của origin.
2. Thiết kế luồng thao tác có mục đích rõ, quyền tối thiểu và điểm dừng khi người dùng hủy hoặc từ chối.
3. Tách kiểm tra quyền hiện tại khỏi yêu cầu quyền bằng một hành động riêng của người dùng.
4. Quản lý bản nháp, bản đã chốt và chỉnh sửa phát sinh trong lúc thao tác bất đồng bộ đang chạy.
5. Chọn đường thay thế bằng nhập tệp/xuất bản sao mà không hứa khả năng ghi đè tương đương.
6. Viết kiểm thử bằng mock có giới hạn, đồng thời chỉ rõ các hành vi trình duyệt mà mock không chứng minh được.

## 1. Bài toán: sửa một ghi chú, không xin cả ổ đĩa

Một trang học JavaScript muốn người học mở một ghi chú, sửa vài dòng rồi chủ động lưu. Điều khó không chỉ là chuyển chuỗi thành byte. Giao diện phải trả lời đúng bốn câu hỏi: **người dùng đã chọn gì, ứng dụng đang được phép làm gì, bản nào đang được chỉnh sửa và thao tác nào thực sự hoàn tất?**

Trong module `JAVASCRIPT_BROWSER_PLATFORM`, đây là điểm nối giữa sự kiện nút bấm, Promise, trạng thái DOM và dữ liệu cục bộ. Bài học không xây trình quản lý tệp. Ta thiết kế một trình soạn thảo **mô phỏng** với một ghi chú tổng hợp rất nhỏ, qua đó quan sát các nhánh chọn, hủy, từ chối quyền và lỗi lưu mà không đụng vào tài liệu trên thiết bị.

**Ranh giới thực hành:** toàn bộ mã chạy trong bài chỉ dùng handle và picker tự tạo trong bộ nhớ. Không mở hộp thoại hệ điều hành, không đọc tệp của người học, không ghi đĩa, không duyệt thư mục, không nhập đường dẫn tuyệt đối, không gọi mạng và không tìm cách vượt quyền. Tải lại trang sẽ mất toàn bộ dữ liệu giả lập. Từ “lưu” trong demo luôn có nghĩa **chốt chuỗi vào đối tượng bộ nhớ**, không phải lưu tệp thật.

Sau bài học, người học cần tự giải thích được tại sao “đã chọn nơi lưu”, “đã có quyền ghi”, “đã gửi dữ liệu vào stream” và “đã đóng stream thành công” không phải một trạng thái duy nhất. Một thông báo màu xanh không được chạy trước bằng chứng mà nó mô tả.

### 1.1. Kiến thức nên có

Cần đọc được hàm `async`, `try/catch/finally`, closure, `Blob`/`File`, `textContent` và `addEventListener`. Không cần quyền truy cập tệp thật để học hoặc chạy ví dụ này. Nếu chưa quen Promise, hãy đọc mỗi `await` như một điểm có thể nhường lượt cho tương tác khác hoặc phát sinh lỗi, không phải một dòng luôn thành công.

## 2. Bốn đường làm việc với dữ liệu không thể đánh đồng

### 2.1. Tên giống nhau không có nghĩa cùng phạm vi quyền

`File` là dữ liệu đọc được kèm metadata, không phải giấy phép ghi lại nơi nó bắt nguồn. File handle là một tham chiếu do API cấp; ứng dụng không biến một chuỗi tên tùy ý thành quyền truy cập. Với ví dụ tổng hợp trong bài, `new File(...)` chỉ gói các byte do chính chương trình tạo ra. Nó không mở một tệp trùng tên trên thiết bị. Xem định nghĩa gốc trong [W3C File API](https://w3c.github.io/FileAPI/#file-section).

| Đường sử dụng | Vai trò trong thiết kế sản phẩm | Điều giao diện không nên ngụ ý |
| --- | --- | --- |
| Người dùng chọn bằng `input type="file"` | Nhập dữ liệu để xem hoặc tạo một bản nháp | Đã được quyền ghi đè tệp nguồn |
| Picker tệp của `Window` | Người dùng chủ động cấp một handle trong trình duyệt có hỗ trợ | Có thể truy cập một đường dẫn bất kỳ |
| Xuất qua download | Đưa ra một bản sao cho người dùng quản lý | Trang biết chắc vị trí cuối cùng hoặc đã ghi đè đúng tệp cũ |
| OPFS | Dữ liệu làm việc riêng của ứng dụng theo origin | Đây là thư mục Documents do người dùng chọn |

Bảng trên là cách chia trách nhiệm cho sản phẩm, không phải lời cam kết rằng bốn đường có cùng mức hỗ trợ. Một ứng dụng có thể chỉ cần hai nút “Nhập bản sao” và “Xuất bản sao”; thêm picker không mặc nhiên làm trải nghiệm tốt hơn nếu người dùng không cần ghi lại cùng tài liệu.

### 2.2. Picker và OPFS là hai lối vào khác nhau

File System Standard định nghĩa các handle và vùng hệ thống tệp theo bucket; `navigator.storage.getDirectory()` là lối vào vùng riêng của origin, thường gọi OPFS. Vùng này không phải quyền tùy ý vào thư mục cá nhân. Vì vậy, có `getDirectory` không suy ra có `showOpenFilePicker`, và ngược lại. [WHATWG File System](https://fs.spec.whatwg.org/).

Dữ liệu ứng dụng cất riêng vẫn cần kế hoạch giữ dữ liệu, xuất bản sao và xử lý thất bại. Dung lượng là hữu hạn; chính sách quota, lưu trữ bền vững và xóa dữ liệu do trình duyệt/người dùng quản lý. Không dùng câu “đã lưu vĩnh viễn” cho một bản nháp chỉ tồn tại trong vùng lưu của site. [WHATWG Storage](https://storage.spec.whatwg.org/).

Trong thiết kế giả lập của ta, dữ liệu thậm chí chưa vào OPFS: nó chỉ là một chuỗi trong closure. Đây là mức bảo đảm thấp hơn cả lưu trữ của site. Nhãn “bộ nhớ” phải xuất hiện ngay cạnh thao tác và kết quả, thay vì giấu trong phần chân trang.

### 2.3. Lựa chọn đường đi theo nhu cầu

Trước khi dùng một API mạnh, hãy viết câu yêu cầu không chứa tên API:

- “Xem nội dung một ghi chú do tôi chọn”: một luồng nhập bản sao có thể đủ.
- “Chỉnh sửa và lưu lại tài liệu tôi đã chọn”: cân nhắc handle, quyền và khả năng hỗ trợ thực tế.
- “Giữ bản nháp của ứng dụng giữa các lần mở”: cân nhắc lưu trữ theo origin, kèm chính sách khôi phục/xuất.
- “Đưa một bản kết quả ra ngoài ứng dụng”: cân nhắc xuất bản sao theo một thao tác riêng.

Đừng đổi nhu cầu đầu tiên thành “hãy cho tôi truy cập một thư mục” chỉ vì thư viện có ví dụ thư mục. Trong bài này, một ghi chú tổng hợp duy nhất đã đủ tạo mọi tình huống cần học; không có lý do thêm duyệt thư mục.

## 3. Những điều cần biết về API thật, trước khi mô phỏng

### 3.1. Các mốc chuẩn không phải kết quả kiểm thử trên máy của bạn

Phần mở rộng File System Access của WICG là dự thảo cộng đồng, không phải W3C Recommendation. Picker cần ngữ cảnh phù hợp và kích hoạt người dùng tạm thời; hủy chọn có thể được phản ánh bằng `AbortError`. Handle được trả về không phải nội dung đã lưu. Đáng chú ý, dự thảo `showSaveFilePicker()` hiện mô tả việc tạo mục rỗng hoặc làm rỗng mục đã chọn trước khi trả về. Không áp dụng kết luận “chưa close thì chưa có thay đổi” của writable stream cho mọi tác động của picker. [WICG File System Access](https://wicg.github.io/file-system-access/).

Đó là lý do bài không dùng picker thật để minh họa một ca thất bại. Muốn thử bản triển khai thực, cần một kế hoạch riêng với tệp dùng thử không có giá trị và đối chiếu đúng phiên bản trình duyệt. Đừng dùng tài liệu cá nhân để “xem thử có bị đổi không”.

### 3.2. Kiểm tra khả năng theo đúng thao tác

Tại lần đối chiếu tài liệu ngày **17-12-2026**, trang tài liệu của `showOpenFilePicker()` và `showSaveFilePicker()` vẫn ghi khả năng hỗ trợ hạn chế. Không suy ra hỗ trợ picker từ việc trình duyệt có `FileSystemFileHandle` hoặc từ nhãn hỗ trợ của `createWritable()`. Secure context là điều kiện riêng, không phải phép cấp quyền. [MDN: showOpenFilePicker](https://developer.mozilla.org/en-US/docs/Web/API/Window/showOpenFilePicker), [MDN: showSaveFilePicker](https://developer.mozilla.org/en-US/docs/Web/API/Window/showSaveFilePicker).

Đoạn sau **chỉ kiểm tra sự hiện diện**, không gọi picker, không mở tệp và không xin quyền. Nó là một ví dụ độc lập, không phải một phần của demo mô phỏng:

```js
function inspectCapabilities(scope) {
  return Object.freeze({
    secure: scope.isSecureContext === true,
    openPicker: typeof scope.showOpenFilePicker === "function",
    savePicker: typeof scope.showSaveFilePicker === "function",
    opfs: typeof scope.navigator?.storage?.getDirectory === "function"
  });
}

const sampleCapabilities = inspectCapabilities({
  isSecureContext: true,
  navigator: { storage: {} }
});
console.log(sampleCapabilities);
// { secure: true, openPicker: false, savePicker: false, opfs: false }
```

Điểm cần rèn là **không gọi thử một thao tác có ảnh hưởng chỉ để phát hiện hỗ trợ**. Kết quả `true` ở bảng trên vẫn không bảo đảm picker sẽ thành công: hoàn cảnh nhúng, chính sách và quyết định của người dùng còn có thể khiến thao tác bị từ chối. Hiển thị đường thay thế tử tế hơn là lặp lại một hộp thoại thất bại.

### 3.3. Tách ba câu hỏi về quyền

- `queryPermission(...)` hỏi trạng thái hiện tại; nó không thay việc xin quyền bằng một lời giải thích và hành động riêng. Một handle nhớ từ trước không cho phép giao diện bỏ kiểm tra. [MDN: queryPermission](https://developer.mozilla.org/en-US/docs/Web/API/FileSystemHandle/queryPermission).
- `requestPermission(...)` là yêu cầu quyền và có các ràng buộc ngữ cảnh/kích hoạt người dùng. Với bài này, ta chỉ xét chế độ đọc và đọc-ghi, không suy rộng sang mọi biến thể mới. Chỉ `granted` mới cho phép đi tiếp trong mô hình; `prompt` không có nghĩa “coi như đồng ý”. [MDN: requestPermission](https://developer.mozilla.org/en-US/docs/Web/API/FileSystemHandle/requestPermission).
- Kể cả sau khi đã có quyền, thao tác tiếp theo vẫn có thể thất bại. Chính sách sản phẩm của ta là giữ bản nháp khi có lỗi, không tự xin lại quyền trong một vòng lặp.

Bảng sau là **chính sách của demo**, không phải bảng chuyển trạng thái bắt buộc của trình duyệt:

| Trạng thái mô phỏng | Cho xem ghi chú tổng hợp? | Cho nút “Xin quyền ghi mô phỏng”? | Cho chốt bản nháp? |
| --- | --- | --- | --- |
| Chưa chọn | Không có ghi chú | Không | Không |
| Đã chọn, quyền ghi `prompt` | Có | Có, do người học bấm | Không |
| Đã chọn, quyền ghi `granted` | Có | Không cần hỏi lại | Có thể thử; vẫn phải xử lý lỗi |
| Đã chọn, quyền ghi `denied` | Có | Không tự hỏi lặp | Không |
| Người học chọn “Quên bản mô phỏng” | Xóa khỏi trạng thái demo | Không | Không |

“Quên” ở đây chỉ bỏ tham chiếu trong chương trình. Nó **không** chứng minh quyền trong cài đặt trình duyệt đã được thu hồi, và không xóa tệp thật nào. Tên nút không được là “Thu hồi mọi quyền hệ điều hành”.

### 3.4. Tách chọn, ghi và hoàn tất

Với writable file stream, các thay đổi qua stream được phản ánh vào tệp sau khi stream đóng thành công; `createWritable()` và `write()` không đồng nghĩa thao tác đã hoàn tất. Đây không phải bảo đảm sao lưu, đồng bộ nhiều ứng dụng hay độ bền phần cứng. [MDN: createWritable](https://developer.mozilla.org/en-US/docs/Web/API/FileSystemFileHandle/createWritable).

Trong mô hình bên dưới, ta chủ động định nghĩa một quy tắc đơn giản: `write` chỉ nhận một chuỗi vào vùng tạm trong RAM; `close` thành công mới thay chuỗi đã chốt; `abort` bỏ vùng tạm. Quy tắc đó phục vụ kiểm thử logic của bài, **không mô phỏng đầy đủ** khóa, lỗi hệ điều hành, tác động picker hay mọi chi tiết stream thật.

## 4. Hợp đồng của ứng dụng mẫu

### 4.1. Dữ liệu, giới hạn và điều không làm

Demo chỉ có một tên tổng hợp `ghi-chu-mau.txt` và chuỗi ban đầu `Ghi chú mẫu.\n`. Người học có thể sửa bản nháp ngắn, tối đa 160 đơn vị UTF-16 của điều khiển và tối đa 256 byte UTF-8 theo kiểm tra ứng dụng. Hai giới hạn không phải cùng đơn vị: một chuỗi nhiều dấu/emoji có thể chạm giới hạn byte trước khi chạm `maxlength`.

Ta dùng `TextEncoder` để áp cùng quy tắc byte ở controller và mock. Giới hạn này là hợp đồng sư phạm giúp ca thử nhỏ và dễ đối chiếu, không phải giới hạn API thật. Demo không phân tích định dạng phức tạp, không tải nội dung HTML từ tệp và không thực thi bản nháp. Khi hiển thị, chuỗi đi vào `textContent` hoặc `value`, không đi vào `innerHTML`.

Các ca giả lập được chọn từ một tập cố định:

| Mã ca | Kết quả được lập trình trước | Điều cần quan sát |
| --- | --- | --- |
| `allow` | Chọn được, yêu cầu ghi được cấp | Luồng bình thường |
| `deny` | Chọn được, yêu cầu ghi bị từ chối | Bản nháp vẫn còn; không hỏi lặp |
| `cancel` | Picker giả phát sinh `AbortError` | Không có handle mới |
| `read-fail` | Có handle giả nhưng lấy dữ liệu thất bại | Không thay tài liệu đang làm việc |
| `write-fail` | Vùng tạm từ chối dữ liệu | Không báo đã chốt |
| `close-fail` | Chốt vùng tạm thất bại | Không đánh dấu sạch bản nháp |
| `unsupported` | Không cung cấp picker giả | Hướng dẫn nhập/xuất bản sao, không thử vượt |

Không ca nào kết nối vào `window.showOpenFilePicker`, `window.showSaveFilePicker`, `navigator.storage.getDirectory`, input tệp hoặc cơ chế tải xuống. Vì thế, chọn `allow` không cấp quyền thật, chọn `deny` không thay cài đặt trình duyệt, và chọn `close-fail` không gây lỗi tệp thật.

### 4.2. Các bất biến cần bảo vệ

1. Không có handle thì không có thao tác xin quyền hoặc lưu.
2. Hủy/từ chối không tự đổi thành một lượt thử mới.
3. Một thời điểm chỉ có một thao tác mở, xin quyền hoặc chốt đang chạy.
4. Bản nháp chỉ được coi sạch khi bằng bản **đã chốt thành công**, không phải bản vừa định gửi.
5. Lỗi giữ nguyên bản nháp; thông báo phải nói bước nào chưa hoàn tất.
6. Người học được gõ tiếp khi đang chốt, nhưng phần vừa gõ không bị mạo nhận đã lưu. Khi đang thay tài liệu, khóa nhận chỉnh sửa để không ghi đè một bản nháp mới phát sinh.
7. Quên/chọn mới bị chặn khi đang bận; chọn mới còn bị chặn khi có sửa chưa chốt.
8. Những gì hiện trên UI chỉ mô tả dữ liệu bộ nhớ mà controller biết.

```mermaid
flowchart TD
    A[Chưa có ghi chú] -->|Bấm chọn ca mô phỏng| B[Picker giả]
    B -->|Hủy hoặc lỗi| A
    B -->|Đọc dữ liệu tổng hợp thành công| C[Đã chọn: quyền ghi prompt]
    C -->|Bấm xin quyền mô phỏng| D{Quyết định trong fixture}
    D -->|denied| E[Giữ bản nháp và dừng]
    D -->|granted| F[Cho thử chốt]
    F -->|Sửa bản nháp| G[Bản nháp khác bản đã chốt]
    G -->|Bấm chốt| H[Chụp snapshot]
    H --> I[Kiểm tra quyền hiện tại]
    I -->|Không granted| E
    I -->|granted| J[Ghi vào vùng tạm RAM]
    J --> K{Close giả thành công?}
    K -->|Không| L[Giữ bản nháp: chưa chốt]
    K -->|Có| M[Cập nhật bản đã chốt bằng snapshot]
    M --> N{Có gõ tiếp trong lúc chốt?}
    N -->|Có nội dung khác| G
    N -->|Không| F
```

Sơ đồ là quy trình ứng dụng của ta. Không lấy nó làm sơ đồ quyền nội bộ của trình duyệt. Nhánh `read-fail` khi đã có tài liệu sạch cũng phải giữ tài liệu cũ; hình vẽ rút gọn về điểm bắt đầu để nhấn mạnh “không nhận handle mới”. Mã bên dưới giữ nguyên trạng thái cũ trên mọi lỗi mở.

## 5. Sản phẩm mẫu: trình soạn thảo hoàn chỉnh chỉ mô phỏng trong RAM

### 5.1. Cách chạy và đối chiếu

Sao chép nguyên khối HTML vào một tài liệu thử riêng nếu bạn muốn xem UI. Trang không cần thư viện hay mạng. Banner đầu trang nói rõ chế độ mô phỏng. Thử lần lượt:

1. Chọn `allow`, bấm chọn, sửa vài chữ, xin quyền rồi chốt. Dòng kết quả phải có chữ “bộ nhớ”.
2. Quên, chọn `deny`, sửa và xin quyền. Việc chốt phải dừng, bản nháp không mất.
3. Quên, chọn `cancel`. Không xuất hiện tên ghi chú mới.
4. Với `write-fail` hoặc `close-fail`, xin quyền rồi chốt. Bản đã chốt vẫn là chuỗi ban đầu của mock; bản nháp còn cần lưu.
5. Bấm chạy kiểm thử. Kết quả là kiểm thử mô hình, không phải kiểm thử picker hay hệ thống tệp của trình duyệt.

Không đổi tên các hàm giả thành API thật để chạy trên tệp của bạn. Một adapter thật là phạm vi khác, đòi hỏi đánh giá quyền, khả năng hỗ trợ, xử lý lỗi và kiểm thử riêng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ghi chú mô phỏng trong bộ nhớ</title>
  <style>
    body { max-width: 52rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #162335; }
    .notice { background: #fff6d8; border: 2px solid #946600;
      padding: 1rem; }
    label { display: block; margin-top: 1rem; }
    textarea, select { font: inherit; max-width: 100%; }
    textarea { display: block; width: 100%; box-sizing: border-box; }
    button { font: inherit; margin: .5rem .4rem .5rem 0; }
    :focus-visible { outline: 3px solid #0758a5; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #edf2f7; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Ghi chú mô phỏng trong bộ nhớ</h1>
  <p class="notice">Không truy cập tệp thật. Không ghi đĩa, không tải xuống,
    không gọi mạng. Mọi quyền và kết quả ở đây đều do fixture mô phỏng.</p>
  <label for="scenario">Ca mô phỏng cho lượt chọn tiếp theo</label>
  <select id="scenario">
    <option value="allow">Cấp quyền khi được hỏi</option>
    <option value="deny">Từ chối quyền khi được hỏi</option>
    <option value="cancel">Hủy chọn</option>
    <option value="read-fail">Lỗi đọc dữ liệu tổng hợp</option>
    <option value="write-fail">Lỗi vùng tạm trong RAM</option>
    <option value="close-fail">Lỗi chốt trong RAM</option>
    <option value="unsupported">Không có picker mô phỏng</option>
  </select>
  <div>
    <button id="open" type="button">Chọn ghi chú mô phỏng</button>
    <button id="permit" type="button">Xin quyền ghi mô phỏng</button>
    <button id="save" type="button">Chốt bản nháp vào bộ nhớ</button>
    <button id="forget" type="button">Quên bản mô phỏng</button>
  </div>
  <label for="draft">Bản nháp ngắn, tối đa 256 byte UTF-8</label>
  <textarea id="draft" rows="5" maxlength="160"
    aria-describedby="scope"></textarea>
  <p id="scope">Chỉ sửa chuỗi tổng hợp. Tải lại trang sẽ mất dữ liệu.</p>
  <p id="status" role="status" aria-live="polite"></p>
  <h2>Trạng thái ứng dụng biết</h2>
  <pre id="snapshot"></pre>
  <button id="test" type="button">Chạy kiểm thử mô hình</button>
  <pre id="tests" role="status" aria-live="polite"></pre>
  <script>
  "use strict";

  const INITIAL = "Ghi chú mẫu.\n";
  const MAX_BYTES = 256;
  const encoder = new TextEncoder();
  const SCENARIOS = new Set([
    "allow", "deny", "cancel", "read-fail",
    "write-fail", "close-fail", "unsupported"
  ]);

  function fixtureError(name, message) {
    return new DOMException(message, name);
  }

  function validateDraft(text) {
    if (typeof text !== "string") {
      throw new TypeError("Bản nháp phải là chuỗi.");
    }
    if (encoder.encode(text).byteLength > MAX_BYTES) {
      throw new RangeError("Bản nháp vượt 256 byte UTF-8.");
    }
    return text;
  }

  // Đây là mock có giao diện nhỏ, không phải FileSystemFileHandle native.
  function makeMemoryHandle(options = {}) {
    let committed = INITIAL;
    let writePermission = options.permission ?? "prompt";
    let locked = false;
    const decision = options.decision ?? "granted";
    const failAt = options.failAt ?? "none";
    const pauseClose = options.pauseClose ?? (() => Promise.resolve());
    const stats = { queries: 0, requests: 0, writers: 0,
      writes: 0, closes: 0, aborts: 0 };

    function checkMode(mode) {
      if (mode !== "read" && mode !== "readwrite") {
        throw new TypeError("Mock chỉ xét read và readwrite.");
      }
    }

    const handle = {
      kind: "file",
      name: "ghi-chu-mau.txt",
      async queryPermission({ mode = "read" } = {}) {
        checkMode(mode);
        stats.queries += 1;
        return mode === "read" ? "granted" : writePermission;
      },
      async requestPermission({ mode = "read" } = {}) {
        checkMode(mode);
        stats.requests += 1;
        if (mode === "read") return "granted";
        if (writePermission === "prompt") writePermission = decision;
        return writePermission;
      },
      async getFile() {
        if (failAt === "read") {
          throw fixtureError("NotReadableError", "Lỗi đọc mô phỏng.");
        }
        return new File([committed], handle.name, {
          type: "text/plain", lastModified: 0
        });
      },
      async createWritable() {
        if (writePermission !== "granted") {
          throw fixtureError("NotAllowedError", "Chưa có quyền ghi mô phỏng.");
        }
        if (locked) {
          throw fixtureError("NoModificationAllowedError", "Mock đang có writer.");
        }
        locked = true;
        stats.writers += 1;
        let stage = "";
        let ended = false;
        return {
          async write(text) {
            if (ended) throw new TypeError("Writer mô phỏng đã kết thúc.");
            if (writePermission !== "granted") {
              throw fixtureError("NotAllowedError", "Quyền giả đã thay đổi.");
            }
            stats.writes += 1;
            if (failAt === "write") {
              throw fixtureError("QuotaExceededError", "Vùng tạm giả từ chối.");
            }
            stage = validateDraft(text);
          },
          async close() {
            if (ended) throw new TypeError("Writer mô phỏng đã kết thúc.");
            stats.closes += 1;
            await pauseClose();
            if (failAt === "close") {
              throw fixtureError("UnknownError", "Chốt mô phỏng thất bại.");
            }
            if (writePermission !== "granted") {
              throw fixtureError("NotAllowedError", "Quyền giả không còn.");
            }
            committed = stage;
            ended = true;
            locked = false;
          },
          async abort() {
            if (!ended) {
              stats.aborts += 1;
              stage = "";
              ended = true;
              locked = false;
            }
          }
        };
      },
      // Chỉ phục vụ quan sát fixture, không phải API native.
      inspect() {
        return { committed, writePermission, locked, stats: { ...stats } };
      },
      simulateRevocationForTest() { writePermission = "denied"; }
    };
    return Object.freeze(handle);
  }

  // Không tra window, không chọn hoặc tạo tệp thật.
  async function pickMemoryNote(scenario) {
    if (!SCENARIOS.has(scenario)) throw new TypeError("Ca không hợp lệ.");
    if (scenario === "cancel") {
      throw fixtureError("AbortError", "Đã hủy chọn mô phỏng.");
    }
    if (scenario === "unsupported") {
      throw fixtureError("NotSupportedError", "Không có picker mô phỏng.");
    }
    return makeMemoryHandle({
      decision: scenario === "deny" ? "denied" : "granted",
      failAt: scenario === "read-fail" ? "read"
        : scenario === "write-fail" ? "write"
        : scenario === "close-fail" ? "close" : "none"
    });
  }

  function createMemoryEditor(pickOne, onChange = () => {}) {
    let handle = null;
    let draft = "";
    let saved = "";
    let permission = "unknown";
    let busy = false;
    let reading = false;
    let message = "Chưa chọn ghi chú mô phỏng.";

    function view() {
      return Object.freeze({
        name: handle?.name ?? "", draft, saved, permission, busy,
        editable: Boolean(handle) && !reading,
        dirty: draft !== saved, message
      });
    }
    function publish(text) {
      message = text;
      onChange(view());
    }
    function errorText(error) {
      const name = error?.name ?? "Error";
      if (name === "AbortError") return "Đã hủy. Không tự thử lại.";
      if (name === "NotSupportedError") {
        return "Không có picker mô phỏng. Có thể thiết kế nhập/xuất bản sao.";
      }
      if (name === "NotAllowedError") {
        return "Không có quyền ghi mô phỏng. Bản nháp được giữ lại.";
      }
      return `${name}: chưa hoàn tất; giữ nguyên bản nháp hiện có.`;
    }

    return Object.freeze({
      view,
      edit(text) {
        if (!handle || reading) return false;
        if (typeof text !== "string") throw new TypeError("Bản nháp phải là chuỗi.");
        draft = text;
        publish("Đã đổi bản nháp trong RAM; chưa chốt phần mới.");
        return true;
      },
      async open(scenario) {
        if (busy) return false;
        if (draft !== saved) {
          publish("Còn sửa chưa chốt. Hãy chốt hoặc chủ động quên trước.");
          return false;
        }
        busy = true;
        reading = true;
        publish("Đang chọn và đọc dữ liệu tổng hợp...");
        try {
          const candidate = await pickOne(scenario);
          const file = await candidate.getFile();
          if (file.size > MAX_BYTES) throw new RangeError("Fixture quá lớn.");
          const text = validateDraft(await file.text());
          // Chỉ nhận toàn bộ tài liệu mới sau khi tất cả bước đọc thành công.
          handle = candidate;
          draft = text;
          saved = text;
          permission = "unknown";
          publish("Đã đọc ghi chú tổng hợp; chưa kiểm tra quyền ghi.");
          return true;
        } catch (error) {
          publish(errorText(error));
          return false;
        } finally {
          busy = false;
          reading = false;
          onChange(view());
        }
      },
      async requestWrite() {
        if (busy || !handle) return false;
        busy = true;
        publish("Đang hỏi trạng thái quyền ghi mô phỏng...");
        try {
          permission = await handle.queryPermission({ mode: "readwrite" });
          // Chính sách demo: đã denied thì dừng, không lặp yêu cầu.
          if (permission === "prompt") {
            permission = await handle.requestPermission({ mode: "readwrite" });
          }
          const allowed = permission === "granted";
          publish(allowed ? "Đã cấp quyền giả; chưa chốt bản nháp."
            : "Không được cấp quyền giả. Dừng và giữ bản nháp.");
          return allowed;
        } catch (error) {
          permission = "unknown";
          publish(errorText(error));
          return false;
        } finally {
          busy = false;
          onChange(view());
        }
      },
      async save() {
        if (busy || !handle) return false;
        busy = true;
        const snapshot = draft;
        let sink = null;
        publish("Đang thử chốt snapshot trong bộ nhớ...");
        try {
          validateDraft(snapshot);
          permission = await handle.queryPermission({ mode: "readwrite" });
          if (permission !== "granted") {
            publish("Chưa có quyền giả. Không tự xin quyền từ nút chốt.");
            return false;
          }
          sink = await handle.createWritable();
          await sink.write(snapshot);
          await sink.close();
          saved = snapshot;
          publish(draft === saved ? "Đã chốt snapshot vào bộ nhớ."
            : "Đã chốt snapshot vào bộ nhớ; còn sửa mới chưa chốt.");
          return true;
        } catch (error) {
          if (sink) {
            try { await sink.abort(); } catch { /* cleanup tốt nhất có thể */ }
          }
          publish(errorText(error));
          return false;
        } finally {
          busy = false;
          onChange(view());
        }
      },
      forget() {
        if (busy) return false;
        handle = null;
        draft = "";
        saved = "";
        permission = "unknown";
        publish("Đã quên dữ liệu mô phỏng. Không thu hồi quyền native nào.");
        return true;
      }
    });
  }

  async function runModelTests() {
    let assertions = 0;
    function check(condition, label) {
      if (!condition) throw new Error(`FAIL: ${label}`);
      assertions += 1;
    }
    async function setup(options = {}) {
      const h = makeMemoryHandle(options);
      const e = createMemoryEditor(async () => h);
      check(await e.open("fixed"), "mở fixture");
      return { h, e };
    }

    const blank = createMemoryEditor(pickMemoryNote);
    check(!await blank.save(), "không có handle thì không chốt");
    check(!await blank.requestWrite(), "không có handle thì không xin quyền");
    check(!await blank.open("cancel"), "hủy chọn");
    check(blank.view().name === "", "hủy không nhận handle");
    check(!await blank.open("unsupported"), "không hỗ trợ");
    check(!await blank.open("read-fail"), "lỗi đọc");
    check(blank.view().draft === "", "lỗi đọc không nhận nội dung");

    const good = await setup();
    good.e.edit("Bản A");
    check(!await good.e.save(), "prompt không được chốt");
    check(good.h.inspect().stats.requests === 0, "chốt không tự xin quyền");
    check(await good.e.requestWrite(), "cấp quyền giả");
    check(good.e.view().dirty, "cấp quyền chưa làm sạch bản nháp");
    check(await good.e.save(), "chốt thành công");
    check(good.h.inspect().committed === "Bản A", "đúng nội dung chốt");
    check(!good.e.view().dirty, "bản nháp sạch sau close");
    check(good.h.inspect().stats.closes === 1, "close đúng một lần");

    const denied = await setup({ decision: "denied" });
    denied.e.edit("Giữ lại tôi");
    check(!await denied.e.requestWrite(), "từ chối quyền");
    check(!await denied.e.requestWrite(), "không hỏi lặp denied");
    check(denied.h.inspect().stats.requests === 1, "chỉ một yêu cầu");
    check(!await denied.e.save(), "denied không chốt");
    check(denied.e.view().draft === "Giữ lại tôi", "giữ bản nháp");
    check(denied.h.inspect().stats.writers === 0, "không tạo writer");

    for (const failAt of ["write", "close"]) {
      const bad = await setup({ failAt });
      bad.e.edit("Bản chưa hoàn tất");
      await bad.e.requestWrite();
      check(!await bad.e.save(), `lỗi ${failAt}`);
      check(bad.h.inspect().committed === INITIAL, "không đổi bản đã chốt");
      check(bad.e.view().dirty, "lỗi còn dirty");
      check(!bad.h.inspect().locked, "cleanup giải phóng mock");
      check(bad.h.inspect().stats.aborts === 1, "abort một lần");
    }

    const revoked = await setup();
    await revoked.e.requestWrite();
    revoked.e.edit("Sau khi quyền đổi");
    revoked.h.simulateRevocationForTest();
    check(!await revoked.e.save(), "kiểm tra lại quyền ở lần chốt");
    check(revoked.h.inspect().stats.writers === 0, "không tạo writer sau revoke");

    const big = await setup();
    await big.e.requestWrite();
    big.e.edit("á".repeat(129));
    check(!await big.e.save(), "258 byte vượt giới hạn");
    check(big.h.inspect().stats.writers === 0, "validate trước writer");
    check(big.e.view().dirty, "giới hạn không xóa bản nháp");

    let release;
    let entered;
    const enteredClose = new Promise(resolve => { entered = resolve; });
    const gate = new Promise(resolve => { release = resolve; });
    const racing = await setup({ pauseClose: () => { entered(); return gate; } });
    await racing.e.requestWrite();
    racing.e.edit("Snapshot A");
    const pendingSave = racing.e.save();
    await enteredClose;
    check(racing.e.view().busy, "đang close");
    check(!await racing.e.save(), "chặn chốt đồng thời");
    check(!racing.e.forget(), "không quên khi bận");
    check(!await racing.e.open("fixed"), "không đổi handle khi bận");
    racing.e.edit("Bản B mới gõ");
    release();
    check(await pendingSave, "snapshot A chốt xong");
    check(racing.h.inspect().committed === "Snapshot A", "không đổi snapshot");
    check(racing.e.view().saved === "Snapshot A", "saved là snapshot");
    check(racing.e.view().draft === "Bản B mới gõ", "giữ phần mới");
    check(racing.e.view().dirty, "phần mới chưa chốt");
    check(!await racing.e.open("fixed"), "chặn thay bản đang dirty");
    check(racing.e.forget(), "chủ động quên sau khi hết bận");
    check(racing.e.view().name === "", "quên bỏ handle khỏi UI");

    let releaseRead;
    let enterRead;
    const readingNow = new Promise(resolve => { enterRead = resolve; });
    const readGate = new Promise(resolve => { releaseRead = resolve; });
    const first = makeMemoryHandle();
    const next = makeMemoryHandle();
    let picks = 0;
    const replacement = createMemoryEditor(async () => {
      picks += 1;
      if (picks === 1) return first;
      enterRead();
      await readGate;
      return next;
    });
    await replacement.open("first");
    const pendingOpen = replacement.open("second");
    await readingNow;
    check(!replacement.view().editable, "khóa sửa khi thay tài liệu");
    check(!replacement.edit("Không được lạc mất"), "không nhận sửa lúc đọc mới");
    check(replacement.view().draft === INITIAL, "giữ dữ liệu cũ khi chờ");
    releaseRead();
    check(await pendingOpen, "nhận tài liệu mới sau đọc xong");
    check(replacement.view().editable, "mở lại editor sau đọc");

    return `${assertions} assertions PASS; chỉ mô hình RAM, không native I/O.`;
  }

  function mountMemoryUI(doc) {
    const ids = ["scenario", "open", "permit", "save", "forget", "draft",
      "status", "snapshot", "test", "tests"];
    const ui = Object.fromEntries(ids.map(id => [id, doc.getElementById(id)]));
    if (Object.values(ui).some(node => !node)) {
      throw new Error("Thiếu điều khiển demo.");
    }
    function render(state) {
      if (ui.draft.value !== state.draft) ui.draft.value = state.draft;
      ui.draft.disabled = !state.editable;
      ui.open.disabled = state.busy || state.dirty;
      ui.scenario.disabled = state.busy;
      ui.permit.disabled = state.busy || !state.name
        || state.permission === "granted" || state.permission === "denied";
      ui.save.disabled = state.busy || !state.name || !state.dirty
        || state.permission !== "granted";
      ui.forget.disabled = state.busy || !state.name;
      ui.status.textContent = state.message;
      ui.snapshot.textContent = JSON.stringify({
        mode: "MEMORY_MOCK_ONLY", name: state.name,
        permission: state.permission, busy: state.busy, dirty: state.dirty,
        draftBytes: encoder.encode(state.draft).byteLength,
        savedInMemory: state.saved
      }, null, 2);
    }
    const editor = createMemoryEditor(pickMemoryNote, render);
    ui.open.addEventListener("click", () => { void editor.open(ui.scenario.value); });
    ui.permit.addEventListener("click", () => { void editor.requestWrite(); });
    ui.save.addEventListener("click", () => { void editor.save(); });
    ui.forget.addEventListener("click", () => { editor.forget(); });
    ui.draft.addEventListener("input", () => { editor.edit(ui.draft.value); });
    ui.test.addEventListener("click", async () => {
      ui.test.disabled = true;
      ui.tests.textContent = "Đang thử mô hình riêng, không đổi bản nháp UI...";
      try { ui.tests.textContent = await runModelTests(); }
      catch (error) { ui.tests.textContent = String(error); }
      finally { ui.test.disabled = false; }
    });
    render(editor.view());
    return editor;
  }

  if (typeof document !== "undefined") mountMemoryUI(document);
  </script>
</body>
</html>
```

### 5.2. Vì sao mock không “lén” chọn tệp thật?

Mối nối duy nhất của controller với nơi cung cấp tài liệu là hàm `pickOne`. Khi gắn UI, đối số luôn là `pickMemoryNote`, một hàm chỉ nhận tên ca trong tập cố định và tạo object bằng `makeMemoryHandle`. Trong hàm đó không có phép truy cập `window`, không có input tệp, không tạo URL và không dùng storage. Tên handle là hằng số; không có đường dẫn để giải quyết.

`getFile()` trả một `File` tạo từ chuỗi `committed` trong closure. Tệp theo nghĩa đối tượng JavaScript này không chứng minh một tài liệu ngoài ứng dụng tồn tại. `inspect()` và `simulateRevocationForTest()` cũng là phương thức do bài tự đặt; chúng không phải thành viên cần tìm trong tài liệu API thật.

Không nên đánh giá an toàn bằng cách “tên hàm có chữ Memory”. Ta đánh giá bằng các cạnh tác động: nơi gọi môi trường, nơi nhận tham chiếu có quyền và nơi xuất dữ liệu. Trong ví dụ, những cạnh đó không được nối với hệ thống tệp hoặc mạng. Đây là một thuộc tính có thể đối chiếu trực tiếp trong toàn bộ mã, không phải một giả định về quyền mà người học đang có.

### 5.3. Hai lớp kiểm tra không thay thế nhau

UI khóa nút khi không phù hợp để tránh thao tác vô nghĩa. Riêng textarea bị khóa khi đang chọn/đọc một tài liệu thay thế; controller cũng từ chối `edit` trong giai đoạn đó. Nếu chỉ chặn nút mở mà vẫn nhận chỉnh sửa trên tài liệu cũ, kết quả đọc đến muộn có thể xóa bản vừa gõ. Khi đang chốt snapshot thì textarea được giữ mở theo chủ ý. Controller vẫn kiểm tra `busy`, `handle` và quyền để không phụ thuộc trạng thái nút. Nếu một ca thử gọi thẳng `save()` trong lúc chưa chọn, kết quả phải là `false`, không phải một writer mới.

Tuy nhiên, đây là hàng rào logic trong ứng dụng, không phải ranh giới bảo mật của trình duyệt. Một ứng dụng thật vẫn phụ thuộc cơ chế quyền do môi trường cung cấp. Không thể kết luận “đã khóa nút thì không cần xử lý `NotAllowedError`”. Trạng thái quyền hiển thị cũng có thể cũ; bước lưu kiểm tra lại và vẫn bắt lỗi khi thao tác tiếp theo thất bại.

### 5.4. Bản nháp sạch là một phép so sánh có ý nghĩa

`draft` là chuỗi đang chỉnh sửa. `saved` là chuỗi gần nhất mà mô hình biết đã chốt, hoặc chuỗi đọc ban đầu. `dirty` được tính bằng `draft !== saved`, không được chỉnh bằng một biến cờ rời rạc sau mọi `await`.

Giả sử người học bấm chốt khi bản nháp là A, rồi gõ B khi mock đang đợi ở `close`:

| Mốc | `draft` | Snapshot lượt chốt | `saved` | Kết luận |
| --- | --- | --- | --- | --- |
| Vừa đọc | Chuỗi ban đầu | Chưa có | Chuỗi ban đầu | Sạch |
| Gõ A | A | Chưa có | Chuỗi ban đầu | Cần chốt |
| Bấm chốt | A | A | Chuỗi ban đầu | Đang thử chốt A |
| Gõ tiếp | B | A | Chuỗi ban đầu | B chưa được gửi |
| Close của A xong | B | A | A | B vẫn cần chốt |

Dòng sai thường gặp là `saved = draft` sau khi `await sink.close()` xong. Nó mượn giá trị B của hiện tại để mô tả một thao tác chỉ biết A. Bài dùng `saved = snapshot`, vì thông báo chỉ có quyền nói về snapshot đã đi qua thao tác.

Việc cho gõ trong lúc chốt là lựa chọn thiết kế, không bắt buộc. Nếu sản phẩm đơn giản khóa editor suốt thao tác thì vẫn phải làm rõ lý do và kiểm thử focus, phản hồi trạng thái. Khóa editor không giải quyết tự động mọi race của một ứng dụng có nhiều nguồn cập nhật khác.

### 5.5. Ba quyết định thiết kế và điều phải đánh đổi

1. **Inject picker nhỏ thay vì dò môi trường trong controller.** Một hàm `pickOne` là ranh giới phụ thuộc, giúp test hủy hoặc lỗi đọc bằng ca hữu hạn; đổi lại, kết quả test chỉ chứng minh hợp đồng mock, không chứng minh quyền native. Không nối một adapter thật vào để mở rộng kết luận đó.
2. **Nhận tài liệu mới theo một lần commit trạng thái.** `candidate` và chuỗi đọc xong nằm trong biến cục bộ; trong lúc chờ, editor tạm khóa sửa. Khi đọc lỗi, tài liệu cũ còn nguyên; khi thành công mới thay cả handle lẫn dữ liệu để tránh lưu nhầm danh tính.
3. **Chốt snapshot nhưng không khóa gõ trong lúc lưu.** Người học có thể tiếp tục sửa B trong khi A đang chốt. Cái giá là phải giữ riêng `draft`, `snapshot` và `saved`, rồi tính `dirty` từ chuỗi thực tế; không đặt cờ sạch theo việc Promise trả thành công.

Các nhánh `cancel`, `deny`, `read-fail`, `write-fail` và `close-fail` làm các quyết định trên có thể kiểm tra được. Đây là chính sách của ứng dụng mẫu, không phải yêu cầu mọi trình soạn thảo phải có cùng UI.

## 6. Đọc luồng lỗi như một hợp đồng với người dùng

### 6.1. Hủy khác lỗi, nhưng cả hai đều phải dừng đúng chỗ

Với `cancel`, mock không trả handle. Controller không tự gọi lại picker. Thông báo “Đã hủy. Không tự thử lại.” xác nhận lựa chọn của người học thay vì biến nó thành một cảnh báo đỏ đòi sửa chữa. Không cần khuyên họ cấp thêm quyền để hoàn thành một thao tác họ vừa hủy.

Trong bản thật, không nên suy từ mỗi tên ngoại lệ rằng mình biết chính xác ý nghĩ của người dùng. Chẳng hạn một lỗi do chính sách/môi trường không nhất thiết là người dùng bấm từ chối. Hãy chọn nội dung thông báo theo bước thất bại và bằng chứng thực tế. Trong demo, tên ngoại lệ do fixture cố định nên ta biết giới hạn diễn giải.

### 6.2. Từ chối không làm mất nội dung

Ca `deny` cho phép xem dữ liệu tổng hợp nhưng không cho chốt. Controller không xóa `draft`, không thay nó bằng chuỗi rỗng và không cố yêu cầu quyền trong `save()`. Sau một lần từ chối, UI khóa nút xin quyền của tài liệu mô phỏng đó; đây là chính sách chống hỏi lặp của bài.

Một sản phẩm thật có thể cung cấp một lượt thử lại do người dùng chủ động yêu cầu sau khi xem hướng dẫn. Điểm cốt lõi không phải “vĩnh viễn không được hỏi”, mà là **không biến từ chối thành cuộc đối thoại cưỡng ép**. Cũng không được chuyển sang một đường có ảnh hưởng khác, như tải xuống, mà không báo rõ và chờ lựa chọn mới.

### 6.3. Lỗi close không được biến thành thành công sớm

Trong ca `close-fail`, `write()` đã hoàn tất đối với vùng tạm giả nhưng `close()` chưa thành công. `saved` không được cập nhật. Controller thử `abort()` để bỏ vùng tạm và nhả khóa của mock; nếu cleanup cũng lỗi thì điều đó không thay kết quả thành “đã chốt”. Với API thật, cleanup là nỗ lực xử lý tài nguyên, không phải bằng chứng khôi phục tuyệt đối mọi tác động trước đó.

Không viết thông báo “không có gì thay đổi trên thiết bị” chỉ vì một Promise cuối bị reject. Bài chỉ khẳng định tính chất đó cho chuỗi `committed` của **mock đã định nghĩa**. Những tác động của picker, ứng dụng khác hoặc hệ thống lưu trữ thật chưa được thử ở đây.

### 6.4. Không nhận nửa tài liệu mới

Trong `open`, `candidate` và `text` là biến cục bộ. Chỉ sau khi lấy `File`, kiểm tra kích thước và đọc chuỗi thành công, controller mới thay `handle`, `draft` và `saved`. Nếu lỗi giữa chừng, tài liệu cũ sạch vẫn còn.

Một cách viết yếu hơn là gán `handle = await pickOne(...)` trước, rồi mới đọc nội dung. Khi đọc lỗi, UI có thể mang handle mới nhưng bản nháp cũ. Đó là lỗi ghép danh tính và dữ liệu, dễ dẫn tới chốt nhầm bản. Trong bài, cách chuẩn bị cục bộ rồi commit trạng thái giúp ta kiểm thử “nhận tất cả hoặc không nhận” ở tầng ứng dụng; không hứa một giao dịch liên tệp của hệ điều hành.

### 6.5. Không gọi permission trong vòng lặp tự động

Một bộ lập lịch tự động thử `requestPermission` mỗi vài giây không tạo ra ý định mới của người dùng. Cũng đừng chèn một công việc bất đồng bộ không liên quan trước một API cần user activation rồi mặc định cử chỉ ban đầu vẫn còn hiệu lực. Thiết kế thao tác thật cần đối chiếu yêu cầu activation của API và triển khai được nhắm tới.

Demo không chứng minh activation native. Nó chỉ đảm bảo các điểm yêu cầu quyền giả và chốt giả được gắn vào nút riêng, đồng thời test xác nhận nút chốt không tự tăng bộ đếm `requests`. Một lệnh gọi trong Node có thể vượt mọi ràng buộc giao diện của trình duyệt vì nó chỉ là gọi hàm JavaScript của ta; kết quả không được đem quảng cáo là đã kiểm tra user gesture.

## 7. Đường thay thế: nhập bản sao và xuất bản sao

### 7.1. Hạ mức chức năng, không giả vờ tương đương

`input type="file"` cung cấp các tệp người dùng chọn qua điều khiển. Chuỗi `value` không phải đường dẫn đáng tin để ứng dụng mở lại hoặc ghi đè; `accept` là gợi ý lựa chọn, không thay việc kiểm tra dữ liệu. [HTML: File Upload state](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file)).

Luồng sản phẩm có thể mô tả như sau, không cần gọi API trong bài:

```text
Người dùng bấm “Nhập bản sao”
    → chủ động chọn một tệp phù hợp
    → ứng dụng kiểm tra kích thước/định dạng theo hợp đồng
    → tạo bản nháp của ứng dụng
    → sửa bản nháp
    → người dùng chọn “Xuất bản sao” nếu muốn mang kết quả ra ngoài
```

Điểm khác quan trọng: bản nháp tách khỏi tệp nguồn. Nút xuất không nên ghi “Lưu lại tệp đã mở” nếu đường đi chỉ tạo một bản tải xuống. Nếu người dùng muốn ghi đè nguồn, ứng dụng cần nói rõ rằng họ tự quản lý thao tác đó bên ngoài luồng bản sao.

### 7.2. Download không phải biên nhận ghi đĩa

Thuộc tính `download` tham gia xử lý tải tài nguyên; trình duyệt quyết định nhiều chi tiết của tải xuống và tên tệp cuối. Ứng dụng không nhận một Promise chung từ liên kết tải xuống để chứng minh người dùng đã lưu xong vào đúng vị trí mong muốn. Vì vậy, thông báo nên mô tả “đã chuẩn bị/yêu cầu xuất bản sao”, không mạo nhận một biên nhận lưu tệp. [HTML: Downloading resources](https://html.spec.whatwg.org/multipage/links.html#downloading-resources).

Trong demo, không triển khai cả liên kết download để giữ ranh giới **không ghi thật**. Đường thay thế là một quyết định sản phẩm được giải thích, không phải một thao tác tự động tiếp nối `denied`. Nếu thêm nó vào ứng dụng thực, phải thiết kế nút riêng, nói rõ nội dung xuất và kiểm thử quản lý tài nguyên như URL đối tượng theo một bài thực hành khác.

### 7.3. Bảng chọn nhãn trung thực

| Hoàn cảnh | Nhãn nên dùng | Nhãn nên tránh |
| --- | --- | --- |
| Nhập để sửa bản sao | “Nhập bản sao để chỉnh sửa” | “Kết nối toàn bộ tệp của bạn” |
| Có quyền nhưng chưa chốt | “Đã có quyền; bản nháp chưa lưu” | “Đã lưu vì bạn đã đồng ý” |
| Chốt mock thành công | “Đã chốt snapshot vào bộ nhớ” | “Đã ghi vào ổ đĩa” |
| Yêu cầu tải bản sao | “Đã yêu cầu xuất bản sao” | “Đã ghi đè tệp gốc thành công” |
| Không hỗ trợ picker | “Dùng nhập/xuất bản sao” | “Hãy tắt bảo vệ để tiếp tục” |
| Quên handle trong ứng dụng | “Đã bỏ tham chiếu khỏi ứng dụng” | “Mọi quyền hệ thống đã bị thu hồi” |

Các nhãn này là ví dụ viết nội dung sản phẩm. Chúng nhắc ta rằng UI cũng là một phần của hợp đồng dữ liệu. Không nên buộc người dùng hiểu nội bộ stream để biết bản nháp nào còn có nguy cơ mất.

## 8. Chiến lược kiểm thử: kiểm chứng đến đâu, nói đến đó

### 8.1. Những gì bộ kiểm thử trong demo thật sự xác nhận

`runModelTests()` tạo các editor và handle riêng, không đụng bản nháp trên UI. Bộ kiểm thử dùng `File`, `TextEncoder`, `DOMException` của môi trường chạy, nhưng các quyền, picker, writer và khóa đều do bài tự định nghĩa. Kết quả mong đợi là **60 assertions PASS** nếu chạy nguyên mã và không thay quy tắc.

Các nhóm ca chính:

- Chưa có handle, hủy, không hỗ trợ và lỗi đọc không tự tạo một tài liệu mới.
- `save()` không hỏi quyền khi quyền mới ở `prompt`.
- Cấp quyền không làm sạch `dirty`; chỉ chốt thành công mới cập nhật `saved`.
- Từ chối giữ bản nháp và không lặp yêu cầu trên cùng handle giả.
- Lỗi ghi/close không đổi chuỗi `committed`; cleanup nhả writer giả.
- Thay đổi quyền giữa hai thao tác được kiểm tra lại.
- Giới hạn byte được xét trước khi mở writer giả.
- Gate ở `close` cho phép chứng minh snapshot A không bị nhập nhằng với bản B gõ sau.

Số assertion là để phát hiện bỏ sót một ca khi sao chép, không phải điểm chất lượng. Nếu sửa bài tập, số đó có thể đổi; phải đọc cả điều kiện được assert, không chỉ tìm chữ PASS.

### 8.2. Vì sao dùng gate thay vì “đợi 20 ms”?

Trong ca snapshot, `enteredClose` cho biết thao tác đã tới đúng điểm, còn `gate` cho phép kiểm thử quyết định lúc nào được đi tiếp. Không cần đoán tốc độ máy. Khi `enteredClose` đã resolve, ta biết đang có một lượt chốt chưa hoàn tất, nên có thể thử gọi lưu lần hai, quên và mở tài liệu khác.

Một `setTimeout` tùy ý có thể làm test xanh trên máy nhanh nhưng trượt trên máy chậm. Gate tạo ra quan hệ thứ tự do test kiểm soát. Nó chỉ kiểm thử race ở controller của ta, không mô phỏng cơ chế khóa thật giữa hai tab hoặc hai ứng dụng.

### 8.3. Những gì chưa được chứng minh

| Tầng | Có thể kết luận từ ví dụ | Không thể kết luận |
| --- | --- | --- |
| Hàm thuần/closure | Cách tính byte, snapshot, bản nháp và các nhánh mock | Dữ liệu thật luôn có cùng đặc tính |
| Bộ đếm mock | Không tự xin quyền trong `save` | Trình duyệt không hiện hộp thoại nào trong sản phẩm khác |
| `File` tổng hợp | Đọc chuỗi tổng hợp thành công | Có thể đọc tệp người dùng bất kỳ |
| Node hoặc DOM shim | Logic Promise và cập nhật thuộc tính đã kiểm | Picker native, activation hoặc rendering đã chạy |
| Mã HTML có label/status | Cấu trúc được viết để hỗ trợ tương tác rõ ràng | Đã thử bàn phím hoặc trình đọc màn hình |
| Không có cạnh network/native I/O | Ví dụ này không chủ ý gọi các cạnh đó | Một adapter bổ sung sau này cũng an toàn |

**Trạng thái kiểm chứng của bài:** mô hình JavaScript có thể kiểm bằng các fixture công bố. Picker native, quyền native, OPFS, ghi tệp thật, download thật, hành vi khóa hệ điều hành, độ bền dữ liệu, tương thích từng trình duyệt, bàn phím và công nghệ hỗ trợ **chưa được kiểm thử bằng demo này**. Không nâng một kết quả DOM shim thành kết quả chạy trình duyệt.

**Đối chiếu độc lập Phase 2:** với Node v24.24.0, 60 assertion công bố chạy PASS; 45 assertion bổ sung cho ranh giới byte/kiểu, lưu chuỗi rỗng, danh tính tài liệu sau lỗi thay thế, quyền đổi khi close đang chờ, lỗi query/create và quan hệ UI bằng DOM shim cũng PASS. Sáu đơn vị JavaScript/script parse PASS. Lời giải thực thi của bài 1–3 và assertion gate của bài 4 đã chạy; biến thể cố ý dùng `saved = draft` bị bộ test bắt đúng ở điều kiện snapshot. Bài 5 được đối chiếu bằng bảng trạng thái/nhãn, không có I/O. Các kết quả này không bổ sung bằng chứng về picker, permission native hay trình duyệt thật.

### 8.4. Một hợp đồng test cho lớp gắn UI

Ngoài test controller, cần kiểm tra ít nhất bốn quan hệ khi gắn vào DOM:

1. Mới mở trang: editor chưa có ghi chú, các nút quyền/chốt/quên bị khóa.
2. Chọn thành công: textarea được mở; UI chưa tự nói đã có quyền ghi.
3. Từ chối: thông báo ở vùng status; nút chốt vẫn khóa; bản nháp còn nguyên.
4. Thay đổi bản nháp trong khi chốt: textarea không bị ghi đè bởi snapshot cũ khi Promise kết thúc.

Một fake document với `getElementById`, `addEventListener`, `value`, `disabled` và `textContent` có thể kiểm các quan hệ đó. Nó không có focus thật, layout thật hoặc accessibility tree thật. Test tích hợp thực tế, nếu được thực hiện sau, phải ghi riêng môi trường và giới hạn của nó.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong ứng dụng ghi chú | Cách sửa trong phạm vi bài |
| --- | --- | --- |
| Gọi picker ngay lúc tải trang | Không có mục đích thao tác rõ; sai giả định về activation | Đưa quyền kiểm soát vào một nút có nhãn mô tả |
| Xin cả thư mục để sửa một ghi chú | Phạm vi rộng hơn nhu cầu | Giữ một tài liệu; không có logic thư mục trong demo |
| Cho rằng có handle là có quyền ghi | Nhánh lỗi bị bỏ qua; UI báo sai | Tách trạng thái quyền, kiểm lại ở lượt chốt |
| `prompt` được coi là `granted` | Tự tiếp tục khi chưa có đồng ý | Chỉ so sánh đúng chuỗi `granted` |
| Tự hỏi lại khi denied | Gây áp lực và có thể lặp vô hạn | Dừng, giữ bản nháp, giải thích lựa chọn khác |
| Gán handle trước khi đọc xong | Danh tính mới ghép với dữ liệu cũ | Chuẩn bị trong biến cục bộ rồi nhận toàn bộ |
| Đánh dấu sạch ngay sau `write` | Mất dấu bản chưa hoàn tất khi close lỗi | Cập nhật `saved` sau close thành công của mock |
| Gán `saved = draft` sau await | Bản gõ mới bị mạo nhận đã chốt | Chụp `snapshot` trước thao tác và ghi nhận đúng nó |
| Dùng tên tệp làm đường dẫn quyền | Nhầm metadata với khả năng truy cập | Không giải quyết đường dẫn; chỉ làm việc với tham chiếu được cấp |
| Dùng `innerHTML` để xem bản nháp | Trộn nội dung với cấu trúc UI | Dùng `value`/`textContent`, không thực thi bản nháp |
| Không hỗ trợ thì tự tải xuống | Đổi loại ảnh hưởng khi người dùng chưa chọn | Nêu đường thay thế và chờ hành động riêng |
| Test mock xanh rồi ghi “đã thử native” | Bằng chứng không đúng tầng | Ghi riêng Node/mock, browser, quyền và I/O thật |

Các cách sửa là quy tắc cho ví dụ nhỏ này. Không nên coi bảng là checklist an toàn đầy đủ cho một IDE hoặc ứng dụng xử lý dữ liệu nhạy cảm. Khi phạm vi dữ liệu, số tài liệu hoặc kiểu lưu trữ tăng, hợp đồng và phương án khôi phục cũng phải được thiết kế lại.

## Bài thực hành

Mỗi bài dùng dữ liệu tổng hợp, không thay mock bằng picker hoặc writer thật. Đọc đề trước khi mở lời giải. Nếu thêm code, giữ cùng giới hạn 256 byte và không thêm mạng, storage hoặc duyệt thư mục.

### Bài 1. Chứng minh giới hạn byte không phải giới hạn ký tự

**Đề:** viết một hàm test dùng `validateDraft` để kiểm ba chuỗi: 256 ký tự ASCII, 128 chữ `á` và 129 chữ `á`. Hai chuỗi đầu phải qua, chuỗi cuối phải bị từ chối. Không xóa bản nháp chỉ vì nó vượt giới hạn. Giải thích vì sao `maxlength="160"` không thay được kiểm tra byte của controller.

<details>
<summary>Lời giải và tiêu chí đối chiếu</summary>

```js
function testByteBoundary() {
  const accepted = ["a".repeat(256), "á".repeat(128)];
  for (const value of accepted) {
    if (validateDraft(value) !== value) throw new Error("Sai giá trị trả về");
  }
  let rejected = false;
  try { validateDraft("á".repeat(129)); }
  catch (error) { rejected = error instanceof RangeError; }
  if (!rejected) throw new Error("Chưa chặn 258 byte");
  return "3 ranh giới đúng";
}
```

Đây là test trực tiếp hợp đồng byte, không phải kịch bản gõ 256 chữ ASCII vào textarea có giới hạn160. Input của UI và input của controller là hai lớp. `á` trong ba chuỗi trên là ký tự dựng sẵn trong literal, được UTF-8 mã hóa thành hai byte; bài không khẳng định mọi cụm dấu hiển thị có cùng số byte. Controller vẫn cần kiểm tra vì test hoặc một nguồn cập nhật khác có thể gọi thẳng nó. Trong demo, `edit` giữ chuỗi vượt giới hạn để người học còn sửa được; `save` mới từ chối trước khi tạo writer.

</details>

### Bài 2. Từ chối quyền mà không hỏi lại ngầm

**Đề:** tạo handle giả với quyết định `denied`, chọn ghi chú, đổi bản nháp thành `Giữ nháp`, gọi `requestWrite` hai lần rồi gọi `save`. Xác nhận chỉ một yêu cầu quyền giả, không có writer và bản nháp không mất. Không dùng việc đổi ca để làm như người dùng đã đồng ý.

<details>
<summary>Lời giải và tiêu chí đối chiếu</summary>

```js
async function testDeniedContract() {
  const handle = makeMemoryHandle({ decision: "denied" });
  const editor = createMemoryEditor(async () => handle);
  await editor.open("fixed");
  editor.edit("Giữ nháp");
  await editor.requestWrite();
  await editor.requestWrite();
  const result = await editor.save();
  const { stats } = handle.inspect();
  if (result || stats.requests !== 1 || stats.writers !== 0
      || editor.view().draft !== "Giữ nháp" || !editor.view().dirty) {
    throw new Error("Vi phạm hợp đồng từ chối");
  }
  return "denied được tôn trọng";
}
```

Lần gọi thứ hai vẫn được test ở tầng controller dù UI đã khóa nút. Đó là cách kiểm tra logic không chỉ dựa vào DOM. Việc không lặp yêu cầu là chính sách của ví dụ; nó không mô tả một API native tự động nhớ vĩnh viễn lời từ chối. Một đường thử lại thật, nếu cần, phải được người dùng chủ động chọn và mô tả rõ.

</details>

### Bài 3. Giữ nguyên tài liệu cũ khi mở tài liệu mới thất bại

**Đề:** dùng một picker giả có hai lượt: lượt đầu trả handle bình thường, lượt sau trả handle có `failAt: "read"`. Sau lượt đầu, không chỉnh sửa để tài liệu sạch. Lượt hai phải trả `false`, giữ tên, bản nháp và bản đã chốt cũ. Không cấp quyền hoặc chốt bất cứ dữ liệu nào.

<details>
<summary>Lời giải và tiêu chí đối chiếu</summary>

```js
async function testFailedReplacement() {
  let calls = 0;
  const first = makeMemoryHandle();
  const second = makeMemoryHandle({ failAt: "read" });
  const editor = createMemoryEditor(async () => {
    calls += 1;
    return calls === 1 ? first : second;
  });
  await editor.open("first");
  const before = editor.view();
  const result = await editor.open("second");
  const after = editor.view();
  if (result || after.name !== before.name || after.draft !== before.draft
      || after.saved !== before.saved || after.dirty) {
    throw new Error("Đã nhận một phần tài liệu lỗi");
  }
  if (first.inspect().stats.writers || second.inspect().stats.writers) {
    throw new Error("Không được mở writer trong bài đọc");
  }
  return "giữ nguyên tài liệu cũ";
}
```

Hai mock cùng tên cố định nên chỉ so tên là chưa đủ. Các điều kiện về `draft`, `saved`, `dirty` và bộ đếm writer giúp test có ý nghĩa hơn. Để thử thêm một danh tính khác, có thể thiết kế một mock chỉ đọc riêng cho test; không cần và không được mở tệp thật. Yêu cầu quan trọng ở code hiện tại là chỉ gán `handle = candidate` sau khi việc đọc đã thành công hoàn toàn.

</details>

### Bài 4. Bắt lỗi đánh dấu sạch nhầm bản gõ sau

**Đề:** tạm thay dòng `saved = snapshot` bằng `saved = draft` trong bản sao làm bài, rồi chạy nhóm test gate ở `close`. Nêu điều kiện nào phát hiện lỗi. Khôi phục code đúng; không dùng độ trễ thực hay tệp thật để tái hiện race.

<details>
<summary>Lời giải và tiêu chí đối chiếu</summary>

Khi đang chốt A, test gõ B rồi mới mở gate. Mock vẫn chốt A vì `sink.write(snapshot)` đã nhận A. Dòng sai lại đặt `saved` thành B. Hai điều kiện sẽ phát hiện trực tiếp:

```js
function assertSnapshotState(editor, handle) {
  const state = editor.view();
  if (handle.inspect().committed !== "Snapshot A") {
    throw new Error("Dữ liệu chốt không phải A");
  }
  if (state.saved !== "Snapshot A" || state.draft !== "Bản B mới gõ"
      || !state.dirty) {
    throw new Error("B bị mạo nhận đã chốt");
  }
}
```

Hàm trên được gọi sau gate trong đúng kịch bản của `runModelTests`, không chạy riêng trên editor mới. Chỉ test “save trả true” sẽ không bắt được lỗi vì lượt chốt A thực sự thành công. Test phải kiểm nội dung, snapshot được ghi nhận và bản nháp còn lại. Khôi phục `saved = snapshot` để cùng một kết quả có thể giải thích thống nhất ở dữ liệu và UI.

</details>

### Bài 5. Chọn đường thay thế và viết thông báo đúng

**Đề:** ứng dụng cần chỉnh một ghi chú ngắn nhưng môi trường không cung cấp picker phù hợp. Viết ba trạng thái và hai thao tác thay thế, không dùng câu “đã ghi đè tệp gốc”, không tự tải xuống khi người dùng từ chối quyền. Phân loại điều nào là kết quả quan sát được và điều nào vẫn chưa biết.

<details>
<summary>Lời giải và tiêu chí đối chiếu</summary>

Một thiết kế có thể dùng:

| Trạng thái | Nội dung ngắn | Thao tác cho người dùng |
| --- | --- | --- |
| Chưa nhập | “Môi trường này dùng chế độ bản sao.” | “Nhập bản sao” |
| Đang chỉnh | “Bạn đang sửa bản nháp trong ứng dụng; tệp nguồn chưa được cập nhật.” | “Xuất bản sao” khi người dùng muốn |
| Đã yêu cầu xuất | “Đã yêu cầu xuất bản sao. Hãy kiểm tra kết quả tải xuống trong trình duyệt.” | Tiếp tục sửa, không tự lặp xuất |

Ứng dụng có thể biết đã nhận đối tượng dữ liệu của lượt chọn, đã kiểm tra được nội dung theo hợp đồng và đã tạo yêu cầu xuất. Nó không tự biết vị trí cuối, quyết định ghi đè bên ngoài hay việc người dùng đã lưu xong chỉ từ một lần kích hoạt liên kết. Nếu chỉ giữ bản nháp trong RAM, phải nói rõ nguy cơ mất khi đóng/tải lại trang. Nếu thêm lưu trữ theo origin về sau, cần kiểm thử riêng và sửa thông báo cho đúng mức bảo đảm mới.

Không có code tải xuống trong lời giải vì yêu cầu của bài là không có thao tác ghi thật. Viết nhãn trung thực và xác định bằng chứng là phần thực hành, không phải một bản triển khai I/O còn thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Một `File` được tạo bằng `new File(["abc"], "ghi-chu-mau.txt")` có mở tệp cùng tên trên thiết bị không?
2. Tại sao hỗ trợ OPFS không đủ để kết luận có picker tệp người dùng?
3. Khác biệt giữa hỏi trạng thái quyền và yêu cầu quyền là gì trong thiết kế UI?
4. Vì sao `write()` thành công chưa đủ để làm sạch bản nháp trong demo?
5. Nếu close của A xong sau khi đã gõ B, `saved`, `draft` và `dirty` phải là gì?
6. Một test Node xanh có chứng minh secure context, activation, hộp thoại và lưu đĩa thật không?

<details>
<summary>Đáp án ngắn để tự đối chiếu</summary>

1. Không. Nó gói byte do chương trình cung cấp; tên không tự cấp quyền truy cập.
2. Đây là hai lối vào và khả năng khác nhau; phải kiểm riêng thao tác cần dùng.
3. Hỏi trạng thái chỉ quan sát quyền hiện tại, không tự biến `prompt` thành đồng ý. Yêu cầu quyền là hành động riêng có mục đích rõ; nếu không được cấp thì dừng và giữ bản nháp, vì UI không thể tự thay quyết định đó bằng một lần chốt.
4. Vùng tạm mới nhận dữ liệu. Hợp đồng mock chỉ chốt ở close thành công, và lỗi không được cập nhật `saved`.
5. `saved` là A, `draft` là B; nếu hai chuỗi khác nhau thì `dirty` vẫn `true`.
6. Không. Nó chỉ hỗ trợ kết luận về code và mock đã thực sự chạy trong môi trường đó.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ ra được nguồn byte của `new File` và không diễn giải tên của nó thành quyền mở tệp trên thiết bị.
- [ ] Đối chiếu mã demo: picker, handle và writer đều do fixture RAM tạo, không có cạnh gọi native I/O hoặc mạng.
- [ ] Kiểm tra khả năng picker và OPFS riêng theo đúng thao tác; không dùng một phép thử có ảnh hưởng để dò hỗ trợ.
- [ ] Chạy ca hủy và xác nhận không nhận handle mới, không tự chọn lại.
- [ ] Chạy các ca `prompt`/`denied`, xác nhận không mở writer khi chưa `granted`.
- [ ] Đối chiếu bộ đếm: nút chốt không gọi yêu cầu quyền; thử denied hai lần vẫn chỉ có một request giả.
- [ ] Chạy lỗi đọc, write và close; xác nhận tài liệu/bản nháp phù hợp còn nguyên và UI thoát busy.
- [ ] Dùng gate kiểm snapshot A trong khi gõ B: dữ liệu chốt và `saved` là A, `draft` là B và còn dirty.
- [ ] Xác nhận chỉ cập nhật `saved` sau close thành công; lỗi cleanup không được đổi thành thông báo thành công.
- [ ] Đọc nhãn đường thay thế: nhập/xuất là bản sao, không hứa ghi đè nguồn hoặc xác nhận vị trí tải cuối.
- [ ] Kiểm tra nhãn “quên”: chỉ bỏ tham chiếu mock, không tự nhận thu hồi quyền native hay xóa tệp.
- [ ] Ghi môi trường và giới hạn bằng chứng riêng; không gọi kết quả mock/Node/DOM shim là kiểm thử picker, bàn phím, AT hoặc I/O thật.

## Tổng kết

**Kết luận:** một ứng dụng làm việc với tệp đáng tin không xin nhiều quyền nhất có thể. Nó xin đúng thứ cần, đúng lúc người dùng chủ động chọn; dừng khi bị từ chối; giữ bản nháp khi thất bại; và chỉ tuyên bố điều có bằng chứng. Mock giúp học và kiểm chứng logic đó mà không cần đặt dữ liệu thật vào nguy cơ.

## Tài liệu tham khảo

Các liên kết dưới đây là nguồn sơ cấp hoặc tài liệu API chính thức đã đối chiếu khi soạn, ngày **17-12-2026**. Mốc hỗ trợ có thể thay đổi; đọc bảng tương thích theo API cụ thể khi triển khai thực tế. Mã fixture, hợp đồng trạng thái và bài tập trong bài là ví dụ riêng, không phải mã chuẩn sao chép từ các nguồn.

1. [WICG File System Access](https://wicg.github.io/file-system-access/): trạng thái dự thảo, picker, ràng buộc và điểm cần thận trọng với save picker.
2. [WHATWG File System](https://fs.spec.whatwg.org/): handle và hệ thống tệp theo bucket/OPFS.
3. [WHATWG Storage](https://storage.spec.whatwg.org/): quota, persistence và quản lý dữ liệu theo site.
4. [W3C File API](https://w3c.github.io/FileAPI/#file-section): `File` và dữ liệu do ứng dụng cung cấp.
5. [MDN showOpenFilePicker](https://developer.mozilla.org/en-US/docs/Web/API/Window/showOpenFilePicker) và [showSaveFilePicker](https://developer.mozilla.org/en-US/docs/Web/API/Window/showSaveFilePicker): yêu cầu ngữ cảnh và tương thích của picker.
6. [MDN queryPermission](https://developer.mozilla.org/en-US/docs/Web/API/FileSystemHandle/queryPermission) và [requestPermission](https://developer.mozilla.org/en-US/docs/Web/API/FileSystemHandle/requestPermission): hỏi trạng thái so với yêu cầu quyền.
7. [MDN createWritable](https://developer.mozilla.org/en-US/docs/Web/API/FileSystemFileHandle/createWritable): stream ghi, đóng và giới hạn của kết luận hoàn tất.
8. [HTML File Upload](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file)) và [HTML Downloading resources](https://html.spec.whatwg.org/multipage/links.html#downloading-resources): nhập và xuất bản sao không đồng nghĩa quyền ghi đè.
