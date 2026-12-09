# Biểu diễn khóa, giá trị null và dữ liệu tùy chọn

Một bản ghi lưu trong tệp thường gồm nhiều trường có tên và giá trị. Ví dụ, bản ghi khách hàng có thể có mã định danh, tên hiển thị, địa chỉ email và số điện thoại. Để ghi rồi đọc lại bản ghi một cách nhất quán, ứng dụng phải quy định khóa nào nhận diện trường, khóa có được phép lặp hay không, và một trường không có giá trị được biểu diễn như thế nào.

Ba trạng thái thường bị nhầm lẫn là **trường không xuất hiện**, **trường có giá trị null** và **trường có giá trị rỗng**. Chúng có thể mang ý nghĩa nghiệp vụ khác nhau. Nếu định dạng không phân biệt được các trạng thái này, ứng dụng có thể vô tình xóa dữ liệu, áp dụng giá trị mặc định sai hoặc ghi đè một thông tin mà người dùng không định thay đổi.

Trong hệ thống lưu trữ dữ liệu bền vững bằng tệp, quy ước khóa và giá trị phải ổn định qua nhiều lần chạy, nhiều phiên bản ứng dụng và các lần backup/restore. Bài học này trình bày cách thiết kế các quy ước đó bằng Java, đồng thời liên hệ với những định dạng phổ biến như JSON, Java Properties và bản ghi nhị phân.

Sau bài học, người học có thể:

- Phân biệt khóa định danh bản ghi với khóa tên trường.
- Thiết kế khóa ổn định, duy nhất, có quy tắc chuẩn hóa và kiểm tra rõ ràng.
- Phân biệt trường vắng mặt, null, chuỗi rỗng, giá trị mặc định và tập hợp rỗng.
- Chọn cách biểu diễn dữ liệu tùy chọn trong Java và định dạng tệp.
- Xử lý khóa trùng, giá trị không hợp lệ và dữ liệu cũ thiếu trường.
- Thiết kế cập nhật từng phần sao cho trạng thái “không đổi” khác với “xóa giá trị”.

## 1. Khóa và giá trị trong một bản ghi

Một cấu trúc khóa-giá trị (key-value) ghép một khóa với một giá trị. Khóa dùng để xác định mục dữ liệu; giá trị chứa nội dung tương ứng. Ví dụ:

    id=customer-001
    name=Nguyen An
    email=an@example.test
    active=true

Trong ví dụ, `name`, `email` và `active` là khóa tên trường; các chuỗi theo sau dấu `=` là giá trị. `customer-001` là giá trị của trường `id`, có thể đóng vai trò định danh bản ghi.

Cần phân biệt hai loại khóa:

- **Khóa định danh bản ghi:** xác định một bản ghi cụ thể trong tập dữ liệu, ví dụ `customer-001`.
- **Khóa tên trường:** xác định một thuộc tính trong bản ghi, ví dụ `email` hoặc `createdAt`.

Hai loại khóa có phạm vi và quy tắc khác nhau. ID bản ghi thường phải duy nhất trong một kho hoặc một miền nghiệp vụ. Tên trường thường được định nghĩa bởi schema và phải ổn định giữa các phiên bản định dạng.

### 1.1. Khóa không phải là nhãn hiển thị

Không dùng tên hiển thị, nội dung người dùng có thể sửa hoặc vị trí tệp làm định danh lâu dài. Tên khách hàng có thể trùng, đổi cách viết hoặc đổi theo ngôn ngữ. Đường dẫn tệp có thể thay đổi khi chuyển thư mục lưu trữ. Một ID ổn định giúp bản ghi vẫn được nhận diện sau khi tên hiển thị hoặc vị trí vật lý thay đổi.

Ví dụ, ID `customer-001` có thể được lưu tại `records/customer-001.json` hôm nay và tại một thư mục phân vùng khác sau này. Đường dẫn là vị trí lưu trữ; ID vẫn là định danh nghiệp vụ.

### 1.2. Khóa phải có phạm vi duy nhất

Khi thiết kế khóa, hãy xác định phạm vi mà khóa phải duy nhất:

- Duy nhất trong một tệp.
- Duy nhất trong một thư mục.
- Duy nhất trong toàn bộ kho dữ liệu.
- Duy nhất trong một tenant, tài khoản hoặc miền nghiệp vụ.

Nếu ID chỉ duy nhất trong một tenant, khóa kết hợp có thể là cặp `(tenantId, recordId)`. Định dạng cần lưu đủ thông tin để phân biệt hai bản ghi cùng `recordId` ở hai tenant khác nhau.

Không giả định một giá trị có vẻ duy nhất trong một ví dụ sẽ duy nhất khi dữ liệu tăng lên. Quy tắc tạo ID cần được xác định rõ, ví dụ UUID, số thứ tự có phạm vi hoặc mã do hệ thống nghiệp vụ cấp.

## 2. Thiết kế khóa ổn định

Một khóa tốt cần có quy tắc tạo, kiểm tra, lưu và so sánh nhất quán. Những câu hỏi sau cần được trả lời trước khi định dạng được sử dụng lâu dài:

- Khóa có bắt buộc không?
- Khóa có phân biệt chữ hoa và chữ thường không?
- Có cho phép khoảng trắng đầu/cuối không?
- Có cho phép Unicode không, và nếu có thì chuẩn hóa theo dạng nào?
- Có giới hạn độ dài hoặc tập ký tự không?
- Khóa có được phép thay đổi sau khi bản ghi được tạo không?
- Hai khóa được coi là giống nhau theo so sánh chuỗi hay theo dạng chuẩn hóa?

### 2.1. Tính duy nhất và tính bất biến

Khóa định danh nên được tạo một lần và giữ ổn định trong vòng đời bản ghi. Không nên đổi ID chỉ vì người dùng sửa tên hoặc địa chỉ email. Nếu một bản ghi bị xóa rồi tạo lại, nghiệp vụ cần quyết định có tái sử dụng ID cũ hay cấp ID mới.

Khóa trường cũng nên ổn định. Ví dụ, nếu schema đã công bố `createdAt`, không nên đổi tên thành `creationDate` mà không có kế hoạch tương thích. Khi cần đổi tên, có thể hỗ trợ đọc cả tên cũ lẫn tên mới trong một giai đoạn, sau đó ghi theo tên chuẩn mới.

### 2.2. Phân biệt hoa thường

`Email`, `email` và `EMAIL` có thể được xem là ba khóa khác nhau hoặc cùng một khóa tùy định dạng. Hãy chọn một quy tắc và áp dụng ở cả lúc ghi lẫn lúc đọc.

Nếu khóa không phân biệt hoa thường, cần chuẩn hóa trước khi kiểm tra trùng. Với quy tắc ASCII, có thể chuyển về chữ thường bằng `Locale.ROOT`:

    String canonical = rawKey.toLowerCase(Locale.ROOT);

Không dùng locale mặc định của máy để chuẩn hóa khóa lưu trữ. Kết quả có thể khác nhau theo ngôn ngữ hệ thống. Nếu khóa có Unicode, cần quy định thêm dạng chuẩn Unicode và cách xử lý các trường hợp gấp chữ (case folding) nếu nghiệp vụ yêu cầu so sánh không phân biệt hoa thường.

### 2.3. Chuẩn hóa Unicode và khoảng trắng

Hai chuỗi Unicode có thể nhìn giống nhau nhưng có cách mã hóa khác nhau. Ví dụ, một ký tự có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng chữ cái cộng dấu kết hợp. Nếu khóa hỗ trợ Unicode, định dạng nên chọn dạng chuẩn như NFC và yêu cầu mọi bên áp dụng cùng quy tắc.

Không tự ý `trim()` mọi khóa. Khoảng trắng có thể là một phần hợp lệ của dữ liệu trong một số miền. Nếu quy tắc nghiệp vụ không cho phép khoảng trắng đầu/cuối, hãy từ chối hoặc chuẩn hóa theo hợp đồng đã công bố, đồng thời phát hiện trường hợp hai giá trị khác nhau bị nhập về cùng một khóa.

Ví dụ về chuẩn hóa NFC:

    String normalized = Normalizer.normalize(
        rawKey,
        Normalizer.Form.NFC
    );

Chuẩn hóa có thể làm hai chuỗi đầu vào trở thành cùng một khóa. Vì vậy, sau khi chuẩn hóa vẫn phải kiểm tra trùng lặp.

### 2.4. Giới hạn và tập ký tự

Định dạng nên giới hạn độ dài khóa để ngăn dữ liệu lỗi hoặc đầu vào không tin cậy làm tăng bất thường kích thước tệp và chi phí xử lý. Nếu khóa được dùng trong tên tệp, cần áp dụng quy tắc chặt hơn vì hệ điều hành có ký tự phân cách, tên dành riêng và quy tắc riêng.

Một quy tắc ID đơn giản có thể chỉ cho phép chữ cái ASCII, chữ số và dấu gạch nối:

    private static final Pattern RECORD_ID =
        Pattern.compile("[A-Za-z0-9-]{1,64}");

    static void validateRecordId(String id) {
        if (id == null || !RECORD_ID.matcher(id).matches()) {
            throw new IllegalArgumentException("Record ID không hợp lệ");
        }
    }

Đây chỉ là một ví dụ. Định dạng ID thực tế phải theo yêu cầu nghiệp vụ. Nếu cần hỗ trợ Unicode hoặc ký tự khác, hãy định nghĩa rõ encoding và cách chuẩn hóa.

### 2.5. Không dùng khóa tùy ý làm đường dẫn tệp

Ghép trực tiếp khóa do người dùng cung cấp vào đường dẫn có thể tạo ra lỗi path traversal, ghi nhầm vùng lưu trữ hoặc xung đột tên. Ví dụ, một khóa chứa `../` có thể làm đường dẫn thoát khỏi thư mục gốc nếu không được kiểm tra.

Thiết kế an toàn hơn:

1. Xác thực ID theo một định dạng giới hạn.
2. Chuyển ID thành tên tệp bằng một quy tắc xác định, hoặc dùng hash nếu khóa có thể chứa dữ liệu nhạy cảm hay ký tự không phù hợp.
3. Phân giải đường dẫn từ thư mục gốc đã cấu hình.
4. Chuẩn hóa và kiểm tra đường dẫn vẫn nằm trong vùng lưu trữ cho phép.
5. Giữ ID gốc trong nội dung bản ghi để xác minh khi đọc.

Không nên dùng đường dẫn vật lý làm khóa nghiệp vụ. Tên tệp có thể được thay đổi để phục vụ phân vùng hoặc di chuyển dữ liệu.

## 3. Khóa trùng và cách xử lý

Một bản ghi hoặc tệp có thể chứa cùng một khóa nhiều lần do lỗi ghi, dữ liệu nhập sai hoặc cách nối bản ghi không đúng. Định dạng cần quy định bên đọc sẽ làm gì khi gặp khóa trùng.

Các chính sách có thể có:

- **Từ chối:** xem dữ liệu là không hợp lệ và báo lỗi.
- **Giữ lần xuất hiện đầu:** các giá trị sau bị bỏ qua.
- **Giữ lần xuất hiện cuối:** giá trị sau ghi đè giá trị trước.
- **Gom nhóm:** chỉ áp dụng nếu schema cho phép một khóa có nhiều giá trị.

Đối với trường đơn trong một bản ghi, từ chối khóa trùng thường là lựa chọn dễ kiểm soát nhất. Chính sách “lần cuối thắng” có thể che giấu lỗi dữ liệu và khiến kết quả phụ thuộc thứ tự đọc.

Nếu dùng `Map`, cần nhớ rằng `put` với khóa đã tồn tại sẽ thay thế giá trị cũ. Nếu muốn phát hiện trùng:

    if (fields.containsKey(key)) {
        throw new IOException("Khóa bị lặp: " + key);
    }
    fields.put(key, value);

Với JSON, một object có tên thành viên trùng lặp có thể được các parser xử lý khác nhau. Một số parser giữ giá trị cuối, một số có chế độ báo lỗi hoặc giữ cấu trúc khác. Nếu định dạng yêu cầu khóa duy nhất, nên cấu hình parser để từ chối duplicate key hoặc kiểm tra ở tầng đọc trước khi chuyển sang `Map`.

## 4. Phân biệt absent, null và giá trị rỗng

Đây là điểm quan trọng nhất khi biểu diễn dữ liệu tùy chọn. Một trường có thể ở nhiều trạng thái khác nhau:

| Trạng thái | Ví dụ | Ý nghĩa có thể có |
| --- | --- | --- |
| Không xuất hiện (absent) | Không có khóa `email` | Không được cung cấp, chưa biết hoặc không áp dụng theo schema |
| Null tường minh | `"email": null` | Có trường này nhưng hiện không có giá trị |
| Chuỗi rỗng | `"email": ""` | Giá trị là chuỗi có độ dài bằng 0 |
| Chuỗi có nội dung | `"email": "a@example.test"` | Có giá trị cụ thể |
| Giá trị mặc định | `"active": false` | Trường có giá trị false; không đồng nghĩa absent |
| Tập hợp rỗng | `"tags": []` | Đã có tập hợp nhưng hiện không chứa phần tử |

Các trạng thái này không thể thay thế lẫn nhau nếu nghiệp vụ gán ý nghĩa khác nhau.

### 4.1. Absent không đồng nghĩa với null

Absent nghĩa là khóa không có mặt trong bản ghi. Null nghĩa là khóa có mặt và giá trị được biểu diễn rõ là null. Ví dụ:

    {
      "id": "customer-001"
    }

và:

    {
      "id": "customer-001",
      "email": null
    }

Hai object có trạng thái khác nhau. Object đầu tiên không đưa ra thông tin về `email`; object thứ hai nói rõ `email` hiện không có giá trị theo quy ước của schema.

Một ứng dụng có thể quy định absent nghĩa là “dữ liệu chưa từng được cung cấp”, còn null nghĩa là “người dùng đã xóa giá trị”. Một ứng dụng khác có thể quy định absent nghĩa là “dùng mặc định”. Điều quan trọng là phải mô tả ý nghĩa và áp dụng nhất quán.

### 4.2. Null không đồng nghĩa với chuỗi "null"

Trong JSON, `null` là một literal có kiểu riêng:

    {"email": null}

Chuỗi `"null"` là văn bản gồm bốn ký tự:

    {"email": "null"}

Hai giá trị này khác nhau. Không nên dùng chuỗi `"null"` làm quy ước ngầm cho giá trị không có, vì người dùng có thể nhập chính chuỗi đó như dữ liệu hợp lệ.

### 4.3. Chuỗi rỗng khác với null

Chuỗi rỗng là một giá trị chuỗi hợp lệ có độ dài bằng không:

    {"middleName": ""}

Null có nghĩa là không có giá trị theo schema:

    {"middleName": null}

Nếu trường tên đệm là tùy chọn, nghiệp vụ cần quyết định chuỗi rỗng có được chấp nhận không. Nếu không, bên ghi nên từ chối hoặc chuẩn hóa theo quy tắc rõ ràng, không tự động biến mọi chuỗi rỗng thành null.

### 4.4. Zero, false và tập hợp rỗng là giá trị

Các giá trị `0`, `false`, `[]` và `{}` thường là những giá trị hợp lệ, không phải dấu hiệu cho biết trường bị thiếu.

Ví dụ:

    {
      "retryCount": 0,
      "active": false,
      "tags": []
    }

Nếu dùng phép kiểm tra kiểu “giá trị false thì xem như chưa có”, ứng dụng sẽ làm mất thông tin. Hãy kiểm tra sự hiện diện của khóa riêng với việc đọc giá trị.

### 4.5. Không biết, không áp dụng và đã xóa

Trong nghiệp vụ phức tạp, một trường không có giá trị có thể mang nhiều ý nghĩa:

- Chưa biết: dữ liệu chưa được thu thập.
- Không áp dụng: trường không phù hợp với bản ghi này.
- Đã xóa: trước đây có giá trị nhưng người dùng chủ động xóa.
- Không được cung cấp: nguồn gửi không có trường này.

Không nên gộp tất cả các ý nghĩa vào một giá trị null nếu ứng dụng cần phân biệt chúng. Có thể dùng trạng thái riêng, mã lý do hoặc một cấu trúc kiểu tagged union.

## 5. Biểu diễn dữ liệu tùy chọn trong Java

### 5.1. Tham chiếu có thể null

Trong Java, biến tham chiếu có thể nhận `null`. Cách này đơn giản nhưng chỉ biểu diễn được hai trạng thái ở mức biến: có tham chiếu hoặc null. Nó không tự phân biệt trường không xuất hiện trong dữ liệu đầu vào với trường có null tường minh.

Ví dụ:

    String email = null;

Nếu bộ giải mã gán `null` cho cả trường absent và trường null, thông tin về sự khác nhau đã bị mất. Khi cần phân biệt, bộ giải mã phải kiểm tra sự hiện diện của khóa trước khi lấy giá trị.

### 5.2. Map và containsKey

Một `Map` có thể giúp biểu diễn object khóa-giá trị. Với `HashMap`, giá trị null được phép, nên `get` một mình không đủ phân biệt khóa vắng mặt với khóa có giá trị null:

    Map<String, String> fields = new HashMap<>();
    fields.put("email", null);

    String email = fields.get("email"); // null
    boolean present = fields.containsKey("email"); // true

    String phone = fields.get("phone"); // null
    boolean phonePresent = fields.containsKey("phone"); // false

Trong ví dụ, `email` hiện diện với giá trị null; `phone` không hiện diện. Luôn dùng `containsKey` khi sự khác nhau này có ý nghĩa.

Không phải mọi loại `Map` đều cho phép null. Ví dụ `Map.of` và `ConcurrentHashMap` từ chối khóa hoặc giá trị null. Không dựa vào hành vi của một implementation cụ thể mà không ghi rõ hợp đồng dữ liệu.

### 5.3. Optional cho kết quả có thể vắng mặt

`Optional<T>` thường hữu ích ở ranh giới API, nhất là khi một phương thức có thể không tìm thấy giá trị:

    Optional<Customer> findCustomer(String id);

Người gọi phải xử lý trường hợp không có kết quả thay vì vô tình dùng một tham chiếu null.

Tuy nhiên, `Optional.empty()` chỉ biểu diễn một trạng thái “không có giá trị”. Nó không tự phân biệt absent, null tường minh, không áp dụng hay đã xóa. Nếu định dạng cần các trạng thái riêng, phải dùng kiểu dữ liệu biểu diễn chúng rõ ràng.

Không giả định mọi thư viện serialize đều ánh xạ `Optional` giống nhau. Hãy kiểm tra cấu hình và hợp đồng của serializer đang dùng, hoặc chuyển sang DTO có quy tắc biểu diễn tường minh trước khi ghi.

### 5.4. Dùng kiểu trạng thái cho trường có nhiều ý nghĩa

Khi cần phân biệt absent, null và value, có thể mô hình hóa trạng thái thay vì chỉ dùng một tham chiếu nullable:

    enum FieldState {
        ABSENT,
        NULL_VALUE,
        VALUE
    }

    record FieldValue<T>(FieldState state, T value) {
        FieldValue {
            Objects.requireNonNull(state);
            if (state == FieldState.VALUE && value == null) {
                throw new IllegalArgumentException(
                    "VALUE phải có nội dung"
                );
            }
            if (state != FieldState.VALUE && value != null) {
                throw new IllegalArgumentException(
                    "Chỉ VALUE mới được mang nội dung"
                );
            }
        }
    }

Ví dụ tạo trạng thái:

    FieldValue<String> missing =
        new FieldValue<>(FieldState.ABSENT, null);
    FieldValue<String> cleared =
        new FieldValue<>(FieldState.NULL_VALUE, null);
    FieldValue<String> supplied =
        new FieldValue<>(FieldState.VALUE, "a@example.test");

Kiểu này làm cho ý nghĩa được thể hiện trong mã. Có thể bổ sung factory method như `absent()`, `nullValue()` và `of(value)` để tránh truyền nhầm cặp trạng thái/giá trị.

### 5.5. Phân biệt không đổi với xóa trong cập nhật từng phần

Một yêu cầu cập nhật có thể cần ba hành động:

- Giữ nguyên giá trị đang lưu.
- Gán giá trị mới.
- Xóa giá trị hiện tại.

Nếu cả “không gửi trường” và “gửi null” đều được giải mã thành Java `null`, ứng dụng không thể biết nên giữ hay xóa dữ liệu.

Có thể mô hình hóa riêng thao tác cập nhật:

    enum UpdateKind {
        UNCHANGED,
        SET,
        CLEAR
    }

    record FieldUpdate<T>(UpdateKind kind, T value) {
        FieldUpdate {
            Objects.requireNonNull(kind);
            if (kind == UpdateKind.SET && value == null) {
                throw new IllegalArgumentException(
                    "SET cần giá trị khác null"
                );
            }
            if (kind != UpdateKind.SET && value != null) {
                throw new IllegalArgumentException(
                    "Chỉ SET mới mang giá trị"
                );
            }
        }
    }

Đây là mô hình cho lệnh cập nhật, không nhất thiết là mô hình lưu trữ lâu dài. Khi áp dụng, `UNCHANGED` không ghi đè trường đang có; `SET` thay giá trị; `CLEAR` xóa hoặc đặt null theo quy tắc schema.

## 6. Biểu diễn trong JSON

JSON hỗ trợ object với tên thành viên là chuỗi, giá trị có thể là string, number, boolean, null, array hoặc object. Vì vậy, JSON có thể biểu diễn riêng trường absent và trường null:

    {
      "id": "customer-001",
      "email": null,
      "middleName": "",
      "active": false,
      "tags": []
    }

Trong ví dụ:

- `id` có giá trị chuỗi.
- `email` hiện diện và có giá trị null.
- `middleName` hiện diện với chuỗi rỗng.
- `active` có giá trị false.
- `tags` là mảng rỗng.
- Một trường như `phone` nếu không xuất hiện sẽ là absent.

### 6.1. Quy định ý nghĩa trường absent

Một schema nên nói rõ từng trường có bắt buộc hay không và absent mang ý nghĩa gì. Ví dụ:

| Trường | Bắt buộc? | Null được phép? | Khi absent |
| --- | --- | --- | --- |
| `id` | Có | Không | Bản ghi không hợp lệ |
| `email` | Không | Có | Chưa được cung cấp |
| `middleName` | Không | Không | Không có tên đệm được khai báo |
| `active` | Không | Không | Dùng mặc định `true` khi đọc dữ liệu version cũ |
| `tags` | Không | Không | Xem như danh sách rỗng theo schema |

Đây là quy tắc minh họa. Không áp dụng một ý nghĩa mặc định cho mọi trường. Nếu `active` absent nghĩa là true trong schema cũ, còn null không được phép, bên đọc phải xử lý hai trường hợp khác nhau.

### 6.2. Không dùng duplicate key

Một object JSON nên có tên thành viên duy nhất. Ví dụ sau không phù hợp với schema yêu cầu khóa duy nhất:

    {
      "email": "first@example.test",
      "email": "second@example.test"
    }

Không dựa vào việc parser sẽ chọn giá trị đầu hay cuối. Bên ghi phải tránh tạo duplicate key; bên đọc dữ liệu không tin cậy nên từ chối object có tên trùng nếu parser hỗ trợ chế độ đó.

### 6.3. Null có được phép theo từng trường

Việc JSON hỗ trợ literal null không có nghĩa mọi trường đều được phép nhận null. Schema cần quy định:

- Trường bắt buộc và không nullable.
- Trường tùy chọn, absent được phép nhưng null bị từ chối.
- Trường nullable, null tường minh được phép.
- Trường tùy chọn và nullable, cả absent lẫn null đều có ý nghĩa được định nghĩa.

Bên đọc phải kiểm tra loại giá trị. Ví dụ, một trường `amount` có thể bắt buộc là số; nếu nhận null hoặc chuỗi, dữ liệu cần bị từ chối thay vì tự chuyển thành zero.

## 7. Biểu diễn trong Java Properties

`java.util.Properties` phù hợp với cấu hình dạng chuỗi khóa-giá trị. Nó không có kiểu null riêng và chỉ lưu khóa cùng giá trị dạng chuỗi qua các phương thức `setProperty`/`getProperty`.

Ví dụ:

    Properties properties = new Properties();
    properties.setProperty("record.email", "");
    properties.setProperty("record.active", "false");

    boolean hasEmail = properties.containsKey("record.email");
    String email = properties.getProperty("record.email");

    boolean hasPhone = properties.containsKey("record.phone");
    String phone = properties.getProperty("record.phone");

Ở đây, `record.email` có mặt với giá trị chuỗi rỗng. `record.phone` vắng mặt. `getProperty` trả null khi không tìm thấy thuộc tính, còn giá trị rỗng vẫn là một chuỗi hợp lệ.

### 7.1. Chuỗi "null" chỉ là văn bản

Nếu ghi:

    properties.setProperty("record.email", "null");

thì giá trị nhận được là bốn ký tự `null`, không phải một null value. Nếu cần biểu diễn null, phải định nghĩa quy ước riêng, chẳng hạn một thuộc tính trạng thái:

    record.email.state=NULL

hoặc dùng một định dạng có null native như JSON. Không dùng sentinel `"null"` nếu người dùng có thể nhập đúng chuỗi đó mà không có cơ chế escaping hoặc phân biệt trạng thái.

### 7.2. containsKey và defaults

`Properties` có thể được tạo với một `defaults` object. `getProperty` có thể trả giá trị từ defaults nếu khóa không có trong bảng hiện tại, trong khi `containsKey` kiểm tra khóa được lưu trực tiếp trong object hiện tại.

Nếu cần biết người dùng đã khai báo khóa trong tệp cấu hình hiện tại hay chưa, hãy hiểu rõ sự khác nhau giữa giá trị kế thừa từ defaults và giá trị được ghi trực tiếp. Đừng coi kết quả `getProperty` khác null luôn có nghĩa khóa xuất hiện trong tệp hiện tại.

## 8. Biểu diễn trong định dạng nhị phân

Trong bản ghi nhị phân, mỗi trường thường được biểu diễn bằng mã trường, trạng thái, độ dài và payload. Có thể chọn một trong hai thiết kế:

- Trường absent được bỏ hoàn toàn khỏi bản ghi; trường null có entry riêng với trạng thái NULL.
- Mọi trường đều có mặt trong một schema cố định và có byte trạng thái để phân biệt null với value.

Ví dụ định dạng TLV (type/tag, length, value) có thể quy định:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Tag | Mã trường | `0x0002` là email |
| State | Trạng thái trường | `0` là null, `1` là value |
| Length | Số byte payload | `12` |
| Value | Byte của giá trị | Byte UTF-8 của email |

Trong thiết kế này, absent nghĩa là không có entry mang tag email; null nghĩa là có entry với state `0` và không có payload; value nghĩa là có entry state `1`, length hợp lệ và payload tương ứng.

Nếu dùng một byte sentinel như `0xFF` để chỉ null trong một trường byte, phải bảo đảm `0xFF` không phải giá trị hợp lệ hoặc có cách escape. Một marker trạng thái riêng thường rõ ràng và dễ mở rộng hơn.

Với trường độ dài biến đổi, luôn kiểm tra length trước khi cấp phát hoặc đọc payload. Không tin giá trị length lấy từ tệp nếu tệp có thể bị hỏng hoặc đến từ nguồn không tin cậy.

## 9. Giá trị mặc định và tiến hóa schema

Khi schema thay đổi, bản ghi cũ có thể không chứa trường mới. Bên đọc phải có quy tắc tương thích để diễn giải dữ liệu đó.

Ví dụ, version 1 không có trường `active`; version 2 bổ sung `active`:

| Trạng thái khi đọc | Quy tắc schema ví dụ |
| --- | --- |
| Trường absent trong version 1 | Gán mặc định `true` |
| Trường `active: true` trong version 2 | Hoạt động |
| Trường `active: false` trong version 2 | Tạm ngưng |
| Trường `active: null` | Không hợp lệ |

Giá trị mặc định là quy tắc diễn giải, không nhất thiết phải ghi ngược vào tệp ngay khi đọc. Nếu muốn chuẩn hóa dữ liệu cũ, hãy thực hiện migration có kiểm soát và bảo đảm có thể phục hồi khi migration bị gián đoạn.

### 9.1. Không thay đổi ý nghĩa của absent tùy tiện

Nếu version 1 quy định absent nghĩa là `true`, không nên để version 3 diễn giải cùng dữ liệu cũ thành `false` mà không có version hoặc migration phân biệt. Nếu không, cùng một tệp có thể cho kết quả nghiệp vụ khác nhau tùy phiên bản ứng dụng.

### 9.2. Phân biệt default với null

Giả sử trường `retryCount` có mặc định là `3`:

- Absent có thể có nghĩa là dùng giá trị mặc định `3`.
- Null có thể bị từ chối vì bộ đếm không thể không có giá trị.
- `0` là giá trị hợp lệ và có nghĩa không thử lại.

Không dùng `0` để thay cho absent nếu nghiệp vụ cần phân biệt “chưa cấu hình” với “đã cấu hình bằng zero”.

### 9.3. Lưu mặc định hay chỉ áp dụng khi đọc?

Có hai chiến lược:

- **Mặc định khi đọc:** giữ nguyên bản ghi cũ, áp dụng giá trị mặc định trong lớp chuyển đổi sang mô hình hiện tại.
- **Migration khi ghi:** đọc bản ghi cũ, bổ sung trường mới rồi ghi lại theo version mới.

Mặc định khi đọc ít rủi ro thay đổi dữ liệu hơn nhưng bộ đọc phải duy trì logic tương thích. Migration giúp dữ liệu đồng nhất hơn nhưng cần quy trình backup, ghi nguyên tử, kiểm tra version và xử lý sự cố giữa chừng.

## 10. Ví dụ mô hình hóa bản ghi khách hàng

Giả sử ứng dụng cần lưu khách hàng với các quy tắc:

- `id` bắt buộc, không null và duy nhất.
- `email` có thể absent nếu chưa được cung cấp.
- `email` có thể null tường minh khi người dùng đã xóa địa chỉ.
- `displayName` phải là chuỗi không rỗng nếu có mặt.
- `active` mặc định true khi absent trong dữ liệu cũ.

Một JSON hợp lệ có thể là:

    {
      "id": "customer-001",
      "email": null,
      "displayName": "Nguyen An",
      "active": true
    }

Một JSON khác, trong đó email chưa được cung cấp:

    {
      "id": "customer-002",
      "displayName": "Tran Binh"
    }

Hai bản ghi không mang cùng ý nghĩa đối với email. Nếu bộ giải mã chỉ dùng một trường `String email` có thể null mà không kiểm tra sự hiện diện của khóa, sự khác nhau này sẽ biến mất.

### 10.1. Kiểm tra khóa bắt buộc

    static String requireNonBlank(Map<String, Object> fields, String key)
            throws IOException {
        if (!fields.containsKey(key)) {
            throw new IOException("Thiếu trường bắt buộc: " + key);
        }

        Object value = fields.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IOException("Trường không hợp lệ: " + key);
        }
        return text;
    }

Đoạn mã dùng pattern matching cho `instanceof`, phù hợp Java 16 trở lên. Với phiên bản cũ hơn, có thể kiểm tra kiểu rồi ép kiểu trong một bước riêng.

### 10.2. Đọc trường tùy chọn có phân biệt null

    static FieldValue<String> readOptionalString(
            Map<String, Object> fields,
            String key) throws IOException {

        if (!fields.containsKey(key)) {
            return new FieldValue<>(FieldState.ABSENT, null);
        }

        Object value = fields.get(key);
        if (value == null) {
            return new FieldValue<>(FieldState.NULL_VALUE, null);
        }
        if (value instanceof String text) {
            return new FieldValue<>(FieldState.VALUE, text);
        }
        throw new IOException("Kiểu dữ liệu không hợp lệ cho " + key);
    }

Hàm trên giả định parser đã tạo `Map` mà không làm mất duplicate key. Nếu parser âm thầm ghi đè khóa trùng, cần cấu hình parser hoặc kiểm tra trước đó để phát hiện.

## 11. Quy tắc khi ghi và cập nhật bản ghi

Trước khi ghi một bản ghi, nên kiểm tra:

1. Khóa định danh bắt buộc có mặt và hợp lệ.
2. Không có khóa trùng sau khi chuẩn hóa.
3. Mỗi trường có đúng kiểu dữ liệu.
4. Trường null chỉ xuất hiện khi schema cho phép.
5. Độ dài chuỗi và payload nằm trong giới hạn.
6. Trạng thái absent được xử lý theo quy tắc schema, không tự thay bằng zero hoặc chuỗi rỗng.

Khi cập nhật, phải xác định yêu cầu là thay thế toàn bộ bản ghi hay cập nhật một phần:

- **Thay thế toàn bộ:** bản ghi mới mô tả đầy đủ trạng thái sau cập nhật; absent có thể mang nghĩa bỏ trường theo schema.
- **Cập nhật một phần:** absent thường có nghĩa giữ nguyên; null có thể có nghĩa xóa giá trị; value có nghĩa thay thế.

Không trộn hai chế độ trong cùng API mà không có quy tắc rõ ràng. Một lỗi phổ biến là nhận một object cập nhật thiếu trường rồi serialize lại như một bản ghi đầy đủ, khiến những trường không gửi lên bị mất.

Sau khi xác thực, dữ liệu nên được ghi theo quy trình an toàn của kho lưu trữ: tạo nội dung mới, ghi vào tệp tạm, kiểm tra lỗi, đồng bộ khi cần và thay thế tệp đích theo cơ chế được hỗ trợ. Quy tắc null/absent quyết định nội dung bản ghi; quy trình ghi nguyên tử bảo vệ việc thay thế nội dung đó khi có sự cố.

## 12. Kiểm thử quy tắc khóa và dữ liệu tùy chọn

Kiểm thử nên bao gồm cả giá trị hợp lệ, giá trị biên và dữ liệu không hợp lệ.

### 12.1. Kiểm thử khóa

- Khóa hợp lệ ở độ dài nhỏ nhất và lớn nhất.
- Khóa null, rỗng hoặc chỉ có khoảng trắng.
- Khóa chứa dấu phân cách đường dẫn hoặc ký tự bị cấm.
- Hai khóa khác hoa thường nhưng trùng sau canonicalization.
- Hai chuỗi Unicode nhìn giống nhau nhưng có cách mã hóa khác nhau.
- Khóa trùng trong cùng bản ghi hoặc trong phạm vi duy nhất đã định nghĩa.

### 12.2. Kiểm thử null và optional

- Trường absent.
- Trường hiện diện với null.
- Trường hiện diện với chuỗi rỗng.
- Trường hiện diện với chuỗi `"null"`.
- Trường hiện diện với zero hoặc false.
- Tập hợp rỗng và tập hợp absent.
- Trường bắt buộc bị thiếu hoặc null.
- Trường không nullable nhận null.

### 12.3. Kiểm thử round-trip

Với mỗi trạng thái hợp lệ, ghi bản ghi rồi đọc lại và so sánh cả giá trị lẫn trạng thái hiện diện. Không chỉ so sánh `get(key)` vì absent và null có thể cùng trả về null.

Một kiểm thử có thể xác minh riêng:

    assertFalse(decoded.containsKey("phone"));
    assertTrue(decoded.containsKey("email"));
    assertNull(decoded.get("email"));
    assertEquals("", decoded.get("middleName"));

Các assertion này minh họa ba trạng thái khác nhau: phone absent, email null và middleName là chuỗi rỗng.

### 12.4. Kiểm thử tương thích schema

Giữ lại các fixture của version cũ và xác minh bộ đọc hiện tại áp dụng đúng giá trị mặc định. Khi thay đổi quy tắc null hoặc absent, cần có fixture cho từng version để phát hiện thay đổi ý nghĩa ngoài dự kiến.

## 13. Nguyên tắc cần ghi nhớ

- Phân biệt ID bản ghi với tên trường; cả hai cần quy tắc duy nhất và ổn định theo phạm vi riêng.
- Định nghĩa rõ hoa thường, Unicode, khoảng trắng, độ dài và tập ký tự của khóa.
- Chuẩn hóa trước khi kiểm tra trùng, nhưng không chuẩn hóa ngầm ngoài hợp đồng.
- Không dùng khóa do người dùng cung cấp trực tiếp làm đường dẫn tệp.
- Từ chối khóa trùng nếu schema yêu cầu mỗi trường chỉ xuất hiện một lần.
- Phân biệt absent, null, chuỗi rỗng, zero, false và tập hợp rỗng.
- Trong `Map`, dùng `containsKey` để phân biệt absent với giá trị null.
- `Optional.empty()` không tự biểu diễn được mọi trạng thái nghiệp vụ của trường.
- `Properties` chỉ lưu giá trị chuỗi; chuỗi `"null"` không phải null value.
- Trong JSON, absent và null là hai trạng thái khác nhau; quy định nullability theo từng trường.
- Với bản ghi nhị phân, dùng trạng thái hoặc tag tường minh để phân biệt null với value.
- Quy định giá trị mặc định theo version và không âm thầm đổi ý nghĩa dữ liệu cũ.
- Phân biệt thay thế toàn bộ với cập nhật từng phần; absent trong hai chế độ có thể mang ý nghĩa khác nhau.
- Kiểm thử round-trip cả giá trị lẫn trạng thái hiện diện, cùng dữ liệu lỗi và khóa trùng.

Khi khóa và trạng thái tùy chọn được định nghĩa tường minh, bản ghi có thể được đọc lại nhất quán mà không làm mất ý nghĩa nghiệp vụ. Đây là nền tảng để định dạng tệp phát triển qua nhiều phiên bản, hỗ trợ cập nhật từng phần và bảo vệ dữ liệu khi backup hoặc khôi phục.
