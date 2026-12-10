# Phân biệt sinh test ngẫu nhiên, fuzzing và kiểm thử dựa thuộc tính

## Mục tiêu học tập

Sau bài học, bạn có thể phân biệt sinh test ngẫu nhiên (random test generation), fuzzing và kiểm thử dựa thuộc tính (Property-Based Testing – PBT); nhận biết mục tiêu, cách chọn dữ liệu và oracle của từng cách; hiểu các kiểu fuzzing phổ biến; chọn kỹ thuật phù hợp với parser, API, thuật toán và quy tắc nghiệp vụ; kết hợp các kỹ thuật mà không nhầm lẫn số lượng đầu vào với chất lượng bằng chứng; và tổ chức kết quả để lỗi có thể tái hiện, điều tra và chuyển thành regression test.

## 1. Vì sao cần phân biệt ba cách tiếp cận?

Trong kiểm thử phần mềm, nhóm có thể tạo rất nhiều đầu vào bằng chương trình thay vì viết từng ví dụ thủ công. Các đầu vào có thể được chọn ngẫu nhiên, được tạo theo cấu trúc, được biến đổi từ một tập dữ liệu có sẵn hoặc được sinh theo mô hình nghiệp vụ. Những cách làm này thường được gọi chung bằng các thuật ngữ random testing, fuzzing và property-based testing.

Ba khái niệm có vùng giao nhau nhưng không đồng nghĩa:

- **Sinh test ngẫu nhiên** mô tả cách chọn hoặc tạo đầu vào bằng một cơ chế ngẫu nhiên hay giả ngẫu nhiên.
- **Fuzzing** tập trung khám phá phản ứng của chương trình trước nhiều đầu vào, đặc biệt là đầu vào bất thường, sai định dạng, ở biên hoặc có khả năng kích hoạt lỗi. Fuzzer có thể dùng dữ liệu ngẫu nhiên, biến đổi dữ liệu mẫu hoặc phản hồi coverage để chọn đầu vào tiếp theo.
- **Kiểm thử dựa thuộc tính (PBT)** mô tả cách đặc tả hành vi bằng thuộc tính hoặc invariant cần đúng trên một miền đầu vào. Framework sinh nhiều ví dụ để kiểm tra thuộc tính và thường hỗ trợ thu nhỏ phản chứng.

Điểm khác biệt quan trọng là mục tiêu kiểm tra và oracle. Random generation là một cách lấy mẫu dữ liệu; fuzzing là một chiến lược khám phá robustness và hành vi lỗi; PBT là một cách mô tả điều đúng cần được duy trì. Một bộ PBT có thể sử dụng generator ngẫu nhiên. Một fuzzer có thể dùng đầu vào ngẫu nhiên hoặc đầu vào được sinh theo grammar. Vì vậy, một chiến dịch kiểm thử có thể kết hợp cả ba.

## 2. Sinh test ngẫu nhiên (Random Test Generation)

Sinh test ngẫu nhiên tạo đầu vào bằng cách lấy giá trị từ một phân phối hoặc quy tắc lựa chọn. Cách đơn giản nhất là chọn ngẫu nhiên từng trường, tạo nhiều bộ dữ liệu và chạy chương trình với từng bộ.

Ví dụ, một API tạo hồ sơ khách hàng có thể nhận:
- Tên với độ dài ngẫu nhiên.
- Tuổi trong một khoảng được chọn.
- Địa chỉ email từ một tập ký tự.
- Trạng thái tài khoản được chọn trong các giá trị cho phép.
- Số lượng đơn hàng ngẫu nhiên.

Test có thể chạy hàng nghìn tổ hợp để phát hiện lỗi mà bộ ví dụ thủ công chưa bao phủ.

### 2.1. Các cách sinh dữ liệu ngẫu nhiên

- **Uniform random:** chọn đều trong một miền, ví dụ số nguyên từ 0 đến 100.
- **Weighted random:** chọn theo trọng số, ví dụ 80% dữ liệu hợp lệ và 20% dữ liệu sai định dạng.
- **Boundary-biased random:** tăng xác suất chọn giá trị gần giới hạn như 0, 1, giới hạn tối đa và ngay bên ngoài giới hạn.
- **Distribution-based:** chọn theo phân phối gần với dữ liệu thực tế, ví dụ kích thước payload thường gặp.
- **Combinatorial random:** chọn tổ hợp nhiều tham số, có thể theo phân phối hoặc thuật toán bao phủ tổ hợp.

Phân phối quyết định phần nào của miền dữ liệu được khám phá thường xuyên. Chọn đều trên miền rất rộng có thể hiếm khi tạo ra giá trị quan trọng. Ví dụ, nếu một lỗi chỉ xảy ra khi số tiền đúng bằng ngưỡng 100.000, việc chọn ngẫu nhiên từ 0 tới một tỷ có thể gần như không bao giờ tạo đúng giá trị đó.

### 2.2. Ưu điểm và giới hạn

Sinh ngẫu nhiên dễ bắt đầu, có thể tạo lượng dữ liệu lớn và hữu ích khi miền đầu vào rộng. Nó có thể tìm ra tổ hợp mà người viết test không nghĩ tới.

Tuy nhiên, random generation đơn giản có một số giới hạn:
- Dữ liệu có thể không hợp lệ hoặc không có ý nghĩa nghiệp vụ.
- Các giá trị quan trọng có thể ít được chọn.
- Không có oracle rõ ràng thì test chỉ chạy mà không biết kết quả nào là sai.
- Lỗi khó tái hiện nếu không lưu seed và đầu vào.
- Nhiều lần chạy có thể lặp lại những vùng dữ liệu ít giá trị.
- Việc tăng số lượng test không bảo đảm tăng độ bao phủ hành vi.

Random test tốt cần xác định miền dữ liệu, phân phối, expected result hoặc oracle, cách tái hiện và cách ưu tiên vùng rủi ro.

## 3. Fuzzing là gì?

**Fuzzing** là kỹ thuật tự động đưa một lượng lớn đầu vào vào chương trình để tìm lỗi trong quá trình phân tích, xử lý hoặc thực thi. Fuzzing đặc biệt hữu ích với parser, bộ giải mã, thư viện xử lý file, giao thức mạng, API, trình biên dịch và các thành phần nhận dữ liệu từ nguồn không đáng tin cậy.

Đầu vào fuzz có thể:
- Hợp lệ và gần với dữ liệu thực tế.
- Hợp lệ một phần.
- Sai định dạng hoặc thiếu trường.
- Có kích thước rất nhỏ hoặc rất lớn.
- Có giá trị ở sát giới hạn.
- Có cấu trúc lồng sâu hoặc lặp bất thường.
- Chứa byte, ký tự hoặc chuỗi mã hóa đặc biệt.
- Được tạo bằng cách sửa đổi một đầu vào mẫu.

Fuzzing thường tìm các vấn đề như crash, truy cập bộ nhớ sai, lỗi phân tích, assertion bị phá vỡ, vòng lặp không kết thúc, tiêu thụ tài nguyên quá mức hoặc hành vi không nhất quán. Tùy oracle, fuzzing cũng có thể phát hiện sai lệch logic và vi phạm invariant.

### 3.1. Một vòng fuzzing cơ bản

1. Chọn mục tiêu (target), chẳng hạn hàm parse một payload.
2. Xác định định dạng đầu vào và cách gọi target.
3. Chuẩn bị corpus ban đầu nếu cần.
4. Sinh hoặc biến đổi một đầu vào.
5. Đưa đầu vào vào target trong môi trường kiểm thử.
6. Quan sát crash, exception ngoài dự kiến, sanitizer, timeout, mức tiêu thụ tài nguyên hoặc oracle khác.
7. Lưu đầu vào gây lỗi và thông tin thực thi.
8. Thu nhỏ hoặc đơn giản hóa đầu vào để điều tra.
9. Sửa lỗi và thêm regression test.
10. Tiếp tục fuzz để tìm các lỗi liên quan.

Fuzzing thường chạy lặp lại trong thời gian dài. Một chiến dịch cần giới hạn tài nguyên, giám sát tiến trình, cách lưu corpus và cơ chế cô lập target để một đầu vào lỗi không làm ảnh hưởng môi trường khác.

### 3.2. Fuzzing không chỉ là gửi dữ liệu rác

Một cách hiểu sai là fuzzing chỉ tạo chuỗi ngẫu nhiên vô nghĩa rồi gửi vào chương trình. Dữ liệu ngẫu nhiên hoàn toàn có thể hữu ích, nhưng nhiều target cần đầu vào có cấu trúc để đi sâu vào logic.

Ví dụ, nếu parser yêu cầu header hợp lệ trước khi xử lý phần body, byte ngẫu nhiên có thể bị từ chối ngay ở bước đầu. Fuzzer có cấu trúc hoặc coverage-guided có thể bắt đầu từ một file hợp lệ rồi biến đổi kích thước, trường, độ dài, thứ tự và nội dung để đi sâu hơn.

Fuzzing hiệu quả thường kết hợp:
- Corpus gồm ví dụ hợp lệ và các trường hợp đặc biệt.
- Biến đổi cấu trúc hoặc byte.
- Phản hồi coverage hoặc tín hiệu mục tiêu.
- Giới hạn thời gian, kích thước và tài nguyên.
- Oracle phù hợp với loại lỗi cần tìm.

## 4. Các kiểu fuzzing phổ biến

### 4.1. Dumb/random fuzzing

Dumb fuzzing tạo đầu vào ngẫu nhiên mà không cần hiểu cấu trúc hoặc nội dung của định dạng. Có thể tạo byte ngẫu nhiên, chuỗi ngẫu nhiên hoặc thay đổi độ dài.

Cách này dễ triển khai và có thể tìm lỗi trong parser chịu được đầu vào rất tùy ý. Nhưng nếu target yêu cầu cấu trúc phức tạp, hầu hết đầu vào có thể bị từ chối sớm, khiến phần logic sâu không được khám phá.

### 4.2. Mutation-based fuzzing

Mutation-based fuzzing bắt đầu từ corpus đầu vào rồi biến đổi chúng. Các phép biến đổi có thể gồm:
- Thay một byte hoặc một nhóm byte.
- Chèn hoặc xóa byte.
- Lặp lại một đoạn.
- Thay đổi giá trị độ dài, offset hoặc checksum.
- Thay token hoặc trường.
- Hoán đổi thứ tự thành phần khi định dạng cho phép.
- Tạo giá trị sát giới hạn.

Cách này giữ lại một phần cấu trúc từ đầu vào gốc nên có thể đi sâu hơn random byte thuần túy.

### 4.3. Generation-based hoặc grammar-based fuzzing

Generation-based fuzzing sinh đầu vào từ mô hình định dạng hoặc grammar. Ví dụ, một grammar JSON có thể tạo object, array, string, number và literal theo cấu trúc hợp lệ. Sau đó fuzzer có thể tạo biến thể sai định dạng có chủ đích.

Cách này phù hợp với parser, compiler, giao thức và định dạng file có cấu trúc. Cần có grammar đủ đúng và đủ linh hoạt để tạo cả đầu vào hợp lệ, bất thường và ở ranh giới.

### 4.4. Coverage-guided fuzzing

Coverage-guided fuzzing dùng phản hồi từ chương trình, thường là các nhánh hoặc phần mã đã được thực thi, để ưu tiên đầu vào có khả năng khám phá đường đi mới. Khi một đầu vào kích hoạt vùng code chưa được quan sát, fuzzer có thể giữ nó trong corpus và tiếp tục biến đổi.

Cách này giúp tập trung ngân sách fuzzing vào các đầu vào có giá trị khám phá. Tuy nhiên, coverage tăng không tự chứng minh hành vi đúng. Fuzzer vẫn cần oracle để nhận biết lỗi và cần kiểm tra các rủi ro logic không biểu hiện thành crash.

### 4.5. Protocol/API fuzzing

Protocol hoặc API fuzzing đưa dữ liệu bất thường vào request, header, tham số, message sequence hoặc payload. Các mục tiêu thường gồm:
- Xử lý trường thiếu hoặc lặp.
- Kiểm tra độ dài và kiểu dữ liệu.
- Kiểm tra encoding và ký tự đặc biệt.
- Kiểm tra thứ tự message.
- Kiểm tra timeout, retry và dữ liệu trùng.
- Kiểm tra giới hạn kích thước, số lượng và tốc độ.
- Xác minh lỗi được trả về an toàn và trạng thái không bị hỏng.

Cần dùng môi trường kiểm thử được kiểm soát, dữ liệu giả lập và giới hạn tải. Không chạy chiến dịch tạo tải bất thường trên dịch vụ production nếu chưa có quy trình cho phép.

## 5. Kiểm thử dựa thuộc tính (Property-Based Testing)

PBT bắt đầu bằng việc mô tả một thuộc tính cần đúng trên một miền đầu vào. Framework tạo nhiều đầu vào từ strategy hoặc generator rồi đánh giá thuộc tính trên từng đầu vào.

Ví dụ:
- Với mọi danh sách số, sắp xếp không làm thay đổi đa tập phần tử.
- Với mọi chuỗi hợp lệ, parse rồi serialize phải giữ nguyên ý nghĩa dữ liệu.
- Với mọi số tiền hợp lệ, phép tính tổng dòng phải khớp tổng hóa đơn theo quy tắc làm tròn.
- Với mọi giao dịch bị từ chối, số dư không thay đổi.
- Với mọi yêu cầu có cùng idempotency key, việc gửi lại không tạo thêm tác động.

PBT không chỉ hỏi chương trình có crash hay không. Nó kiểm tra một quan hệ hoặc invariant đã được xác định.

### 5.1. Các thành phần của một property test

Một property test thường có:

- **Property:** quy luật phải đúng.
- **Input strategy/generator:** cách tạo dữ liệu và miền dữ liệu.
- **Precondition/assumption:** điều kiện để thuộc tính áp dụng.
- **Oracle/assertion:** cách xác định pass hoặc fail.
- **Execution configuration:** số ví dụ, giới hạn thời gian, seed và các tùy chọn.
- **Shrinking:** cách rút gọn phản chứng khi thuộc tính thất bại.

Property cần có căn cứ từ yêu cầu, hợp đồng hoặc invariant. Nếu property sai, PBT có thể báo lỗi giả hoặc khiến nhóm sửa đúng hành vi thành sai.

### 5.2. PBT có dùng ngẫu nhiên không?

Nhiều framework PBT sử dụng generator giả ngẫu nhiên để khám phá nhiều dữ liệu. Tuy nhiên, bản chất của PBT không phải là ngẫu nhiên; đó là kiểm tra một thuộc tính trên miền đầu vào được mô tả.

Generator có thể ưu tiên giá trị biên, tạo cấu trúc theo grammar, phụ thuộc vào trường trước hoặc dùng dữ liệu cố định. Framework thường cung cấp seed để tái hiện. Vì vậy, không nên định nghĩa PBT đơn giản là “random testing có assertion”; PBT cần thuộc tính được mô tả có hệ thống và miền dữ liệu được xác định.

### 5.3. PBT và shrinking

Khi property thất bại, nhiều framework PBT thử shrink đầu vào để tìm phản chứng dễ hiểu hơn. Shrinking không phải là mục tiêu riêng của mọi cách fuzzing và random testing, dù các công cụ fuzzing cũng có thể cung cấp cơ chế minimize hoặc testcase reduction.

Đối với chi tiết về cách giữ failure predicate, rút gọn dữ liệu có cấu trúc và phân biệt 1-minimal với global minimum, hãy áp dụng kiến thức về shrinking. Trong bài này, trọng tâm là phân biệt mục tiêu và cách sử dụng ba phương pháp.

## 6. So sánh trực tiếp ba cách tiếp cận

| Tiêu chí | Sinh test ngẫu nhiên | Fuzzing | Property-Based Testing |
|---|---|---|---|
| Trọng tâm | Lấy mẫu nhiều đầu vào | Khám phá lỗi khi xử lý đầu vào | Kiểm tra thuộc tính trên miền đầu vào |
| Cách tạo dữ liệu | Random hoặc phân phối đã chọn | Random, mutation, grammar, corpus, coverage feedback | Strategy/generator theo kiểu và ràng buộc |
| Đầu vào | Có thể hợp lệ hoặc không tùy generator | Thường chú trọng đầu vào bất thường và đa dạng; cũng có thể hợp lệ | Thường mô tả miền đầu vào mà property áp dụng |
| Oracle | Cần được thiết kế riêng | Crash, sanitizer, timeout, invariant, differential hoặc oracle khác | Property/assertion được đặc tả |
| Feedback | Thường không có nếu chỉ lấy mẫu | Có thể dùng coverage hoặc tín hiệu mục tiêu | Kết quả property và dữ liệu phản chứng |
| Thu nhỏ lỗi | Không mặc định có | Một số fuzzer có testcase minimization | Thường có shrinking tích hợp |
| Điểm mạnh | Dễ bắt đầu, tạo nhiều biến thể | Tìm lỗi robustness và đường đi khó tiếp cận | Kiểm tra quy luật tổng quát và quan hệ dữ liệu |
| Giới hạn | Có thể bỏ sót vùng hiếm, thiếu oracle | Coverage hoặc crash không bao quát mọi lỗi logic | Property/generator sai hoặc miền thiếu sẽ làm kết quả yếu |
| Đầu ra thường gặp | Bộ đầu vào và kết quả chạy | Corpus, crash, sanitizer report, testcase | Property pass/fail, counterexample, seed và shrink result |

Bảng này mô tả xu hướng phổ biến. Công cụ thực tế có thể kết hợp nhiều đặc tính, ví dụ PBT có generator ngẫu nhiên và shrinking, hoặc fuzzer dùng grammar và oracle theo invariant.

## 7. Cùng một target, ba cách kiểm thử khác nhau

Giả sử có hàm parse một chuỗi biểu diễn số lượng đơn hàng. Hợp đồng quy định:
- Chấp nhận số nguyên thập phân không âm.
- Từ chối chuỗi rỗng, ký tự không phải số, số âm và giá trị vượt giới hạn.
- Không được crash hoặc làm thay đổi trạng thái hệ thống khi đầu vào sai.
- Giá trị tối đa được cấu hình là 10.000.

### 7.1. Sinh test ngẫu nhiên

Một generator đơn giản chọn chuỗi có độ dài ngẫu nhiên và ký tự từ chữ số, chữ cái, dấu trừ, khoảng trắng. Test chạy một số lượng mẫu và ghi lại phản hồi.

Ví dụ các đầu vào có thể là:
- "0"
- "17"
- "-3"
- "12x"
- ""
- "10001"

Nếu chỉ sinh ký tự đồng đều, có thể hiếm khi tạo ra chuỗi số dài đúng ngưỡng hoặc chuỗi hợp lệ. Cần phân phối có chủ đích và expected result cho các nhóm dữ liệu.

### 7.2. Fuzzing

Fuzzer có thể bắt đầu từ các chuỗi hợp lệ như "0", "17" và "10000", rồi:
- Chèn ký tự lạ.
- Xóa ký tự.
- Lặp dấu trừ.
- Tạo chuỗi rất dài.
- Thay đổi encoding.
- Chèn byte null.
- Biến đổi độ dài hoặc dấu phân cách.

Oracle có thể kiểm tra parser không crash, không treo, không vượt tài nguyên, không truy cập sai bộ nhớ và trả lỗi theo hợp đồng. Nếu parser trả một số lượng, có thể kiểm tra thêm invariant: kết quả phải nằm trong miền cho phép.

### 7.3. Property-Based Testing

Một property có thể là:

**Với mọi số nguyên n trong khoảng 0 đến 10.000, parse(format(n)) phải trả lại n.**

Một property khác:

**Với mọi chuỗi không thuộc grammar số nguyên không âm hoặc biểu diễn giá trị vượt giới hạn, parser phải từ chối theo hợp đồng và không tạo tác động phụ.**

Generator tạo số nguyên hợp lệ hoặc chuỗi thuộc từng lớp sai. Assertion so sánh kết quả parse với expected value hoặc mã lỗi đã quy định.

### 7.4. Điều gì mỗi cách có thể phát hiện?

- Random generation có thể tình cờ tìm được chuỗi lạ mà nhóm chưa nghĩ tới.
- Fuzzing có thể tìm lỗi parser khi xử lý byte lạ, chuỗi rất dài hoặc cấu trúc bất thường.
- PBT có thể kiểm tra một quy luật trên nhiều số hợp lệ, ví dụ round-trip không mất giá trị.

Một lỗi có thể được tìm bởi nhiều cách. Điều quan trọng là giữ đầu vào gây lỗi, hiểu oracle nào đã phát hiện và chuyển nó thành regression test phù hợp.

## 8. Oracle: làm sao biết đầu vào đã làm hệ thống sai?

Không có oracle phù hợp, một chiến dịch có thể chạy hàng triệu đầu vào mà không đưa ra kết luận đáng tin cậy. Oracle là cơ chế xác định kết quả đúng hoặc phát hiện dấu hiệu lỗi.

### 8.1. Oracle cho random testing

Có thể dùng:
- Giá trị expected được tính trước.
- Kết quả từ một implementation tham chiếu.
- Quy tắc miền dữ liệu.
- Invariant sau thao tác.
- So sánh kết quả giữa các lần chạy hoặc cấu hình.

Không nên chỉ ghi nhận chương trình kết thúc bình thường là pass nếu hợp đồng yêu cầu một kết quả cụ thể.

### 8.2. Oracle cho fuzzing

Các oracle phổ biến:
- **Crash oracle:** tiến trình bị dừng bất thường.
- **Sanitizer oracle:** công cụ phát hiện truy cập bộ nhớ, undefined behavior hoặc lỗi runtime.
- **Timeout/hang oracle:** target không hoàn thành trong giới hạn.
- **Resource oracle:** tiêu thụ CPU, bộ nhớ hoặc dung lượng vượt ngưỡng đã đặt.
- **Invariant oracle:** trạng thái sau xử lý vi phạm quy tắc.
- **Differential oracle:** hai implementation được kỳ vọng tương đương trả kết quả khác nhau.
- **Protocol oracle:** phản hồi không tuân thủ giao thức hoặc mã lỗi không hợp đồng.

Một crash không phải bằng chứng duy nhất của lỗi; có thể do harness hoặc môi trường. Cần phân loại và tái hiện.

### 8.3. Oracle cho PBT

Oracle thường là property, invariant hoặc quan hệ giữa nhiều lần gọi. Ví dụ:
- Tính bất biến của dữ liệu.
- Round-trip encode/decode.
- Tính giao hoán hoặc kết hợp khi quy tắc cho phép.
- Idempotency.
- Bảo toàn tổng hoặc số lượng.
- Kết quả của implementation với một mô hình tham chiếu.

Property cần kiểm tra đúng miền áp dụng. Ví dụ, phép cộng tiền tệ có thể không giao hoán theo cách biểu diễn chuỗi hoặc quy tắc làm tròn; hãy xác định miền và độ chính xác trước khi viết property.

## 9. Thiết kế generator có giá trị

Generator tốt không chỉ tạo nhiều dữ liệu. Nó phải đưa target tới những vùng có khả năng bộc lộ lỗi và tạo dữ liệu có thể diễn giải.

### 9.1. Kết hợp dữ liệu hợp lệ và không hợp lệ

Với parser hoặc API, nên có chiến lược riêng:
- Đầu vào hợp lệ đại diện.
- Đầu vào gần hợp lệ nhưng thiếu hoặc sai một thành phần.
- Đầu vào sai định dạng rõ ràng.
- Giá trị biên.
- Kích thước cực nhỏ và cực lớn trong giới hạn test.
- Dữ liệu Unicode, encoding và byte đặc biệt nếu có liên quan.

Nếu tất cả đầu vào đều sai ở byte đầu tiên, target có thể không đi sâu vào logic. Nếu tất cả đều hợp lệ, nhóm có thể bỏ lỡ xử lý lỗi. Phân bổ dữ liệu theo mục tiêu.

### 9.2. Ưu tiên giá trị biên

Đưa vào generator các giá trị:
- 0, 1 và giá trị âm nếu có thể.
- Giá trị tối thiểu, tối đa.
- Ngay dưới, đúng tại và ngay trên giới hạn.
- Chuỗi rỗng, một ký tự, kích thước lớn.
- Số phần tử 0, 1, nhiều phần tử.
- Ngày ở ranh giới tháng, năm nhuận hoặc múi giờ nếu liên quan.

Ngẫu nhiên thuần túy thường không chọn đúng các điểm biên hiếm. Hãy đưa chúng thành nhóm có trọng số hoặc ví dụ cố định.

### 9.3. Tạo dữ liệu có cấu trúc

Với JSON, XML, SQL, giao thức hoặc biểu thức, dùng generator hiểu grammar. Có thể sinh một cấu trúc hợp lệ trước, rồi tạo biến thể sai bằng cách:
- Bỏ trường bắt buộc.
- Lặp trường.
- Thay kiểu dữ liệu.
- Thay thứ tự khi thứ tự có ý nghĩa.
- Làm sai độ dài.
- Thay delimiter hoặc encoding.
- Tạo độ sâu lớn.

Generator có cấu trúc giúp đi sâu hơn vào logic xử lý. Hãy lưu grammar hoặc quy tắc tạo để có thể tái hiện dữ liệu.

### 9.4. Phân phối theo rủi ro

Không nên chia đều ngân sách cho mọi vùng dữ liệu nếu rủi ro khác nhau. Có thể tăng trọng số cho:
- Quy tắc tính tiền, thuế, chiết khấu.
- Quyền truy cập và phân quyền.
- Trường định danh và tham chiếu.
- Parser của dữ liệu bên ngoài.
- Retry, callback và idempotency.
- Giới hạn kích thước hoặc tần suất.
- Các khu vực từng có defect.

Ghi rõ lý do chọn phân phối và theo dõi vùng dữ liệu nào đã được khám phá.

## 10. Kết hợp random testing, fuzzing và PBT trong một chiến lược

Ba cách tiếp cận có thể bổ trợ nhau theo trình tự.

### Giai đoạn 1: Định nghĩa hợp đồng và rủi ro

Xác định input, output, trạng thái, invariant, giới hạn, lỗi được phép và lỗi không được phép. Chọn target theo rủi ro và mức độ tiếp xúc với dữ liệu bên ngoài.

### Giai đoạn 2: Tạo bộ ví dụ cơ sở

Chuẩn bị các ví dụ:
- Luồng hợp lệ tiêu chuẩn.
- Luồng từ chối.
- Giá trị biên.
- Định dạng đặc biệt.
- Dữ liệu từng gây lỗi.
- Một số trường hợp đại diện theo yêu cầu.

Các ví dụ này có thể trở thành seed corpus cho fuzzing hoặc ví dụ cố định trong PBT.

### Giai đoạn 3: Dùng PBT kiểm tra invariant

Viết property cho các quy tắc có thể phát biểu tổng quát. Thiết kế generator theo miền dữ liệu và ràng buộc. Lưu seed và phản chứng, sau đó chuyển phản chứng đã xác nhận thành regression test.

### Giai đoạn 4: Fuzz target để khám phá robustness

Chọn harness, corpus, loại fuzzer và oracle. Fuzz parser, decoder hoặc API ở môi trường cô lập. Theo dõi coverage, crash, sanitizer, timeout và tài nguyên.

### Giai đoạn 5: Random testing bổ sung vùng chưa có mô hình

Dùng random generation cho các tham số hoặc tổ hợp mà generator hiện tại chưa mô tả tốt. Điều chỉnh phân phối theo dữ liệu quan sát và rủi ro.

### Giai đoạn 6: Hợp nhất kết quả

Mọi lỗi cần có:
- Đầu vào gây lỗi.
- Loại chiến dịch tìm thấy lỗi.
- Oracle hoặc assertion thất bại.
- Môi trường và phiên bản.
- Seed hoặc corpus entry nếu có.
- Bằng chứng tái hiện.
- Regression test.
- Liên kết tới yêu cầu hoặc rủi ro.

Không cộng số test của các chiến dịch thành một tỷ lệ coverage chung. Hãy báo riêng số lượng đầu vào, thời gian chạy, coverage metric, property đã kiểm tra và defect được xác nhận.

## 11. Ví dụ về cách tổ chức một chiến dịch cho API tạo đơn

Giả sử API tạo đơn nhận danh sách mặt hàng, số lượng, địa chỉ giao hàng và idempotency key. Các quy tắc:
- Mỗi mặt hàng phải tồn tại và có số lượng dương.
- Tổng tiền phải khớp giá và số lượng theo quy tắc tính tiền.
- Yêu cầu thiếu trường bắt buộc phải bị từ chối.
- Gửi lại cùng yêu cầu và cùng key không tạo thêm đơn.
- Lỗi xác thực không được giữ tồn kho.

Có thể chia hoạt động:

| Mục tiêu | Kỹ thuật | Dữ liệu | Oracle |
|---|---|---|---|
| Kiểm tra số lượng và tổng tiền | PBT | Danh sách mặt hàng, số lượng và giá | Invariant tổng tiền và số lượng |
| Khám phá payload bất thường | Fuzzing | JSON mutation, trường thiếu/lặp, độ dài bất thường | Crash, timeout, schema và trạng thái |
| Khám phá tổ hợp trường | Random testing | Phương thức giao, mã giảm giá, địa chỉ, số lượng | Expected response theo bảng quyết định |
| Kiểm tra retry | PBT/stateful property | Cùng key, timeout và gửi lại | Chỉ một đơn, một lần giữ tồn kho |
| Kiểm tra ranh giới | Random có trọng số và PBT | Số lượng 0, 1, giới hạn và vượt giới hạn | Mã lỗi, tổng tiền và trạng thái |

Khi fuzzer tìm được payload tạo hai đơn, hãy lưu payload, request sequence và trạng thái ban đầu. Tạo regression test kiểm tra cùng key chỉ tạo một đơn. PBT tiếp tục sinh các chuỗi retry khác để tìm thêm trường hợp.

## 12. Ví dụ harness fuzzing và property test

### 12.1. Harness fuzzing cho parser

Một harness fuzzing cần chuyển đầu vào của fuzzer thành dữ liệu mà target xử lý. Ví dụ Python dưới đây dùng Atheris ở mức minh họa. Giả sử ứng dụng có ngoại lệ InvalidInputError riêng cho dữ liệu không hợp lệ theo hợp đồng; các lỗi bất ngờ khác cần được để lộ để fuzzer ghi nhận.

~~~python
import atheris
import sys

def parse_payload(data: bytes):
    # Gọi parser thực tế của ứng dụng tại đây.
    ...

@atheris.instrument_func
def TestOneInput(data: bytes):
    try:
        parse_payload(data)
    except InvalidInputError:
        # Dữ liệu không hợp lệ được từ chối theo hợp đồng.
        return

atheris.Setup(sys.argv, TestOneInput)
atheris.Fuzz()
~~~

Không nên bắt mọi exception một cách tổng quát. Nếu bắt toàn bộ lỗi, harness có thể che mất lỗi parser cần phát hiện. Chỉ xử lý những lỗi đầu vào được hợp đồng xác định là bình thường; lỗi khác cần được ghi nhận và điều tra.

Trong dự án thực tế, cần cấu hình instrumentation, giới hạn kích thước đầu vào, timeout, corpus và cách lưu artifact theo công cụ được chọn.

### 12.2. Property test cho round-trip

Nếu parser và serializer có hợp đồng round-trip, có thể mô tả một property:

~~~python
from hypothesis import given, strategies as st

@given(st.integers(min_value=0, max_value=10000))
def test_parse_format_round_trip(quantity):
    text = format_quantity(quantity)
    assert parse_quantity(text) == quantity
~~~

Property này kiểm tra các giá trị do strategy sinh ra trong miền đã chọn. Nó không tự kiểm tra mọi chuỗi sai định dạng; cần property hoặc test riêng cho việc từ chối dữ liệu sai.

### 12.3. Random test đơn giản

Một random test có thể chọn nhiều chuỗi từ một alphabet và chạy parser:

~~~python
import random
import string

alphabet = string.digits + string.ascii_letters + "-_ "

for _ in range(1000):
    size = random.randint(0, 64)
    value = "".join(random.choice(alphabet) for _ in range(size))
    result = parse_quantity_safely(value)
    assert result.is_valid or result.error_code is not None
~~~

Đoạn mã chỉ minh họa cách tạo mẫu. Trong test thực tế, cần cố định hoặc lưu seed, xác định expected result chi tiết và bảo đảm hàm parse an toàn trả về một kết quả có hợp đồng rõ ràng. Assertion trong ví dụ chỉ kiểm tra cấu trúc kết quả; nó chưa chứng minh parser phân loại đúng mọi chuỗi.

## 13. Đo lường và báo cáo kết quả

Mỗi kỹ thuật cần số liệu phù hợp với mục tiêu.

### 13.1. Sinh test ngẫu nhiên

Có thể báo cáo:
- Số mẫu đã tạo và số mẫu thực thi.
- Phân phối đầu vào và tỷ lệ dữ liệu hợp lệ.
- Các lớp dữ liệu, giá trị biên đã chọn.
- Seed và cấu hình generator.
- Số failure được xác nhận.
- Những vùng chưa được lấy mẫu.

### 13.2. Fuzzing

Có thể báo cáo:
- Thời gian fuzz và tốc độ thực thi.
- Số đầu vào đã thử.
- Kích thước corpus.
- Coverage hoặc số đường đi/nhánh mới theo công cụ.
- Số crash, timeout, sanitizer finding.
- Số lỗi đã tái hiện và phân loại.
- Phiên bản target, harness, fuzzer và cấu hình.
- Artifact và testcase đã minimize.

Coverage-guided fuzzer có thể báo coverage theo metric riêng của công cụ. Hãy ghi rõ đó là edge, block hay branch coverage; không so sánh các số khác metric hoặc khác phạm vi.

### 13.3. Property-based testing

Có thể báo cáo:
- Số property và miền dữ liệu.
- Số ví dụ được thực thi.
- Số lần property thất bại.
- Seed hoặc thông tin tái hiện.
- Counterexample và kết quả shrinking.
- Các ràng buộc hoặc assumption loại ứng viên.
- Regression test đã tạo.
- Những phần miền chưa được generator mô tả.

Số lượng ví dụ không phải bằng chứng duy nhất về độ mạnh. Một property sai hoặc generator thiên lệch có thể chạy rất nhiều lần mà vẫn bỏ lỡ lỗi quan trọng.

## 14. Những sai lầm thường gặp

- **Gọi mọi test có random là fuzzing:** random generation có thể không có mutation, feedback hoặc mục tiêu robustness. Hãy mô tả đúng chiến lược đang dùng.
- **Gọi PBT là random testing đơn thuần:** PBT cần property và miền áp dụng rõ ràng. Hãy bắt đầu từ invariant hoặc quy tắc có căn cứ.
- **Fuzzing chỉ gửi byte vô nghĩa:** target có thể từ chối ở bước đầu. Hãy dùng corpus, grammar hoặc mutation phù hợp để đi sâu.
- **Chạy nhiều đầu vào nhưng không có oracle:** chương trình kết thúc bình thường không chứng minh kết quả đúng. Hãy xác định assertion, invariant hoặc crash oracle.
- **Bắt mọi exception trong harness:** lỗi thực tế có thể bị che. Chỉ bắt lỗi từ chối đầu vào được hợp đồng cho phép.
- **Chỉ sinh dữ liệu hợp lệ:** thiếu kiểm tra parser và cơ chế từ chối. Hãy thêm dữ liệu sai, dữ liệu gần hợp lệ và giá trị biên.
- **Chỉ sinh dữ liệu không hợp lệ:** target có thể không đi sâu vào logic nghiệp vụ. Hãy giữ một phần corpus hợp lệ.
- **Dùng phân phối đồng đều cho mọi miền:** giá trị quan trọng có thể hiếm. Hãy ưu tiên biên và vùng rủi ro.
- **Không lưu seed hoặc corpus:** lỗi không thể tái hiện. Hãy lưu dữ liệu, cấu hình, phiên bản và log.
- **Tin rằng coverage cao đồng nghĩa ít lỗi:** coverage cho biết vùng mã được thực thi, không chứng minh output đúng. Hãy kết hợp oracle và kiểm thử yêu cầu.
- **Dùng một property quá rộng:** tiền điều kiện thiếu hoặc quy tắc không chính xác có thể tạo failure giả. Hãy xác nhận hợp đồng và miền áp dụng.
- **Không kiểm soát trạng thái giữa các lần chạy:** dữ liệu cũ ảnh hưởng test mới. Hãy reset fixture và cô lập tài nguyên.
- **Không chuyển crash thành regression test:** lỗi có thể tái xuất hiện. Hãy lưu testcase nhỏ và chạy lại trong pipeline phù hợp.
- **Đánh giá chiến dịch chỉ bằng số lượng test:** nhiều đầu vào có thể lặp hoặc ít giá trị. Hãy xem coverage, phân phối, property, defect và rủi ro còn lại.

## 15. Checklist chọn và vận hành kỹ thuật

Trước khi bắt đầu:

- Target, ranh giới đầu vào và đầu ra đã xác định.
- Yêu cầu, invariant và miền dữ liệu đã được ghi rõ.
- Oracle phù hợp với loại lỗi cần phát hiện.
- Dữ liệu hợp lệ, không hợp lệ và giá trị biên đã được cân nhắc.
- Generator, grammar hoặc corpus có căn cứ.
- Phân phối và trọng số được chọn theo rủi ro.
- Môi trường chạy có thể reset và cô lập.
- Giới hạn thời gian, kích thước, CPU và bộ nhớ được đặt phù hợp.

Trong khi chạy:

- Test thực sự được thực thi và kết quả được ghi lại.
- Seed, corpus, cấu hình và phiên bản được lưu.
- Crash, timeout, sanitizer và assertion failure được phân loại.
- Dữ liệu gây lỗi được giữ lại.
- Lỗi môi trường được tách khỏi lỗi sản phẩm.
- Không để chiến dịch làm ảnh hưởng hệ thống ngoài phạm vi.

Khi kết thúc:

- Đầu vào gây lỗi có thể tái hiện.
- Failure predicate hoặc oracle được ghi rõ.
- Counterexample được rút gọn khi có thể.
- Regression test được tạo cho lỗi đã xác nhận.
- Property hoặc harness được giữ trong bộ kiểm thử.
- Kết quả được liên kết tới yêu cầu và rủi ro.
- Phạm vi chưa kiểm tra và giới hạn chiến dịch được báo cáo.

## 16. Nguyên tắc thực hành

Hãy phân biệt mục tiêu trước khi chọn công cụ. Nếu cần lấy mẫu nhanh trên miền dữ liệu rộng, sinh test ngẫu nhiên có thể là bước khởi đầu, nhưng phải có phân phối và oracle. Nếu cần khám phá cách parser, decoder hoặc API phản ứng trước đầu vào bất thường, hãy dùng fuzzing với harness, corpus, oracle và giới hạn tài nguyên phù hợp. Nếu cần chứng minh một quy luật trên nhiều đầu vào, hãy mô tả property, miền dữ liệu và generator rõ ràng.

Ba cách tiếp cận có thể bổ trợ nhau. Random generation giúp tạo biến thể; fuzzing tập trung khám phá robustness và đường đi; PBT kiểm tra invariant trên miền dữ liệu. Khi lưu seed, corpus, counterexample, shrink result và regression test, nhóm biến các lần chạy tự động thành bằng chứng có thể tái hiện và truy vết tới yêu cầu.
