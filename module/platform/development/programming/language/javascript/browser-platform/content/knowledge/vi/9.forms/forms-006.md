# Thu thập dữ liệu bằng FormData

> **Trọng tâm bài học:** Thu các entry của một form đúng phạm vi, đúng thời điểm rồi giải mã tên đơn và tên lặp thành model có ý nghĩa. **Nguyên tắc cốt lõi:** FormData là danh sách có thể sửa, không phải chứng nhận hợp lệ hay xác nhận đã gửi; chỉ dựng bộ dữ liệu tiếp theo từ những field thực sự được phép dùng.

## Mục tiêu học tập

- Dự đoán control nào đóng góp entry dựa trên owner, name, checked/selected và disabled.
- Chọn constructor có hoặc không có form, xác định thời điểm chụp và vai trò submitter.
- Phân biệt get, getAll, append, set và delete bằng một danh sách có tên lặp.
- Giải mã số lượng, miền lựa chọn và kiểu dữ liệu trước khi công bố model.
- Dựng một FormData tối thiểu mới mà không làm thay snapshot thô đã giữ.
- Kiểm chứng snapshot độc lập với DOM và thu hồi dữ liệu/listener khi instance kết thúc.

Một biểu mẫu cho phép chọn ba chủ đề nhưng bản tóm tắt chỉ giữ lại một chủ đề. Một control vẫn hiện giá trị trên màn hình nhưng không có trong bộ dữ liệu. Một ảnh chụp đã tạo từ trước không đổi khi người học sửa lựa chọn. Cả ba hiện tượng đều có thể xảy ra mà `FormData` vẫn hoạt động đúng.

Điểm cần thiết kế không chỉ là câu lệnh `new FormData(form)`. Ứng dụng phải biết mình đang thu **những entry nào**, một tên được xuất hiện mấy lần, giá trị cần được giải mã ra sao và phần nào thực sự cần cho công việc tiếp theo. Bài này dùng một phòng thử cục bộ gồm các lựa chọn bài học giả định; không có thông tin cá nhân, file hay thao tác gửi dữ liệu ra ngoài.

## 1. Đọc FormData như một danh sách entry, không như một object nghiệp vụ

Một entry có tên và giá trị. Tên có thể lặp lại; giá trị lấy ra là chuỗi hoặc `File`. Vì vậy mô hình phù hợp là một danh sách các cặp, không phải object chỉ có một property cho mỗi tên. FormData có thể tồn tại độc lập với form. [WHATWG: giao diện FormData](https://xhr.spec.whatwg.org/#interface-formdata)

Giả sử người học chọn hai chủ đề và hai cách đọc. Hình dạng trung gian hợp lý là:

```text
course = dom
topic = events
topic = forms
format = text
format = demo
rounds = 2
```

Trong dữ kiện này, `rounds` vẫn là chuỗi `"2"`. `topic` có hai entry; không có một mảng JavaScript tự xuất hiện bên trong giá trị. Khi giải mã, ứng dụng mới quyết định `topics` là mảng, `rounds` là số nguyên và những lựa chọn nào được chấp nhận.

Tách ba lớp để tránh nhầm trách nhiệm:

| Lớp | Câu hỏi | Ví dụ trong bài |
|---|---|---|
| Trạng thái control | Người dùng đang chọn gì? | Hai checkbox đang checked |
| Entry list | Bộ thu có những cặp tên–giá trị nào? | Hai entry cùng tên `topic` |
| Model của ứng dụng | Dữ kiện này có nghĩa gì và đã hợp lệ chưa? | `topics: ["events", "forms"]` |

Model không nên kế thừa vô điều kiện mọi tên xuất hiện trong markup. Một nhãn phục vụ giao diện hay một marker chẩn đoán không nhất thiết là dữ liệu cần giữ. Trong bài mẫu, model và bộ FormData tối thiểu được dựng qua một schema nhỏ, không qua phép rải toàn bộ dữ liệu vào object.

Tên `topic[]` cũng chỉ là một chuỗi tên đối với FormData. API không tự tạo cấu trúc mảng theo ký hiệu ngoặc vuông. Chỉ dùng quy ước đó khi một hợp đồng đích thực sự yêu cầu; trong bài, tên là `topic` và mảng được đọc bằng `getAll("topic")`.

## 2. Chọn cách tạo và thời điểm thu có chủ đích

Ba cách khởi tạo phục vụ ba ý định khác nhau:

- `new FormData()` bắt đầu từ danh sách rỗng do mã ứng dụng tự dựng.
- `new FormData(form)` lấy những entry đủ điều kiện của form tại lượt tạo đó.
- `new FormData(form, submitter)` xét thêm submit button được chỉ định. Button phải đúng loại và thuộc form; constructor có thể ném lỗi nếu truyền sai. [MDN: FormData()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData)

Tạo FormData không tự gửi form và không tự chạy một lượt kiểm tra tính hợp lệ để cấp chứng nhận cho model. Trong phòng thử, một lựa chọn nhiều giá trị có thể bị bỏ chọn hết; constructor vẫn tạo được entry list. Bộ giải mã của bài sẽ từ chối vì yêu cầu ít nhất một cách đọc. Đừng diễn đạt “đã thu được dữ liệu” thành “đã nhận một kế hoạch hợp lệ”.

**Thời điểm là một phần hợp đồng.** Nếu nút ghi “Chụp lựa chọn hiện tại”, hãy tạo trong callback của nút, không tạo một lần lúc tải trang rồi dùng lại mãi. Nếu người dùng sửa trong khi một tác vụ chậm đang chạy, cần quyết định dùng snapshot đã xác nhận hay đọc lại theo một yêu cầu mới; không trộn hai thời điểm thành một kết quả không giải thích được.

Một FormData đã tạo không phải liên kết hai chiều với các control. Thay lựa chọn trên trang không tự sửa object cũ; gọi `set()` trên object cũng không tự đổi checkbox hoặc select. Bài mẫu có nút so sánh để quan sát riêng việc này, thay vì dựa vào cách console biểu diễn một object khi mở muộn.

Để hiểu tham số submitter mà không điều hướng trang, có thể chạy ví dụ độc lập sau trong một trang thử trống. Form và button chỉ được tạo trong bộ nhớ; mã không gọi lệnh gửi:

```javascript
const owner = document.createElement("form");
const previewButton = document.createElement("button");
previewButton.type = "submit";
previewButton.name = "intent";
previewButton.value = "preview";
owner.append(previewButton);

const withoutButton = new FormData(owner);
const withButton = new FormData(owner, previewButton);

console.log(withoutButton.has("intent")); // false
console.log(withButton.get("intent"));   // "preview"
```

Đây là kiểm tra cách constructor xây entry, không phải bằng chứng rằng một lần gửi thực đã diễn ra. Trong handler `submit` của ứng dụng, submitter phải được lấy từ ngữ cảnh lượt gửi và kiểm tra; không chọn đại nút đầu tiên rồi mô tả như ý định người dùng.

## 3. Vì sao control nhìn thấy trên trang có thể không thành entry?

Việc dựng entry xét **form owner** và điều kiện của control, không chỉ quét tất cả con của thẻ form. Trong trường hợp control HTML thông thường của bài: control bị disabled, checkbox/radio chưa chọn, button không phải submitter và control thiếu tên hợp lệ có thể không đóng góp entry; nhiều option được chọn có thể đóng góp nhiều entry cùng tên. [WHATWG: Constructing the entry list](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list)

Đừng thay thuật toán đó bằng một vòng lặp lấy `.value` của mọi phần tử `input`. Vòng lặp như vậy vừa bỏ sót select/textarea, vừa dễ lấy cả checkbox chưa chọn. Nó cũng có thể bỏ sót control ở ngoài cây con nhưng được liên kết bằng thuộc tính `form`. [MDN: thuộc tính form](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/form)

Các tình huống trong phòng thử được cố ý đặt cạnh nhau; với nhóm option, đối chiếu thêm [MDN: select multiple](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select#selecting_multiple_options):

| Dữ kiện của control | Kỳ vọng khi thu trong bản mẫu |
|---|---|
| Checkbox `topic=events` đang chọn | Có một entry `topic` mang `events` |
| Bỏ chọn checkbox đó | Không có entry tương ứng, không tự sinh `false` |
| Hai format được chọn trong select multiple | Có hai entry tên `format` |
| Input readonly có `name=lang`, giá trị `vi` | Vẫn có `lang=vi` |
| Input có `name=disabledNote` nhưng disabled | Không có entry `disabledNote` |
| Input readonly không có name | Không có entry từ control đó |
| Select ngoài form nhưng có `form=plan-form` | Có entry `pace` nếu đang đủ điều kiện |
| Marker hidden có name | Vẫn có thể được thu; hidden không có nghĩa là bí mật |

`readonly` và `disabled` không phải hai cách viết thay thế nhau. Trường readonly dùng để biểu diễn giá trị không cho sửa bằng giao diện nhưng vẫn có thể tham gia dữ liệu; trường disabled không được thu theo đường thông thường đang xét. Nếu ứng dụng chỉ đổi thuộc tính để làm mờ điều khiển trong lúc đang xử lý, hãy xác định snapshot trước hay sau thay đổi đó. [MDN: readonly](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/readonly)

Ẩn bằng CSS cũng không phải chính sách loại dữ liệu. Nếu không cần một trường trong một hợp đồng, đừng chỉ tin vào việc người đọc không nhìn thấy nó. Thiết kế phạm vi control ngay từ đầu, rồi kiểm tra lại bộ dữ liệu tạo ra.

Thuộc tính disabled của `fieldset` có quy tắc riêng, gồm ngoại lệ liên quan `legend` đầu tiên. Khi mở rộng mẫu sang nhóm bị vô hiệu hóa, kiểm chứng đúng control cụ thể thay vì suy mọi con đều có cùng trạng thái. Bản mẫu không đặt control trong legend, để phép thử chính không phụ thuộc ngoại lệ này. [MDN: disabled](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/disabled)

## 4. Đọc và sửa danh sách mà không đánh mất những tên lặp

`get(name)` trả về **giá trị đầu tiên**; nếu không có tên đó thì trả `null`. Nó phù hợp khi hợp đồng yêu cầu một giá trị và mã đã kiểm tra số lượng, không phù hợp để âm thầm rút một nhóm thành một mục. [MDN: get()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/get)

`getAll(name)` trả về toàn bộ giá trị của tên; khi thiếu thì là mảng rỗng. Với field nhiều lựa chọn, đây là bước đọc trước khi kiểm tra từng giá trị. [MDN: getAll()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/getAll)

`append()` thêm một entry; nó không xóa giá trị cũ. Các giá trị không phải Blob/File được chuyển thành chuỗi, nên không dùng việc truyền số hay boolean để kỳ vọng khôi phục kiểu tự động. [MDN: append()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/append)

`set()` giữ một giá trị cho tên đó, thay các giá trị cùng tên đã có; nếu chưa có thì thêm mới. `delete()` xóa các entry mang tên đã chỉ định, không phải chỉ xóa một mục được chọn theo giá trị. [MDN: set()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/set), [MDN: delete()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/delete)

Ví dụ sau độc lập với HTML chính. Mỗi dòng chú thích là kỳ vọng từ chính dữ kiện đã tạo, không phải kết quả máy chủ:

```javascript
const sample = new FormData();
sample.append("topic", "events");
sample.append("topic", "forms");
sample.append("rounds", "2");

console.log(sample.get("topic"));    // "events"
console.log(sample.getAll("topic")); // ["events", "forms"]
console.log(sample.get("missing"));  // null
console.log(sample.getAll("missing")); // []

sample.set("topic", "layout");
console.log(sample.getAll("topic")); // ["layout"]

sample.append("topic", "events");
sample.delete("topic");
console.log(sample.has("topic"));    // false
console.log(sample.getAll("topic")); // []
```

Muốn kiểm kê, dùng iterator của `entries()` hoặc `for...of`. Một tên có thể xuất hiện trên nhiều dòng. Khi tạo dữ liệu hiển thị, bài chỉ chấp nhận giá trị chuỗi, rồi chép thành mảng cặp chuỗi; không đọc hay hiển thị nội dung File. [MDN: entries()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/entries)

Không vừa duyệt vừa sửa cùng một danh sách để triển khai chính sách lọc phức tạp. Cách dễ rà soát hơn trong bài là đọc một lượt, giải mã, rồi dựng **object FormData mới** từ model được phép. Không có rủi ro bỏ sót entry kế tiếp vì chính vòng duyệt đang xóa phần tử.

## 5. formdata là điểm tham gia xây dữ liệu, không phải thông báo đã gửi

Constructor nhận form có thể làm sự kiện `formdata` xuất hiện. Handler nhận object ở `event.formData` và có thể sửa bộ đó. Nó cũng liên quan đường gửi form thông thường, nên chỉ thấy event này chưa đủ kết luận dữ liệu đã rời thiết bị. [MDN: formdata event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/formdata_event)

Về đường truyền, thuật toán dựng entry list của [HTML Standard](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list) hiện khởi tạo formdata với bubbles=true; sự kiện không có quyền hủy. Trang MDN về event hiện có mô tả bubble khác, nên đối chiếu thuật toán chuẩn khi cần quyết định này. Demo không phụ thuộc ủy quyền: listener gắn ngay form được sở hữu, kiểm tra event.target và chỉ sửa event.formData của lượt ấy. Không gọi preventDefault để thay cho kiểm tra model.

Bài đăng ký trực tiếp trên đúng form. Handler chỉ đặt một marker cố định `collector=forms-006-v1`, không gọi constructor lần nữa. Khi constructor trả về, bước đọc model thấy marker của lượt xây. `set()` được dùng vì schema của marker là một giá trị, không phải lịch sử nhiều lần.

Nếu chia hệ thống thành nhiều thành phần, hãy chỉ định ai có quyền thêm hoặc sửa một tên. Hai handler cùng viết `schema` nhưng hiểu khác nhau khiến dữ liệu phụ thuộc thứ tự đăng ký. Việc một hook đã chạy không thay thế kiểm tra cuối ở nơi sử dụng bộ dữ liệu.

Không tạo `new FormData(form)` bên trong handler `formdata` của cùng form. Đây không phải cách lấy lại “bản mới hơn”; nó tham gia lại quá trình đang xây và không phải hợp đồng hỗ trợ lồng tùy ý. Dùng object đã được event trao. Với thay đổi cần `await`, xử lý bằng một quy trình rõ ràng bên ngoài hook; đừng kỳ vọng quá trình xây chờ promise của listener.

Trong phòng thử, marker chỉ là công cụ giúp quan sát lượt xây; nó bị bỏ khỏi bộ tối thiểu. Không có mật khẩu, token hay định danh người dùng được thêm vào hook. Một hook tiện lợi không phải lý do để thu thêm dữ liệu ngoài mục đích của thao tác.

### Luồng thu, giải mã và công bố trong phòng thử

Sơ đồ mô tả chính sách ứng dụng; một lượt so sánh thiếu snapshot trả sớm, còn lỗi model không tự xóa snapshot thô. Hook chỉ bổ sung dữ liệu ngay trong quá trình xây, không điều phối một lượt gửi.

```mermaid
flowchart TD
    A["Người học gọi một lệnh đọc"] --> B{"Instance còn hoạt động?"}
    B -->|Không| X["Không nhận công việc"]
    B -->|Có| C{"Đang so sánh nhưng chưa có snapshot?"}
    C -->|Có| D["Báo cần chụp trước, không xây bộ mới"]
    C -->|Không| E["Dựng raw từ control đủ điều kiện"]
    E --> F["Hook của đúng form đặt collector"]
    F --> G["Chép cặp chuỗi; giữ raw nếu là lệnh chụp"]
    G --> H["Thử giải mã và hiển thị model hoặc lý do lỗi"]
    H --> I{"Lệnh dựng tối thiểu?"}
    I -->|Có| J{"Model hợp lệ?"}
    J -->|Không| K["Không công bố bộ tối thiểu của lượt này"]
    J -->|Có| L["Tạo FormData rỗng từ field của model được phép"]
    L --> M["Hiển thị cặp tối thiểu, không gửi"]
    I -->|Không| N["So cặp với snapshot hoặc báo kết quả chụp"]
    O["Chủ sở hữu gọi dispose"] --> P["Đặt disposed, bỏ saved và abort sáu đăng ký"]
    P --> X
```

## 6. Ví dụ hoàn chỉnh: kiểm kê rồi dựng một kế hoạch tối thiểu

Tạo file `formdata-lab.html`, chép toàn bộ mã dưới đây và mở trong trình duyệt hiện đại hỗ trợ FormData, `formdata` và listener nhận AbortSignal. Dùng môi trường phát triển cục bộ thông thường. Trang không tải thư viện, không có file picker, không dùng storage và không gọi mạng.

Mọi giá trị editable đều là select hoặc checkbox có lựa chọn giả định định trước. Hai input văn bản chỉ đọc dùng để đối chiếu `name`/`readonly`; không nhập dữ liệu cá nhân vào bản thử.

Các lệnh có trách nhiệm khác nhau:

- **Chụp hiện tại:** tạo bộ mới, giữ chính FormData đó làm snapshot và giải mã thử.
- **So với ảnh chụp:** tạo bộ mới, so cặp chuỗi hiện tại với snapshot cũ; không thay snapshot đã giữ.
- **Dựng bộ tối thiểu:** thu mới, giải mã theo schema rồi dựng một FormData rỗng bằng những field được cho phép.
- **Gỡ phòng thử:** kết thúc instance, xóa tham chiếu snapshot và vô hiệu hóa các control; không xóa file bài học.

Đầu vào ban đầu gồm `course=dom`, hai topic `events/forms`, hai format `text/demo`, `rounds=2`, review có chọn, `lang=vi`, marker nội bộ và `pace=steady` ở ngoài form. Vì raw list giữ hai nhóm lặp nên không dùng số tên duy nhất để thay cho số entry.

### Hợp đồng đầu vào và đầu ra của sản phẩm mẫu

Các giá trị dưới đây thuộc đúng markup gốc. Mỗi hàng là một lần tải mới, trừ khi đã nêu chuỗi thao tác; hook chỉ đếm việc tạo raw từ form, không đếm FormData rỗng.

| Đầu vào và lệnh | Đầu ra có thể nghiệm thu |
|---|---|
| Vừa tải, chưa bấm lệnh | count=0; chưa có snapshot hoặc model |
| Bấm So với ảnh chụp trước khi chụp | Yêu cầu chụp trước; count vẫn 0 |
| Bản gốc, bấm Chụp hiện tại | count=1; raw 11 entry; rounds là số 2 trong model |
| Bản gốc, bấm Dựng bộ tối thiểu | count=1; tối thiểu 10 entry; không có internalHint/collector, có schema |
| Chụp rồi đổi course thành forms và So | count=2; raw mới khác snapshot; snapshot vẫn course=dom |
| Bỏ hết format rồi Dựng bộ tối thiểu | Hook vẫn chạy; model bị từ chối và không có payload mới |
| Chụp rồi Gỡ phòng thử | Bỏ tham chiếu saved, xóa bảng dữ liệu và không nhận lệnh mới |

**Biên dữ liệu rỗng:** Không có topic vẫn hợp lệ vì schema cho phép mảng rỗng; không có format lại là lỗi vì hợp đồng yêu cầu tối thiểu một lựa chọn. Đừng dùng một quy tắc “field nào thiếu cũng là lỗi” cho cả hai nhóm.

**Biên snapshot thô không hợp lệ:** Nếu bấm Chụp khi format rỗng, code vẫn giữ raw để quan sát nhưng không có model hợp lệ. Snapshot thô là bằng chứng đã thu một thời điểm, không phải kế hoạch được chấp nhận; bộ tối thiểu luôn phải đi qua decode thành công.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử FormData cục bộ</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 66rem;
      margin: 2rem auto; padding: 0 1rem; }
    fieldset { margin: 1rem 0; border: 1px solid #64748b; }
    label { display: block; margin: .6rem 0; }
    input, select, button { font: inherit; }
    select[multiple] { min-width: 12rem; }
    button { margin: .3rem; padding: .5rem .8rem; }
    :focus-visible { outline: 3px solid #075985; outline-offset: 3px; }
    .panels { display: grid; gap: 1rem;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr)); }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f1f5f9; padding: 1rem; min-height: 5rem; }
    .notice { border-left: .3rem solid #075985; padding-left: 1rem; }
  </style>
</head>
<body>
<main id="lab">
  <h1>Kiểm kê dữ liệu của kế hoạch học giả định</h1>
  <p class="notice">Chỉ có lựa chọn mẫu. Không gửi mạng, không lưu lâu dài.
    Sửa lựa chọn chưa làm snapshot đã giữ thay đổi.</p>

  <form id="plan-form" autocomplete="off">
    <fieldset id="choices">
      <legend>Dữ kiện kế hoạch</legend>
      <label>Khóa mẫu
        <select name="course">
          <option value="dom" selected>DOM</option>
          <option value="events">Sự kiện</option>
          <option value="forms">Biểu mẫu</option>
        </select>
      </label>
      <fieldset>
        <legend>Chủ đề muốn ôn, có thể không chọn</legend>
        <label><input type="checkbox" name="topic" value="events" checked> Sự kiện</label>
        <label><input type="checkbox" name="topic" value="forms" checked> Biểu mẫu</label>
        <label><input type="checkbox" name="topic" value="layout"> Bố cục</label>
      </fieldset>
      <label>Cách đọc, cần ít nhất một lựa chọn
        <select name="format" multiple size="3" aria-describedby="multi-help">
          <option value="text" selected>Văn bản</option>
          <option value="demo" selected>Ví dụ</option>
          <option value="quiz">Câu hỏi</option>
        </select>
      </label>
      <p id="multi-help">Dùng cách chọn nhiều mục của thiết bị đang dùng;
        kiểm tra các mục đang được chọn trước khi chụp.</p>
      <label>Số lượt ôn
        <select name="rounds">
          <option value="1">1</option>
          <option value="2" selected>2</option>
          <option value="3">3</option>
        </select>
      </label>
      <label><input type="checkbox" name="review" value="yes" checked>
        Có phần tự ôn</label>
      <label>Ngôn ngữ mẫu, chỉ đọc
        <input name="lang" value="vi" readonly>
      </label>
      <input type="hidden" name="internalHint" value="local-demo-17">
      <label>Control disabled, chỉ để đối chiếu
        <input name="disabledNote" value="khong-dua-vao" disabled>
      </label>
      <label>Control không có name, chỉ để đối chiếu
        <input value="chi-hien-thi" readonly>
      </label>
    </fieldset>
  </form>

  <label>Nhịp học, control ở ngoài form nhưng có owner
    <select id="pace" name="pace" form="plan-form">
      <option value="steady" selected>Đều</option>
      <option value="slow">Chậm</option>
    </select>
  </label>

  <p>
    <button id="capture" type="button">Chụp hiện tại</button>
    <button id="compare" type="button">So với ảnh chụp</button>
    <button id="minimal" type="button">Dựng bộ tối thiểu</button>
    <button id="dispose" type="button">Gỡ phòng thử</button>
  </p>
  <p id="status" role="status">Chưa thu dữ liệu.</p>
  <p>Số lượt hook formdata: <output id="count">0</output>.</p>

  <div class="panels">
    <section><h2>Entry của lượt vừa thu</h2><pre id="raw">Chưa có.</pre></section>
    <section><h2>Snapshot được giữ</h2><pre id="saved">Chưa chụp.</pre></section>
    <section><h2>Model giải mã</h2><pre id="model">Chưa có.</pre></section>
    <section><h2>Entry tối thiểu của lượt này</h2><pre id="payload">Chưa dựng.</pre></section>
  </div>
</main>
<script>
(() => {
  "use strict";
  const root = document.querySelector("#lab");
  const form = root.querySelector("#plan-form");
  const captureButton = root.querySelector("#capture");
  const compareButton = root.querySelector("#compare");
  const minimalButton = root.querySelector("#minimal");
  const disposeButton = root.querySelector("#dispose");
  const status = root.querySelector("#status");
  const count = root.querySelector("#count");
  const rawOutput = root.querySelector("#raw");
  const savedOutput = root.querySelector("#saved");
  const modelOutput = root.querySelector("#model");
  const payloadOutput = root.querySelector("#payload");

  const controller = new AbortController();
  let disposed = false;
  let saved = null;
  let constructions = 0;

  const domains = {
    course: new Set(["dom", "events", "forms"]),
    topic: new Set(["events", "forms", "layout"]),
    format: new Set(["text", "demo", "quiz"]),
    rounds: new Set(["1", "2", "3"]),
    pace: new Set(["steady", "slow"])
  };
  const knownNames = new Set([
    "course", "topic", "format", "rounds", "review", "lang", "pace",
    "internalHint", "collector"
  ]);

  function listen(target, type, handler) {
    target.addEventListener(type, handler, { signal: controller.signal });
  }

  function rows(data) {
    const result = [];
    for (const [name, value] of data) {
      if (typeof value !== "string") {
        throw new Error("Phòng thử chỉ nhận chuỗi, không đọc nội dung file.");
      }
      result.push([name, value]);
    }
    return result;
  }

  function one(data, name) {
    const values = data.getAll(name);
    if (values.length !== 1 || typeof values[0] !== "string") {
      throw new Error("Cần đúng một giá trị chuỗi cho " + name + ".");
    }
    return values[0];
  }

  function choice(data, name) {
    const value = one(data, name);
    if (!domains[name].has(value)) {
      throw new Error("Giá trị ngoài miền của " + name + ".");
    }
    return value;
  }

  function many(data, name, minimum) {
    const values = data.getAll(name);
    if (values.length < minimum || values.length > domains[name].size) {
      throw new Error("Số lựa chọn không hợp lệ cho " + name + ".");
    }
    if (values.some(value => typeof value !== "string" || !domains[name].has(value))) {
      throw new Error("Có giá trị không được phép trong " + name + ".");
    }
    if (new Set(values).size !== values.length) {
      throw new Error("Có lựa chọn trùng giá trị trong " + name + ".");
    }
    return [...values];
  }

  function decode(data) {
    for (const [name, value] of data) {
      if (!knownNames.has(name) || typeof value !== "string") {
        throw new Error("Bộ thu không còn đúng schema của phòng thử.");
      }
    }
    if (one(data, "lang") !== "vi" ||
        one(data, "internalHint") !== "local-demo-17" ||
        one(data, "collector") !== "forms-006-v1") {
      throw new Error("Sai marker hoặc ngôn ngữ mẫu.");
    }
    const review = data.getAll("review");
    if (review.length > 1 ||
        (review.length === 1 && review[0] !== "yes")) {
      throw new Error("Review chỉ được vắng mặt hoặc có một giá trị yes.");
    }
    const roundsText = choice(data, "rounds");
    return {
      schema: "learning-plan-v1",
      course: choice(data, "course"),
      topics: many(data, "topic", 0),
      formats: many(data, "format", 1),
      rounds: Number(roundsText),
      review: review.length === 1,
      pace: choice(data, "pace"),
      lang: "vi"
    };
  }

  function buildMinimal(model) {
    const data = new FormData();
    data.set("schema", model.schema);
    data.set("course", model.course);
    for (const topic of model.topics) data.append("topic", topic);
    for (const format of model.formats) data.append("format", format);
    data.set("rounds", String(model.rounds));
    data.set("review", model.review ? "yes" : "no");
    data.set("pace", model.pace);
    data.set("lang", model.lang);
    return data;
  }

  function showModel(raw) {
    try {
      const model = decode(raw);
      modelOutput.textContent = JSON.stringify(model, null, 2);
      return model;
    } catch (error) {
      modelOutput.textContent = "Không tạo model: " + error.message;
      return null;
    }
  }

  function run(action) {
    if (disposed) return;
    if (action === "compare" && saved === null) {
      status.textContent = "Hãy chụp một snapshot trước khi so sánh.";
      return;
    }
    payloadOutput.textContent = "Chưa dựng bộ tối thiểu ở lượt này.";
    try {
      const raw = new FormData(form);
      if (disposed) return;
      const currentRows = rows(raw);
      rawOutput.textContent = JSON.stringify(currentRows, null, 2);

      if (action === "capture") {
        saved = raw;
        savedOutput.textContent = JSON.stringify(rows(saved), null, 2);
      }
      const model = showModel(raw);
      if (action === "minimal") {
        if (model === null) {
          status.textContent = "Chưa dựng bộ tối thiểu vì model không hợp lệ.";
          return;
        }
        const minimal = buildMinimal(model);
        payloadOutput.textContent = JSON.stringify(rows(minimal), null, 2);
        status.textContent = "Đã dựng bộ tối thiểu, không gửi đi đâu.";
        return;
      }
      if (action === "compare") {
        const same = JSON.stringify(rows(saved)) === JSON.stringify(currentRows);
        status.textContent = same
          ? "Entry hiện tại giống snapshot đã giữ. Snapshot không bị thay."
          : "Entry hiện tại khác snapshot đã giữ. Snapshot không bị thay.";
        return;
      }
      status.textContent = model === null
        ? "Đã giữ snapshot thô; model chưa hợp lệ, xem lý do trong bảng."
        : "Đã giữ snapshot hiện tại và giải mã model.";
    } catch (error) {
      rawOutput.textContent = "Lượt thu không hoàn tất: " + error.message;
      modelOutput.textContent = "Không công bố model cho lượt này.";
      status.textContent = "Không hoàn tất thao tác; không gửi dữ liệu.";
    }
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    saved = null;
    controller.abort();
    for (const control of root.querySelectorAll("input, select, button")) {
      control.disabled = true;
    }
    rawOutput.textContent = "Đã gỡ, không giữ dữ liệu lượt thu.";
    savedOutput.textContent = "Đã bỏ tham chiếu snapshot.";
    modelOutput.textContent = "Đã gỡ.";
    payloadOutput.textContent = "Đã gỡ.";
    status.textContent = "Phòng thử đã dừng; tải lại trang để tạo instance mới.";
  }

  listen(form, "submit", event => event.preventDefault());
  listen(form, "formdata", event => {
    if (disposed || event.target !== form) return;
    event.formData.set("collector", "forms-006-v1");
    constructions += 1;
    count.textContent = String(constructions);
  });
  listen(captureButton, "click", () => run("capture"));
  listen(compareButton, "click", () => run("compare"));
  listen(minimalButton, "click", () => run("minimal"));
  listen(disposeButton, "click", dispose);
})();
</script>
</body>
</html>
```

### Đối chiếu đầu ra ban đầu

Ngay sau khi tải, không có lượt thu và count là `0`. Bấm **Chụp hiện tại** một lần làm hook chạy một lần, count thành `1`, snapshot được giữ. Với đúng markup gốc, raw list có **11 entry**: một course, hai topic, hai format, rounds, review, lang, internalHint, pace và collector.

Model ban đầu có `rounds: 2`, `review: true`, mảng topics gồm events/forms và formats gồm text/demo. Đây là chuyển đổi có chủ đích trong `decode()`, không phải kiểu mà FormData tự suy.

Bấm **Dựng bộ tối thiểu** tạo thêm một bộ raw từ form nên count tăng một. Object tối thiểu bắt đầu bằng `new FormData()` không nhận form, vì vậy không làm hook của form chạy thêm. Bộ tối thiểu có **10 entry** ở ca đầu: hai marker raw bị bỏ, một schema được thêm và review được biểu diễn theo hợp đồng đã chọn. Chênh lệch số lượng giúp rà soát, nhưng không chứng minh từng tên và giá trị đã đúng.

Bỏ cả hai topic đang chọn rồi dựng tối thiểu: `topics` là mảng rỗng và không có entry `topic`; các trường khác vẫn hợp lệ. Bỏ chọn review: raw không có review, model là `false`, bộ tối thiểu có `review=no` theo hợp đồng của ví dụ.

### Vì sao chọn cách viết này?

**Một lượt thu có một nơi điều phối.** `run()` tạo đúng một raw FormData cho mỗi thao tác thực sự cần đọc. Hook chỉ bổ sung marker, không tự tạo thêm, không gửi hay giữ lịch sử. Một lần bấm không âm thầm tạo nhiều snapshot có thời điểm khác nhau.

**Đọc nhóm bằng toàn bộ giá trị.** `one()` kiểm tra số lượng trước khi lấy phần tử đầu; `many()` kiểm tra miền, số lượng và giá trị trùng. Nếu markup bị sửa sai, bộ giải mã báo lỗi thay vì âm thầm chọn một giá trị trông hợp lý.

**Bộ thô và bộ tối thiểu có trách nhiệm khác nhau.** Raw chỉ để kiểm kê các control giả định của phòng thử. Model nói điều ứng dụng hiểu; bộ tối thiểu chỉ mang những gì hợp đồng kế hoạch cần. Không có thao tác copy mọi entry chưa biết rồi hy vọng bên nhận bỏ qua.

**So sánh dữ liệu, không so danh tính object.** Hai lần constructor chắc chắn có thể tạo hai object khác nhau dù entry giống nhau. `rows()` lấy dữ kiện chuỗi theo thứ tự, rồi phép so sánh trong bài xét chính những cặp đó. Nó là phép so snapshot của phòng thử, không phải thuật toán so mọi tài liệu hay mọi đối tượng File.

**Dữ liệu chỉ được in thành văn bản.** `textContent` hiển thị JSON của các cặp mẫu; không cần biến chuỗi thành HTML. Bản mẫu không lấy dữ liệu ngoài control được giao, không có log toàn trang và không giữ file hoặc tham chiếu Event.

**Cleanup bao phủ cả ảnh chụp.** Abort sáu đăng ký kết thúc các lệnh của instance; bỏ `saved` thu hồi tham chiếu dữ liệu đã giữ. Tải lại trang tạo một instance mới, không cố tái dùng controller đã abort. Ngữ cảnh giáo dục này không có lý do giữ lịch sử sau khi gỡ.

## 7. Giải mã theo schema trước khi chọn định dạng tiếp theo

Một số thao tác ngắn nhưng thay đổi ý nghĩa dữ liệu. `Object.fromEntries(data)` tạo object từ các cặp và chỉ có thể giữ một property cho một key; không dùng nó để bảo toàn một nhóm nhiều giá trị. Phép chuyển đổi này cũng không kiểm tra miền lựa chọn hoặc biến chuỗi thành kiểu nghiệp vụ. [MDN: Object.fromEntries()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/fromEntries)

Trong bài mẫu, schema nêu rõ:

| Field của model | Ràng buộc của phòng thử |
|---|---|
| course | Đúng một chuỗi trong ba khóa mẫu |
| topics | Mảng từ 0 đến 3 giá trị thuộc miền, không trùng |
| formats | Mảng từ 1 đến 3 giá trị thuộc miền, không trùng |
| rounds | Nhận từ chuỗi `1`, `2`, `3`, sau đó chuyển thành số |
| review | Vắng mặt hoặc đúng một `yes` ở raw; trở thành boolean trong model |
| pace | Đúng một lựa chọn `steady` hoặc `slow` |
| lang | Chỉ nhận `vi` trong bản thử này |

Ở đây `Number()` chỉ được gọi **sau** khi chuỗi đã nằm trong tập cho phép. Không lấy `Number("")` rồi coi `0` là lựa chọn hợp lệ. Với một biểu mẫu nhận số tự do, cần thiết kế riêng cách xử lý rỗng, cú pháp, hữu hạn, nguyên, đơn vị và miền giá trị; không kéo dài bộ chuyển của ba lựa chọn cố định thành validator tổng quát.

Tương tự, một tên đáng lẽ chỉ có một entry nhưng xuất hiện hai lần là lỗi schema đáng báo. Dùng `get()` trước rồi bỏ qua phần còn lại sẽ che lỗi cấu trúc. Ngược lại, một nhóm nhiều lựa chọn không nên bị từ chối chỉ vì có nhiều entry cùng tên: điều kiện cần kiểm tra là miền và ý nghĩa của từng giá trị.

Một checkbox vắng mặt chưa tự nói “khách hàng không muốn dịch vụ” trong mọi hệ thống. Trong phòng thử, nó có nghĩa false vì hợp đồng đã chọn như vậy. Nếu biểu mẫu có thể bỏ hẳn nhóm không áp dụng hoặc không được phép sửa, hãy phân biệt `không áp dụng`, `chưa có dữ liệu` và `false` trước khi thiết kế cách thu.

Không suy một cấu trúc lồng từ các tên chấm hoặc dấu ngoặc. Nếu đích nhận JSON với `preferences.topics`, hãy dựng một object đã giải mã đúng hình dạng ấy. Nếu đích nhận entry lặp, hãy giữ entry lặp. Định dạng trung gian không quyết định hộ cấu trúc nghiệp vụ.

## 8. Dữ liệu tối thiểu và ranh giới của một bộ FormData

Điều tốt nhất là không đưa dữ liệu không cần vào phạm vi thu ngay từ đầu. Việc dựng một bộ tối thiểu sau raw là kỹ thuật minh họa trong một form chỉ chứa dữ kiện giả định; nó không biến một form lẫn dữ liệu nhạy cảm thành an toàn để kiểm kê hoặc log.

Khi dùng trong sản phẩm, hãy xác định các câu hỏi trước khi chọn constructor:

- Lệnh này phục vụ công việc nào, cần chính xác những trường nào?
- Một form có chứa control của nhiều thao tác không liên quan không?
- Field hiển thị chỉ để trợ giúp có thật sự cần tham gia dữ liệu không?
- Có trường được bổ sung bởi `formdata` handler mà nơi gọi chưa biết không?
- Dữ liệu sau thu được giữ bao lâu, ai còn tham chiếu và khi nào phải bỏ?

Danh sách cho phép của model không phải quy tắc phân quyền. Trong một ứng dụng có máy chủ, bên nhận vẫn phải kiểm tra dữ liệu và quyền theo ngữ cảnh của chính nó. Marker readonly, hidden hay giá trị select trong giao diện không phải xác nhận quyền của người dùng. [MDN: hidden không phải ranh giới bảo mật](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/hidden) Bài chỉ thu và phân tích cục bộ; không thực hiện bất kỳ phép thử nào nhằm né kiểm tra.

Nếu FormData có giá trị File, đó là một kiểu khác với chuỗi. Đừng ép mọi entry qua `String(value)` rồi coi như đã xử lý file đúng. Mẫu cố tình từ chối kiểu không phải chuỗi, không có file picker và không gọi phương thức đọc nội dung file. Một tính năng nhận tệp thật cần một thiết kế khác về mục đích, đồng ý, giới hạn và vòng đời dữ liệu.

Khi một quy trình khác thật sự dùng FormData làm body của Fetch, trình duyệt cần tạo phần mã hóa multipart phù hợp. Không tự gán `Content-Type: multipart/form-data` mà thiếu boundary do trình duyệt quản lý; đó là lỗi tích hợp thường gặp. Phần gửi không được thực thi trong bài này. [MDN: Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects)

Tạo FormData, nhận formdata event hay có một JSON hiển thị trên trang đều không xác nhận việc lưu thành công. Đừng đặt nhãn “Đã gửi” cho các nút trong phòng thử. Nhãn đúng là “Đã dựng bộ tối thiểu, không gửi đi đâu”.

## 9. Snapshot gặp tác vụ bất đồng bộ: chọn chủ sở hữu kết quả

FormData là object có thể sửa. Sau khi truyền cùng một object cho một helper, helper gọi `set()` sẽ sửa dữ liệu mà nơi khác đang giữ. Không thể bảo vệ entry list chỉ bằng `Object.freeze(data)` rồi coi các phương thức của nó hết tác dụng. Nếu một phần chỉ cần dữ liệu model, hãy truyền các chuỗi, số, boolean và mảng đã sao riêng với hợp đồng rõ ràng.

Phòng thử không có tác vụ chậm, nhưng thiết kế tích hợp cần xác định hai chế độ khác nhau:

1. **Xử lý snapshot đã được xác nhận:** kết quả phải ghi rõ nó thuộc snapshot nào; sửa form về sau không âm thầm đổi đầu vào của việc đang làm.
2. **Chỉ hiển thị đề xuất mới nhất:** khi dữ liệu đổi, thu hồi quyền công bố kết quả cũ, rồi tạo việc mới theo chính sách của thành phần.

Ví dụ, ở chế độ đề xuất mới nhất, mỗi lượt có số thứ tự. Khi hoàn tất, callback kiểm tra instance còn sống và số thứ tự vẫn là lượt hiện hành trước khi cập nhật UI. Nếu helper hỗ trợ AbortSignal thì dùng signal để đề nghị dừng, nhưng vẫn cần chặn kết quả muộn ở nơi nhận. Không chỉ kiểm tra control còn nối DOM: cùng một node có thể đã chứa lựa chọn của lượt mới.

Không đưa thao tác thu vào một microtask hay timeout chỉ vì tên API có chữ “data”. Nếu không có yêu cầu chậm, việc thu tại callback lệnh rõ ràng hơn và dễ kiểm thử hơn. Mẫu chủ ý không quan sát từng phím hay tự chụp liên tục; người học quyết định lúc đọc bằng các nút có nhãn.

Một mô hình đã giải mã cũng không tự đồng bộ trở lại form. Nếu sau này có nút “Áp dụng kế hoạch”, hãy coi đó là lệnh ghi riêng với quy tắc cập nhật control và UI, không sửa entry list rồi mong giao diện tự nhận.

## 10. Kiểm thử bằng đầu ra quan sát được, không chỉ bằng console

Mỗi ca sau dùng một lần tải trang mới, trừ khi trong cùng hàng đã nêu chuỗi bước. Chỉ thao tác trên các lựa chọn mẫu. Các ca không cần dịch vụ, tài khoản hay dữ liệu ngoài trang.

| Ca | Thao tác | Kết quả cần quan sát |
|---|---|---|
| Ảnh đầu tiên | Bấm Chụp hiện tại | Hook 1; raw có 11 entry; model rounds là số 2 |
| Không thay gì | Chụp rồi So với ảnh chụp | Hook 2; thông báo giống; snapshot không bị thay |
| Sửa rồi so | Chụp, đổi course sang forms, bấm So | Raw course=forms; snapshot course=dom; thông báo khác |
| Giá trị ngoài form | Chụp, đổi Nhịp học sang chậm, bấm So | Raw pace=slow; snapshot pace=steady |
| Checkbox vắng | Bỏ chọn review, dựng tối thiểu | Raw thiếu review; model false; tối thiểu review=no |
| Không còn topic | Bỏ chọn mọi topic, dựng tối thiểu | Model topics=[]; bộ tối thiểu không có topic |
| Thiếu format | Bỏ chọn mọi format, dựng tối thiểu | Báo lỗi model; không công bố bộ tối thiểu của lượt này |
| Phân biệt disabled/name | Chụp bản gốc | Không có disabledNote và không có entry của input không tên |
| Kiểm kê tối thiểu | Chụp rồi dựng tối thiểu ở bản gốc | Raw có 11 entry, tối thiểu có 10; kiểm tra riêng marker và schema |
| Kết thúc instance | Chụp rồi bấm Gỡ | Snapshot bị bỏ; các nút/control vô hiệu; nội dung bài vẫn đọc được |

Khi kiểm tra sự khác nhau giữa raw và tối thiểu, đọc tên và giá trị từng entry, không chỉ đếm chiều dài. Ở dữ kiện ban đầu, bỏ `internalHint` và `collector` rồi thêm `schema` làm số entry giảm từ 11 xuống 10. Một bộ sai vẫn có thể có đúng 10 entry nếu bỏ nhầm một tên rồi thêm thừa một tên khác.

Phép thử JavaScript thuần cho `append/getAll/set/delete` có thể chạy độc lập mà không cần DOM. Ngược lại, một mock FormData trong Node không chứng minh trình duyệt đã xác định đúng form owner, selectedness, disabled state hoặc đã phát formdata đúng cách. Kiểm thử trình duyệt thật phải kiểm tra đúng những điều đó; đừng báo một test mô phỏng là kiểm thử tích hợp native.

Để chẩn đoán một entry mất, ghi nhận có phạm vi: tên dự kiến, control owner, disabled, checked/selected, thời điểm constructor, handler nào sửa formdata. Không cần log cả form của ứng dụng thật. Phòng thử hiển thị toàn bộ raw chỉ vì mọi control và giá trị đều là dữ kiện mẫu định trước.

## Lỗi thường gặp và cách sửa

Lần theo lớp làm mất ý nghĩa trước khi sửa API. Các hướng sửa dưới đây chỉ xét dữ kiện mẫu, không yêu cầu log form thật hoặc đọc dữ liệu ngoài phạm vi.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hai chủ đề được chọn nhưng model chỉ còn một | Dùng get hoặc Object.fromEntries quá sớm làm mất cấu trúc tên lặp | Đọc getAll cho topic/format rồi kiểm tra từng phần tử; kiểm kê raw trước khi kết luận lỗi checkbox |
| Rounds thiếu/rỗng thành 0 hoặc dữ liệu sai thành NaN | Ép kiểu trước khi kiểm tra số lượng và miền che lỗi schema | Dùng one để đòi đúng một chuỗi, kiểm tra tập 1/2/3 rồi mới Number; không tự bù bằng ép kiểu |
| Raw thiếu field vừa bị làm mờ hoặc có field readonly ngoài dự định | Disabled/readonly bị dùng như cùng một chính sách; thời điểm constructor có thể sau thao tác vô hiệu hóa | Chọn thời điểm thu rõ ràng, đối chiếu disabled, name và owner; loại field theo hợp đồng, không thu mọi value toàn trang |
| Hook đếm hai lần hoặc cố tạo FormData trong chính hook | Có hai nơi gọi constructor, nhiều lần mount hoặc tái tham gia quá trình đang xây | Một run tạo một raw, một mount sở hữu listener; trong hook chỉ dùng event.formData, không dựng lại form |
| Tối thiểu còn collector/internalHint hoặc raw bị đổi sau khi dựng | Tái dùng rồi xóa/sửa raw khiến hai vai trò chia sẻ cùng object | Giải mã raw và tạo new FormData rỗng từ field cho phép; đối chiếu tên lẫn giá trị thay vì chỉ đếm 10 |
| Helper làm ảnh chụp đổi hoặc freeze không bảo vệ entry | Truyền chung object có các phương thức sửa danh sách; freeze property không khóa nội trạng thái API | Quy định quyền sửa; truyền model/mảng chuỗi đã sao riêng hoặc dựng bộ độc lập, không coi snapshot là bất biến tự động |
| Đóng UI nhưng helper đến muộn vẫn ghi báo cáo | Hủy listener không thu hồi mọi callback đã được công việc phụ tạo | Chủ sở hữu đặt disposed/generation, hủy việc hợp tác dừng và chặn kết quả cũ; bản đồng bộ còn cần bỏ saved |
| Ghi nhãn Đã gửi sau constructor hoặc tự gán header multipart | Nhầm thu entry với vận chuyển; thiếu boundary làm sai phần mã hóa khi tích hợp | Trong bài chỉ báo Đã dựng, không gửi; quy trình gửi riêng phải quản lý xác nhận và để trình duyệt tạo Content-Type phù hợp |

## Bài thực hành

Các bài dùng dữ kiện riêng. Không sửa một bản demo rồi mang mọi thay đổi sang bài tiếp theo. Ghi kết quả mong đợi trước khi chạy; sau đó giải thích chênh lệch nếu có.

### Bài 1. Giữ nguyên nhóm nhiều giá trị

Tạo FormData rỗng, lần lượt thêm `topic=events`, `topic=forms`, `rounds=2`. Hãy nêu đầu ra của `get("topic")`, `getAll("topic")`, `get("missing")` và `getAll("missing")`. Sau đó `set("topic", "layout")` rồi `append("topic", "events")`. Viết danh sách entry cuối theo thứ tự và giải thích tại sao không còn forms.

Yêu cầu đầu ra là dữ liệu chính xác, không phải một ảnh console bị gấp. Không dùng DOM hay network trong bài này.

### Bài 2. Một snapshot, hai thời điểm

Dùng HTML gốc. Chụp khi course=dom và pace=steady. Sau đó đổi course=forms, pace=slow, bỏ review rồi bấm So với ảnh chụp. Liệt kê ba điểm khác nhau giữa raw mới và snapshot, nêu review của model mới và giải thích vì sao snapshot không tự đổi.

Tiếp tục bấm Dựng bộ tối thiểu trong cùng ca này. Chỉ ra những tên raw không được đưa vào bộ tối thiểu và cách review được biểu diễn. Không dùng số lượng entry làm lời giải duy nhất.

### Bài 3. Phân biệt thiếu field với giá trị sai

Không sửa HTML. Trong một đoạn JavaScript thử độc lập, tạo các fixture FormData chuỗi theo schema của `decode()` trong bài: ca A thiếu rounds; ca B có hai rounds đều là `2`; ca C có một rounds là chuỗi rỗng; ca D rounds là `2` nhưng không có format. Những field còn lại đúng như bản gốc, gồm collector và internalHint.

Với mỗi ca, chỉ ra điều kiện nào phải từ chối và không được công bố model. Sau đó tạo một ca hợp lệ không có topic và review; nêu model dự kiến cho hai field đó. Không “sửa” decoder bằng cách lấy giá trị đầu tiên hoặc âm thầm loại entry trùng.

### Bài 4. Thu ít hơn mà vẫn đủ công việc

Thiết kế một biến thể chỉ cần course, topics và rounds để tạo bản tóm tắt cục bộ. Đầu vào hợp lệ là course=events, topics=[forms, layout], rounds=3. Viết hàm dựng FormData mới từ model đã kiểm tra; nêu danh sách entry kỳ vọng. Không chuyển tiếp lang, pace, collector, internalHint hay mọi tên chưa biết.

Nêu thêm điểm gỡ dữ liệu của biến thể: khi đóng bảng tóm tắt, tham chiếu nào phải được bỏ, listener nào thuộc bảng, và callback chậm nếu có phải kiểm tra gì trước khi ghi UI. Không cần thêm một dịch vụ gửi dữ liệu.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

Bốn kết quả lần lượt là chuỗi events, mảng [events, forms], null và mảng rỗng. get lấy giá trị đầu tiên; getAll giữ cả nhóm, còn thiếu tên không tương đương chuỗi rỗng.

Sau set rồi append, danh sách theo thứ tự là:

```text
topic = layout
rounds = 2
topic = events
```

set thay entry topic đầu tại vị trí của nó và bỏ những entry topic còn lại; append thêm ở cuối danh sách, không chèn sát entry cùng tên. Vì vậy forms không còn, rounds vẫn nằm giữa hai topic cuối. Các giá trị vẫn là chuỗi.

### Đáp án bài 2

Snapshot giữ course=dom, pace=steady và review=yes. Raw mới có course=forms, pace=slow và không có review. Những topic/format còn nguyên; model mới có review=false theo quy ước decoder. Snapshot không đổi vì constructor trước đã chụp entry ở thời điểm khác, không giữ liên kết hai chiều với control.

Hook của lần Chụp và lần So đưa count từ 0 lên 2. Dựng tối thiểu sau đó tạo raw thứ ba nên count=3; object rỗng dùng cho payload không phát hook của form. Payload không có internalHint/collector, có schema=learning-plan-v1 và review=no. Với hai topic/hai format vẫn được chọn, raw lúc này có 10 entry còn payload vẫn có 10: số bằng nhau không chứng minh hai bộ mang cùng ý nghĩa.

### Đáp án bài 3

Để thử trực tiếp decode, đặt fixture trong bản thử riêng cùng phạm vi với các helper của demo, hoặc chép nhóm hàm thuần cùng domains/knownNames sang script thử. Không gọi decode từ Console như thể nó là hàm toàn cục: IIFE của mẫu cố ý không công khai nó.

| Fixture độc lập | Điều kiện từ chối đúng | Lý do không được công bố model |
|---|---|---|
| A thiếu rounds | one(rounds) nhận 0 giá trị | Không có số vòng được xác định; không tự mặc định thành 0 |
| B hai rounds đều 2 | one(rounds) nhận 2 giá trị | Trùng dữ kiện đơn vẫn là sai hình dạng dù nội dung giống nhau |
| C một rounds rỗng | one nhận một chuỗi, nhưng choice không thấy trong miền | Có field không có nghĩa giá trị thuộc 1/2/3 |
| D rounds=2 nhưng thiếu format | many(format,1) nhận mảng độ dài 0 | Đã qua số vòng nhưng vi phạm số cách đọc tối thiểu |

Ở fixture cuối hợp lệ, topics=[] và review=false. Đây là hai giá trị do schema đã chọn, không phải giá trị FormData tự tổng hợp. Nếu một hệ thống cần phân biệt không áp dụng với false thì phải thiết kế hợp đồng khác.

### Đáp án bài 4

Hàm dưới nhận model đã kiểm tra theo hợp đồng biến thể. Nó không nhận raw không rõ nguồn rồi tự cho là hợp lệ; việc giải mã phải kết thúc trước lời gọi.

```javascript
function buildSummaryData(checkedModel) {
  const data = new FormData();
  data.set("course", checkedModel.course);
  for (const topic of checkedModel.topics) {
    data.append("topic", topic);
  }
  data.set("rounds", String(checkedModel.rounds));
  return data;
}
```

Với đầu vào đã cho, thứ tự entry là course=events, topic=forms, topic=layout, rounds=3. rounds được mã hóa thành chuỗi; không có lang, pace, collector, internalHint hay field lạ vì hàm không duyệt nguồn để chuyển tiếp tất cả.

Khi đóng bảng, chủ sở hữu bỏ tham chiếu model/snapshot/payload mà bảng giữ, gỡ listener của nút bảng và đặt cờ kết thúc trước khi dọn việc phụ. Callback chậm phải kiểm tra instance còn sống và ticket/generation còn hiện hành trước khi ghi UI; signal hỗ trợ dừng không thay cho điều kiện nhận kết quả. Không cần mạng để thực hiện hoặc kiểm chứng hợp đồng này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao FormData giữ được nhiều entry cùng tên nhưng một object có một property cho tên đó lại không bảo toàn nhóm?
2. Constructor từ form có chứng nhận constraint validation hoặc xác nhận một lượt gửi thành công không?
3. Thay checkbox sau khi chụp, hoặc set trên bộ đã chụp, có tự đồng bộ bên còn lại không? Vì sao?
4. Vì sao readonly, disabled, hidden và control ngoài cây con không thể được gom thành một quy tắc “nhìn thấy thì thu”?
5. Vì sao handler formdata phải sửa object được trao ngay trong callback, thay vì dựng lại cùng form hoặc chờ promise rồi mới bổ sung?
6. Raw sai schema có thể được giữ để quan sát không, và ranh giới nào ngăn nó trở thành payload tối thiểu của bài?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. FormData dùng danh sách entry, nên tên lặp là một phần hình dạng dữ liệu. Object.fromEntries phải viết vào một property cho mỗi key; muốn model có mảng phải đọc cả nhóm và dựng mảng theo schema, không trông chờ phép chuyển đó giữ tất cả.
2. Không. Constructor tạo entry theo trạng thái tại lượt gọi; việc kiểm tra ràng buộc, giải mã nghiệp vụ, vận chuyển và xác nhận kết quả là những hợp đồng khác. Nút của bài chỉ được báo đã thu hoặc đã dựng cục bộ.
3. Không theo cả hai chiều. Entry được thu ở một thời điểm, còn FormData có trạng thái riêng có thể sửa bằng API; cập nhật DOM hay áp dụng model trở lại control là lệnh ứng dụng phải viết rõ.
4. Readonly vẫn có thể đóng góp, disabled bị loại ở đường đang xét, hidden không tự bị loại và owner có thể liên kết control ở ngoài form. Phải đối chiếu thuật toán cùng name, selected/checked và thời điểm thay trạng thái, không suy từ hình thức.
5. Hook tham gia quá trình xây hiện tại; object được trao là đích sửa đúng, còn tạo lại cùng form tái tham gia và có thể gây InvalidStateError. Listener không làm quá trình xây chờ promise, nên dữ liệu cần cho snapshot phải sẵn sàng đồng bộ hoặc được điều phối bên ngoài.
6. Được trong phòng thử chỉ có dữ kiện giả để phân tích, nhưng phải gắn nhãn snapshot thô. buildMinimal chỉ được gọi sau decode thành công; khi model null, payload của lượt này không được công bố. Đó không phải lý do cho phép log raw của form chứa dữ liệu riêng tư.

</details>

## Checklist trước khi xuất bản

- [ ] Phạm vi control và owner của form được nêu rõ; pace ngoài cây con vẫn được kiểm tra.
- [ ] Thời điểm constructor trùng ý định nút; không dùng bộ tạo lúc mount như dữ liệu hiện tại mãi mãi.
- [ ] Bản đầu tạo raw 11 entry đúng tên/giá trị; không lấy số tên duy nhất thay cho số entry.
- [ ] getAll giữ đủ nhóm topic/format; thiếu và trùng field đơn đều có nhánh giải mã xác định.
- [ ] Rounds chỉ chuyển kiểu sau kiểm tra miền; thiếu, rỗng và nhiều giá trị không thành số hợp lệ.
- [ ] Thiếu topic cho mảng rỗng, thiếu review cho false, nhưng thiếu format bị từ chối theo đúng schema.
- [ ] Hook gắn đúng form, chỉ sửa event.formData và không gọi constructor lồng hoặc công việc cần await.
- [ ] Bản tối thiểu được tạo mới, không có hai marker raw; đối chiếu riêng các entry dù tổng số bằng nhau.
- [ ] So sánh sau khi sửa form giữ snapshot cũ; helper không được sửa chung object ngoài quyền đã giao.
- [ ] Nội dung hiển thị bằng textContent và chỉ gồm dữ kiện mẫu; không đọc File, thu toàn trang hoặc gửi mạng.
- [ ] Dispose gọi lặp an toàn, abort sáu listener và bỏ saved; callback phụ nếu thêm phải kiểm tra quyền cập nhật.
- [ ] Báo cáo phân biệt test phương thức/mô phỏng với native owner/formdata trên trình duyệt; không gắn nhãn đã gửi cho constructor.

## Kết luận

Dùng FormData tốt bắt đầu từ một hợp đồng đọc dữ liệu: scope nào, thời điểm nào, tên đơn hay tên lặp, chuỗi nào phải chuyển kiểu và field nào không cần thu. Constructor cung cấp một bộ entry; ứng dụng vẫn phải giải mã, kiểm tra và đặt đúng tên cho kết quả.

Trong ví dụ, raw phục vụ quan sát, snapshot giữ một thời điểm, model diễn đạt kế hoạch và bộ tối thiểu chỉ chứa dữ kiện có mục đích. Tách bốn vai trò đó giúp nhận ra lỗi mất lựa chọn, snapshot cũ hoặc thu thừa mà không phải viết thêm một bộ quét control tùy tiện.

## Tài liệu tham khảo

- [WHATWG XMLHttpRequest: FormData](https://xhr.spec.whatwg.org/#interface-formdata): giao diện chuẩn, kiểu entry và thuật toán các phương thức.
- [WHATWG HTML: Constructing the entry list](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list): đối chiếu form owner, thứ tự và các điều kiện đóng góp entry; xem thêm [association of controls and forms](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#association-of-controls-and-forms) trên cùng tài liệu.
- [MDN: FormData() constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData): ba cách tạo, submitter và lỗi đầu vào.
- [MDN: get()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/get) và [getAll()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/getAll): phân biệt tên đơn, nhóm nhiều giá trị và thiếu tên.
- [MDN: append()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/append), [set()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/set), [delete()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/delete): thêm entry, thay nhóm cùng tên và xóa theo tên.
- [MDN: entries()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/entries): duyệt các cặp, kể cả tên xuất hiện nhiều lần.
- [MDN: formdata event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/formdata_event): lấy object đang được xây qua `event.formData`; bài đăng ký trực tiếp trên đúng form và không dùng event như bằng chứng gửi.
- [MDN: Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects): cách dùng chung, chuyển đổi giá trị và lưu ý về multipart khi tích hợp với một quy trình gửi riêng.
- [MDN: Object.fromEntries()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/fromEntries): hiểu phép chuyển thành object trước khi dùng với dữ liệu có tên lặp.

- [MDN: disabled](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/disabled), [readonly](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/readonly) và [form](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/form): đối chiếu trạng thái control, nhóm fieldset và owner bên ngoài cây con.
- [MDN: select](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select) và [hidden input](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/hidden): chọn nhiều option và phân biệt khả năng nhìn thấy với chính sách dữ liệu.
