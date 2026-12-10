# Đầu vào sai cú pháp khác với đầu vào đúng cú pháp nhưng sai nghĩa

Khi hệ thống nhận dữ liệu, nó cần xác định dữ liệu có được viết đúng định dạng hay không, có đúng cấu trúc và kiểu dữ liệu hay không, rồi mới đánh giá giá trị đó có hợp lệ theo miền và quy tắc nghiệp vụ hay không. Các bước này liên quan với nhau nhưng trả lời những câu hỏi khác nhau.

**Đầu vào sai cú pháp** không tuân theo cách biểu diễn hoặc ngữ pháp mà giao diện nhận vào yêu cầu. Ví dụ, một chuỗi JSON thiếu dấu ngoặc kép hoặc dấu phẩy có thể khiến bộ phân tích không đọc được. **Đầu vào đúng cú pháp nhưng sai nghĩa** có thể được phân tích thành công, nhưng giá trị hoặc quan hệ giữa các giá trị không hợp lệ. Ví dụ, JSON `{"quantity": -3}` đúng cú pháp JSON, nhưng số lượng âm có thể vi phạm quy tắc đơn hàng.

Phân biệt hai nhóm giúp thiết kế test chính xác, xác định đúng lớp gây lỗi và trả phản hồi phù hợp. Nếu chỉ kiểm tra dữ liệu có parse được hay không, hệ thống có thể chấp nhận giá trị vô nghĩa. Nếu gộp mọi lỗi vào một loại, người dùng và nhóm vận hành khó biết cần sửa định dạng, kiểu dữ liệu hay quy tắc nghiệp vụ.

Sau bài học, người học có thể:

- Phân biệt lỗi mã hóa/biểu diễn, lỗi cú pháp, lỗi cấu trúc/kiểu và lỗi ngữ nghĩa.
- Nhận diện dữ liệu đúng cú pháp nhưng không hợp lệ theo miền, quy tắc hoặc ngữ cảnh.
- Thiết kế test riêng cho từng lớp xác thực và cho dữ liệu đi qua nhiều lớp.
- Xử lý các trường hợp thiếu trường, null, rỗng, sai kiểu, sai miền và mâu thuẫn giữa các trường.
- Xác minh thông báo lỗi, trạng thái dữ liệu và việc không phát sinh tác động phụ.
- Duy trì kết quả mong đợi và khả năng truy vết từ hợp đồng dữ liệu đến test case.

## 1. Cú pháp và ngữ nghĩa trả lời hai câu hỏi khác nhau

### 1.1. Cú pháp là cách biểu diễn dữ liệu

Cú pháp (syntax) là tập quy tắc xác định dữ liệu được viết như thế nào để bộ phân tích có thể nhận diện cấu trúc. Cú pháp có thể quy định:

- Ký tự nào được phép xuất hiện và cách mã hóa.
- Dấu ngoặc, dấu phân cách và dấu trích dẫn phải đặt ở đâu.
- Tên trường và giá trị được viết theo cấu trúc nào.
- Thứ tự hoặc cách lồng các thành phần nếu định dạng quy định.
- Một token, biểu thức hoặc câu lệnh phải tuân theo ngữ pháp nào.

Ví dụ, JSON yêu cầu tên thuộc tính và chuỗi được đặt trong dấu ngoặc kép, các cặp thuộc tính được phân cách bằng dấu phẩy và đối tượng phải có ngoặc nhọn cân bằng.

```json
{
  "name": "An",
  "quantity": 2
}
```

Đây là JSON đúng cú pháp. Nếu thiếu dấu phẩy giữa hai thuộc tính, bộ phân tích JSON chuẩn sẽ báo lỗi cú pháp.

### 1.2. Ngữ nghĩa là ý nghĩa và tính hợp lệ của dữ liệu

Ngữ nghĩa (semantics) mô tả dữ liệu có ý nghĩa gì và có thỏa mãn quy tắc áp dụng hay không. Một dữ liệu có thể đúng cú pháp nhưng sai ngữ nghĩa vì:

- Giá trị nằm ngoài miền được phép.
- Ngày tháng không tồn tại trên lịch.
- Một mã tham chiếu không tồn tại.
- Hai trường mâu thuẫn nhau.
- Trạng thái hiện tại không cho phép hành động được yêu cầu.
- Người gửi không có quyền thực hiện hành động đó.
- Giá trị đúng định dạng nhưng không phù hợp với chính sách nghiệp vụ.

Ví dụ:

```json
{
  "name": "An",
  "quantity": -3
}
```

JSON trên được phân tích thành công. Tuy nhiên, nếu số lượng phải là số nguyên dương thì `-3` không hợp lệ theo miền nghiệp vụ.

### 1.3. Ví dụ so sánh nhanh

| Đầu vào | Cú pháp | Ngữ nghĩa/miền | Lý do |
|---|---|---|---|
| `{"quantity": 2}` | Đúng | Hợp lệ theo giả định số lượng dương | Cấu trúc đúng và giá trị được phép |
| `{"quantity": -3}` | Đúng | Không hợp lệ | Số lượng âm |
| `{"quantity": 0}` | Đúng | Không hợp lệ nếu tối thiểu là 1 | Đúng định dạng nhưng ngoài miền |
| `{"quantity": }` | Sai | Chưa thể đánh giá | Thiếu giá trị sau dấu hai chấm |
| `{"quantity": 2` | Sai | Chưa thể đánh giá | Thiếu dấu ngoặc đóng |
| `{"quantity": "two"}` | Đúng cú pháp JSON | Sai kiểu theo hợp đồng nếu cần số nguyên | JSON cho phép chuỗi, nhưng schema yêu cầu số |

Điểm quan trọng: một bộ phân tích cú pháp thường chỉ xác minh dữ liệu tuân theo ngữ pháp định dạng. Nó không thể tự biết số lượng âm có được phép trong nghiệp vụ hay một ngày giao hàng có trước ngày đặt hàng hay không.

## 2. Phân biệt các lớp kiểm tra đầu vào

Trong hệ thống thực tế, xác thực đầu vào thường gồm nhiều lớp. Tên gọi có thể khác giữa các công nghệ, nhưng việc phân tách trách nhiệm giúp tìm đúng nguyên nhân lỗi.

### 2.1. Lớp 1: mã hóa và truyền tải

Trước khi phân tích cú pháp, hệ thống phải nhận được byte và diễn giải chúng theo cách mã hóa, giao thức và kiểu nội dung đã thỏa thuận.

Ví dụ lỗi:

- Byte không hợp lệ theo encoding được công bố.
- Header `Content-Type` không phù hợp với nội dung gửi.
- Body bị cắt giữa chừng do kết nối gián đoạn.
- Dữ liệu vượt giới hạn truyền tải.
- Nội dung bị giải nén hoặc giải mã sai.

Đây không nhất thiết là lỗi ngữ pháp của JSON hoặc XML. Nếu byte không thể giải mã thành văn bản theo encoding yêu cầu, parser chưa có đầu vào văn bản hợp lệ để phân tích.

### 2.2. Lớp 2: cú pháp và ngữ pháp

Parser kiểm tra chuỗi hoặc token có tuân theo ngữ pháp của định dạng hay không.

Ví dụ:

- JSON thiếu dấu phẩy hoặc dấu ngoặc đóng.
- XML có thẻ mở nhưng không có thẻ đóng tương ứng.
- CSV có cấu trúc dấu ngoặc kép sai theo dialect được hỗ trợ.
- Biểu thức ngày giờ không khớp định dạng mà API yêu cầu.
- Câu truy vấn hoặc biểu thức không tuân theo ngữ pháp của ngôn ngữ.

Nếu parser không thể tạo cấu trúc dữ liệu, các bước kiểm tra miền và quy tắc phía sau không nên chạy trên một cấu trúc chưa được xác định.

### 2.3. Lớp 3: cấu trúc và kiểu dữ liệu

Sau khi parse, hệ thống kiểm tra cấu trúc có đúng hợp đồng không: trường bắt buộc có xuất hiện không, kiểu dữ liệu có đúng không, trường lạ có được phép không, mảng có đúng dạng phần tử không.

Ví dụ, JSON sau đúng cú pháp nhưng sai kiểu theo schema yêu cầu:

```json
{
  "quantity": "2"
}
```

Nếu hợp đồng yêu cầu `quantity` là số nguyên, chuỗi `"2"` không đúng kiểu. Hệ thống có thể từ chối hoặc chuyển đổi kiểu nếu hợp đồng quy định rõ. Không nên tự chuyển đổi ngầm chỉ vì chuỗi có vẻ chứa số.

### 2.4. Lớp 4: ngữ nghĩa, miền giá trị và quy tắc nghiệp vụ

Ở lớp này, dữ liệu đã có thể đọc được và có cấu trúc phù hợp, nhưng cần kiểm tra ý nghĩa:

- Số lượng phải lớn hơn 0.
- Ngày kết thúc không được trước ngày bắt đầu.
- Mã sản phẩm phải tồn tại và còn được bán.
- Tổng tiền phải phù hợp với chi tiết dòng hàng.
- Một trạng thái chỉ cho phép những hành động nhất định.
- Một tài khoản không được rút vượt số dư hoặc hạn mức.

Đây là nơi cần kết hợp dữ liệu đầu vào với trạng thái hiện tại, dữ liệu tham chiếu và quy tắc nghiệp vụ.

### 2.5. Lớp 5: ngữ cảnh, quyền và tính nhất quán

Một yêu cầu có thể đúng cú pháp, đúng kiểu và đúng miền dữ liệu nhưng vẫn không được phép trong ngữ cảnh hiện tại.

Ví dụ:

- Đơn hàng có trạng thái `SHIPPED` nhưng người dùng yêu cầu sửa địa chỉ giao hàng.
- Mã giảm giá còn hiệu lực nhưng đã hết lượt sử dụng.
- Người dùng gửi một mã tài khoản tồn tại nhưng không thuộc quyền truy cập của họ.
- Hai yêu cầu đồng thời cùng sử dụng một mã chỉ được dùng một lần.

Những trường hợp này thường cần kiểm tra trạng thái, dữ liệu hiện tại, quyền truy cập hoặc tính đồng thời. Không nên gọi tất cả là “sai cú pháp”; đầu vào có thể hoàn toàn hợp lệ về biểu diễn.

### 2.6. Bảng tổng hợp các lớp

| Lớp | Câu hỏi | Ví dụ lỗi | Cách kiểm tra |
|---|---|---|---|
| Truyền tải/mã hóa | Byte có nhận và giải mã được không? | Encoding sai, body bị cắt | Kiểm tra giao thức, encoding và tính toàn vẹn |
| Cú pháp | Dữ liệu có theo ngữ pháp không? | JSON thiếu dấu phẩy | Parser hoặc grammar validator |
| Cấu trúc/kiểu | Trường và kiểu có đúng hợp đồng không? | `quantity` là chuỗi thay vì số nguyên | Schema/type validation |
| Ngữ nghĩa/miền | Giá trị có ý nghĩa và nằm trong miền không? | Số lượng âm, ngày không tồn tại | Quy tắc miền, lịch và oracle |
| Ngữ cảnh/nghiệp vụ | Giá trị có được phép trong trạng thái hiện tại không? | Sửa đơn đã giao | Kiểm tra trạng thái, quyền và dữ liệu hiện hành |

Các lớp này không phải lúc nào cũng được triển khai thành năm module riêng. Chúng là cách phân tích để thiết kế test và định vị lỗi.

## 3. Ví dụ ngày tháng: đúng mẫu chưa chắc là ngày hợp lệ

Ngày tháng là ví dụ dễ thấy về khác biệt giữa cú pháp và ngữ nghĩa.

Giả sử API yêu cầu ngày theo định dạng `YYYY-MM-DD` và sử dụng lịch Gregory.

| Giá trị | Đúng mẫu ký tự? | Ngày tồn tại? | Kết luận |
|---|---|---|---|
| `2025-02-28` | Có | Có | Hợp lệ |
| `2025-02-30` | Có | Không | Đúng hình thức nhưng sai ngữ nghĩa lịch |
| `2024-02-29` | Có | Có | Hợp lệ vì năm nhuận |
| `2025-2-8` | Không nếu yêu cầu đúng hai chữ số tháng/ngày | Có thể diễn giải được | Sai định dạng theo hợp đồng |
| `2025/02/28` | Không | Có thể diễn giải theo định dạng khác | Sai định dạng nếu API chỉ nhận dấu gạch ngang |
| `2025-13-01` | Có | Không | Tháng nằm ngoài miền lịch |
| `2025-00-10` | Có | Không | Tháng 0 không tồn tại |

Một biểu thức chính quy có thể xác minh hình dạng `4 chữ số - 2 chữ số - 2 chữ số`, nhưng không đủ để xác minh ngày có tồn tại. Cần parser ngày hoặc thư viện lịch có kiểm tra nghiêm ngặt. Một số thư viện có thể tự chuẩn hóa ngày vượt giới hạn sang tháng tiếp theo; nếu hợp đồng yêu cầu từ chối ngày không tồn tại, cần kiểm tra hành vi đó.

### 3.1. Test case mẫu cho ngày

| ID | Đầu vào | Lớp cần kiểm tra | Kết quả mong đợi |
|---|---|---|---|
| TC-DATE-001 | `2025-02-28` | Cú pháp và lịch | Chấp nhận |
| TC-DATE-002 | `2025-02-30` | Ngữ nghĩa lịch | Từ chối; không tự chuyển thành tháng 3 |
| TC-DATE-003 | `2024-02-29` | Năm nhuận | Chấp nhận |
| TC-DATE-004 | `2025-2-8` | Định dạng | Từ chối nếu yêu cầu zero-padding |
| TC-DATE-005 | `2025-13-01` | Miền tháng | Từ chối |
| TC-DATE-006 | `2025-01-01` đến `2024-12-31` | Quan hệ giữa hai trường | Từ chối vì ngày kết thúc trước ngày bắt đầu |

TC-DATE-006 cho thấy cả hai ngày có thể riêng lẻ hợp lệ nhưng tổ hợp vẫn sai nghĩa theo quy tắc khoảng thời gian.

## 4. Ví dụ JSON: parse thành công nhưng dữ liệu vẫn sai

Giả sử API tạo đơn hàng nhận JSON với quy tắc:

- `productId`: chuỗi không rỗng và phải tham chiếu đến sản phẩm đang bán.
- `quantity`: số nguyên từ 1 đến 99.
- `deliveryDate`: ngày tồn tại theo định dạng `YYYY-MM-DD`.
- `items`: có ít nhất một dòng hàng.

### 4.1. Sai cú pháp JSON

```json
{
  "productId": "P-100"
  "quantity": 2
}
```

Thiếu dấu phẩy giữa hai thuộc tính. Parser không thể tạo đối tượng JSON hợp lệ. Đây là lỗi cú pháp.

### 4.2. Đúng cú pháp nhưng sai kiểu

```json
{
  "productId": "P-100",
  "quantity": "two"
}
```

JSON hợp lệ, nhưng `quantity` là chuỗi trong khi hợp đồng yêu cầu số nguyên. Đây là lỗi cấu trúc/kiểu, chưa phải lỗi cú pháp JSON.

### 4.3. Đúng cú pháp và kiểu nhưng sai miền

```json
{
  "productId": "P-100",
  "quantity": -2,
  "deliveryDate": "2025-03-15",
  "items": ["P-100"]
}
```

Các trường có thể parse và đúng kiểu, nhưng `quantity=-2` nằm ngoài miền hợp lệ. Đây là lỗi ngữ nghĩa/miền.

### 4.4. Đúng cú pháp và miền nhưng sai ngữ cảnh

```json
{
  "productId": "P-100",
  "quantity": 2,
  "deliveryDate": "2025-03-15",
  "items": ["P-100"]
}
```

Giả sử mọi giá trị đều hợp lệ nhưng sản phẩm `P-100` đã ngừng bán. Dữ liệu vẫn đúng cú pháp và kiểu; yêu cầu bị từ chối do quy tắc/ngữ cảnh nghiệp vụ.

## 5. Các dạng sai nghĩa thường gặp

### 5.1. Giá trị ngoài miền

Giá trị đúng kiểu nhưng nằm ngoài khoảng được phép.

Ví dụ:

- Tuổi là số nguyên `-1`.
- Số lượng là `0` khi tối thiểu là 1.
- Tỷ lệ phần trăm là `125` khi miền chỉ từ 0 đến 100.
- Nhiệt độ được nhập đúng dạng số nhưng nằm ngoài giới hạn của thiết bị.

Kỹ thuật phù hợp gồm phân lớp tương đương và phân tích giá trị biên. Cần kiểm tra cả giá trị đúng tại biên, ngay trong và ngay ngoài biên.

### 5.2. Giá trị thuộc miền nhưng không có ý nghĩa theo miền chuyên biệt

Một chuỗi có thể đúng định dạng tổng quát nhưng không hợp lệ trong miền cụ thể.

Ví dụ:

- `2025-02-30` có hình dạng ngày ISO nhưng không tồn tại.
- `29:75` có thể khớp mẫu hai cặp chữ số nhưng phút 75 không hợp lệ trong định dạng giờ-phút.
- Một mã bưu chính có đúng số chữ số nhưng không tồn tại theo danh mục áp dụng.
- Một số tài khoản có độ dài đúng nhưng không vượt qua kiểm tra checksum theo chuẩn.

Không nên dùng regex đơn giản làm bằng chứng duy nhất cho tính hợp lệ nếu miền có quy tắc phức tạp.

### 5.3. Mâu thuẫn giữa các trường

Từng trường riêng lẻ có thể hợp lệ nhưng kết hợp lại không hợp lệ.

Ví dụ:

- `startDate` sau `endDate`.
- `currency` là VND nhưng `amountScale` lại khai báo quy tắc thập phân không tương thích.
- `country=VN` nhưng `regionCode` thuộc một quốc gia khác.
- `paymentStatus=PAID` nhưng không có giao dịch thanh toán thành công tương ứng.
- `minValue` lớn hơn `maxValue`.

Đây là lý do cần test quan hệ giữa trường, không chỉ kiểm tra từng trường độc lập.

### 5.4. Tham chiếu không tồn tại hoặc không còn hiệu lực

Một ID có thể đúng kiểu và đúng mẫu nhưng không tham chiếu đến đối tượng hợp lệ.

Ví dụ:

- `customerId` có định dạng UUID nhưng không tồn tại.
- `productId` tồn tại nhưng đã bị ngừng bán.
- `couponCode` tồn tại nhưng đã hết hạn hoặc hết lượt.
- `accountId` tồn tại nhưng không thuộc người gửi yêu cầu.

Các trường hợp này cần kiểm tra dữ liệu tham chiếu, thời điểm và quyền truy cập. Kết quả có thể thay đổi theo trạng thái hệ thống, nên test cần thiết lập dữ liệu ban đầu xác định.

### 5.5. Hành động không phù hợp với trạng thái

Một yêu cầu có cấu trúc và dữ liệu hợp lệ vẫn có thể bị từ chối vì trạng thái hiện tại không cho phép hành động.

Ví dụ:

- Hủy đơn hàng đã giao.
- Gửi lại mã xác nhận đã sử dụng.
- Rút tiền từ tài khoản bị khóa.
- Chỉnh sửa hồ sơ đã được phê duyệt và đóng.

Đây là kiểm tra ngữ cảnh và chuyển trạng thái. Cần xác minh trạng thái hiện tại, sự kiện, điều kiện bảo vệ và trạng thái sau khi từ chối.

## 6. Những giá trị thường bị nhầm lẫn

Các giá trị `missing`, `null`, chuỗi rỗng, số 0 và giá trị mặc định không đồng nghĩa với nhau. Hợp đồng phải xác định ý nghĩa riêng của chúng.

| Trường hợp | Ví dụ JSON | Ý nghĩa có thể có |
|---|---|---|
| Thiếu trường | `{}` | Người gửi không cung cấp thuộc tính |
| Null | `{"note": null}` | Có trường nhưng không có giá trị |
| Chuỗi rỗng | `{"note": ""}` | Có chuỗi với độ dài bằng 0 |
| Chỉ có khoảng trắng | `{"note": "   "}` | Chuỗi không rỗng nhưng có thể bị xem là trống sau trim |
| Số 0 | `{"quantity": 0}` | Giá trị số hợp lệ về cú pháp, có thể không hợp lệ về nghiệp vụ |
| Boolean false | `{"enabled": false}` | Giá trị Boolean false, không phải thiếu trường |
| Mảng rỗng | `{"items": []}` | Có mảng nhưng không có phần tử |

Nếu API tự động chuyển tất cả các trường hợp này thành một giá trị, nó có thể làm mất ý nghĩa mà người gọi cần truyền đạt. Test nên bao phủ từng trường hợp theo hợp đồng.

### 6.1. Quy tắc mặc định và trường tùy chọn

Nếu trường không bắt buộc, cần xác định khi thiếu trường hệ thống sẽ dùng mặc định nào. Giá trị `null` có được xem như thiếu không? Chuỗi rỗng có được chấp nhận không? Trường không xuất hiện có giữ nguyên giá trị cũ khi cập nhật không?

Ví dụ API cập nhật hồ sơ:

- Không gửi `displayName`: giữ tên hiện tại.
- Gửi `displayName: null`: xóa tên nếu hợp đồng cho phép.
- Gửi `displayName: ""`: từ chối nếu tên không được rỗng.

Đây là các quy tắc khác nhau và cần test riêng.

## 7. Kiểm thử cú pháp và ngữ nghĩa theo từng lớp

### 7.1. Bộ test cú pháp

Với mỗi định dạng đầu vào, tạo các trường hợp:

- Đầu vào đúng cấu trúc tối thiểu.
- Thiếu dấu phân cách, dấu ngoặc hoặc ký tự đóng.
- Dấu trích dẫn không cân bằng.
- Token không hợp lệ hoặc ký tự không được phép.
- Dữ liệu bị cắt giữa chừng.
- Encoding sai hoặc ký tự không thể giải mã.
- Nội dung đúng cú pháp nhưng sai kiểu MIME hoặc content type.

Kết quả mong đợi là parser hoặc lớp tiếp nhận từ chối theo hợp đồng, không tạo dữ liệu nghiệp vụ hoặc tác động phụ.

### 7.2. Bộ test cấu trúc và kiểu

Với schema:

- Thiếu trường bắt buộc.
- Trường sai kiểu.
- Mảng chứa phần tử sai kiểu.
- Đối tượng lồng thiếu trường bắt buộc.
- Trường không biết đến nếu hợp đồng cấm trường lạ.
- Giá trị enum không thuộc danh sách.
- Sai kiểu số nguyên và số thập phân nếu hợp đồng phân biệt.

Không nên tự ép kiểu nếu hợp đồng không cho phép. Ví dụ chuỗi `"2"` và số `2` là hai biểu diễn khác nhau trong JSON.

### 7.3. Bộ test ngữ nghĩa và miền

- Giá trị nhỏ hơn, bằng và lớn hơn biên.
- Ngày lịch không tồn tại.
- ID không có đối tượng tham chiếu.
- Các trường có quan hệ mâu thuẫn.
- Tổng hoặc phép tính không nhất quán với dữ liệu chi tiết.
- Giá trị hợp lệ về kiểu nhưng vi phạm chính sách.

### 7.4. Bộ test ngữ cảnh và trạng thái

- Hành động khi đối tượng ở trạng thái cho phép.
- Cùng hành động khi đối tượng ở trạng thái không cho phép.
- Người dùng có quyền và không có quyền.
- Dữ liệu tham chiếu thay đổi giữa lúc tạo và lúc xử lý.
- Hai yêu cầu đồng thời cạnh tranh cùng một tài nguyên hoặc mã dùng một lần.

### 7.5. Test xuyên suốt các lớp

Một test đơn vị có thể xác minh validator, nhưng chưa chứng minh API gateway, bộ chuyển đổi dữ liệu và cơ sở dữ liệu áp dụng cùng quy tắc. Cần test tích hợp cho các đường đi có rủi ro:

```text
Byte / HTTP request
    -> giải mã và kiểm tra content type
    -> parse cú pháp
    -> xác thực schema và kiểu
    -> kiểm tra miền và quy tắc nghiệp vụ
    -> kiểm tra trạng thái, quyền và tham chiếu
    -> thực hiện hành động và lưu dữ liệu
```

Ở mỗi bước, ghi nhận lớp nào từ chối và bảo đảm các lớp sau không thực hiện hành động khi đầu vào đã thất bại.

## 8. Thiết kế test case và kết quả mong đợi

Một test case cần nêu rõ lớp xác thực mục tiêu. Nếu một đầu vào có nhiều lỗi cùng lúc, kết quả có thể chỉ thể hiện lỗi đầu tiên theo thứ tự xử lý. Muốn kiểm tra một quy tắc cụ thể, hãy giữ các điều kiện khác hợp lệ để lỗi mục tiêu không bị che khuất.

### 8.1. Ví dụ test case theo lớp

Giả sử API nhận `quantity` là số nguyên từ 1 đến 99.

| ID | Đầu vào | Lớp mục tiêu | Kết quả mong đợi |
|---|---|---|---|
| TC-QTY-001 | `{"quantity": 2}` | Parse + kiểu + miền | Chấp nhận |
| TC-QTY-002 | `{"quantity": }` | Cú pháp JSON | Từ chối parse; không gọi xử lý nghiệp vụ |
| TC-QTY-003 | `{"quantity": "2"}` | Kiểu/schema | Từ chối sai kiểu nếu không có quy tắc ép kiểu |
| TC-QTY-004 | `{"quantity": 0}` | Miền | Từ chối vì dưới giá trị tối thiểu |
| TC-QTY-005 | `{"quantity": -1}` | Miền | Từ chối vì số lượng âm |
| TC-QTY-006 | `{"quantity": 99}` | Biên trên | Chấp nhận |
| TC-QTY-007 | `{"quantity": 100}` | Biên trên | Từ chối vì vượt giới hạn |
| TC-QTY-008 | `{}` | Trường bắt buộc | Từ chối thiếu `quantity` |
| TC-QTY-009 | `{"quantity": null}` | Null/schema | Từ chối nếu trường không cho phép null |

### 8.2. Ví dụ test quan hệ giữa trường

Giả sử API đặt lịch yêu cầu `startDate` và `endDate` đều là ngày hợp lệ, đồng thời `endDate` không được trước `startDate`.

| ID | startDate | endDate | Kết quả mong đợi |
|---|---|---|---|
| TC-RANGE-001 | `2025-04-10` | `2025-04-12` | Chấp nhận |
| TC-RANGE-002 | `2025-04-10` | `2025-04-10` | Chấp nhận nếu khoảng bao gồm cùng ngày |
| TC-RANGE-003 | `2025-04-12` | `2025-04-10` | Từ chối vì thứ tự ngày không hợp lệ |
| TC-RANGE-004 | `2025-02-30` | `2025-03-02` | Từ chối ngày không tồn tại trước khi đánh giá quan hệ khoảng |

TC-RANGE-004 cần xác định thứ tự lỗi theo hợp đồng: hệ thống có thể báo lỗi ngày bắt đầu trước, hoặc trả danh sách lỗi. Điều quan trọng là không chấp nhận khoảng ngày chỉ vì hai chuỗi có hình dạng đúng.

### 8.3. Kết quả mong đợi cần bao gồm tác động

Với đầu vào không hợp lệ, không chỉ kiểm tra HTTP 400 hoặc thông báo lỗi. Cần xác minh:

- Không tạo đơn hàng hoặc bản ghi không hợp lệ.
- Không trừ tiền, đặt chỗ hoặc thay đổi trạng thái.
- Không phát sự kiện nghiệp vụ thành công.
- Không ghi dữ liệu đã bị chuẩn hóa hoặc cắt ngoài ý muốn.
- Phản hồi chỉ ra trường/lớp lỗi đủ để người gọi sửa dữ liệu.
- Không để lộ stack trace, thông tin nội bộ hoặc dữ liệu nhạy cảm.

Với đầu vào hợp lệ, kiểm tra dữ liệu được lưu đúng, không bị đổi kiểu, mất độ chính xác hoặc chuẩn hóa khác hợp đồng.

## 9. Thứ tự xác thực và cách báo lỗi

Một yêu cầu có thể chứa nhiều lỗi. Hệ thống cần xác định lỗi nào được phát hiện trước hoặc có trả về nhiều lỗi cùng lúc hay không.

### 9.1. Thứ tự xử lý thường gặp

Một thứ tự minh họa:

1. Kiểm tra giao thức, content type và giới hạn body.
2. Giải mã nội dung.
3. Parse cú pháp.
4. Kiểm tra cấu trúc và kiểu dữ liệu.
5. Kiểm tra miền giá trị và quan hệ giữa trường.
6. Kiểm tra trạng thái, quyền và dữ liệu tham chiếu.
7. Thực hiện hành động và lưu dữ liệu.

Thứ tự thực tế phụ thuộc kiến trúc và hợp đồng. Một số hệ thống có thể xác thực quyền trước khi trả chi tiết lỗi dữ liệu để tránh tiết lộ thông tin. Cần xác định hành vi được phép thay vì áp dụng một thứ tự cứng cho mọi ứng dụng.

### 9.2. Trả lỗi đầu tiên hay danh sách lỗi

Hai cách phổ biến:

- **Fail fast:** dừng ở lỗi đầu tiên. Cách này đơn giản và phù hợp khi không thể phân tích tiếp.
- **Collect errors:** thu thập nhiều lỗi độc lập rồi trả về cùng lúc. Cách này hữu ích cho biểu mẫu nhưng cần tránh báo lỗi dây chuyền gây hiểu nhầm.

Nếu một lỗi cú pháp khiến cấu trúc không thể parse, hệ thống thường không thể đáng tin cậy thu thập lỗi ngữ nghĩa của các trường bên trong. Ngược lại, khi JSON parse thành công, validator có thể trả nhiều lỗi trường cùng lúc.

### 9.3. Cấu trúc lỗi hữu ích

Một phản hồi lỗi có thể chứa:

- Mã lỗi ổn định.
- Đường dẫn trường hoặc vị trí ký tự nếu xác định được.
- Lớp lỗi: cú pháp, kiểu, miền hoặc ngữ cảnh.
- Mô tả ngắn và cách sửa.
- Correlation ID để tra cứu log khi cần.

Không trả chi tiết nội bộ như stack trace, câu truy vấn, đường dẫn máy chủ hoặc bí mật cấu hình. Thông tin lỗi cần đủ hữu ích cho người gọi nhưng không làm lộ dữ liệu không nên công khai.

## 10. Chuẩn hóa dữ liệu và nguy cơ thay đổi ý nghĩa

Một số hệ thống chuẩn hóa dữ liệu trước hoặc sau khi xác thực: trim khoảng trắng, đổi chữ hoa/thường, chuẩn hóa Unicode, chuyển múi giờ hoặc định dạng số. Việc này có thể hữu ích nhưng phải theo hợp đồng.

### 10.1. Xác thực trước hay sau chuẩn hóa

Thứ tự có thể làm thay đổi kết quả. Ví dụ, tên `" An "` có độ dài 4 ký tự trước khi trim nhưng 2 ký tự sau khi trim. Nếu giới hạn độ dài áp dụng cho giá trị đã chuẩn hóa, cần xác thực sau bước chuẩn hóa tương ứng. Nếu khoảng trắng có ý nghĩa, trim có thể làm thay đổi dữ liệu.

Hãy xác định:

- Chuẩn hóa nào được thực hiện.
- Thời điểm chuẩn hóa trong pipeline.
- Expected result áp dụng trên giá trị gốc hay giá trị chuẩn hóa.
- Giá trị gốc có cần được giữ để kiểm toán không.
- Hai biểu diễn khác nhau có được xem là tương đương không.

### 10.2. Unicode và ký tự tương đương

Một ký tự nhìn giống nhau có thể có nhiều cách biểu diễn Unicode. Ví dụ, chữ có dấu có thể là một code point dựng sẵn hoặc chữ cái cơ sở cộng dấu kết hợp. Nếu hệ thống dùng chuẩn hóa Unicode, test cần xác minh hai dạng tương đương được xử lý theo chính sách và không làm mất dữ liệu.

Không nên dùng chuẩn hóa để bỏ qua các khác biệt có ý nghĩa. Đối với mật khẩu, chữ ký số hoặc dữ liệu định danh, chuẩn hóa tùy tiện có thể thay đổi giá trị và gây lỗi bảo mật hoặc tương thích.

### 10.3. Chuyển đổi số và ngày giờ

Các chuỗi `"1,25"`, `"1.25"` hoặc `"1 000"` có thể được diễn giải khác nhau theo locale. Ngày `03/04/2025` có thể là ngày 3 tháng 4 hoặc ngày 4 tháng 3. Nếu API quy định một định dạng chuẩn, không nên suy đoán theo locale của máy chủ.

Test cần xác minh định dạng được công bố, cách xử lý dấu phân cách, múi giờ và giá trị không rõ nghĩa. Không chuyển đổi âm thầm một đầu vào mơ hồ thành một giá trị khác nếu hợp đồng không cho phép.

## 11. Các trường hợp biên và mơ hồ của cú pháp

### 11.1. Trường trùng lặp

Một đối tượng JSON có thể chứa hai thuộc tính cùng tên về mặt cú pháp:

```json
{
  "role": "user",
  "role": "admin"
}
```

Parser hoặc thư viện có thể xử lý khóa trùng theo cách khác nhau, chẳng hạn giữ giá trị đầu, giá trị cuối hoặc từ chối. Nếu hợp đồng yêu cầu tên trường duy nhất, cần kiểm thử và từ chối khóa trùng một cách nhất quán. Không nên phụ thuộc vào hành vi ngầm của parser.

### 11.2. Trường lạ hoặc trường không được khai báo

JSON sau vẫn đúng cú pháp:

```json
{
  "quantity": 2,
  "admin": true
}
```

Nếu schema cấm thuộc tính lạ, `admin` phải bị từ chối. Nếu schema cho phép mở rộng, trường đó có thể được bỏ qua hoặc lưu theo hợp đồng. Đây là quy tắc schema, không phải lỗi cú pháp.

### 11.3. Số và biểu diễn số

Trong JSON, `1`, `1.0` và `1e0` đều là biểu diễn số hợp lệ, nhưng một hợp đồng có thể yêu cầu số nguyên và quy định cách xử lý số thập phân. Chuỗi `"1"` là kiểu chuỗi, còn `01` không phải biểu diễn số hợp lệ trong JSON chuẩn.

Test nên phân biệt cú pháp số, kiểu/schema và quy tắc miền. Nếu API cần số nguyên, không nên mặc nhiên coi `1.0` là số nguyên chỉ vì giá trị toán học bằng 1; hãy theo hợp đồng kiểu dữ liệu.

## 12. An toàn khi xử lý đầu vào không hợp lệ

Xác thực dữ liệu không chỉ nhằm hiển thị lỗi thân thiện. Nó còn giúp ngăn dữ liệu sai đi sâu vào hệ thống và gây tác động không mong muốn.

Các nguyên tắc kiểm thử:

- Không thực hiện hành động nghiệp vụ nếu parse hoặc validation thất bại.
- Không lưu dữ liệu một phần nếu giao dịch cần tính nguyên tử.
- Không dựa vào kiểm tra ở giao diện; API và lớp tin cậy phải xác thực lại.
- Không dùng dữ liệu chưa được xác thực để tạo câu truy vấn hoặc lệnh hệ thống theo cách không an toàn.
- Giới hạn kích thước, độ sâu lồng và số phần tử để tránh đầu vào gây tiêu tốn tài nguyên quá mức.
- Trả lỗi có cấu trúc nhưng không tiết lộ chi tiết nội bộ.
- Ghi log đủ để điều tra, đồng thời tránh lưu mật khẩu, token hoặc dữ liệu nhạy cảm không cần thiết.

Một đầu vào sai cú pháp có thể được gửi cố ý hoặc do lỗi tích hợp. Hệ thống cần xử lý có kiểm soát, không crash, treo hoặc để lại trạng thái dở dang.

## 13. Checklist thiết kế kiểm thử

Trước khi hoàn tất bộ test, hãy rà soát:

- Định dạng và encoding đầu vào đã được xác định chưa?
- Có test dữ liệu sai cú pháp và dữ liệu bị cắt chưa?
- Có test cấu trúc, trường bắt buộc và kiểu dữ liệu chưa?
- Có phân biệt missing, null, rỗng, khoảng trắng, 0 và false không?
- Có test giá trị đúng kiểu nhưng ngoài miền không?
- Có test ngày không tồn tại, mã tham chiếu sai và quan hệ giữa các trường không?
- Có test trạng thái và quyền trong ngữ cảnh hiện tại không?
- Có xác định thứ tự xác thực và cách trả nhiều lỗi không?
- Có kiểm tra chuẩn hóa và chuyển đổi dữ liệu theo hợp đồng không?
- Khi đầu vào bị từ chối, có xác minh không phát sinh tác động phụ không?
- Có test xuyên suốt các lớp gateway, parser, validator, dịch vụ và lưu trữ không?
- Kết quả mong đợi có gắn với nguồn quy tắc và có thể truy vết không?

## 14. Tự kiểm tra kiến thức

1. Vì sao `{"quantity": -3}` không phải JSON sai cú pháp nhưng vẫn có thể bị từ chối?
2. `{"quantity": "2"}` khác `{"quantity": 2}` ở lớp xác thực nào nếu hợp đồng yêu cầu số nguyên?
3. Vì sao `2025-02-30` có thể vượt qua kiểm tra regex nhưng vẫn phải bị từ chối?
4. Trường bị thiếu, trường null và chuỗi rỗng có nên được xem là cùng một trường hợp không?
5. Một yêu cầu có `startDate` và `endDate` đều hợp lệ nhưng ngày kết thúc sớm hơn ngày bắt đầu. Đây là lỗi ở lớp nào?
6. Nếu JSON sai cú pháp, tại sao không nên tiếp tục chạy validator nghiệp vụ trên cấu trúc chưa parse được?

**Gợi ý trả lời:**

1. JSON parse được; số lượng âm vi phạm miền nghiệp vụ nếu số lượng phải là số nguyên dương.
2. Cả hai đều đúng cú pháp JSON, nhưng giá trị đầu tiên là chuỗi và giá trị thứ hai là số. Hợp đồng yêu cầu số nguyên nên chuỗi bị lỗi schema/kiểu.
3. Regex chỉ kiểm tra hình dạng; lịch Gregory không có ngày 30 tháng 2. Cần kiểm tra ngữ nghĩa lịch.
4. Không. Chúng có ý nghĩa khác nhau và cần được xử lý theo hợp đồng.
5. Lỗi ngữ nghĩa do quan hệ giữa các trường, không phải lỗi cú pháp hoặc kiểu riêng lẻ.
6. Vì parser chưa tạo được cấu trúc đáng tin cậy; các trường và quan hệ cần kiểm tra chưa được xác định. Cần từ chối ở lớp cú pháp trước.

## 15. Ghi nhớ khi kiểm thử cú pháp và ngữ nghĩa

- Cú pháp xác định dữ liệu được biểu diễn như thế nào; ngữ nghĩa xác định dữ liệu có ý nghĩa và hợp lệ theo quy tắc hay không.
- Dữ liệu parse thành công chưa chắc đúng kiểu, đúng miền hoặc hợp lệ trong ngữ cảnh.
- Tách kiểm tra truyền tải/encoding, cú pháp, cấu trúc/kiểu, miền/ngữ nghĩa và trạng thái/quyền.
- Kiểm tra cả từng trường và quan hệ giữa nhiều trường.
- Phân biệt missing, null, rỗng, khoảng trắng, 0 và false.
- Chuẩn hóa hoặc ép kiểu chỉ khi hợp đồng quy định rõ.
- Với đầu vào bị từ chối, xác minh không lưu dữ liệu hoặc phát sinh tác động phụ.
- Thiết kế test xuyên suốt các lớp để phát hiện sự khác biệt giữa parser, validator, dịch vụ và cơ sở dữ liệu.
