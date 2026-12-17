# Nhân bản Request hoặc Response bằng clone khi cần tiêu thụ nhiều lần

> **Trọng tâm bài học:** Quyết định khi nào cần hai người tiêu thụ body, tạo nhánh trước khi đọc và giao mỗi nhánh cho một chủ sở hữu. **Nguyên tắc cốt lõi:** Clone không tua lại body, không gửi thêm yêu cầu và không thay thế thiết kế đọc một lần rồi chia sẻ dữ liệu đã kiểm tra.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt hai biến cùng trỏ một đối tượng với hai đối tượng có nhánh body riêng.
- Đặt `clone()` trước thao tác tiêu thụ body và xử lý đúng lỗi đồng bộ của nó.
- Nhận ra `bodyUsed === false` chưa đủ nếu stream đang bị khóa.
- Chọn giữa hai người đọc body và một lần đọc rồi chia sẻ dữ liệu đã kiểm tra.
- Giải thích vì sao hai nhánh không đồng nghĩa hai tải mạng độc lập hoặc hai vùng đệm có hạn mức tự động.
- Thực hiện một ca kiểm chứng ngoại tuyến và nói rõ phần chưa thử trong trình duyệt thật.

Một trang danh mục có hai nhu cầu: dựng danh sách từ JSON và đối chiếu phần văn bản đã nhận trong một phòng thực hành. Nếu cả hai hàm cùng nhận một `Response` rồi tự gọi phương thức đọc body, việc truyền thêm tham số không tạo thêm một lượt đọc. Cần quyết định ai sở hữu body **trước khi một bên bắt đầu đọc**.

Bài này đi từ quyết định đó tới `Request.clone()` và `Response.clone()`. Mọi ví dụ thực thi đều tạo dữ liệu nhỏ ngay trong bộ nhớ; không có yêu cầu mạng, tài khoản, cookie, bộ nhớ bền vững hay đích do người dùng nhập. `Request` có phương thức POST trong ví dụ chỉ là đối tượng mô tả để đọc thử, không được gửi đi.

## 1. Xác định nhu cầu trước khi chọn clone

Bạn cần biết `async`/`await`, Promise fulfilled/rejected, `Response.json()`, `Response.text()`, cách dựng `Request` và cập nhật DOM bằng `textContent`. Phần stream chỉ dùng để giải thích quyền đọc; không yêu cầu tự xây HTTP server hay Service Worker.

### Ba yêu cầu tưởng giống nhau

| Nhu cầu | Lựa chọn nên xem xét trước | Lý do trong tình huống này |
| --- | --- | --- |
| Hai vùng giao diện cùng dùng danh sách đã kiểm tra | Đọc JSON một lần, chia sẻ giá trị | Hai bên không thực sự cần hai body |
| Một bên cần JSON, bên còn lại cần văn bản của cùng body nhỏ, đã biết giới hạn | Clone trước đọc, mỗi nhánh có chủ sở hữu | Hai phép tiêu thụ khác nhau trên cùng dữ liệu |
| Cần thực hiện một thao tác nghiệp vụ lần nữa | Xem lại hợp đồng thao tác | Clone đối tượng không cho phép tự gửi lại hoặc bảo đảm hiệu ứng an toàn |
| Chỉ cần status và một header được phép đọc | Đọc metadata, không clone body | Metadata không bắt buộc tiêu thụ body |
| Chưa biết kích thước hoặc tốc độ hai bên rất khác nhau | Thiết kế lại đường xử lý | Không mặc định nhân nhánh rồi bỏ một nhánh chờ vô thời hạn |

Với danh mục phục vụ hai vùng giao diện, lựa chọn đầu tiên thường đơn giản hơn. Clone có ích khi nhu cầu thật sự là **hai đường tiêu thụ body**, không phải chỉ vì có hai hàm.

## 2. Biến, đối tượng và quyền đọc body

### 2.1. Phép gán chỉ tạo thêm một tên

Đoạn dưới là một hàm độc lập, không gọi mạng. Khi gọi, hàm trả tên lỗi của lần đọc thứ hai.

```javascript
async function aliasDoesNotCopy() {
  const response = new Response('{"items":["DOM"]}', {
    headers: { "Content-Type": "application/json" }
  });
  const sameResponse = response;
  const first = await response.json();
  try {
    await sameResponse.text();
    return { sameObject: sameResponse === response, unexpected: true };
  } catch (error) {
    return {
      sameObject: sameResponse === response,
      firstItem: first.items[0],
      secondReadError: error.name
    };
  }
}
```

Kết quả cần đối chiếu: `sameObject` là `true`, `firstItem` là `"DOM"`, `secondReadError` là `"TypeError"`. Không dựa vào nguyên văn thông báo lỗi vì cách diễn đạt khác nhau giữa các môi trường.

Spread như `{ ...response }` cũng không phải cách tạo một `Response` có body mới. Việc sao chép các thuộc tính liệt kê được của object không thực hiện thuật toán của một lớp Web API. Không dùng một plain object giả làm `Response`, cũng không lấy một kỹ thuật sao chép object chung làm lời hứa rằng Request/Response có thể được sao chép giữ nguyên ngữ nghĩa.

### 2.2. Clone tạo đối tượng khác và đường đọc khác

Trong hàm sau, cả hai lời gọi đọc được khởi động trước khi chờ kết quả. Mảng kết quả vẫn theo thứ tự đầu vào, không theo thứ tự hoàn tất.

```javascript
async function readSmallBodyTwoWays() {
  const original = new Response('{"items":["DOM"]}', {
    status: 200,
    headers: { "Content-Type": "application/json" }
  });
  const forText = original.clone();
  const outcomes = await Promise.allSettled([
    original.json(),
    forText.text()
  ]);
  return {
    differentObjects: original !== forText,
    originalUsed: original.bodyUsed,
    copyUsed: forText.bodyUsed,
    outcomes
  };
}
```

Hai phần tử `outcomes` ở đây fulfilled: phần đầu là giá trị JavaScript, phần sau là chuỗi. `clone()` không gọi `.json()` giúp bạn và không kiểm tra schema. Hai người đọc vẫn có thể cần hai kết luận khác nhau về cùng một dãy byte.

Thuật toán clone body của Fetch dựa trên chia nhánh stream: một nhánh gắn lại với đối tượng gốc, một nhánh đi vào bản sao. Vì vậy đừng giữ tham chiếu tới stream cũ rồi giả định nó vẫn là body hiện tại sau clone. [WHATWG Fetch: Bodies và clone](https://fetch.spec.whatwg.org/#concept-body-clone).

Trong thiết kế của bài, mỗi đối tượng sau clone được giao cho một hàm ngay, không để các hàm con tùy ý tạo thêm nhánh. Đó là quy ước sở hữu của ứng dụng, không phải tính năng tự giới hạn của `clone()`.

### 2.3. Metadata không phải thêm body

Với `Response` tự dựng trong bài, sửa header được phép ở bản sao không sửa header của bản gốc:

```javascript
async function inspectMetadataCopy() {
  const original = new Response("lesson", {
    headers: { "X-Lesson": "original" }
  });
  const copy = original.clone();
  copy.headers.set("X-Lesson", "copy-only");
  const values = await Promise.all([original.text(), copy.text()]);
  return {
    originalHeader: original.headers.get("X-Lesson"),
    copyHeader: copy.headers.get("X-Lesson"),
    sameText: values[0] === values[1]
  };
}
```

Kết quả header lần lượt là `original` và `copy-only`, còn `sameText` là `true`. Không khái quát việc sửa được header của một đối tượng tự dựng thành quyền sửa mọi phản hồi. Guard của header vẫn được giữ khi clone; bản sao không nới những giới hạn quan sát hoặc chỉnh sửa mà đối tượng vốn có. [WHATWG Fetch: Response.clone](https://fetch.spec.whatwg.org/#dom-response-clone).

Không dùng `new Response(...)` như một cách “khôi phục toàn bộ phản hồi” sau khi đọc: bạn đang tạo phản hồi mới với dữ kiện mình cung cấp, không bảo toàn tự động URL thực, lịch sử redirect hay mọi thuộc tính và giới hạn của phản hồi trước đó.

## 3. Thời điểm clone quan trọng hơn số biến

### 3.1. Phân biệt chưa đọc, đang khóa và đã bị tác động

Body có thể có stream hoặc là `null`. Với body có stream, hai khái niệm cần tách là:

- **Locked:** đang có reader sở hữu quyền đọc stream.
- **Disturbed:** stream đã bị tác động theo trạng thái của Streams, chẳng hạn một lần đọc hoặc hủy đã bắt đầu; không có nghĩa phải đọc hết dữ liệu rồi mới tính.

`bodyUsed` phản ánh disturbed, không phải chỉ báo chung cho mọi điều kiện có thể khiến clone thất bại. `clone()` không dùng được khi body có stream bị locked hoặc disturbed. Nó ném `TypeError` đồng bộ trong trường hợp đó. [WHATWG Fetch: Body mixin và điều kiện unusable](https://fetch.spec.whatwg.org/#body-unusable).

Đây là bảng suy luận cho các trường hợp kiểm soát trong bài, không phải cơ chế khóa phân tán giữa nhiều đoạn mã:

| Trạng thái đã biết | `bodyUsed` | `body.locked` | Có thể dựa vào clone lúc này? |
| --- | --- | --- | --- |
| Response mới với chuỗi body | false | false | Có, nếu không ai khác thay trạng thái trước lời gọi |
| Chỉ lấy reader, chưa đọc | false | true | Không, đang khóa |
| Nhả reader mà chưa đọc/hủy | false | false | Có thể clone lại trong ca kiểm soát này |
| Đã đọc body đến hết bằng text | true | Không cần suy đoán | Không |
| Đã gọi đọc một phần rồi nhả reader | true | false sau nhả | Không; nhả khóa không tua ngược |
| Body `null` | false | Không có stream | Trường hợp không body; xem riêng bên dưới |

Đừng viết `if (!r.bodyUsed) r.clone()` rồi coi nhánh đó là bảo đảm vĩnh viễn. Cấu trúc đúng hơn là biết ai được quyền dùng body, tạo bản sao ngay tại điểm giao quyền và vẫn có đường xử lý ngoại lệ.

### 3.2. Clone ném lỗi đồng bộ, đọc body trả Promise

Đoạn này có hai ranh giới khác nhau:

```javascript
async function showCloneBoundary() {
  const response = new Response("x");
  await response.text();
  try {
    response.clone();
    return "Không mong đợi: clone thành công";
  } catch (error) {
    return "clone đồng bộ: " + error.name;
  }
}
```

Không viết `response.clone().catch(...)`: nếu chính `clone()` ném lỗi, chưa có giá trị nào để truy cập `.catch`. Khi gọi phương thức đọc, tiếp tục dùng `await` và `try/catch` hoặc các Promise combinator phù hợp. Hai lớp lỗi này có thể cùng được bắt bởi một `try` có `await`, nhưng khi báo cáo cần ghi rõ lớp đang kiểm tra.

### 3.3. Không đọc rồi mới quyết định cần bản sao

Một công cụ hỗ trợ đôi khi muốn ghi văn bản chẩn đoán sau khi parse lỗi. Nếu đến `catch` mới gọi `response.clone()`, thời điểm đó đã quá muộn. Với body nhỏ, đã xác định trước nhu cầu hai đường đọc, tạo nhánh trước. Với nhu cầu chỉ là parse JSON kèm giữ chuỗi, một lần đọc text rồi `JSON.parse` có thể dễ kiểm soát hơn.

Cách thứ hai đưa bước parse vào mã ứng dụng; nó không tự xác nhận kiểu nội dung hoặc schema. Vẫn phải chờ đọc xong và xử lý lỗi parse; việc giữ chuỗi cũng tốn bộ nhớ. Trong sản phẩm, không mặc định lưu body vào nhật ký; chỉ giữ dữ kiện tối thiểu đã được phép dùng. Phòng thực hành ở đây chỉ dùng chuỗi mẫu công khai rất nhỏ.

## 4. Request.clone không gửi thêm một yêu cầu

`Request` cũng có các phương thức đọc body. Ví dụ này mô tả một bản nháp danh mục, đọc nó hai cách rồi kết thúc. URL hư cấu chỉ để constructor có URL hợp lệ; không mở hoặc gửi tới địa chỉ đó.

```javascript
async function inspectDraftWithoutSending() {
  const original = new Request("https://catalog.example.test/offline/draft", {
    method: "POST",
    credentials: "omit",
    headers: { "Content-Type": "application/json" },
    body: '{"title":"DOM căn bản","minutes":45}'
  });
  const forText = original.clone();
  const results = await Promise.allSettled([
    original.json(),
    forText.text()
  ]);
  return {
    differentObjects: original !== forText,
    method: forText.method,
    credentials: forText.credentials,
    results
  };
}
```

Không có thao tác gửi trong hàm. `method: "POST"` là metadata của đối tượng, không phải một lần POST đã xảy ra. Bài không tạo hướng dẫn tự lặp thao tác ghi dựa trên bản sao. Khi thiết kế một hệ thống thật, việc lặp thao tác còn cần chính sách nghiệp vụ và sự cho phép riêng.

Bản sao `Request` có signal phụ thuộc signal gốc chứ không phải một vòng đời hủy tùy ý tách rời. Đừng dùng so sánh định danh signal để suy ra hủy độc lập. `clone()` cũng không nhận đối tượng tùy chọn sửa method/header. [WHATWG Fetch: Request.clone](https://fetch.spec.whatwg.org/#dom-request-clone).

Constructor `new Request(existingRequest, init)` phục vụ tạo Request từ đầu vào và tùy chọn; không nên dùng thay thế máy móc cho clone khi cần giữ hai body cùng đọc được. Khi constructor lấy body từ Request đầu vào, quyền dùng body đầu vào có thể bị tiêu thụ trong quá trình tạo. Trong bài này, mọi chỗ cần hai người đọc đều dùng `clone()` tường minh; mọi chỗ cần một bản nháp mới đều tạo từ dữ liệu mẫu ban đầu. [WHATWG Fetch: Request constructor](https://fetch.spec.whatwg.org/#dom-request).

Một bản sao body không làm `AbortController` mới xuất hiện, không hủy hiệu ứng phía dịch vụ và không mở rộng quyền truy cập tài nguyên. Những vấn đề này thuộc các hợp đồng khác, không được giải quyết chỉ bằng việc tạo thêm đối tượng.

## 5. Hai nhánh không phải bộ nhớ miễn phí

### 5.1. Suy nghĩ theo tốc độ người đọc

`tee` cho hai nhánh nhận dữ liệu của nguồn. Khi một nhánh đọc nhanh hơn, dữ liệu chưa đọc ở nhánh chậm có thể được xếp hàng nội bộ; việc có nhánh chậm không mặc nhiên giữ nguồn ở đúng nhịp của nhánh chậm nhất. Vì thế chỉ đọc một nhánh rồi bỏ bản sao chờ có thể giữ phần dữ liệu cho nhánh chưa đọc. [MDN: Response.clone và backpressure](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone).

Hệ quả thiết kế của bài:

1. Chỉ clone khi có người đọc thứ hai đã xác định.
2. Tạo số nhánh tối thiểu, bắt đầu các việc cần thiết gần nhau.
3. Không suy ra một trần bộ nhớ cụ thể từ `Promise.all` hoặc `Promise.allSettled`.
4. Với dữ liệu nhỏ đã biết như fixture dưới 512 byte, giải thích rõ đó là giới hạn nguồn đầu vào của phòng thực hành.
5. Với đầu vào chưa biết hoặc có khả năng lớn, ưu tiên một đường đọc có giới hạn và chia sẻ dữ liệu phù hợp; không mang nguyên mô hình của phòng thực hành vào sản phẩm.

Dùng `Promise.allSettled` ở đây là để thu đủ kết quả của cả hai phép đọc, kể cả khi một phép parse thất bại. Nó không phải công cụ đo bộ nhớ, giới hạn byte hoặc điều chỉnh tốc độ nguồn.

### 5.2. Hủy một nhánh không đồng nghĩa hủy cả nguồn

Sau khi chia nhánh, vòng đời hủy có liên hệ giữa hai nhánh. Không giả định Promise hủy của một nhánh sẽ hoàn tất ngay trong khi nhánh còn lại vẫn chưa tiến triển. Cần quản lý cả những nhánh mình tạo và quan sát các Promise của chúng. [MDN: ReadableStream.tee](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStream/tee).

Bài không dùng một thí nghiệm tạo nhiều dữ liệu để đo hàng đợi. Cũng không có vòng lặp clone không giới hạn. Mọi ca có body trong demo đều có nguồn byte hữu hạn, nhỏ và được tạo ngay trong bộ nhớ; các ca đã clone đều cho cả hai nhánh hoàn tất trước khi trả kết quả.

### 5.3. Khi một lần parse là đủ

Với hai vùng UI cùng dùng danh mục, hãy xác nhận dữ liệu một lần rồi truyền giá trị. Nếu các bên không được phép sửa dữ liệu của nhau, chọn snapshot hoặc quy ước bất biến rõ ràng. `Object.freeze` nông không tự khóa toàn bộ cây; demo khóa từng item, mảng items và object chứa chúng vì schema của bài chỉ có ba tầng đó.

Đó là thiết kế dữ liệu của ứng dụng. Nó không thay đổi quy tắc body, mà loại bỏ nhu cầu cho hai hàm cùng sở hữu body.

### 5.4. Sơ đồ giao quyền đọc

Sơ đồ áp dụng cho dữ liệu nhỏ đã chốt phạm vi của bài. Kiểm tra trạng thái chỉ mô tả thời điểm đang xét; hợp đồng sở hữu mới ngăn đoạn mã khác đọc trước điểm giao quyền.

```mermaid
flowchart TD
    A["Xác định nhu cầu của các hàm"] --> B{"Chỉ cần metadata?"}
    B -->|Có| C["Đọc metadata, không chạm body"]
    B -->|Không| D{"Các hàm chỉ cần cùng dữ liệu đã kiểm tra?"}
    D -->|Có| E["Một hàm sở hữu và đọc body"]
    E --> F{"Parse và schema đạt?"}
    F -->|Có| G["Chia sẻ giá trị theo quy ước bất biến"]
    F -->|Không| H["Báo lỗi, không dựng danh mục mới"]
    D -->|Không| I{"Thực sự cần hai đường đọc và nguồn nhỏ đã chốt?"}
    I -->|Không| J["Làm rõ hợp đồng hoặc thiết kế lại"]
    I -->|Có| K{"Body có stream locked hoặc disturbed?"}
    K -->|Có| L["Không clone, không cố tua lại"]
    K -->|Không| M["Gọi clone trong ranh giới try/catch"]
    M --> N{"Tạo bản sao thành công?"}
    N -->|Không| H
    N -->|Có| O["Giao gốc và bản sao cho đúng hai người đọc"]
    O --> P["Chờ đủ hai kết quả, không bỏ nhánh"]
    P --> Q{"Nhánh dữ liệu dùng cho UI đã qua schema?"}
    Q -->|Có| R["Dựng UI từ giá trị hợp lệ"]
    Q -->|Không| H
```

Body null đi qua kiểm tra unusable nhưng vẫn không phải danh mục JSON. Nhánh parse/schema ở cuối phải xử lý riêng trường hợp ấy; sơ đồ không coi clone thành công là bằng chứng có dữ liệu.

## 6. Ví dụ hoàn chỉnh: bàn thử quyền đọc ngoại tuyến

### 6.1. Hợp đồng của phòng thực hành

**Kịch bản đầu-cuối cần đạt:** mở bản HTML gốc, chạy Response để nhận hai mục “DOM căn bản — 45 phút” và “Sự kiện — 35 phút”; chạy alias để thấy danh sách bị xóa và lỗi đọc thứ hai được thu nhận; chạy shared để khôi phục danh sách với tổng 80 phút và không clone. Cả ba lượt dùng fixture mới, không có dữ liệu của lượt trước được xem là kết quả mới.

Tạo một tệp `clone-lab.html`, chép toàn bộ khối dưới rồi mở bằng trình duyệt có `Request`, `Response`, `TextEncoder` và Promise. Trang không dùng thư viện, tài nguyên ngoài, lưu trữ hay kết nối. Đường dẫn `.test` trong `Request` là chuỗi để mô tả, không phải endpoint cần có.

Dữ liệu chuẩn gồm hai bài:

- `dom-101`, tiêu đề “DOM căn bản”, 45 phút.
- `events-101`, tiêu đề “Sự kiện”, 35 phút.

Nguồn được mã hóa kiểm tra trước khi dựng body; giới hạn 512 byte là chính sách của fixture. Đây không phải một bộ đọc streaming có khả năng chặn body mạng tùy ý ở ngưỡng 512 byte. Không đổi nguồn sang dữ liệu ngoài để thử bài này.

Tám ca độc lập: response hai đường đọc, request hai đường đọc, alias, clone muộn, khóa chưa đọc, parse lỗi, phân biệt null/rỗng và chia sẻ dữ liệu sau một lần đọc. Mỗi ca tạo đối tượng mới, không tái sử dụng body từ ca trước.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
  <title>Bàn thử clone ngoại tuyến</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 58rem;
           margin: 2rem auto; padding: 0 1rem; color: #17212d; }
    label { display: block; font-weight: 650; }
    select, button { font: inherit; margin: .4rem .4rem .4rem 0; padding: .5rem; }
    :focus-visible { outline: 3px solid #0753aa; outline-offset: 3px; }
    pre { padding: 1rem; background: #eef2f6; overflow-wrap: anywhere;
          white-space: pre-wrap; border: 1px solid #acb9c7; }
    .note { border-left: .3rem solid #326ba6; padding-left: .8rem; }
    [aria-busy="true"] { opacity: .8; }
  </style>
</head>
<body>
  <main id="lab" aria-busy="false">
    <h1>Bàn thử quyền đọc body</h1>
    <p class="note">Hoàn toàn ngoại tuyến. Không gửi Request và không đọc cookie.
      Các ca lỗi là kết quả dự kiến để đối chiếu, không phải lỗi mạng.</p>
    <label for="scenario">Tình huống cố định</label>
    <select id="scenario">
      <option value="response">Response: JSON và text ở hai nhánh</option>
      <option value="request">Request: chỉ dựng và đọc, không gửi</option>
      <option value="alias">Hai biến trỏ cùng đối tượng</option>
      <option value="late">Đọc xong rồi mới clone</option>
      <option value="locked">Khóa reader nhưng chưa đọc</option>
      <option value="parse">JSON sai: so hai kết quả</option>
      <option value="empty">Body null khác stream rỗng</option>
      <option value="shared">Đọc một lần rồi chia sẻ dữ liệu</option>
    </select>
    <button id="run" type="button">Chạy tình huống</button>
    <button id="check" type="button">Tự kiểm mã lõi</button>
    <p id="status" role="status">Sẵn sàng.</p>
    <h2>Danh mục được phép hiển thị</h2>
    <ul id="catalog"></ul>
    <h2>Bản ghi đối chiếu</h2>
    <pre id="report">Chưa chạy ca nào.</pre>
  </main>
  <script>
  "use strict";
  const MAX_BYTES = 512;
  const RAW = JSON.stringify({ items: [
    { id: "dom-101", title: "DOM căn bản", minutes: 45 },
    { id: "events-101", title: "Sự kiện", minutes: 35 }
  ] });
  const BAD = '{"items":[';
  const FIXED_URL = "https://catalog.example.test/offline/draft";
  const CASE_IDS = Object.freeze([
    "response", "request", "alias", "late", "locked", "parse", "empty", "shared"
  ]);
  const encoder = new TextEncoder();

  function checkedFixture(text) {
    if (typeof text !== "string" || encoder.encode(text).byteLength > MAX_BYTES) {
      throw new TypeError("Fixture ngoài giới hạn của bài");
    }
    return text;
  }

  function makeResponse(kind = "good") {
    if (kind !== "good" && kind !== "bad") {
      throw new TypeError("Fixture không có trong bài");
    }
    return new Response(checkedFixture(kind === "good" ? RAW : BAD), {
      status: 200,
      headers: { "Content-Type": "application/json", "X-Lesson": "clone-lab" }
    });
  }

  function makeRequest() {
    return new Request(FIXED_URL, {
      method: "POST",
      credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: checkedFixture(RAW)
    });
  }

  function snapshot(label, object) {
    return {
      label,
      hasBody: object.body !== null,
      bodyUsed: object.bodyUsed,
      locked: object.body === null ? null : object.body.locked
    };
  }

  function cloneErrorName(object) {
    try {
      object.clone();
      throw new Error("Không mong đợi: clone đã thành công");
    } catch (error) {
      if (error.name !== "TypeError") throw error;
      return error.name;
    }
  }

  function readFailureName(outcome) {
    return outcome.status === "rejected" ? outcome.reason.name : null;
  }

  function statusNames(outcomes) {
    return outcomes.map(item => item.status);
  }

  function validateCatalog(value) {
    const allowed = new Map([
      ["dom-101", ["DOM căn bản", 45]],
      ["events-101", ["Sự kiện", 35]]
    ]);
    if (value === null || typeof value !== "object" ||
        !Array.isArray(value.items) || value.items.length !== 2) {
      throw new TypeError("Danh mục không đúng hợp đồng fixture");
    }
    const seen = new Set();
    const items = value.items.map(item => {
      if (item === null || typeof item !== "object") {
        throw new TypeError("Mục không phải object");
      }
      const fixed = allowed.get(item.id);
      if (!fixed || seen.has(item.id) || item.title !== fixed[0] ||
          item.minutes !== fixed[1]) {
        throw new TypeError("Mục ngoài dữ kiện fixture");
      }
      seen.add(item.id);
      return Object.freeze({ id: item.id, title: item.title, minutes: item.minutes });
    });
    return Object.freeze({ items: Object.freeze(items) });
  }

  async function runCase(id) {
    if (!CASE_IDS.includes(id)) throw new TypeError("Ca không có trong bài");
    const result = { id, states: [], details: {}, items: [] };
    if (id === "response") {
      const source = makeResponse();
      const copy = source.clone();
      copy.headers.set("X-Lesson", "copy-only");
      result.states.push(snapshot("gốc trước đọc", source), snapshot("sao trước đọc", copy));
      const outcomes = await Promise.allSettled([source.json(), copy.text()]);
      if (outcomes.some(x => x.status !== "fulfilled")) {
        throw new Error("Hai đường đọc fixture tốt phải thành công");
      }
      const catalog = validateCatalog(outcomes[0].value);
      result.items = catalog.items;
      result.details = {
        differentObjects: source !== copy,
        readStatus: statusNames(outcomes),
        textMatches: outcomes[1].value === RAW,
        sourceHeader: source.headers.get("X-Lesson"),
        copyHeader: copy.headers.get("X-Lesson"),
        itemCount: catalog.items.length
      };
      result.states.push(snapshot("gốc sau đọc", source), snapshot("sao sau đọc", copy));
    } else if (id === "request") {
      const source = makeRequest();
      const copy = source.clone();
      result.states.push(snapshot("Request gốc trước đọc", source), snapshot("Request sao trước đọc", copy));
      const outcomes = await Promise.allSettled([source.json(), copy.text()]);
      if (outcomes.some(x => x.status !== "fulfilled")) {
        throw new Error("Hai đường đọc Request phải thành công");
      }
      const catalog = validateCatalog(outcomes[0].value);
      result.items = catalog.items;
      result.details = {
        differentObjects: source !== copy,
        method: copy.method,
        credentials: copy.credentials,
        readStatus: statusNames(outcomes),
        textMatches: outcomes[1].value === RAW,
        sent: false
      };
      result.states.push(snapshot("Request gốc sau đọc", source), snapshot("Request sao sau đọc", copy));
    } else if (id === "alias") {
      const source = makeResponse();
      const alias = source;
      const first = validateCatalog(await source.json());
      const second = await Promise.allSettled([alias.text()]);
      result.details = {
        sameObject: alias === source,
        firstCount: first.items.length,
        secondStatus: second[0].status,
        secondError: readFailureName(second[0])
      };
      result.states.push(snapshot("cùng đối tượng sau hai lần gọi", source));
    } else if (id === "late") {
      const source = makeResponse();
      await source.text();
      result.details = { cloneError: cloneErrorName(source), boundary: "clone đồng bộ" };
      result.states.push(snapshot("sau đọc text", source));
    } else if (id === "locked") {
      const source = makeResponse();
      const reader = source.body.getReader();
      try {
        result.states.push(snapshot("reader giữ khóa, chưa đọc", source));
        result.details.whileLocked = cloneErrorName(source);
      } finally {
        reader.releaseLock();
      }
      result.states.push(snapshot("đã nhả, vẫn chưa đọc", source));
      const copy = source.clone();
      const outcomes = await Promise.allSettled([source.text(), copy.text()]);
      result.details.afterRelease = statusNames(outcomes);
      result.details.bothMatch = outcomes.every(x => x.status === "fulfilled" && x.value === RAW);
    } else if (id === "parse") {
      const source = makeResponse("bad");
      const copy = source.clone();
      const outcomes = await Promise.allSettled([source.json(), copy.text()]);
      result.details = {
        readStatus: statusNames(outcomes),
        parseError: readFailureName(outcomes[0]),
        textMatches: outcomes[1].status === "fulfilled" && outcomes[1].value === BAD
      };
      result.states.push(snapshot("JSON sai đã đọc", source), snapshot("text đã đọc", copy));
    } else if (id === "empty") {
      const noBody = new Response(null, { status: 204 });
      const first = await noBody.text();
      const second = await noBody.text();
      const noBodyCopy = noBody.clone();
      const copied = await noBodyCopy.text();
      const emptyStream = new Response("");
      const emptyText = await emptyStream.text();
      result.states.push(snapshot("null sau đọc", noBody), snapshot("chuỗi rỗng sau đọc", emptyStream));
      result.details = {
        nullReads: [first, second, copied],
        nullCopyHasBody: noBodyCopy.body !== null,
        emptyText,
        emptyCloneError: cloneErrorName(emptyStream)
      };
    } else if (id === "shared") {
      const source = makeResponse();
      const data = validateCatalog(await source.json());
      const titles = data.items.map(item => item.title);
      const totalMinutes = data.items.reduce((sum, item) => sum + item.minutes, 0);
      result.items = data.items;
      result.details = {
        titles,
        totalMinutes,
        frozen: Object.isFrozen(data) && Object.isFrozen(data.items) &&
          data.items.every(item => Object.isFrozen(item)),
        bodyReads: 1,
        clones: 0
      };
      result.states.push(snapshot("nguồn đã giao dữ liệu", source));
    }
    return result;
  }

  async function runLessonChecks() {
    let count = 0;
    function check(condition, label) {
      count += 1;
      if (!condition) throw new Error("Không đạt: " + label);
    }
    const response = await runCase("response");
    check(response.details.differentObjects, "Response khác đối tượng");
    check(response.details.readStatus.every(x => x === "fulfilled"), "hai lượt đọc Response");
    check(response.details.textMatches && response.details.itemCount === 2, "đúng dữ liệu hai nhánh");
    check(response.details.sourceHeader === "clone-lab", "header gốc giữ nguyên");
    check(response.details.copyHeader === "copy-only", "header bản sao riêng");
    check(response.states.slice(0, 2).every(x => !x.bodyUsed), "clone chưa tiêu thụ body");
    check(response.states.slice(2).every(x => x.bodyUsed), "đọc hai nhánh xong");
    const request = await runCase("request");
    check(request.details.differentObjects, "Request khác đối tượng");
    check(request.details.method === "POST" && request.details.credentials === "omit", "metadata Request");
    check(request.details.readStatus.every(x => x === "fulfilled") && request.details.textMatches, "hai lượt đọc Request");
    check(request.details.sent === false, "không có thao tác gửi trong ca");
    const alias = await runCase("alias");
    check(alias.details.sameObject && alias.details.firstCount === 2, "alias giữ cùng đối tượng");
    check(alias.details.secondStatus === "rejected" && alias.details.secondError === "TypeError", "alias không tạo lượt đọc mới");
    const late = await runCase("late");
    check(late.details.cloneError === "TypeError" && late.states[0].bodyUsed, "clone muộn");
    const locked = await runCase("locked");
    check(!locked.states[0].bodyUsed && locked.states[0].locked, "chưa used nhưng đang khóa");
    check(locked.details.whileLocked === "TypeError", "clone lúc khóa bị từ chối");
    check(!locked.states[1].bodyUsed && !locked.states[1].locked, "nhả chưa đọc");
    check(locked.details.bothMatch, "clone được sau nhả chưa đọc");
    const parse = await runCase("parse");
    check(parse.details.readStatus[0] === "rejected" && parse.details.parseError === "SyntaxError", "lỗi parse");
    check(parse.details.readStatus[1] === "fulfilled" && parse.details.textMatches, "text vẫn đọc được");
    check(parse.states.every(x => x.bodyUsed), "parse lỗi vẫn tiêu thụ nhánh");
    const empty = await runCase("empty");
    check(empty.details.nullReads.every(x => x === ""), "null cho chuỗi rỗng mỗi lần");
    check(!empty.states[0].hasBody && !empty.states[0].bodyUsed, "null không có stream");
    check(!empty.details.nullCopyHasBody, "clone null vẫn null");
    check(empty.states[1].hasBody && empty.states[1].bodyUsed, "stream rỗng đã đọc");
    check(empty.details.emptyText === "" && empty.details.emptyCloneError === "TypeError", "rỗng không tua lại");
    const shared = await runCase("shared");
    check(shared.details.totalMinutes === 80 && shared.items.length === 2, "chia sẻ đúng dữ liệu");
    check(shared.details.frozen && shared.details.bodyReads === 1 && shared.details.clones === 0, "một chủ đọc và snapshot khóa");
    return { passed: count, evidence: "API body trong môi trường đang chạy; không phải test mạng" };
  }

  const lab = document.querySelector("#lab");
  const scenario = document.querySelector("#scenario");
  const runButton = document.querySelector("#run");
  const checkButton = document.querySelector("#check");
  const status = document.querySelector("#status");
  const report = document.querySelector("#report");
  const list = document.querySelector("#catalog");
  let running = false;

  function renderItems(items) {
    const nodes = items.map(item => {
      const node = document.createElement("li");
      node.textContent = item.title + " — " + item.minutes + " phút";
      return node;
    });
    list.replaceChildren(...nodes);
  }

  async function execute(task, label) {
    if (running) return;
    running = true;
    scenario.disabled = true;
    runButton.disabled = true;
    checkButton.disabled = true;
    lab.setAttribute("aria-busy", "true");
    status.textContent = "Đang chạy " + label + "…";
    report.textContent = "";
    list.replaceChildren();
    try {
      const value = await task();
      renderItems(value.items || []);
      report.textContent = JSON.stringify(value, null, 2);
      status.textContent = "Đã hoàn tất " + label + ". Đối chiếu bản ghi bên dưới.";
    } catch (error) {
      report.textContent = "Ca không hoàn tất: " + error.name;
      status.textContent = "Chưa đạt; không có danh mục mới được xác nhận.";
    } finally {
      running = false;
      scenario.disabled = false;
      runButton.disabled = false;
      checkButton.disabled = false;
      lab.setAttribute("aria-busy", "false");
    }
  }

  runButton.addEventListener("click", () => {
    const id = scenario.value;
    void execute(() => runCase(id), id);
  });
  checkButton.addEventListener("click", () => {
    void execute(runLessonChecks, "tự kiểm mã lõi");
  });
  </script>
</body>
</html>
```

### 6.2. Hành trình đối chiếu

1. Chọn ca Response rồi bấm chạy. Hai mục danh sách hiện ra, `differentObjects: true`, hai kết quả fulfilled và `textMatches: true`. Header gốc vẫn là `clone-lab`, header sao là `copy-only`.
2. Chọn ca alias. Danh sách cũ được xóa. Ca vẫn kết thúc bình thường vì việc lần đọc thứ hai rejected đã được thu nhận có chủ ý; bản ghi cho `sameObject: true`, `secondError: "TypeError"`.
3. Chọn ca khóa chưa đọc. Snapshot đầu cho `bodyUsed: false`, `locked: true`; clone bị từ chối. Sau nhả khóa chưa đọc, cả hai đường đọc hoàn tất.
4. Chọn ca JSON sai. Text được đọc đủ, còn parse thất bại với `SyntaxError`. Không xuất hiện danh mục hợp lệ chỉ vì nhánh text fulfilled.
5. Chọn ca chia sẻ dữ liệu. Danh sách trở lại, tổng là 80 phút, `bodyReads: 1` và `clones: 0` mô tả nhánh mã đang chạy.
6. Bấm Tự kiểm mã lõi. Mã gốc trả `passed: 28` nếu mọi điều kiện đúng. Đây là số lần gọi `check` trong hàm, không phải 28 trình duyệt, 28 lượt HTTP hay số liệu bộ nhớ.

Mỗi lượt được tuần tự hóa bằng `running` và khóa điều khiển. Không có chính sách “mới nhất thắng” hay hủy nhiều lượt cạnh tranh trong bài. Dữ liệu cũ được xóa trước khi bắt đầu lượt mới để trạng thái lỗi không đứng cạnh kết quả cũ chưa gắn nhãn.

### 6.3. Vì sao thiết kế theo cách này?

**Tám ca là tám quyền sở hữu mới.** Nếu giữ một Response dùng chung giữa các lần bấm, ca chạy sau có thể nhận body đã dùng của ca trước. Khi đó một lỗi thiết lập fixture sẽ bị nhầm thành bài học về clone.

**Lỗi dự kiến được ghi thành dữ kiện.** `cloneErrorName` chỉ chấp nhận `TypeError` ở những điểm bài cố tình làm sai. Nó không bắt mọi ngoại lệ rồi coi là kiểm thử thành công. Nếu clone bất ngờ thành công, helper ném `Error` và ca không được xem là đúng.

**Không giả lập `.clone()`.** Demo dùng constructor, clone và phương thức đọc của môi trường chạy trang. Dữ liệu là synthetic nhưng các lời gọi body là API thật của môi trường đó. Nếu chạy script trong Node với DOM giả, kết luận vẫn chỉ là API body của Node cộng logic DOM giả, không trở thành bằng chứng trình duyệt.

**Không ghi body ngoài phạm vi cho phép.** Fixture là danh mục công khai giả định, không có phiên hay dữ liệu cá nhân. Bản ghi không lấy dữ liệu từ đầu vào bên ngoài. Sự an toàn của ví dụ không phải lý do để sao chép toàn bộ body thật vào log trong ứng dụng khác.

**Chỉ dựng UI từ dữ liệu đã xác nhận.** `validateCatalog` kiểm tra đúng hai mã và dữ kiện của bài, tạo object mới rồi khóa các tầng schema cần dùng. Đó là validator riêng của fixture, không phải một thư viện JSON Schema tổng quát. `textContent` giữ nội dung là văn bản.

**CSP là lớp thể hiện chủ đích bổ sung.** Trang đặt `connect-src 'none'`, nhưng mã cũng không có thao tác gửi mạng. Không lấy sự hiện diện của thẻ CSP làm bằng chứng rằng đã thử mọi điều kiện bảo mật hoặc mọi môi trường chạy.

## 7. Các ranh giới dễ bỏ sót

### 7.1. Parse sai không làm nhánh khác parse sai theo

Ở ca `parse`, hai nhánh có cùng chuỗi `{"items":[`. `.json()` kiểm tra cú pháp và thất bại; `.text()` chỉ cần giải mã văn bản nên có thể thành công. Không có mâu thuẫn giữa hai kết quả.

Từ đó không được suy rằng clone “sửa JSON” hoặc HTTP đã thành công. Response trong bài được tự dựng với status 200; không có trao đổi HTTP được quan sát. Dù cả hai nhánh đều `.json()` fulfilled, ứng dụng vẫn phải kiểm tra schema trước khi dùng.

### 7.2. Body null khác body có zero byte

`new Response(null, { status: 204 })` không có stream body. Đọc text cho chuỗi rỗng không làm một stream không tồn tại trở nên disturbed. Trong ca kiểm soát này, có thể đọc text lại và clone vẫn có body null.

`new Response("")` lại có body được tạo từ chuỗi rỗng. Lượt đọc vẫn tiêu thụ stream dù kết quả có độ dài 0; không clone lại sau đó. Phân biệt nguồn không body với body rỗng, không chỉ nhìn chuỗi kết quả cuối.

Nếu gọi `.json()` trên body null, việc chuyển dãy byte rỗng thành JSON vẫn có thể thất bại do cú pháp; không đồng nhất “không body” với giá trị JSON `null`. Demo dùng `.text()` ở ca này để chỉ quan sát quyền đọc, không trộn thêm một mục tiêu parse.

### 7.3. Nhả khóa không xóa quá khứ

Ca `locked` chỉ nhả reader **chưa gọi read hoặc cancel**. Sau nhả, không có tác động nào cần tua lại. Nếu bạn đã gọi read rồi, kể cả chỉ lấy một phần, không áp kết luận đó sang trạng thái disturbed.

Tách hai câu hỏi khi sửa lỗi: reader còn đang khóa không và stream đã bị tác động chưa. `releaseLock()` giải quyết câu hỏi thứ nhất, không xóa trạng thái thứ hai.

### 7.4. Hệ thống nhiều bên cần một hợp đồng giao quyền

Một hàm nhận Response và âm thầm gọi `text()` chỉ để xem thử có thể lấy mất body mà tầng gọi định dùng. Thay vì thêm clone ở mọi tầng, chọn một hợp đồng rõ:

- Hàm chỉ đọc metadata thì cam kết không chạm body.
- Hàm tiêu thụ body thì thể hiện điều đó trong tên và tài liệu của hàm.
- Hàm cần dữ liệu đã parse thì nhận dữ liệu, không nhận Response.
- Điểm cần hai body biết trước thì tạo nhánh ở một nơi, giao cho đúng hai chủ sở hữu và chờ hai việc kết thúc.

Ví dụ thiết kế giao diện hàm: `renderCatalog(data)` nhận danh mục đã xác nhận; `readCatalog(response)` sở hữu một body; `describeStatus(response)` chỉ đọc metadata. Tên hàm không cưỡng chế quyền sở hữu trong JavaScript, nên vẫn cần kiểm tra mã và kiểm thử.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng sửa trong phạm vi bài |
| --- | --- | --- |
| Hai biến nhưng lần đọc thứ hai TypeError | Chỉ gán alias | Xác nhận `a === b`; chọn clone trước đọc hoặc chia sẻ dữ liệu |
| `bodyUsed` false mà clone vẫn TypeError | Reader đang giữ khóa | Tìm chủ reader; nhả khi chưa đọc nếu đúng hợp đồng, không cưỡng chiếm |
| Clone trong catch sau JSON lỗi tiếp tục thất bại | Nhánh parse đã tiêu thụ body | Quyết định nhu cầu hai đường đọc trước lần đọc đầu |
| `.clone().catch` không bắt được như mong đợi | Clone ném đồng bộ | Đặt lời gọi trong `try/catch`; xử lý Promise đọc riêng |
| Nhả reader rồi vẫn không clone được | Stream đã disturbed | Không coi release là reset; tạo fixture mới để thử độc lập |
| Hiện danh sách sau khi chỉ nhánh text fulfilled | Nhầm đọc văn bản với xác nhận dữ liệu | Chỉ dùng kết quả JSON/schema hợp lệ cho danh sách |
| Sửa header bản sao rồi cho rằng phản hồi thật đổi | Nhầm object tại phía ứng dụng với trao đổi mạng | Giới hạn kết luận ở đối tượng được phép sửa; không suy hiệu ứng bên ngoài |
| Thêm clone ở mọi hàm trung gian | Không rõ ai tiêu thụ body | Thu gọn điểm sở hữu; chỉ nhân nhánh khi có hai nhu cầu thật |
| Dùng Request clone làm tín hiệu có thể gửi lại | Lẫn sao chép dữ liệu với cho phép lặp nghiệp vụ | Tách quyết định nghiệp vụ; bài không có thao tác gửi |
| Test Node đạt nên đánh dấu bàn phím/AT đạt | Lẫn lớp kiểm chứng | Ghi rõ API/runtime và phần cần kiểm thử trên trình duyệt thật |

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc, không cộng dồn thay đổi. Không thay fixture bằng endpoint thật, không tạo nhiều nhánh hay tăng dữ liệu để thử giới hạn tài nguyên. Tự ghi dự đoán trước khi đối chiếu.

### Bài 1. Sửa sai lầm alias

Trong một bản sao riêng của ca `alias`, thay phép gán bằng clone tạo trước `source.json()`. Sau đó khởi động đọc JSON ở nguồn và text ở bản sao bằng `Promise.allSettled`.

Yêu cầu: hai trạng thái fulfilled, hai object khác nhau, chuỗi nhánh text đúng `RAW`. Không chỉ đổi tên biến. Hãy giải thích vì sao đây là thay đổi quyền đọc chứ không phải thay đổi dữ liệu danh mục.

### Bài 2. Phân biệt lock và disturbed

Chỉ dùng fixture nhỏ trong bài. Thực hiện hai thí nghiệm độc lập:

1. Lấy reader, không đọc, nhả khóa rồi clone. Đọc xong cả hai nhánh để không bỏ nhánh.
2. Tạo Response mới, lấy reader, gọi `read()` một lần và ghi snapshot. Đọc hết phần fixture nhỏ còn lại để thu dọn, nhả khóa rồi thử clone và ghi tên lỗi.

Yêu cầu ghi snapshot ở từng điểm. Không chỉ ghi “đọc được/không đọc được”. Trường hợp thứ hai phải được thu dọn qua reader theo quyền sở hữu của nó, không để luồng đang đọc dở không có chủ.

### Bài 3. Hai người dùng cùng dữ liệu

Dùng ý tưởng ca `shared`: đọc JSON đúng một lần, xác nhận danh mục, truyền dữ liệu cho hai hàm thuần `makeTitles(data)` và `sumMinutes(data)`.

Yêu cầu trả `['DOM căn bản', 'Sự kiện']` và `80`, không thêm clone, không truyền Response vào hai hàm. Nêu rõ tại sao khóa nông chỉ ở object ngoài chưa đủ cho cấu trúc có items.

### Bài 4. Hai nhánh parse độc lập

Với `makeResponse("bad")`, tạo clone trước đọc. Cho cả nguồn và bản sao gọi `.json()` trong cùng `Promise.allSettled`.

Yêu cầu: ghi đủ hai kết quả, cả hai rejected với tên `SyntaxError`, cả hai `bodyUsed` true. Giải thích tại sao không cần nhân nhánh mới để chẩn đoán chính fixture này trong sản phẩm.

### Bài 5. Chọn kiến trúc thay vì thêm mã

Một trang hiển thị danh mục và tổng thời lượng. Một đề xuất giữ Response gốc, tạo ba clone để “dự phòng cho ba màn hình sau”, chỉ đọc nhánh gốc ngay.

Dữ kiện: cả ba màn hình chỉ dùng đúng danh mục đã kiểm tra, không cần raw text; kích thước đầu vào thật chưa được quy định. Hãy viết quyết định thiết kế: ai đọc body, ai nhận dữ liệu, khi nào kết quả được dùng, xử lý thiếu hợp đồng kích thước ra sao. Không giải bằng vòng lặp tạo thêm nhánh hoặc thử body lớn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đối chiếu bài 1

Đoạn thay thế cốt lõi, đặt trong một hàm async riêng có quyền truy cập `makeResponse` và `RAW`:

```javascript
async function repairedAliasCase() {
  const source = makeResponse();
  const copy = source.clone();
  const outcomes = await Promise.allSettled([source.json(), copy.text()]);
  return {
    differentObjects: source !== copy,
    statuses: outcomes.map(x => x.status),
    exactText: outcomes[1].status === "fulfilled" && outcomes[1].value === RAW
  };
}
```

Đổi `const copy = source` thành một lời gọi clone trước đọc mới tạo hai đường tiêu thụ. Nếu mục tiêu chỉ là hai lần sử dụng danh mục, cách của bài 3 ít quyền sở hữu body phải quản lý hơn.

### Đối chiếu bài 2

Ở thử nghiệm đầu, snapshot lúc giữ khóa có `locked: true` và `bodyUsed: false`. Nhả mà chưa đọc/hủy đưa về không khóa; sau clone, cả hai đường đọc text được chờ hoàn tất. Đặt hàm sau cùng scope với các helper của HTML, rồi gọi trong một harness async độc lập:

```javascript
async function cloneAfterUnusedLock() {
  const source = makeResponse();
  const reader = source.body.getReader();
  const states = [];
  try {
    states.push(snapshot("giữ khóa chưa đọc", source));
  } finally {
    reader.releaseLock();
  }
  states.push(snapshot("nhả khóa chưa đọc", source));
  const copy = source.clone();
  const outcomes = await Promise.allSettled([source.text(), copy.text()]);
  return {
    states,
    statuses: outcomes.map(item => item.status),
    exactBoth: outcomes.every(item => item.status === "fulfilled" && item.value === RAW)
  };
}
```

Đầu ra cần có hai trạng thái fulfilled và `exactBoth: true`; snapshot thứ hai vẫn `bodyUsed: false`, `locked: false`. Không dùng hàm này với Response đã đọc ở thí nghiệm khác.

Ở thử nghiệm thứ hai, dùng reader còn sở hữu để kết thúc phần body nhỏ trước khi nhả rồi thử clone. Đây không phải đọc một phần rồi mong reset; read đầu đã đủ làm trạng thái bị tác động:

```javascript
async function disturbedAfterRead() {
  const source = makeResponse();
  const reader = source.body.getReader();
  const states = [];
  try {
    await reader.read();
    states.push(snapshot("sau lần read đầu", source));
    while (!(await reader.read()).done) {
      // Fixture của bài hữu hạn và dưới 512 byte, không phải luồng bên ngoài.
    }
  } finally {
    reader.releaseLock();
  }
  states.push(snapshot("đã nhả sau đọc", source));
  return { states, cloneError: cloneErrorName(source) };
}
```

Không suy số chunk hoặc số lần `read()` từ số ký tự JSON. Cách chia chunk không phải hợp đồng dữ liệu danh mục. Mấu chốt là sau đọc, `bodyUsed` true; sau nhả khóa vẫn không clone lại.

### Đối chiếu bài 3

```javascript
function makeTitles(data) {
  return data.items.map(item => item.title);
}
function sumMinutes(data) {
  return data.items.reduce((sum, item) => sum + item.minutes, 0);
}
async function useOneValidatedCatalog() {
  const response = makeResponse();
  const data = validateCatalog(await response.json());
  return { titles: makeTitles(data), minutes: sumMinutes(data) };
}
```

Hai hàm thuần không chạm body. Với schema của bài, validator đã tạo và khóa từng item, mảng items và object ngoài. Nếu schema được thêm tầng lồng nhau, phải đánh giá lại chính sách snapshot; không suy rằng cùng cách khóa hiện tại tự xử lý mọi cây dữ liệu.

### Đối chiếu bài 4

```javascript
async function bothParsersFail() {
  const source = makeResponse("bad");
  const copy = source.clone();
  const outcomes = await Promise.allSettled([source.json(), copy.json()]);
  return {
    statuses: outcomes.map(x => x.status),
    names: outcomes.map(x => x.status === "rejected" ? x.reason.name : null),
    used: [source.bodyUsed, copy.bodyUsed]
  };
}
```

Hai nhánh đọc cùng byte sai, không có nhánh nào sửa byte. Cả hai thất bại parse là kết quả dự kiến. Trong một sản phẩm chỉ cần một kết luận parse, đọc hai lần là công việc thừa; ở đây nó là ca học tập cho tính độc lập của hai phép tiêu thụ.

### Đối chiếu bài 5

Một quyết định hợp lý: một hàm biên nhận và tiêu thụ body với hợp đồng trạng thái, kiểu nội dung, kích thước và schema rõ ràng; nếu chưa có hợp đồng kích thước thì chưa chấp nhận thiết kế lưu giữ tùy ý. Khi có dữ liệu đã xác nhận, cung cấp snapshot/quy ước bất biến cho các màn hình. Màn hình nhận dữ liệu, không nhận Response còn sống. Trạng thái lỗi không được hiển thị như một bản dữ liệu mới thành công.

Không tạo ba clone chờ “có thể cần”. Thiết kế đó tạo chủ sở hữu body không rõ ràng và nghĩa vụ quản lý hàng đợi, trong khi nhu cầu thực tế chỉ là tái sử dụng một giá trị. Không dùng bài thực hành dưới 512 byte làm lý lẽ rằng đầu vào thật cũng được giới hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kiểm tra riêng `bodyUsed === false` không đủ để bảo đảm một lời gọi clone tiếp theo sẽ thành công?
2. Clone ném lỗi và `json()` thất bại khác nhau ở kiểu kết quả trả về và ranh giới bắt lỗi nào?
3. Vì sao đổi header được phép sửa ở Response tự dựng không cho phép suy rằng mọi header của phản hồi nhận được đều sửa được sau clone?
4. Nếu `Request.clone()` trả đối tượng khác, có thể kết luận signal hủy của nó độc lập với Request gốc hoặc đã có thêm một lần POST không?
5. Hai nhánh cùng dùng `Promise.allSettled` có bảo đảm hàng đợi không tăng hoặc nguồn chờ người đọc chậm nhất không? Cần biết thêm điều gì trước khi chọn clone?
6. Vì sao kết quả text rỗng không đủ để phân biệt body null và stream tạo từ chuỗi rỗng; việc phân biệt này ảnh hưởng thế nào tới khả năng clone lại?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `bodyUsed` phản ánh disturbed, còn stream có thể locked dù chưa đọc. Hơn nữa, quan sát không giao quyền sở hữu: đoạn mã khác có thể bắt đầu đọc sau kiểm tra; hãy tạo nhánh tại điểm giao quyền đã thống nhất và vẫn bắt ngoại lệ.
2. `clone()` trả đối tượng trực tiếp và có thể ném đồng bộ; cần `try/catch` bao quanh lời gọi. Các phương thức đọc body trả Promise; chờ bằng `await` trong `try/catch` hoặc thu kết quả Promise, không gọi `.catch` trên chính đối tượng clone.
3. Ví dụ dùng Response tự dựng có header được phép sửa. Clone giữ guard của đối tượng; nó không nâng quyền chỉnh sửa, không thay đổi phản hồi bên ngoài và không khôi phục thông tin bị lọc.
4. Không cho cả hai kết luận. Signal của bản sao phụ thuộc signal nguồn theo thuật toán Request.clone; khác định danh không đồng nghĩa vòng đời độc lập. Clone chỉ tạo mô tả và nhánh body, không tự thực hiện vận chuyển hay cho phép lặp nghiệp vụ.
5. Không. Combinator chỉ giúp quan sát đủ các kết quả, không đặt hạn mức byte hay điều tiết nguồn. Cần biết nhu cầu của từng người đọc, phạm vi/kích thước đầu vào và cách kết thúc các nhánh; nếu chỉ cần cùng giá trị thì đọc một lần và chia sẻ.
6. Hai trường hợp có thể cùng trả `""` nhưng body null không có stream để bị disturbed, còn đọc stream rỗng vẫn tiêu thụ nó. Trong ca kiểm soát của bài, clone body null sau đọc text vẫn được, trong khi stream rỗng đã đọc làm clone ném TypeError. JSON null lại là một giá trị được mã hóa, không phải hai trường hợp trên.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ ra được bên nào cần body, bên nào chỉ cần metadata hoặc dữ liệu đã parse trước khi thêm clone.
- [ ] Gọi clone trước mọi lần read/cancel ở nhánh có stream; không coi alias hoặc spread là Response mới.
- [ ] Có ranh giới bắt lỗi đồng bộ của clone và quan sát Promise đọc body, không dùng `.clone().catch(...)`.
- [ ] Giải thích được ca locked-but-unused; nhả khóa không được mô tả là tua lại stream disturbed.
- [ ] Phân biệt body null với body stream rỗng bằng trạng thái, không chỉ bằng chuỗi text đầu ra.
- [ ] Giao đúng hai nhánh cần dùng cho hai người đọc và chờ đủ kết quả trong fixture nhỏ, không để clone dự phòng vô chủ.
- [ ] Giữ nguồn fixture dưới 512 byte; không mô tả giới hạn nguồn ấy là bộ chặn kích thước body mạng.
- [ ] Không suy trần bộ nhớ hoặc kiểm soát backpressure từ việc dùng Promise.allSettled.
- [ ] Chỉ dựng danh mục từ dữ liệu đã qua validator; nhánh text fulfilled không được thay thế kiểm tra schema.
- [ ] Ca shared trả đủ hai tiêu đề, tổng 80 phút, một lượt đọc và không clone; chính sách bất biến bao phủ đúng các tầng schema.
- [ ] Request chỉ được dựng/đọc ngoại tuyến, credentials omit; bài không có thao tác gửi, cookie hoặc log body bên ngoài.
- [ ] Chạy từng hành trình và ghi runtime của bằng chứng; để NOT_TESTED cho browser/keyboard/AT/memory khi chưa thử thực tế.

## Giới hạn kiểm chứng và chốt lại

Nút tự kiểm xác nhận những điều kiện được ghi trong `runLessonChecks` trên API của môi trường chạy nó. Nó không thực hiện HTTP, không đo bộ nhớ, không thử cache/CORS, không xác nhận khả năng tiếp cận và không khảo sát khác biệt giữa các engine.

Nếu kiểm thử script bằng Node-native Request/Response và DOM giả, hãy báo cáo hai phần riêng: hành vi body trong runtime đó và logic controller qua DOM giả. Muốn đánh giá trải nghiệm thật cần mở trang trên trình duyệt mục tiêu, chạy các hành trình, dùng bàn phím và công nghệ hỗ trợ phù hợp. Sự có mặt của label, `role="status"` và focus style là thiết kế, không tự chứng minh đã thử những phần đó.

Quyết định cốt lõi không phải “clone bao nhiêu lần”, mà là **có cần nhiều người tiêu thụ body hay chỉ cần nhiều người dùng cùng dữ liệu**. Khi cần clone, tạo nó trước đọc, giao từng nhánh cho người sở hữu rõ ràng, quan sát kết quả của các nhánh và giữ phạm vi dữ liệu phù hợp. Khi không cần, đọc một lần rồi chia sẻ giá trị đã kiểm tra thường là thiết kế dễ hiểu hơn.

## Tài liệu tham khảo

- [WHATWG Fetch — Body mixin](https://fetch.spec.whatwg.org/#body-mixin): trạng thái body, phép tiêu thụ và điều kiện unusable.
- [WHATWG Fetch — Clone a body](https://fetch.spec.whatwg.org/#concept-body-clone): điểm nối từ clone của Fetch sang chia nhánh stream.
- [WHATWG Fetch — Request.clone](https://fetch.spec.whatwg.org/#dom-request-clone) và [Response.clone](https://fetch.spec.whatwg.org/#dom-response-clone): thuật toán của hai lớp, lỗi và đối tượng trả về.
- [MDN — Response.clone](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone): lưu ý thực hành về tốc độ hai người đọc và dữ liệu chờ ở nhánh chậm.
- [MDN — ReadableStream.tee](https://developer.mozilla.org/en-US/docs/Web/API/ReadableStream/tee): hai nhánh và vòng đời hủy; đọc liên kết đặc tả Streams từ trang này khi cần thuật toán nền.
- [WHATWG Streams — ReadableStream.tee](https://streams.spec.whatwg.org/index.html#rs-tee): tra cách tách nhánh, khóa nguồn và phối hợp vòng đời hủy; không dùng mô hình fixture làm phép đo hàng đợi.
