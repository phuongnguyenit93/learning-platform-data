# Đọc, ghi và mã hóa tham số bằng URLSearchParams

> **Trọng tâm bài học:** Đọc và ghi query như danh sách cặp có thứ tự, rồi áp hợp đồng riêng cho khóa đơn trị, khóa lặp và giá trị rỗng. **Nguyên tắc cốt lõi:** Tạo thay đổi trên bản sao, chỉ mã hóa ở bề mặt tuần tự hóa và kiểm tra lại quyền sở hữu trước khi chấp nhận một ứng viên.

## Mục tiêu học tập

- Phân biệt query riêng, URL đầy đủ và giá trị chuỗi chưa mã hóa.
- Đối chiếu `get`, `getAll`, `has` với yêu cầu về khóa lặp, khóa vắng và giá trị rỗng.
- Dự đoán vòng đọc–ghi của tiếng Việt, khoảng trắng và dấu cộng thật.
- Chọn phép thêm, thay, xóa hoặc sắp cặp mà không làm mất dữ liệu ngoài ý định.
- Thiết kế nguồn và ứng viên độc lập với schema q/page/tag có giới hạn rõ ràng.
- Kiểm chứng cặp đầu ra, nguồn không đổi và việc vô hiệu hóa bản xem trước đã cũ.

## 1. Bối cảnh và kiến thức chuẩn bị

Một bộ lọc bài học có thể có từ khóa, số trang và nhiều nhãn. Khi đưa các giá trị ấy vào query, công việc không chỉ là ghép `tên=giá_trị`: cần giữ đúng dấu cộng, tiếng Việt, giá trị rỗng, khóa lặp và thứ tự mà hợp đồng của ứng dụng đã chọn.

Bài này dùng `URLSearchParams` trong JavaScript của trình duyệt để chuyển đổi giữa **danh sách cặp chuỗi** và **chuỗi query**. Bài không gửi yêu cầu, không điều hướng, không ghi lịch sử và không lưu dữ liệu. URL mang host `example.invalid` chỉ xuất hiện như văn bản để đối chiếu. Mọi dữ liệu thực hành đều hư cấu.

Bạn cần biết biến, mảng, vòng lặp, Set, hàm, try/catch, đọc giá trị điều khiển và tạo node DOM. Các mục tiêu ở đầu bài được áp dụng trên đúng hợp đồng q/page/tag bên dưới.

Điểm xuất phát quan trọng: **query chưa phải mô hình có kiểu**. Ứng dụng vẫn phải quyết định `page` là gì, khóa nào được lặp và giá trị rỗng có nghĩa gì.

## 2. Mô hình: danh sách có thứ tự, không phải object thông thường

Hãy tưởng tượng query sau là một phiếu ghi nhận, trong đó một người có thể chọn hai nhãn:

```js
const params = new URLSearchParams("q=DOM&tag=dom&tag=events&note=");
console.log([...params]);
// [
//   ["q", "DOM"],
//   ["tag", "dom"],
//   ["tag", "events"],
//   ["note", ""]
// ]
console.log(params.get("tag"));    // "dom"
console.log(params.getAll("tag")); // ["dom", "events"]
console.log(params.has("note"));   // true
console.log(params.get("note"));   // ""
console.log(params.has("page"));   // false
console.log(params.get("page"));   // null
```

Trong thiết kế của phiếu này, `tag` nhiều giá trị là chủ ý. Dùng `get("tag")` rồi kết luận rằng chỉ có một lựa chọn là đọc thiếu dữ liệu. Ngược lại, nếu `page` phải là đơn trị, gọi `get("page")` chưa kiểm tra được có bao nhiêu lần nó xuất hiện. Tài liệu [MDN về URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams) và [WHATWG URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams) mô tả mô hình cặp và các phương thức đọc này.

Đừng biến ngay kết quả thành `Object.fromEntries(params)` nếu vẫn cần khóa lặp. Object ấy chỉ giữ một thuộc tính cùng tên; thông tin về số lần xuất hiện đã bị gom mất. Với bộ lọc, có thể cần hai biểu diễn song song:

- **Biểu diễn truyền tải:** toàn bộ các cặp, gồm cả thứ tự và số lần lặp.
- **Mô hình nghiệp vụ:** một từ khóa, một số trang hợp lệ và tập nhãn hiệu lực.

Đó là hai trách nhiệm khác nhau. Không nên dùng thay thế nhau chỉ vì ví dụ đầu tiên chỉ có ba khóa.

## 3. Đưa dữ liệu vào theo đúng bề mặt

### Query riêng

Constructor nhận chuỗi query, có thể có một dấu `?` ở đầu. Nó không phải bộ phân tích một URL đầy đủ. Khi đã có URL đầy đủ, dùng `URL` để tách phần query trước; đừng tự tìm dấu `?` rồi cắt chuỗi. [MDN: constructor URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/URLSearchParams).

```js
const fromQuery = new URLSearchParams("?q=DOM&tag=events");
const address = new URL("https://example.invalid/lessons?q=DOM&tag=events#catalog");
const fromURL = new URLSearchParams(address.searchParams);
console.log(fromQuery.toString() === fromURL.toString()); // true
console.log(fromURL.has("catalog"));                    // false
```

Ở đây `#catalog` thuộc fragment của URL, không phải một nhãn lọc. Nếu truyền một chuỗi tùy ý có `#` trực tiếp cho `URLSearchParams`, API không tự biến đoạn đó thành fragment. Vì vậy mỗi hàm phải công bố nó nhận **URL**, **query** hay **giá trị đã tách**.

### Dữ liệu đã có cấu trúc

Khi giá trị đến từ điều khiển giao diện, dùng cặp hoặc phương thức ghi. Không cần tự ghép rồi phân tích lại. Mảng cặp cũng thể hiện khóa lặp rõ hơn object:

```js
const pairs = [
  ["q", "C++ và DOM"],
  ["tag", "dom"],
  ["tag", "forms"],
  ["note", ""]
];
const generated = new URLSearchParams(pairs);
console.log(generated.get("q"));    // "C++ và DOM"
console.log(generated.getAll("tag")); // ["dom", "forms"]
```

Trong API của ứng dụng, hãy nhận kiểu bạn thật sự hỗ trợ. Ví dụ `buildFilter({ page: 2, tags: ["dom"] })` nên tự xử lý mảng nhãn bằng các cặp, thay vì trông chờ object constructor tự phát minh một định dạng mảng. Nếu sau này hệ thống chọn `tag[]` thay cho `tag`, đó là tên khóa theo hợp đồng mới, không phải tính năng tự hiểu mảng của API.

## 4. Mã hóa ở đường ra, giải mã ở đường vào

Khi gọi `append` hoặc `set`, đưa **giá trị chuỗi mong muốn**, chưa chạy `encodeURIComponent`. Khi đọc bằng `get` hoặc `getAll`, dùng kết quả như chuỗi đã được API giải mã cho bề mặt này. Không thêm một lượt giải mã tùy tiện.

```js
const text = "C++ và DOM";
const query = new URLSearchParams();
query.set("q", text);
const serialized = query.toString();
console.log(serialized);
// q=C%2B%2B+v%C3%A0+DOM
console.log(new URLSearchParams(serialized).get("q") === text); // true

const fromRaw = new URLSearchParams("q=C++");
console.log(fromRaw.get("q")); // "C  " (hai khoảng trắng sau C)

const literalPlus = new URLSearchParams();
literalPlus.set("q", "C++");
console.log(literalPlus.toString()); // q=C%2B%2B
```

Bề mặt `application/x-www-form-urlencoded` dùng `+` cho khoảng trắng U+0020 khi tuần tự hóa; dấu cộng thật cần được biểu diễn khác. Đây là lý do nên truyền giá trị cho API thay vì nội suy giá trị vào chuỗi query. [MDN: toString](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/toString).

Một hợp đồng kiểm thử hữu ích cho dữ liệu hư cấu của bài là: **ghi một chuỗi Unicode hợp lệ, tuần tự hóa, phân tích lại, rồi nhận đúng chuỗi ấy**. Điều đó không đòi chuỗi đầu ra phải giống cách viết ban đầu từng byte. Ví dụ hai nguồn sử dụng `+` và `%20` có thể cùng được đọc thành khoảng trắng; nguồn có `flag` và nguồn có `flag=` cùng cho giá trị rỗng. Khi serialize lại, cách trình bày có thể thống nhất về một dạng.

Không dùng URLSearchParams để giữ nguyên một văn bản query cần bảo toàn từng ký tự nguồn. Nếu cần đối chiếu văn bản gốc, giữ riêng chuỗi nguồn, bên cạnh mô hình đã phân tích. Đừng sửa mô hình rồi gọi kết quả mới là bản sao nguyên văn của đầu vào.

Cũng cần phân biệt độ dài JavaScript với độ dài query xuất ra. Một chữ tiếng Việt có thể cần nhiều byte UTF-8 và nhiều ký tự `%HH`; giới hạn mà lab áp dụng cho văn bản nhập không phải tuyên bố về giới hạn độ dài URL của trình duyệt hoặc máy chủ.

## 5. Chọn phép ghi theo ý nghĩa của khóa

| Ý định của bộ lọc | Phép ghi thích hợp | Điều phải kiểm tra trong hợp đồng |
| --- | --- | --- |
| Thêm một lần chọn nhãn | `append("tag", value)` | Có cho phép chọn trùng cùng một nhãn không? |
| Thay từ khóa đơn trị | `set("q", value)` | Giá trị rỗng có được giữ hay bỏ khóa? |
| Bỏ toàn bộ các nhãn cũ | `delete("tag")` | Các khóa ngoài `tag` có phải giữ không? |
| Đọc đủ các lựa chọn | `getAll("tag")` | Thứ tự có ý nghĩa hay chỉ dùng như một tập? |
| Kiểm tra khóa có mặt | `has("q")` | Khác biệt giữa không có và có nhưng rỗng là gì? |
| Xuất query | `toString()` | Có cần thêm `?` ở nơi ghép không? |

`append` phù hợp với danh sách chọn nhiều; `set` phù hợp với việc chốt một giá trị. `set` xử lý các lần cùng tên thành một giá trị, nên đừng dùng nó để thêm nhãn thứ hai. [MDN: append](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/append), [MDN: set](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/set).

```js
const list = new URLSearchParams("tag=dom&sort=title&tag=events");
list.append("tag", "forms");
console.log(list.getAll("tag")); // ["dom", "events", "forms"]
list.set("tag", "forms");
console.log([...list]); // [["tag", "forms"], ["sort", "title"]]
list.delete("tag");
console.log(list.toString()); // sort=title
```

API hiện có cả `delete(name, value)` và `has(name, value)` để làm việc với cặp cụ thể. Với yêu cầu hỗ trợ một tập trình duyệt cũ, kiểm tra khả năng ấy riêng; sự tồn tại của constructor không chứng minh mọi bổ sung đều có mặt. Lab dưới đây chỉ cần dạng một đối số của `delete` và `has`. Nếu dùng thao tác hai đối số ở sản phẩm, thêm ca thử hành vi, không suy từ số tham số của hàm. [MDN: delete](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/delete), [MDN: has](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/has).

### Thứ tự cần chính sách rõ

`sort()` sắp theo tên khóa, ổn định đối với các cặp cùng tên, không phải sắp theo giá trị hoặc theo bảng chữ cái ngôn ngữ của người dùng. Hãy dùng một bản sao nếu việc sắp chỉ phục vụ so sánh. [MDN: sort](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/sort).

```js
const original = new URLSearchParams("tag=forms&q=DOM&tag=dom");
const ordered = new URLSearchParams(original);
ordered.sort();
console.log(ordered.toString());  // q=DOM&tag=forms&tag=dom
console.log(original.toString()); // tag=forms&q=DOM&tag=dom
```

Bộ lọc trong bài không tự sắp toàn bộ query: nó giữ thứ tự tương đối của cặp ngoài phạm vi quản lý, còn các nhãn được tạo từ giao diện có thứ tự cố định. Đó là quyết định ứng dụng, không phải một “chuẩn canonical” dùng được cho mọi hệ thống. Không tự sort một query bên ngoài khi chưa biết phía nhận có coi thứ tự là một phần hợp đồng hay không.

## 6. Quyền sở hữu: đối tượng sống và bản xem trước độc lập

Lấy `const params = url.searchParams` rồi sửa `params` là sửa query của chính đối tượng `url`. Trái lại, `new URLSearchParams(url.searchParams)` tạo danh sách độc lập. Bài lab chọn cách thứ hai để nguồn đã chấp nhận không đổi trong lúc dựng bản xem trước. [WHATWG: cơ chế cập nhật URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams).

```js
const address = new URL("https://example.invalid/lessons?q=DOM%20c%C6%A1+b%E1%BA%A3n~");
const before = address.href;
const draft = new URLSearchParams(address.searchParams);
draft.set("page", "2");
console.log(address.href === before); // true

address.searchParams.set("page", "2");
console.log(address.href === before); // false
```

Sửa qua `searchParams` còn có thể đổi cách serialize các giá trị đã có, dù bạn chỉ định đổi một khóa. Đừng đánh đồng “giá trị đọc lại không đổi” với “chuỗi href không đổi”. Trong một giao diện có nút Hủy, giữ nguồn độc lập còn làm cho hành vi đơn giản hơn: Hủy chỉ việc bỏ bản xem trước, không phải hoàn tác từng phép `set` trên đối tượng dùng chung.

Khi duyệt để quyết định xóa hoặc viết lại nhiều cặp, nên tạo snapshot hoặc xây một danh sách mới. Iterator của một đối tượng mutable không phải danh sách chụp riêng chỉ vì vòng lặp đã bắt đầu. Trong lab, không sửa danh sách nguồn khi đang vẽ danh sách nguồn.

## 7. Hợp đồng của phòng thực hành

Ta xây một công cụ ngoại tuyến để đọc query của bộ lọc bài học và tạo ứng viên mới. Nó không thực hiện lọc dữ liệu thật. Nó chỉ làm rõ việc đọc, ghi, mã hóa và quyền sở hữu.

### Dữ kiện và quy tắc

Query mẫu chứa từ khóa `C++ và DOM`, hai nhãn `dom`, `events`, số trang `2`, một `note` rỗng và một `flag` không có dấu bằng trong văn bản nguồn.

- `q`: không có hoặc có đúng một lần; cho phép chuỗi rỗng và giữ nguyên khoảng trắng; tối đa 80 code point Unicode.
- `page`: không có thì mô hình đọc là trang `1`; nếu có phải là chuỗi nguyên thập phân từ `1` đến `99`, không có số 0 đứng đầu. Chuỗi rỗng không hợp lệ.
- `tag`: được lặp; mỗi giá trị phải thuộc `dom`, `events`, `forms`; bản đọc hiệu lực bỏ trùng theo lần xuất hiện đầu tiên.
- Khóa khác: được giữ dưới dạng cặp trong nguồn và ứng viên, nhưng không được giải thích thành bộ lọc.
- Văn bản nguồn nhập: tối đa 1.200 code point. Cả nguồn lẫn ứng viên: tối đa 24 cặp; tên tối đa 40, giá trị tối đa 120 code point. Đây là giới hạn của lab, không phải của API nền tảng. Chuỗi serialize có thể dài hơn văn bản đầu vào do mã hóa; builder kiểm tra giới hạn cặp đã giải mã, không dùng độ dài chuỗi xuất thay cho giới hạn ấy.
- Khi tạo ứng viên: `q` theo ô chọn “Ghi khóa q”; `page` luôn được ghi; toàn bộ `tag` cũ được thay bằng lựa chọn hiện tại theo thứ tự `dom`, `events`, `forms`.
- Khóa không thuộc ba khóa trên được giữ theo **cặp đã phân tích**, không hứa giữ nguyên dấu bằng, cách viết escape hoặc vị trí byte trong chuỗi cũ.

Nếu nguồn có hai `page`, lab từ chối **chấp nhận làm nguồn**, dù URLSearchParams vẫn phân tích được. Bộ lọc không âm thầm chọn một trong hai. Khi sửa văn bản nguồn, lab bỏ nguồn đã chấp nhận và tắt nút tạo ứng viên cho đến lần đọc hợp lệ tiếp theo. Khi chỉ sửa điều khiển xây dựng, nguồn được giữ nhưng bản xem trước cũ bị xóa để không nhầm với cấu hình mới.

### Các phân tách thiết kế

1. `parseQuery` giới hạn văn bản đầu vào, tạo danh sách cặp rồi dùng `checkPairs` để giới hạn số cặp và độ dài chuỗi đã giải mã.
2. `readFilter` chịu trách nhiệm đơn trị, số trang và miền nhãn; nó không sửa danh sách truyền vào.
3. `buildCandidate` dựng trên một bản sao, rồi kiểm tra toàn bộ kết quả trước khi trả ra.
4. Phần vẽ DOM chỉ nhận chuỗi, danh sách và object thường. Nó không cần thao tác với địa chỉ hiện tại của trang.

Phân tách này cho phép thử quy tắc mà không cần giả lập trình duyệt. Phần dùng bàn phím, thông báo và bố cục vẫn cần kiểm tra trên trình duyệt thật.

### Luồng quyền sở hữu của lab

Sơ đồ mô tả quyết định của ứng dụng, không thay thế thuật toán parser của nền tảng. Nhánh sửa nguồn khác nhánh sửa builder: một nhánh thu hồi cả nguồn lẫn ứng viên, nhánh kia chỉ thu hồi ứng viên.

```mermaid
flowchart TD
  A["Nhập hoặc nạp query hư cấu"] --> B["Xóa nguồn và ứng viên trước đó"]
  B --> C["Parse và kiểm tra giới hạn cặp"]
  C -->|"Đọc được và trong giới hạn"| D{"Schema q page tag đạt?"}
  C -->|"Lỗi giới hạn đầu vào"| E
  D -->|"Không"| E["Giữ builder tắt và báo lỗi bằng chữ"]
  D -->|"Có"| F["Clone thành nguồn và tăng revision"]
  F --> G["Đổ mô hình vào điều khiển"]
  G --> H["Người học đổi builder"]
  H --> I["Xóa ứng viên nhưng giữ nguồn"]
  I --> J["Bấm tạo và dựng trên bản sao"]
  J --> K{"Kết quả qua giới hạn và schema?"}
  K -->|"Không"| L["Không công bố ứng viên cũ"]
  K -->|"Có"| M["Serialize và đọc lại để đối chiếu"]
  M --> N["Hiện cặp và URL minh họa bằng văn bản"]
  N --> H
  N --> O["Sửa văn bản nguồn"]
  O --> B
```

## 8. Ví dụ hoàn chỉnh: bàn làm việc query ngoại tuyến

### Dữ kiện, đầu ra và lý do thiết kế

**Đầu vào đầu-cuối:** dùng mẫu sáu cặp ở mục hợp đồng; giữ “Ghi khóa q”, đổi q thành `bài học C++`, page thành `4`, chỉ chọn `forms`. **Đầu ra cần đạt:** nguồn vẫn biểu diễn mẫu cũ; ứng viên có q/page mới, chỉ một tag forms, còn note rỗng và flag rỗng. Hai dấu cộng của q đọc lại phải còn nguyên; URL minh họa vẫn chỉ nằm trong pre.

Ba quyết định triển khai cần bảo toàn khi mở rộng:

1. **Chấp nhận nguồn là một cổng riêng.** `inspectSource` xóa trạng thái cũ trước khi đọc, nên nguồn `page=2&page=3` không thể để lại một builder đang trỏ tới kết quả trước đó. Parser thành công chưa đủ quyền trở thành nguồn.
2. **Builder không sở hữu đối tượng của bên gọi.** `buildCandidate` tạo clone rồi mới sửa; nếu q quá dài hoặc page sai, lỗi chỉ loại ứng viên. Bất biến nguồn không đổi được kiểm tra riêng với bất biến round trip.
3. **Kết quả nhìn thấy gắn với cấu hình hiện tại.** `builderChanged` xóa đầu ra đã cũ; thay raw còn xóa cả nguồn. Cách này tránh một pre hợp lệ về cú pháp nhưng không còn đại diện cho điều khiển người học đang nhìn.

Các nhánh nghiệm thu độc lập của mẫu:

| Hành động | Kết quả ứng dụng phải giữ |
| --- | --- |
| Đổi q/page/tag rồi tạo | Chỉ ứng viên đổi; các cặp ngoài schema vẫn còn |
| Đặt page thành chuỗi rỗng | Báo lỗi, không giữ ứng viên cũ như kết quả mới |
| Bỏ chọn Ghi khóa q | Ứng viên không có q; hasQ khi đọc lại là false |
| Sửa một ký tự raw sau khi có ứng viên | Nguồn bị thu hồi, builder tắt và ứng viên bị xóa |
| Chỉ đổi checkbox tag sau xem trước | Nguồn vẫn còn; phải bấm tạo lại trước khi dùng đầu ra |
| Chạy kiểm tra bằng fixture DOM | Chỉ xác nhận logic fixture, không xác nhận thao tác bàn phím hoặc AT |

Lưu toàn bộ khối sau thành `query-workbench.html`, rồi mở cục bộ trong trình duyệt. Không cần máy chủ hoặc thư viện. Dữ liệu hiển thị trong `pre` là văn bản, không phải liên kết có thể bấm. Trang không có form gửi, mã mạng, clipboard, storage hoặc lệnh đổi địa chỉ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn làm việc URLSearchParams ngoại tuyến</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; margin: 2rem auto; padding: 0 1rem; max-width: 62rem; }
    fieldset, section { margin-block: 1rem; padding: 1rem; border: 1px solid #777; }
    label { display: block; margin-block: .65rem; }
    input[type="text"], textarea { font: inherit; width: min(100%, 45rem); box-sizing: border-box; }
    textarea { min-height: 6rem; }
    button { font: inherit; margin: .3rem .4rem .3rem 0; }
    :focus-visible { outline: 3px solid #075da8; outline-offset: 3px; }
    pre, code { overflow-wrap: anywhere; white-space: pre-wrap; }
    pre { background: #f2f4f6; padding: .8rem; }
    .checks label { display: inline-block; margin-inline-end: 1rem; }
  </style>
</head>
<body>
  <h1>Bàn làm việc query ngoại tuyến</h1>
  <p>Chỉ dùng dữ liệu hư cấu. Không có yêu cầu mạng hoặc điều hướng.</p>
  <p id="scope">Nhập phần query, có hoặc không có dấu ? đầu tiên. Với URL đầy đủ,
    hãy tách .search bằng URL API trước. Công cụ không tự nhận dạng URL đầy đủ.</p>

  <fieldset>
    <legend>1. Chấp nhận nguồn</legend>
    <label for="raw">Văn bản query</label>
    <textarea id="raw" aria-describedby="scope" spellcheck="false"></textarea>
    <button id="inspect" type="button">Đọc nguồn</button>
    <button id="sample" type="button">Nạp mẫu hư cấu</button>
  </fieldset>

  <section aria-labelledby="source-heading">
    <h2 id="source-heading">Nguồn đã chấp nhận</h2>
    <p id="source-state">Chưa có nguồn.</p>
    <ol id="source-pairs"></ol>
    <h3>Mô hình đọc của bộ lọc</h3>
    <pre id="source-model">Chưa có.</pre>
    <h3>Query nguồn sau tuần tự hóa</h3>
    <pre id="source-query">Chưa có.</pre>
  </section>

  <fieldset id="builder" disabled>
    <legend>2. Tạo bản xem trước trên bản sao</legend>
    <label><input id="include-q" type="checkbox"> Ghi khóa q, kể cả khi từ khóa rỗng</label>
    <label for="keyword">Giá trị q chưa mã hóa</label>
    <input id="keyword" type="text" spellcheck="false">
    <label for="page">Trang từ 1 đến 99, không có số 0 đứng đầu</label>
    <input id="page" type="text" inputmode="numeric" value="1">
    <p>Nhãn mới, theo thứ tự cố định của công cụ:</p>
    <div class="checks">
      <label><input id="tag-dom" type="checkbox"> dom</label>
      <label><input id="tag-events" type="checkbox"> events</label>
      <label><input id="tag-forms" type="checkbox"> forms</label>
    </div>
    <button id="build" type="button">Tạo ứng viên, không đổi nguồn</button>
  </fieldset>

  <section aria-labelledby="candidate-heading">
    <h2 id="candidate-heading">Ứng viên mới nhất</h2>
    <ol id="candidate-pairs"></ol>
    <h3>Query ứng viên, không có dấu ? đầu</h3>
    <pre id="candidate-query">Chưa có.</pre>
    <h3>URL minh họa dưới dạng văn bản</h3>
    <pre id="candidate-url">Chưa có.</pre>
    <h3>Đối chiếu đọc lại</h3>
    <pre id="roundtrip">Chưa có.</pre>
  </section>
  <p id="notice" role="status">JavaScript chưa khởi tạo. Mọi đầu ra chỉ là văn bản.</p>

  <script>
    "use strict";
    const SAMPLE = "q=C%2B%2B+v%C3%A0+DOM&tag=dom&tag=events&page=2&note=&flag";
    const TAGS = ["dom", "events", "forms"];
    const ui = Object.fromEntries([
      "raw", "inspect", "sample", "source-state", "source-pairs", "source-model",
      "source-query", "builder", "include-q", "keyword", "page", "tag-dom",
      "tag-events", "tag-forms", "build", "candidate-pairs", "candidate-query",
      "candidate-url", "roundtrip", "notice"
    ].map(id => [id, document.getElementById(id)]));
    let source = null;
    let revision = 0;

    function lengthOf(text) {
      return [...text].length;
    }

    function parseQuery(raw) {
      if (typeof raw !== "string" || lengthOf(raw) > 1200) {
        throw new Error("Nguồn phải là chuỗi không quá 1.200 code point.");
      }
      const params = new URLSearchParams(raw);
      checkPairs(params);
      return params;
    }

    function checkPairs(params) {
      const pairs = [...params];
      if (pairs.length > 24) throw new Error("Danh sách vượt giới hạn 24 cặp của lab.");
      for (const [name, value] of pairs) {
        if (lengthOf(name) > 40 || lengthOf(value) > 120) {
          throw new Error("Một tên hoặc giá trị vượt giới hạn của lab.");
        }
      }
    }

    function readFilter(params) {
      const words = params.getAll("q");
      const pages = params.getAll("page");
      const tags = params.getAll("tag");
      if (words.length > 1 || pages.length > 1) {
        throw new Error("q và page chỉ được có tối đa một lần.");
      }
      const q = words.length === 0 ? "" : words[0];
      const page = pages.length === 0 ? "1" : pages[0];
      if (lengthOf(q) > 80) throw new Error("q vượt giới hạn 80 code point.");
      if (!/^[1-9][0-9]?$/.test(page)) {
        throw new Error("page phải từ 1 đến 99, không có số 0 đứng đầu.");
      }
      if (tags.some(tag => !TAGS.includes(tag))) {
        throw new Error("tag chỉ nhận dom, events hoặc forms và không được rỗng.");
      }
      return { hasQ: words.length === 1, q, page, tags: [...new Set(tags)] };
    }

    function buildCandidate(base, values) {
      if (typeof values.includeQ !== "boolean" || typeof values.q !== "string" ||
          typeof values.page !== "string" || !Array.isArray(values.tags) ||
          values.tags.some(tag => typeof tag !== "string" || !TAGS.includes(tag))) {
        throw new Error("Cấu hình tạo ứng viên không đúng hợp đồng.");
      }
      const next = new URLSearchParams(base);
      if (values.includeQ) next.set("q", values.q);
      else next.delete("q");
      next.set("page", values.page);
      next.delete("tag");
      for (const tag of TAGS) {
        if (values.tags.includes(tag)) next.append("tag", tag);
      }
      checkPairs(next);
      readFilter(next);
      return next;
    }

    function drawPairs(target, params) {
      const rows = [...params].map(([name, value], index) => {
        const li = document.createElement("li");
        const code = document.createElement("code");
        code.textContent = JSON.stringify([name, value]);
        li.append(code);
        li.setAttribute("data-pair-index", String(index));
        return li;
      });
      target.replaceChildren(...rows);
    }

    function clearCandidate() {
      ui["candidate-pairs"].replaceChildren();
      for (const id of ["candidate-query", "candidate-url", "roundtrip"]) {
        ui[id].textContent = "Chưa có ứng viên cho cấu hình hiện tại.";
      }
    }

    function clearSource() {
      source = null;
      ui.builder.disabled = true;
      ui["source-state"].textContent = "Chưa có nguồn hợp lệ cho văn bản hiện tại.";
      ui["source-pairs"].replaceChildren();
      ui["source-model"].textContent = "Chưa có.";
      ui["source-query"].textContent = "Chưa có.";
      clearCandidate();
    }

    function inspectSource() {
      clearSource();
      try {
        const parsed = parseQuery(ui.raw.value);
        const model = readFilter(parsed);
        source = new URLSearchParams(parsed);
        revision += 1;
        drawPairs(ui["source-pairs"], source);
        ui["source-state"].textContent = "Nguồn đã chấp nhận, lần " + revision + ".";
        ui["source-model"].textContent = JSON.stringify(model, null, 2);
        ui["source-query"].textContent = source.toString();
        ui["include-q"].checked = model.hasQ;
        ui.keyword.value = model.q;
        ui.page.value = model.page;
        for (const tag of TAGS) ui["tag-" + tag].checked = model.tags.includes(tag);
        ui.builder.disabled = false;
        ui.notice.textContent = "Đã đọc nguồn. Có thể tạo ứng viên trên một bản sao.";
      } catch (error) {
        ui.notice.textContent = error instanceof Error ? error.message : "Không đọc được nguồn.";
      }
    }

    function previewCandidate() {
      clearCandidate();
      if (source === null) {
        ui.notice.textContent = "Cần đọc một nguồn hợp lệ trước.";
        return;
      }
      try {
        const before = source.toString();
        const candidate = buildCandidate(source, {
          includeQ: ui["include-q"].checked,
          q: ui.keyword.value,
          page: ui.page.value,
          tags: TAGS.filter(tag => ui["tag-" + tag].checked)
        });
        const serialized = candidate.toString();
        const again = new URLSearchParams(serialized);
        const equalPairs = JSON.stringify([...candidate]) === JSON.stringify([...again]);
        const sourceUnchanged = source.toString() === before;
        if (!equalPairs || !sourceUnchanged) throw new Error("Đối chiếu nội bộ không đạt.");
        const address = new URL("https://example.invalid/lessons");
        address.search = serialized;
        address.hash = "catalog";
        drawPairs(ui["candidate-pairs"], candidate);
        ui["candidate-query"].textContent = serialized;
        ui["candidate-url"].textContent = address.href;
        ui.roundtrip.textContent = JSON.stringify({
          equalPairs,
          sourceUnchanged,
          filter: readFilter(again)
        }, null, 2);
        ui.notice.textContent = "Đã tạo ứng viên. Nguồn không đổi, không điều hướng.";
      } catch (error) {
        ui.notice.textContent = error instanceof Error ? error.message : "Không tạo được ứng viên.";
      }
    }

    function builderChanged() {
      clearCandidate();
      ui.notice.textContent = "Cấu hình đã đổi. Bấm Tạo ứng viên để xem kết quả mới.";
    }

    if (typeof URL !== "function" || typeof URLSearchParams !== "function") {
      ui.inspect.disabled = true;
      ui.sample.disabled = true;
      ui.builder.disabled = true;
      ui.notice.textContent = "Môi trường này thiếu URL hoặc URLSearchParams cần cho lab.";
    } else {
      ui.inspect.addEventListener("click", inspectSource);
      ui.sample.addEventListener("click", () => {
        ui.raw.value = SAMPLE;
        inspectSource();
      });
      ui.raw.addEventListener("input", () => {
        clearSource();
        ui.notice.textContent = "Văn bản nguồn đã đổi. Cần bấm Đọc nguồn lại.";
      });
      for (const id of ["include-q", "keyword", "page", ...TAGS.map(tag => "tag-" + tag)]) {
        ui[id].addEventListener("input", builderChanged);
        ui[id].addEventListener("change", builderChanged);
      }
      ui.build.addEventListener("click", previewCandidate);
      ui.raw.value = SAMPLE;
      inspectSource();
    }
  </script>
</body>
</html>
```

## 9. Đối chiếu lab theo từng hành trình

### Lần chạy đầu

Nguồn có sáu cặp. Mô hình đọc có `hasQ: true`, `q: "C++ và DOM"`, `page: "2"`, `tags: ["dom", "events"]`. Cặp `flag` sau khi đọc có giá trị rỗng, nên query nguồn tuần tự hóa sẽ kết thúc bằng `flag=`. Đây không phải lỗi thiếu dữ liệu trong bộ lọc: nó là khác biệt giữa văn bản nguồn và danh sách cặp mà ta đã chọn giữ.

Bấm Tạo ứng viên ngay, chưa sửa điều khiển. Các cặp `tag` cũ bị bỏ rồi được thêm lại ở cuối. `note` và `flag` còn đó. `roundtrip` báo hai điều khác nhau: các cặp ứng viên đọc lại giống nhau, và nguồn trước/sau dựng ứng viên không đổi. Không lấy một trong hai làm bằng chứng cho điều còn lại.

### Giữ rỗng hoặc bỏ q

Xóa chữ trong ô q, để “Ghi khóa q” được chọn, rồi tạo ứng viên. Kết quả có `q=`. Bỏ ô chọn ấy rồi tạo lại: kết quả không có `q`; mô hình đọc vẫn có q là chuỗi rỗng nhưng `hasQ` là `false`. Vì mô hình có trường `hasQ`, ta không phải đoán sự có mặt từ tính truthy của chuỗi.

Đây cũng là lý do không viết `if (params.get("q"))` khi câu hỏi thật là “khóa q có mặt không?”. Hãy hỏi đúng câu bằng `has`, hoặc giữ dấu hiệu hiện diện như lab.

### Nhãn lặp và giá trị bị từ chối

Đổi nguồn thành `tag=events&tag=events&page=2`, rồi đọc. Danh sách nguồn vẫn có hai cặp tag; mô hình hiệu lực có một nhãn events. Khi tạo ứng viên, giao diện checkbox chỉ biểu diễn một lựa chọn, nên ứng viên có một cặp events. Không tuyên bố builder là phép sao chép nguyên dạng khóa lặp: nó là phép dựng lại theo hợp đồng bộ lọc.

Đổi nguồn thành `page=2&page=3`. Việc chấp nhận nguồn thất bại vì page là đơn trị. Builder bị tắt và nguồn cũ đã xóa, nên bạn không tạo ứng viên từ một nguồn không còn tương ứng với văn bản hiện tại. Đổi thành `page=` hoặc `page=02` cũng thất bại theo chính sách số trang, không phải do URLSearchParams không đọc được query.

### Văn bản chưa mã hóa khác chuỗi query đã mã hóa

Nhập giá trị q là `C++ và DOM` trong builder. Đó là đường **ghi giá trị**. Nếu muốn nhập vào ô nguồn bằng tay, cần dùng biểu diễn query tương ứng, chẳng hạn `q=C%2B%2B+v%C3%A0+DOM`. Khi nhập thẳng `q=C++`, hai dấu cộng trong query được đọc thành hai khoảng trắng. Hai ô này cố ý nhận hai loại dữ liệu khác nhau.

### Bảo toàn khóa ngoài phạm vi

Nạp nguồn `note=bu%E1%BB%95i+s%C3%A1ng&tag=dom&page=3&view=compact`, đọc rồi đổi trang thành 4. Ứng viên còn `note` và `view`. Mã chỉ có quyền thiết kế ba khóa q/page/tag. Nếu một phiên bản ứng dụng muốn chỉ xuất khóa đã biết, hãy đổi tên hành động và ghi rõ sẽ bỏ khóa ngoài schema; đừng lén đổi chính sách ấy trong một hàm được gọi là “cập nhật trang”.

## 10. Giới hạn và kiểm thử theo lớp bằng chứng

Các hàm thuần về query có thể kiểm tra trong môi trường có triển khai URLSearchParams tương thích. Chạy chúng bằng Node giúp kiểm tra số liệu và logic, nhưng không chứng minh HTML đã được thao tác trên trình duyệt, người dùng Tab đúng đường hoặc trình đọc màn hình đã đọc status. Tương tự, giả lập DOM chỉ kiểm tra phần ứng dụng mà fixture mô tả.

| Ca | Đầu vào hoặc hành động | Kết quả cần đối chiếu |
| --- | --- | --- |
| Mẫu ban đầu | Nạp mẫu | Sáu cặp; q có hai dấu cộng thật; hai nhãn; page 2 |
| Unicode | Builder q là `bài học` | Giá trị đọc lại đúng chuỗi, không cần giống biểu diễn nguồn từng byte |
| Dấu cộng | Builder q là `C++` | Giá trị đọc lại còn `++`, query có `%2B` |
| Khoảng trắng | Nguồn `q=C++` | Giá trị là C và hai khoảng trắng, không phải C++ |
| Khóa rỗng | Nguồn `q=&page=1` | `hasQ` true, q rỗng |
| Khóa vắng | Nguồn `page=1` | `hasQ` false, q mặc định rỗng |
| Đơn trị | Nguồn có hai page | Từ chối chấp nhận, builder tắt |
| Nhãn lặp | Hai tag=dom | Nguồn có hai cặp; mô hình hiệu lực có một nhãn |
| Miền dữ liệu | tag rỗng hoặc ngoài ba nhãn | Từ chối với thông báo của lab |
| Quyền sở hữu | Tạo hai ứng viên khác nhau | Nguồn không đổi sau cả hai lần |
| Sửa sau xem trước | Đổi builder hoặc văn bản nguồn | Đầu ra ứng viên cũ biến mất; sửa nguồn yêu cầu đọc lại |
| Kích thước | Vượt 24 cặp hoặc giới hạn ký tự | Không chấp nhận làm nguồn; không còn kết quả cũ gây hiểu nhầm |
| Không có API | Môi trường thử thiếu URLSearchParams | Các hành động bị tắt; có câu báo giới hạn |
| Bàn phím | Tab, Space, Enter trên nút/checkbox | Điều khiển dùng được bằng bàn phím; focus không bị chuyển tùy tiện |

Khi chạy trình duyệt thật, ghi tên và phiên bản, cách mở tệp, dữ liệu đầu vào và kết quả quan sát. Đừng chỉ ghi PASS chung. Nếu chưa có trình đọc màn hình, ghi rõ phần AT chưa chạy. Kiểm tra ít nhất: nhãn textarea/input được nối đúng; trạng thái nguồn và ứng viên phân biệt được; `fieldset disabled` thể hiện đúng; viền focus nhìn thấy; chuỗi dài không làm mất thông tin chính.

Lab cố ý không thay đổi URL của trang. Vì vậy không thể dùng kết quả của nó để kết luận về Back/Forward, gửi form GET, Fetch, quy tắc query ở máy chủ hoặc việc chia sẻ liên kết trong ứng dụng thật. Các phần tích hợp ấy cần hợp đồng và bài thử riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Điều có thể đang bị trộn | Hướng điều chỉnh |
| --- | --- | --- |
| Nhãn thứ hai biến mất | Đọc danh sách bằng get | Dùng getAll và kiểm tra chính sách lặp |
| Đã có tag nhưng thêm tag mới thay hết | Dùng set cho thao tác thêm | Dùng append hoặc dựng lại danh sách nhãn có chủ ý |
| C++ thành C và khoảng trắng | Nội suy giá trị vào query thô | Đưa C++ trực tiếp cho set/append |
| Đọc lại có ký tự phần trăm ngoài ý muốn | Mã hóa giá trị trước khi API mã hóa | Quy định ranh giới nhận chuỗi chưa mã hóa |
| Không phân biệt vắng với rỗng | Kiểm tra truthy thay vì hiện diện | Dùng has và mô hình có dấu hiệu hiện diện |
| Số trang nhận 02 hoặc chuỗi rỗng ngoài ý định | Lấy string rồi ép kiểu mà thiếu schema | Kiểm tra dạng chuỗi và miền trước khi dùng |
| Nút Hủy vẫn để lại query đã đổi | Dùng chung url.searchParams | Dựng trên bản sao, chỉ chấp nhận ở một điểm rõ |
| So sánh chuỗi cũ/mới báo khác dù giá trị giống | Nhầm giá trị với biểu diễn serialize | Chọn so cặp hay so văn bản theo yêu cầu |
| Chuyển object làm mất khóa lặp | Dùng mô hình thuộc tính đơn trị | Giữ mảng cặp cho tầng truyền tải |
| Sort làm đổi thứ tự nhãn ngoài ý muốn | Không phân biệt tên khóa với giá trị và thứ tự nghiệp vụ | Chốt quy tắc trước, sort trên bản sao nếu cần |
| Sửa query nhưng giao diện vẫn báo kết quả cũ | Không vô hiệu hóa bản xem trước | Clear candidate theo mọi đầu vào liên quan |
| Query đọc được nhưng bộ lọc hoạt động sai | Đồng nhất parse với dữ liệu hợp lệ | Tách parseQuery, readFilter và builder |

Nếu không hiểu đầu ra, in danh sách cặp bằng `JSON.stringify([...params])` trước. Sau đó mới xem mô hình nghiệp vụ. Cách tách này giúp tìm đúng chỗ mất dữ liệu: nó mất khi parse, khi gom khóa, khi validate, khi dựng ứng viên hay chỉ khi hiển thị?

## Bài thực hành

Làm từng bài độc lập trên dữ liệu hư cấu. Bài 1–4 chỉ dùng các hàm/cặp nhỏ; bài 5 dùng một bản sao mới của trang lab. Ghi đầu vào và kết quả dự kiến trước khi mở đáp án.

### Bài 1: Sổ đối chiếu biểu diễn

Với ba nguồn `q=C%2B%2B`, `q=C++`, `q=C%20%20`, lập bảng có ba cột: văn bản nguồn, mảng cặp sau parse và chuỗi serialize lại. Chỉ rõ hai nguồn nào có cùng giá trị và nguồn nào giữ hai dấu cộng thật; dùng JSON.stringify để số khoảng trắng nhìn thấy được.

### Bài 2: Giữ đúng số lần xuất hiện

Cho nguồn `tag=forms&tag=dom&tag=forms&page=2`. Viết hàm thống kê số cặp của từng tag, trả về danh sách theo lần xuất hiện đầu tiên và không sửa nguồn. Đầu ra phải phân biệt thống kê ba cặp tag với mô hình hiệu lực của `readFilter`; thêm ca không có tag để xác nhận danh sách rỗng.

### Bài 3: Cập nhật một khóa độc lập

Viết `withPage(source, page)` nhận URLSearchParams hợp lệ của lab và page dạng chuỗi, trả một đối tượng mới. Nó giữ q, các tag lặp và cặp ngoài schema; chỉ thay page theo tác động của set. Với nguồn `q=DOM&tag=forms&page=2&tag=dom&note=`, thử page `4`, `99`, `""` và `"02"`; ghi cặp đầu ra hoặc lỗi, đồng thời kiểm tra nguồn không đổi ở cả nhánh thành công lẫn thất bại.

### Bài 4: Chọn schema đầu ra nghiêm ngặt

Cho nguồn `note=sang&tag=dom&page=3&view=compact` và cấu hình q có mặt bằng `C++`, page `4`, tags forms/events. Thiết kế hàm mới tên `buildFilterOnly` chỉ xuất q/page/tag theo thứ tự q, page, events, forms. So sánh nó với `buildCandidate` đang có: hai mô hình bộ lọc phải bằng nhau nhưng chỉ builder cũ giữ note/view. Không âm thầm thay đổi chính sách của hàm cũ.

### Bài 5: Chỉ chấp nhận bản xem trước còn hiện hành

Trên bản sao mới của HTML lab, thêm nút “Chấp nhận ứng viên làm nguồn mới”, ban đầu disabled. Chỉ bật sau lần tạo ứng viên hợp lệ. Mọi sửa builder, sửa raw, nạp mẫu hoặc đọc nguồn khác phải thu hồi ứng viên. Khi chấp nhận, tạo nguồn độc lập, tăng revision, cập nhật raw/cặp/mô hình/điều khiển nhất quán và tắt lại nút. Kiểm tra cả thay đổi giá trị bằng mã mà không phát input: handler chấp nhận phải tự đối chiếu snapshot, không chỉ tin trạng thái disabled.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

| Nguồn | Mảng cặp | Serialize lại |
| --- | --- | --- |
| q=C%2B%2B | [["q","C++"]] | q=C%2B%2B |
| q=C++ | [["q","C  "]] | q=C++ |
| q=C%20%20 | [["q","C  "]] | q=C++ |

Hai nguồn cuối cùng cho C và **hai khoảng trắng**; API không lưu cách viết nguồn %20 hay + để khôi phục nguyên văn. Nguồn đầu giữ hai dấu cộng thật. Đây là phép đối chiếu giá trị/cặp, không phải phép so sánh văn bản nguồn từng byte.

### Đáp án Bài 2

Đặt hàm sau cùng script lab hoặc trong một script thử riêng có URLSearchParams:

```js
function countTags(params) {
  const counts = new Map();
  for (const value of params.getAll("tag")) {
    counts.set(value, (counts.get(value) ?? 0) + 1);
  }
  return [...counts];
}
const tagSource = new URLSearchParams("tag=forms&tag=dom&tag=forms&page=2");
const tagBefore = tagSource.toString();
console.log(countTags(tagSource)); // [["forms", 2], ["dom", 1]]
console.log(tagSource.toString() === tagBefore); // true
console.log(countTags(new URLSearchParams("page=1"))); // []
```

Map giữ thứ tự lần đầu gặp; hàm chỉ đọc nên không làm mất cặp thứ ba trong nguồn. Trong cùng lab, `readFilter(tagSource).tags` là `["forms", "dom"]`: mô hình chọn nhãn không phải bảng tần số.

### Đáp án Bài 3

Hàm dùng lại checkPairs và readFilter của lab; không nhận object tùy ý hoặc chuỗi URL đầy đủ:

```js
function withPage(source, page) {
  if (typeof page !== "string" || !/^[1-9][0-9]?$/.test(page)) {
    throw new Error("page phải là chuỗi từ 1 đến 99, không có số 0 đứng đầu.");
  }
  checkPairs(source);
  readFilter(source);
  const next = new URLSearchParams(source);
  next.set("page", page);
  checkPairs(next);
  readFilter(next);
  return next;
}
```

Với page 4, cặp đầu ra là `[["q","DOM"],["tag","forms"],["page","4"],["tag","dom"],["note",""]]`; page 99 chỉ đổi cặp thứ ba. Chuỗi rỗng và 02 bị từ chối trước khi clone được sửa. Chụp source.toString trước mỗi lời gọi và đối chiếu sau cả try/catch: nguồn vẫn là q=DOM&tag=forms&page=2&tag=dom&note=. Clone được trả về khác danh tính source; sửa clone sau đó cũng không đổi nguồn.

### Đáp án Bài 4

Dùng builder hiện có trên một danh sách mới rỗng, thay vì tự viết lại logic schema:

```js
function buildFilterOnly(values) {
  return buildCandidate(new URLSearchParams(), values);
}
const filterValues = {
  includeQ: true,
  q: "C++",
  page: "4",
  tags: ["forms", "events"]
};
const extraSource = new URLSearchParams("note=sang&tag=dom&page=3&view=compact");
const retained = buildCandidate(extraSource, filterValues);
const filterOnly = buildFilterOnly(filterValues);
console.log(filterOnly.toString()); // q=C%2B%2B&page=4&tag=events&tag=forms
console.log(retained.has("note"), filterOnly.has("note")); // true false
console.log(JSON.stringify(readFilter(retained)) ===
  JSON.stringify(readFilter(filterOnly))); // true
```

TAGS trong lab quyết định thứ tự events trước forms, không phải thứ tự mảng người gọi. Hành động mới có chủ ý bỏ note/view nên cần nhãn giao diện rõ nghĩa. Hai kết quả giống mô hình bộ lọc không có nghĩa chúng giữ cùng thông tin truyền tải.

### Đáp án Bài 5

Một cách mở rộng đầy đủ là giữ **chuỗi snapshot + revision nguồn + dấu cấu hình**, không giữ candidate mutable. Áp đúng các thay đổi sau vào bản sao HTML gốc; đặt các khai báo mới trước lượt inspectSource khởi tạo để clearCandidate không chạy khi pendingCandidate còn chưa được khởi tạo.

**Bước a.** Thêm ngay sau nút build trong fieldset builder:

```html
<button id="accept" type="button" disabled>Chấp nhận ứng viên làm nguồn mới</button>
```

**Bước b.** Sau hai khai báo source và revision, thêm các khai báo/hàm dưới đây. Không thêm accept vào object ui vì mã dùng hẳn biến acceptButton:

```js
const acceptButton = document.getElementById("accept");
let pendingCandidate = null;

function currentBuilderStamp() {
  return JSON.stringify([
    ui["include-q"].checked,
    ui.keyword.value,
    ui.page.value,
    TAGS.filter(tag => ui["tag-" + tag].checked)
  ]);
}

function acceptCandidate() {
  const pending = pendingCandidate;
  if (source === null || pending === null ||
      pending.sourceRevision !== revision ||
      pending.sourceQuery !== source.toString() ||
      pending.raw !== ui.raw.value ||
      pending.builderStamp !== currentBuilderStamp()) {
    clearCandidate();
    ui.notice.textContent = "Ứng viên không còn hiện hành. Cần tạo lại.";
    return;
  }
  try {
    const next = new URLSearchParams(pending.query);
    checkPairs(next);
    const model = readFilter(next);
    source = new URLSearchParams(next);
    revision += 1;
    ui.raw.value = source.toString();
    drawPairs(ui["source-pairs"], source);
    ui["source-state"].textContent = "Nguồn đã chấp nhận, lần " + revision + ".";
    ui["source-model"].textContent = JSON.stringify(model, null, 2);
    ui["source-query"].textContent = source.toString();
    ui["include-q"].checked = model.hasQ;
    ui.keyword.value = model.q;
    ui.page.value = model.page;
    for (const tag of TAGS) ui["tag-" + tag].checked = model.tags.includes(tag);
    ui.builder.disabled = false;
    clearCandidate();
    ui.notice.textContent = "Đã nhận ứng viên làm nguồn mới, không điều hướng.";
  } catch (error) {
    clearCandidate();
    ui.notice.textContent = error instanceof Error
      ? error.message
      : "Không chấp nhận được ứng viên.";
  }
}
```

**Bước c.** Thêm hai dòng đầu sau vào đầu hàm clearCandidate hiện có, trước mọi cập nhật DOM của hàm ấy:

```js
pendingCandidate = null;
acceptButton.disabled = true;
```

**Bước d.** Trong previewCandidate, sau khi mọi kiểm tra và phần hiển thị roundtrip thành công, ngay trước câu notice báo đã tạo ứng viên, thêm:

```js
pendingCandidate = Object.freeze({
  query: serialized,
  sourceRevision: revision,
  sourceQuery: before,
  raw: ui.raw.value,
  builderStamp: currentBuilderStamp()
});
acceptButton.disabled = false;
```

**Bước e.** Trong nhánh else kiểm tra API của script gốc, cùng nơi đăng ký listener cho build và trước inspectSource khởi tạo, thêm:

```js
acceptButton.addEventListener("click", acceptCandidate);
```

Nút vẫn tắt nếu thiếu API vì markup ban đầu disabled và builder bị tắt. clearCandidate vốn đã được gọi từ đường đổi builder, clearSource, inspectSource và bắt đầu preview nên một điểm thu hồi đủ bao các đường bình thường. Handler còn đối chiếu raw/config/revision để từ chối một thay đổi bằng mã chưa phát event. Khi chấp nhận, raw được đồng bộ với nguồn mới để không hiện văn bản cũ cạnh một nguồn mới.

Các ca nghiệm thu mở rộng:

| Ca độc lập | Kết quả cần đạt |
| --- | --- |
| Tạo hợp lệ rồi nhận ngay | Nguồn là ứng viên, revision tăng một, nút lại tắt |
| Tạo rồi sửa builder bằng input | Ứng viên bị thu hồi, không nhận lại được |
| Tạo rồi đọc nguồn khác, kể cả cùng chuỗi | Revision/đường clear thu hồi ứng viên |
| Tạo rồi sửa raw bằng mã, không phát event | Handler nhận từ chối; nguồn cũ không bị ghi đè |
| Tạo rồi sửa q bằng mã, không phát event | Dấu cấu hình khác; handler từ chối |
| Nhận rồi sửa clone trả ra từ phép thử riêng | Nguồn không đổi vì không dùng chung đối tượng |

Bản mở rộng chỉ xác nhận hợp đồng dữ liệu/DOM của bài. Bàn phím, cách công bố disabled và cách status được nghe vẫn phải thử trên trình duyệt/AT thật; kiểm tra handler bằng fixture không thay thế các lượt ấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao q vắng và q có mặt nhưng rỗng có thể cần hai trạng thái mô hình khác nhau?
2. Khi nào constructor URLSearchParams là sai bề mặt đầu vào dù bạn đang cầm một chuỗi?
3. Vì sao serialize–parse giữ được giá trị hợp lệ nhưng không hứa giữ nguyên escape hoặc dấu bằng của nguồn?
4. set và append khác nhau thế nào khi khóa đã xuất hiện nhiều lần?
5. Vì sao clone danh sách trước khi sửa vẫn cần một cổng schema riêng?
6. Một lượt Node URL API và fixture DOM PASS có đủ kết luận nút/fieldset/status đã hoạt động đúng với bàn phím và trình đọc màn hình không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Có thể khác ý định:** vắng có thể nghĩa dùng mặc định hoặc bỏ điều kiện, còn rỗng có thể là giá trị người dùng chủ động gửi. hasQ giữ sự hiện diện, không suy từ truthiness.
2. **Khi hợp đồng là URL đầy đủ:** cần tách bằng URL trước. Constructor query không tự xử lý origin/path/fragment thành các phần URL như bạn mong đợi.
3. **Hai tầng khác nhau:** cặp là dữ liệu đã được đọc, văn bản nguồn là một cách trình bày. Chọn so cặp cho hợp đồng dữ liệu; giữ riêng raw nếu yêu cầu kiểm toán văn bản.
4. **Khác phép sửa:** append thêm một cặp; set chốt một giá trị cho tên ấy. Dùng nhầm sẽ thay nhiều lựa chọn bằng một lựa chọn.
5. **Clone chỉ giải quyết sở hữu:** nó không quyết định q có được lặp, page nào hợp lệ hoặc tag nằm trong miền nào. Schema phải kiểm tra trước công bố kết quả.
6. **Không:** các lượt ấy kiểm tra triển khai URL trong runtime và hành vi mà fixture mô tả. Cần ghi NOT_TESTED cho native keyboard/AT nếu chưa quan sát trực tiếp, không suy diễn từ số assertion.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi hàm công bố đầu vào là query, URL đầy đủ hay giá trị chưa mã hóa.
- [ ] Dữ liệu tiếng Việt và dấu cộng thật được kiểm tra bằng vòng ghi–serialize–đọc lại.
- [ ] Có ca q vắng, q rỗng và q chỉ chứa khoảng trắng, không dùng truthiness để gộp.
- [ ] Đếm số lần q/page trước khi chấp nhận schema đơn trị.
- [ ] Khóa tag lặp có chính sách riêng cho tầng cặp và mô hình hiệu lực.
- [ ] Quyết định giữ/bỏ cặp ngoài schema được thể hiện trong tên hành động.
- [ ] Builder không sửa đối tượng nguồn và có kiểm tra cả nhánh ném lỗi.
- [ ] Thứ tự cặp đầu ra, tác động set và thứ tự TAGS được đối chiếu rõ.
- [ ] Sửa raw/config hoặc đọc nguồn khác thu hồi mọi ứng viên đã cũ.
- [ ] Giới hạn code point/cặp đã giải mã không bị gọi nhầm thành giới hạn URL nền tảng.
- [ ] Đầu ra hiển thị qua DOM text; không có network, storage hoặc điều hướng ngoài ý định.
- [ ] Báo riêng kết quả runtime/fixture, browser, keyboard và AT, kèm môi trường của lượt thực sự đã chạy.

## 11. Điều cần giữ lại

Một quy trình dễ kiểm soát là: **nhận đúng bề mặt → giữ danh sách cặp → áp schema của ứng dụng → sửa bản sao → serialize một lần → đọc lại để đối chiếu → hiển thị dưới dạng văn bản**.

URLSearchParams giúp tránh tự quản lý dấu phân cách và biểu diễn giá trị, nhưng không chọn thay bạn ý nghĩa của khóa lặp, số trang, mặc định hoặc quyền sở hữu. Một builder tốt không chỉ cho ra chuỗi đẹp: người đọc mã phải biết chính xác nó giữ gì, bỏ gì và có làm đổi đối tượng của bên gọi hay không.

## Tài liệu tham khảo

- [WHATWG URL: URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams), [parser](https://url.spec.whatwg.org/#urlencoded-parsing) và [serializer](https://url.spec.whatwg.org/#urlencoded-serializing): định nghĩa chuẩn của mô hình và chuyển đổi.
- [MDN: URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): bảng API, iterator và các lưu ý dùng trong JavaScript.
- [MDN: constructor](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/URLSearchParams): phân biệt đầu vào query với URL đầy đủ và đầu vào có cấu trúc.
- [MDN: append](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/append), [set](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/set), [delete](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/delete) và [has](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/has): đối chiếu phép ghi và khả năng của overload đang dùng.
- [MDN: sort](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/sort): thứ tự tên khóa, tính ổn định và tác động trực tiếp lên đối tượng.
- [MDN: toString](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams/toString): định dạng chuỗi đầu ra, dấu cộng và dấu hỏi đầu query.
