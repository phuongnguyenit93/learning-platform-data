# Điều hướng với location, assign và replace

> **Trọng tâm:** Phân biệt xây dựng một URL ứng viên với gửi yêu cầu điều hướng, rồi chọn assign hay replace từ nhu cầu quay lại của người dùng. **Nguyên tắc cốt lõi:** Chuẩn bị đích hoàn chỉnh trước bước có hiệu ứng và chỉ kết luận trong phạm vi đã quan sát; một lần gọi không ném lỗi chưa chứng minh tài liệu đích đã tải.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt tác dụng của đọc Location, ghi Location và sửa một đối tượng URL độc lập.
- Chọn assign hoặc replace cho hai hành trình có nhu cầu Back khác nhau, đồng thời nêu giới hạn của lựa chọn đó.
- Xây ứng viên tuyệt đối từ route, level và base cố định mà không thực hiện điều hướng thật.
- Kiểm chứng owner, model revision và selection revision để từ chối một kế hoạch đã cũ.
- Kiểm thử tính nguyên vẹn khi mô hình đủ tám entry, khi thay entry và khi tạo nhánh sau Back.
- Viết báo cáo tách kết quả mô hình khỏi bằng chứng điều hướng, bàn phím, focus và bfcache trong trình duyệt.

## 1. Bài toán: rời trang nào, và để lại đường quay về nào?

Trong một giao diện học tập, ba hành động trông giống nhau có thể mang ba ý định khác nhau:

- Người học chọn **Mở bài DOM** từ danh mục. Họ thường muốn Back đưa mình về danh mục.
- Một màn hình trung gian đã hoàn thành việc chọn nơi đến. Giữ màn hình trung gian trong hành trình có thể làm người dùng đi vòng.
- Người học đổi một bộ lọc. Có thể chỉ cần cập nhật dữ liệu trên màn hình, hoàn toàn không cần rời tài liệu.

Đừng chọn API chỉ vì nó có tên “đổi URL”. Trước hết hãy ghi hai điều: **người dùng có đang yêu cầu rời ngữ cảnh hiện tại không**, và **ngữ cảnh hiện tại có đáng trở thành một điểm quay lại không**.

Bài này thuộc chương URL và điều hướng của nền tảng JavaScript trong trình duyệt. Bạn cần biết biến, hàm, đối tượng, sự kiện biểu mẫu và cách tạo một `URL`. Sau bài, bạn cần đọc được một yêu cầu điều hướng, chọn được cách gửi yêu cầu phù hợp và biết mình chưa chứng minh điều gì sau lời gọi.

Phạm vi thực hành là một trang HTML ngoại tuyến. Trang chỉ tạo ứng viên URL từ danh sách route cố định và chạy **mô hình lịch sử tự viết trong bộ nhớ**. Nó không gọi `window.location.assign()`, `window.location.replace()`, không sửa thanh địa chỉ, không gọi History API và không gửi yêu cầu mạng. Các địa chỉ `example.invalid` là dữ liệu minh họa, không phải liên kết để truy cập.

## 2. Nền tảng: Location sống, URL ứng viên và yêu cầu điều hướng

### 2.1. Một tóm tắt API đủ để bắt đầu

Trong Window của trang, `location` là bề mặt gắn với địa chỉ tài liệu. Đọc `href` lấy URL đã tuần tự hóa; ghi `href` gửi yêu cầu điều hướng. `assign(url)` dùng xử lý lịch sử tự động, còn `replace(url)` yêu cầu thay entry hiện tại. URL tương đối được phân giải theo ngữ cảnh gọi. Các method không trả Promise chờ tài liệu đích. Phân tích URL thất bại có thể ném `SyntaxError`; một yêu cầu hợp lệ vẫn có thể bị hạn chế bởi ngữ cảnh trình duyệt. “assign luôn thêm entry” không phải quy tắc tuyệt đối: chuẩn có ngoại lệ khi tài liệu chưa tải xong và thiếu kích hoạt tạm thời. Xem [WHATWG HTML: Location](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-location-interface).

Đó là hợp đồng nền tảng cần giữ. Phần còn lại của bài là cách thiết kế một luồng ứng dụng quanh hợp đồng ấy, không phải một thuật toán thay thế toàn bộ việc điều hướng của trình duyệt.

| Cách biểu đạt | Câu hỏi nên đặt ra trong ứng dụng |
| --- | --- |
| Đọc `location.href` | Tôi đang lấy địa chỉ làm dữ kiện ở thời điểm nào? |
| Ghi `location.href` | Tôi đã chuẩn bị xong đích trước khi gửi yêu cầu chưa? |
| `location.assign(url)` | Đây có phải bước chuyển mà người dùng thường cần quay lại không? |
| `location.replace(url)` | Tôi có lý do cụ thể để không giữ entry hiện tại trong bước chuyển này không? |
| Tạo `new URL(...)` | Tôi mới xây dựng ứng viên hay đã thực sự yêu cầu rời trang? |

Không sửa dần nhiều thuộc tính của Location để “lắp ráp” đích. Trong thiết kế của bài, mọi thay đổi được thực hiện trên đối tượng `URL` độc lập; bước gửi chỉ nhận một chuỗi hoàn chỉnh. Cách tách này giúp bạn kiểm thử dữ liệu mà không gây hiệu ứng lên trang đang dùng.

### 2.2. Không đánh đồng một object URL với Location

`URL` là công cụ phân tích, tạo và tuần tự hóa địa chỉ. Tạo một đối tượng URL không tự tải tài nguyên. Khi dùng URL tương đối, phải cung cấp base; sửa `searchParams` trên ứng viên làm thay đổi ứng viên đó. Xem [WHATWG URL: URL class](https://url.spec.whatwg.org/#api).

Trong ứng dụng, có thể áp dụng ba lớp:

1. **Định danh ý định:** người dùng chọn mã route `dom`, không nhập một chuỗi đích tùy ý.
2. **Tạo ứng viên:** ghép route cố định và tùy chọn đã định nghĩa bằng URL API.
3. **Gửi yêu cầu:** chỉ sau hành động xác nhận, chuyển chuỗi ứng viên cho bề mặt có hiệu ứng.

Nếu phép xây dựng ứng viên lỗi, người dùng vẫn đang ở trang cũ và còn đủ ngữ cảnh để sửa lựa chọn. Nếu bạn gửi yêu cầu trước rồi mới cố kiểm tra đích, thứ tự trách nhiệm đã bị đảo.

### 2.3. Một base rõ ràng tốt hơn một base ngầm

Giả sử base của phòng thực hành là:

```text
https://example.invalid/learn/browser/index.html
```

Với riêng base này, `./dom.html` trở thành:

```text
https://example.invalid/learn/browser/dom.html
```

Bài dùng base cố định để kết quả không phụ thuộc thư mục bạn lưu tệp HTML. Trong một sản phẩm, base là quyết định tích hợp: route có thể được định nghĩa từ gốc website, từ tài liệu hiện tại hoặc từ một nơi ứng dụng đã công bố. Hãy chọn một hợp đồng và kiểm thử khi sản phẩm được đặt ở thư mục con.

Đừng lấy kết quả của lab làm bằng chứng rằng mọi chuỗi tương đối trong mọi ngữ cảnh đều dùng base giống lab. Đặc biệt, một ứng viên được tạo với base do bạn truyền có thể khác việc đưa nguyên chuỗi tương đối vào Location trong ngữ cảnh gọi thực tế. Gửi URL tuyệt đối đã chuẩn bị là một cách làm cho bước gửi bớt phụ thuộc điều kiện ngầm; nó không tự chứng minh đích phù hợp với nghiệp vụ.

## 3. Chọn assign hay replace bằng hành trình, không bằng thói quen

### 3.1. Viết ra chuỗi màn hình trước

Dùng ký hiệu riêng cho quyết định thiết kế:

```text
Danh mục → Bài DOM → Bài tập
```

Nếu ở Bài tập mà Back phải về Bài DOM, việc giữ bước Bài DOM có ý nghĩa. Ngược lại:

```text
Trang trung gian chọn bài → Bài DOM
```

Nếu trang trung gian không phải điểm dừng hữu ích sau khi chọn xong, ứng dụng có thể chọn yêu cầu thay entry.

Đây là lý do UX của lựa chọn, không phải một bảo đảm về mọi hành vi Back trong môi trường trình duyệt. Lịch sử thực tế còn có trạng thái trước đó, những lần chuyển khác và quy tắc nền tảng. Không dùng một mảng do bạn tự vẽ để khẳng định danh sách entry thật của tab.

### 3.2. Replace không có nghĩa là “xóa lịch sử”

Trong mô hình học tập sắp viết, replace chỉ thay phần tử tại vị trí hiện tại. Các phần tử khác vẫn tồn tại. Hãy giữ cách hiểu hẹp đó khi giải thích ý định: “không giữ entry hiện tại cho lần chuyển này” rõ hơn “xóa trang cũ”.

Ví dụ minh họa của mô hình:

| Trạng thái trước | Thao tác mô hình | Trạng thái sau | Back mô hình |
| --- | --- | --- | --- |
| `[A]`, đang ở A | assign B | `[A, B]`, ở B | A |
| `[A, B]`, ở B | replace C | `[A, C]`, ở C | A |
| `[A, B, C]`, lùi về B | assign D | `[A, B, D]`, ở D | B |

Hàng cuối là **quy ước của mô hình tuyến tính trong bài**: nhận một nhánh mới sau khi lùi sẽ bỏ phần forward. Bạn sẽ kiểm thử đúng quy ước ấy. Mô hình không trình bày joint session history, iframe, redirect, tài liệu được khôi phục, hay sự can thiệp của API điều hướng khác.

### 3.3. Những lựa chọn không nên giải quyết bằng replace

- Không dùng replace để bù cho việc người dùng vô tình bấm hai lần. Chặn yêu cầu lặp là một trách nhiệm khác.
- Không coi replace là cách lưu biểu mẫu. Nếu dữ liệu chưa được lưu, việc không giữ entry không làm dữ liệu ấy trở nên bền vững.
- Không dùng replace chỉ vì bạn không muốn hỗ trợ Back. Hãy tìm hiểu vì sao màn hình trước không khôi phục được.
- Không dùng Location nếu ý định thực sự chỉ là mở/đóng một phần nội dung trong trang.
- Không tự động chuyển trang khi người dùng vừa đổi một select nếu họ chưa được biết điều đó sẽ xảy ra.

WAI giải thích yêu cầu dự đoán được khi thay đổi đầu vào. Trong lab, đổi select chỉ làm ứng viên cũ hết hiệu lực; nút “Tạo ứng viên” và “Gửi vào mô hình” là hai hành động riêng. Xem [WAI: On Input](https://www.w3.org/WAI/WCAG22/Understanding/on-input.html). Đây là một quyết định giảm bất ngờ, không phải tuyên bố toàn trang đã đạt WCAG.

## 4. Gửi yêu cầu không đồng nghĩa đến đích thành công

### 4.1. Đặt tên kết quả theo điều đã biết

Sau khi gọi một API có hiệu ứng, cần phân biệt:

- Không gọi vì đầu vào hoặc kế hoạch không còn phù hợp.
- Bước gửi ném lỗi đồng bộ.
- Bước gửi trả về mà không ném.
- Tài liệu đích được nạp.
- Nghiệp vụ tại đích hoàn thành.

Trong bài này, lớp gửi chỉ có thể trả nhãn `requested` sau khi method trả về bình thường. Nhãn đó không có nghĩa `loaded`, `saved`, `authenticated` hay `completed`.

Đoạn sau minh họa một bề mặt phụ thuộc được truyền từ ngoài vào. Nó không tự chọn trang hoặc gọi Window:

```javascript
function requestByMode(intent, locationPort) {
  if (intent.mode === "assign") {
    locationPort.assign(intent.targetHref);
  } else if (intent.mode === "replace") {
    locationPort.replace(intent.targetHref);
  } else {
    throw new TypeError("Chế độ không thuộc hợp đồng");
  }

  return { kind: "requested" };
}
```

Trong lab, `locationPort` là object tự viết. Trên sản phẩm, một lớp tích hợp có thể nhận Location thật sau khi ứng dụng đã chuẩn bị đúng ý định và ngữ cảnh. Không thay object mô hình bằng Location thật trong tệp thực hành: các đích của bài là địa chỉ dữ liệu và không được dùng để rời trang.

Nếu method trả `undefined`, `await` giá trị ấy không trở thành một phép chờ trang đích. Đừng đặt thông báo “đã đến bài” ngay sau lời gọi. Cũng đừng dựa vào mã phía sau lời gọi như một giao dịch hoàn tất phải chạy trước khi trang cũ mất quyền tiếp tục.

### 4.2. Một lần gửi, một quyết định

Thiết kế ở đây không dùng timer để thử gửi liên tục khi chưa quan sát được đích. Nó tiêu thụ kế hoạch sau một lần bấm. Nếu việc gửi báo lỗi, người dùng tạo lại ứng viên thay vì giao diện tự lặp.

Ứng dụng nên chuẩn bị dữ liệu bắt buộc **trước** bước có thể rời tài liệu. Cần lưu bền vững thì có luồng lưu và xác nhận lưu riêng. Trong lab không có lưu trữ; Reset khôi phục mô hình, không “khôi phục trang thật”.

## 5. Hợp đồng của phòng thực hành

### 5.1. Dữ liệu cố định

Có ba mã route:

| Mã | Đường dẫn ứng viên | Ý nghĩa minh họa |
| --- | --- | --- |
| `catalog` | `./catalog.html` | Danh mục |
| `dom` | `./dom.html` | Bài DOM |
| `review` | `./review.html#summary` | Trang ôn tập, vị trí summary |

Mỗi ứng viên có tham số `level`, chỉ nhận `all` hoặc `beginner`. Cách chọn bằng mã cố định giữ bài tập tập trung vào hành trình; nó không phải một bộ kiểm tra URL tổng quát.

Mô hình bắt đầu bằng một entry tổng quan. Tối đa tám entry được giữ trong mỗi lượt. Lịch sử chẩn đoán giữ tối đa tám lần gọi gần nhất, chỉ chứa các scalar của fixture. Không có tài khoản, dữ liệu thật, nội dung ẩn, mạng hay localStorage.

### 5.2. Kế hoạch là ảnh chụp có thời hạn

Một kế hoạch gồm:

- Mã chủ sở hữu của mô hình hiện tại.
- Revision của mô hình tại lúc chuẩn bị.
- Revision của lựa chọn tại lúc chuẩn bị.
- URL nguồn, URL đích và mode.

Ba hành động sau làm kế hoạch cũ mất hiệu lực:

1. Đổi route, level hoặc mode.
2. Back/Forward trong mô hình.
3. Reset hoặc một lần gửi đã được xử lý.

Dù chuỗi đích không thay đổi, phiên mô hình mới không được nhận kế hoạch thuộc phiên cũ. Đó là lý do có mã chủ sở hữu riêng, thay vì chỉ so sánh số revision có thể cùng bằng 0.

Kế hoạch là dữ liệu nội bộ phục vụ tính nhất quán. Nó không phải token phân quyền và không được mô tả như một ranh giới an ninh.

### 5.3. Cùng đích là một chính sách ứng dụng

Lab nhận một lần gọi cùng URL nhưng không thêm entry mới; revision và bộ đếm lần gọi vẫn tăng. Giao diện báo rõ đây là chính sách mô hình. Điều này giúp tách hai đại lượng:

- Số lần yêu cầu được nhận.
- Số entry đang giữ.

Không suy ra rằng Location thật sẽ bỏ qua mọi yêu cầu cùng URL theo cách đó. Khi tích hợp sản phẩm, hãy kiểm thử riêng kịch bản tải lại, fragment và đích hiện tại trong ngữ cảnh thực tế.

### 5.4. Luồng chuẩn bị và gửi trong lab

Sơ đồ mô tả quyền sở hữu kế hoạch của **ứng dụng mô hình**, không phải thuật toán điều hướng của WHATWG. Đổi lựa chọn hoặc di chuyển trong mô hình đều buộc người học đọc lại một ứng viên mới.

```mermaid
flowchart TD
  A["Đổi lựa chọn, Back, Forward hoặc Reset"] --> B["Bỏ kế hoạch đang giữ"]
  C["Bấm Tạo ứng viên"] --> D["Kiểm tra fixture và tạo URL độc lập"]
  D --> E{"Lựa chọn hợp lệ?"}
  E -->|"Không"| F["Bỏ kế hoạch và báo không tạo được"]
  E -->|"Có"| G["Chụp owner, hai revision, nguồn, đích và mode"]
  G --> H["Hiển thị ứng viên để đọc"]
  I["Bấm Gửi vào mô hình"] --> J{"Đang có kế hoạch?"}
  J -->|"Không"| K["Báo cần tạo ứng viên"]
  J -->|"Có"| L["Lấy kế hoạch và xóa bản đang giữ"]
  L --> M{"Owner, revision và nguồn còn khớp?"}
  M -->|"Không"| N["Trả stale, không gọi adapter"]
  M -->|"Có"| O["Gọi đúng một method assign hoặc replace của mô hình"]
  O --> P{"Method trả về bình thường?"}
  P -->|"Có"| Q["Trả requested và render trạng thái mô hình"]
  P -->|"Không"| R["Báo lỗi mô hình, không tự thử lại"]
```

Giới hạn tám entry được kiểm tra bên trong mô hình trước khi commit một assign làm tăng độ dài. Replace và yêu cầu cùng đích đi theo chính sách riêng đã nêu, không bị diễn giải thành một phép thử tải trang.

## 6. Ví dụ hoàn chỉnh: ứng viên trước, mô hình sau

Lưu toàn bộ khối dưới thành `location-intent-lab.html` và mở ngoại tuyến. Địa chỉ trên thanh trình duyệt phải giữ nguyên trong mọi thao tác của lab.

Dữ kiện đầu vào là ba route cố định ở mục 5, hai level và hai mode; lúc đầu mô hình chỉ có tổng quan. Sản phẩm đầu ra là một tệp HTML tự chứa, có vùng đọc ứng viên, vùng lịch sử mô hình và status, không cần tài nguyên bên ngoài.

Một kịch bản nghiệm thu đầu-cuối để tự chạy:

| Bước | Đầu vào/hành động | Đầu ra kỳ vọng của mô hình |
| --- | --- | --- |
| 1 | DOM, all, assign; Tạo ứng viên | Đích là `https://example.invalid/learn/browser/dom.html?level=all`; calls vẫn 0 |
| 2 | Gửi vào mô hình | Hai entry: tổng quan rồi DOM; index 1, calls 1; ứng viên bị tiêu thụ |
| 3 | review, beginner, replace; tạo rồi gửi | Entry tại index 1 thành `https://example.invalid/learn/browser/review.html?level=beginner#summary`; độ dài 2, calls 2 |
| 4 | Back mô hình rồi Forward mô hình | Lần lượt đứng ở tổng quan và review; không gọi Location thật |
| 5 | Back về tổng quan, tạo catalog/all/assign rồi gửi | Mảng chỉ còn tổng quan và catalog; nhánh review phía trước bị thay bằng nhánh mới |
| Biên | Tạo ứng viên rồi đổi level trước khi gửi | Không nhận thêm yêu cầu; phải tạo lại ứng viên theo lựa chọn mới |

Đây là **đầu ra mong đợi**, không phải nhật ký đã quan sát bằng trình duyệt. Các phân tích ở mục 7 giải thích năm quyết định thiết kế; mục 9 bổ sung các ca đầy mảng và vòng đời.

Mọi button luôn giữ ngữ nghĩa HTML gốc. Các nút thao tác có thể không khả dụng được đánh dấu `aria-disabled` để vẫn giữ vị trí bàn phím; vì thuộc tính này không tự chặn hành động, từng handler phải kiểm tra điều kiện. Một vùng status duy nhất thông báo kết quả. Các vùng chẩn đoán không được gắn live riêng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ứng viên Location — chỉ mô hình ngoại tuyến</title>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #17263b; }
    fieldset, section { border: 1px solid #8b9aac; padding: 1rem;
      margin-block: 1rem; border-radius: .4rem; }
    label { display: block; margin-top: .7rem; }
    select, button { font: inherit; padding: .4rem; }
    button { margin: .4rem .3rem .1rem 0; }
    button[aria-disabled="true"] { opacity: .65; }
    :focus-visible { outline: 3px solid #855200; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f0f4f8; padding: .75rem; }
    #status { min-height: 3em; }
  </style>
</head>
<body>
  <h1>Ứng viên trước, mô hình sau</h1>
  <p>Không điều hướng thật. Mọi URL và entry bên dưới là dữ liệu trong bộ nhớ.</p>
  <p>Đổi lựa chọn không gửi yêu cầu. Tạo ứng viên, đọc nó rồi mới gửi vào mô hình.</p>
  <form id="intent-form">
    <fieldset>
      <legend>Lựa chọn cho ứng viên mới</legend>
      <label for="route">Nơi đến</label>
      <select id="route" name="route">
        <option value="catalog">Danh mục</option>
        <option value="dom">Bài DOM</option>
        <option value="review">Ôn tập, vị trí summary</option>
      </select>
      <label for="level">Nhóm bài</label>
      <select id="level" name="level">
        <option value="all">Tất cả</option>
        <option value="beginner">Nhập môn</option>
      </select>
      <label for="mode">Ý định lịch sử của mô hình</label>
      <select id="mode" name="mode">
        <option value="assign">assign: giữ bước hiện tại nếu sang đích mới</option>
        <option value="replace">replace: thay entry tại vị trí hiện tại</option>
      </select>
      <button type="submit">Tạo ứng viên</button>
    </fieldset>
  </form>
  <section aria-labelledby="plan-title">
    <h2 id="plan-title">Ứng viên chưa gửi</h2>
    <pre id="plan-output">Chưa có ứng viên.</pre>
    <button id="send" type="button" aria-disabled="true">Gửi vào mô hình</button>
  </section>
  <section aria-labelledby="model-title">
    <h2 id="model-title">Lịch sử mô hình, không phải lịch sử tab</h2>
    <pre id="model-output"></pre>
    <button id="back" type="button" aria-disabled="true">Back mô hình</button>
    <button id="forward" type="button" aria-disabled="true">Forward mô hình</button>
    <button id="reset" type="button">Reset mô hình</button>
  </section>
  <p id="status" role="status">Sẵn sàng. Trang không thực hiện điều hướng thật.</p>
<script>
"use strict";
(() => {
  // Phần lõi: không đọc Location hoặc History của trình duyệt.
  const BASE = "https://example.invalid/learn/browser/index.html";
  const ROUTES = Object.freeze({
    catalog: "./catalog.html",
    dom: "./dom.html",
    review: "./review.html#summary"
  });
  const LEVELS = Object.freeze(["all", "beginner"]);
  const MODES = Object.freeze(["assign", "replace"]);

  function buildTarget(routeId, level) {
    if (typeof routeId !== "string" ||
        !Object.hasOwn(ROUTES, routeId) || !LEVELS.includes(level)) {
      throw new TypeError("Lựa chọn không thuộc fixture");
    }
    const url = new URL(ROUTES[routeId], BASE);
    url.searchParams.set("level", level);
    return url.href;
  }

  const ALLOWED_TARGETS = new Set(
    Object.keys(ROUTES).flatMap((id) =>
      LEVELS.map((level) => buildTarget(id, level)))
  );

  function buildPlan(selection, state, selectionRevision) {
    if (!MODES.includes(selection.mode)) {
      throw new TypeError("Mode không thuộc fixture");
    }
    return Object.freeze({
      owner: state.owner,
      modelRevision: state.revision,
      selectionRevision,
      sourceHref: state.href,
      targetHref: buildTarget(selection.route, selection.level),
      mode: selection.mode
    });
  }

  function createHistoryModel() {
    const owner = Object.freeze({});
    let entries = [BASE];
    let index = 0;
    let revision = 0;
    let calls = 0;
    let recent = [];
    let disposed = false;
    const limit = 8;

    function ensureActive() {
      if (disposed) throw new Error("MODEL_DISPOSED");
    }

    function snapshot() {
      ensureActive();
      return Object.freeze({
        owner,
        revision,
        calls,
        index,
        href: entries[index],
        entries: Object.freeze(entries.slice()),
        recent: Object.freeze(recent.map((row) =>
          Object.freeze({ ...row })))
      });
    }

    function apply(targetHref, mode) {
      ensureActive();
      if (!ALLOWED_TARGETS.has(targetHref)) {
        throw new TypeError("Đích không thuộc fixture");
      }
      const same = entries[index] === targetHref;
      const next = entries.slice();

      if (!same && mode === "assign") {
        next.splice(index + 1);
        if (next.length >= limit) throw new RangeError("MODEL_LIMIT");
        next.push(targetHref);
      } else if (!same && mode === "replace") {
        next[index] = targetHref;
      }

      // Không đổi entry khi cùng đích: chính sách của lab, không phải
      // khẳng định rằng Location thật bỏ qua yêu cầu cùng URL.
      entries = next;
      if (!same && mode === "assign") index += 1;
      revision += 1;
      calls += 1;
      recent.push({
        call: calls, mode, targetHref, changed: !same
      });
      recent = recent.slice(-8);
      // Cố ý không trả trạng thái "loaded".
    }

    const locationPort = Object.freeze({
      assign(targetHref) { apply(targetHref, "assign"); },
      replace(targetHref) { apply(targetHref, "replace"); }
    });

    function traverse(delta) {
      ensureActive();
      if (delta !== -1 && delta !== 1) {
        throw new TypeError("Chỉ đi một bước trong mô hình");
      }
      const nextIndex = index + delta;
      if (nextIndex < 0 || nextIndex >= entries.length) return false;
      index = nextIndex;
      revision += 1;
      return true;
    }

    return Object.freeze({
      snapshot,
      locationPort,
      traverse,
      dispose() { disposed = true; }
    });
  }

  function requestPlan(plan, model, selectionRevision) {
    if (!plan) return Object.freeze({ kind: "missing" });
    const state = model.snapshot();
    if (plan.owner !== state.owner ||
        plan.modelRevision !== state.revision ||
        plan.sourceHref !== state.href ||
        plan.selectionRevision !== selectionRevision) {
      return Object.freeze({ kind: "stale" });
    }
    if (!ALLOWED_TARGETS.has(plan.targetHref)) {
      throw new TypeError("Đích không thuộc fixture");
    }
    if (plan.mode === "assign") {
      model.locationPort.assign(plan.targetHref);
    } else if (plan.mode === "replace") {
      model.locationPort.replace(plan.targetHref);
    } else {
      throw new TypeError("Mode không thuộc fixture");
    }
    return Object.freeze({ kind: "requested" });
  }

  // Bộ điều khiển giao diện.
  const ui = {
    form: document.querySelector("#intent-form"),
    route: document.querySelector("#route"),
    level: document.querySelector("#level"),
    mode: document.querySelector("#mode"),
    plan: document.querySelector("#plan-output"),
    model: document.querySelector("#model-output"),
    send: document.querySelector("#send"),
    back: document.querySelector("#back"),
    forward: document.querySelector("#forward"),
    reset: document.querySelector("#reset"),
    status: document.querySelector("#status")
  };
  let model = createHistoryModel();
  let selectionRevision = 0;
  let plan = null;
  let alive = true;

  function say(message) {
    if (alive) ui.status.textContent = message;
  }

  function render() {
    if (!alive) return;
    const state = model.snapshot();
    ui.send.setAttribute("aria-disabled", String(plan === null));
    ui.back.setAttribute("aria-disabled", String(state.index === 0));
    ui.forward.setAttribute(
      "aria-disabled", String(state.index === state.entries.length - 1));
    ui.plan.textContent = plan ? [
      "Mode yêu cầu: " + plan.mode,
      "Nguồn mô hình: " + plan.sourceHref,
      "Đích ứng viên: " + plan.targetHref,
      "Model revision: " + plan.modelRevision,
      "Selection revision: " + plan.selectionRevision,
      "Chưa gọi Location thật."
    ].join("\n") : "Chưa có ứng viên còn hiệu lực.";

    const entryLines = state.entries.map((href, i) =>
      (i === state.index ? "→ " : "  ") + i + ": " + href);
    const callLines = state.recent.map((row) =>
      "#" + row.call + " " + row.mode + " → " + row.targetHref +
      (row.changed ? " [đổi entry]" : " [cùng đích: giữ entry]"));
    ui.model.textContent = [
      "Revision: " + state.revision,
      "Số lần gọi được mô hình nhận: " + state.calls,
      "Vị trí: " + state.index + " / " + (state.entries.length - 1),
      "",
      ...entryLines,
      "",
      "Tối đa tám lần gọi gần nhất:",
      ...(callLines.length ? callLines : ["Chưa có lần gọi."])
    ].join("\n");
  }

  function invalidate() {
    if (!alive) return;
    selectionRevision += 1;
    plan = null;
    render();
    say("Lựa chọn đã đổi. Cần tạo ứng viên mới; chưa gửi yêu cầu.");
  }

  function prepare(event) {
    event.preventDefault();
    if (!alive) return;
    try {
      plan = buildPlan({
        route: ui.route.value,
        level: ui.level.value,
        mode: ui.mode.value
      }, model.snapshot(), selectionRevision);
      render();
      say("Đã tạo ứng viên. Hãy đọc đích trước khi gửi vào mô hình.");
    } catch {
      plan = null;
      render();
      say("Không tạo được ứng viên từ lựa chọn hiện tại.");
    }
  }

  function send() {
    if (!alive) return;
    if (!plan) {
      say("Chưa có ứng viên. Hãy tạo ứng viên trước.");
      return;
    }
    const currentPlan = plan;
    plan = null; // Một kế hoạch chỉ được thử gửi một lần.
    try {
      const result = requestPlan(currentPlan, model, selectionRevision);
      if (result.kind === "requested") {
        say("Mô hình đã nhận một yêu cầu. Không có điều hướng thật.");
      } else {
        say("Ứng viên đã cũ; hãy tạo lại trước khi gửi.");
      }
    } catch (error) {
      say(error instanceof RangeError
        ? "Mô hình đã đủ tám entry. Hãy Back rồi tạo nhánh khác, dùng replace hoặc Reset."
        : "Mô hình không nhận yêu cầu. Hãy tạo lại ứng viên.");
    }
    render();
  }

  function move(delta) {
    if (!alive) return;
    plan = null;
    const changed = model.traverse(delta);
    render();
    say(changed
      ? "Đã chuyển vị trí trong mô hình; ứng viên cũ đã bỏ."
      : "Không có entry mô hình ở hướng đó; chưa rời trang.");
  }

  function reset() {
    if (!alive) return;
    model.dispose();
    model = createHistoryModel();
    plan = null;
    selectionRevision += 1;
    render();
    say("Đã reset lịch sử mô hình. Các lựa chọn hiện tại vẫn được giữ.");
  }

  ui.form.addEventListener("submit", prepare);
  for (const select of [ui.route, ui.level, ui.mode]) {
    select.addEventListener("change", invalidate);
  }
  ui.send.addEventListener("click", send);
  const back = () => move(-1);
  const forward = () => move(1);
  ui.back.addEventListener("click", back);
  ui.forward.addEventListener("click", forward);
  ui.reset.addEventListener("click", reset);

  function destroy() {
    if (!alive) return;
    alive = false;
    plan = null;
    model.dispose();
    ui.form.removeEventListener("submit", prepare);
    for (const select of [ui.route, ui.level, ui.mode]) {
      select.removeEventListener("change", invalidate);
    }
    ui.send.removeEventListener("click", send);
    ui.back.removeEventListener("click", back);
    ui.forward.removeEventListener("click", forward);
    ui.reset.removeEventListener("click", reset);
    window.removeEventListener("pagehide", onPageHide);
    window.removeEventListener("pageshow", onPageShow);
  }

  // Chính sách lab: nếu rời mà không được giữ trong bfcache thì dọn.
  // Nếu được giữ, giữ nguyên model; không có timer/mạng để tiếp tục nền.
  function onPageHide(event) {
    if (!event.persisted) destroy();
  }
  function onPageShow(event) {
    if (alive && event.persisted) {
      plan = null;
      render();
      say("Trang lab được trình duyệt khôi phục; cần tạo ứng viên mới.");
    }
  }
  window.addEventListener("pagehide", onPageHide);
  window.addEventListener("pageshow", onPageShow);
  render();
})();
</script>
</body>
</html>
```

## 7. Đọc lab bằng các quyết định thiết kế

### 7.1. Tại sao ứng viên không tự cập nhật sau khi được tạo?

Bạn có thể viết giao diện mà ứng viên thay đổi theo select. Lab chọn phương án khác: một lần tạo là một snapshot, mọi chỉnh sửa sau đó buộc tạo lại. Vì có hai pha rõ ràng, người học có thể đối chiếu chính xác thông tin đã đọc với thông tin được gửi.

Nếu thay đổi thành cập nhật trực tiếp, phải đổi cả văn bản “ứng viên chưa gửi”, quy tắc revision và ca kiểm thử. Đừng chỉ thêm một handler rồi để kế hoạch cũ vẫn tồn tại.

Phân tích này cũng giúp khi giao diện có một bước xác nhận. “Đã xác nhận điều gì” phải trỏ tới dữ liệu ổn định, không phải một object tiếp tục bị thay đổi từ nơi khác.

### 7.2. Tại sao có cả selection revision và model revision?

Hai revision bảo vệ hai loại thay đổi khác nhau:

- Selection revision theo dõi lựa chọn của người dùng.
- Model revision theo dõi trạng thái hành trình đang được mô phỏng.

Nếu người học tạo ứng viên ở entry B, rồi Back về A, route và level trên select có thể hoàn toàn không đổi. Chỉ so sánh select là chưa đủ. Ngược lại, đổi level khi vẫn ở B cần bỏ ứng viên dù mảng entry chưa thay đổi.

Mã owner giải quyết tình huống thứ ba: một object model cũ và một object model mới cùng có revision 0. Giống số nhà trong hai con phố, chỉ con số không đủ xác định ngữ cảnh.

### 7.3. Tại sao không dùng kết quả trả về của adapter để đo “đến trang”?

Adapter chỉ ghi và áp dụng một quy ước trong bộ nhớ. Nó không có tải tài liệu, DNS, phản hồi máy chủ, parser, vòng đời tài liệu hay người dùng nhấn Back thật.

Trong test, có thể khẳng định “nhánh assign gọi đúng một method với chuỗi đã tạo”. Từ đó không suy được “trình duyệt đã đến đúng màn hình”. Tên `requested` giữ kết luận ở mức phù hợp.

Nếu một sản phẩm có giao thức báo hoàn tất giữa các màn hình, đó là một hợp đồng bổ sung của sản phẩm. Đừng tự gán hợp đồng đó cho Location.

### 7.4. Tại sao không vô hiệu hóa các button bằng disabled?

Đây là lựa chọn của lab để giữ được nút đang có focus sau khi nó hết khả dụng, chẳng hạn Back vừa đưa người học tới entry đầu. Đổi trạng thái `aria-disabled` vẫn cần guard trong handler.

Đối với một sản phẩm khác, `disabled` có thể phù hợp hơn. Khi chọn nó, cần thiết kế đường tiếp tục bàn phím nếu hành động hiện tại làm chính điều khiển mất khả dụng. Không có một thuộc tính nào thay thế việc thử hành trình.

Tên nút diễn tả hành động và phạm vi “mô hình”, tránh làm người dùng tưởng đây là Back của tab. WAI nhấn mạnh mục đích đích đến cần hiểu được từ nhãn hoặc ngữ cảnh. Xem [WAI: Link Purpose](https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-context.html). Trong giao diện thật, nếu nhu cầu chỉ là mở một tài nguyên, hãy ưu tiên một hyperlink có tên đích rõ thay vì làm mọi điều hướng thành button JavaScript. [WHATWG HTML: Links](https://html.spec.whatwg.org/multipage/links.html#links-created-by-a-and-area-elements) là nơi tra ngữ nghĩa liên kết.

### 7.5. Tại sao giới hạn tám entry và tám dòng chẩn đoán?

Mục đích là quan sát vài nhánh, không đo sức chịu tải. Giới hạn được kiểm tra trước khi nhận thêm entry. Nếu đầy, mảng cũ không bị thay đổi nửa chừng; UI bỏ kế hoạch đã thử và báo cách tiếp tục.

Một lần replace không tăng số entry, nên vẫn thực hiện được khi mảng đã đủ tám entry. Một assign sau Back có thể tạo nhánh mới nếu phần forward được bỏ và độ dài còn trong giới hạn. Hai ca này buộc bạn kiểm tra **độ dài sau khi cắt forward**, không chỉ độ dài trước đó.

Cùng đích không thêm entry theo hợp đồng lab, nhưng vẫn ghi một lần gọi. Vì vậy bảng chẩn đoán không bị hiểu lầm là bản sao của mảng entry.

## 8. Những ranh giới phải giữ khi tích hợp vào ứng dụng thật

### 8.1. Điều hướng tài liệu khác với cập nhật giao diện hiện tại

Đừng gọi các API cùng có từ “replace” là tương đương:

| Nhu cầu tích hợp | Cần thiết kế điều gì tiếp theo? |
| --- | --- |
| Rời tài liệu hiện tại tới một nơi khác | Đích, ý định lịch sử, dữ liệu cần lưu trước, trải nghiệm trang đích |
| Chỉ thay trạng thái của màn hình hiện tại | Mô hình trạng thái, render, đường undo hoặc Back nếu có |
| Đổi URL của một router trong cùng tài liệu | Hợp đồng router, khôi phục trạng thái, focus, tải dữ liệu |
| Tải lại tài liệu hiện tại | Lý do tải lại, dữ liệu chưa lưu, điều kiện lặp |
| Chuyển tới một fragment | Đích nội dung, cách tiếp tục bàn phím và quan sát trong trình duyệt |

Lab không triển khai router và không thay History API. Khi nhu cầu đổi sang router, hãy viết lại tiêu chí nghiệm thu thay vì giữ mô hình này rồi giả định rằng nó có đủ hành vi trình duyệt.

### 8.2. Fragment, query và đường dẫn không phải ba lời hứa tải giống nhau

Trong ba fixture, review có fragment để minh họa chuỗi đích chứa vị trí nội dung. Mô hình coi toàn bộ chuỗi như một khóa entry, không thực hiện cuộn hay chuyển focus.

Vì thế, bảng có `#summary` không chứng minh:
- Có phần tử tương ứng trên trang đích.
- Viewport đã cuộn đúng.
- Focus bàn phím đã đến vị trí có nghĩa.
- Công nghệ hỗ trợ đã thông báo ngữ cảnh mới.

Muốn xác nhận các việc ấy, phải có trang đích thực và một hành trình kiểm thử riêng. Trong báo cáo, tách “URL ứng viên đúng” khỏi “nội dung đích được tìm thấy”.

### 8.3. Bắt lỗi đồng bộ không thay thế quan sát kết quả

Một khối try/catch quanh bước gửi giúp ứng dụng có câu trả lời khi lời gọi ném. Nó không bắt toàn bộ sự cố tải của một tài liệu khác như một lỗi hàm thông thường.

Tương tự, không ném không có nghĩa mọi điều kiện tải đã thỏa. Đừng làm một vòng “thử lại cho tới khi không ném” để tự động điều hướng liên tục. Một lỗi tích hợp cần chẩn đoán theo dữ kiện, không phải bằng số lần gọi tăng dần.

Lab cố ý chỉ phân loại `RangeError` do giới hạn mô hình của chính nó. Nhãn “đủ tám entry” không được tái sử dụng để giải thích exception bất kỳ của Location thật.

### 8.4. Không dùng số history.length làm chỉ báo nghiệp vụ

Trong thiết kế sản phẩm, câu hỏi cần trả lời thường là “người dùng quay về màn hình nào”, không phải “một con số có tăng đúng một không”. Các lần điều hướng trước, frame, tải ban đầu, replace và thao tác khác có thể làm giả định đơn giản không còn đúng.

Lab có `entries.length` vì nó sở hữu toàn bộ mảng riêng. Chỉ số ấy không được gọi là `window.history.length`, không đọc từ trình duyệt và không thể dùng để suy nội dung các trang người dùng từng ghé.

### 8.5. Dọn trang theo trách nhiệm, không hứa công việc cuối luôn hoàn tất

Lab không có tác vụ chờ, mạng hoặc lưu trữ. Nó gỡ listener khi một lần pagehide không được giữ lại và bỏ ứng viên nếu trang được khôi phục từ bfcache. Phần này chỉ minh họa chính sách sở hữu của trang.

Muốn kiểm tra bfcache, phải thử trong môi trường trình duyệt thực phù hợp; gọi tay một handler với `persisted: true` chỉ kiểm tra nhánh ứng dụng. Xem [WHATWG HTML: PageTransitionEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface). Không dựa vào một handler cuối vòng đời để thực hiện việc bắt buộc phải hoàn tất trước khi cho phép người dùng rời trang.

## 9. Kiểm thử: ghi rõ cái gì đã và chưa được chứng minh

### 9.1. Kiểm tra hợp đồng thuần

Trước khi bấm giao diện, có thể kiểm tra:

- Mỗi route/level tạo đúng chuỗi fixture.
- Route hoặc mode ngoài hợp đồng bị từ chối.
- Kế hoạch là snapshot và không dùng lại sau khi model revision đổi.
- Kế hoạch của model cũ không được nhận bởi model mới.
- Không thể sửa mảng entry qua snapshot trả về.
- Gửi một plan hợp lệ chỉ chọn một nhánh adapter.

Những test này không cần điều hướng thật. Khi chạy URL API trong Node, ghi rõ đó là runtime dùng cho phép xây dựng URL; nó không trở thành bằng chứng hành vi Location trong Window.

### 9.2. Ma trận tự kiểm tra giao diện lab

Các kết quả dưới đây là **kỳ vọng để chạy thử**, không phải tuyên bố bài đã được kiểm thử bằng trình duyệt hoặc AT.

| Ca | Thao tác | Kỳ vọng của lab |
| --- | --- | --- |
| Khởi tạo | Mở tệp | Một entry tổng quan; chưa có ứng viên; thanh địa chỉ không đổi |
| Chuẩn bị | Chọn DOM/all/assign rồi tạo | Chỉ vùng ứng viên thay đổi; chưa tăng số lần gọi |
| Gửi | Bấm Gửi vào mô hình | Thêm DOM vào mảng; ứng viên được tiêu thụ |
| Thay hiện tại | Chọn review/beginner/replace, tạo và gửi | Entry DOM tại vị trí hiện tại thành review; số entry không tăng |
| Back | Bấm Back mô hình | Về tổng quan theo mảng lab, không dùng nút Back thật |
| Nhánh mới | Ở tổng quan, tạo catalog/assign rồi gửi | Phần forward của mảng lab bị bỏ |
| Cùng đích | Tạo và gửi cùng target một lần nữa | Tăng số lần gọi/revision nhưng không tăng số entry |
| Lựa chọn đổi | Tạo ứng viên rồi đổi level | Ứng viên mất hiệu lực; Gửi báo cần tạo lại |
| Điều hướng mô hình đổi | Tạo ứng viên rồi Back/Forward | Ứng viên mất hiệu lực dù select không đổi |
| Hết hướng | Bấm Back ở entry đầu | Không đổi entry; thông báo rõ; nút vẫn có vị trí bàn phím |
| Đủ tám entry | Xen kẽ các target khác nhau bằng assign | Yêu cầu thứ làm vượt giới hạn bị từ chối nguyên vẹn |
| Replace lúc đầy | Khi đủ tám, chọn target khác bằng replace | Thay entry hiện tại; độ dài vẫn tám |
| Reset | Sau vài lần gọi, bấm Reset | Mảng trở về một entry, số gọi 0, lựa chọn select được giữ |
| Đường bàn phím | Tab tới từng select/button, Enter để tạo/gửi | Đúng nhãn, có viền focus, không tự rời trang |
| Khôi phục thực | Nếu môi trường có bfcache, rời và quay lại lab | Ghi observed/blocked riêng; đối chiếu việc bỏ ứng viên |

Trong test giới hạn, chỉ cần vài lần bấm theo bảng. Không tạo vòng lặp điều hướng, không tìm cách tăng số yêu cầu trình duyệt. Lab không có chức năng thực hiện điều hướng thật.

### 9.3. Nếu kiểm thử tích hợp Location thật

Tách một trang thử nghiệm do bạn sở hữu, dùng các trang nội bộ vô hại và một tab riêng. Không sửa lab ngoại tuyến thành công cụ đi tới URL tùy ý.

Ghi ít nhất:
- URL ban đầu, trạng thái tải ban đầu và cách người dùng kích hoạt.
- Mode được yêu cầu và ứng viên tuyệt đối.
- Trang đích có được quan sát không.
- Một lần Back thực đưa tới đâu.
- Dữ liệu, focus và vị trí cuộn sau khi quay lại.
- Các giới hạn môi trường hoặc phần chưa chạy.

Không dùng `history.length` một mình để kết luận. Không ghi query thật nếu nó có thể chứa thông tin cá nhân. Không gọi một assertion thuần là “đã test assign/replace trên trình duyệt”.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Mới đổi select đã rời ngữ cảnh | Handler change gửi ngay; người dùng mất chỗ khi mới chỉnh lựa chọn | Chỉ vô hiệu hóa ứng viên trong change; dùng hành động xác nhận riêng để gửi |
| Một lần lắp URL làm trang đổi nhiều lần | Ghi nhiều thuộc tính Location sống; mỗi lần ghi có thể tạo hiệu ứng trước khi đích hoàn chỉnh | Tạo URL độc lập, sửa searchParams trên ứng viên rồi mới gửi chuỗi cuối |
| Đích lệch thư mục khi triển khai dưới prefix | Base ngầm khác giả định route; đường dẫn đúng ở gốc nhưng sai ở thư mục con | Công bố base tường minh và thêm ca phân giải dưới thư mục con |
| Khẳng định assign luôn thêm đúng một entry | Bỏ qua xử lý lịch sử auto và ngữ cảnh tải; báo cáo hứa một đường Back chưa được kiểm chứng | Mô tả ý định giữ bước hiện tại, nêu ngoại lệ nền tảng và thử hành trình thật riêng |
| Mô tả replace là xóa toàn bộ lịch sử | Nhầm thay entry hiện tại với xóa các entry khác; người dùng hiểu sai điều còn có thể quay lại | Dùng câu “thay entry hiện tại cho lần chuyển này”, không gọi là xóa lịch sử |
| Hiện “đã đến trang” ngay sau method | Lấy việc không ném lỗi làm bằng chứng nạp đích; thông báo vượt quá dữ kiện | Dùng nhãn requested cho bước gửi, để bằng chứng đích ở một phép quan sát riêng |
| Await Location rồi tưởng đã chờ trang đích | Method không trả Promise tải đích; mã sau await không có cam kết đang cần | Tách hợp đồng xác nhận đích nếu sản phẩm cần; không đổi tên undefined thành trạng thái loaded |
| Gửi plan được tạo trước khi Back | Chỉ so lựa chọn, bỏ model revision; nguồn đã khác mà yêu cầu cũ vẫn được dùng | Kiểm tra model revision, sourceHref và owner trước khi gọi adapter |
| Reset nhưng plan cũ vẫn được chấp nhận | Hai model cùng revision 0; chỉ so số và URL nên lẫn phiên | Tạo owner riêng theo model, dispose model cũ và bỏ plan khi Reset |
| Nút trông không khả dụng nhưng vẫn sửa mảng | aria-disabled chỉ công bố trạng thái, không chặn click; thiếu guard làm lộ hành động không hợp lệ | Guard trong handler rồi cập nhật status; thử cả click khi chưa có plan và Back ở biên |
| Test xanh nhưng thanh địa chỉ không đổi | Đang gọi adapter mô hình; kết luận nhầm thành hành vi native | Ghi rõ runtime và adapter, chỉ kết luận về URL/mảng của lab; tách phép thử Location thật |
| Rời trang làm mất dữ liệu chưa lưu | Luồng lưu bắt buộc bị đặt sau điểm gửi hoặc trong handler cuối; có thể không hoàn tất | Hoàn tất và xác nhận việc lưu trước khi cho phép rời tài liệu, không trông vào replace |

Khi sửa, bắt đầu từ một bất biến cụ thể. Ví dụ: “mỗi plan thử gửi tối đa một lần” dễ kiểm tra hơn “nút gửi hoạt động đúng”. Nếu cùng một lỗi xuất hiện ở cả assign và replace, nguyên nhân có thể nằm ở lớp chuẩn bị hoặc tiêu thụ plan, không phải ở lựa chọn method.

## Bài thực hành

Mỗi bài dùng một bản sao độc lập của lab và dữ liệu hư cấu. Không thêm mạng, lưu trữ hoặc điều hướng thật. Các bài 2 và 4 đặt mã kiểm tra trong IIFE của script, ngay trước dòng `// Bộ điều khiển giao diện.`, để dùng được các hàm lõi cùng phạm vi; mỗi bài chạy trên bản sao riêng, không biến chúng thành API toàn cục.

### Bài 1. Giải thích hành trình theo ý định

Cho chuỗi mô hình tổng quan → danh mục → DOM, mọi đích dùng level all. Chọn mode cho bước từ DOM sang review trong hai tình huống độc lập:

1. Người dùng thường quay lại DOM để đọc tiếp.
2. DOM chỉ là một màn trung gian của lượt dẫn đường đã kết thúc.

Đầu ra: lý do dựa trên nhu cầu quay lại, mảng entry sau bước cuối và nơi Back mô hình tới. Không giải thích bằng tốc độ method và không suy thành bảo đảm mọi session history thật.

### Bài 2. Chứng minh kế hoạch cũ bị từ chối

Ở mức lõi, tạo model A ở trạng thái đầu và một plan DOM/all/assign với selection revision 0. Tạo model B mới, cũng revision 0 và cùng sourceHref, rồi thử dùng plan A cho B.

Đầu ra: assertion cho kết quả stale; B vẫn một entry, calls 0 và revision 0. Giải thích vì sao fixture cố ý cho các con số và URL nguồn trùng nhau, cũng như vai trò của owner.

### Bài 3. Thêm route bằng hợp đồng cố định

Thêm mã events với đường dẫn `./events.html`. Cập nhật đúng bề mặt lựa chọn và bảng mô tả route; không thay controller bằng các nhánh mang tên route.

Đầu ra: thay đổi dữ liệu và HTML cần thiết, hai URL kỳ vọng theo level, cùng bốn ca tạo/gửi cho tích hai level và hai mode. Hai mode phải dùng lại cùng lớp chuẩn bị. Không thêm ô nhập URL tùy ý hay method điều hướng thật.

### Bài 4. Phân biệt lỗi giới hạn và replace

Từ model mới, gửi bảy assign, lần lượt catalog/all ở lượt lẻ và dom/all ở lượt chẵn, để đạt tám entry tính cả tổng quan. Ở entry cuối, tạo plan review/all/assign và thử gửi; sau đó tạo plan review/all/replace mới và gửi. Cuối cùng Back một bước rồi tạo catalog/all/assign và gửi.

Đầu ra: assertion cùng bảng độ dài, index, revision, calls ở bốn mốc: đầy mảng, assign bị từ chối, replace thành công, nhánh mới sau Back. So toàn bộ snapshot trước/sau lỗi, kể cả recent, để chứng minh không có thay đổi nửa chừng. Không cần tám URL duy nhất; chỉ tránh cùng đích ở hai lần nhận liên tiếp.

### Bài 5. Viết báo cáo bằng chứng trung thực

Viết hai đoạn báo cáo độc lập:

- A dành cho một lượt chỉ chạy test lõi với adapter mô hình.
- B là mẫu để điền sau khi thử hành trình Location trên các trang nội bộ riêng do bạn sở hữu, trong tab riêng.

Đầu ra: mỗi đoạn có phạm vi, môi trường, quan sát và phần chưa chạy. B cần chỗ ghi trạng thái tải đầu, cách kích hoạt, URL ứng viên, URL quan sát ở đích, một lần Back, focus và vị trí cuộn. Không điền đã đến trang, Back đúng hay AT đọc đúng nếu thiếu quan sát tương ứng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

Gọi O là tổng quan, C là catalog/all, D là dom/all và R là review/all. Trước bước cuối, mảng là `[O, C, D]`, index 2.

- Tình huống 1: chọn assign theo ý định giữ D là điểm đọc tiếp. Theo quy ước lab, sau gửi là `[O, C, D, R]`, index 3; Back tới D.
- Tình huống 2: chọn replace theo ý định bỏ riêng bước trung gian D của lần chuyển này. Sau gửi là `[O, C, R]`, index 2; Back tới C. O và C không bị xóa.

Lý do nằm ở điểm dừng hữu ích cho người dùng, không ở “nhanh hơn”. Mảng là kết quả của mô hình ứng dụng; lịch sử thật còn ngữ cảnh tải và quy tắc nền tảng nên cần bằng chứng riêng.

### Bài 2

Đoạn kiểm tra độc lập sau ném lỗi nếu owner không được kiểm tra đúng:

```javascript
{
  const expect = (value, label) => {
    if (!value) throw new Error(label);
  };
  const a = createHistoryModel();
  const stateA = a.snapshot();
  const planA = buildPlan({
    route: "dom", level: "all", mode: "assign"
  }, stateA, 0);
  const b = createHistoryModel();
  const stateB = b.snapshot();
  expect(stateA.revision === stateB.revision, "Cùng revision");
  expect(stateA.href === stateB.href, "Cùng nguồn");
  expect(stateA.owner !== stateB.owner, "Khác chủ sở hữu");
  expect(requestPlan(planA, b, 0).kind === "stale", "Từ chối plan A");
  const after = b.snapshot();
  expect(after.entries.length === 1 && after.calls === 0 &&
    after.revision === 0, "B không thay đổi");
  a.dispose();
  b.dispose();
}
```

Cố ý giữ revision và nguồn giống nhau để test không vô tình vượt qua nhờ một điều kiện stale khác. Nếu chỉ kiểm tra target hoặc số revision, kế hoạch của model khác vẫn có thể lọt qua; owner xác định phiên mô hình, không phải một quyền truy cập.

### Bài 3

Trong object ROUTES hiện có, giữ ba dòng cũ và thêm dòng dữ liệu events; cần dấu phẩy sau dòng review:

```javascript
const ROUTES = Object.freeze({
  catalog: "./catalog.html",
  dom: "./dom.html",
  review: "./review.html#summary",
  events: "./events.html"
});
```

Trong select route, thêm option sau cùng; trong bảng mục 5 thêm hàng events, đường dẫn ./events.html, ý nghĩa “Bài sự kiện”.

```html
<option value="events">Bài sự kiện</option>
```

Hai ứng viên kỳ vọng là `https://example.invalid/learn/browser/events.html?level=all` và `https://example.invalid/learn/browser/events.html?level=beginner`. ALLOWED_TARGETS tự được xây lại từ ROUTES và LEVELS nên không thêm nhánh if riêng cho events ở lớp gửi.

| Level | Mode | Kỳ vọng khi mỗi ca dùng model mới |
| --- | --- | --- |
| all | assign | requested; hai entry, index 1, target là events với level all |
| beginner | assign | requested; hai entry, index 1, target là events với level beginner |
| all | replace | requested; một entry ở index 0, target là events với level all |
| beginner | replace | requested; một entry ở index 0, target là events với level beginner |

Mỗi ca phải Tạo ứng viên rồi mới Gửi; chỉ nhìn option xuất hiện chưa chứng minh lớp gửi nhận target. Bốn ca đều calls 1, revision 1 và không gọi Location thật.

### Bài 4

Đoạn sau kiểm tra đúng chuỗi dữ kiện đã cho, kể cả nhánh sau Back:

```javascript
{
  const expect = (value, label) => {
    if (!value) throw new Error(label);
  };
  const model = createHistoryModel();
  const sendFresh = (route, mode) => requestPlan(
    buildPlan({ route, level: "all", mode }, model.snapshot(), 0),
    model, 0
  );
  const shape = (state) => JSON.stringify({
    entries: state.entries, index: state.index, href: state.href,
    revision: state.revision, calls: state.calls, recent: state.recent
  });
  for (let n = 1; n <= 7; n += 1) {
    expect(sendFresh(n % 2 ? "catalog" : "dom", "assign").kind ===
      "requested", "Nhận một assign hữu hạn");
  }
  const full = model.snapshot();
  expect(full.entries.length === 8 && full.index === 7 &&
    full.revision === 7 && full.calls === 7, "Đủ tám entry");
  let failure = null;
  try {
    sendFresh("review", "assign");
  } catch (error) {
    failure = error;
  }
  const rejected = model.snapshot();
  expect(failure instanceof RangeError, "Lỗi giới hạn của model");
  expect(full.owner === rejected.owner && shape(full) ===
    shape(rejected), "Từ chối nguyên vẹn, kể cả recent");
  expect(sendFresh("review", "replace").kind === "requested",
    "Replace vẫn được nhận");
  const replaced = model.snapshot();
  expect(replaced.entries.length === 8 && replaced.index === 7 &&
    replaced.revision === 8 && replaced.calls === 8 &&
    replaced.href === buildTarget("review", "all"), "Thay tại chỗ");
  expect(model.traverse(-1), "Back một bước");
  expect(sendFresh("catalog", "assign").kind === "requested",
    "Tạo nhánh mới sau Back");
  const branched = model.snapshot();
  expect(branched.entries.length === 8 && branched.index === 7 &&
    branched.revision === 10 && branched.calls === 9 &&
    branched.href === buildTarget("catalog", "all"), "Mốc cuối");
  expect(!branched.entries.includes(buildTarget("review", "all")),
    "Bỏ forward review");
  expect(branched.recent.length === 8, "Chẩn đoán cũng có giới hạn");
  model.dispose();
}
```

| Mốc | Độ dài | index | revision | calls |
| --- | ---: | ---: | ---: | ---: |
| Đầy mảng | 8 | 7 | 7 | 7 |
| Assign review bị từ chối | 8 | 7 | 7 | 7 |
| Replace review được nhận | 8 | 7 | 8 | 8 |
| Back rồi assign catalog | 8 | 7 | 10 | 9 |

Lỗi không commit mảng, không tăng bộ đếm và không sửa chẩn đoán. Replace không cần entry thứ chín. Back làm revision tăng một nhưng không tăng calls; assign sau đó cắt phần forward trước khi xét giới hạn, nên vẫn đủ chỗ. Ở giao diện, plan đã thử gửi bị tiêu thụ ngay cả khi lỗi; muốn replace phải tạo một plan mới. Hàm lõi tự nó không tuyên bố đã thực hiện việc tiêu thụ plan của UI.

### Bài 5

A nên là báo cáo có chỗ ghi kết quả thực, không biến kết quả kỳ vọng thành kết quả đã chạy. Ví dụ mẫu trước khi chạy:

```text
A — Phạm vi: URL API và mô hình trong bộ nhớ, không gọi Location/History thật.
Môi trường/runtime: NOT_RUN; điền runtime và phiên bản khi thực sự chạy.
Ca kiểm tra: URL route/level, chọn mode, stale owner/revision, giới hạn và nhánh.
Kết quả quan sát, số assertion và lỗi: NOT_RUN; điền theo đầu ra thật.
Chưa chạy: nạp tài liệu đích, Back tab, focus/scroll, bfcache, bàn phím và AT.
Kết luận được phép sau PASS: đúng các bất biến đã kiểm tra trong runtime đã ghi.
```

B là mẫu báo cáo tích hợp riêng, không yêu cầu sửa lab để đi tới địa chỉ tùy ý:

```text
B — Phạm vi: các trang nội bộ vô hại do người kiểm thử sở hữu, một tab riêng.
Trình duyệt/phiên bản và nền tảng: NOT_RUN.
URL đầu, trạng thái tải đầu, cách kích hoạt: NOT_RUN.
Mode và URL ứng viên tuyệt đối: NOT_RUN.
URL/nội dung đích quan sát được sau yêu cầu: NOT_RUN.
Một lần Back: URL, dữ liệu, focus và vị trí cuộn quan sát được: NOT_RUN.
Bàn phím, AT và bfcache: NOT_RUN; nếu có thử, ghi phép thử và quan sát riêng.
Giới hạn/BLOCKED kèm lý do và phần còn lại: NOT_RUN.
Kết luận: chỉ đánh PASS cho tiêu chí có quan sát, không chỉ dựa history.length.
```

Nếu bị chặn bởi môi trường, ghi BLOCKED cùng lý do cho ca đó, không chuyển thành PASS. Test handler với persisted chỉ cho biết nhánh chính sách ứng dụng đã chạy; nó không được điền vào ô đã kiểm thử bfcache thực.

</details>

## Câu hỏi tự kiểm tra

1. Tạo một URL rồi sửa searchParams khác gì ghi location.href về mặt hiệu ứng lên tài liệu hiện tại?
2. Vì sao method không ném lỗi, hoặc await giá trị trả về của nó, vẫn chưa cho phép báo “đích đã tải”?
3. Khác biệt giữa xử lý lịch sử auto của assign và yêu cầu replace là gì? Vì sao không hứa tuyệt đối rằng assign luôn thêm một entry?
4. Một plan còn cùng targetHref nhưng có thể stale trong những tình huống nào? So riêng chuỗi đích có đủ không?
5. aria-disabled trên button khác disabled ở trách nhiệm handler và hành trình bàn phím như thế nào?
6. Vì sao entries.length trong lab và một test handler persisted không chứng minh lịch sử tab hay khả năng bfcache của trình duyệt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. URL là ứng viên độc lập; sửa searchParams chỉ sửa dữ liệu của ứng viên. Ghi location.href gửi yêu cầu điều hướng gắn với tài liệu, nên phải chuẩn bị đích xong trước bước ghi. Dùng từ “ứng viên” tránh nhầm xây chuỗi với tải tài nguyên.
2. Location không trả Promise xác nhận tải đích. Method trả bình thường chỉ cho phép nhãn requested ở lớp gửi; await undefined không bổ sung tín hiệu từ tài liệu khác. Việc tải và nghiệp vụ ở đích là những quan sát/hợp đồng khác.
3. Assign dùng xử lý lịch sử auto, còn replace yêu cầu thay entry hiện tại. Auto có thể chuyển sang thay entry trong điều kiện chuẩn nêu về tài liệu chưa tải xong và thiếu kích hoạt tạm thời; lịch sử thực cũng không chỉ là mảng của lab. Vì vậy chọn theo ý định quay lại rồi kiểm thử ngữ cảnh thật, không nói replace xóa mọi entry.
4. Đổi lựa chọn làm selection revision khác; di chuyển hoặc nhận yêu cầu làm model revision khác; Reset tạo owner khác dù revision và URL nguồn có thể trùng. SourceHref cũng phải khớp. Cùng target không chứng minh người dùng đã đọc/xác nhận nó trong ngữ cảnh hiện tại.
5. Aria-disabled công bố trạng thái nhưng không tự ngăn click; lab giữ button trong thứ tự focus và tự guard, thông báo lý do khi không có hành động. Disabled có hành vi vô hiệu hóa gốc và thường loại khỏi thứ tự Tab, nên cần cân nhắc đường tiếp tục. Phải thử focus/bàn phím thật trước khi kết luận trải nghiệm đạt yêu cầu.
6. Lab sở hữu toàn bộ mảng nên biết độ dài của riêng nó, không đọc session history của tab. Gọi handler với persisted chỉ kiểm tra nhánh bỏ plan/giữ model của ứng dụng, không gây một lần lưu và khôi phục tài liệu thật. Hai loại bằng chứng đó không thay thế test browser có quan sát URL, Back, focus và vòng đời.

</details>

## Checklist trước khi xuất bản

- [ ] Nhãn và tài liệu tách rõ tạo ứng viên, gửi yêu cầu, tải đích và hoàn tất nghiệp vụ; không báo loaded từ requested.
- [ ] Lý do chọn assign/replace ghi được màn hình nào là điểm quay lại hữu ích, không hứa xóa toàn bộ lịch sử.
- [ ] Route và level chỉ lấy từ fixture; mỗi cặp tạo đúng URL tuyệt đối với base đã công bố, kể cả query và fragment.
- [ ] Lab không gọi Location/History thật, không có mạng/lưu trữ và không biến địa chỉ example.invalid thành liên kết truy cập.
- [ ] Tạo ứng viên không sửa mô hình; snapshot không làm lộ mảng mutable; kiểm tra owner, hai revision và nguồn trước gửi.
- [ ] Sau một lần thử gửi, UI tiêu thụ plan kể cả khi lỗi và không có timer tự gửi lại.
- [ ] Đổi select, Back/Forward kể cả ở biên, Reset và nhánh khôi phục persisted bỏ plan theo đúng chính sách UI.
- [ ] Assign vượt tám entry bị từ chối nguyên vẹn; replace lúc đầy và assign tạo nhánh sau Back có assertion riêng.
- [ ] Nút dùng ngữ nghĩa gốc, aria-disabled có guard; thử nhãn, Tab, Enter và focus thật trước khi đánh dấu phần bàn phím đạt.
- [ ] Một status nhận thông báo; vùng chẩn đoán dùng textContent, không tự gắn thêm live region gây thông báo trùng.
- [ ] Báo cáo ghi runtime, adapter và ca thực sự chạy; native navigation, focus, AT và bfcache chưa thử được ghi NOT_RUN/BLOCKED.
- [ ] Năm bài thực hành và sáu câu tự kiểm tra có đáp án ẩn khớp số; nguồn chính thức được dùng đúng phạm vi, không biến mô hình thành đặc tả.

## 10. Điều cần giữ lại

Điều hướng là một điểm chuyển trách nhiệm. Chuẩn bị một đích không phải gửi yêu cầu; gửi yêu cầu không phải quan sát tài liệu đích; thay entry hiện tại không phải xóa toàn bộ lịch sử.

Một thiết kế dễ kiểm tra bắt đầu bằng ý định hành trình, xây URL ứng viên độc lập, giữ snapshot nhất quán và gửi đúng một lần qua bề mặt có hiệu ứng. Phòng thực hành chỉ minh họa cấu trúc ấy bằng mô hình có giới hạn. Khi bước sang trình duyệt thật, hãy giữ nguyên sự phân biệt giữa hợp đồng ứng dụng, lời hứa nền tảng và bằng chứng đã quan sát.

## Tài liệu tham khảo

- [WHATWG HTML — The Location interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-location-interface): hợp đồng của href, assign, replace và các bước gửi yêu cầu.
- [WHATWG HTML — Navigation and session history](https://html.spec.whatwg.org/multipage/browsing-the-web.html#navigation-and-session-history): đối chiếu các khái niệm xử lý lịch sử khi tích hợp; mô hình mảng của bài không triển khai thuật toán này.
- [WHATWG URL — URL class](https://url.spec.whatwg.org/#api): xây và tuần tự hóa ứng viên với base tường minh.
- [WHATWG HTML — Links](https://html.spec.whatwg.org/multipage/links.html#links-created-by-a-and-area-elements): tra ngữ nghĩa hyperlink khi người dùng muốn mở một tài nguyên.
- [WAI — Understanding On Input](https://www.w3.org/WAI/WCAG22/Understanding/on-input.html): cân nhắc thay đổi ngữ cảnh khi người dùng chỉnh giá trị điều khiển.
- [WAI — Understanding Link Purpose](https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-context.html): viết tên đích và ngữ cảnh giúp người dùng dự đoán hành động.
- [WHATWG HTML — PageTransitionEvent](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-pagetransitionevent-interface): tra persisted cho kế hoạch kiểm thử vòng đời; gọi handler mô phỏng không chứng minh bfcache thật.
