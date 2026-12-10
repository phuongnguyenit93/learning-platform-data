# Lưu seed và đầu vào phản chứng để tái hiện

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử dựa thuộc tính (property-based testing) tạo nhiều đầu vào theo bộ sinh dữ liệu để kiểm tra một quy tắc tổng quát thay vì chỉ chạy vài ví dụ cố định. Khi một đầu vào làm thuộc tính thất bại, framework thường cố gắng thu nhỏ dữ liệu để tìm một phản chứng đơn giản hơn. Phản chứng đó rất có giá trị: nó chỉ ra điều kiện cụ thể làm quy tắc bị vi phạm và có thể trở thành regression test.

Để điều tra và sửa lỗi, nhóm phải tái hiện được lần chạy thất bại. Seed giúp khởi tạo lại chuỗi sinh dữ liệu giả ngẫu nhiên trong những điều kiện tương thích. Tuy nhiên, seed đơn lẻ không phải lúc nào cũng đủ. Cần lưu cả đầu vào phản chứng đã shrink, đường shrink hoặc tham số phát lại, phiên bản framework, cấu hình sinh dữ liệu và môi trường liên quan.

Bài học này hướng dẫn cách tạo một hồ sơ tái hiện có thể kiểm chứng, lưu seed cùng counterexample, phát lại lỗi, chuyển phản chứng thành regression test và bảo vệ dữ liệu trong artifact.

## 1. Vì sao cần lưu seed và counterexample?

Property-based testing có thể khám phá những tổ hợp đầu vào mà người viết test không nghĩ tới. Khi một thuộc tính thất bại, nhóm cần trả lời:

- Đầu vào nào đã làm test thất bại?
- Framework đã sinh đầu vào đó từ seed và cấu hình nào?
- Sau khi shrink, phản chứng nhỏ nhất hoặc đơn giản nhất là gì?
- Có thể phát lại đúng lần chạy thất bại không?
- Lỗi có còn xuất hiện ở phiên bản mã hiện tại không?
- Có thể thêm một ví dụ cố định để ngăn lỗi tái xuất hiện không?

Nếu chỉ lưu thông báo “property failed”, người điều tra có thể không biết dữ liệu gây lỗi. Nếu chỉ lưu seed, việc tái hiện có thể thất bại khi framework, generator hoặc thứ tự thực thi đã thay đổi. Nếu chỉ lưu phản chứng đã shrink mà không lưu ngữ cảnh, nhóm có thể chạy lại ví dụ đó nhưng khó tái tạo quá trình sinh và shrink ban đầu.

Vì vậy, hồ sơ tốt nên lưu cả:

1. **Seed và thông tin phát lại:** hỗ trợ tái tạo quá trình sinh dữ liệu.
2. **Counterexample chính xác:** đầu vào đã làm thuộc tính thất bại, thường là đầu vào sau shrink.
3. **Metadata chạy test:** giúp xác định framework, generator, cấu hình và môi trường.
4. **Bằng chứng lỗi:** assertion thất bại, stack trace, output thực tế và trạng thái liên quan.

## 2. Phân biệt seed, đầu vào ban đầu và counterexample đã shrink

Ba khái niệm này có vai trò khác nhau:

| Thành phần | Ý nghĩa | Dùng để làm gì |
|---|---|---|
| Seed | Giá trị khởi tạo bộ sinh giả ngẫu nhiên | Tái tạo chuỗi sinh đầu vào trong điều kiện tương thích |
| Generated input | Đầu vào được sinh ở lần chạy phát hiện lỗi | Ghi nhận ví dụ ban đầu |
| Shrunk counterexample | Đầu vào framework thu nhỏ mà thuộc tính vẫn thất bại | Tái hiện lỗi bằng ví dụ nhỏ và dễ hiểu |

Ví dụ, framework sinh một danh sách gồm nhiều phần tử và phát hiện phép xử lý sai. Shrinker có thể loại phần tử, giảm số hoặc rút ngắn chuỗi để tìm phản chứng ngắn hơn. Đầu vào cuối cùng sau shrink có thể rất khác đầu vào ban đầu.

Không được nhầm seed với counterexample. Seed là thông tin điều khiển quá trình sinh; counterexample là dữ liệu cụ thể đã chứng minh thuộc tính sai.

### Vì sao counterexample đã shrink thường quan trọng hơn?

- Dễ đọc và hiểu điều kiện gây lỗi.
- Ít dữ liệu không liên quan.
- Dễ đưa vào test cố định.
- Dễ tạo bug report ngắn gọn.
- Dễ xác định ranh giới hoặc tổ hợp tối thiểu gây lỗi.

Tuy nhiên, đầu vào ban đầu cũng có giá trị. Nó có thể cho biết lỗi xuất hiện trong dữ liệu phức tạp hoặc có quan hệ giữa nhiều phần tử mà shrink đã loại bỏ. Với lỗi phụ thuộc vào kích thước, thứ tự hoặc trạng thái, nên giữ cả generated input và shrunk counterexample khi có thể.

## 3. Seed không bảo đảm tái hiện trong mọi điều kiện

Seed chỉ có ý nghĩa khi quá trình sinh dữ liệu và môi trường thực thi tương thích. Kết quả có thể thay đổi nếu:

- Phiên bản framework thay đổi thuật toán sinh hoặc shrink.
- Generator hoặc thứ tự kết hợp generator thay đổi.
- Cấu hình số ví dụ, kích thước, giới hạn shrink hoặc bộ lọc thay đổi.
- Thứ tự test thay đổi hoặc test chạy song song.
- Runtime, thư viện hoặc nền tảng thay đổi cách xử lý dữ liệu.
- Test phụ thuộc thời gian thực, timezone, locale hoặc dữ liệu bên ngoài.
- Test dùng trạng thái chia sẻ hoặc nguồn ngẫu nhiên khác ngoài framework.
- Lỗi phụ thuộc race condition hoặc lịch chạy thread/task.

Do đó, không ghi “có seed là tái hiện được” như một cam kết tuyệt đối. Hãy lưu đủ thông tin để tái hiện trong cùng điều kiện và ưu tiên lưu counterexample cụ thể để chạy độc lập với bộ sinh.

### Seed và nguồn ngẫu nhiên riêng

Một test có thể dùng nhiều nguồn ngẫu nhiên:

- Seed của property-based framework.
- Seed của thư viện sinh dữ liệu phụ.
- Random của ứng dụng.
- Giá trị ngẫu nhiên từ dịch vụ ngoài.
- Random của bộ lập lịch hoặc mô phỏng đồng thời.

Nếu chỉ lưu seed của framework nhưng ứng dụng gọi một nguồn random khác, kết quả có thể khác. Khi randomness ngoài framework ảnh hưởng đến lỗi, cần tiêm nguồn random có seed riêng hoặc lưu kết quả đã sinh của nguồn đó.

## 4. Thu thập metadata cho một lần chạy thất bại

Một hồ sơ tái hiện nên ghi tối thiểu:

| Trường | Nội dung |
|---|---|
| Test/property ID | Tên duy nhất của thuộc tính thất bại |
| Code revision | Commit hoặc mã phiên bản đang chạy |
| Framework | Tên và phiên bản property-based framework |
| Generator version | Phiên bản generator tùy chỉnh nếu có |
| Seed | Giá trị seed chính xác, giữ nguyên kiểu và định dạng |
| Shrink path | Đường hoặc thông tin framework dùng để tái phát lại phản chứng, nếu hỗ trợ |
| Generated input | Đầu vào ban đầu, nếu framework cung cấp |
| Shrunk counterexample | Đầu vào cuối cùng vẫn làm thuộc tính thất bại |
| Run settings | Số ví dụ, kích thước, giới hạn shrink, filter, timeout |
| Runtime | Ngôn ngữ, phiên bản runtime, nền tảng cần thiết |
| Environment | Locale, timezone, cấu hình có ảnh hưởng |
| Failure | Tên assertion, expected/actual, stack trace |
| Timestamp | Thời điểm chạy theo chuẩn rõ ràng |

Không phải test nào cũng cần lưu mọi trường. Hãy lưu những thông tin có ảnh hưởng đến khả năng tái hiện, điều tra hoặc kiểm toán. Nếu framework có artifact chuẩn, ưu tiên giữ nguyên artifact đó thay vì tự chuyển đổi làm mất thông tin.

### Thông tin bổ sung cho lỗi bất đồng bộ

Với lỗi cạnh tranh hoặc phụ thuộc thứ tự sự kiện, seed có thể không đủ. Cần cân nhắc lưu:

- Lịch sự kiện hoặc operation trace.
- Thứ tự bắt đầu/kết thúc của task.
- Clock ảo hoặc timestamp điều khiển.
- Seed của scheduler nếu framework hỗ trợ.
- Barrier, delay hoặc điểm đồng bộ đã được kích hoạt.
- Correlation ID để nối các sự kiện thuộc cùng lần chạy.

Không dùng timestamp thực tế làm cơ chế tái hiện duy nhất nếu có thể thay bằng clock hoặc scheduler được kiểm soát.

## 5. Lưu counterexample theo cách không làm mất dữ liệu

Đầu vào phản chứng phải được serialize đủ chính xác để đọc lại thành cùng giá trị mà property đã nhận.

Các kiểu dữ liệu cần chú ý:

| Kiểu dữ liệu | Rủi ro khi lưu |
|---|---|
| Integer lớn | Một số định dạng hoặc runtime có thể mất độ chính xác |
| Decimal/money | Chuyển sang floating point có thể đổi giá trị |
| Float | Cần giữ biểu diễn chính xác, kể cả NaN hoặc Infinity nếu miền cho phép |
| Date/time | Mất timezone hoặc độ chính xác |
| Bytes/binary | Chuyển thành text có thể làm hỏng byte |
| Unicode | Chuẩn hóa hoặc encoding sai có thể thay đổi code point |
| Map/set | Thứ tự có thể không được bảo toàn hoặc có ý nghĩa |
| Enum/tagged union | Có thể mất kiểu nếu chỉ lưu giá trị hiển thị |
| Null/undefined/missing | Có thể bị gộp thành cùng một trạng thái |

JSON thông thường không biểu diễn trực tiếp mọi kiểu dữ liệu. Ví dụ, JSON không có kiểu bytes, BigInt, undefined, NaN hoặc Infinity chuẩn. Nếu các kiểu này thuộc miền đầu vào, dùng schema có tagged value, codec riêng hoặc định dạng artifact mà framework hỗ trợ.

### Giữ nguyên khác biệt giữa missing, null và giá trị rỗng

Ba trường hợp này có thể kích hoạt đường đi khác nhau:

- Trường không xuất hiện trong object.
- Trường xuất hiện với giá trị null.
- Trường xuất hiện với chuỗi rỗng hoặc collection rỗng.

Serializer phải giữ được khác biệt đó. Nếu quá trình lưu và đọc lại biến missing thành null, counterexample có thể không còn tái hiện lỗi ban đầu.

### Không chuẩn hóa counterexample ngoài ý muốn

Không tự trim chuỗi, đổi chữ hoa/thường, chuẩn hóa Unicode, sắp xếp collection hoặc làm tròn số khi ghi artifact, trừ khi đó là một phần của hợp đồng dữ liệu. Những thay đổi tưởng như vô hại có thể loại bỏ chính điều kiện gây lỗi.

## 6. Định dạng artifact tái hiện

Một định dạng lưu có cấu trúc giúp CI, developer và công cụ điều tra đọc cùng một thông tin. Ví dụ:

~~~yaml
schemaVersion: 1
failureId: PBT-ORDER-TOTAL-0042
property:
  id: order-total-never-negative
  requirement: REQ-ORDER-PRICE-07
source:
  revision: 7f3a91c
  testFile: tests/property/order-total.spec.ts
  testName: order total remains non-negative
framework:
  name: example-property-runner
  version: 4.2.1
generator:
  id: order-input-generator
  version: 2
replay:
  seed: "184467"
  shrinkPath: "12:3:1"
  examples: 500
  maxShrinks: 1000
  size: 40
counterexample:
  encoding: tagged-json-v1
  value:
    unitPriceCents: 50000
    quantity: 50000
failure:
  expected: "total >= 0"
  actual: "total = -1794967296"
  errorType: AssertionError
environment:
  runtime: "Node.js 22.x"
  locale: "vi-VN"
  timezone: "UTC"
~~~

Đây là cấu trúc minh họa. Giá trị seed, shrinkPath và cấu hình phải lấy từ kết quả thực của framework; không tự tạo các giá trị này trong báo cáo thật. Ví dụ counterexample ở trên cũng chỉ minh họa một lỗi tràn số nguyên 32-bit nếu implementation ép kết quả qua phép toán bitwise.

### Nên tách metadata và payload khi cần

Với counterexample lớn, có thể lưu metadata trong một file và payload trong file riêng:

~~~text
artifacts/
  PBT-ORDER-TOTAL-0042/
    manifest.yaml
    counterexample.bin
    generated-input.json
    failure.log
    trace.jsonl
~~~

Chỉ tạo những file thực sự cần. Nếu payload nhỏ, một artifact duy nhất có thể dễ quản lý hơn. Nếu payload chứa binary hoặc dữ liệu lớn, dùng file riêng kèm checksum và encoding được khai báo.

## 7. Quy trình ghi nhận khi property thất bại

Khi framework phát hiện một phản chứng:

1. Giữ nguyên kết quả thất bại trước khi chạy lại hoặc sửa test.
2. Ghi test/property ID và phiên bản mã.
3. Thu seed và cấu hình phát lại do framework cung cấp.
4. Thu generated input ban đầu nếu có.
5. Thu counterexample sau shrink.
6. Thu shrink path hoặc reproduction token nếu framework hỗ trợ.
7. Serialize đầu vào bằng codec giữ nguyên kiểu và giá trị.
8. Lưu assertion, expected/actual và stack trace.
9. Ghi môi trường có thể ảnh hưởng.
10. Xác minh artifact không chứa secret hoặc dữ liệu cá nhân ngoài phạm vi.
11. Thử phát lại trong cùng môi trường và ghi kết quả.

Không xóa artifact sau khi một lần replay tình cờ PASS. Một lỗi không ổn định có thể cần nhiều lần chạy hoặc trace bổ sung. Ghi lại trạng thái replay thay vì thay thế bằng một kết luận chưa đủ bằng chứng.

## 8. Phát lại bằng seed

Seed replay thường yêu cầu:

- Cùng property hoặc test ID.
- Cùng generator và cấu hình.
- Cùng phiên bản framework hoặc phiên bản tương thích đã xác định.
- Cùng seed.
- Cùng thứ tự thực thi nếu test phụ thuộc trạng thái chia sẻ.
- Cùng nguồn random phụ nếu có.

Quy trình:

1. Checkout code revision đã ghi trong artifact.
2. Cài đúng phiên bản runtime và dependency.
3. Chạy đúng property với seed đã lưu.
4. Giữ cấu hình số ví dụ, kích thước và giới hạn shrink.
5. So sánh generated input và counterexample với artifact.
6. Ghi nhận nếu framework tái tạo lỗi, sinh dữ liệu khác hoặc không còn thất bại.

Nếu framework hỗ trợ shrink path hoặc token replay, lưu và dùng đúng định dạng của framework. Đường shrink có thể phụ thuộc phiên bản và cấu trúc generator; đừng giả định token của một phiên bản có thể dùng với phiên bản khác.

### Seed replay không thay thế exact replay

Để tái hiện lỗi nhanh, có thể chạy trực tiếp counterexample đã lưu mà không sinh lại hàng trăm hoặc hàng nghìn ví dụ. Đây là exact replay:

~~~text
load counterexample artifact
decode with the declared codec
execute the same property with the saved input
assert that the original failure is reproduced
~~~

Exact replay giúp tách lỗi sản phẩm khỏi sự khác biệt của bộ sinh. Seed replay hữu ích khi cần tái tạo quá trình khám phá hoặc shrink ban đầu.

## 9. Phát lại bằng counterexample cố định

Counterexample đã shrink có thể được thêm vào bộ ví dụ cố định của property. Khi đó, mỗi lần chạy test đều kiểm tra đầu vào gây lỗi trước đây.

Ví dụ minh họa:

~~~ts
type OrderInput = {
  unitPriceCents: number;
  quantity: number;
};

function calculateTotal(input: OrderInput): number {
  return (input.unitPriceCents * input.quantity) | 0;
}

function totalIsValid(input: OrderInput): boolean {
  return calculateTotal(input) >= 0;
}

const knownCounterexample: OrderInput = {
  unitPriceCents: 50000,
  quantity: 50000
};

// Regression test: xác minh counterexample cũ vẫn được phát hiện
// hoặc xác minh implementation mới đã sửa đúng lỗi.
~~~

Ví dụ này minh họa một implementation có thể tràn khi ép tích về số nguyên 32-bit. Regression test sau khi sửa nên kiểm tra kết quả nghiệp vụ chính xác theo miền giá trị, không chỉ kiểm tra rằng code cũ không còn trả số âm.

Nếu framework hỗ trợ decorator hoặc hàm thêm example cố định, dùng cơ chế đó để đưa counterexample vào property. Nếu không, tạo một test riêng dùng đúng property/oracle và đầu vào đã lưu.

### Không chỉ lưu một ví dụ nếu lỗi có nhiều dạng

Một lỗi có thể có nhiều phản chứng liên quan đến:

- Giá trị biên khác nhau.
- Kiểu dữ liệu khác nhau.
- Thứ tự phần tử.
- Số lượng phần tử.
- Unicode hoặc encoding.
- Trạng thái trước đó.
- Cạnh tranh hoặc thứ tự sự kiện.

Hãy giữ các phản chứng độc lập có giá trị. Có thể gom chúng thành một regression corpus với ID, nguồn phát hiện và lý do giữ lại.

## 10. Shrinking và ý nghĩa của phản chứng tối giản

Shrinking là quá trình framework thử thay thế đầu vào thất bại bằng đầu vào đơn giản hơn mà thuộc tính vẫn thất bại. Tùy generator, shrinker có thể:

- Giảm số hoặc độ dài.
- Loại phần tử khỏi danh sách.
- Rút ngắn chuỗi.
- Thay object bằng cấu trúc nhỏ hơn.
- Đưa giá trị về gần biên hoặc giá trị mặc định.
- Đơn giản hóa lựa chọn trong tagged union.

Mục tiêu là giảm độ phức tạp của phản chứng, không phải luôn tìm giá trị nhỏ nhất theo một thứ tự toán học duy nhất.

### Shrinker có thể không tìm được phản chứng tốt

Điều đó có thể xảy ra khi:

- Generator không cung cấp chiến lược shrink phù hợp.
- Ràng buộc giữa các trường làm nhiều bước shrink trở thành dữ liệu không hợp lệ.
- Property phụ thuộc vào trạng thái hoặc thứ tự mà shrinker không giữ được.
- Lỗi chỉ xuất hiện với kích thước lớn hoặc cấu trúc phức tạp.
- Test không xác định nên kết quả thất bại không ổn định.
- Giới hạn shrink hoặc thời gian chạy kết thúc trước khi tìm được ví dụ đơn giản.

Vì vậy, lưu cả phản chứng cuối cùng và thông tin shrink. Nếu không có shrink path, ghi rõ framework chỉ cung cấp counterexample đã thu nhỏ hoặc không hỗ trợ phát lại quá trình shrink.

### Phản chứng nhỏ hơn chưa chắc dễ hiểu hơn

Một shrinker có thể đưa ra dữ liệu ngắn nhưng khó hiểu về nghiệp vụ. Khi đó, tạo một ví dụ tương đương dễ đọc hơn để đưa vào regression suite, nhưng vẫn giữ nguyên artifact thô ban đầu để bảo đảm có thể truy lại.

Không tự sửa counterexample rồi gọi nó là dữ liệu gốc. Hãy phân biệt:

- Raw counterexample: đúng dữ liệu framework đã báo.
- Normalized presentation: cách hiển thị dễ đọc, không thay giá trị.
- Regression example: dữ liệu được chọn để test cố định, có thể là một biểu diễn nghiệp vụ tương đương đã được xác minh.

## 11. Ví dụ: tái hiện lỗi tính tổng đơn hàng

Giả sử property quy định:

~~~text
Với unitPriceCents >= 0 và quantity >= 0:
  total = unitPriceCents * quantity
  total không âm
  total không vượt giới hạn kiểu dữ liệu được đặc tả
~~~

Generator tạo nhiều cặp unitPriceCents và quantity. Một implementation ép kết quả về số nguyên 32-bit có thể trả số âm khi tích vượt giới hạn.

Quy trình xử lý:

1. Framework phát hiện một cặp giá và số lượng làm total âm.
2. Framework shrink cặp đầu vào để tìm phản chứng đơn giản hơn.
3. Nhóm lưu seed, cấu hình, raw input và shrunk input.
4. Nhóm chạy exact replay bằng shrunk input để xác nhận lỗi.
5. Nhóm kiểm tra miền giá trị của nghiệp vụ và kiểu số được phép.
6. Nhóm sửa phép tính hoặc giới hạn đầu vào theo yêu cầu.
7. Nhóm thêm regression example và tiếp tục chạy property trên miền dữ liệu.

Assertion có thể bao gồm:

- Total bằng phép tính tham chiếu theo đơn vị tiền nhỏ nhất.
- Total không âm trong miền đầu vào hợp lệ.
- Giá trị vượt giới hạn được xử lý theo hợp đồng, không wrap âm.
- Dữ liệu lưu và dữ liệu trả về nhất quán.

Không chỉ assert “total >= 0” nếu yêu cầu còn quy định tổng chính xác. Một implementation có thể luôn trả 0 và vẫn vượt qua assertion yếu đó.

## 12. Property thất bại không phải lúc nào cũng là lỗi sản phẩm

Khi một property fail, cần phân loại nguyên nhân:

| Nhóm | Dấu hiệu | Hành động |
|---|---|---|
| Product defect | Đầu vào hợp lệ làm kết quả vi phạm yêu cầu | Ghi bug và giữ counterexample |
| Property/oracle defect | Quy tắc trong property không đúng đặc tả | Xác minh yêu cầu và sửa property |
| Generator defect | Generator tạo dữ liệu ngoài miền được phép | Sửa generator hoặc constraint |
| Shrinker defect | Shrunk input không còn hợp lệ hoặc không tái hiện | Kiểm tra shrink strategy |
| Environment issue | Phụ thuộc dịch vụ, thời gian hoặc cấu hình không ổn định | Kiểm soát môi trường và nguồn phụ thuộc |
| Flaky/concurrency issue | Lỗi chỉ xuất hiện theo lịch chạy hoặc cạnh tranh | Thu trace và kiểm soát scheduler |

Trước khi đánh dấu lỗi sản phẩm, xác nhận phản chứng nằm trong miền đầu vào hợp lệ theo yêu cầu. Nếu generator tạo dữ liệu ngoài miền, property có thể đang kiểm tra một hợp đồng khác với mục tiêu.

Không bỏ qua counterexample chỉ vì khó tái hiện. Hãy giữ artifact và phân loại trạng thái điều tra.

## 13. Lưu trữ artifact và tổ chức regression corpus

Một cấu trúc thư mục có thể dùng:

~~~text
test-artifacts/
  property-based/
    order-total-never-negative/
      PBT-ORDER-TOTAL-0042/
        manifest.yaml
        counterexample.json
        failure.log
        trace.jsonl
      regression/
        order-total-overflow-001.json
        order-total-zero-quantity-001.json
~~~

Các nguyên tắc:

- Mỗi lần thất bại có ID ổn định.
- Tên property và requirement được liên kết.
- Artifact không bị ghi đè khi có lần chạy mới.
- Regression corpus được review như mã test.
- Metadata chỉ rõ nguồn counterexample và phiên bản phát hiện.
- Có chính sách retention cho artifact tạm và artifact đã thành regression.
- CI có thể tải artifact từ lần chạy thất bại.

Nếu CI lưu artifact theo job/run ID, cần giữ liên kết giữa báo cáo test và file tải về. Đừng chỉ dựa vào log console vì log có thể bị cắt hoặc hết hạn.

### Checksum và tính toàn vẹn

Với payload lớn hoặc binary, lưu checksum cùng encoding và kích thước. Khi đọc lại:

1. Kiểm tra checksum.
2. Decode bằng codec đã khai báo.
3. Kiểm tra schema.
4. So sánh giá trị với bản manifest.
5. Chạy property với đầu vào đã đọc.

Checksum giúp phát hiện file bị thay đổi; nó không chứng minh nội dung là dữ liệu đúng. Vẫn cần xác minh schema và replay.

## 14. Bảo mật và quyền riêng tư của counterexample

Đầu vào phản chứng có thể chứa dữ liệu nhạy cảm nếu generator lấy từ bản sao dữ liệu thực, log hoặc fixture có nguồn gốc production. Trước khi lưu hoặc chia sẻ:

- Loại bỏ password, token, session ID, secret và khóa riêng.
- Không lưu thông tin cá nhân thật nếu không cần thiết.
- Dùng dữ liệu tổng hợp có cùng đặc tính gây lỗi.
- Giữ quan hệ và cấu trúc dữ liệu cần cho tái hiện.
- Hạn chế quyền truy cập artifact.
- Đặt thời hạn lưu và xóa theo chính sách.
- Tránh đưa payload nhạy cảm vào tên file, URL hoặc log công khai.

Redaction có thể làm thay đổi điều kiện gây lỗi. Nếu cần giữ cấu trúc, dùng dữ liệu thay thế có cùng kiểu, độ dài hoặc quan hệ cần thiết và xác minh lại phản chứng sau khi thay thế.

Nếu không thể khử nhạy cảm mà vẫn giữ khả năng tái hiện, lưu artifact trong nơi được kiểm soát quyền truy cập và chỉ chia sẻ bản đã xử lý an toàn.

## 15. Lỗi phụ thuộc thời gian, locale và môi trường

Seed không cố định được mọi yếu tố bên ngoài. Property có thể thất bại vì:

- Mốc thời gian hiện tại thay đổi.
- Múi giờ hoặc daylight saving khác nhau.
- Locale ảnh hưởng định dạng số hoặc sắp xếp.
- Phiên bản Unicode hoặc thư viện xử lý chuỗi khác nhau.
- Database có dữ liệu khác.
- API ngoài trả kết quả thay đổi.
- File hệ thống hoặc thứ tự thư mục khác nhau.

Khi các yếu tố này có ảnh hưởng:

- Dùng clock ảo hoặc truyền timestamp cố định.
- Cố định locale/timezone theo hợp đồng.
- Dùng fixture và stub dịch vụ ngoài.
- Ghi phiên bản thư viện/runtime có liên quan.
- Lưu dữ liệu đầu vào thực tế từ ranh giới tích hợp.
- Ghi cấu hình database hoặc schema version nếu cần.

Không lưu toàn bộ môi trường một cách máy móc. Xác định yếu tố nào có thể làm thay đổi property và ghi chúng.

## 16. Tái hiện lỗi không xác định và lỗi cạnh tranh

Một property có thể fail không ổn định khi nhiều thao tác chạy đồng thời. Seed của generator có thể tái tạo đầu vào nhưng không tái tạo thứ tự thread hoặc task.

Để tăng khả năng tái hiện:

1. Dùng scheduler hoặc runtime test có khả năng điều khiển thứ tự nếu có.
2. Lưu operation trace, điểm đồng bộ và thứ tự sự kiện.
3. Ghi các seed độc lập cho generator và scheduler nếu framework hỗ trợ.
4. Dùng clock ảo cho timeout và deadline.
5. Giữ cùng cấu hình mức song song.
6. Chạy exact replay nhiều lần để xác định tính ổn định.

Nếu không thể kiểm soát scheduler, ghi rõ reproduction rate và môi trường. Không tuyên bố đã tái hiện ổn định chỉ vì một lần chạy ngẫu nhiên khác cũng fail.

## 17. Chuyển counterexample thành regression test

Khi đã xác nhận lỗi sản phẩm:

1. Xác định quy tắc bị vi phạm.
2. Xác định phản chứng tối giản và dữ liệu đầu vào hợp lệ.
3. Tạo regression test cố định dùng chính counterexample.
4. Assertion phải kiểm tra hành vi đúng theo yêu cầu.
5. Giữ liên kết đến artifact gốc, seed và bug ID.
6. Chạy regression test trên phiên bản sửa.
7. Chạy lại property để tiếp tục tìm các phản chứng khác.

Regression test cố định giúp bảo đảm lỗi đã biết không tái xuất hiện. Property-based test tiếp tục khám phá các đầu vào ngoài tập ví dụ đã lưu. Hai loại test bổ sung cho nhau.

### Không thay property bằng một danh sách ví dụ

Nếu chỉ thêm counterexample vào một test cố định rồi xóa property, nhóm sẽ mất khả năng khám phá đầu vào mới. Giữ property tổng quát và thêm phản chứng như một ví dụ regression.

### Khi nào không đưa counterexample vào regression corpus?

Không nhất thiết giữ mọi phản chứng:

- Lỗi thuộc generator hoặc property đã được sửa, không phải hành vi SUT.
- Phản chứng trùng hoàn toàn với một ví dụ đã có.
- Đầu vào không hợp lệ ngoài miền yêu cầu và không thuộc mục tiêu kiểm tra.
- Artifact chứa dữ liệu nhạy cảm chưa thể xử lý an toàn.

Ngay cả khi không giữ làm regression, vẫn ghi quyết định loại bỏ và lý do theo quy trình quản lý lỗi phù hợp.

## 18. Quy trình điều tra từ CI

Khi CI báo property fail:

1. Mở báo cáo để lấy property ID, revision, seed và counterexample.
2. Tải toàn bộ artifact, không chỉ log đã rút gọn.
3. Kiểm tra checksum và schema nếu có.
4. Chạy exact replay bằng counterexample.
5. Chạy seed replay trong môi trường tương thích.
6. So sánh actual result với expected property.
7. Phân loại lỗi sản phẩm, property, generator, shrinker hoặc môi trường.
8. Tạo regression test nếu xác nhận lỗi sản phẩm.
9. Liên kết bug, commit sửa và artifact gốc.
10. Giữ lại kết quả replay và kết luận điều tra.

Nếu exact replay PASS nhưng seed replay FAIL hoặc ngược lại, kiểm tra phiên bản generator, shrink path, thứ tự chạy, trạng thái chia sẻ và môi trường. Sự khác biệt đó là dữ liệu điều tra, không nên xóa bằng cách chạy lại cho đến khi PASS.

## 19. Mẫu báo cáo counterexample

Một báo cáo ngắn có thể dùng mẫu:

~~~text
Failure ID: PBT-ORDER-TOTAL-0042
Property: order total is valid for all accepted inputs
Requirement: REQ-ORDER-PRICE-07
Code revision: <commit>

Reproduction:
  Framework: <name and version>
  Generator: <name and version>
  Seed: <exact seed>
  Shrink path: <path/token, if available>
  Settings: <examples, size, shrink limit, filters>

Counterexample:
  <exact typed input>

Expected:
  <property that must hold>

Actual:
  <observed value or exception>

Environment:
  <runtime, locale, timezone, relevant dependencies>

Replay:
  Exact replay: PASS/FAIL
  Seed replay: PASS/FAIL/NOT AVAILABLE

Disposition:
  PRODUCT_DEFECT / PROPERTY_DEFECT / GENERATOR_DEFECT /
  SHRINKER_DEFECT / ENVIRONMENT_ISSUE / UNDER_INVESTIGATION

Regression:
  <test ID or reason not added>
~~~

Các trường trong dấu ngoặc nhọn phải được thay bằng dữ liệu thật. Nếu framework không cung cấp shrink path hoặc không hỗ trợ exact replay, ghi NOT AVAILABLE thay vì tự tạo giá trị.

## 20. Những lỗi thường gặp khi lưu seed và counterexample

1. **Chỉ lưu seed.** Mất đầu vào cụ thể và có thể không tái hiện khi generator/framework đổi.
2. **Chỉ lưu counterexample.** Có thể phát lại lỗi nhưng không tái tạo quá trình sinh và shrink.
3. **Lưu đầu vào trước shrink nhưng bỏ đầu vào sau shrink.** Khó hiểu phản chứng tối giản mà framework tìm được.
4. **Không lưu phiên bản framework.** Cùng seed có thể sinh dữ liệu khác ở phiên bản mới.
5. **Không lưu cấu hình generator.** Số ví dụ, kích thước và filter có thể ảnh hưởng lần chạy.
6. **Serialize mất kiểu.** Missing, null, bytes, decimal hoặc thời gian có thể bị biến đổi.
7. **Tự chuẩn hóa dữ liệu.** Trim, đổi case hoặc sắp xếp có thể xóa điều kiện gây lỗi.
8. **Không lưu shrink path khi framework hỗ trợ.** Khó tái tạo chính xác quá trình thu nhỏ.
9. **Dựa vào seed để tái hiện race condition.** Thứ tự scheduler có thể không được cố định.
10. **Không kiểm tra artifact sau khi đọc lại.** File hỏng hoặc codec sai có thể tạo đầu vào khác.
11. **Không chuyển lỗi đã xác nhận thành regression test.** Lỗi có thể tái xuất hiện.
12. **Lưu dữ liệu nhạy cảm trong artifact.** Counterexample có thể làm lộ secret hoặc thông tin cá nhân.
13. **Xóa artifact sau lần replay PASS.** Lỗi không ổn định có thể mất dấu vết quan trọng.
14. **Bỏ property sau khi thêm ví dụ cố định.** Mất khả năng khám phá đầu vào mới.

## 21. Checklist trước khi đóng một property failure

- [ ] Đã ghi property ID, requirement và code revision.
- [ ] Đã lưu seed chính xác cùng kiểu và định dạng.
- [ ] Đã lưu phiên bản framework và generator.
- [ ] Đã lưu cấu hình số ví dụ, size, shrink limit và filter liên quan.
- [ ] Đã lưu generated input ban đầu nếu có.
- [ ] Đã lưu counterexample sau shrink.
- [ ] Đã lưu shrink path hoặc reproduction token nếu framework hỗ trợ.
- [ ] Serializer giữ nguyên kiểu, giá trị và khác biệt missing/null.
- [ ] Artifact đã được đọc lại và kiểm tra tính toàn vẹn.
- [ ] Exact replay đã được thử hoặc lý do không thể thực hiện được ghi rõ.
- [ ] Seed replay đã được thử trong môi trường tương thích.
- [ ] Runtime, locale, timezone và yếu tố môi trường liên quan đã được ghi.
- [ ] Artifact không lộ secret hoặc dữ liệu cá nhân ngoài phạm vi.
- [ ] Lỗi đã được phân loại đúng.
- [ ] Counterexample sản phẩm đã được xem xét để thêm regression test.
- [ ] Property tổng quát vẫn được duy trì để tiếp tục khám phá đầu vào.

## 22. Bài tập áp dụng

Một property kiểm tra chức năng tính phí vận chuyển:

~~~text
Với weight > 0 và zone thuộc tập hỗ trợ:
  shippingFee(weight, zone) >= 0
  fee không giảm khi weight tăng trong cùng zone
  cùng đầu vào luôn cho cùng kết quả trong cùng policy version
~~~

Trong một lần chạy, framework báo property thứ hai thất bại và shrink đầu vào về một cặp trọng lượng nhỏ.

Hãy thực hiện:

1. Xác định metadata cần lưu ngoài seed.
2. Phân biệt generated input ban đầu với counterexample sau shrink.
3. Thiết kế artifact có schema, framework version, generator version, seed, shrink path, cấu hình và typed input.
4. Xác định cách phát lại bằng seed và cách phát lại trực tiếp counterexample.
5. Xác định yếu tố môi trường có thể làm phí thay đổi, chẳng hạn policy version, locale hoặc dữ liệu cấu hình.
6. Viết regression test cố định cho counterexample đã xác nhận.
7. Xác định khi nào cần lưu trace bổ sung nếu lỗi phụ thuộc vào cập nhật policy đồng thời.
8. Đề xuất cách khử dữ liệu nhạy cảm nếu đầu vào lấy từ hồ sơ khách hàng thật.

**Tiêu chí tự đánh giá:** Có thể phát lại đầu vào chính xác; phân biệt seed và counterexample; biết giới hạn của seed; artifact giữ nguyên kiểu dữ liệu; lỗi được phân loại; phản chứng hợp lệ được chuyển thành regression test; dữ liệu lưu trữ an toàn.

Seed giúp tái tạo quá trình sinh dữ liệu trong điều kiện tương thích, còn counterexample lưu chính xác đầu vào đã làm thuộc tính thất bại. Khi nhóm giữ cả hai cùng metadata, shrink information và bằng chứng, lỗi property-based có thể được tái hiện, điều tra và chuyển thành regression test đáng tin cậy.
