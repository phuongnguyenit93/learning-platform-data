# Giới hạn số phần tử trong array hoặc object

Một request có thể nhỏ về số byte nhưng chứa rất nhiều phần tử, nhiều khóa lồng nhau hoặc cấu trúc sâu bất thường. Nếu ứng dụng parse, duyệt, validate, chuyển đổi hoặc lưu toàn bộ dữ liệu mà không giới hạn, một payload có cú pháp hợp lệ vẫn có thể tiêu tốn CPU, bộ nhớ, kết nối database và thời gian xử lý. Kẻ tấn công có thể khai thác điều này để làm chậm dịch vụ, tạo hàng loạt bản ghi, kích hoạt truy vấn lớn hoặc khiến các tầng xử lý không thống nhất.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học này giải thích cách đặt giới hạn số phần tử trong array và object ở các ranh giới tiếp nhận dữ liệu. Mục tiêu là kiểm soát quy mô cấu trúc trước khi xử lý sâu, bảo vệ các quy tắc nghiệp vụ và tránh để dữ liệu không tin cậy gây cạn tài nguyên. Giới hạn phải bao gồm từng collection, toàn bộ cấu trúc lồng nhau, độ sâu, số khóa, kích thước chuỗi và các tác động phát sinh từ việc xử lý phần tử.

## 1. Vì sao số phần tử là một giới hạn bảo mật?

Kiểm tra kích thước body theo byte là cần thiết nhưng chưa đủ. Một payload có thể có kích thước tương đối nhỏ mà vẫn tạo ra rất nhiều phần tử nhỏ; ngược lại, một array có ít phần tử nhưng mỗi phần tử rất lớn cũng có thể tiêu tốn tài nguyên. Số lượng phần tử ảnh hưởng trực tiếp đến chi phí parse, cấp phát bộ nhớ, validation, truy vấn, ghi database, serialize và log.

Ví dụ:

- Một request gửi array gồm hàng chục nghìn ID để yêu cầu tải hoặc cập nhật hàng loạt.
- Một object chứa hàng nghìn khóa động, khiến schema validation và thao tác map tốn nhiều CPU.
- Một array lồng trong array nhiều tầng làm tăng số node và độ sâu đệ quy.
- Một trường nhận danh sách người nhận, nhưng mỗi phần tử kích hoạt truy vấn hoặc gửi thông báo riêng.
- Một tệp import chứa số dòng và số cột vượt khả năng xử lý dự kiến.
- Một object cấu hình có nhiều thuộc tính không cần thiết, sau đó được merge vào cấu hình nội bộ.

Các trường hợp này có thể không phải injection. Chúng là vấn đề kiểm soát tài nguyên và quy mô dữ liệu. Nếu một endpoint chấp nhận 100 phần tử nhưng phía sau phát sinh 100 truy vấn, 100 message hoặc 100 lần gọi dịch vụ khác, chi phí thực tế lớn hơn nhiều so với kích thước request.

## 2. Phân biệt các loại giới hạn

Không nên dùng một con số duy nhất để đại diện cho mọi khía cạnh của cấu trúc dữ liệu. Cần xác định rõ từng giới hạn:

| Giới hạn | Ý nghĩa | Ví dụ chính sách |
|---|---|---|
| Số phần tử tối đa của array | Số item trong một array cụ thể. | Tối đa 100 ID trong một request. |
| Số thuộc tính tối đa của object | Số property mà object được phép chứa. | Tối đa 50 trường cấu hình. |
| Tổng số node | Tổng object, array và giá trị lá trong toàn payload. | Tối đa 5.000 node. |
| Độ sâu lồng nhau | Số tầng object/array từ gốc đến node sâu nhất. | Tối đa 10 tầng. |
| Tổng số khóa | Tổng property name trên toàn bộ object lồng nhau. | Tối đa 2.000 khóa. |
| Độ dài khóa và chuỗi | Số ký tự hoặc byte của từng key/value. | Key tối đa 100 ký tự, chuỗi tối đa 4.000 ký tự. |
| Tổng byte payload | Dung lượng dữ liệu được nhận hoặc giải mã. | Tối đa 1 MiB cho endpoint này. |
| Số phần tử sau mở rộng | Quy mô sau khi giải nén, bung archive hoặc mở rộng dữ liệu. | Giới hạn tổng số record sau giải nén. |
| Chi phí nghiệp vụ | Số thao tác phát sinh từ các phần tử. | Tối đa 20 bản ghi được cập nhật trong một lệnh. |

Các con số trên chỉ minh họa cách mô tả chính sách. Mỗi endpoint cần chọn giới hạn dựa trên chức năng, tải dự kiến, ngân sách tài nguyên và mức tác động khi bị lạm dụng. Giới hạn phải được ghi rõ trong hợp đồng API và cấu hình vận hành.

### 2.1. Giới hạn cục bộ và giới hạn tổng

Giới hạn cục bộ áp dụng cho từng array hoặc object. Ví dụ, mỗi nhóm có tối đa 20 thành viên. Giới hạn tổng áp dụng trên toàn payload, ví dụ tổng cộng không quá 500 thành viên qua mọi nhóm. Chỉ giới hạn cục bộ có thể bị lách bằng cách chia dữ liệu thành nhiều collection nhỏ; chỉ giới hạn tổng có thể bỏ sót một collection riêng lẻ quá lớn gây chi phí xử lý tập trung.

Vì vậy, với payload lồng nhau, thường cần cả hai loại:

- Mỗi array không vượt quá số phần tử cho phép.
- Mỗi object không vượt quá số property cho phép.
- Toàn payload không vượt tổng node, tổng key và độ sâu.
- Từng chuỗi và tổng byte được giới hạn riêng.

### 2.2. Đếm phần tử khác với đếm byte

Số phần tử đo độ phức tạp cấu trúc; số byte đo dung lượng truyền và lưu trữ. Ví dụ, một array có 10.000 số nguyên ngắn có thể chiếm ít byte hơn một chuỗi lớn, nhưng việc xử lý 10.000 phần tử có thể kích hoạt hàng nghìn phép kiểm tra hoặc thao tác database. Hai giới hạn phải bổ trợ nhau.

### 2.3. Đếm phần tử khác với giới hạn nghiệp vụ

Schema có thể cho phép array tối đa 100 phần tử, nhưng nghiệp vụ chỉ cho phép người dùng cập nhật 20 tài khoản mỗi lần. Giới hạn schema bảo vệ cấu trúc và tài nguyên; giới hạn nghiệp vụ bảo vệ quyền, quy trình và phạm vi hành động. Cần áp dụng cả hai ở đúng tầng.

## 3. Đặt giới hạn tại boundary trước khi xử lý sâu

Boundary là điểm nhận dữ liệu từ HTTP, webhook, message queue, tệp import hoặc một hệ thống bên ngoài. Ở đây, ứng dụng nên áp dụng giới hạn có thể xác định trước khi thực hiện nghiệp vụ:

1. Giới hạn kích thước request theo byte trước hoặc trong khi đọc body.
2. Chọn parser phù hợp và cấu hình giới hạn độ sâu, kích thước token hoặc số phần tử nếu parser hỗ trợ.
3. Kiểm tra schema: số phần tử array, số property object, kiểu và độ dài trường.
4. Giới hạn tổng node, tổng khóa và độ sâu lồng nhau.
5. Từ chối trường không được hỗ trợ hoặc không nằm trong hợp đồng khi chính sách API yêu cầu.
6. Chỉ chuyển dữ liệu đã được parse và kiểm tra cấu trúc sang application service.

Không nên parse một payload không giới hạn hoàn toàn vào bộ nhớ rồi mới đếm phần tử nếu mục tiêu là chống cạn tài nguyên do parser. Việc kiểm tra sau parse hữu ích để bảo vệ business logic, nhưng parser đã có thể tiêu thụ bộ nhớ hoặc CPU trước khi kiểm tra chạy. Với dữ liệu lớn hoặc không tin cậy, hãy áp dụng giới hạn ở gateway, body reader và parser streaming khi có thể.

~~~mermaid
flowchart TD
    A["HTTP / webhook / file / message"] --> B["Giới hạn byte và tốc độ đọc"]
    B --> C["Parser có giới hạn"]
    C --> D{"Cú pháp và cấu trúc hợp lệ?"}
    D -- "Không" --> R["Từ chối và ghi nhận an toàn"]
    D -- "Có" --> E["Kiểm tra array, object, node, depth"]
    E --> F{"Trong giới hạn?"}
    F -- "Không" --> R
    F -- "Có" --> G["Schema và validation nghiệp vụ"]
    G --> H["Application service"]
~~~

Gateway và ứng dụng có thể cùng đặt giới hạn byte, nhưng phải thống nhất cách tính. Ví dụ, gateway có thể giới hạn Content-Length trong khi ứng dụng đọc chunked body; ứng dụng vẫn cần đếm số byte thực tế đã nhận. Không tin Content-Length do client khai báo nếu transport hoặc proxy có thể xử lý khác.

## 4. Giới hạn array

Array thường được dùng cho danh sách ID, sản phẩm, quyền, bộ lọc, dòng import hoặc thao tác hàng loạt. Cần quy định:

- Array có bắt buộc không; có chấp nhận array rỗng không?
- Số phần tử tối thiểu và tối đa là bao nhiêu?
- Phần tử có được phép trùng nhau không?
- Kiểu và range của từng phần tử là gì?
- Có giới hạn tổng độ dài hoặc tổng chi phí xử lý của các phần tử không?
- Có hỗ trợ pagination hoặc batch nếu danh sách lớn hơn giới hạn không?

Ví dụ schema TypeScript minh họa bằng cú pháp kiểu:

~~~ts
type BulkLookupRequest = {
  recordIds: string[];
};

function validateBulkLookup(input: BulkLookupRequest): void {
  if (!Array.isArray(input.recordIds)) {
    throw new Error("recordIds phải là array");
  }

  if (input.recordIds.length < 1 || input.recordIds.length > 100) {
    throw new Error("Số recordIds phải từ 1 đến 100");
  }

  for (const id of input.recordIds) {
    if (typeof id !== "string" || id.length === 0 || id.length > 64) {
      throw new Error("recordId không hợp lệ");
    }
  }
}
~~~

Ví dụ chỉ kiểm tra schema và giới hạn cục bộ. Application service vẫn phải xác thực actor có quyền truy cập từng bản ghi hoặc toàn bộ tập bản ghi theo chính sách; không được xem một array ID hợp lệ là bằng chứng quyền truy cập.

### 4.1. Phần tử trùng lặp

Nếu nghiệp vụ yêu cầu mỗi ID chỉ xuất hiện một lần, hãy kiểm tra uniqueness. Việc loại trùng tự động có thể làm thay đổi ý nghĩa request: một lệnh chuyển tiền, cấp phát hoặc cộng điểm có thể cần từ chối dữ liệu trùng thay vì âm thầm gộp. Chính sách phải nêu rõ:

- Từ chối toàn bộ request nếu có phần tử trùng.
- Loại trùng và trả kết quả chuẩn hóa để client biết.
- Cho phép trùng nếu lặp lại có ý nghĩa nghiệp vụ được định nghĩa.

Khi kiểm tra uniqueness, giới hạn số phần tử trước để tránh tạo cấu trúc phụ quá lớn. Với dữ liệu rất lớn, dùng cấu trúc set có giới hạn hoặc kiểm tra theo luồng phù hợp.

### 4.2. Sparse array và index bất thường

Một số ngôn ngữ cho phép array thưa (sparse array), trong đó length có thể lớn hơn số phần tử thực sự tồn tại. Nếu ứng dụng nhận object đã được tạo trong runtime thay vì JSON thuần, đừng giả định mọi vị trí đều có giá trị. Kiểm tra từng phần tử và quy định rõ có chấp nhận lỗ trống hay không.

Trong JavaScript, một array có length rất lớn nhưng chỉ ít property thực tế vẫn có thể gây ra vấn đề nếu code lặp theo index đến length. Đối với JSON nhận qua HTTP, parser thường tạo array đặc theo nội dung; nhưng các luồng nội bộ, plugin hoặc object được dựng từ nguồn khác có thể có hành vi khác. Business logic không nên nhận array tùy ý mà không có hợp đồng rõ.

### 4.3. Giới hạn batch theo chi phí

100 ID có thể rất rẻ nếu dùng một truy vấn batch, nhưng rất đắt nếu mỗi ID kích hoạt một truy vấn riêng hoặc một lời gọi API ngoài. Chọn giới hạn dựa trên chi phí downstream và áp dụng batch query, concurrency limit hoặc queue khi phù hợp. Không cho phép một request tạo không giới hạn tác vụ bất đồng bộ.

## 5. Giới hạn object và số property

Object có thể chứa các trường cố định theo schema hoặc các khóa động như metadata, filter, attribute và cấu hình. Cần phân biệt:

- **Object có schema cố định:** thường nên allowlist tên trường và giới hạn số trường.
- **Dictionary/map có khóa động:** cần giới hạn số khóa, độ dài key, kiểu value và tập namespace được phép.
- **Object lồng nhau:** cần giới hạn số property ở mỗi object và tổng property trên toàn cây.

Ví dụ, một endpoint cập nhật hồ sơ chỉ nhận ba trường displayName, locale và timezone. Nếu client gửi thêm role, ownerId hoặc isAdmin, schema phải từ chối hoặc bỏ qua theo hợp đồng được công bố; các trường bảo mật không được ánh xạ vào model chỉ vì binder tự động nhận chúng.

### 5.1. Đếm own properties đúng cách

Trong JavaScript, Object.keys(value).length đếm các own enumerable string-keyed properties. Nó không đếm symbol keys, non-enumerable properties hoặc thuộc tính kế thừa. Với JSON thuần, các thuộc tính thường là own enumerable string keys, nhưng object có thể đến từ code nội bộ hoặc bị biến đổi sau parse. Khi cần xác định object thuần từ một nguồn không tin cậy, xác thực prototype và cấu trúc theo hợp đồng; không duyệt prototype chain để đếm dữ liệu người dùng.

~~~js
function validateObjectFieldCount(value, maxProperties) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError("Giá trị phải là object");
  }

  const count = Object.keys(value).length;
  if (count > maxProperties) {
    throw new RangeError("Object có quá nhiều thuộc tính");
  }
}
~~~

Hàm trên minh họa đếm property ở một object. Nó không giới hạn tổng số property trong object lồng nhau, không kiểm tra độ sâu và không ngăn parser cấp phát trước khi hàm chạy. Cần kết hợp schema và bộ đếm tổng cấu trúc nếu payload có nesting.

### 5.2. Khóa động và độ dài key

Khóa động có thể làm tăng bộ nhớ, chi phí hash và kích thước index hoặc log. Đặt giới hạn số khóa và độ dài từng key. Nếu khóa có miền hữu hạn, dùng allowlist. Nếu là metadata tự do, quy định namespace và kiểu value; không cho phép client tự tạo tên trường nội bộ hoặc ghi đè cấu hình hệ thống.

Không chỉ kiểm tra số lượng key. Một object có 10 khóa nhưng mỗi key dài hàng trăm kilobyte vẫn có thể gây cạn tài nguyên. Tổng byte payload, độ dài key và độ dài value phải được giới hạn độc lập.

### 5.3. Nguy cơ khi merge object không tin cậy

Không merge object tùy ý từ client vào object cấu hình hoặc model nhạy cảm. Một số môi trường JavaScript có các tên property đặc biệt như __proto__, constructor hoặc prototype có thể gây ra prototype pollution khi kết hợp với các thao tác merge không an toàn. Tác động phụ thuộc parser, thư viện và cách merge; không phải mọi object literal hoặc JSON.parse đều có cùng hành vi.

Biện pháp phù hợp gồm:

- Chỉ nhận trường được allowlist cho use case.
- Dùng object mới với các trường được gán tường minh thay vì merge sâu tùy ý.
- Dùng Map hoặc object có prototype null khi cần dictionary khóa do người dùng kiểm soát, tùy khả năng tương thích.
- Kiểm tra và từ chối tên khóa nguy hiểm trong các luồng merge nếu thư viện hoặc thiết kế có rủi ro đó.
- Cập nhật thư viện merge và kiểm thử theo đúng phiên bản đang dùng.

Giới hạn số property giúp giảm chi phí nhưng không tự ngăn prototype pollution hoặc mass assignment. Cần kiểm soát cả tên khóa và quyền sửa trường.

## 6. Giới hạn tổng cấu trúc lồng nhau

Một payload có thể chứa nhiều array/object nhỏ, mỗi collection đều dưới giới hạn cục bộ nhưng tổng số node rất lớn. Độ sâu quá lớn cũng có thể làm tràn stack ở parser hoặc hàm duyệt đệ quy. Vì vậy, cần giới hạn tổng node và độ sâu.

Ví dụ, chính sách cho một request có thể quy định:

- Tối đa 100 phần tử cho mỗi array.
- Tối đa 50 property cho mỗi object.
- Tối đa 2.000 node trong toàn bộ payload.
- Tối đa 8 tầng lồng nhau.
- Tối đa 1.000 khóa tổng cộng.
- Tối đa 4.000 ký tự cho mỗi chuỗi.
- Tối đa 1 MiB dữ liệu sau khi giải mã body.

Đây chỉ là ví dụ. Một endpoint filter có thể cần cấu trúc khác endpoint import. Cần tránh đặt giới hạn quá thấp khiến người dùng hợp lệ không thể hoàn thành công việc; cũng tránh đặt giới hạn quá cao mà không có dữ liệu tải thực tế hỗ trợ.

### 6.1. Duyệt cây bằng stack có giới hạn

Nếu parser đã tạo object trong bộ nhớ, có thể kiểm tra tổng node, độ sâu, array length và property count bằng cách duyệt. Dùng stack tường minh tránh phụ thuộc vào recursion depth của runtime:

~~~ts
type Limits = {
  maxDepth: number;
  maxNodes: number;
  maxArrayItems: number;
  maxObjectProperties: number;
  maxTotalProperties: number;
  maxStringLength: number;
};

function enforceStructureLimits(root: unknown, limits: Limits): void {
  const stack: Array<{ value: unknown; depth: number }> = [
    { value: root, depth: 0 }
  ];
  let scheduledNodes = 1;
  let totalProperties = 0;

  function scheduleChild(value: unknown, depth: number): void {
    if (scheduledNodes >= limits.maxNodes) {
      throw new RangeError("Payload có quá nhiều node");
    }
    scheduledNodes += 1;
    stack.push({ value, depth });
  }

  while (stack.length > 0) {
    const current = stack.pop()!;

    if (current.depth > limits.maxDepth) {
      throw new RangeError("Cấu trúc payload vượt giới hạn");
    }

    const value = current.value;
    if (typeof value === "string") {
      if (value.length > limits.maxStringLength) {
        throw new RangeError("Chuỗi quá dài");
      }
      continue;
    }

    if (Array.isArray(value)) {
      if (value.length > limits.maxArrayItems) {
        throw new RangeError("Array có quá nhiều phần tử");
      }
      for (let index = 0; index < value.length; index += 1) {
        scheduleChild(value[index], current.depth + 1);
      }
      continue;
    }

    if (value !== null && typeof value === "object") {
      let objectProperties = 0;
      for (const key in value) {
        if (!Object.prototype.hasOwnProperty.call(value, key)) continue;
        const descriptor = Object.getOwnPropertyDescriptor(value, key);
        if (!descriptor || !descriptor.enumerable) continue;
        if (!Object.prototype.hasOwnProperty.call(descriptor, "value")) {
          throw new TypeError("Không chấp nhận getter/setter trong payload");
        }
        objectProperties += 1;
        totalProperties += 1;
        if (
          objectProperties > limits.maxObjectProperties ||
          totalProperties > limits.maxTotalProperties
        ) {
          throw new RangeError("Payload có quá nhiều thuộc tính");
        }
        if (key.length > limits.maxStringLength) {
          throw new RangeError("Tên thuộc tính quá dài");
        }
        scheduleChild(descriptor.value, current.depth + 1);
      }
    }
  }
}
~~~

Đây là ví dụ kiểm tra cấu trúc sau parse, không phải parser streaming và không thay thế giới hạn byte hoặc parser. Bộ đếm tăng ngay khi đưa node vào stack để ngăn stack phụ phình vượt maxNodes trước khi node được xử lý. Vòng lặp object đếm từng own enumerable property và từ chối accessor thay vì gọi getter. Dù vậy, runtime vẫn phải duyệt các key của object đã được parse; payload quá lớn có thể đã tiêu tốn bộ nhớ trong parser. Với parser hỗ trợ callback/token stream, nên đếm node, depth, key và array item ngay khi token được đọc để có thể dừng sớm.

Ví dụ trên cũng giả định payload là dữ liệu JSON-like không có vòng tham chiếu. Object JavaScript nội bộ có thể chứa cycle, symbol, getter hoặc prototype tùy chỉnh; cần xác thực nguồn và dùng cách duyệt phù hợp. Không gọi getter tùy ý trên object không tin cậy nếu có khả năng getter thực thi mã.

### 6.2. Đếm tổng node theo cách nhất quán

Phải định nghĩa node được tính như thế nào. Một cách phổ biến là tính mỗi array, object và giá trị lá thành một node; mỗi property được tính riêng trong tổng property. Một cách khác có thể chỉ tính item và object member. Không có một quy ước duy nhất, nhưng tất cả tầng cần dùng cùng định nghĩa để giới hạn không bị vượt qua do khác cách đếm.

Khi payload chứa object lồng nhau, một array item là một object, object đó lại chứa các array khác. Giới hạn tổng node bảo vệ tổng quy mô; giới hạn depth bảo vệ cấu trúc quá sâu; giới hạn cục bộ bảo vệ collection riêng lẻ. Cần kiểm thử cả ba trường hợp.

## 7. Parser và định dạng dữ liệu

### 7.1. JSON

JSON không quy định một giới hạn phổ quát về số phần tử, số property hoặc độ sâu cho mọi parser. Mỗi runtime và thư viện có giới hạn hoặc hành vi riêng. JSON.parse thường xây dựng toàn bộ cấu trúc trong bộ nhớ trước khi trả về; vì vậy kiểm tra sau parse không bảo vệ hoàn toàn khỏi payload gây tốn tài nguyên trong giai đoạn parse.

Với API nhận JSON:

- Đặt giới hạn body byte ở proxy/gateway và ứng dụng.
- Dùng parser có giới hạn depth/token/collection nếu hệ sinh thái hỗ trợ.
- Nếu cần streaming, dùng parser token stream để đếm và dừng khi vượt giới hạn.
- Sau parse, kiểm tra schema, số phần tử và tổng cấu trúc trước khi gọi nghiệp vụ.
- Xử lý khóa trùng lặp theo chính sách rõ ràng. Parser có thể giữ giá trị cuối, giá trị đầu hoặc từ chối; sự khác nhau giữa các tầng có thể dẫn đến kiểm tra chữ ký, cấu hình hoặc authorization không nhất quán.

### 7.2. XML

XML có thể chứa phần tử lồng sâu, nhiều attribute, namespace, entity và cấu trúc mở rộng. Giới hạn số phần tử, số attribute, depth, kích thước text node và tổng byte. Tắt external entity resolution và các tính năng không cần thiết để tránh XXE hoặc truy cập tài nguyên ngoài ý muốn. Với tài liệu lớn, dùng parser streaming và dừng khi vượt ngân sách.

### 7.3. CSV và spreadsheet

Tệp CSV hoặc spreadsheet cần giới hạn số dòng, số cột, tổng ô, độ dài cell và tổng dung lượng. Không đọc toàn bộ workbook lớn vào bộ nhớ nếu thư viện có chế độ streaming. Giới hạn cả số sheet và cấu trúc lồng nhau nếu định dạng hỗ trợ. Sau khi parse, business layer tiếp tục kiểm tra quyền trên từng bản ghi và giới hạn số thay đổi được phép trong một lần import.

### 7.4. Multipart và tệp nén

Với multipart, giới hạn số part, số file, kích thước mỗi part, tổng byte, độ dài tên field và số trường. Với archive hoặc nội dung nén, giới hạn số entry, tổng kích thước sau giải nén, tỷ lệ nén, độ sâu thư mục và kích thước từng file. Kích thước nén nhỏ không có nghĩa kích thước sau giải nén nhỏ; cần bảo vệ khỏi archive bomb. Không giải nén tất cả vào bộ nhớ hoặc filesystem trước khi kiểm tra ngân sách.

### 7.5. Message queue và event

Message consumer cũng là một boundary. Giới hạn message size, số phần tử trong batch, số field, depth và thời gian xử lý. Không giả định message nội bộ luôn đáng tin cậy: producer có thể lỗi, message có thể được gửi lại hoặc schema có thể khác phiên bản. Dùng schema version, dead-letter policy, retry có giới hạn và idempotency để kiểm soát tác động.

## 8. Giới hạn số phần tử phải gắn với chi phí downstream

Một array có 50 item có thể dẫn đến 50 truy vấn database, 50 request đến đối tác hoặc 50 email. Giới hạn cấu trúc cần được chuyển thành ngân sách thao tác:

- Dùng truy vấn batch thay vì N+1 query khi có thể.
- Giới hạn concurrency khi gọi dịch vụ ngoài.
- Chia batch lớn thành các trang hoặc job nền có kiểm soát.
- Giới hạn tổng số record được cập nhật trong một transaction.
- Đặt timeout và cancellation cho tác vụ xử lý collection.
- Tránh tạo một task hoặc thread riêng cho từng phần tử mà không có giới hạn.
- Kiểm tra authorization cho từng đối tượng hoặc tập đối tượng theo chính sách.

Không tự động chuyển một request quá lớn thành hàng trăm job nền mà không kiểm tra quota, quyền và giới hạn số job. Việc chuyển tải từ request đồng bộ sang queue không loại bỏ rủi ro cạn tài nguyên; nó chỉ chuyển rủi ro sang worker và hàng đợi.

### 8.1. Pagination và batch

Nếu người dùng cần xem hoặc xử lý danh sách lớn, thiết kế pagination hoặc batch API. Server kiểm soát page size tối đa; client không được yêu cầu page size tùy ý. Với cập nhật hàng loạt, có thể nhận batch có giới hạn và trả kết quả theo từng item, nhưng cần xác định rõ tính nguyên tử: toàn bộ batch thành công hay mỗi item có kết quả riêng. Với thao tác tài chính hoặc thay đổi quyền, nên cân nhắc giao dịch, staging và xác nhận trước khi áp dụng.

### 8.2. Rate limit và quota

Giới hạn số phần tử trong một request không ngăn người dùng gửi nhiều request liên tiếp. Kết hợp rate limit theo actor, API key, tenant hoặc địa chỉ mạng phù hợp với mô hình tin cậy. Quota nghiệp vụ có thể giới hạn tổng số record được tạo, export hoặc xử lý trong một khoảng thời gian. Rate limit bảo vệ năng lực dịch vụ; quota bảo vệ tài nguyên và quyền sử dụng theo hợp đồng.

## 9. Phản hồi khi vượt giới hạn

Khi payload vượt giới hạn, ứng dụng nên từ chối sớm bằng lỗi nhất quán và không thực hiện một phần thao tác. Phản hồi có thể chỉ ra loại giới hạn bị vi phạm, ví dụ array vượt số phần tử tối đa hoặc payload quá sâu, nhưng không cần tiết lộ cấu hình nội bộ chi tiết nếu điều đó hỗ trợ dò tìm giới hạn bảo vệ.

Với API, chọn status code theo hợp đồng và loại lỗi. Có thể dùng 413 cho payload quá lớn, 400 hoặc 422 cho cấu trúc/schema không hợp lệ tùy quy ước API. Không trả stack trace, tên thư viện parser, đường dẫn file nội bộ hoặc toàn bộ payload bị từ chối.

Log cần có cấu trúc, giới hạn kích thước và tránh ghi nội dung nhạy cảm. Ghi endpoint, correlation ID, actor đã xác minh nếu có, loại giới hạn, số lượng quan sát được và kết quả từ chối. Không log toàn bộ array/object vượt giới hạn vì chính log có thể trở thành nơi tiêu tốn tài nguyên hoặc rò rỉ dữ liệu. Áp dụng rate limit cho log lỗi lặp lại.

Nếu xử lý batch theo từng phần, phải ghi rõ item nào đã thành công, item nào thất bại và cách retry an toàn. Không trả lỗi chung sau khi đã cập nhật một phần mà không cung cấp cơ chế đối soát hoặc idempotency.

## 10. Kiểm thử giới hạn array và object

Kiểm thử phải bao gồm cả trường hợp ở ngay dưới, đúng bằng và ngay trên giới hạn. Kiểm tra riêng từng collection và tổng payload:

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Array count | 0, 1, max - 1, max, max + 1 phần tử. | Chấp nhận đúng miền; từ chối vượt giới hạn. |
| Object properties | Object rỗng, đúng max key, max + 1 key. | Số property được đếm đúng theo schema. |
| Tổng node | Nhiều object/array nhỏ cộng lại vượt max node. | Payload bị từ chối dù từng collection riêng lẻ hợp lệ. |
| Depth | Cấu trúc đúng max depth và sâu hơn một tầng. | Không tràn stack; từ chối khi vượt ngưỡng. |
| Key/string length | Key hoặc value dài hơn giới hạn. | Từ chối trước khi xử lý nghiệp vụ. |
| Duplicate items | ID lặp trong array. | Hành vi đúng chính sách: reject, deduplicate có thông báo hoặc xử lý lặp có chủ đích. |
| Dynamic keys | Nhiều khóa lạ, khóa đặc biệt hoặc namespace không hợp lệ. | Không ghi đè trường nội bộ; không gây prototype pollution. |
| Parser limits | JSON/XML lồng sâu hoặc có nhiều token. | Parser dừng an toàn khi vượt giới hạn. |
| Compressed input | Archive nhỏ nhưng giải nén rất lớn hoặc có quá nhiều entry. | Bị giới hạn theo kích thước và số entry sau giải nén. |
| Downstream cost | Mỗi item tạo truy vấn, message hoặc request ngoài. | Batch/concurrency/quota được áp dụng; không tạo tác vụ vô hạn. |
| Repeated requests | Nhiều request tối đa được gửi liên tục. | Rate limit và quota hoạt động theo chính sách. |
| Failure atomicity | Payload có item lỗi ở giữa batch. | Không có cập nhật một phần ngoài hợp đồng; kết quả và retry rõ ràng. |

Ngoài unit test cho validator, cần integration test với parser và gateway thật để xác minh giới hạn được áp dụng trước khi tiêu tốn tài nguyên lớn. Đo thời gian và bộ nhớ với payload sát ngưỡng để biết giới hạn có phù hợp. Kiểm tra cả đường vào thay thế như import, webhook, queue và công cụ quản trị.

## 11. Checklist thiết kế và review

1. Endpoint nhận những collection nào, và mỗi array/object có giới hạn cục bộ chưa?
2. Toàn payload có giới hạn tổng node, tổng property, depth, key length và string length chưa?
3. Giới hạn byte được áp dụng trước khi đọc hoặc parse toàn bộ body chưa?
4. Parser có hỗ trợ giới hạn token/depth/collection hoặc streaming để dừng sớm không?
5. Chính sách xử lý duplicate item và duplicate object key đã rõ chưa?
6. Object có khóa động được allowlist namespace và bảo vệ khỏi mass assignment/prototype pollution chưa?
7. Mỗi phần tử có tạo truy vấn, message, job hoặc lời gọi dịch vụ ngoài không; chi phí đó có ngân sách không?
8. Batch lớn có pagination, concurrency limit, rate limit và quota phù hợp không?
9. File, archive, XML, CSV và message queue có boundary riêng với giới hạn tương ứng không?
10. Khi vượt giới hạn, ứng dụng có từ chối an toàn, tránh side effect một phần và log có giới hạn không?
11. Kiểm thử có bao gồm max - 1, max, max + 1, nesting, tổng node, payload nén và nhiều request liên tiếp không?

Giới hạn số phần tử chỉ có ý nghĩa khi được thiết kế cùng giới hạn byte, độ sâu, tổng node và chi phí xử lý phía sau. Boundary cần chặn payload quá lớn hoặc cấu trúc bất thường trước khi xử lý sâu; business layer tiếp tục kiểm tra quyền và quy tắc cho từng thao tác. Khi các giới hạn được công bố, thực thi nhất quán và kiểm thử tại mọi đường tiếp nhận, array và object từ nguồn không tin cậy sẽ không thể tùy ý biến thành tải xử lý vượt ngân sách của ứng dụng.
