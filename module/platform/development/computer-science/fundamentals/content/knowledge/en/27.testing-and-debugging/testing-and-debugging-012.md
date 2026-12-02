# Phân tích tĩnh, kiểm tra kiểu và kết hợp nhiều nguồn bằng chứng

Một chương trình có thể vượt qua hàng trăm bài kiểm thử nhưng vẫn có nhánh chưa từng được chạy, phép toán tràn số chỉ xảy ra với đầu vào cực trị, hoặc đường đi cho phép truy cập dữ liệu khi thiếu kiểm tra quyền. Ngược lại, một công cụ phân tích có thể cảnh báo một nguy cơ mà trong điều kiện thực tế **không thể xảy ra**. Làm sao phân biệt lỗi thật, giả định chưa được chứng minh và cảnh báo không phù hợp?

Hãy xét dịch vụ quản lý đơn hàng nhận một yêu cầu, kiểm tra số lượng, tính tiền và lưu dữ liệu. Có nhiều câu hỏi khác nhau:

- **Kiểm tra kiểu:** `quantity` có thực sự là số nguyên, `price` có thể bằng `None` không?
- **Phân tích tĩnh:** Có đường đi nào dùng `price` trước khi kiểm tra, hoặc một nhánh bỏ qua validation không?
- **Kiểm thử động:** Khi chạy với số lượng âm, sản phẩm không tồn tại hoặc database timeout, chương trình làm gì?
- **Đặc tả và review:** Có đúng nghiệp vụ rằng số lượng phải dương, giá luôn không âm và người gọi chỉ truy cập được đơn của mình?
- **Bằng chứng vận hành:** Hệ thống ngoài thực tế có trả lỗi bất thường, timeout hoặc cập nhật sai dưới tải đồng thời không?

Những nguồn này **không thay thế nhau**. Một kiểu `int` không chứng minh giá trị dương; một bài test pass không chứng minh mọi nhánh; một cảnh báo static analyzer không tự là bug; còn log production không tự chứng minh root cause. Kỹ năng quan trọng là **hiểu phạm vi từng bằng chứng, kết nối chúng và kiểm tra những giả định còn trống**.

~~~text
           Đặc tả / mô hình nghiệp vụ
                      |
            Những điều phải đúng
                      |
      +---------------+-------------------+
      |               |                   |
      v               v                   v
  Kiểm tra kiểu   Phân tích tĩnh     Review / lập luận
  Type contracts  Control/dataflow   Invariants, threat
      |               |                   |
      +---------------+-------------------+
                      |
                      v
             Giả thuyết và cảnh báo
                      |
        +-------------+-------------+
        |             |             |
        v             v             v
     Unit /        Tích hợp /     Runtime logs /
    property       concurrency     telemetry
     tests          tests
        |             |             |
        +-------------+-------------+
                      |
                      v
           Kết luận có phạm vi rõ
     (được chứng minh / được kiểm /
        còn nghi vấn / bác bỏ)
~~~

Bài **“Phân tích tĩnh, kiểm tra kiểu và kết hợp nhiều nguồn bằng chứng”** thuộc chương **Kiểm thử và gỡ lỗi** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Chủ đề liên kết tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu, độ phức tạp, hệ điều hành, mạng và cơ sở dữ liệu với cách tìm lỗi trong hệ thống phần mềm. Nội dung hướng tới người học đã biết cú pháp lập trình cơ bản và muốn **lý giải công cụ báo gì, công cụ không biết gì, nên kiểm tiếp bằng cách nào**.

Các ví dụ dùng Python, TypeScript, C và giả mã. Cú pháp lệnh công cụ chỉ là **hướng dẫn thử trong dự án/môi trường phù hợp**, không phải tuyên bố các tool đã chạy trong lúc biên soạn bài. Chúng ta phân biệt rõ minh họa, kết quả dự kiến và kết quả thực thi đã kiểm chứng; không bịa báo cáo test hoặc trạng thái CI.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **phân tích tĩnh** và phân biệt với kiểm thử động, kiểm tra kiểu, lint, chứng minh hình thức và giám sát runtime.
2. Hiểu khái niệm **đặc tả, tiền điều kiện, hậu điều kiện, bất biến và giả định môi trường**.
3. Mô tả tại sao static analyzer có thể kiểm tra một số tính chất **mà không chạy chương trình với input cụ thể**.
4. Nhận biết **control-flow graph, data-flow analysis, reachability, definite assignment, liveness** và ví dụ ứng dụng.
5. Giải thích các mức **path sensitivity, context sensitivity, field sensitivity, alias analysis và interprocedural analysis**.
6. Hiểu trực giác **abstract interpretation, approximation, over-approximation** và đánh đổi chi phí/độ chính xác.
7. Phân biệt **false positive, false negative, precision, recall** trong bối cảnh có “ground truth” đã được xác minh.
8. Trình bày nguyên tắc và giới hạn của các hệ thống kiểu: **static, dynamic, nominal, structural, generic, nullable, union và gradual typing**.
9. Biết vì sao **type safety không tự bảo đảm business correctness, authorization hay data validation**.
10. Dùng ví dụ Python type annotations và type checker để hiểu narrowing, `Optional`, `Protocol` và kiểu trả về.
11. Hiểu điểm giao giữa **TypeScript compile-time types, JavaScript runtime và validation dữ liệu từ mạng**.
12. Phân biệt **SAST, SCA, secret scanning, lint, static type checking, DAST và fuzzing** theo mục tiêu.
13. Nhận ra cảnh báo về **null dereference, unreachable code, use-before-initialize, resource leak, unchecked input, taint flow** mà không suy diễn mức độ nghiêm trọng.
14. Biết đọc **vị trí, quy tắc, đường đi cảnh báo, nguồn dữ liệu và sink** của một static analysis finding.
15. Xây dựng **repro case, regression test, property test và integration test** để kiểm tra một giả thuyết lỗi.
16. Phối hợp bằng chứng từ **test, review, static tools, build, runtime log, tracing, metrics và đặc tả**.
17. Đánh giá **sức mạnh và tính độc lập** của bằng chứng; tránh đếm nhiều cảnh báo cùng nguồn thành nhiều xác nhận độc lập.
18. Triage findings theo **khả năng xảy ra, hậu quả, độ tin cậy, phạm vi ảnh hưởng và chi phí sửa**.
19. Phân biệt **absence of evidence** với **evidence of absence** trong báo cáo chất lượng.
20. Áp dụng **type checking và static analysis trong CI**, xử lý baseline, suppressions, version/tool configuration hợp lý.
21. Xem xét lỗi **đồng thời, giao dịch DB, retry mạng, hiệu năng và bảo mật** vượt ngoài khả năng của checker đơn lẻ.
22. Đề xuất quy trình **điều tra → kiểm chứng → sửa root cause → test hồi quy → giám sát** có thể truy vết.
23. Trình bày báo cáo kỹ thuật trung thực: cái gì đã được kiểm tra, kết quả gì, giới hạn nào còn tồn tại.
24. Thực hành trên các tình huống và giải thích được vì sao cần **nhiều nguồn bằng chứng** thay vì tin một loại công cụ.

## 2. Bằng chứng trong kỹ nghệ phần mềm là gì?

### 2.1. Khẳng định và bằng chứng là hai thứ khác nhau

**Khẳng định (claim):** “Hàm không bao giờ trả về số âm.”

**Bằng chứng (evidence):** Có thể là một bất biến được suy ra từ code trong miền giả định; unit tests kiểm nhiều đầu vào; một type checker nhận kiểu unsigned; hoặc dữ liệu production cho thấy chưa có trường hợp âm.

Chất lượng khẳng định phụ thuộc **cái gì thực sự được chứng minh**. Kiểu unsigned không tự chứng minh phép tính không bị wrap; test chưa gặp số âm không chứng minh hàm luôn không âm; một lập luận toán học chỉ đúng khi tiền đề đã nêu được đáp ứng.

### 2.2. Đặc tả tạo ra chuẩn để đánh giá

Muốn hỏi “hàm đúng không?”, trước hết phải định nghĩa **đúng theo yêu cầu nào**.

Ví dụ một hàm giảm tồn kho:

~~~text
reserve(stock, quantity)

Preconditions:
- stock >= 0
- quantity là số nguyên dương

Postconditions nếu thành công:
- quantity <= stock ban đầu
- stock mới = stock ban đầu - quantity
- không có reservation thứ hai cho cùng business key

Postconditions nếu thất bại:
- tồn kho không thay đổi
- mã lỗi thể hiện nguyên nhân
~~~

Đây là **đặc tả nghiệp vụ**, không chỉ thông tin kiểu. Kiểu `int` không đủ để diễn đạt `quantity > 0` hoặc uniqueness trong DB.

### 2.3. Bằng chứng có phạm vi

Một unit test cho hàm thuần có thể xác nhận output của những input đã chạy. Nó không chứng minh transaction DB bền qua crash. Một static checker cho mã Python có thể phát hiện lỗi tương thích kiểu trên paths được phân tích, nhưng không biết một database production thật có trigger làm thay đổi dữ liệu ra sao.

Mỗi kết quả cần đi với **phạm vi đầu vào, phiên bản, môi trường, assumptions và mức độ kiểm tra**.

### 2.4. Phân biệt ba trạng thái tri thức

- **Đã xác minh trong phạm vi:** một test cụ thể pass ở commit và environment cụ thể.
- **Có cơ sở nhưng còn điều kiện:** một warning chỉ ra đường lỗi nếu những điều kiện/alias nhất định có thể xảy ra.
- **Chưa biết:** không có đủ nguồn chứng cứ hoặc công cụ không phân tích được đường code.

Không gán trạng thái “đúng” cho mọi chỗ **không có cảnh báo**.

### 2.5. Nguồn chứng cứ phổ biến

| Nguồn | Quan sát được | Điều không tự bảo đảm |
|---|---|---|
| Đặc tả + review | Hợp đồng và giả định có hợp lý không | Code thật đã tuân thủ mọi nhánh |
| Static type checker | Sự phù hợp kiểu theo mô hình checker | Dữ liệu mạng đúng runtime/schema |
| Static analyzer | Những đường và pattern sai tiềm năng | Finding chắc chắn được kích hoạt ngoài thực tế |
| Unit tests | Hành vi input được chạy trong cô lập | Hệ thống tích hợp và concurrency |
| Integration tests | Tương tác giữa các thành phần cụ thể | Mọi phiên bản môi trường/đường lỗi |
| Fuzz/property tests | Nhiều biến thể input/invariant | Tính đúng với mọi input |
| Formal reasoning/proof | Tính chất theo giả định mô hình | Mô hình hoàn toàn khớp thực tế |
| Logs/traces/metrics | Điều hệ quan sát được trong runtime | Không ghi log nghĩa không có lỗi |
| Incident reports | Bằng chứng từ lỗi đã xảy ra | Toàn bộ nguyên nhân chỉ qua triệu chứng |
| Dependency advisory | Lỗ hổng đã biết theo phạm vi phiên bản | Ứng dụng thật sự reachable/exploitable |

### 2.6. Ví dụ ba phép kiểm cùng một hàm

Giả sử `normalize_price(x)` phải trả số tiền không âm với hai chữ số thập phân.

- Type checker xác nhận `x` được khai báo là Decimal thay vì string.
- Unit test kiểm x=0, x=1.23 và một đầu vào âm bị từ chối.
- Review hợp đồng phát hiện code dùng một quy tắc làm tròn không đúng nghiệp vụ.
- Integration test kiểm dữ liệu lưu dưới dạng DECIMAL đúng scale.
- Runtime metric phát hiện tỷ lệ validation errors tăng bất thường sau release.

Mỗi nguồn thêm một góc nhìn; “tất cả xanh” vẫn không là chứng minh tuyệt đối nếu chính đặc tả ban đầu sai.

## 3. Phân tích tĩnh khác thực thi chương trình ra sao?

### 3.1. Định nghĩa

**Static analysis** nghiên cứu mã nguồn, AST, IR, bytecode, binary hoặc mô hình chương trình **mà không cần chạy chương trình mục tiêu với tất cả đầu vào cụ thể** để tìm lỗi hoặc suy ra thuộc tính.

Một static tool có thể chạy như một ứng dụng để phân tích code; từ “tĩnh” nói về **đối tượng đang được phân tích**, không có nghĩa CPU không chạy công cụ.

### 3.2. Các loại phân tích tĩnh

- **Lint:** quy ước cú pháp/style, các pattern đáng ngờ, cấu trúc dễ lỗi.
- **Static type checking:** suy/kiểm các quan hệ kiểu, call signatures, type narrowing.
- **Dataflow analysis:** giá trị/trạng thái có thể đi tới điểm code nào.
- **Control-flow analysis:** nhánh nào reachable, return/break/throw có thể xảy ra.
- **Security-oriented SAST:** nguồn input không đáng tin, các sink nhạy cảm và một số vi phạm quy tắc.
- **Model-based/formal analysis:** kiểm một mô hình tính chất theo logic/constraints.
- **Build-time checks:** sơ đồ phụ thuộc, code generation, API/ABI compatibility ở mức hỗ trợ.

Các nhóm có thể chồng lấn: một type checker cũng thực hiện dataflow narrowing; một linter có thể có type information; một SAST tool có thể dùng symbolic execution.

### 3.3. Kiểm thử động

**Dynamic testing** chạy chương trình với input, môi trường và điều kiện cụ thể, rồi so kết quả với oracle hoặc assertion. Ví dụ:

~~~python
def discount(price: int, percent: int) -> int:
    if percent < 0 or percent > 100:
        raise ValueError("invalid percent")
    return price * (100 - percent) // 100


assert discount(100, 20) == 80
~~~

Test này chạy một điểm trong miền đầu vào. Nó chưa xác nhận `price >= 0`, integer range khi dùng DB, quy tắc rounding và mọi percent từ 0 đến 100.

### 3.4. Static có thể phát hiện gì khi test chưa chạy?

Nếu code dùng biến có thể chưa được gán, hàm có đường return thiếu hoặc tham số không phù hợp kiểu, công cụ có thể đưa warning **trước khi chạy bất cứ test input nào**. Giá trị này đặc biệt lớn khi nhánh hiếm, lỗi chỉ xuất hiện trên môi trường khác hoặc code đang chờ review.

### 3.5. Static không “hiểu nghiệp vụ” mặc định

Một checker không tự biết “giảm giá tối đa 35%”, “khách hàng không được đọc đơn của người khác” hoặc “retry payment phải có idempotency key” nếu những ràng buộc ấy không được đưa vào **kiểu, annotations, rules, models hoặc đặc tả** phù hợp.

### 3.6. Hai phương pháp bổ trợ

~~~text
Static analysis:   khảo sát nhiều đường giả định
                   -> cảnh báo/phát biểu tính chất
Dynamic testing:   chọn input/môi trường và thực thi
                   -> quan sát hành vi thật ở các ca đó

Review/spec:       xác định điều gì mới là đúng nghiệp vụ
                   -> diễn giải, ưu tiên và sửa
~~~

Một đội khỏe không chọn “static **hoặc** tests”; thường chọn **phân công rủi ro cho công cụ thích hợp**.

## 4. Trực giác control-flow và data-flow

### 4.1. Control-flow graph (CFG)

CFG biểu diễn chương trình bằng các **nút thao tác/khối lệnh** và **cạnh chuyển điều khiển**. Ví dụ:

~~~python
def label_score(score: int) -> str:
    if score >= 50:
        label = "pass"
    else:
        label = "retry"
    return label
~~~

Sơ đồ:

~~~text
             START
               |
          score >= 50?
            /      \
          Yes       No
           |         |
     label=pass   label=retry
           \         /
              RETURN
~~~

Mỗi nhánh đều gán `label` trước return. Một phân tích *definite assignment* có thể xác nhận biến được gán trong mọi đường đến điểm sử dụng.

### 4.2. Ví dụ lỗi gán biến thiếu nhánh

~~~python
def suspicious(score: int) -> str:
    if score >= 50:
        label = "pass"
    return label  # Nếu score < 50, label chưa được gán.
~~~

Một công cụ phân tích thích hợp có thể cảnh báo biến chưa xác định trên một đường đi. Test chỉ gọi với score=80 sẽ không thấy; test với score=10 có thể gặp lỗi runtime. Cần sửa **mọi đường return**, không chỉ bổ sung một test.

### 4.3. Reachability

Một nhánh có thể không reachable do điều kiện luôn sai theo những facts analyzer biết. Ví dụ `if x > 0 and x < 0` trên cùng một giá trị số nguyên là điều kiện không thể đúng.

Cảnh báo *unreachable code* có thể gợi ý lỗi logic, code cũ hoặc tiền đề mâu thuẫn. Tuy nhiên nếu analyzer không mô hình hóa overflow/alias/special values chính xác, phải xem assumptions trước khi khẳng định unreachable.

### 4.4. Dataflow analysis

Dataflow theo dõi **thông tin về trạng thái chương trình** di chuyển giữa CFG nodes: một biến có thể chưa khởi tạo, có thể null, một resource đang mở, hoặc một giá trị đến từ input không tin cậy.

Ví dụ:

~~~text
x = request.value
    |
    v
validate x >= 0 ?
    |           |
   Yes         No
    |           |
  use x       error
~~~

Nếu mọi đường tới `use x` đều đi qua validation, ta có thể suy tại điểm ấy `x >= 0` trong những assumptions cho phép. Nếu có đường bypass, warning có giá trị điều tra.

### 4.5. Join point và tập thông tin

Khi hai nhánh hội tụ, tool phải kết hợp những facts có thể đúng từ mỗi nhánh. Ví dụ:

~~~text
Branch A: x chắc chắn > 0
Branch B: x có thể = 0
             |
             v
         Join point
             |
     x được biết là >= 0
~~~

Kết luận cuối thường **ít chính xác hơn** một nhánh riêng. Đây là lý do tool có thể cảnh báo khả năng null ở một điểm dù người viết biết một điều kiện phức tạp khiến nhánh null không xảy ra.

### 4.6. Def-use chains

Một dataflow analysis có thể tìm chỗ **định nghĩa (definition)** và **sử dụng (use)** của biến. Ví dụ một biến được gán giá trị từ request rồi đưa vào câu truy vấn, hoặc một buffer được cấp phát rồi không có đường giải phóng.

Thông tin def-use giúp static tools báo **nguồn và đường dẫn tới lỗi**, thay vì chỉ chỉ ra dòng cuối.

### 4.7. Liveness analysis

Một biến được gọi là *live* tại một điểm khi giá trị hiện tại có thể còn được dùng trước khi bị ghi đè. Compiler dùng liveness để phân bổ thanh ghi và tối ưu hóa; công cụ phân tích cũng có thể phát hiện giá trị gán nhưng không bao giờ được đọc.

Không nhầm **liveness của biến trong dataflow** với **liveness của hệ thống phân tán** (“công việc rồi sẽ hoàn thành”); cùng tên nhưng các thuộc tính khác nhau.

### 4.8. Interprocedural flow

Một lỗi có thể đi qua nhiều hàm: `parse()` nhận input, `normalize()` biến đổi, `save()` ghi DB. Phân tích từng hàm riêng có thể bỏ sót mối liên hệ; interprocedural analysis cố nối lời gọi và trả về, thường tốn chi phí và cần models cho thư viện ngoài.

### 4.9. Một ví dụ theo đường đi

~~~python
def total_after_discount(price: int, code: str | None) -> int:
    if code is None:
        discount = 0
    elif code == "SAVE10":
        discount = 10
    else:
        discount = 0
    return price - discount
~~~

Một type checker có thể xác nhận `discount` được gán trong mọi nhánh; nhưng **không tự biết price phải >= discount**. Cần thêm yêu cầu nghiệp vụ và test hoặc refinement/contract để chứng minh không trả giá âm nếu đó là bất biến.

### 4.10. Vì sao phân tích tất cả đường đi khó?

Với nhiều điều kiện độc lập, số đường lý thuyết có thể tăng rất nhanh. 20 điều kiện nhị phân độc lập tạo tới \(2^{20}\) tổ hợp, hơn một triệu đường theo mô hình đơn giản. Còn vòng lặp, đệ quy, heap alias và lời gọi ngoài khiến việc phân tích chính xác mọi hành vi tổng quát **không khả thi bằng một thuật toán luôn kết thúc và luôn trả lời đúng cho mọi chương trình**.

Do đó các tool dùng **xấp xỉ, giới hạn tài nguyên và giả định**. Cần hiểu chính sách ấy khi đọc warning hoặc “không có finding”.

## 5. Xấp xỉ tĩnh, abstract interpretation và giới hạn kết luận

### 5.1. Giá trị cụ thể và giá trị trừu tượng

Trong thực thi thật, một biến nguyên `x` có giá trị cụ thể như 7 hoặc -2 tại một thời điểm. Một analyzer không chạy mọi input; nó có thể biểu diễn **một tập giá trị có thể xảy ra** bằng thông tin ngắn hơn.

Ví dụ một miền trừu tượng rất đơn giản:

~~~text
Giá trị cụ thể:    x = -5, -4, ..., 0, 1, ..., 10

Trừu tượng:        x nằm trong [-5, 10]

Sau điều kiện x >= 0:
                    x nằm trong [0, 10]
~~~

Đây là trực giác **interval analysis**, một dạng abstract interpretation. Các miền khác có thể theo dõi dấu âm/dương, nullability, tập hằng số, quan hệ giữa biến hoặc trạng thái tài nguyên.

### 5.2. Over-approximation

Một phân tích **over-approximate** hành vi thực cố bao gồm mọi trạng thái có thể xảy ra theo mô hình, dù có thể thêm trạng thái không thực.

~~~text
Các trạng thái thực có thể xảy ra: {1, 3, 5}
Một xấp xỉ an toàn:                [1, 5]
                                     |
                         Bao gồm cả 2, 4 không thực
~~~

Nếu analyzer nhìn thấy 2 trong xấp xỉ và phát cảnh báo liên quan đến 2, warning có thể là **false positive** do thiếu độ chính xác. Đổi lại, nếu xấp xỉ thực sự bao phủ đầy đủ và việc suy luận đúng, công cụ có thể chứng minh một số tính chất *không có lỗi* trong phạm vi mô hình.

### 5.3. Under-approximation

Một số kỹ thuật chỉ tìm **những hành vi cụ thể có thể xảy ra**, ví dụ symbolic execution bị giới hạn paths và solver có witness. Điều đó có thể giảm cảnh báo giả khi có input tái hiện được, nhưng **không tìm thấy path** không chứng minh những path khác an toàn.

Các công cụ thực tế có thể kết hợp nhiều chiến lược, timeout, heuristics hoặc thư viện mô hình hóa khác nhau; không nên gắn nhãn “mọi static analyzer đều sound” hay “mọi static analyzer đều unsound”.

### 5.4. Soundness so với property được xét

Một analyzer **sound về một tính chất dưới giả định cụ thể** không bỏ sót vi phạm của tính chất ấy trong mô hình được hỗ trợ. “Sound” không có nghĩa chương trình an toàn mọi khía cạnh.

Ví dụ phân tích nullability có thể sound trong một ngôn ngữ con nhưng không chứng minh:

- Dữ liệu nghiệp vụ hợp lệ.
- Authorization đúng.
- Không có data race.
- Truy cập DB đủ transaction isolation.
- Thư viện native ngoài mô hình không có memory corruption.

**Tên công cụ không thay định nghĩa property và assumptions.**

### 5.5. Completeness và cảnh báo giả

Một phương pháp có thể báo mọi lỗi thật trong mô hình nhưng cũng báo các trường hợp không xảy ra, làm **false positive rate** tăng. Hoặc nó chỉ báo khi có bằng chứng chắc chắn, giảm false positive nhưng bỏ sót một số lỗi thật.

Không tồn tại một phương pháp tổng quát luôn dừng mà quyết định đúng mọi tính chất không tầm thường của mọi chương trình tùy ý. Trong thực tế, công cụ chấp nhận đánh đổi về phạm vi, tài nguyên, độ chính xác và mô hình.

### 5.6. Lattice và join trực giác

Một analyzer có thể dùng miền thông tin:

~~~text
           UNKNOWN
           /     \
       NONNULL   NULL
           \     /
          IMPOSSIBLE
~~~

Đây chỉ là **sơ đồ gợi ý quan hệ thông tin** của một miền nullability đơn giản. Khi hai nhánh `NONNULL` và `NULL` gặp nhau, kết quả có thể là `UNKNOWN`. Khi một nhánh có điều kiện mâu thuẫn, có thể biểu diễn trạng thái không thể tới được.

Với mô hình đủ chặt, các phép **transfer**, **join** và **fixed point** giúp tính các facts qua CFG, kể cả vòng lặp. Không cần học toàn bộ lý thuyết lattice ngay để hiểu vì sao các nhánh hợp lại làm mất thông tin.

### 5.7. Fixed point trong vòng lặp

Một vòng lặp có thể chạy 0, 1 hoặc rất nhiều lần. Dataflow analysis có thể cập nhật ước lượng trạng thái ở đầu vòng lặp cho tới khi kết quả ổn định theo miền trừu tượng.

Nếu chuỗi xấp xỉ tăng mãi, một kỹ thuật như **widening** có thể cho analyzer kết thúc sớm nhưng mất chi tiết. Vì thế một warning ở cuối vòng lặp có thể đến từ việc analyzer không giữ chính xác quan hệ giữa hai biến qua mọi lần lặp.

### 5.8. Path sensitivity

**Path-sensitive analysis** phân biệt điều kiện của từng đường chạy thay vì gộp tất cả quá sớm. Nó có thể hiểu rằng cùng lúc `x > 0` và `x <= 0` không thể đúng trên cùng giá trị ổn định.

Nhưng để xét nhiều paths phải trả chi phí CPU/RAM; vì vậy một tool có thể giới hạn số paths, loop unrolling hoặc thời gian solver. Một finding thiếu path evidence chưa chắc là lỗi, nhưng cũng không thể xóa chỉ vì “có vẻ nhánh này không chạy”.

### 5.9. Context sensitivity

Nếu hàm `parse_int(value)` được gọi từ hai chỗ có tiền điều kiện khác nhau, context-sensitive analysis có thể tách thông tin cho từng call site. Context-insensitive analysis có thể gộp rồi cảnh báo rộng hơn.

Ví dụ caller A đã check chuỗi chỉ chứa chữ số, caller B chưa; tool có thể cần mô hình gọi hàm để biết ở B có rủi ro. Thêm validation gần boundary cũng thường giúp code rõ và dễ phân tích hơn.

### 5.10. Alias và field sensitivity

Hai reference có thể trỏ cùng object. Nếu analyzer không phân biệt alias, nó có thể cho rằng một lời gọi khác **có khả năng sửa** giá trị đã kiểm tra. Field-sensitive analysis theo dõi từng trường riêng; field-insensitive có thể gộp các trường rồi mất chi tiết.

~~~python
record = {"count": 3, "name": "A"}
copy_ref = record
copy_ref["count"] = -1
assert record["count"] == -1
~~~

Đây là **alias thật**, không phải false positive. Nếu chỉ dùng tên biến để suy “hai biến độc lập”, ta có thể đánh giá sai warning.

### 5.11. Giới hạn thư viện và reflection

Dynamic import, reflection, metaprogramming, monkey patching, code generation và FFI có thể làm static analyzer thiếu thông tin. Một tool có thể dùng stub, annotation, heuristics hoặc chọn không phân tích sâu. Mọi report nên ghi **gói/thư mục bị loại, external models và unsupported constructs** nếu chúng ảnh hưởng kết luận.

### 5.12. Độ phức tạp phân tích cũng là ngân sách

Một phân tích rất chính xác nhưng mất hai ngày mỗi commit có thể không phù hợp CI thường xuyên. Có thể phân tầng: lint/type check nhanh trên mỗi PR, SAST sâu và symbolic execution chạy định kỳ hoặc trên module rủi ro, fuzzing lâu hơn trong môi trường riêng. Tuy nhiên lịch chạy cần do đội ngũ/quy trình quyết định, không suy mọi lỗi có cùng mức rủi ro.

## 6. Nhận diện false positive, false negative và chất lượng phát hiện

### 6.1. Ma trận nhầm lẫn

Với một bộ ground truth **đã được xác minh**, có thể đánh giá một binary rule “tool báo bug / tool không báo bug”:

| Thực tế theo phạm vi xác minh | Tool báo vấn đề | Tool không báo |
|---|---|---|
| Có lỗi thật | **True positive (TP)** | **False negative (FN)** |
| Không có lỗi | **False positive (FP)** | **True negative (TN)** |

Trong codebase thật, thường **không biết ground truth cho tất cả đường đi**, do đó không thể tính các chỉ số chính xác chỉ từ số findings mà tool trả về.

### 6.2. Precision

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

Ý nghĩa: trong số cảnh báo tích cực đã được phân loại đúng/sai, bao nhiêu là lỗi thật? Precision cao giúp reviewer ít phải xử lý nhiễu. Nếu tập các findings chưa triage hoặc mẫu không đại diện, tỷ lệ này không phản ánh cả hệ.

### 6.3. Recall

\[
\text{Recall}=\frac{TP}{TP+FN}.
\]

Ý nghĩa: trong số lỗi thật theo bộ ground truth, tool tìm được bao nhiêu? Khó tính recall trên toàn codebase vì các lỗi **chưa được biết** không thể đếm chính xác. Có thể ước lượng trên benchmark/test suite được kiểm soát, nhưng không nên gọi đó là recall tuyệt đối production.

### 6.4. Ví dụ tính chỉ số

Giả sử trong một bộ benchmark có ground truth rõ: 20 lỗi thật và 80 chỗ không có lỗi theo rule. Tool phát 16 cảnh báo đúng, 4 cảnh báo giả, bỏ sót 4 lỗi thật.

- TP = 16.
- FP = 4.
- FN = 4.
- TN = 76.
- Precision = 16/(16+4) = 0,8 = 80%.
- Recall = 16/(16+4) = 0,8 = 80%.

Đây là **ví dụ số liệu giả định** để hiểu công thức, không phải kết quả đánh giá bất kỳ static analyzer nào.

### 6.5. False positive có thể tốn chi phí thực

Một finding sai nhưng luôn bắt CI fail có thể khiến developer tốn thời gian, bỏ qua tool, hoặc tạo suppressions rộng. Nếu nhiều cảnh báo thiếu thông tin trở thành “nhiễu mặc định”, cảnh báo nghiêm trọng thật dễ bị chìm.

Cải tiến bằng cách nâng chất lượng mô hình, chú thích hợp đồng, đưa test/witness, baseline cũ, điều chỉnh severity hoặc thay rule — **không phải tắt tất cả kiểm tra**.

### 6.6. False negative nguy hiểm khi có “cảm giác an toàn”

Một checker “0 finding” có thể bỏ sót vì:

- Không quét thư mục thực sự chạy.
- Có rules bị tắt.
- Không nhận ra alias/reflection/FFI.
- Phân tích bị timeout hoặc depth limit.
- Code path chỉ xuất hiện khi tích hợp runtime.
- Property nghiệp vụ không nằm trong rule set.

Vì thế câu **“không phát hiện lỗi thuộc nhóm X trong phạm vi Y với cấu hình Z”** trung thực hơn “chương trình không có lỗi”.

### 6.7. Một finding không có nghĩa chắc chắn reachable

Ví dụ analyzer nói “possible null dereference” khi một biến có kiểu `T | None`. Nếu runtime validation ở upstream bảo đảm non-null nhưng analyzer không nhìn thấy, finding có thể là **false positive theo execution thật** hoặc là cảnh báo hợp lý rằng contract ấy **không được diễn đạt rõ trong code**.

Ngay cả khi chạy được một test non-null, nó không bác bỏ đường null được analyzer nêu. Phải kiểm tiền đề và đường đi cụ thể.

### 6.8. Chọn severity theo rủi ro, không theo màu badge

Một finding kiểu null trên đoạn code chỉ xử lý dữ liệu demo có phạm vi khác một đường có thể làm dịch vụ public ghi sai quyền. Tool severity là điểm bắt đầu, còn triage phải xét **reachability, nguồn input, quyền process, khả năng tái hiện, hậu quả, dữ liệu ảnh hưởng và mitigations**.

### 6.9. Suppression có rủi ro

Đôi khi phải suppress một warning đã chứng minh không áp dụng. Tốt hơn nên ghi:

- Rule ID và vị trí giới hạn.
- Lý do cụ thể và tiền đề bảo vệ.
- Link testcase/ADR hoặc review phù hợp.
- Owner/điểm xem lại khi code đổi.
- Không dùng suppression quá rộng che các call sites khác.

Một `ignore all` cho cả module có thể khiến bug mới bị che âm thầm.

### 6.10. Không sửa code để thỏa checker mà phá contract

Nếu tool yêu cầu `assert x is not None`, chèn assertion tùy ý có thể chỉ chuyển warning thành crash khi runtime x thực sự null. Cần xác định **x có được phép null theo nghiệp vụ không**, và chọn trả lỗi, default, short-circuit hoặc sửa type contract cho đúng.

### 6.11. Một test pass không tự bác bỏ finding

Nếu analyzer báo path có `quantity=-1` gây lỗi, test với `quantity=5` pass không liên quan. Để bác bỏ cần kiểm **điều kiện gây finding**, chứng minh path không reachable, hoặc tái hiện input tương ứng và thấy các guard thật được thực thi đúng theo hợp đồng.

### 6.12. Phân loại finding nên có trạng thái rõ

Một workflow triage có thể dùng:

~~~text
NEW
 ├─ CONFIRMED_BUG → fix → regression test → closed
 ├─ FALSE_POSITIVE → evidence/suppression → review
 ├─ ACCEPTED_RISK → owner/expiry/mitigation
 ├─ NEEDS_INVESTIGATION → reproduce/model check
 └─ DUPLICATE → link finding gốc
~~~

**Accepted risk** không đồng nghĩa “đã sửa”; **false positive** phải có bằng chứng, không chỉ vì warning làm phiền; **duplicate** không nên nhân đôi trong thống kê lỗi độc lập.

## 7. Kiểm tra kiểu: hợp đồng của giá trị và phép toán

### 7.1. Kiểu giúp loại bỏ một lớp trạng thái sai

Một hệ thống kiểu có thể giới hạn phép toán có ý nghĩa trên giá trị. Ví dụ phép cộng hai số và nối hai chuỗi có nghĩa khác nhau; gọi hàm với kiểu không tương thích có thể bị compiler/type checker từ chối trước khi chạy.

Kiểu giúp **giảm không gian trạng thái sai có thể biểu diễn**, nhưng không tự xác định domain nghiệp vụ.

### 7.2. Static typing và dynamic typing

- **Static typing:** nhiều quan hệ kiểu được kiểm trước chạy trong quá trình phân tích/biên dịch, như Rust, Java, C#, TypeScript (ở lớp type checker).
- **Dynamic typing:** kiểu/khả năng thực hiện thao tác được xác định hoặc kiểm trong quá trình thực thi, như Python/JavaScript thông thường.

Đây là mô tả trục **thời điểm và cơ chế kiểm kiểu**, không phải chấm điểm chất lượng ngôn ngữ. Một ngôn ngữ dynamically typed vẫn có thể dùng static type checker tùy chọn; một ngôn ngữ statically typed vẫn có thể có casts và runtime failures.

### 7.3. Strong/weak typing không có định nghĩa thống nhất toàn ngành

Các nhãn **strong typing** và **weak typing** thường được dùng khác nhau trong tài liệu và tranh luận: mức implicit coercion, khả năng reinterpret data, kiểm runtime... Do đó không nên xây kết luận chính xác chỉ trên “Python strong, C weak” mà không định nghĩa tiêu chí.

Khi đánh giá một lỗi, hỏi cụ thể: có implicit conversion không, kiểu nào được kiểm lúc nào, có unsafe cast không và runtime có validate input không.

### 7.4. Nominal và structural typing

- **Nominal typing:** quan hệ kiểu gắn với danh tính/declaration của kiểu, theo quy tắc ngôn ngữ.
- **Structural typing:** một object phù hợp khi có những thuộc tính/phương thức cần thiết theo cấu trúc.

Trong Python type checking, `Protocol` có thể diễn đạt structural contracts; trong TypeScript, type compatibility thường dựa trên cấu trúc. Một số ngôn ngữ/hệ thống kiểu trộn nhiều cơ chế, nên cần đọc quy tắc cụ thể.

### 7.5. Generic types

`list[int]`, `dict[str, int]`, `Option<T>` hay `Result<T,E>` giúp biểu đạt cấu trúc và mối liên hệ kiểu. Một container có generic parameter rõ làm checker biết kiểu phần tử, tránh việc caller phải đoán và cast.

Tuy nhiên `list[int]` không nói danh sách có bao nhiêu phần tử, các số có âm không hoặc dữ liệu đã được ủy quyền chưa.

### 7.6. Union và nullable types

Một hàm `find_task(id) -> Task | None` biểu diễn hai khả năng: tìm thấy task hoặc không tìm thấy. Caller cần kiểm `None` trước khi truy cập field.

Nullability giúp phân biệt **không tồn tại** với **giá trị hợp lệ**; không nên dùng một object giả khiến caller lầm tưởng tìm thấy record thật.

### 7.7. Sum types và trạng thái lỗi

Một API có thể diễn đạt kết quả dạng:

~~~text
Result[Task, TaskError]
  ├─ Ok(task)
  └─ Err(reason)
~~~

Đây là một dạng mô hình để caller xử lý rõ success/error. Nó không làm backend miễn lỗi, nhưng giúp **khả năng lỗi xuất hiện trong hợp đồng kiểu** thay vì bị lãng quên.

### 7.8. Type inference

Compiler/checker có thể suy kiểu từ biểu thức:

~~~python
count = 3
title = "Học phân tích tĩnh"
~~~

Không nhất thiết phải annotate mọi biến để nhận được lợi ích. Nhưng ở public API, typing rõ giúp người tích hợp và reviewer hiểu contract; với dữ liệu động/không đáng tin, cần kiểm runtime riêng.

### 7.9. Any và unknown là các lựa chọn có nghĩa khác nhau

Trong gradual systems, một kiểu như `Any` có thể cho phép bỏ qua nhiều kiểm tra tĩnh, tạo **lỗ hổng trong bảo đảm checker**. Một kiểu như `unknown` trong TypeScript buộc caller **narrow/validate** trước khi sử dụng.

Sử dụng `Any` không tự là bug, nhưng cần nhận thức chỗ nào đã từ bỏ bảo đảm tĩnh và bổ sung runtime validation/test ở ranh giới thích hợp.

### 7.10. Type assertions và casts không sinh ra validation

Khi developer viết “hãy coi giá trị này là kiểu T”, checker có thể ngừng phản đối nhưng **runtime value không đổi**. Nếu nguồn là JSON từ mạng, type assertion không xác nhận schema. Cần parse/validate thật sự.

### 7.11. Refinement types và business constraints

Một kiểu như “số nguyên dương” hoặc “chuỗi dài tối đa 120 ký tự” có thể biểu diễn qua **refinement type**, branded type + constructor, smart constructor hoặc runtime validation tạo object đã được chứng nhận.

Trong nhiều mainstream type checkers, `int` hoặc `str` một mình **không đủ** thể hiện các ràng buộc như >0 hoặc max length.

### 7.12. Type checking không chứng minh authorization

Một object `Order` có thể đúng kiểu nhưng thuộc tenant khác. Một token có đúng shape nhưng đã hết hạn. Một request chứa `user_id: str` không chứng minh caller được phép đọc user ấy.

Authorization, trust boundary, transaction và business invariants vẫn cần được kiểm ở runtime/DB và test. **Type soundness không đồng nghĩa product security**.

## 8. Python typing: từ annotation tới kiểm chứng runtime

### 8.1. Type hints là thông tin tĩnh

Trong Python thông thường, annotations không tự ép runtime từ chối input sai:

~~~python
def double(value: int) -> int:
    return value * 2


assert double(3) == 6
assert double("a") == "aa"  # Python runtime vẫn cho phép phép nhân chuỗi.
~~~

Chú thích `value: int` là dữ liệu cho người đọc và static checker; nó **không tự tạo validation** khi gọi hàm trong runtime Python.

### 8.2. Lỗi checker có thể chỉ ra

~~~python
def double(value: int) -> int:
    return value * 2


result = double("a")  # Checker có thể báo argument type không phù hợp.
~~~

Trong môi trường dùng checker như mypy hoặc Pyright với cấu hình theo project, lời gọi có kiểu `str` được biết tĩnh có thể bị cảnh báo. Nếu caller truyền `Any`, nhiều kiểu kiểm có thể bị bypass; vì thế phạm vi typed code và quy tắc checker quan trọng.

### 8.3. Optional và narrowing

~~~python
from typing import TypedDict


class Task(TypedDict):
    id: int
    title: str


def find_task(tasks: list[Task], task_id: int) -> Task | None:
    for task in tasks:
        if task["id"] == task_id:
            return task
    return None


def title_or_placeholder(tasks: list[Task], task_id: int) -> str:
    task = find_task(tasks, task_id)
    if task is None:
        return "(không tồn tại)"
    return task["title"]
~~~

Sau kiểm tra `if task is None`, checker có thể **narrow** kiểu `Task | None` thành `Task` trong nhánh còn lại, làm đường truy cập rõ hơn.

### 8.4. Một phản mẫu

~~~python
def unsafe_title(tasks: list[Task], task_id: int) -> str:
    task = find_task(tasks, task_id)
    return task["title"]  # Task có thể là None.
~~~

Checker có thể cảnh báo “optional value may not be subscriptable”. Thêm `# type: ignore` không sửa khả năng runtime lỗi; cần xử lý trường hợp không tìm thấy theo contract.

### 8.5. Protocol cho dependency injection

~~~python
from typing import Protocol


class TaskReader(Protocol):
    def get_title(self, task_id: int) -> str | None:
        ...


def label_task(reader: TaskReader, task_id: int) -> str:
    title = reader.get_title(task_id)
    return title if title is not None else "(không tồn tại)"
~~~

Protocol cho static checker diễn đạt “reader cần có phương thức trả `str | None`”. Nó không chứng minh implementation đọc DB không timeout, dữ liệu có đúng quyền hoặc method không có side effect.

### 8.6. Runtime validation ở ranh giới JSON

~~~python
import json
from typing import Any


def parse_quantity(text: str) -> int:
    raw: Any = json.loads(text)

    if not isinstance(raw, dict):
        raise ValueError("expected a JSON object")

    quantity = raw.get("quantity")
    # bool là subclass của int trong Python; contract yêu cầu int thật.
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity must be a positive integer")

    return quantity


assert parse_quantity('{"quantity": 2}') == 2
~~~

Ở đây **runtime check** chứng minh một số điều về giá trị ngay tại boundary: object có trường quantity thuộc kiểu int thật và dương. Parser vẫn cần giới hạn kích thước input/JSON depth theo yêu cầu hệ, xử lý exception `JSONDecodeError` nếu muốn chuyển thành thông báo lỗi nghiệp vụ.

### 8.7. Không type-cast dữ liệu từ mạng để “cho qua checker”

Phản mẫu:

~~~python
from typing import cast

def pretend_quantity(value: object) -> int:
    return cast(int, value)  # Runtime object không bị chuyển thành int.
~~~

`cast` báo cho checker tin một giả định; nó không gọi `int(value)`, không parse và không validate. Nếu `value="abc"`, caller có thể gặp lỗi khi dùng nó như số. Cần validation hoặc converter có error semantics rõ.

### 8.8. Đơn vị kiểu và giới hạn

Hàm nhận `timeout: int` không nói timeout tính bằng **giây hay mili giây**, và không tự từ chối -1. Có thể đặt tên `timeout_ms`, dùng dataclass/value object với constructor kiểm miền, hoặc annotations/refinements phù hợp. Test/monitor vẫn cần xác nhận các trường hợp biên.

### 8.9. Một ví dụ type-safe nhưng sai nghiệp vụ

~~~python
def calculate_total(price: int, quantity: int) -> int:
    return price - quantity
~~~

Kiểu input/output đều là `int`, nhưng công thức có thể sai nếu tổng phải là giá nhân số lượng. Type checker không biết yêu cầu nghiệp vụ là nhân. Đây là lý do phải kết hợp **spec và test**.

### 8.10. Cấu hình checker có ảnh hưởng

Các checker khác nhau và các chế độ strict/basic khác nhau có thể phát hiện bộ lỗi khác nhau. Việc không có warnings từ một lần chạy với rules mặc định **không bảo đảm** tất cả module đã được kiểm, `Any` đã bị hạn chế, hoặc third-party stubs đủ chính xác.

Tài liệu báo cáo nên ghi **phiên bản, config, file phạm vi và exit status**, không chỉ “typecheck pass”.

## 9. TypeScript: kiểu ở thời điểm build và dữ liệu JavaScript runtime

### 9.1. TypeScript không tự xác thực mọi dữ liệu runtime

TypeScript kiểm quan hệ kiểu trong mã nguồn theo cấu hình compiler. Khi phát JavaScript, nhiều khai báo/annotation kiểu được xóa; chúng **không trở thành runtime validator** cho dữ liệu lấy từ mạng hoặc file.

~~~typescript
type Task = {
  id: number;
  title: string;
  completed: boolean;
};

function labelTask(task: Task): string {
  return task.title.trim();
}
~~~

Nếu API trả `title: null` nhưng code tin object đã là Task, lời gọi `trim()` có thể lỗi lúc chạy. Một type alias đúng cú pháp không tự chứng minh JSON bên ngoài hợp lệ.

### 9.2. Type assertion không biến đổi giá trị

~~~typescript
const raw: unknown = JSON.parse('{"quantity":"two"}');
const guessed = raw as { quantity: number };
// guessed.quantity vẫn là chuỗi "two" ở runtime.
~~~

`as` chỉ nói checker tin một mô tả kiểu; nó không chuyển `"two"` thành số, không parse và không kiểm miền. Muốn giá trị thực sự thuộc contract, cần **runtime validation**.

### 9.3. Ưu tiên `unknown` ở ranh giới dữ liệu

~~~typescript
type OrderRequest = {
  productId: string;
  quantity: number;
};

function parseOrderRequest(text: string): OrderRequest {
  const raw: unknown = JSON.parse(text);

  if (typeof raw !== "object" || raw === null ||
      Array.isArray(raw)) {
    throw new Error("expected object");
  }

  const record = raw as Record<string, unknown>;
  if (typeof record.productId !== "string" ||
      record.productId.length === 0 ||
      typeof record.quantity !== "number" ||
      !Number.isSafeInteger(record.quantity) ||
      record.quantity <= 0) {
    throw new Error("invalid order request");
  }

  return {
    productId: record.productId,
    quantity: record.quantity,
  };
}
~~~

Hàm trên kiểm các thuộc tính cần dùng. Nó chưa kiểm kích thước JSON, độ dài productId, quyền người mua, sản phẩm có thật hoặc số lượng có vượt tồn kho. **Validation phải khớp threat model và hợp đồng nghiệp vụ**, không chỉ đảm bảo code không crash.

### 9.4. `unknown` khác `any`

`unknown` buộc developer narrow hoặc validate trước khi sử dụng. `any` cho phép nhiều phép toán mà checker không thể cảnh báo. Cả hai là một phần của gradual typing, nhưng việc dùng `any` ở boundary cần được quản lý vì **phạm vi bảo đảm tĩnh giảm đáng kể**.

### 9.5. Optional và nullable fields

JSON có thể thiếu field, có field với `null` hoặc có giá trị hợp lệ. Các kiểu như `field?: string` và `field: string | null` biểu đạt những khả năng khác nhau theo quy tắc TypeScript/compiler options. Validation cần định nghĩa rõ missing/null/default, nhất là khi patch API phân biệt “không sửa” và “xóa giá trị”.

### 9.6. Literal union và state machine

~~~typescript
type JobStatus = "pending" | "running" | "done" | "failed";

function isTerminal(status: JobStatus): boolean {
  return status === "done" || status === "failed";
}
~~~

Union giúp giới hạn những giá trị status trong typed code, **không bảo đảm transition hợp lệ**. Một sự kiện cũ có thể ghi trạng thái từ done về running nếu code không kiểm version/state transition. Cần business contract và tests.

### 9.7. Exhaustive switch và `never`

~~~typescript
type Result =
  | { kind: "ok"; value: number }
  | { kind: "error"; message: string };

function describe(result: Result): string {
  switch (result.kind) {
    case "ok":
      return String(result.value);
    case "error":
      return result.message;
    default: {
      const unreachable: never = result;
      return unreachable;
    }
  }
}
~~~

Khi thêm một variant mới vào union mà quên xử lý, checker có thể phát hiện chỗ gán vào `never` không còn đúng. Nhưng nếu giá trị runtime do API bên ngoài gửi chưa được validate, một tag lạ vẫn có thể xuất hiện.

### 9.8. Structural typing không chứng minh semantics

Một object có các trường `id: number, title: string` có thể tương thích về cấu trúc với Task, nhưng ID có thể là -1, title có thể dài hàng triệu ký tự và người gọi có thể không có quyền xem task. **Kiểu cấu trúc ≠ tính hợp lệ nghiệp vụ**.

### 9.9. Schema validator và type checker bổ trợ nhau

- Type checker: kiểm quan hệ kiểu giữa các hàm typed.
- Runtime schema validator: kiểm dữ liệu thực đi qua boundary.
- Authorization: xác nhận quyền của actor đối với resource.
- Database: enforce uniqueness/transaction.
- Integration tests: quan sát hành vi khi input lỗi và retry.

Không gộp tất cả vào một lời tuyên bố “hệ TypeScript nên API đã an toàn”.

### 9.10. Đánh giá độ tin cậy của type checker

Khi báo cáo “typecheck pass”, hãy ghi module nào được quét, compiler options, version và chỗ dùng `any`/assertion/unsafe API nếu đáng kể. Trường hợp đường code excluded hoặc runtime input ngoài phạm vi không được xem như đã được kiểm.

## 10. Taint analysis: dữ liệu không đáng tin và các sink nhạy cảm

### 10.1. Source, propagation, sink

**Taint analysis** theo dõi dữ liệu từ **source không đáng tin** đi qua hàm, biến/field và tới **sink nhạy cảm**.

~~~text
HTTP request parameter (SOURCE)
          |
      normalize()
          |
     service method
          |
     build_query()
          |
   database.execute() (SINK)
~~~

Mục tiêu là phát hiện đường input có thể điều khiển một thao tác nguy hiểm mà chưa có kiểm tra theo ngữ cảnh. Cảnh báo là **giả thuyết về đường dữ liệu**, không phải bằng chứng mọi input thực sự gây lỗi.

### 10.2. Validator, encoder và parameterization khác nhau

- **Validator:** xác nhận input thuộc miền cho phép.
- **Output encoding/escaping:** diễn đạt dữ liệu phù hợp cú pháp một ngữ cảnh output.
- **Parameterization:** tách giá trị dữ liệu khỏi cú pháp câu lệnh/query.

HTML-escaped text không tự an toàn cho SQL hoặc shell. Một “sanitize” chung không chứng minh an toàn ở mọi sink.

### 10.3. Ví dụ truy vấn tham số hóa

Phản mẫu mang tính giải thích:

~~~python
# Không nên ghép trực tiếp giá trị do người dùng nhập vào cú pháp SQL:
# sql = "SELECT ... WHERE owner_id = '" + user_input + "'"
~~~

Giải pháp cho giá trị truy vấn khi dùng DB API hỗ trợ parameter binding:

~~~python
import sqlite3


def load_titles(conn: sqlite3.Connection, owner_id: str) -> list[str]:
    rows = conn.execute(
        "SELECT title FROM tasks WHERE owner_id = ?",
        (owner_id,),
    ).fetchall()
    return [row[0] for row in rows]
~~~

Parameter binding bảo vệ **ranh giới cú pháp SQL/giá trị** theo API. Nhưng hàm vẫn có thể rò thông tin nếu caller không được phép truy cập owner_id — **authorization không tự được giải quyết bằng parameterization**.

### 10.4. Nhiều hàm và framework làm tracking khó

Input có thể qua parser, DTO, normalization, cache, service, repository rồi mới đến sink. Analyzer cần models về propagation, alias, return values, third-party libraries hoặc framework. Một missing model gây false negatives; một model quá rộng có thể gây false positives.

### 10.5. Source không đồng nghĩa payload độc hại

Dữ liệu từ request là không đáng tin trong threat model, nhưng đa số request hợp lệ. Cần **xử lý đúng** thay vì coi mọi input xấu. Ví dụ user-supplied title hoàn toàn có thể lưu/hiển thị sau khi giới hạn, parameterize và encode phù hợp nơi output.

### 10.6. Path traversal và filesystem

Một path từ client được nối vào thư mục lưu trữ có thể vượt ranh giới cho phép nếu xử lý không đúng. Khi triage finding, phải xem normalization, symlink, permissions, race giữa kiểm tra và mở file, cùng OS API. Chỉ tìm chuỗi ký tự `..` không đủ để chứng minh mọi tình huống an toàn.

Nên thiết kế hoạt động trong **thư mục cho phép, quyền tối thiểu** và sử dụng các primitive phù hợp OS để hạn chế traversals.

### 10.7. SQL injection warning khác lỗi phân quyền

Một query đã parameterize có thể tránh việc input thay đổi cấu trúc SQL nhưng vẫn trả record của tenant khác nếu backend tin `owner_id` do client tự cung cấp. Cần contract về **actor/resource authorization** và integration tests kiểm người dùng không truy cập dữ liệu người khác.

### 10.8. Taint false positive

Một helper có thể validate đúng nhưng analyzer không biết helper đó là sanitizer theo ngữ cảnh. Cần đối chiếu đường code thực, xem có bypass không, rồi bổ sung model hoặc suppression hẹp với bằng chứng. Không mặc định mọi finding báo “input chưa sanitize” đều là bug thật.

### 10.9. Taint false negative

Static engine có thể chưa nhận diện custom source/sink, reflection, native code hoặc dynamic mapping. “Không có taint warning” không chứng minh mọi dữ liệu không tin cậy đều được xử lý đúng. Cần xét ruleset, model coverage và boundary tests.

### 10.10. Rủi ro cần kèm ngữ cảnh quyền

Một finding source→sink phải được đánh giá với input reachability, process/user permissions, hậu quả nghiệp vụ và các lớp bảo vệ. Không xếp mức nguy hiểm chỉ theo tên rule mà không hiểu đường đi dữ liệu và quyền tác động.

## 11. Phân biệt các nguồn phát hiện lỗi: lint, type checker, SAST, SCA, DAST

### 11.1. Lint

Linter thường kiểm style, convention, cấu trúc dễ sai, unused imports, unreachable branches hoặc cách dùng API. Một số linter hiện đại có phân tích semantic, nhưng không phải mọi rule đều hiểu kiểu và flow sâu.

Lint hữu ích vì **phản hồi nhanh** và chuẩn hóa các lỗi phổ biến. Tuy nhiên một build lint “xanh” chưa phải bằng chứng business correctness.

### 11.2. Static type checking

Type checker kiểm chữ ký hàm, generics, nullability, union và khả năng narrow types trong code được phân tích. Nó giảm nhiều lỗi ghép nối API/module nhưng không chứng minh validation của dữ liệu bên ngoài, authorization hoặc ràng buộc số học.

### 11.3. SAST

**Static Application Security Testing (SAST)** nhắm các pattern rủi ro bảo mật trong source hoặc intermediate representation: source→sink taint flow, dangerous APIs, risky configurations và một số lỗi truy cập dữ liệu.

Tool có thể đưa mức confidence, severity, path trace và CWE-like category. Những nhãn đó **cần được đọc trong bối cảnh**; không mặc định báo cáo security findings = đã xác minh lỗ hổng khai thác được.

### 11.4. SCA

**Software Composition Analysis (SCA)** quan sát dependencies, versions và metadata vulnerability/license/provenance theo phạm vi sản phẩm. Một advisory cho một library version là tín hiệu quan trọng, nhưng **package xuất hiện trong dependency graph** không tự chứng minh vulnerable function được reachable trong ứng dụng.

Tuy vậy risk policy có thể yêu cầu nâng phiên bản ngay cả khi chưa xác nhận reachability. Quyết định dựa trên severity, exploitability, exposure, availability của bản sửa và bối cảnh sản phẩm.

### 11.5. Secret scanning

Secret scanner tìm pattern có thể là API key/credential bị đưa vào repository, file cấu hình hoặc lịch sử version control. Nó có thể báo nhầm dữ liệu demo, đồng thời không thấy secret rò qua runtime logs hay hệ ngoài.

Khi tìm thấy credential thật, chỉ **xóa chuỗi khỏi commit mới** có thể không đủ: cần xét revocation/rotation và phạm vi lộ theo quy trình incident.

### 11.6. DAST

**Dynamic Application Security Testing (DAST)** tương tác với ứng dụng đang chạy trong phạm vi được cấp quyền để xem phản hồi/hành vi. Nó có thể thấy vấn đề tích hợp mà SAST thiếu, nhưng không nhất thiết chỉ ra root cause ở dòng code.

Không sử dụng kiểm thử chủ động trên hệ thống không được phép hoặc production không có kế hoạch bảo vệ/giới hạn tải.

### 11.7. Fuzzing

Fuzzer tạo/biến đổi nhiều input để thực thi parser/handler nhằm tìm crash, bất biến bị phá hoặc sanitizer findings. Coverage-guided fuzzing có thể dẫn tới nhánh sâu; kết quả vẫn phụ thuộc input corpus, harness, time budget và oracle.

### 11.8. Sanitizers

AddressSanitizer, UndefinedBehaviorSanitizer và ThreadSanitizer thường **instrument việc thực thi** để phát hiện một số class lỗi khi đường lỗi chạy, trên toolchain hỗ trợ. Dù compiler chèn instrumentation trước chạy, đây không phải bằng chứng từ **static analysis thuần**.

### 11.9. Formal methods

Một kỹ thuật có thể dùng logic contracts, SMT solver, model checker hoặc theorem prover để chứng minh property trên mô hình. Bằng chứng có sức mạnh cao **theo assumptions**, nhưng không chứng minh tự động rằng mô hình môi trường/network/database chính xác với triển khai thực tế.

### 11.10. Coverage tools

Line/branch coverage mô tả phần code mà test đã chạy. Coverage cao có thể giảm vùng chưa được quan sát nhưng **không kiểm chất lượng assertion**. Một test gọi hàm mà không assert gì có thể tăng coverage mà không phát hiện regression.

### 11.11. Mutation testing

Mutation testing thay đổi có kiểm soát vài biểu thức/lệnh rồi xem test suite có phát hiện hành vi sai không. Nếu nhiều mutants “sống sót”, test có thể thiếu assertion hoặc không bao gồm điều kiện. Score phụ thuộc mutants sinh ra, equivalent mutants và công cụ, không phải thước đo tuyệt đối của độ đúng.

### 11.12. Bảng chọn phương pháp

| Câu hỏi thực tế | Công cụ phù hợp | Điều công cụ không tự nói |
|---|---|---|
| Code có pattern dễ sai? | Lint, compiler warnings | Mọi đường đều đúng |
| Hàm trả kiểu không phù hợp? | Static type checker | JSON runtime hợp lệ |
| Input đi tới sink nhạy cảm? | SAST/taint + review | Finding chắc chắn exploitable |
| Dependency có lỗ hổng đã biết? | SCA + advisory review | Vulnerable API chắc chắn được gọi |
| Credential bị đưa lên Git? | Secret scanner | Không rò qua môi trường khác |
| Parser có crash với bytes lạ? | Fuzzing + sanitizers | Không có crash nào khác |
| API trả đúng schema và lỗi? | Contract/integration tests | Mọi trạng thái phân tán đều đúng |
| Cần xác nhận bất biến toán học? | Proof reasoning + property tests | Những tiền đề ngoài mô hình đúng |
| DB có lost update dưới tải? | Concurrency tests, transaction review | Một lần test sạch nghĩa không race |
| Production bị chậm? | Logs, tracing, profiling | Triệu chứng tự giải thích nguyên nhân |

### 11.13. Một màn hình cảnh báo có thể chứa nhiều nguồn

IDE và CI thường gộp lỗi compiler, warning lint, type errors và security findings trên cùng màn hình. Khi triage, hãy ghi **engine, rule, version/config, severity/confidence** để không đối xử với chúng như một kết luận chắc chắn giống nhau.

### 11.14. Không chọn tool theo số cảnh báo

Một tool báo 5.000 warnings chưa chắc hữu ích hơn tool báo 50 findings có đường đi rõ và phù hợp rủi ro dự án. Tiêu chí lựa chọn nên gồm **phạm vi code, class rủi ro, false positive cost, khả năng remediations, độ lặp lại và chi phí CI**.

## 12. Đọc và xác minh một finding tĩnh

### 12.1. Các thành phần của report

Một finding tốt thường có:

- **Rule ID/category:** rule kiểm thuộc tính nào.
- **Location:** vị trí code bị nghi, nhưng không nhất thiết root cause.
- **Severity/confidence:** đánh giá sơ bộ theo tool.
- **Source/trace:** đường dữ liệu hoặc điều kiện làm cảnh báo có thể xảy ra.
- **Assumptions:** đặc biệt khi dựa vào external library models.
- **Suggested remediation:** đề xuất sửa, không phải câu trả lời chắc đúng.
- **Scope/limit:** file excluded, timeout, unsupported constructs khi có.

### 12.2. Cảnh báo possible-null-dereference

~~~python
def task_title(repo, task_id: int) -> str:
    task = repo.get(task_id)
    return task.title
~~~

Nếu `repo.get` có thể trả `None`, checker có thể báo lỗi tại `task.title`. Cần kiểm **hợp đồng repository** và đường caller. Nếu task không tồn tại là tình huống hợp lệ, cần trả lỗi/not-found hoặc default theo thiết kế.

~~~python
def task_title(repo, task_id: int) -> str:
    task = repo.get(task_id)
    if task is None:
        raise LookupError(f"task {task_id} not found")
    return task.title
~~~

Sửa này giả định API repo trả object có `title` khi không None. Type checker có thể giúp narrowing; integration test mới kiểm repo thật tuân hợp đồng.

### 12.3. Cảnh báo biến chưa được gán

~~~python
def classify(value: int) -> str:
    if value >= 0:
        result = "nonnegative"
    return result  # value âm -> result chưa được gán.
~~~

Một test với value=5 pass không bác warning. Test value=-3 có thể tái hiện lỗi. Cách sửa phải quyết định **value âm được phép không**, rồi thêm nhánh trả lỗi/kết quả đúng yêu cầu.

### 12.4. Cảnh báo resource leak

~~~python
from pathlib import Path


def read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8") as stream:
        return stream.read()
~~~

Dùng context manager giúp file được đóng khi rời scope theo hợp đồng runtime, kể cả khi có exception trong block. Nhưng nó không tự giải quyết **path authorization**, thay đổi file đồng thời hoặc encoding ngoài dự kiến.

### 12.5. Cảnh báo unused result

Một số API trả trạng thái thành công/thất bại. Nếu caller bỏ qua, hệ có thể báo “đã lưu” dù lưu thất bại. Cần kiểm API contract: có kết quả nào **bắt buộc** phải xử lý? Không phải mọi giá trị trả về đều quan trọng.

### 12.6. Cảnh báo unreachable code

Một nhánh có điều kiện mâu thuẫn có thể không bao giờ chạy. Có thể là typo hoặc code cũ. Tuy nhiên analyzer có thể có assumptions về overflow/alias/feature flags; trước khi xóa phải kiểm trạng thái và side effects thực tế.

### 12.7. Cảnh báo integer overflow

Nếu một giá trị count từ file được nhân với kích thước phần tử để cấp phát, nên kiểm overflow **trước phép toán** và giới hạn tài nguyên. Compiler/type checker có thể hỗ trợ phát hiện một phần nhưng không biết miền dữ liệu và memory budget nếu chưa được mô tả.

### 12.8. Cảnh báo input tới SQL/file sink

Nên xác định input có thật sự điều khiển cú pháp hay đã dùng parameterization; nếu có filesystem path, xét canonicalization, symlink và permissions. Sau đó kiểm authorization nghiệp vụ. Không đóng finding chỉ vì có một helper tên `sanitize` mà chưa xem nó làm gì.

### 12.9. Cảnh báo thiếu await

Với coroutine, một lời gọi có thể chỉ tạo đối tượng coroutine, chưa thực thi tác vụ dự định nếu không await/schedule. Checker/linter có thể bắt một số trường hợp; cần đối chiếu async framework, lifecycle, lỗi và cancellation policy.

### 12.10. Cảnh báo lock discipline

Nếu tài nguyên được bảo vệ bởi lock nhưng một đường code đọc/ghi khi chưa giữ lock, analyzer có thể báo race. Kiểm cả **aliasing và lifetime**, vì chỉ khóa một câu kiểm điều kiện rồi unlock trước khi dùng vẫn có thể TOCTOU.

### 12.11. Đừng chèn assertion chỉ để tool im lặng

~~~python
assert task is not None
~~~

Câu này có thể giúp narrowing, nhưng có thể tạo crash khi task thật sự None; hơn nữa một số runtime modes có thể tắt assertions. Nếu trường hợp missing là lỗi nghiệp vụ, dùng validation/exception xử lý chủ động thay vì assertion không có contract.

### 12.12. Mẫu triage evidence

~~~text
Finding: possible-null-dereference
Source: repository.get(task_id) may return None
Sink: return task.title
Claim: có đường đi task=None tới dòng truy cập title
Assumptions: repo.get contract cho phép missing ID
Verification:
  - đọc contract/stubs của repo.get
  - thêm unit test repo trả None
  - kiểm error policy của service
Fix:
  - xử lý not-found rõ và ghi regression test
Status:
  CONFIRMED / FALSE_POSITIVE / NEEDS_MORE_EVIDENCE
~~~

Đây là **mẫu báo cáo giả định**. Không ghi số dòng, run ID hoặc kết quả tool thật nếu chưa quan sát trong một dự án cụ thể.

### 12.13. Cần test theo đường dẫn finding

Nếu warning cần `task=None`, chạy test với task có thật không liên quan. Nếu warning liên quan user input thiếu validation, test nên chọn input khiến đường bypass thực sự reachable. Kết quả pass/fail phải được diễn giải theo **đường và điều kiện đã đặt ra**.

### 12.14. Root cause có thể ở nơi khác

Một warning xảy ra tại `save_task()` nhưng nguồn gốc là caller truyền object chưa validate hoặc lifecycle của tài nguyên bị phá từ trước. Sửa duy nhất dòng cuối có thể che triệu chứng. Cần theo dấu **source, invariant và đường cập nhật** để chọn nơi sửa đúng nhất.

## 13. Kết hợp nhiều nguồn bằng chứng: từ cảnh báo đến kết luận

### 13.1. Bắt đầu từ claim cần xác minh

Ví dụ claim: “Hàm giữ tồn kho không làm stock âm khi nhiều request đồng thời.” Type checker có thể xác nhận quantity có kiểu int; static analyzer có thể tìm nhánh bỏ validation; unit test chạy stock=5, quantity=2; nhưng **đồng thời** cần DB transaction/isolation, atomic update và concurrency tests. Không có một chữ “pass” chung cho mọi phần.

### 13.2. Bản đồ claim → evidence

| Claim | Bằng chứng chính | Bổ trợ | Giới hạn |
|---|---|---|---|
| Hàm không dereference None | Nullability/flow analysis | Missing-case unit test | Dynamic/FFI ngoài mô hình |
| JSON có quantity dương | Runtime validation | Boundary/property tests | Các đường bypass |
| Input không biến thành cú pháp SQL | Parameterization + SAST/review | Integration tests | Custom sinks/models |
| Stock không âm khi concurrent | DB constraints/atomic transaction | Concurrency tests | Isolation và crash recovery |
| File luôn được đóng | Context manager/ownership | Leak analysis/test | Native handles bên ngoài |
| API đúng error contract | Spec + contract tests | Logs/E2E | Deployment variants |
| Dependency không có advisory quan trọng | SCA + policy review | Exposure assessment | Advisory/versions không hoàn chỉnh |

### 13.3. Observation khác interpretation

Log “request timeout” là một **quan sát**. Kết luận “DB chắc chắn chưa commit” là một **suy diễn** và có thể sai nếu DB commit rồi response bị mất. Một báo cáo tốt tách rõ sự kiện quan sát được, giả thuyết về nguyên nhân và cách kiểm giả thuyết.

### 13.4. Bằng chứng có phạm vi

- **Verified within scope:** Test input X pass tại commit/env Y.
- **Supported hypothesis:** Static path analysis gợi ý đường lỗi nếu điều kiện Z thực sự xảy ra.
- **Not established:** Không có test/analysis nào trả lời một claim rộng hơn.

Không dùng “0 warnings” để suy toàn bộ codebase không có lỗi; không dùng một unit test để chứng minh crash durability.

### 13.5. Tính độc lập của nguồn

Hai static tools dùng cùng rule database hoặc cùng engine không hẳn là hai chứng cứ độc lập. Ba unit tests đều mock một dependency sai có thể cùng pass vì cùng **giả định sai**. Sự đa dạng về phương pháp giúp hơn là đếm số cảnh báo: spec review, static code, integration tests và runtime signals.

Không cộng xác suất hoặc tuyên bố “99,99% chắc chắn” khi không có mô hình đo độ tin cậy thực.

### 13.6. Evidence chain

~~~text
Claim:
  Caller có thể truy cập trường trên None.

Static clue:
  repository.get(id) -> Task | None
  caller dùng task.owner_id không guard.

Contract evidence:
  Missing task là tình huống hợp lệ.

Reproduction:
  Fake repository trả None và unit test chạy path.

Fix:
  Handle not-found rõ theo API contract.

Regression:
  Test missing/existing paths và checker.

Remaining uncertainty:
  Các caller khác và production integration.
~~~

Đây là **mẫu suy luận**, không phải log hoặc kết quả kiểm thử đã chạy.

### 13.7. Khi kết quả mâu thuẫn

Static tool báo possible UAF, sanitizer không báo. Có thể warning là false positive; cũng có thể sanitizer chưa chạy đường lỗi, module không instrument, race hiếm hoặc mô hình allocator khác. Hãy tạo **kiểm tra phân biệt các giả thuyết** thay vì chọn kết quả mình thích.

### 13.8. Evidence ledger

| ID | Claim | Evidence | State | Limit |
|---|---|---|---|---|
| E1 | Missing task được reject | Unit test fake repo | Verified within test scope | Chưa kiểm DB thật |
| E2 | ID unique | DB schema unique constraint | Supported by schema | Chưa test concurrent inserts |
| E3 | Không có data race | TSan chưa phát hiện | Inconclusive | Interleavings hữu hạn |
| E4 | API từ chối malformed JSON | Sandbox integration test | Verified within sandbox | Deploy khác có thể cấu hình khác |

Bảng là mẫu diễn giải. Với dữ liệu thật cần ghi commit/version, tool/config và owner.

### 13.9. Không đếm “ba công cụ xanh” như ba chứng minh

Một hàm có type int→int, lint pass và unit tests pass nhưng tính tổng bằng phép trừ thay vì phép nhân theo yêu cầu. Cả ba không tự sửa đặc tả sai. Evidence phải bám vào **claim và failure model**, không vào số ô xanh.

### 13.10. Những giới hạn phải xuất hiện trong kết luận

Mỗi kết luận nên nêu code/version/config được kiểm, input được thử, dependency được mock, những đường excluded, rủi ro concurrency/crash/retry và việc còn chưa xác minh. “Không phát hiện lỗi X trong phạm vi Y” trung thực hơn “không còn lỗi”.

### 13.11. Chọn mức kiểm theo rủi ro

Một formatter nhỏ có thể cần type checking và unit tests; payment/authorization cần chứng cứ mạnh hơn về transaction, retry, user roles và provider integration. Mục tiêu là **quyết định an toàn với chi phí hợp lý**, không thu thập công cụ như vật trang trí.

## 14. Quy trình triage và gỡ lỗi có chứng cứ

### 14.1. Bước 1 — Phát biểu giả thuyết kiểm được

Thay vì “SAST báo unsafe”, viết: “Khi repository trả None, service đọc thuộc tính trước khi trả not-found.” Claim có điều kiện, điểm lỗi và hành vi để kiểm.

### 14.2. Bước 2 — Xác định đặc tả

Khi không tìm được task, service phải trả mã lỗi nào? Nếu chưa có contract, phải thống nhất hành vi mong muốn trước khi sửa, không tự thêm default che lỗi.

### 14.3. Bước 3 — Đọc đường đi

Xem source, guard, transformations, sink, feature flags, annotations và assumptions của tool. Xác định code có được build/deploy thật hay chỉ là nhánh test.

### 14.4. Bước 4 — Tái hiện tối thiểu

Tạo input làm đường cảnh báo xảy ra: fake repo trả None, malformed JSON, file thiếu header, hoặc concurrent threads với barriers. Không chạy phép thử phá dữ liệu trên hệ không được cấp quyền.

### 14.5. Bước 5 — Kiểm root cause

Xét validation thiếu, type contract sai, model của checker thiếu, aliasing, race/TOCTOU, transaction DB, dependency khác giả định hoặc nghiệp vụ chưa rõ. Một cast/suppression có thể dập cảnh báo mà không sửa root cause.

### 14.6. Bước 6 — Sửa tại ranh giới phù hợp

Input bên ngoài cần validate tại API boundary; nghiệp vụ cần giữ invariant tại domain layer; uniqueness cần enforce tại DB khi concurrent; external retry cần business idempotency. Không đẩy tất cả vấn đề vào một hàm if kiểm rồi thôi.

### 14.7. Bước 7 — Regression tests

Test tái hiện failure path phải kiểm expected behavior của bản sửa. Thêm các case lân cận: missing, empty, None, 0, âm, maximum, malformed và những trạng thái chuyển tiếp nếu liên quan.

### 14.8. Bước 8 — Phối hợp các loại kiểm

Sau sửa có thể chạy type checking, lint, SAST rule từng báo, unit tests, integration/concurrency tests tùy loại lỗi. Trước báo cáo phải phân biệt **các bước đã chạy** và **các bước dự kiến**, không bịa kết quả.

### 14.9. Bước 9 — Rà những nơi dùng chung contract

Lỗi từ `get_task() -> Task | None` có thể xuất hiện ở nhiều callers. Cần tìm các đường tương tự trong phạm vi quyền sở hữu và thêm type contract/guard dùng chung đúng chỗ; không coi sửa một dòng = giải quyết toàn bộ họ lỗi.

### 14.10. Bước 10 — Triển khai và quan sát

Sau release, theo dõi error rates, logs/traces, invariants và feedback. Một lỗi hiếm không tái hiện ngay không chứng minh đã loại bỏ; test và bằng chứng runtime có phạm vi thời gian/tải.

### 14.11. Trạng thái xử lý finding

~~~text
NEW
  |
  v
TRIAGE
  ├─ FALSE_POSITIVE → evidence + scoped suppression
  ├─ NEEDS_MORE_EVIDENCE → path review/reproduction
  ├─ ACCEPTED_RISK → owner/mitigation/review date
  └─ CONFIRMED_BUG → fix → regression → review → release
~~~

**Accepted risk không đồng nghĩa đã sửa; false positive cần chứng minh**, không chỉ vì warning bất tiện.

### 14.12. Một mẫu báo cáo trung thực

~~~text
Title: Missing task may cause unhandled attribute access
Observed: test with repository returning None raises exception
Expected: not-found response under API contract
Static evidence: optional dereference warning
Root cause: caller missing guard
Fix: explicit not-found branch
Verification: targeted test and type check (chỉ khi đã chạy)
Remaining: production integration and all callers not yet assessed
~~~

Không ghi commit hash, test status hay số dòng thật nếu chưa quan sát tại dự án cụ thể.

## 15. Case study: dịch vụ đơn hàng có lỗi ở nhiều lớp

Ta xây dựng ví dụ giả định: API nhận `product_id` và `quantity` từ JSON, tìm sản phẩm, tính tiền và giữ tồn kho. Bài toán cho thấy **kiểu đúng, code chạy và nghiệp vụ đúng** là những mệnh đề khác nhau.

### 15.1. Đặc tả tối thiểu

~~~text
Request:
  product_id: non-empty string
  quantity: integer, 1 <= quantity <= 1000

Product:
  unit_price >= 0 (theo đơn vị tiền nhỏ nhất)
  product tồn tại và được phép bán

Business:
  total = unit_price * quantity
  không giữ tồn kho nếu available < quantity
  một ý định reserve không trừ kho hai lần

Failure:
  input sai không mutate DB
  product không tồn tại trả not-found
  transaction lỗi không trả business success
~~~

Đây là **đặc tả minh họa**, không phải chứng cứ một API thật đã triển khai.

### 15.2. Đoạn code có nhiều giả định ngầm

~~~python
def calculate_total(repo, product_id: str, quantity: int) -> int:
    product = repo.find(product_id)
    return product.unit_price - quantity
~~~

Các vấn đề có thể tồn tại:

1. Repo trả None khi không tìm thấy → dereference sai.
2. Quantity âm, boolean hay string tại runtime → thiếu boundary validation.
3. Công thức **trừ** thay vì **nhân**, nhưng cả hai đều int-correct.
4. Đơn vị giá, currency, rounding chưa có contract.
5. Quyền của user đối với sản phẩm chưa được kiểm.
6. Reservation/transaction và retry không được giải quyết.

Type checker có thể bắt điểm (1) nếu `repo.find` được annotate `Product | None`, nhưng không tự hiểu điểm (3) vì phép trừ cũng hợp lệ trên ints.

### 15.3. Tách lõi tính tiền có validation

~~~python
def line_total(unit_price: int, quantity: int) -> int:
    if type(unit_price) is not int or unit_price < 0:
        raise ValueError("unit_price must be a nonnegative integer")
    if type(quantity) is not int or not (1 <= quantity <= 1000):
        raise ValueError("quantity out of range")

    return unit_price * quantity
~~~

Hàm dùng **số nguyên đơn vị tiền nhỏ nhất** theo giả định để tránh nhầm số thực nhị phân. Nó chưa xử lý tax/discount, currency conversion hoặc kiểu số giới hạn trong DB. Runtime validation tại API và authorization vẫn cần riêng.

### 15.4. Static evidence

- Type checker kiểm các typed callers truyền ints theo annotation.
- Flow analysis có thể cảnh báo optional dereference ở đường không có product.
- Linter có thể phát hiện một số pattern/code branches nghi ngờ.
- Không tool chung nào tự biết formula nghiệp vụ phải là nhân nếu không có contract/rule phù hợp.

### 15.5. Unit tests hướng dẫn

~~~python
import unittest


class LineTotalTests(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(line_total(25000, 2), 50000)

    def test_zero_price(self):
        self.assertEqual(line_total(0, 3), 0)

    def test_invalid_quantities(self):
        for quantity in (0, -1, True, 1001):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValueError):
                    line_total(25000, quantity)

    def test_negative_price(self):
        with self.assertRaises(ValueError):
            line_total(-1, 2)
~~~

Đây là **đoạn test đề xuất để chạy**, không phải báo cáo đã chạy trong quá trình biên soạn. Tests kiểm vài input và biên; không chứng minh DB concurrency.

### 15.6. Property theo đặc tả

Với price >= 0, 1 <= quantity <= 1000, nếu không có thuế/chiết khấu:

\[
line\_total(p,q)=p\cdot q.
\]

Có thể dùng property-based tests sinh nhiều input trong miền, kiểm kết quả không âm và công thức. Nếu business thay cách tính tổng, property phải thay; **oracle xuất phát từ yêu cầu**, không từ hành vi code bất kỳ.

### 15.7. Concurrency trong DB

Giả sử available=5, hai request cùng muốn giữ 4. Nếu cả hai đọc 5 rồi cùng ghi 1, có thể tạo reservation 8 dù stock chỉ 5. Hai unit tests tuần tự vẫn pass.

Có thể dùng conditional update trong transaction:

~~~sql
UPDATE inventory
SET available = available - 4
WHERE product_id = 'P01'
  AND available >= 4;
~~~

Cần kiểm affected rows/commit và unique reservation key nếu retry có thể giao lặp. SQL là minh họa một phần thiết kế, không phải workflow kho hoàn chỉnh.

### 15.8. Bảng bằng chứng theo claim

| Claim | Bằng chứng có thể có | Cần thêm |
|---|---|---|
| Caller dùng đúng kiểu | Checker trên typed callers | Runtime input/Any boundary |
| Quantity dương | Guard trong line_total | Tất cả callers + API tests |
| Tổng đúng công thức | Spec + unit/property tests | Currency, discount, rounding |
| Không giữ vượt kho | Atomic SQL/constraint proposal | DB transaction/concurrency test |
| Retry không trừ lặp | Chưa có | Idempotency key + business constraint |
| Quyền truy cập đúng | Chưa có | Auth policy + integration tests |
| Bền qua crash | Chưa có | Transaction/durability evidence |

**Chính sự thiếu các hàng đã kiểm mới tạo kế hoạch tiếp theo**, không phải lý do để tuyên bố hệ đã an toàn.

### 15.9. Kiểu cùng nhau nhưng đơn vị khác nhau

`unit_price: int` có thể biểu diễn VND ở module A và cent ở module B. Checker không biết sự khác biệt nếu hai bên đều dùng int. Value object, `currency`, explicit unit conversion và tests theo contract giúp giảm nhầm lẫn.

### 15.10. Cách chọn nơi sửa

API boundary kiểm JSON; domain core kiểm business invariant; repo nêu `Product | None`; DB enforce transaction/uniqueness; authorization service bảo vệ quyền; tests và metrics quan sát kết quả. **Mỗi lớp giữ một ranh giới riêng**, không phải nhiều lớp vì hình thức.

## 16. Đưa type checking và static analysis vào CI

### 16.1. Giá trị của kiểm tra sớm

Một lỗi gọi sai kiểu hoặc bỏ nhánh xử lý None thường rẻ hơn khi phát hiện trong PR so với sau deploy. CI giúp kết quả lặp lại và tạo evidence gắn commit, không phụ thuộc từng developer nhớ chạy lệnh trên laptop.

### 16.2. Pipeline điển hình

~~~text
Pull request
   |
   +--> formatting/lint
   +--> static type checking
   +--> unit tests
   +--> SAST (modules/rules đã chọn)
   +--> dependency + secret checks
   +--> integration/contract tests nếu có env
   |
   v
Review (claim + evidence + limitations)
   |
   v
Merge / release
   |
   v
Observability + incident feedback
~~~

Không nhất thiết mọi tool chạy sâu trên mỗi commit; lịch/độ sâu cần cân bằng rủi ro, chi phí và pipeline feedback.

### 16.3. Ví dụ lệnh tham khảo

Trong dự án Python **đã cài và cấu hình các công cụ**, có thể dùng:

~~~bash
python -m mypy src
python -m unittest discover -s tests
~~~

Đây không phải lời xác nhận package mypy có sẵn, thư mục src/tests tồn tại hoặc các tests dùng unittest. Cần xem manifest/config của dự án thật trước khi gọi lệnh.

### 16.4. Scan scope có thể bị thiếu

Một lần tool báo pass chỉ có nghĩa các file/rules đã chọn báo không lỗi theo cấu hình ấy. Hãy kiểm excluded paths, generated/vendor code, strictness, suppressions, timeouts và tool versions. Một pipeline “xanh giả” có thể chỉ chạy sai thư mục.

### 16.5. Baseline cho codebase cũ

Lần đầu bật analyzer có thể có hàng trăm warnings. Có thể tạo baseline minh bạch với owner/review và chặn **lỗi mới**, đồng thời ưu tiên sửa những rủi ro nặng đã tồn tại. Baseline không đồng nghĩa xóa mọi nghĩa vụ xử lý lỗi cũ.

### 16.6. Suppression hẹp

Với finding đã được chứng minh không áp dụng, ghi rule ID, vị trí giới hạn, lý do, evidence và điều kiện xem lại. Ignore một module lớn có thể che bug mới không liên quan.

### 16.7. Phân tầng rule theo chi phí và severity

Lint/type check nhanh thường phù hợp trên PR. Phân tích sâu hơn, fuzz lâu hoặc full dependency audit có thể chạy theo chính sách riêng. Nhưng critical finding ở public-facing code có thể cần chặn merge ngay theo risk policy.

### 16.8. Không tối ưu bằng cách tắt lỗi

Nếu checker báo `Any` lan rộng, chèn cast/ignore có thể làm dashboard sạch nhưng giảm độ bảo đảm. Một fix tốt sửa contract, validation hoặc modeling, rồi bổ sung regression tests.

### 16.9. Chỉ số theo dõi

Có thể đo số findings mới, thời gian triage, confirmed true/false positive trên sample đã xác minh, số suppressions tồn đọng, type coverage, bug leakage vào production và test flakiness. Không dùng số warning làm thước đo hiệu suất cá nhân duy nhất vì dễ tạo động cơ che cảnh báo.

### 16.10. Review phải đi kèm evidence

Một PR sửa null handling nên mô tả behavior missing ID, kết quả test và ảnh hưởng API. Một PR đổi DB transaction phải có concurrency/integration evidence phù hợp; chỉ typecheck pass không đủ.

### 16.11. CI thực thi code và cũng có rủi ro

Build scripts, dependencies và integration tests có thể có side effects. Dùng môi trường cô lập, secret management và test accounts được cấp quyền; không tự động chạy những lệnh phá dữ liệu hoặc gọi dịch vụ thật được sao chép từ Markdown.

### 16.12. “CI pass” là kết luận có phạm vi

Nên báo “mypy và bộ unit tests đã chạy theo config X, commit Y, result Z”, thay vì “chương trình chắc chắn không còn lỗi”. Nếu công cụ bị skip/timeout, cần ghi điều ấy, không đánh dấu pass.

## 17. Thiết kế kiểu để loại trừ trạng thái sai

### 17.1. Vì sao int không đủ?

Một hàm nhận ba ints `value, rate, scale` có thể bị caller truyền nhầm `rate` và `scale` mà checker không biết. Có thể dùng keyword-only arguments, value objects hoặc phân biệt unit types.

### 17.2. Keyword-only arguments

~~~python
def convert_amount(
    value: int, *, rate: int, scale: int
) -> int:
    if scale <= 0:
        raise ValueError("scale must be positive")
    return value * rate // scale


assert convert_amount(100, rate=3, scale=2) == 150
~~~

Keyword-only giảm nhầm thứ tự; runtime validation bảo vệ chia 0. Công thức rounding và overflow ở storage vẫn cần contract.

### 17.3. Value object giữ bất biến

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class PositiveQuantity:
    value: int

    def __post_init__(self) -> None:
        if type(self.value) is not int or self.value <= 0:
            raise ValueError("quantity must be positive")
~~~

Constructor chuẩn bảo đảm object được tạo thành công có value hợp lệ trong mô hình dự kiến. Dữ liệu deserialize/unsafe manipulation hoặc object bị bypass vẫn cần xét theo runtime.

### 17.4. Type-state design

Một pipeline có thể biểu diễn giai đoạn bằng các kiểu:

~~~text
RawRequest
    |
validate() -> ValidatedOrder
    |
authorize() -> AuthorizedOrder
    |
persist() -> PersistedOrder
~~~

Kiểu giúp khó gọi sai thứ tự trong typed code, nhưng tên `AuthorizedOrder` không thay code **thật sự kiểm quyền**, và kiểu `PersistedOrder` không tự tạo DB transaction.

### 17.5. Sum types cho nhiều lỗi

Kết quả `Ok(Task) | NotFound | Unauthorized | Conflict` có thể làm caller phải xét nhiều nhánh theo type system. Exhaustive handling hữu ích khi thêm lỗi mới, nhưng runtime network response vẫn cần schema validation.

### 17.6. Non-null và non-empty khác nhau

Một `list[int]` không null vẫn có thể rỗng. `values[0]` có thể lỗi nếu không kiểm len; `int` không tự là số dương. Type annotations nên kết hợp checks/refinements cho những tiền đề về miền giá trị.

### 17.7. Ownership là kiểu bảo đảm khác

Rust safe ownership/borrow checking có thể ngăn nhiều use-after-free/data races theo mô hình ngôn ngữ, trong khi Python/TypeScript thường tập trung các hợp đồng khác. Dù vậy sai logic, `unsafe`/FFI, tài nguyên quá lớn và distributed concurrency vẫn cần kiểm riêng.

### 17.8. ID cùng cấu trúc nhưng khác ý nghĩa

`CustomerId` và `OrderId` đều có thể là UUID string nhưng không được hoán đổi. `NewType`/branded wrappers hoặc domain classes có thể giảm lỗi gọi sai; tại DB/API vẫn cần check ID thuộc resource và caller có quyền.

### 17.9. Type coverage không là test coverage

Typed code có thể chưa từng được test; unit tests có thể chạy trên các đường dùng `Any`/dynamic input. Hai chỉ số bổ trợ, không thể thay thế nhau hoặc cộng thành “100% đúng”.

### 17.10. Tránh lạm dụng kiểu phức tạp

Không cần biến mọi biến nhỏ thành wrapper gây khó đọc. Ưu tiên boundaries dễ nhầm: tiền, đơn vị thời gian, IDs, workflow states, nullable results và validated inputs. Cân nhắc ergonomics và tốc độ phát triển.

### 17.11. Kiểu giúp review hợp đồng rõ hơn

Signature `reserve(quantity: PositiveQuantity) -> ReservationResult` nói được nhiều hơn nhận một int vô danh. Nhưng không nói DB transaction, retry và idempotency key; design doc và tests vẫn cần.

### 17.12. Kiểu là một nguồn của đặc tả, không phải toàn bộ

Nếu kiểu chỉ mô tả giá trị hợp lệ theo cấu trúc, còn sản phẩm yêu cầu side effects/permission/performance, phải kết hợp **bằng chứng khác**. Một bộ kiểu hoàn hảo không làm thuật toán sai trở thành đúng.

## 18. Đồng thời và hệ thống phân tán: vì sao một báo cáo tĩnh có thể chưa đủ

### 18.1. Data race và race condition

**Data race** trong một số mô hình ngôn ngữ (như C/C++) liên quan đến truy cập cùng vùng nhớ đồng thời, ít nhất một ghi và thiếu đồng bộ hợp lệ. **Race condition** rộng hơn: kết quả chương trình phụ thuộc thứ tự xen kẽ các sự kiện, kể cả giữa process hoặc dịch vụ qua mạng.

Một static type checker có thể xác nhận hai biến là int, nhưng không tự chứng minh mọi lịch chạy đồng thời đều giữ đúng nghiệp vụ.

### 18.2. Ví dụ lost update

~~~text
Initial counter = 10

Worker A              Worker B
read 10                read 10
compute 11             compute 11
write 11               write 11

Expected after 2 increments: 12
Observed possibility:         11
~~~

Hai hàm increment có thể được type-check hoàn toàn và pass các unit tests chạy tuần tự. Lỗi là **đồng bộ và tính nguyên tử**, không phải lỗi kiểu.

### 18.3. Trong một process: lock và atomic operations

Một lock bảo vệ read–modify–write nếu **mọi code path** truy cập cùng state đều tuân giao thức và lifetime của lock đúng. Một atomic increment cũng có thể đủ cho counter đơn, nhưng không tự giữ invariant giữa nhiều field.

Static race checkers và ThreadSanitizer có thể giúp tìm một số data races trong code phù hợp. Không có warning không chứng minh mọi scheduling đều an toàn.

### 18.4. Trong DB: isolation và atomic update

Nếu hai process khác nhau cập nhật cùng hàng DB, lock in-memory của mỗi process **không phối hợp** với process khác. Cần transaction isolation, row locking hoặc atomic conditional updates/uniqueness theo DBMS.

Một ví dụ đặt giữ kho:

~~~sql
UPDATE inventory
SET available = available - 2
WHERE product_id = 'P01'
  AND available >= 2;
~~~

Cần kiểm affected rows và commit. SQL biểu diễn một bảo vệ tại DB; nếu workflow gồm nhiều bảng/service, cần transaction và compensation/idempotency theo hợp đồng.

### 18.5. Retry làm side effect lặp

API gọi payment provider bị timeout. Có thể provider đã commit payment nhưng response không về; retry với một request ID mới có thể gây charge lặp. Đây là lỗi distributed **không thể suy từ kiểu dữ liệu trả về**.

Cần provider-side idempotency key theo contract, status query/reconciliation, giới hạn retry và quan sát business effects. Unit test với fake provider không tự chứng minh provider thật có semantics tương đương.

### 18.6. At-least-once và duplicate delivery

Một message consumer có thể commit DB rồi crash trước ACK; broker redeliver. Static typing không bảo vệ việc cùng event trừ tồn hai lần. Cần **business idempotency key**, inbox marker/DB effect cùng transaction, unique constraints hoặc cơ chế tương ứng.

### 18.7. Thứ tự phiên bản sự kiện

Một event `OrderConfirmed(version=2)` đến sau `OrderCancelled(version=3)` có thể ghi đè trạng thái mới nếu consumer không kiểm version/state machine. Các event đều đúng schema, nhưng **thứ tự hiệu quả nghiệp vụ** sai.

Cần version checks, partition/order policy, buffering/reconciliation hoặc serialized per-key processing theo thiết kế.

### 18.8. Network failure và trạng thái không rõ

TCP timeout, HTTP 502, gói ACK mất hoặc service restart không tự cho biết side effect đã commit chưa. Log “client disconnected” cũng không suy chắc DB rollback. Để điều tra, kết hợp traces, request ID, DB records, provider status và retry logs.

### 18.9. Test concurrency phải kiểm kết quả cuối

Không chỉ đếm “handler được gọi đúng 2 lần”. Assert invariant như stock không âm, số reservation hợp lệ và số charges per business key. Nếu worker chạy nhiều lần nhưng chỉ một effect commit, đó có thể là behavior đúng trong at-least-once.

### 18.10. Vì sao chaos testing không là bằng chứng toàn diện?

Cố tình kill worker hoặc ngắt mạng trong môi trường được phép có thể phát hiện cửa sổ lỗi. Nhưng chỉ thử một lần/tại một mốc không bao hết các interleavings và state transitions. Kết hợp **fault model, invariants, static review và repeated controlled tests** để có cơ sở hơn.

### 18.11. Bảng lớp bằng chứng cho lỗi đồng thời

| Rủi ro | Bằng chứng phân tích | Bằng chứng chạy |
|---|---|---|
| Data race trong shared memory | Ownership/lock analysis | TSan/stress tests |
| Lost update DB | Transaction/isolation review | Concurrent transaction tests |
| Duplicate message effect | Idempotency/unique key analysis | Redelivery simulation |
| Event tới sai thứ tự | Version/state-machine spec | Out-of-order replay tests |
| Timeout không rõ outcome | Idempotency/provider contract | Timeout + reconciliation tests |
| Resource saturation | Queueing/capacity model | Load tests, telemetry |

### 18.12. Không coi “đúng kiểu” là “đúng hệ thống”

Kiểu dữ liệu là điều kiện rất quan trọng, nhưng không mô tả mọi ràng buộc về thứ tự, đồng thời, quyền, thời gian và tác dụng ngoài tiến trình. Những điều này phải được thêm vào **spec, implementation và bằng chứng riêng**.

## 19. Đặc tả, thuộc tính và lập luận hình thức giúp kiểm tính đúng

### 19.1. Test oracle đến từ đâu?

Một phép kiểm muốn nói kết quả đúng cần có **oracle**: đặc tả, công thức, mô hình, dữ liệu đã xác minh hoặc quy tắc nghiệp vụ. Nếu expected output chỉ được copy từ version code hiện tại, test có thể giữ mãi một bug.

### 19.2. Preconditions và postconditions

Ví dụ binary search trên mảng tăng dần:

~~~text
Precondition:
  array được sắp tăng dần
  left/right trong phạm vi hợp lệ

Postcondition:
  trả vị trí i sao cho array[i] = target
  hoặc trả not-found nếu không có target
~~~

Một unit test với input tăng dần chỉ kiểm vài case. Một proof có thể suy tính đúng **nếu precondition thật sự đúng**; nếu caller truyền mảng chưa sort, kết luận không còn áp dụng.

### 19.3. Loop invariant

Một vòng lặp cần giữ một bất biến đúng trước và sau mỗi iteration. Với binary search, một cách lập luận là nếu target tồn tại thì nó vẫn nằm trong khoảng tìm kiếm còn lại, theo điều kiện mảng đã sắp và update bounds đúng.

Static/formal tools có thể hỗ trợ kiểm invariant nhưng cần mô hình số nguyên, overflow, array bounds và termination; proof không tự đến từ vài dòng type annotations.

### 19.4. Hoare-style reasoning

Có thể viết:

\[
\{P\}\ C\ \{Q\}
\]

với \(P\) là tiền điều kiện, \(C\) là chương trình và \(Q\) là hậu điều kiện. Ý nghĩa dạng **partial correctness**: nếu bắt đầu ở trạng thái thỏa P và C kết thúc bình thường theo model, Q sẽ đúng.

Muốn **total correctness** còn phải xét termination. Trong hệ phân tán, network failure/retry cũng cần model cụ thể để lập luận tiến triển, không chỉ state cuối.

### 19.5. Một ví dụ bất biến đơn giản

Cho hàm `clamp(x, lower, upper)` với precondition lower <= upper, postcondition:

\[
lower\le clamp(x,lower,upper)\le upper.
\]

Nếu implementation:

~~~python
def clamp(x: int, lower: int, upper: int) -> int:
    if lower > upper:
        raise ValueError("invalid bounds")
    return max(lower, min(x, upper))
~~~

Một proof đơn giản theo quan hệ min/max có thể giải thích postcondition. Unit/property tests với x rất nhỏ/lớn và bounds bằng nhau bổ sung bằng chứng thực thi. Type `int` một mình không chứng minh lower <= upper.

### 19.6. Metamorphic testing

Khi khó biết output đúng của một input lớn, có thể kiểm **mối quan hệ giữa những lần chạy**. Ví dụ clamp là idempotent:

\[
clamp(clamp(x,a,b),a,b)=clamp(x,a,b)
\]

với a <= b. Một test có thể sinh nhiều x,a,b và kiểm property, giúp tìm lỗi mà không phải viết expected output từng trường hợp.

### 19.7. Differential testing

Nếu hai implementation độc lập cho cùng một contract, so kết quả với cùng input có thể giúp phát hiện bất đồng. Nhưng hai bản cùng sai vẫn có thể cho kết quả giống nhau; khác nhau cũng chưa biết bên nào đúng. Cần spec/oracle và phân loại khác biệt do floating point, serialization hay runtime.

### 19.8. Mutation testing kiểm chất lượng assertion

Giả sử test suite chạy qua `return x * 2` nhưng không assert output. Mutation đổi thành `return x + 2` vẫn pass, cho thấy test yếu. Mutation testing có thể phát hiện thiếu oracle, nhưng equivalent mutants và tool rules làm score có giới hạn.

### 19.9. Model checking state machine

Với workflow order `PENDING → CONFIRMED → CANCELLED`, có thể mô hình các transitions hợp lệ và kiểm tính chất “không trở về PENDING sau khi CANCELLED”. Nếu mô hình bỏ qua retry/multiple writers thì property được chứng minh trong mô hình hẹp, chưa chắc triển khai thực với broker/DB giữ được.

### 19.10. Tính kết thúc và độ phức tạp

Một thuật toán có thể trả kết quả đúng khi dừng nhưng chạy quá lâu hoặc không dừng với vài input. Có thể dùng ranking function/loop invariant để lập luận termination, và Big-O để phân tích khả năng đáp ứng. Static analyzer thường chỉ chứng minh được một số patterns, nên còn cần benchmark/load tests và resource limits.

### 19.11. Phạm vi proof phải được ghi

Một proof có thể phụ thuộc số nguyên toán học vô hạn, nhưng code C dùng số nguyên machine cố định có overflow. Một proof giả định map operations nguyên tử có thể sai với nhiều process. Cần nêu **type model, overflow, concurrency, environment** thay vì chuyển câu kết luận ra mọi thực thi.

### 19.12. Dùng formal methods ở mức phù hợp

Không phải mọi chương trình cần theorem prover. Một invariant viết rõ trong design doc, một checked constructor và unit/property tests có thể mang lại lợi ích lớn. Với phần mềm safety-critical, crypto protocol hay consensus, cần kỹ thuật formal sâu hơn theo yêu cầu; luôn kiểm assumptions với implementation.

## 20. Hiệu năng, tài nguyên và quan sát là bằng chứng khác

### 20.1. Correctness và performance khác nhau

Một hàm có thể type-correct, không OOB, trả đúng kết quả nhưng mất hàng giờ cho input lớn. Một service có thể trả đúng khi tải nhỏ nhưng timeout hàng loạt khi số request tăng. Static analyses theo độ phức tạp và tests runtime có vai trò bổ sung.

### 20.2. Big-O là mô hình, không là số đo production

Một thuật toán \(O(n\log n)\) thường tốt hơn \(O(n^2)\) khi n lớn trong mô hình phù hợp, nhưng constants, memory, I/O, cache và kích thước đầu vào thực tế ảnh hưởng thời gian. Không tuyên bố một refactor nhanh hơn chỉ vì Big-O thay mà chưa đo ở workload liên quan.

### 20.3. Profiling

Profiler cho biết thời gian/CPU/memory đang tiêu ở đâu trong một lần chạy hoặc mẫu đo. Nó có thể xác định hotspot mà static analyzer không biết, nhưng kết quả phụ thuộc workload, sampling, compiler optimization và môi trường. Một profile không chứng minh mọi môi trường đều có bottleneck tương tự.

### 20.4. Load tests

Load test kiểm latency/throughput/error rate dưới lượng yêu cầu cụ thể. Cần kiểm dataset, concurrent users, warmup, p95/p99, resource utilization và dependency quotas, không chỉ average latency.

### 20.5. Memory leak và resource exhaustion

Type checking có thể pass khi một cache giữ reference quá lâu. Dynamic allocation tracking, heap profiles, endurance tests và memory metrics có thể cho bằng chứng về tăng bộ nhớ. Không đồng nhất leak với use-after-free hoặc memory corruption.

### 20.6. Queue backlog và downstream capacity

Nếu producer tạo \(\lambda\) jobs/giây và consumer hoàn thành \(\mu\) jobs/giây, trong thời gian \(\lambda > \mu\), backlog có thể tăng xấp xỉ \((\lambda-\mu)\Delta t\), bỏ qua retries/loss/variance. Static type checking không phát hiện thiếu capacity; cần telemetry/backpressure/capacity planning.

### 20.7. Observability và khoảng trống quan sát

Một lỗi không xuất hiện trong log có thể vì chưa xảy ra, log thiếu instrument, sampling bỏ qua hoặc lỗi không được catch. Khi kết luận từ runtime data, cần biết **phần nào thực sự được quan sát**.

### 20.8. Bất định từ môi trường

Hiệu năng phụ thuộc OS scheduler, network RTT, database locks, GC, filesystem và hardware. Cần ghi version/config, số lần đo và distribution; không lấy một benchmark duy nhất làm bằng chứng tuyệt đối.

### 20.9. Dùng các nguồn evidence đúng chỗ

| Claim | Nguồn thiên về lý luận | Nguồn thực nghiệm |
|---|---|---|
| Algorithm có độ phức tạp O(n²) | Phân tích vòng lặp | Benchmark theo n |
| Không tăng RAM vô hạn | Ownership/cache policy review | Heap profile, endurance test |
| API đáp ứng p99 deadline | Capacity model | Load test, production metrics |
| Queue không tồn lâu | Producer/consumer rate model | Oldest message age, lag |
| Không tràn stack do recursion | Bound on recursion depth | Stress/limit tests |
| Không rò tài nguyên file | Scoped ownership reasoning | Descriptor count under load |

### 20.10. Tối ưu sau khi hiểu bottleneck

Đừng xóa validation hoặc cast kiểu tùy ý để đạt benchmark đẹp; có thể đổi một lỗi performance thành bug bảo mật hoặc sai dữ liệu. Khi tối ưu, giữ invariants và regression tests, đo lại trên workload đại diện.

### 20.11. Chất lượng có nhiều chiều

Một báo cáo “typecheck pass, tests pass” không trả lời p99 latency, crash recovery hoặc security authorization. Chất lượng phần mềm cần **lớp bằng chứng theo yêu cầu thực tế**, có ranh giới và ưu tiên rõ.

### 20.12. Quan sát production giúp đặt câu hỏi mới

Log/metrics phát hiện tỷ lệ lỗi mới, backlog, bất thường giá trị hoặc timeout, tạo giả thuyết để kiểm tĩnh và thêm tests. Đây là vòng lặp **học từ vận hành**, không phải bằng chứng runtime thay mọi loại phân tích trước release.

## 21. Case study 2: parser nhị phân, kiểu máy và nhiều phép kiểm

Một dịch vụ nhận một message gồm 2 byte header, tiếp theo là `count` bản ghi có kích thước 4 byte. Dữ liệu đến từ tệp/mạng không đáng tin, nên parser cần xử lý đúng cả chiều dài và giới hạn tài nguyên.

### 21.1. Hợp đồng định dạng giả định

~~~text
Byte 0: version = 1
Byte 1: count trong khoảng 0..16
Tiếp theo: count records, mỗi record 4 byte
Expected length = 2 + count * 4
Không có byte thừa và không chấp nhận version khác.
~~~

Những giới hạn được chọn để **lập luận dễ và có thể test**, không phải yêu cầu protocol thực.

### 21.2. Một implementation Python theo contract

~~~python
def parse_records(data: bytes) -> list[bytes]:
    if len(data) < 2:
        raise ValueError("truncated header")

    version, count = data[0], data[1]
    if version != 1 or count > 16:
        raise ValueError("invalid header")

    expected = 2 + count * 4
    if len(data) != expected:
        raise ValueError("invalid payload length")

    return [
        data[2 + i * 4 : 2 + (i + 1) * 4]
        for i in range(count)
    ]


assert parse_records(bytes([1, 1, 10, 20, 30, 40])) == [
    bytes([10, 20, 30, 40])
]
assert parse_records(bytes([1, 0])) == []
~~~

Trong Python thông thường, slicing bytes có bound behavior và không gây đọc tùy ý vùng nhớ khác; tuy nhiên **việc có trả kết quả nghiệp vụ đúng** còn phụ thuộc format/số học và giới hạn resource.

### 21.3. Static type checker bảo đảm gì?

Các annotations thể hiện input `bytes` và output `list[bytes]` trong typed code, nhưng không tự biết version=1, max count=16 hoặc length equality. Những điều này được kiểm **ở runtime**.

Nếu chuyển parser sang ngôn ngữ low-level và dùng raw pointer, phải thêm đảm bảo về bounds/lifetime/overflow; cùng đặc tả vẫn áp dụng nhưng **khả năng memory-safety của runtime khác**.

### 21.4. Tests biên

~~~python
import unittest


class ParserTests(unittest.TestCase):
    def test_zero_records(self):
        self.assertEqual(parse_records(bytes([1, 0])), [])

    def test_one_record(self):
        self.assertEqual(
            parse_records(bytes([1, 1, 10, 20, 30, 40])),
            [bytes([10, 20, 30, 40])],
        )

    def test_short_header(self):
        with self.assertRaises(ValueError):
            parse_records(bytes([1]))

    def test_short_payload(self):
        with self.assertRaises(ValueError):
            parse_records(bytes([1, 1, 10, 20, 30]))

    def test_extra_byte(self):
        with self.assertRaises(ValueError):
            parse_records(bytes([1, 0, 99]))

    def test_invalid_count(self):
        with self.assertRaises(ValueError):
            parse_records(bytes([1, 17]))
~~~

Các tests có thể đặt cạnh hàm trong môi trường test demo; **không nói đã chạy** khi chưa có test report.

### 21.5. Property có thể kiểm

Với mọi message hợp lệ:

\[
len(parse\_records(data))=count
\]

và mỗi record có đúng 4 byte, nối lại theo thứ tự bằng `data[2:]`. Với message không hợp format, parser phải trả lỗi có kiểm soát, không trả một danh sách thiếu record mà gọi là thành công.

### 21.6. Fuzzing bổ sung

Một fuzzer có thể phát bytes trống, version lạ, count cực đại, payload bị cắt và byte dư. Nếu parser thật viết bằng C, ASan/UBSan giúp phát hiện nhiều OOB/UB trong đường chạy; static checker và linter giúp phát hiện một số lỗi trước chạy. Nhưng fuzz clean không chứng minh mọi input hoặc mọi đường C đều an toàn.

### 21.7. Security boundary

Một packet hợp lệ về length vẫn có thể chứa record có giá trị cấm, checksum sai hoặc user không có quyền gửi. Parser chỉ bảo vệ **structure boundary**; semantic validation/authentication cần thực hiện theo protocol/ứng dụng.

### 21.8. Nếu công cụ báo false positive?

Ví dụ SAST giả định `expected` có thể overflow nhưng count đã được giới hạn <=16 trong đường thực. Review có thể chứng minh `2 + count * 4 <= 66` trong giả định Python integers. Một analyzer khác có thể không thấy constraint; thay vì ignore rộng, viết contract rõ hoặc bổ sung model để giảm nhiễu. Trong C, còn cần xét kiểu `count` và rules overflow/size_t.

### 21.9. Từ demo tới production

Một production parser còn cần max request bytes, memory quota, timeout, version compatibility, error taxonomy, log sanitization và test data từ protocol thật. Type check + sáu tests không là chứng chỉ cho toàn service.

### 21.10. Bài học tổng hợp

Một input từ mạng đi qua **type boundary → length checks → semantic validation → business authorization → persistence**. Tại mỗi lớp, chứng cứ cần đúng phạm vi: static flow/typing, boundary tests, fuzzing, transaction review và telemetry.

## 22. Những ngộ nhận và lỗi lập luận phổ biến

| Ngộ nhận | Vì sao sai | Hướng suy luận tốt hơn |
|---|---|---|
| “Static analysis nghĩa là chạy chương trình không có input” | Nó phân tích code/model; tool tự chạy nhưng không chạy mọi path của target | Nêu đối tượng phân tích và assumptions |
| “Analyzer báo lỗi là chắc chắn lỗi thật” | Xấp xỉ có thể tạo FP | Kiểm path/reachability và contract |
| “Không có warning là an toàn” | Có FN, missing rules và excluded code | Ghi scope và bổ sung tests/review |
| “Sound nghĩa mọi thứ đều đúng” | Sound chỉ với property/model/assumptions | Nêu property cụ thể |
| “False positive nghĩa công cụ vô dụng” | Có thể do thiếu context/model | Triage, refine và suppression hẹp |
| “False negative nghĩa test đã chứng minh sai” | Static và dynamic có phạm vi khác | Tìm đường chưa được phân tích |
| “Precision = số warning ít” | Cần TP/FP ground truth | Đo trên tập đã triage |
| “Recall có thể tính từ toàn code chưa biết lỗi” | FN thật chưa biết để đếm | Dùng benchmark có ground truth và ghi giới hạn |
| “Hai tools cùng báo = hai chứng cứ độc lập” | Có thể dùng cùng engine/rules | Xem nguồn/mô hình |
| “Nhiều tests pass = chắc chắn đúng” | Cùng oracle/fixture sai vẫn pass | Kiểm đặc tả và độc lập |
| “100% line coverage = 100% correctness” | Coverage đo dòng chạy, không kiểm assertions | Kết hợp properties/mutation/review |
| “Type annotations Python tự validate runtime” | Hints thường không enforce | Parse/validate boundary |
| “TypeScript `as T` chuyển data thành T” | Assertion không đổi runtime object | Runtime schema validator |
| “`int` nghĩa số dương” | Kiểu không có refinement >0 | Checked constructor/validation |
| “`list[int]` luôn có phần tử” | Danh sách có thể rỗng | Length check/refinement |
| “Có kiểu Order thì caller có quyền” | Type không chứa auth policy | Authorization tests |
| “Một status union ngăn state bị đảo” | Giá trị hợp lệ khác transition hợp lệ | State machine/version check |
| “Taint = mọi input từ user là nguy hiểm” | Untrusted là nguồn cần kiểm | Validate/encode/parameterize theo sink |
| “HTML escape dùng được cho SQL” | Context và syntax khác nhau | Dùng đúng API cho từng sink |
| “Parameterized query tự ngăn lộ data tenant khác” | Nó bảo vệ query syntax, không auth | Check actor/resource rights |
| “SCA advisory luôn chứng minh exploitability” | Reachability/context có thể khác | Risk triage + patch policy |
| “Một lint pass chứng minh security” | Lint thường không kiểm sâu business/trust | SAST/review/tests đúng lớp |
| “DAST không cần quyền vì chỉ là test” | Có thể tác động service thật | Scope và sandbox |
| “Sanitizer pass đồng nghĩa không còn UAF” | Chỉ những paths và lỗi được instrument | Fuzz/stress/static ownership review |
| “Fuzzer không thấy crash nghĩa parser đúng mọi input” | Corpus/oracle/budget hữu hạn | Properties, proofs và thêm coverage |
| “Unit test DB fake chứng minh transaction DB” | Fake không biểu diễn isolation/crash | Integration/concurrency tests thật |
| “Timeout = thao tác chưa commit” | Response có thể mất sau commit | Idempotency/reconciliation |
| “At-least-once bảo đảm effect đúng một lần” | Broker có thể redeliver | Business dedup/transaction |
| “Có atomic counter là toàn bộ workflow đúng” | Multi-field invariants và DB/network khác | Review scope đồng bộ |
| “Một lần concurrency test pass nghĩa hết race” | Scheduling hữu hạn | Invariants + stress/static/review |
| “Big-O bảo đảm p99 tốt” | Constants/I/O/network ảnh hưởng | Benchmark/observability |
| “Profile ở laptop áp dụng mọi production” | Workload/hardware khác | Đo theo env |
| “Cứ chèn cast là hết type bug” | Cast có thể che assumption sai | Sửa validation/contract |
| “Suppress xong nghĩa bug đã sửa” | Finding vẫn có thể là rủi ro | Scoped reason và owner |
| “Baseline cũ thì không cần rà” | Nợ rủi ro vẫn tồn tại | Ưu tiên theo severity |
| “CI xanh = project không bug” | CI kiểm những jobs được bật | Kiểm scan scope + báo giới hạn |
| “Generated code không cần bất kỳ kiểm tra nào” | Có thể chứa lỗi/rủi ro dependency | Policy rõ nguồn code và cách scan |
| “Một proof trên mô hình chứng minh runtime mọi môi trường” | Assumptions/model có thể lệch | Validate model và integration |
| “Log không có lỗi nghĩa lỗi chưa từng xảy ra” | Sampling/instrumentation có thể thiếu | Observability coverage |
| “Cảnh báo severity cao phải sửa bằng mọi giá, không cần xác minh” | Có thể FP, nhưng trì hoãn cũng có rủi ro | Triage nhanh theo impact/reachability |
| “Sửa test expected cho pass là đã sửa code” | Có thể hợp thức hóa regression | Đối chiếu spec trước |
| “Type coverage và test coverage là một” | Hai khái niệm đo khác nhau | Kết hợp thay vì thay thế |
| “Review thủ công không cần vì có static tools” | Tool có blind spots/domain gaps | Review failure model/assumptions |
| “Security chỉ là SAST trên source” | Còn deps, runtime, auth, config, human processes | Defense in depth |
| “Càng nhiều metrics càng chắc nguyên nhân” | Correlation không tự là causation | Tạo giả thuyết và kiểm phân biệt |
| “Không có bằng chứng lỗi = bằng chứng không có lỗi” | Absence of evidence khác evidence of absence | Nêu mức quan sát và phạm vi |

## 23. Bài luyện tập có lời giải định hướng

Các bài tập dùng tình huống tĩnh/động và bằng chứng. Trước khi đọc hướng giải, hãy tự xác định **claim, phạm vi, giả định, đường đi lỗi, phương pháp kiểm và giới hạn kết luận**. Không cần chạy công cụ trên hệ không được cấp quyền.

### Bài 1 — Static hay dynamic?

Một công cụ quét AST và báo một nhánh không bao giờ gán giá trị cho biến trước khi return. Một test runner gọi hàm với score=10 và nhận exception.

**Yêu cầu:** Phân loại hai nguồn bằng chứng.

**Hướng giải:** Quét AST/flow là **static analysis**, suy đường có thể chưa gán. Test runner là **dynamic execution**, quan sát exception trên input cụ thể. Cùng hỗ trợ một giả thuyết nhưng không chứng minh mọi đường code đã được kiểm.

### Bài 2 — Warning không đồng nghĩa bug chắc chắn

Tool báo possible null dereference, nhưng developer nói repository luôn trả object.

**Yêu cầu:** Cần kiểm gì trước khi đóng finding?

**Hướng giải:** Đọc contract thật và các implementation của repository, kiểm đường missing ID, cache/DB failure, caller và annotation. Nếu return type/logic thật bảo đảm non-null trong mọi path được gọi, ghi evidence và chỉnh model/typing. Một câu khẳng định miệng không đủ để suppress.

### Bài 3 — Không có finding

Một dự án chạy type checker và không có warning. Nhiều API endpoints nhận JSON từ bên ngoài.

**Yêu cầu:** Có thể kết luận input runtime luôn đúng schema không?

**Hướng giải:** Không. Type annotations/checker thường không validate raw JSON từ network. Cần runtime schema validation ở boundary, tests malformed inputs và kiểm typed coverage/Any/excluded paths.

### Bài 4 — CFG và definite assignment

~~~python
def label(x: int) -> str:
    if x > 0:
        result = "positive"
    return result
~~~

**Yêu cầu:** Chỉ ra path lỗi và cách sửa theo contract.

**Hướng giải:** Khi x <= 0, `result` chưa được gán trước return. Nếu contract cho phép mọi int, thêm nhánh return cho nonpositive hoặc raise được định nghĩa; không chỉ chạy test x=3.

### Bài 5 — Join point

Nhánh A chứng minh x>=1, nhánh B chứng minh x>=0; hai nhánh hội tụ.

**Yêu cầu:** Một interval analysis đơn giản có thể giữ fact chung nào?

**Hướng giải:** Có thể kết luận x>=0 tại join (nếu không có biến đổi khác), nhưng không thể kết luận x>=1 trên mọi path. Mất thông tin khi merge làm một số tool cảnh báo rộng hơn.

### Bài 6 — Over-approximation

Chương trình thật chỉ cho x∈{1,3,5}, analyzer lưu interval [1,5] và báo lỗi với x=4.

**Yêu cầu:** Đây có thể là loại cảnh báo nào?

**Hướng giải:** Có thể là **false positive** do over-approximation chứa trạng thái không thực. Phải kiểm path và assumptions; không phải mọi warning từ interval đều giả. Over-approximation đổi precision để bao phủ hành vi theo mô hình.

### Bài 7 — Soundness

Một tool sound về nullability trên một tập con ngôn ngữ đã chỉ định.

**Yêu cầu:** Có chứng minh hệ thống không có SQL injection và race không?

**Hướng giải:** Không. Soundness chỉ theo **property, mô hình và assumptions**; SQL injection, authorization, concurrency và native code ngoài phạm vi cần phân tích/kiểm khác.

### Bài 8 — Precision và recall

Trên benchmark có ground truth, tool báo 12 lỗi thật, 3 báo giả và bỏ sót 8 lỗi thật.

**Yêu cầu:** Tính precision và recall.

**Hướng giải:** TP=12, FP=3, FN=8; precision=12/(12+3)=80%; recall=12/(12+8)=60%. Không suy hai tỷ lệ này là năng lực tuyệt đối của tool trên mọi codebase/production.

### Bài 9 — False positive tốn chi phí

Một rule báo hàng trăm cảnh báo không reachable do framework validator mà analyzer không nhận diện.

**Yêu cầu:** Cách xử lý tốt hơn tắt rule toàn dự án?

**Hướng giải:** Xác minh validator thật, xem có đường bypass, thêm source/sanitizer model hoặc annotation, dùng suppression hẹp kèm evidence/owner. Giữ rule cho nơi thật thiếu guard.

### Bài 10 — False negative có thể xuất hiện ở đâu?

SAST không phân tích các hàm gọi qua reflection/FFI, nhưng build được báo “0 findings”.

**Yêu cầu:** Viết kết luận trung thực.

**Hướng giải:** “Không phát hiện finding thuộc ruleset X trong phần mã được scan theo cấu hình Y; reflection/FFI không được phân tích đầy đủ.” Bổ sung tests/review ở boundary bị bỏ sót, không nói toàn sản phẩm không có lỗi.

### Bài 11 — Type hint Python

~~~python
def double(value: int) -> int:
    return value * 2
~~~

**Yêu cầu:** Vì sao `double("a")` có thể chạy mà một type checker vẫn phản đối?

**Hướng giải:** Annotations không tự kiểm runtime; Python cho phép nhân chuỗi với int. Type checker nhìn thấy typed call truyền str trái contract int và có thể cảnh báo. Muốn runtime từ chối, thêm validation hoặc cấu trúc API phù hợp.

### Bài 12 — Optional narrowing

Một hàm trả `Task | None`, caller dùng `task.title` ngay.

**Yêu cầu:** Viết điều kiện cần bổ sung và loại kiểm chứng.

**Hướng giải:** `if task is None: raise LookupError(...)` hoặc nhánh trả result rõ theo spec, rồi mới đọc title. Type checker có thể narrow, unit test với fake repo trả None xác nhận error behavior; integration test kiểm DB thật theo yêu cầu.

### Bài 13 — Type assertion TypeScript

~~~typescript
const data = JSON.parse(text) as { quantity: number };
~~~

**Yêu cầu:** Có bảo đảm quantity là số dương không?

**Hướng giải:** Không. Type assertion không validate runtime. Dùng `unknown` và kiểm object, `typeof quantity === "number"`, integer/range và schema của toàn request, sau đó kiểm quyền/DB riêng.

### Bài 14 — Any và unknown

Một API wrapper trả `any` và caller đọc `response.user.address.postcode` không kiểm.

**Yêu cầu:** Cải tiến hợp đồng.

**Hướng giải:** Dùng `unknown` tại trust boundary, validate runtime schema hoặc converter rồi trả type chính xác; test khi field thiếu, null hoặc kiểu sai. Thay bằng type alias nhưng vẫn cast raw không giải quyết vấn đề.

### Bài 15 — Type-correct nhưng logic sai

~~~python
def total(price: int, quantity: int) -> int:
    return price - quantity
~~~

**Yêu cầu:** Vì sao checker không báo và bằng chứng nào phù hợp?

**Hướng giải:** Phép trừ hợp lệ trên ints; cần spec “total=price*quantity”, unit tests/property tests với nhiều cases, review currency/rounding. Type checker chỉ bảo vệ một lớp quan hệ kiểu.

### Bài 16 — Taint và SQL

Một HTTP query parameter được đưa vào câu SQL bằng cách nối chuỗi trực tiếp.

**Yêu cầu:** Static tool có thể báo gì? Cách sửa gốc ra sao?

**Hướng giải:** SAST có thể báo source→SQL sink khi input được gắn trực tiếp vào cú pháp query. Sử dụng **parameterized queries**, validate miền và kiểm authorization. Unit/integration tests phải xác nhận query behavior; không coi HTML escaping là cách bảo vệ SQL.

### Bài 17 — SQL syntax khác authorization

Developer đã parameterize mọi câu truy vấn, nhưng API cho phép client truyền `owner_id` bất kỳ để đọc task.

**Yêu cầu:** Hệ có thể sai ở đâu?

**Hướng giải:** Query syntax có thể an toàn nhưng **kiểm quyền** còn sai: caller có thể đọc resource không thuộc mình nếu backend không xác nhận actor/owner. Cần auth policy, authorization checks ở service và integration tests với hai users/tenants.

### Bài 18 — SAST và SCA

Một tool báo code dùng hàm nguy hiểm theo luồng input; tool khác báo một dependency version nằm trong advisory.

**Yêu cầu:** Phân biệt hai báo cáo và cách triage.

**Hướng giải:** Báo code/source-to-sink là SAST; dependency advisory là SCA. Cần xác minh source reachability/context và phụ thuộc/version/exposure, rồi áp policy vá. Không kết luận cả hai đồng nghĩa đã có đường exploit trong app.

### Bài 19 — Static và dynamic security tests

Một team có SAST pass nhưng integration tests cho API lại thấy user A đọc được order của user B.

**Yêu cầu:** Nên tin nguồn nào?

**Hướng giải:** Hành vi runtime được quan sát là evidence mạnh cho **vi phạm quyền trong ca test**, cần điều tra ngay. SAST pass không phủ định vì rule có thể thiếu business authorization model; sửa policy/code và bổ sung regression test.

### Bài 20 — Test coverage

Suite có 100% line coverage nhưng không assert kết quả hàm tính tiền.

**Yêu cầu:** Coverage chứng minh gì?

**Hướng giải:** Chứng minh những dòng được đo đã chạy theo công cụ; không chứng minh kết quả đúng. Cần assertions bám spec, boundary/property tests và có thể mutation testing để kiểm test có bắt thay đổi sai.

### Bài 21 — Mutation testing

Một mutation đổi phép nhân thành phép cộng trong hàm tổng tiền nhưng tests vẫn pass.

**Yêu cầu:** Tín hiệu điều gì?

**Hướng giải:** Assertions/cases có thể không đủ phân biệt hành vi. Thêm test với p,q sao cho p*q khác p+q, ví dụ p=10,q=3. Không suy mọi mutation sống sót đều là bug thật vì có equivalent mutants.

### Bài 22 — Độc lập nguồn bằng chứng

Hai static tools cùng dùng một rule engine và đều báo một finding. Ba tests đều dùng một mock repository luôn trả object.

**Yêu cầu:** Có thể cộng thành năm bằng chứng độc lập không?

**Hướng giải:** Không. Hai tools có cùng assumption/source; ba tests có chung mock. Cần xem contract thật, integration behavior và missing case, không đếm số lần một giả định được lặp lại.

### Bài 23 — Timeout chưa rõ trạng thái

Client gọi payment API, timeout sau 3 giây; log service ghi “connection reset”.

**Yêu cầu:** Có chắc payment chưa xử lý không? Cần chứng cứ nào?

**Hướng giải:** Không. Provider có thể đã commit rồi response mất. Cần stable idempotency key, status query/reconciliation, provider contract và log/DB theo business operation; timeout riêng không cho kết luận commit state.

### Bài 24 — Lost update DB

Hai worker cùng đọc stock=5 rồi mỗi worker giữ 4; cuối cùng stock=1.

**Yêu cầu:** Vì sao static type checking pass không giúp? Đề xuất kiểm chứng.

**Hướng giải:** Sai là **transaction/concurrency invariant**, không phải kiểu. Dùng atomic conditional DB update, unique reservation key/transaction, rồi concurrency tests/fault injection và assert số reservation/tồn kho thật.

### Bài 25 — Event cũ ghi đè state

Order hiện version 3/CANCELLED, consumer nhận event version 2/CONFIRMED.

**Yêu cầu:** Union type `Status` có bảo vệ không?

**Hướng giải:** Không, cả hai là giá trị status hợp lệ. Cần **version/state-machine checks**, out-of-order replay tests và quy tắc xử lý gap. Type checker bảo vệ tập giá trị, không bảo vệ thứ tự cập nhật.

### Bài 26 — Fuzzing và sanitizer

Một parser được fuzz 1.000 input, không crash; static analyzer vẫn cảnh báo OOB ở nhánh hiếm.

**Yêu cầu:** Cần làm gì thay vì tự dismiss warning?

**Hướng giải:** Kiểm đường branch/constraints, tạo corpus/input để thử reachability, review bounds, chạy sanitizer trên build phù hợp và kiểm tool assumptions. Không crash với 1.000 input là dữ liệu hạn chế, không bác được mọi đường lỗi.

### Bài 27 — Proof theo giả định

Một chứng minh binary search đúng khi mảng được sắp tăng, nhưng caller đưa mảng chưa sort.

**Yêu cầu:** Có phải proof vô dụng không?

**Hướng giải:** Proof vẫn đúng **theo precondition** nhưng không áp dụng cho runtime call vi phạm giả định. Cần validate hoặc bảo đảm sortedness ở boundary/caller; test và design type có thể bảo vệ việc sử dụng.

### Bài 28 — CI xanh giả

CI chạy lệnh type checker nhưng cấu hình exclude toàn bộ thư mục API mới. Dashboard hiển thị pass.

**Yêu cầu:** Viết lại kết luận và cách cải tiến.

**Hướng giải:** Chỉ có bằng chứng những file thực được quét đạt theo config. Cần kiểm include/exclude, artifacts, exit status và ruleset; bổ sung API vào scope và regression checks. Không gọi toàn bộ repo đã typechecked.

### Bài 29 — Kết hợp hiệu năng và đúng đắn

Một thuật toán đúng và type-safe mất 30 giây cho mỗi request khi n lớn, khiến queue tăng liên tục.

**Yêu cầu:** Cần nguồn bằng chứng nào và cách kết luận?

**Hướng giải:** Phân tích độ phức tạp, profiling, load tests, p95/p99, queue lag và resource use; kiểm inputs/workload đại diện. Static type safety không chứng minh latency SLO. Tối ưu phải giữ correctness tests và constraints.

### Bài 30 — Bài tổng hợp nhiều nguồn bằng chứng

Một dịch vụ đọc đơn hàng có các dấu hiệu: type checker pass; SAST báo possible null; unit tests 100% line coverage; integration test thỉnh thoảng thấy not-found request gây 500; production có timeout và một vài đơn bị xử lý hai lần khi retry.

**Yêu cầu:** Lập kế hoạch điều tra/sửa có ít nhất mười bước, phân biệt điều đã biết và còn nghi vấn.

**Hướng giải:** (1) Viết claims riêng: null handling, HTTP error contract, retry idempotency, transaction; (2) kiểm SAST path và repo return type; (3) tái hiện missing ID với fake/integration; (4) sửa guard theo not-found spec; (5) thêm regression tests thiếu ID; (6) xác nhận boundary JSON validation và authorization; (7) kiểm idempotency key/business unique constraint khi retry; (8) kiểm DB transaction/inbox/outbox nếu có message; (9) giả lập timeout sau commit và redelivery; (10) kiểm test assertions chứ không chỉ line coverage; (11) chạy lại type/SAST/unit/integration theo môi trường được phép; (12) đối soát số đơn/business effects; (13) theo dõi logs/metrics sau triển khai; (14) báo cáo rõ commit, config và những rủi ro chưa được xác minh. **Không kết luận “type checker pass nên null impossible” hay “integration test flaky nên bỏ qua”**; mỗi hiện tượng cần giả thuyết và bằng chứng đúng mức.

## 24. Tổng kết và checklist kết hợp nhiều nguồn bằng chứng

### 24.1. Sơ đồ tổng hợp

~~~text
                    CLAIM CẦN XÁC MINH
                    (Phần mềm phải đúng gì?)
                              |
                              v
                    ĐẶC TẢ / INVARIANT
                 (Đầu vào, trạng thái, quyền)
                              |
           +------------------+------------------+
           |                  |                  |
           v                  v                  v
      TYPE CHECKING      STATIC ANALYSIS      CODE REVIEW
     type/nullability    CFG/dataflow/SAST     domain/failure
           |                  |                  |
           +------------------+------------------+
                              |
                  FINDINGS / GIẢ THUYẾT
                              |
          +-------------------+-------------------+
          |                   |                   |
          v                   v                   v
      UNIT/PROPERTY     INTEGRATION/FAULT     RUNTIME EVIDENCE
         TESTS             /CONCURRENCY       logs/traces/metrics
          |                   |                   |
          +-------------------+-------------------+
                              |
                              v
                ĐỐI CHIẾU ASSUMPTIONS
                    VÀ PHẠM VI CHECK
                              |
                              v
                TRIAGE → FIX → REGRESSION
                              |
                              v
                    KẾT LUẬN CÓ GIỚI HẠN
                     VÀ HẠNG MỤC CÒN MỞ
~~~

Sơ đồ thể hiện một **quy trình tư duy**, không phải thứ tự công cụ bắt buộc. Có trường hợp bug được phát hiện đầu tiên từ log rồi mới quay lại static analysis; có trường hợp proof reasoning tạo ra test oracle; có trường hợp type checker giúp phát hiện lỗi ngay trước khi viết test.

### 24.2. Checklist trước khi tin một cảnh báo tĩnh

- [ ] Đã đọc rule ID và hiểu property nào công cụ kiểm?
- [ ] Đã xác nhận file/module và version code được phân tích?
- [ ] Có biết analyzer dùng mô hình/assumption nào cho thư viện bên ngoài?
- [ ] Có trace/đường source→sink hoặc điều kiện gây warning?
- [ ] Đã xét reachable path, feature flags và input domain?
- [ ] Đã đối chiếu warning với hợp đồng API/nghiệp vụ thật?
- [ ] Có test/reproduction tối thiểu phù hợp path nếu cần?
- [ ] Nếu warning không áp dụng, có evidence/suppression hẹp thay vì tắt toàn rule?
- [ ] Nếu warning là bug, fix có sửa root cause thay vì chỉ dập thông báo?
- [ ] Kết luận có phân biệt confirmed, false positive, inconclusive hay accepted risk?

### 24.3. Checklist kiểm tra kiểu

- [ ] Public interfaces có signature/return contracts đủ rõ?
- [ ] Nullable/missing results được biểu diễn đúng và xử lý mọi nhánh?
- [ ] Data từ JSON/file/network có được validate ở runtime boundary?
- [ ] Có giảm `Any`/unsafe cast không cần thiết ở vùng code quan trọng?
- [ ] Type aliases/ID/unit objects có ngăn nhầm lẫn thực sự?
- [ ] Có xét boolean so với integer, zero/negative, empty collection và missing field?
- [ ] Có phân biệt type compatibility với business semantics?
- [ ] Có xác nhận phiên bản checker/strictness và phạm vi files được typecheck?
- [ ] Các runtime inputs từ FFI/native/external service có được bảo vệ bằng checks phù hợp?
- [ ] Test những invariants **không thể biểu diễn chỉ bằng kiểu** như quyền, transaction và ordering?

### 24.4. Checklist evidence động và kiểm thử

- [ ] Có test oracle từ đặc tả, không chỉ copy output hiện tại?
- [ ] Test có assert hậu điều kiện và trạng thái dữ liệu, không chỉ gọi hàm?
- [ ] Đã test input rỗng, biên, không hợp lệ và lỗi dependency?
- [ ] Test coverage có được hiểu là coverage đường chạy, không là độ đúng?
- [ ] Có property/metamorphic tests khi input domain lớn?
- [ ] Có integration/contract tests cho DB/network/provider thật theo môi trường được phép?
- [ ] Có kiểm concurrency, retry, out-of-order và crash window nếu nghiệp vụ cần?
- [ ] Fuzzing/sanitizer builds đã có corpus, time budget và môi trường thích hợp nếu áp dụng?
- [ ] Có xác nhận test jobs thật đã chạy, không bị skip/flaky/ignore exit code?
- [ ] Các giả định do fake/mock tạo ra được ghi rõ?

### 24.5. Checklist đánh giá chất lượng công cụ

- [ ] Có ground truth nào được xác minh để đánh giá TP/FP/FN/TN không?
- [ ] Precision/recall được tính trên tập nào, có bias/missing samples không?
- [ ] Tool coverage có đủ ngôn ngữ, runtime, external libraries và generated code?
- [ ] Có timeout, giới hạn độ sâu, path pruning hay unsupported constructs không?
- [ ] Có suppressions/baseline che lỗi mới không?
- [ ] Các rule security có source/sink models phù hợp framework không?
- [ ] Typechecker có kiểm module quan trọng hay bị excluded?
- [ ] Nhiều findings có dùng chung engine/rules và không độc lập không?
- [ ] Severity/confidence được điều chỉnh theo impact và reachability thật?
- [ ] Chi phí CI/review của tool có phù hợp rủi ro đã xác định?

### 24.6. Checklist hợp nhất bằng chứng

- [ ] Claim đã được viết thành điều **có thể bác bỏ hoặc kiểm chứng**?
- [ ] Có mô tả preconditions/invariants/failure model không?
- [ ] Phân loại rõ observation, interpretation và hypothesis?
- [ ] Có bảng claim → evidence → limitation cho thay đổi quan trọng?
- [ ] Đã xét hai nguồn “đồng ý” có thật sự độc lập không?
- [ ] Nếu static/dynamic results mâu thuẫn, đã thiết kế kiểm tra phân biệt nguyên nhân?
- [ ] Có tránh suy “không có lỗi được phát hiện” thành “không tồn tại lỗi”?
- [ ] Có ghi commit, environment, tool version/config và test conditions khi báo pass?
- [ ] Có owner cho những hạng mục chưa xác minh hoặc accepted risk?
- [ ] Kết luận phản ánh chính xác mức độ bằng chứng thay vì tuyệt đối hóa?

### 24.7. Checklist xử lý lỗi production

- [ ] Có biết điều gì thật sự xảy ra (log/trace/record) và điều gì chỉ đang suy đoán?
- [ ] Có thể tái hiện an toàn trên môi trường không chứa dữ liệu nhạy cảm?
- [ ] Đã phân biệt failure symptom với root cause?
- [ ] Có kiểm runtime contract/DB state/network retry thay vì chỉ nhìn type checking?
- [ ] Có kiểm permission/tenant boundary nếu dữ liệu người dùng liên quan?
- [ ] Fix có regression tests gắn ca lỗi thật?
- [ ] Nếu thay đổi schema/API, docs và consumers đã được xét tương thích?
- [ ] Sau triển khai có metric/alert cho khả năng lỗi tái xuất hiện?
- [ ] Có cách rollback/compensation hoặc reconciliation khi trạng thái đã commit sai?
- [ ] Báo cáo có ghi những điều còn chưa thể chứng minh?

### 24.8. Mẫu tóm tắt kết quả đánh giá một PR

~~~text
Feature/claim:
  Ví dụ: request thiếu task_id trả validation error, không crash.

Scope:
  Module(s), commit, runtime/tool versions, test environment.

Static evidence:
  Type checking: kết quả thật (nếu chạy).
  Lint/SAST: rules và findings thật (nếu chạy).

Dynamic evidence:
  Unit tests: cases + expected result + observed result.
  Integration tests: environment, dependencies, result.
  Fault/concurrency tests: nếu thuộc failure model.

Design evidence:
  API contract, invariants và authorization/transaction policy.

Limitations:
  Các đường chưa được test, dependencies được mock, rủi ro còn mở.

Decision:
  Merge / fix required / accepted risk with owner / needs evidence.
~~~

**Lưu ý:** Đây là **mẫu báo cáo**, không phải một bản build/test đã được thực thi. Điền chính xác kết quả quan sát thay vì dùng từ “PASS” mặc định.

### 24.9. Mười hai điểm cần nhớ

1. **Một kết luận về phần mềm chỉ có ý nghĩa khi nêu tính chất cần đúng**: kiểu, nghiệp vụ, bảo mật, hiệu năng hoặc độ bền là các properties khác nhau.
2. **Phân tích tĩnh suy luận mà không chạy mọi đầu vào của chương trình mục tiêu**, còn kiểm thử động quan sát hành vi trong những môi trường/ca cụ thể.
3. **CFG, dataflow và abstract interpretation** giúp tool khảo sát nhiều đường, nhưng xấp xỉ và assumptions có thể tạo false positives và false negatives.
4. **Soundness, completeness, precision và recall phải gắn với property, mô hình và ground truth**; không dùng như nhãn bảo đảm chung chung.
5. **Type checking giảm nhiều lỗi ghép nối và nullability**, nhưng không tự validate JSON/runtime input, không biết business formula hoặc phân quyền.
6. **Type assertions/Any có thể che thiếu thông tin**, nên boundary validation và kiểu mô tả domain quan trọng phải được thiết kế chủ động.
7. **SAST, SCA, DAST, lint, fuzzing và sanitizers giải quyết các câu hỏi khác nhau**; không thay thế nhau chỉ vì cùng tạo warnings.
8. **Một finding là giả thuyết có đường đi/điều kiện**, cần triage theo contract, reachability, dataflow, reproduction và hậu quả.
9. **Tests pass, line coverage cao và log không có lỗi đều có phạm vi**, không chứng minh mọi input/môi trường/trạng thái đều an toàn.
10. **Nhiều nguồn bằng chứng chỉ mạnh khi assumptions được kiểm và các nguồn có sức bổ trợ thực sự**; hai tool cùng engine không tự nhân đôi sự chắc chắn.
11. **Concurrency, DB transactions, retry và distributed effects** có thể sai dù mọi type đúng, nên cần constraints, fault models và integration/concurrency evidence.
12. **Quy trình tốt kết thúc bằng fix root cause, regression tests và một kết luận có giới hạn**, không kết thúc bằng việc dashboard đã hết cảnh báo.

**Kết luận:** Phân tích tĩnh và kiểm tra kiểu là hai công cụ có giá trị lớn để phát hiện sớm những trạng thái bất hợp lệ và đường đi đáng nghi mà kiểm thử đơn lẻ có thể chưa chạm tới. Nhưng chúng dựa trên mô hình, assumptions và phạm vi cụ thể; việc không thấy cảnh báo không đồng nghĩa chương trình đã đúng trong mọi tình huống. Một kỹ sư gỡ lỗi có trách nhiệm sẽ **bắt đầu từ đặc tả, tìm hiểu warning, kiểm đường đi, tạo phép thử đúng giả thuyết, đối chiếu dữ liệu runtime và bổ sung bằng chứng ở cấp tích hợp hoặc phân tán khi cần**. Khi mỗi kết luận đều chỉ rõ điều đã được kiểm, điều còn chưa biết và cách tiếp tục kiểm chứng, việc kết hợp nhiều nguồn bằng chứng trở thành nền tảng cho phần mềm đáng tin cậy — chứ không chỉ là một danh sách công cụ đã bật.
