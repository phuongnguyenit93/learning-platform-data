# Chuyển trường hợp được phát hiện thành test hồi quy xác định

Trong **VALIDATION_TESTING_TEST_DESIGN**, fuzzing tạo ra nhiều đầu vào để tìm lỗi mà bộ test ví dụ cố định có thể bỏ sót. Một lần chạy có thể phát hiện chương trình crash, assertion thất bại, treo, vượt giới hạn tài nguyên hoặc tạo trạng thái sai. Finding chỉ trở thành bằng chứng hồi quy hữu ích khi nhóm có thể tái hiện nó ổn định, hiểu điều kiện kích hoạt và đưa nó vào bộ test chạy lặp lại được.

Test hồi quy xác định (deterministic regression test) dùng đầu vào, trạng thái ban đầu và điều kiện thực thi được kiểm soát để kiểm tra một lỗi đã biết. Nó cần tái hiện đúng lớp hành vi gây lỗi, có assertion đủ mạnh để thất bại trên phiên bản bị lỗi và PASS sau khi sửa. Một seed hoặc một file corpus đơn lẻ có thể giúp tái hiện, nhưng chưa tự động trở thành regression test tốt.

Bài học này trình bày quy trình chuyển fuzz finding thành test hồi quy: bảo toàn bằng chứng, tái hiện, giảm thiểu đầu vào, xác định oracle, xây dựng harness xác định, kiểm tra trước/sau sửa và quản lý regression corpus lâu dài.

## 1. Từ fuzz finding đến regression test

Fuzzing thường chạy một target với nhiều đầu vào được sinh, biến đổi hoặc lấy từ corpus. Khi có lỗi, công cụ ghi nhận đầu vào làm lỗi và thông tin lần chạy. Finding có thể thuộc nhiều loại:

- Crash hoặc process thoát bất thường.
- Assertion hoặc invariant trong chương trình bị vi phạm.
- Sanitizer phát hiện lỗi bộ nhớ, undefined behavior hoặc truy cập không hợp lệ.
- Timeout, vòng lặp không kết thúc hoặc deadlock.
- Tiêu thụ CPU, bộ nhớ hoặc tài nguyên vượt ngưỡng.
- Kết quả nghiệp vụ sai nhưng chương trình vẫn chạy bình thường.
- Trạng thái dữ liệu bị hỏng hoặc khác với hợp đồng.

Quy trình tổng quát:

1. Giữ nguyên input và metadata gốc.
2. Xác nhận finding có thể tái hiện.
3. Phân loại lỗi và xác định oracle.
4. Giảm thiểu input nếu việc đó giúp hiểu lỗi.
5. Xây dựng một test độc lập với vòng fuzzing.
6. Kiểm tra test thất bại trên phiên bản bị lỗi.
7. Kiểm tra test PASS trên phiên bản đã sửa.
8. Đưa test và fixture vào vị trí phù hợp trong regression suite.
9. Giữ liên kết đến finding, issue và bản sửa.

Không xóa bằng chứng ban đầu sau khi có bản input nhỏ hơn. Input gốc có thể chứa điều kiện phụ hoặc tương tác nhiều bước mà quá trình giảm thiểu không giữ lại.

## 2. Phân biệt seed, input, corpus và regression test

Các khái niệm liên quan nhưng không thay thế cho nhau:

| Thành phần | Vai trò | Có đủ để làm regression test không? |
|---|---|---|
| Seed | Khởi tạo quá trình sinh dữ liệu giả ngẫu nhiên | Chưa; seed không mô tả trực tiếp input |
| Fuzz input | Dữ liệu cụ thể đã được đưa vào target | Có thể làm fixture nếu tái hiện và có assertion phù hợp |
| Corpus entry | Input được giữ để fuzz engine dùng lại hoặc biến đổi | Chưa chắc; corpus chủ yếu hỗ trợ khám phá |
| Minimized input | Input đã giảm kích thước nhưng vẫn giữ finding | Thường là fixture tốt, sau khi xác minh |
| Regression test | Test có setup, input, oracle, expected result và tiêu chí PASS/FAIL | Có; đây là bằng chứng hồi quy có thể chạy lặp lại |

Seed giúp tái tạo quá trình sinh trong điều kiện tương thích. Regression test nên ưu tiên lưu chính input đã gây lỗi và trạng thái cần thiết để chạy lại. Nếu chỉ lưu seed, thay đổi phiên bản fuzz engine, thứ tự corpus hoặc cấu hình có thể khiến input khác được sinh ra.

Một corpus entry vẫn có thể được chạy trong regression suite, nhưng cần một harness và tiêu chí kết quả rõ ràng. Việc một file nằm trong thư mục corpus không tự chứng minh test đã kiểm tra đúng lỗi.

## 3. Bảo toàn bằng chứng trước khi tái hiện

Khi fuzzing báo finding, giữ nguyên artifact trước mọi thao tác sửa hoặc giảm thiểu:

- Input gốc chính xác, ở dạng byte hoặc định dạng gốc.
- Kích thước input.
- Target và phiên bản mã.
- Command line hoặc cấu hình fuzz engine.
- Loại finding và thông báo lỗi.
- Stack trace, crash address hoặc sanitizer report nếu có.
- Seed, run ID, corpus state và metadata mà công cụ cung cấp.
- Runtime, compiler, sanitizer và kiến trúc có liên quan.
- Timeout, giới hạn bộ nhớ và các giới hạn tài nguyên.
- Trạng thái môi trường hoặc fixture bên ngoài.

Với input nhị phân, không copy qua trình soạn thảo văn bản nếu thao tác đó có thể thay đổi byte, encoding hoặc ký tự null. Dùng artifact gốc và kiểm tra checksum nếu quy trình hỗ trợ.

Với input dạng cấu trúc như JSON, XML, protobuf hoặc message, lưu cả byte gốc lẫn bản hiển thị đã giải mã nếu hữu ích. Bản hiển thị giúp điều tra, còn byte gốc bảo đảm có thể chạy lại đúng dữ liệu.

### Mẫu manifest finding

~~~yaml
findingId: FUZZ-PARSER-0042
target:
  name: parse_message
  sourceRevision: 7f3a91c
finding:
  kind: sanitizer-error
  summary: heap-buffer-overflow
input:
  artifact: input.bin
  sizeBytes: 37
  sha256: "<checksum-if-recorded>"
execution:
  runtime: "<runtime-version>"
  compiler: "<compiler-version>"
  sanitizer: "<sanitizer-configuration>"
  timeoutMs: 2000
  memoryLimitMb: 512
fuzzing:
  engine: "<engine-and-version>"
  seed: "<seed-if-supported>"
  runId: "<run-id>"
evidence:
  report: sanitizer-report.txt
  stackTrace: stack-trace.txt
~~~

Đây là mẫu minh họa. Các giá trị trong dấu ngoặc phải lấy từ lần chạy thật. Không tự điền seed hoặc checksum giả vào manifest của finding.

## 4. Xác nhận finding có thể tái hiện

Trước khi viết regression test, chạy lại input gốc trên đúng target và môi trường gần với lần phát hiện nhất có thể.

Các bước:

1. Checkout đúng revision đã ghi nhận.
2. Dùng đúng binary hoặc build configuration nếu có.
3. Dùng đúng sanitizer và runtime.
4. Giữ giới hạn timeout và tài nguyên tương đương.
5. Chạy chính xác input gốc.
6. Xác minh loại lỗi và vị trí lỗi có tương thích với finding ban đầu.
7. Lặp lại khi lỗi có dấu hiệu không ổn định.

Một finding chỉ tái hiện trong bản build có sanitizer không có nghĩa là nó không phải lỗi thật. Sanitizer có thể làm lộ hành vi bộ nhớ không hợp lệ vốn không crash trong build thông thường.

Nếu input gốc không tái hiện, đừng vội loại finding. Kiểm tra:

- Sai revision hoặc binary.
- Input bị thay đổi khi sao chép hoặc giải mã.
- Thiếu file, biến môi trường hoặc fixture.
- Khác biệt compiler, runtime hoặc sanitizer.
- Lỗi phụ thuộc thứ tự chạy, thời gian hoặc concurrency.
- Lỗi không xác định hoặc phụ thuộc trạng thái bên ngoài.

Ghi rõ kết quả tái hiện và môi trường. Không thay input gốc bằng một input khác mà không giữ liên kết với finding ban đầu.

## 5. Phân loại lỗi trước khi thiết kế assertion

Loại finding quyết định cách viết regression test:

| Finding | Điều regression test cần chứng minh |
|---|---|
| Crash | Target xử lý input mà không crash ngoài hợp đồng |
| Memory safety | Không còn truy cập bộ nhớ sai; chạy dưới sanitizer thích hợp |
| Undefined behavior | Không còn hành vi không xác định trong đường đi được kích hoạt |
| Assertion failure | Invariant hoặc điều kiện đã vi phạm nay được giữ |
| Sai kết quả | Output đúng theo oracle hoặc đặc tả |
| Timeout/hang | Hoàn tất trong giới hạn được quy định |
| Resource exhaustion | Dùng tài nguyên trong giới hạn có căn cứ |
| State corruption | Trạng thái sau xử lý thỏa invariant |
| Security validation failure | Input không vượt qua kiểm soát và không tạo tác động trái phép |

Không dùng một assertion chung như “không có exception” cho mọi loại lỗi. Ví dụ, với parser, input sai định dạng có thể được từ chối bằng một lỗi validation dự kiến. Regression test cần chứng minh parser từ chối an toàn, không crash hoặc truy cập bộ nhớ ngoài giới hạn.

## 6. Xác định oracle cho regression test

Oracle là căn cứ để quyết định kết quả đúng. Với fuzz finding, oracle có thể đến từ:

- Đặc tả hoặc hợp đồng API.
- Invariant nghiệp vụ.
- Schema hoặc grammar của định dạng.
- Reference implementation đã được xác minh.
- Kết quả tính độc lập từ dữ liệu nhỏ.
- Sanitizer hoặc runtime diagnostic.
- Trạng thái trước/sau và tác dụng phụ được phép.

Ví dụ với parser:

- Input hợp lệ phải được parse thành cấu trúc tương ứng.
- Input không hợp lệ phải được từ chối bằng lỗi validation có kiểm soát.
- Parser không được crash, đọc ngoài buffer hoặc treo.
- Không tạo trạng thái một phần không hợp lệ nếu hợp đồng yêu cầu xử lý nguyên tử.

Với lỗi sai kết quả, “không crash” là assertion quá yếu. Cần kiểm tra giá trị thực tế, quan hệ giữa các trường hoặc invariant mà finding đã vi phạm.

Với lỗi crash do input không hợp lệ, expected result có thể là một lỗi từ chối rõ ràng. Không bắt buộc mọi input fuzz đều phải được chấp nhận.

## 7. Giảm thiểu input mà không làm mất điều kiện gây lỗi

Minimization (giảm thiểu) giúp tìm input nhỏ hơn nhưng vẫn tái hiện cùng finding. Tùy loại input, có thể:

- Xóa byte hoặc đoạn dữ liệu.
- Rút ngắn chuỗi hoặc số phần tử.
- Bỏ trường hoặc node không cần thiết.
- Giảm độ sâu cấu trúc lồng nhau.
- Giảm giá trị số về gần biên.
- Bỏ bớt thao tác trong chuỗi sự kiện.
- Đơn giản hóa thứ tự hoặc trạng thái.

Mỗi bước giảm phải kiểm tra lại finding. Không được coi input nhỏ hơn là tương đương chỉ vì nó vẫn làm chương trình thoát bất thường; cần xác minh loại lỗi và nguyên nhân có liên quan.

### Quy trình giảm thiểu an toàn

1. Giữ bản gốc bất biến.
2. Tạo bản sao làm việc.
3. Xác định điều kiện thành công của reducer: cùng sanitizer signature, cùng assertion hoặc cùng oracle failure.
4. Thử một phép giảm.
5. Chạy lại target với timeout và môi trường phù hợp.
6. Chấp nhận phép giảm nếu finding mục tiêu vẫn được tái hiện.
7. Lặp lại đến khi không còn phép giảm có ích.
8. Lưu input tối giản riêng và ghi rõ cách tạo ra nó.

Với lỗi không ổn định, cần chạy nhiều lần hoặc đặt ngưỡng xác nhận. Nếu một input chỉ fail 1/20 lần, reducer không nên kết luận một lần PASS là đã làm mất lỗi.

### Không nhầm giảm thiểu với sửa dữ liệu

Reducer có thể loại phần dữ liệu không cần thiết, nhưng không được âm thầm thay đổi encoding, chuẩn hóa số hoặc chuyển loại dữ liệu. Nếu phải giải mã và tái tạo cấu trúc, cần xác minh byte cuối cùng vẫn kích hoạt cùng lỗi.

## 8. Xác định điều kiện tái hiện tối thiểu

Sau khi giảm input, phân tích điều gì là thiết yếu:

- Header hoặc magic bytes.
- Độ dài khai báo so với độ dài thực tế.
- Trường bắt buộc hoặc trường lặp.
- Giá trị biên.
- Ký tự đặc biệt hoặc chuỗi byte cụ thể.
- Thứ tự field hoặc event.
- Trạng thái trước khi nhận input.
- Số lần gọi hoặc trình tự thao tác.

Từ đó viết mô tả ngắn về trigger. Ví dụ:

~~~text
Trigger:
  Header declares payload length = 8.
  Actual payload contains 3 bytes.
  Parser reads the declared length before validating
  that the complete payload is available.

Observed failure:
  Out-of-bounds read in payload decoding.
~~~

Mô tả trigger giúp người review hiểu vì sao fixture được giữ và assertion đang bảo vệ điều gì. Tránh chỉ ghi “input 37 bytes làm parser crash”.

## 9. Xây dựng deterministic harness

Harness là lớp chuẩn bị trạng thái, đưa input vào target và quan sát kết quả. Để test xác định, harness cần kiểm soát:

- Cùng input bytes hoặc typed input.
- Cùng trạng thái ban đầu.
- Cùng cấu hình parser hoặc service.
- Cùng dependency/fixture.
- Cùng clock nếu logic phụ thuộc thời gian.
- Cùng locale, timezone và encoding khi có ảnh hưởng.
- Cùng random source hoặc inject deterministic random.
- Cùng giới hạn tài nguyên và timeout.
- Cleanup để test không ảnh hưởng lần chạy sau.

Harness không nên phụ thuộc vào thứ tự chạy của test khác hoặc dữ liệu dùng chung có thể thay đổi. Nếu target là stateful, tạo instance mới hoặc reset rõ ràng trước mỗi lần chạy.

### Ví dụ harness dạng khái niệm

~~~text
test "FUZZ-PARSER-0042 rejects truncated payload safely":
  input = loadFixture("parser-truncated-payload.bin")
  parser = createParser(config = fixedParserConfig)

  result = parser.parse(input)

  assert result is a controlled validation error
  assert parser has no partially committed state
  assert no crash, sanitizer error or out-of-bounds access occurs
~~~

Đây là pseudocode. Regression test thực tế phải dùng API và assertion của framework đang có trong dự án.

## 10. Kiểm tra tính xác định của test

Một regression test tốt phải cho kết quả ổn định khi chạy lặp lại trong cùng điều kiện.

Hãy kiểm tra:

- Cùng input cho cùng kết quả mong đợi.
- Không phụ thuộc random chưa được seed hoặc inject.
- Không phụ thuộc clock hệ thống khi thời gian không thuộc nội dung test.
- Không đọc dữ liệu ngoài đã thay đổi.
- Không phụ thuộc thứ tự test khác.
- Không chia sẻ mutable state giữa test song song.
- Không có race condition trong setup hoặc cleanup.
- Timeout có căn cứ và đủ để phân biệt hang với máy chạy chậm.

Nếu finding là concurrency bug, “xác định” có thể cần scheduler test, barrier hoặc lịch sự kiện được kiểm soát. Không nên dùng sleep cố định để hy vọng tái tạo đúng race.

### Randomness trong ứng dụng

Nếu target dùng random trong xử lý, có thể:

- Inject một random provider có seed cố định.
- Dùng fixture chứa kết quả random đã ghi lại nếu hợp đồng cho phép.
- Tách phần random khỏi phần logic cần kiểm tra.
- Ghi seed và mọi nguồn random liên quan.

Không sửa thuật toán sản phẩm chỉ để làm test xác định. Tạo seam trong harness hoặc dependency injection nếu kiến trúc cho phép.

## 11. Chọn assertion theo loại finding

### Crash hoặc process abort

Assertion:

- Process kết thúc theo kết quả bình thường của harness.
- Không có signal/crash ngoài dự kiến.
- Input được chấp nhận hoặc từ chối theo hợp đồng.

### Sanitizer finding

Assertion:

- Không còn báo cáo sanitizer thuộc loại lỗi mục tiêu.
- Không phát sinh lỗi bộ nhớ khác trên cùng đường đi.
- Kết quả vẫn đúng theo hợp đồng.

Không chỉ tắt sanitizer để test PASS. Regression test cần chạy ở cấu hình phát hiện được lỗi đã sửa.

### Sai kết quả nghiệp vụ

Assertion:

- Giá trị output đúng theo oracle.
- Các invariant liên quan được giữ.
- Trạng thái và tác dụng phụ đúng số lần.

### Timeout hoặc tiêu thụ tài nguyên

Assertion:

- Hoàn thành trong ngưỡng đã xác định trên môi trường test có kiểm soát.
- Không vượt giới hạn bộ nhớ hoặc số bước theo hợp đồng.
- Có thể dùng watchdog hoặc resource limit của harness.

Không đặt timeout quá thấp khiến test flaky hoặc quá cao khiến CI bị treo lâu.

## 12. Ví dụ: biến parser crash thành regression test

Giả sử fuzzing phát hiện parser đọc vượt buffer khi header khai báo payload dài hơn dữ liệu thực tế.

### Finding ban đầu

~~~text
Target:
  parse_packet(bytes)

Finding:
  AddressSanitizer reports heap-buffer-overflow.

Original input:
  packet-crash-original.bin

Expected contract:
  A truncated packet is rejected with a controlled parse error.
~~~

### Sau khi giảm thiểu

~~~text
Header:
  payload_length = 8

Actual payload:
  3 bytes

Trigger:
  Declared length exceeds available bytes.
~~~

### Regression test

~~~text
Test ID:
  REG-PARSER-0042

Given:
  A packet with declared payload length 8
  and only 3 payload bytes.

When:
  parse_packet receives the exact fixture bytes.

Then:
  The parser returns a controlled truncated-input error.
  The process does not crash.
  No sanitizer memory error is reported.
  No partial packet is committed to parser state.
~~~

Test này không khẳng định parser phải chấp nhận packet bị cắt cụt. Nó kiểm tra hệ thống từ chối an toàn theo hợp đồng.

## 13. Ví dụ: finding sai kết quả trong xử lý số

Giả sử fuzzing tìm được input làm hàm tính tổng tiền trả kết quả âm do overflow.

Đầu vào sau giảm thiểu có thể gồm:

~~~text
unitPriceMinor = 50000
quantity = 50000
~~~

Nếu miền nghiệp vụ cho phép hai giá trị này, regression test cần xác minh:

- Tổng được tính theo kiểu số và giới hạn đã quy định.
- Kết quả không wrap thành số âm.
- Nếu vượt miền biểu diễn, hệ thống trả lỗi overflow rõ ràng.
- Không ghi giá trị sai vào đơn hàng hoặc hóa đơn.

Không chỉ assert total >= 0 nếu yêu cầu quy định tổng chính xác. Một implementation trả 0 cho mọi input cũng vượt qua assertion đó. Dùng phép tính tham chiếu độc lập hoặc expected value đã tính từ đặc tả.

## 14. Ví dụ: finding treo hoặc tiêu thụ tài nguyên

Fuzzing có thể tìm một chuỗi lồng nhau làm parser đệ quy quá sâu hoặc một biểu thức gây thời gian xử lý tăng bất thường.

Regression test cần xác định:

- Kích thước hoặc độ sâu input gây vấn đề.
- Mức tài nguyên được phép theo yêu cầu.
- Timeout có ý nghĩa trong môi trường CI.
- Target có trả lỗi giới hạn độ sâu/kích thước có kiểm soát không.
- Sau khi từ chối, trạng thái và tài nguyên có được giải phóng không.

Ví dụ:

~~~text
Input:
  Nested structure at the supported depth limit + 1.

Expected:
  Reject with a depth-limit error.
  Complete within the test timeout.
  Do not exhaust the process memory.
  Release parser resources.
~~~

Không dùng một benchmark rộng để thay cho regression test nhỏ. Giữ fixture tối thiểu tái hiện lỗi và ngưỡng có căn cứ. Benchmark hiệu năng có thể là một kiểm tra riêng.

## 15. Từ corpus entry đến regression suite

Fuzz corpus và regression suite có mục tiêu khác nhau:

| Fuzz corpus | Regression suite |
|---|---|
| Cung cấp input cho engine khám phá và biến đổi | Bảo vệ hành vi đã biết |
| Có thể chứa input đa dạng, chưa tối giản | Ưu tiên fixture nhỏ, có ý nghĩa |
| Engine có thể chọn thứ tự và mutate input | Test chạy theo hợp đồng và oracle xác định |
| Mục tiêu tăng khám phá | Mục tiêu ngăn lỗi tái xuất hiện |
| Có thể phụ thuộc engine | Nên dễ chạy trong test pipeline thông thường |

Một input có thể được lưu ở cả hai nơi:

- Trong corpus để fuzz engine tiếp tục biến đổi quanh vùng input đó.
- Trong regression suite để xác minh lỗi cũ đã được sửa và không tái xuất hiện.

Không nhất thiết mọi corpus entry đều trở thành regression test. Chỉ giữ các finding có giá trị, input đại diện, hoặc ví dụ cần thiết để bảo vệ hành vi.

## 16. Tổ chức regression fixture

Có thể tổ chức theo target và loại finding:

~~~text
tests/
  regression/
    parser/
      REG-PARSER-0042/
        input.bin
        manifest.yaml
        expected.txt
    numeric/
      REG-ORDER-TOTAL-0017/
        input.json
        manifest.yaml
        expected.json
~~~

Quy ước:

- Mỗi fixture có ID ổn định.
- Tên file thể hiện target hoặc loại lỗi.
- Manifest liên kết finding gốc, issue và revision phát hiện.
- Input được giữ nguyên byte nếu encoding có ý nghĩa.
- Expected result mô tả hành vi theo hợp đồng.
- Test runner không phụ thuộc đường dẫn máy cá nhân.
- Fixture được review và quản lý phiên bản cùng mã test.

Nếu nhiều test dùng cùng một fixture, cần xác định quyền sở hữu và tránh một test sửa dữ liệu dùng chung làm ảnh hưởng test khác.

## 17. Giữ regression test nhỏ nhưng không làm mất ý nghĩa

Một test hồi quy nên dễ hiểu và dễ chẩn đoán. Có thể:

- Dùng một fixture nhỏ cho một trigger.
- Tách finding độc lập thành các test riêng.
- Dùng tên test mô tả điều kiện gây lỗi.
- Assert trực tiếp invariant hoặc kết quả bị vi phạm trước đây.
- Giữ setup tối thiểu và rõ ràng.

Không tách quá mức nếu lỗi chỉ xuất hiện do tương tác nhiều trường hoặc chuỗi thao tác. Khi đó, giữ một fixture có cấu trúc đầy đủ và mô tả vì sao các phần tử cần thiết.

Một input đã giảm thiểu không nhất thiết phải là input ngắn nhất tuyệt đối. Nó cần nhỏ đủ để dễ hiểu nhưng vẫn giữ đúng điều kiện gây lỗi và tái hiện ổn định.

## 18. Kiểm tra test trên phiên bản lỗi và phiên bản đã sửa

Một quy trình xác minh regression test mạnh gồm hai phía:

1. Chạy test trên revision bị lỗi: test phải FAIL theo đúng finding.
2. Chạy test trên revision đã sửa: test phải PASS.

Đây là bằng chứng test có khả năng phát hiện lỗi cũ và xác nhận bản sửa. Nếu chỉ chạy trên revision đã sửa, một test luôn PASS cũng có thể được chấp nhận nhầm.

Nếu không thể build revision cũ:

- Dùng binary hoặc container được lưu từ lần phát hiện nếu có.
- Dùng artifact sanitizer report và input gốc để xác minh.
- Ghi rõ giới hạn xác minh.
- Không tuyên bố đã chứng minh test fail trên revision cũ nếu chưa chạy được.

### Tránh test chỉ kiểm tra “không crash”

Với finding sai kết quả, test cần assert giá trị đúng. Với finding memory safety, test cần cấu hình sanitizer phù hợp. Với finding từ chối input, test cần kiểm tra loại lỗi và trạng thái sau từ chối.

Test phải thất bại khi hành vi lỗi cũ quay lại, không chỉ khi chương trình có một biểu hiện phụ không liên quan.

## 19. Quản lý flaky regression test

Một regression test không ổn định có thể làm nhóm mất niềm tin vào suite. Khi test lúc PASS lúc FAIL:

- Xác định randomness chưa kiểm soát.
- Kiểm tra clock và timezone.
- Kiểm tra dependency ngoài.
- Kiểm tra dữ liệu dùng chung và thứ tự chạy.
- Kiểm tra race condition.
- Kiểm tra timeout có quá chặt không.
- Kiểm tra sanitizer hoặc runtime có khác nhau giữa worker CI không.

Nếu finding gốc là flaky, test có thể cần kiểm soát scheduler, retry có giới hạn để thu thập bằng chứng hoặc một harness chuyên biệt. Không dùng retry vô hạn để che lỗi. Ghi tần suất tái hiện và điều kiện cần thiết.

Một regression test có retry vẫn phải có tiêu chí rõ ràng: ví dụ, lỗi xuất hiện ít nhất một lần trong N lần chạy theo một cấu hình đã xác định. Nếu không, retry có thể biến một test lỗi thành test PASS giả.

## 20. Liên kết regression test với yêu cầu và finding

Mỗi regression test nên truy vết được:

**Fuzz run → Finding ID → Input artifact → Trigger → Requirement/invariant → Regression test → Fix revision**

Ví dụ:

| Thành phần | Giá trị minh họa |
|---|---|
| Fuzz run | FUZZ-2026-104 |
| Finding | FUZZ-PARSER-0042 |
| Artifact | parser-truncated-payload.bin |
| Trigger | Header length lớn hơn payload thực |
| Requirement | REQ-PARSER-INPUT-03 |
| Regression test | REG-PARSER-0042 |
| Fix revision | commit chứa kiểm tra độ dài trước khi đọc |

Liên kết này giúp reviewer hiểu test bảo vệ lỗi nào và vì sao fixture cần tồn tại. Không đưa dữ liệu nhạy cảm vào tên test hoặc report.

## 21. Bảo mật khi lưu và chạy lại fuzz input

Fuzz input có thể chứa dữ liệu nhạy cảm nếu corpus được tạo từ mẫu thực, traffic hoặc file sản xuất. Trước khi đưa vào repository:

- Loại bỏ token, password, khóa và thông tin cá nhân.
- Dùng dữ liệu tổng hợp nếu vẫn giữ được điều kiện gây lỗi.
- Xác minh input không chứa mã độc hoặc nội dung không phù hợp với pipeline.
- Hạn chế quyền truy cập artifact nhạy cảm.
- Không chạy fixture trên hệ thống production.
- Dùng sandbox và giới hạn tài nguyên khi phát lại input không tin cậy.
- Ghi nguồn và quyền sử dụng fixture khi cần.

Việc khử nhạy cảm có thể làm thay đổi byte gây lỗi. Sau khi thay dữ liệu, phải xác minh lại finding hoặc tạo một regression fixture tổng hợp có cùng trigger đã được chứng minh.

## 22. Tích hợp regression test vào CI

Regression test từ fuzzing nên chạy ở giai đoạn phù hợp với thời gian và yêu cầu phát hiện:

- Test nhỏ, nhanh: chạy trong suite thường xuyên.
- Test sanitizer: chạy ở job có compiler/runtime và sanitizer tương ứng.
- Test timeout hoặc resource limit: chạy trong job có giới hạn và môi trường ổn định.
- Corpus fuzzing dài: chạy riêng theo lịch hoặc pipeline chuyên dụng.

CI cần:

- Báo test ID và finding ID khi thất bại.
- Lưu artifact đầu vào và log khi lỗi.
- Giữ cùng fixture giữa các nền tảng nếu định dạng cho phép.
- Không phụ thuộc đường dẫn cục bộ.
- Có timeout và cleanup.
- Báo rõ sanitizer/configuration đã dùng.

Không đưa toàn bộ vòng fuzz dài vào mỗi lần chạy unit test nếu chi phí không phù hợp. Regression fixture nhỏ có thể chạy nhanh; fuzzing tiếp tục khám phá ở job riêng.

## 23. Khi nào cần giữ cả input gốc và input đã giảm thiểu?

Giữ cả hai khi:

- Input gốc có nhiều phần tương tác hoặc trạng thái.
- Reducer làm thay đổi cấu trúc có thể liên quan.
- Lỗi chỉ tái hiện không ổn định.
- Có nhiều sanitizer signature hoặc nhiều đường lỗi.
- Cần điều tra thêm một finding liên quan.
- Input gốc là bằng chứng cần lưu theo quy trình.

Chỉ dùng input đã giảm thiểu làm fixture regression khi đã xác minh nó tái hiện đúng finding và assertion đủ mạnh. Input gốc vẫn nên được giữ như artifact nguồn nếu có giá trị điều tra.

Nếu input gốc quá lớn, có thể lưu trong kho artifact riêng và giữ checksum, ID, đường dẫn truy xuất trong manifest. Không làm mất liên kết từ regression test đến artifact nguồn.

## 24. Những lỗi thường gặp khi chuyển fuzz finding thành regression test

1. **Chỉ lưu seed.** Không giữ input chính xác đã gây lỗi.
2. **Ghi đè input gốc khi minimize.** Mất bằng chứng ban đầu.
3. **Không xác nhận finding trước khi viết test.** Có thể kiểm tra nhầm lỗi môi trường hoặc generator.
4. **Reducer làm mất trigger.** Input mới không còn tái hiện cùng lỗi.
5. **Chỉ assert không crash.** Bỏ sót sai kết quả hoặc invariant nghiệp vụ.
6. **Dùng input không hợp lệ nhưng kỳ vọng được chấp nhận.** Sai hợp đồng của target.
7. **Harness phụ thuộc trạng thái bên ngoài.** Test không xác định.
8. **Không kiểm soát random hoặc clock.** Kết quả thay đổi giữa các lần chạy.
9. **Không chạy trên revision lỗi.** Chưa chứng minh test bắt được regression cũ.
10. **Chỉ giữ trong fuzz corpus.** Lỗi có thể không được chạy trong suite hồi quy.
11. **Đưa mọi corpus entry vào regression suite.** Suite phình to và khó bảo trì.
12. **Không lưu metadata.** Khó tái hiện khác biệt compiler, sanitizer hoặc runtime.
13. **Đặt timeout tùy tiện.** Test flaky hoặc không phát hiện hang.
14. **Không bảo vệ dữ liệu nhạy cảm.** Fixture làm lộ secret hoặc thông tin cá nhân.
15. **Không liên kết finding với test và bản sửa.** Mất khả năng truy vết.

## 25. Checklist chuyển finding thành regression test

- [ ] Input gốc được giữ nguyên và có thể truy xuất.
- [ ] Metadata của fuzz run, target, revision và môi trường được ghi.
- [ ] Finding được tái hiện hoặc giới hạn tái hiện được mô tả.
- [ ] Loại finding và oracle được xác định.
- [ ] Input đã giảm thiểu vẫn tái hiện đúng finding mục tiêu.
- [ ] Trigger được mô tả bằng điều kiện cụ thể.
- [ ] Harness kiểm soát input, trạng thái, dependency và randomness.
- [ ] Timeout và giới hạn tài nguyên có căn cứ.
- [ ] Assertion kiểm tra đúng hành vi bị lỗi trước đây.
- [ ] Test thất bại trên revision lỗi khi có thể xác minh.
- [ ] Test PASS trên revision đã sửa.
- [ ] Fixture được đặt trong regression suite phù hợp.
- [ ] Corpus entry được giữ riêng khi cần tiếp tục fuzz.
- [ ] Finding, requirement, test ID và fix revision có liên kết.
- [ ] Artifact không chứa dữ liệu nhạy cảm ngoài phạm vi.
- [ ] Test chạy ổn định qua nhiều lần và trong CI.

## 26. Bài tập áp dụng

Một bộ giải mã thông điệp nhận đầu vào nhị phân. Fuzzing phát hiện lỗi khi trường độ dài trong header lớn hơn số byte payload còn lại. Sanitizer báo truy cập vượt giới hạn buffer.

Hãy thực hiện:

1. Liệt kê artifact và metadata cần giữ từ fuzz run ban đầu.
2. Xác định cách tái hiện input trên đúng revision và sanitizer.
3. Đề xuất các phép giảm input nhưng vẫn giữ quan hệ giữa độ dài khai báo và payload thực.
4. Viết trigger tối thiểu bằng ngôn ngữ nghiệp vụ/kỹ thuật.
5. Xác định expected behavior: từ chối có kiểm soát, không crash và không commit trạng thái một phần.
6. Thiết kế deterministic harness có fixture bytes, parser instance mới, timeout và cleanup.
7. Viết regression test với assertion phù hợp.
8. Nêu cách chứng minh test FAIL trên revision lỗi và PASS sau bản sửa.
9. Quyết định fixture nào vào regression suite và input nào tiếp tục nằm trong fuzz corpus.
10. Xác định cách bảo vệ fixture nếu input gốc có dữ liệu nhạy cảm.

**Tiêu chí tự đánh giá:** Input gốc không bị mất; input giảm thiểu vẫn tái hiện đúng finding; harness ổn định; assertion kiểm tra đúng hợp đồng từ chối; test phát hiện lỗi cũ và xác nhận bản sửa; finding có liên kết truy vết.

Fuzzing mở rộng khả năng khám phá đầu vào, còn regression test giữ lại bằng chứng của những lỗi đã biết. Khi input gốc được bảo toàn, trigger được xác định, harness được kiểm soát và assertion gắn với hợp đồng, mỗi finding có giá trị có thể trở thành một test hồi quy xác định giúp ngăn lỗi quay lại.
