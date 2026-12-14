# Giới hạn khi chưa biết đầy đủ các lỗi thực tế trong dự án

Khi chọn công cụ phân tích tĩnh Java, một câu hỏi thường xuất hiện: **công cụ nào tìm được nhiều lỗi nhất và bỏ sót ít lỗi nhất?** Câu hỏi nghe hợp lý, nhưng trong một dự án đang phát triển, nhóm thường **không biết đầy đủ tất cả lỗi thực tế đang tồn tại**. Ta nhìn thấy những lỗi đã được báo, tái hiện, sửa hoặc ghi nhận thành sự cố; còn lỗi chưa bị kích hoạt, chưa được phát hiện hoặc chưa được báo cáo thì không có nhãn để đối chiếu.

Vì vậy, không thể chỉ chạy hai analyzer, đếm cảnh báo rồi tuyên bố công cụ có nhiều cảnh báo hơn là tốt hơn. Cũng không thể lấy số bug production đã biết làm mẫu số đầy đủ để tính khả năng phát hiện mọi lỗi. **Đánh giá công cụ khi ground truth chưa đầy đủ là bài toán quản lý độ không chắc chắn**, cần kết hợp tập kiểm thử có nhãn, lỗi lịch sử, lỗi được cài có chủ đích, rà soát thủ công và quan sát trong dự án thật.

Bài học **“Giới hạn khi chưa biết đầy đủ các lỗi thực tế trong dự án”** thuộc chương **Đánh giá và chọn công cụ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Module giúp hiểu nguyên lý phân tích tĩnh mã nguồn và bytecode, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời học đọc cảnh báo, nhận diện false positive và đưa công cụ Java vào IDE, build, CI.

Thông điệp cốt lõi: **một bộ dữ liệu chưa đầy đủ chỉ cho phép kết luận trong phạm vi bộ dữ liệu ấy**. Ta có thể đo độ chính xác trên những finding đã được review, khả năng phát hiện trên các lỗi đã biết và mức bao phủ của lần quét; nhưng phải nói rõ phần nào chưa biết. Một công cụ không báo lỗi ở mã chưa được xác minh không có nghĩa mã đó chắc chắn không có lỗi.

Sau bài học, bạn có thể:

- Giải thích vì sao danh sách bug đã biết không phải toàn bộ ground truth của dự án.
- Phân biệt finding, bug thực, false positive, false negative, unknown và lỗi chưa được quan sát.
- Hiểu giới hạn của precision/recall khi nhãn không đầy đủ hoặc bị thiên lệch.
- Xây dựng tập đánh giá gồm lỗi lịch sử, ví dụ có chủ đích, ca an toàn đối chứng và mẫu mã được review.
- So sánh công cụ trong cùng điều kiện về source set, bytecode, classpath, rule, entrypoint và cấu hình.
- Đánh giá false negative bằng rà soát có chọn mẫu và kiểm tra theo rủi ro.
- Đưa kết quả thử nghiệm vào quyết định chọn công cụ, rollout, quality gate và kế hoạch cải tiến.

## 1. Vì sao không thể biết hết lỗi thực tế?

Một dự án Java có thể tồn tại hàng nghìn class, nhiều module, framework callback, cấu hình theo môi trường, thư viện ngoài và nhiều đường chạy. Một lỗi có thể chỉ xuất hiện khi đồng thời thỏa mãn những điều kiện rất hiếm:

- Một request có giá trị biên hoặc tổ hợp trường đặc biệt.
- Một tác vụ chạy nền được kích hoạt sau khi dữ liệu thay đổi.
- Một nhánh exception chỉ xuất hiện khi dependency gặp lỗi.
- Hai thread xen kẽ theo một lịch thực thi khó lặp lại.
- Một cấu hình production khác với cấu hình test.
- Một plugin, reflection hoặc callback gọi tới method mà call graph hiện tại chưa mô hình hóa.
- Một phiên bản thư viện thay đổi hợp đồng nullness hoặc ownership.

Nếu chưa có test, log, sự cố hoặc review chỉ ra vấn đề, nhóm có thể **không biết lỗi tồn tại**. Một số lỗi thậm chí chưa từng xuất hiện trong workload đã quan sát, nhưng vẫn có thể xuất hiện với input hoặc môi trường khác.

### Ba tập hợp không giống nhau

| Tập hợp | Ý nghĩa | Ta biết đến từ đâu? |
| --- | --- | --- |
| **Lỗi đã được ghi nhận** | Bug có ticket, incident, test tái hiện hoặc xác nhận kỹ thuật | Issue tracker, postmortem, regression tests |
| **Lỗi thực tế đang tồn tại** | Mọi vi phạm thực sự trong phiên bản/phạm vi đang xét, kể cả chưa biết | Không thể liệt kê đầy đủ trong phần lớn dự án |
| **Lỗi mà công cụ có thể phát hiện** | Lỗi phù hợp với rule, model, input và giới hạn phân tích của engine | Rule set, source/bytecode scope, call graph, summaries |

Hai tập đầu không đồng nhất. Tập thứ ba cũng không đồng nhất với tập thứ hai: công cụ có thể không có rule cho một lỗi, không thấy đường đi, thiếu model framework hoặc dừng trước khi phân tích hết.

### Một ví dụ đơn giản

Ứng dụng có một lỗi kiểm tra quyền truy cập ở endpoint quản trị. Lỗi chưa bị khai thác và chưa có incident. Analyzer không có rule về hợp đồng phân quyền riêng của ứng dụng nên không báo. Sau đó một review thủ công tìm ra lỗi.

Trước lần review, ta không có nhãn xác nhận cho finding ấy. Nếu đánh giá analyzer chỉ bằng danh sách ticket hiện có, lỗi có thể không xuất hiện trong mẫu số. Kết quả đo khi ấy **không phản ánh đầy đủ khả năng bỏ sót**.

## 2. Ground truth là gì trong đánh giá phân tích tĩnh?

**Ground truth** là nhãn tham chiếu dùng để đánh giá một kết quả: ví dụ một đoạn mã có thực sự vi phạm thuộc tính đang xét hay không. Trong dự án thực tế, ground truth thường là **ground truth tạm thời và có phạm vi**, không phải chân lý hoàn chỉnh cho toàn bộ repository.

Một nhãn tốt cần nói rõ:

- **Thuộc tính:** NPE, SQL injection, resource leak, vi phạm convention hay một lỗi khác?
- **Phạm vi:** method, class, module, artifact, commit hoặc deployment nào?
- **Điều kiện:** input, caller, cấu hình, quyền, môi trường hoặc đường chạy nào?
- **Bằng chứng:** test, trace, hợp đồng, lập luận Java semantics, review độc lập hoặc incident?
- **Độ tin cậy:** đã xác minh, có khả năng, chưa đủ dữ liệu hay đã bác bỏ?
- **Thời điểm:** phiên bản code, dependency, analyzer và policy nào?

Không nên gắn nhãn một finding chỉ bằng cảm giác “có vẻ an toàn”. Nếu chưa đủ bằng chứng, giữ trạng thái `UNKNOWN` hoặc `NEEDS_REVIEW`.

### Các mức nhãn nên phân biệt

| Nhãn | Cách hiểu | Có thể dùng làm positive/negative label không? |
| --- | --- | --- |
| **Confirmed true positive** | Claim của rule đúng trong phạm vi và điều kiện đã xác minh | Có, cho đúng claim đó |
| **Confirmed false positive** | Claim của rule sai trong phạm vi đã xác minh | Có, cho đúng claim đó |
| **Potential/likely issue** | Có dấu hiệu rủi ro nhưng thiếu chứng cứ quyết định | Không nên ép thành nhãn chắc chắn |
| **Unknown** | Chưa đủ dữ liệu để kết luận | Không |
| **Not applicable** | Rule không áp dụng theo hợp đồng/phạm vi được xác định | Có thể là negative đối với claim cụ thể nếu lý do được xác minh |
| **Resolved** | Finding từng đúng nhưng code đã sửa | Không dùng như negative của phiên bản cũ; cần giữ lịch sử |

Một lỗi đã sửa vẫn là bằng chứng rằng phiên bản cũ có bug. Không đổi nhãn của nó thành “không có lỗi” chỉ vì phiên bản mới đã sạch.

## 3. Ma trận TP, FP, FN, TN và vùng chưa biết

Khi nhãn tham chiếu đầy đủ, ta có thể phân loại kết quả:

| | Thực sự có vi phạm | Thực sự không vi phạm |
| --- | --- | --- |
| **Analyzer báo** | True positive (TP) | False positive (FP) |
| **Analyzer không báo** | False negative (FN) | True negative (TN) |

Trong dự án chưa biết hết lỗi, còn một vùng quan trọng: **những đoạn chưa được xác minh**. Ta không biết chúng là bug hay không bug, dù analyzer có báo hay không.

Ví dụ:

| Kết quả analyzer | Review hiện tại | Kết luận |
| --- | --- | --- |
| Có finding | Xác nhận có lỗi | TP đã xác minh |
| Có finding | Chứng minh claim sai | FP đã xác minh |
| Có finding | Chưa xem được đường gọi | Unknown finding |
| Không có finding | Review tìm thấy lỗi | FN đã phát hiện qua audit |
| Không có finding | Review có phạm vi và bằng chứng đủ | TN trong phạm vi review |
| Không có finding | Chưa review | Unknown negative |

**Không được tự động gán TN cho mọi đoạn mã không có cảnh báo.** Đây là một trong những lỗi đo lường phổ biến nhất.

### Vì sao vùng unknown làm thay đổi cách báo cáo?

Giả sử analyzer báo 100 finding. Nhóm review 60 finding: xác nhận 30 TP và 30 FP; còn 40 chưa review. Ta có thể nói **precision trên 60 finding đã review là 50%**. Không thể nói precision toàn bộ 100 finding là 50% nếu chưa biết 40 finding còn lại.

Tương tự, nếu analyzer không báo ở 10.000 method, điều đó không chứng minh có 10.000 TN. Nếu chỉ review 100 method và tìm thấy 2 lỗi bị bỏ sót, ta đã có bằng chứng về FN trong mẫu review; nhưng không thể ngoại suy chắc chắn cho mọi method nếu cách lấy mẫu và độ không chắc chắn chưa được mô tả.

## 4. Precision và recall có ích, nhưng chỉ trong phạm vi nhãn

Hai công thức quen thuộc:

\[
Precision = \frac{TP}{TP + FP}
\]

\[
Recall = \frac{TP}{TP + FN}
\]

- **Precision** trả lời: trong những finding đã được xác minh/đánh giá, bao nhiêu phần là đúng theo claim của rule?
- **Recall** trả lời: trong tập lỗi thực sự được biết và xác minh, analyzer phát hiện được bao nhiêu?

Cần đọc thêm điều kiện: các công thức chỉ có ý nghĩa khi nhãn và cách chọn mẫu được xác định. Với ground truth chưa đầy đủ, đây là **precision/recall trên tập đánh giá**, không phải tỷ lệ chính xác tuyệt đối của toàn bộ dự án.

### Ví dụ có nhãn hữu hạn

Một benchmark nội bộ gồm 40 trường hợp lỗi đã xác minh. Analyzer A tìm được 30 trường hợp, bỏ sót 10; trong 50 finding được review, có 30 TP và 20 FP.

\[
Recall_{benchmark} = \frac{30}{30 + 10} = 75\%
\]

\[
Precision_{reviewed} = \frac{30}{30 + 20} = 60\%
\]

Kết luận hợp lệ:

- Trên **40 trường hợp lỗi đã xác minh** của benchmark, analyzer phát hiện 30.
- Trong **50 finding được review**, 30 là TP.
- Kết quả chưa nói analyzer phát hiện 75% mọi lỗi thực tế trong dự án.
- Kết quả cũng chưa cho biết precision của 40 finding chưa được review, nếu có.

### Vì sao không thể lấy ticket làm mẫu số toàn bộ?

Ticket thường được tạo khi lỗi:
- Được người dùng kích hoạt hoặc quan sát.
- Có ảnh hưởng đủ lớn để báo cáo.
- Có người đủ thời gian điều tra.
- Không bị nhầm với cấu hình, dữ liệu hoặc vận hành.
- Không được sửa âm thầm trước khi tạo issue.

Những lỗi nhỏ, hiếm hoặc chưa gây tác động thường ít được ghi nhận. Vì vậy tập ticket **có thiên lệch quan sát**.

## 5. Những thiên lệch khiến tập lỗi đã biết không đại diện

| Thiên lệch | Điều xảy ra | Hệ quả khi đánh giá |
| --- | --- | --- |
| **Reporting bias** | Chỉ sự cố được báo cáo mới có nhãn | Lỗi âm thầm không xuất hiện trong tập |
| **Severity bias** | Lỗi nghiêm trọng được điều tra kỹ hơn lỗi nhỏ | Tập đánh giá thiên về một số loại bug |
| **Exposure bias** | Chỉ đường chạy/input đã được sử dụng mới có cơ hội lộ lỗi | Nhánh hiếm và môi trường khác bị bỏ qua |
| **Verification bias** | Chỉ finding do tool báo mới được review | Không có mẫu đối chứng từ vùng không báo |
| **Survivorship bias** | Chỉ xem code còn tồn tại sau nhiều vòng sửa | Lỗi đã bị loại bỏ có thể không được tái hiện |
| **Label leakage** | Người đánh giá biết tool nào báo hoặc biết kỳ vọng | Nhãn có thể bị ảnh hưởng bởi kết quả analyzer |
| **Temporal bias** | Lỗi cũ dùng phiên bản framework/dependency khác | Không đại diện cho code hiện tại |
| **Selection bias** | Chọn các ví dụ dễ tái hiện hoặc dễ hiểu | Đánh giá quá lạc quan với ca khó |
| **Remediation bias** | Finding được sửa trước khi lưu bằng chứng gốc | Không còn đủ ngữ cảnh để xác định TP/FP |

### Verification bias đặc biệt nguy hiểm

Nếu nhóm chỉ xem các finding mà analyzer báo, họ có thể ước lượng precision, nhưng gần như không biết false negative. Để tìm FN, cần xem **một phần vùng không có cảnh báo** bằng review độc lập, test có mục tiêu hoặc các nguồn bằng chứng khác.

Đó là lý do một chương trình đánh giá tốt phải có cả:
- Review finding được báo.
- Review mẫu code không được báo.
- Tập ca lỗi đã biết.
- Tập ca an toàn đối chứng.
- Theo dõi sự cố và lỗi mới sau khi triển khai.

## 6. Đếm warning không đo được chất lượng công cụ

Hai công cụ có thể tạo số lượng cảnh báo rất khác:

| Công cụ | Tổng finding | TP đã review | FP đã review | Chưa review |
| --- | ---: | ---: | ---: | ---: |
| Analyzer A | 120 | 36 | 24 | 60 |
| Analyzer B | 45 | 30 | 5 | 10 |

Không thể kết luận A tốt hơn chỉ vì báo 120, hoặc B tốt hơn chỉ vì ít cảnh báo. Cần biết:
- Hai công cụ có chạy trên **cùng source set và commit** không?
- Có cùng rule category và mức độ không?
- Bao nhiêu finding được review và cách chọn mẫu?
- Finding có trùng lặp hay cùng đại diện một nguyên nhân?
- Bỏ sót trên tập lỗi có nhãn ra sao?
- Thời gian chạy, chi phí review và mức ảnh hưởng của từng lỗi?
- Tool có quét hết module/entrypoint không?

Một analyzer có thể tạo nhiều warning style dễ phát hiện nhưng không phát hiện vấn đề bảo mật trọng yếu. Một analyzer khác có thể báo ít nhưng tìm được đường source–sink phức tạp. **Số lượng finding chỉ là số lượng output, không phải điểm chất lượng tổng hợp.**

## 7. Phạm vi phân tích là điều kiện trước khi so sánh

Trước khi so hai công cụ, chuẩn hóa hoặc ghi rõ các yếu tố:

| Yếu tố | Câu hỏi cần xác minh |
| --- | --- |
| **Commit** | Cả hai chạy trên cùng revision không? |
| **Module** | Có quét đủ các module cần thiết không? |
| **Source set** | Main, test, integration test và generated source nào được đưa vào? |
| **Bytecode** | Có đúng class files vừa build không? |
| **JDK/source level** | Phiên bản Java và language level có tương thích không? |
| **Classpath** | Có đủ dependency và type information không? |
| **Framework model** | Spring, Jakarta, JDBC, serialization và callback có được nhận diện không? |
| **Entrypoints** | HTTP handler, scheduler, message listener, CLI và public API nào được khai báo? |
| **Rules** | Rule nào bật/tắt, severity mapping nào đang dùng? |
| **Exclusions** | Generated code, vendor code và test fixture nào bị loại? |
| **Budget** | Timeout, memory, path depth hoặc interprocedural mode có khác nhau không? |
| **Kết quả** | Task completed, partial, skipped hay failed? |

Nếu A phân tích toàn bộ bytecode với call graph, còn B chỉ lint source ở một module, so sánh số warning không có ý nghĩa. Khác biệt có thể đến từ **scope**, không phải chất lượng phát hiện.

### Phân biệt coverage với correctness

- **Coverage**: phần mã, module, entrypoint hoặc rule mà lần chạy thực sự xử lý.
- **Correctness**: finding có đúng claim hay không, và lỗi thật có bị bỏ sót không.
- **Completeness**: phân tích có hoàn thành trên phạm vi dự kiến không.

Một lần quét có thể có coverage rộng nhưng rule không phù hợp; hoặc rule tốt nhưng chỉ chạy trên một phần module. Báo cáo cần giữ ba chiều này riêng.

## 8. Công cụ chỉ nhìn thấy mô hình mà nó được cung cấp

Analyzer không quan sát chương trình theo cách con người đọc toàn bộ hệ thống và hiểu mọi ngữ cảnh nghiệp vụ. Nó xử lý biểu diễn và mô hình được xây dựng từ:
- Source AST hoặc bytecode.
- Kiểu và symbol.
- Control-flow graph.
- Call graph và points-to/alias information.
- Data-flow facts.
- API/framework summaries.
- Annotation và contract.
- Entry points và cấu hình môi trường.
- Rule và approximation của engine.

Nếu thông tin bị thiếu hoặc sai, kết quả có thể bị ảnh hưởng.

### Những tình huống thường khó mô hình hóa

1. **Reflection:** method được gọi qua tên hoặc metadata động.
2. **Dependency injection:** framework tạo object và callback theo cấu hình runtime.
3. **Proxy/AOP:** đường gọi đi qua proxy, interceptor hoặc generated class.
4. **Serialization:** dữ liệu đi vào object qua cơ chế mà rule không nhận diện.
5. **Native method:** hành vi nằm ngoài bytecode Java mà engine phân tích.
6. **Dynamic class loading/plugin:** call graph phụ thuộc thành phần được nạp lúc chạy.
7. **Concurrency:** thứ tự interleaving, visibility và synchronization.
8. **Environment-specific behavior:** profile, property, quyền hoặc cấu hình khác giữa test và production.
9. **Custom sanitizer/validator:** ứng dụng có API riêng nhưng analyzer chưa có model.
10. **Generated code:** annotation processor hoặc generator tạo thêm đường dữ liệu.

Một analyzer có thể xử lý một số trường hợp trên bằng plugin, summary hoặc cấu hình riêng. Không nên giả định mọi tool đều có cùng khả năng.

## 9. Abstraction, soundness và completeness không miễn phí

Phân tích tĩnh thường dùng **abstraction** để thay không gian trạng thái thực tế rất lớn bằng một mô hình có thể tính toán. Ví dụ, thay mọi giá trị chuỗi cụ thể bằng nhãn “trusted/untrusted”, hoặc biểu diễn trạng thái null bằng một tập nhỏ như `NULL`, `NON_NULL`, `MAYBE_NULL`.

Cách xấp xỉ này giúp phân tích chạy được, nhưng có thể tạo ra hai dạng sai lệch:

- **Over-approximation:** mô hình giữ lại đường có thể không xảy ra trong chương trình thực tế, dẫn tới cảnh báo sai.
- **Under-approximation:** mô hình bỏ qua đường thực sự có thể xảy ra, dẫn tới bỏ sót lỗi.

### Soundness và completeness là thuộc tính theo giả định

Trong lý thuyết, một phân tích được gọi là sound đối với một thuộc tính và mô hình nếu nó không bỏ sót các hành vi vi phạm thuộc tính trong phạm vi giả định. Completeness thường liên quan việc không tạo ra kết luận dư thừa hoặc phát hiện đầy đủ các trường hợp phù hợp, tùy định nghĩa.

Trong sản phẩm thực tế, các bảo đảm này phụ thuộc:
- Ngữ nghĩa được mô hình hóa.
- Source/bytecode có được cung cấp đầy đủ không.
- Thư viện/framework có summary chính xác không.
- Entry points và cấu hình có đúng không.
- Rule có giới hạn ở loại lỗi nào.
- Engine có timeout hoặc giới hạn tài nguyên không.

Do đó, không nên lấy câu marketing như “sound analysis” để kết luận toàn bộ ứng dụng không thể có lỗi. Hãy hỏi **sound cho thuộc tính nào, trên mô hình nào, với giả định nào và phần nào bị loại trừ**.

### Ví dụ nullness

```java
static int length(String value) {
    return value.length();
}
```

Nếu contract cho phép `null`, dereference là nguy cơ thực. Nếu một caller luôn truyền non-null theo hợp đồng được cưỡng chế và analyzer không thấy caller khác, finding có thể không đúng trong phạm vi đó. Nhưng nếu method là public API được dùng bởi module ngoài, giả định “caller luôn guard” có thể không còn hợp lệ.

Không thể đánh giá tool chỉ bằng việc nó báo hay không báo một dòng; cần xác định **contract và scope**.

## 10. Tập đánh giá cần nhiều nguồn bằng chứng

Không có một dataset đơn lẻ nào đại diện cho mọi lỗi dự án. Nên xây tập đánh giá từ nhiều nguồn:

| Nguồn | Giá trị | Giới hạn |
| --- | --- | --- |
| **Bug lịch sử đã xác minh** | Có ngữ cảnh thật của codebase | Thiên lệch về lỗi đã xảy ra và được ghi nhận |
| **Regression tests** | Có thể tái chạy sau khi fix | Test chỉ kiểm tra input/đường đã thiết kế |
| **Lỗi được cài có chủ đích** | Biết chính xác vị trí và loại lỗi | Có thể dễ hơn lỗi thực tế, dễ bị overfit |
| **Mutation testing/seeded defects** | Tạo biến thể có kiểm soát để thử rule | Mutant không phải lúc nào cũng đại diện bug thực |
| **Ca an toàn đối chứng** | Kiểm tra tool có báo sai không | Chỉ có giá trị với contract và phạm vi đã rõ |
| **Security test corpus** | Có các pattern/source–sink đã biết | Có thể không giống framework và kiến trúc nội bộ |
| **Review thủ công mẫu không báo** | Có cơ hội tìm FN trong vùng analyzer im lặng | Tốn chuyên gia và cũng có thể bỏ sót |
| **Incident/postmortem mới** | Phản ánh vấn đề sau triển khai | Dữ liệu thường thưa và không cân bằng |
| **Code review độc lập** | Thêm góc nhìn không phụ thuộc analyzer | Nhận định cần được ghi bằng chứng, không chỉ ý kiến |

### Mỗi trường hợp nên có metadata

Một test case đánh giá nên ghi:
- ID duy nhất.
- Rule/property đang kiểm tra.
- Mã nguồn hoặc commit fixture.
- Nhãn tham chiếu và mức tin cậy.
- Bằng chứng và người review.
- Điều kiện để lỗi xảy ra.
- Expected analyzer behavior.
- Phiên bản JDK, framework, dependency.
- Tool/rule version đã thử.
- Ngày review và trạng thái còn hiệu lực.

Không nên chỉ lưu một thư mục `bugs/` mà không ghi vì sao mỗi file được coi là bug.

## 11. Lỗi lịch sử: thực tế nhưng có thiên lệch

Bug lịch sử rất có giá trị vì nó phản ánh code, framework và cách dùng thật của dự án. Ví dụ:
- NPE do một field không được validate.
- SQL injection do nối input vào query.
- Resource leak khi một exception xảy ra trước `close()`.
- `equals()` được override nhưng quên `hashCode()`.
- Kiểm tra quyền ở controller nhưng thiếu ở một entrypoint khác.

Tuy nhiên, lỗi lịch sử có thể bị thiên lệch:
- Chỉ có lỗi từng gây tác động quan sát được.
- Một số bug được sửa trước khi analyzer được đánh giá.
- Source đã refactor nên không còn cùng cấu trúc.
- Ticket mô tả triệu chứng nhưng không chỉ rõ dòng nguyên nhân.
- Phiên bản analyzer hiện tại dùng rule/model khác với thời điểm bug xuất hiện.

### Cách dùng lỗi lịch sử đúng

1. Giữ snapshot hoặc commit trước khi fix.
2. Ghi finding/đường dữ liệu mà bug liên quan.
3. Xác nhận bug bằng test, trace hoặc lập luận.
4. Chạy analyzer trên đúng snapshot, dependency và cấu hình tương thích.
5. Ghi tool có phát hiện không và có cần review thủ công không.
6. Giữ test hồi quy sau khi fix để tránh lỗi quay lại.

Nếu không thể dựng lại môi trường cũ, đánh dấu case là **không tái hiện được**, không ép nhãn.

## 12. Lỗi được cài có chủ đích: hữu ích nhưng dễ bị overfit

Nhóm có thể tạo một fixture chứa lỗi đã biết:

```java
final class QueryBuilder {
    String query(String name) {
        return "SELECT id FROM users WHERE name = '" + name + "'";
    }
}
```

Nếu rule taint hoặc rule injection phát hiện nối chuỗi vào SQL trong một sink được mô hình hóa, ta có một **positive control**. Nhưng một tool phát hiện fixture đơn giản chưa chắc phát hiện được luồng qua nhiều method, wrapper, builder hoặc custom repository.

Ví dụ có đường dữ liệu qua helper:

```java
final class SearchService {
    private final QueryExecutor executor;

    SearchService(QueryExecutor executor) {
        this.executor = executor;
    }

    void search(String userInput) {
        String sql = SqlText.forName(userInput);
        executor.run(sql);
    }
}

final class SqlText {
    static String forName(String value) {
        return "SELECT id FROM users WHERE name = '" + value + "'";
    }
}
```

Đây là fixture minh họa cho đường source–propagation–sink nhiều method. Analyzer cần nhận diện entrypoint, helper và sink; nếu không, có thể bỏ sót.

### Tránh chỉ kiểm tra pattern dễ

Nếu tất cả seeded defects đều là một dòng rõ ràng, tool có thể đạt điểm cao nhưng vẫn yếu ở:
- Alias và biến trung gian.
- Method wrapper.
- Exception path.
- Cross-module calls.
- Framework callback.
- Data structure và collection.
- Contract của thư viện.
- Điều kiện cấu hình.

Tập kiểm thử nên có **nhiều độ khó và nhiều dạng biểu diễn**, không chỉ các ví dụ giống hệt rule documentation.

## 13. Ca an toàn đối chứng giúp phát hiện false positive

Một tập đánh giá chỉ có lỗi không đủ để đo mức nhiễu. Cần các ví dụ an toàn có lý do rõ.

Ví dụ một query dùng placeholder:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet rows = statement.executeQuery()) {
        // Process rows.
    }
}
```

Đối với rule SQL injection kiểm tra input ảnh hưởng tới cú pháp SQL, tham số hóa giá trị là một ca âm hợp lý. Tuy nhiên, nếu ứng dụng nối chuỗi vào **tên bảng hoặc cột** do người dùng điều khiển, `PreparedStatement` không tự tham số hóa identifier đó. Ca an toàn phải phản ánh đúng claim và ngữ cảnh, không phải một khẩu hiệu “PreparedStatement luôn an toàn”.

Một ca nullness an toàn:

```java
static int lengthOrFail(String value) {
    Objects.requireNonNull(value, "value");
    return value.length();
}
```

Nếu analyzer báo NPE tại `length()`, hãy xác định rule claim là “receiver null tại dereference” hay “method có thể ném NPE”. `requireNonNull` vẫn ném khi input null, nên không được gán nhãn false positive cho mọi cảnh báo về NPE trong method mà không xét vị trí và hợp đồng.

### Ca âm cần có bằng chứng như ca dương

Với mỗi negative control, ghi:
- Điều kiện an toàn.
- Contract liên quan.
- Lý do đường lỗi không xảy ra tại sink.
- Phiên bản code và dependency.
- Rule claim cụ thể.
- Reviewer đã xác nhận.

Nếu một ví dụ chỉ “không thấy lỗi khi chạy test”, chưa đủ để khẳng định không có đường lỗi.

## 14. Đánh giá false negative khi analyzer không báo

False negative khó đo hơn false positive vì không có finding để mở review. Cần chủ động tìm bằng chứng từ vùng analyzer im lặng.

Một số phương pháp:

1. **Review mẫu ngẫu nhiên:** lấy một số method/file không có finding và nhờ người có chuyên môn review theo thuộc tính đã chọn.
2. **Review phân tầng theo rủi ro:** chọn thêm code xử lý authentication, authorization, SQL, file path, deserialization, concurrency và dữ liệu nhạy cảm.
3. **Seeded positive controls:** xác nhận analyzer vẫn phát hiện lỗi đã cài trong các vị trí đại diện.
4. **Historical bug replay:** chạy trên snapshot có bug đã xác minh.
5. **Regression sau incident:** biến lỗi mới phát hiện thành case đánh giá để kiểm tra lại tool.
6. **So sánh nhiều nguồn:** đối chiếu SAST với test, code review, pentest và incident, nhưng không mặc định nguồn nào đầy đủ.
7. **Kiểm tra coverage:** xác minh source roots, entrypoints, classpath, module và bytecode được quét.
8. **Review model gaps:** tìm API/framework nội bộ mà analyzer chưa hiểu.

### Lấy mẫu ngẫu nhiên và lấy mẫu theo rủi ro

- **Mẫu ngẫu nhiên** giúp tránh chỉ kiểm tra khu vực nhóm đã nghi ngờ.
- **Mẫu theo rủi ro** tăng cơ hội tìm lỗi ở vùng có hậu quả cao.
- **Mẫu theo module/framework** giúp phát hiện module nào bị thiếu model hoặc cấu hình.

Hai cách bổ trợ nhau. Nếu chỉ lấy mẫu theo rủi ro, ta có thể không biết vùng còn lại có lỗi bất ngờ. Nếu chỉ lấy ngẫu nhiên, lỗi hiếm trong code nhạy cảm có thể không được chọn.

### Ghi rõ mẫu số và giới hạn

Ví dụ:

```text
Scope: 240 methods without analyzer findings
Sampling: 40 methods reviewed
Selection: 20 random + 20 risk-stratified
Review result: 2 confirmed issues, 3 needs-more-evidence, 35 no issue found
Conclusion: missed issues were found in the reviewed sample
Limit: this sample does not establish project-wide recall
```

Đây là kết quả có giá trị. Nó nói nhóm đã tìm thấy hai lỗi bị bỏ sót trong mẫu được review; không suy ra tỷ lệ FN chính xác cho toàn bộ repository nếu thiết kế lấy mẫu, nhãn và khoảng bất định chưa hỗ trợ kết luận đó.

## 15. So sánh nhiều analyzer: kết hợp nhưng không cộng máy móc

Hai analyzer có thể bổ trợ:
- Một tool tập trung source style/AST.
- Một tool phân tích bytecode và bug pattern.
- Một tool theo dõi taint từ source đến sink.
- Một compiler plugin dùng type/symbol information.
- Một tool kiểm tra dependency và cấu hình.

Kết hợp có thể tăng khả năng phát hiện, nhưng cũng có thể:
- Tạo nhiều finding trùng cùng nguyên nhân.
- Đưa ra các claim khác nhau tại cùng dòng.
- Làm tăng thời gian triage.
- Tạo xung đột severity và confidence.
- Tạo cảm giác an toàn giả nếu tất cả tool cùng thiếu một model/framework.

### Sự đồng thuận giữa các tool không phải bằng chứng độc lập tuyệt đối

Nếu hai analyzer cùng dựa trên một rule database hoặc cùng dùng một summary sai, chúng có thể cùng bỏ sót. Ngược lại, hai tool báo cùng một vị trí nhưng một tool nói style và tool kia nói data-flow không có nghĩa hai finding là một lỗi.

Cần ghi:
- Rule ID và claim của từng tool.
- Vị trí/symbol và fingerprint.
- Bằng chứng/trace.
- Cách deduplicate.
- Tool nào có khả năng phát hiện độc lập.
- Kết quả review cuối.

### Ma trận so sánh minh họa

| Thuộc tính | Tool A | Tool B | Cách đánh giá |
| --- | --- | --- | --- |
| Source style | Mạnh | Hạn chế | Chọn theo convention và IDE workflow |
| Bytecode bug patterns | Có | Có | So trên cùng classpath/artifact |
| Taint analysis | Có model mặc định | Có custom model | Test source–sink nội bộ |
| Framework callback | Model một phần | Cần cấu hình | Thử với entrypoint thực tế |
| IDE latency | Thấp | Cao hơn | Đo trên project thực |
| CI runtime | 3 phút | 14 phút | Đo cùng runner và cache policy |
| Finding triage | Nhiều warning lặp | Ít hơn, trace dài | Review mẫu và effort thực tế |

Bảng chỉ minh họa cách so sánh; không phải đánh giá sản phẩm có thật.

## 16. Kiểm soát chất lượng của chính quá trình gán nhãn

Người review cũng có thể nhầm. Một false positive được gán sai thành true positive làm precision thấp giả tạo; một bug bị gọi là false positive làm tool trông tốt hơn nhưng tăng rủi ro.

Quy trình gán nhãn nên có:

- **Hướng dẫn review:** định nghĩa TP, FP, unknown và scope.
- **Bằng chứng bắt buộc:** trace, contract, test hoặc lập luận.
- **Review độc lập:** ít nhất hai người cho các finding rủi ro cao hoặc tranh chấp.
- **Adjudication:** người có chuyên môn quyết định khi hai reviewer bất đồng.
- **Lưu lịch sử:** giữ nhãn cũ, nhãn mới, lý do thay đổi và người thay đổi.
- **Không ép nhãn:** nếu thiếu dữ liệu, giữ unknown.
- **Tách tool identity:** khi có thể, reviewer đánh giá claim trước khi xem tên analyzer để giảm thiên lệch kỳ vọng.

### Đừng nhầm “không tái hiện” với “false positive”

Một finding về race condition có thể rất khó tái hiện. Việc chạy test 1.000 lần mà không thấy lỗi không chứng minh race không tồn tại. Cần xem synchronization, happens-before, shared state và hợp đồng concurrency.

Tương tự, một taint path không có payload exploit trong test chưa chứng minh input không thể ảnh hưởng sink. **Không tái hiện được là một giới hạn bằng chứng**, không tự động là kết luận FP.

## 17. Thiết kế benchmark có holdout

Nếu nhóm liên tục chỉnh rule, model và threshold dựa trên cùng một tập fixture, tool có thể ngày càng tốt trên fixture nhưng không cải thiện trên code mới. Đây là dạng overfitting trong đánh giá.

Có thể chia tập:

| Phần | Mục đích | Quy tắc sử dụng |
| --- | --- | --- |
| **Development set** | Thử rule, model và cấu hình | Được xem kết quả để cải tiến |
| **Validation set** | Chọn cấu hình và threshold | Dùng để so phương án trước khi khóa |
| **Holdout set** | Đánh giá sau cùng trên ca chưa dùng để tuning | Không dùng lặp đi lặp lại để chỉnh từng rule |
| **Production observations** | Finding, incident và review sau triển khai | Bổ sung định kỳ, giữ phiên bản và nhãn |

Tách tập theo **nguồn gốc/commit hoặc nhóm pattern**, không chỉ chia ngẫu nhiên từng file nếu các file gần giống nhau. Nếu một bug có nhiều bản sao trong cùng module xuất hiện ở cả development và holdout, kết quả có thể quá lạc quan.

### Khi nào cần benchmark mới?

- Nâng major version analyzer hoặc compiler.
- Thay ruleset, model, sanitizer hoặc framework summary.
- Thay JDK/source level.
- Thêm module, framework hoặc loại entrypoint mới.
- Sau một incident mà analyzer đã bỏ sót.
- Khi tỷ lệ FP/unknown hoặc thời gian triage thay đổi đáng kể.

Không nhất thiết xây lại mọi fixture cho mỗi patch nhỏ, nhưng phải có bộ regression tối thiểu cho các thuộc tính quan trọng.

## 18. Đo chi phí thực tế, không chỉ đo độ chính xác

Một tool có precision tốt nhưng:
- Chạy quá lâu khiến developer bỏ qua.
- Tạo trace khó hiểu, cần chuyên gia mới triage được.
- Cần cấu hình framework phức tạp.
- Không hỗ trợ JDK hoặc build tool của dự án.
- Không chạy được trong môi trường CI hiện tại.
- Không lưu được report theo định dạng tổ chức cần.

thì có thể không đem lại giá trị vận hành như kỳ vọng.

Nên đo thêm:

| Chỉ số | Cách đo |
| --- | --- |
| **Runtime** | Thời gian trên cùng runner, cache và scope |
| **Memory/CPU** | Tài nguyên tiêu thụ ở peak và trung bình |
| **Triage effort** | Thời gian từ finding đến disposition |
| **Actionability** | Tỷ lệ finding có vị trí/trace/lý do đủ để hành động |
| **Integration cost** | Công sức cấu hình IDE, build, CI và upgrade |
| **Stability** | Tỷ lệ crash, timeout, flaky scan hoặc report lỗi |
| **Coverage** | Module/source set/entrypoint thực sự được quét |
| **Maintenance** | Công sức duy trì rule, model, waiver và version |
| **Developer adoption** | Tỷ lệ chạy, thời gian phản hồi và mức độ tin tưởng |

Không nên gộp tất cả thành một điểm tổng nếu trọng số chưa được thống nhất. Với dự án xử lý dữ liệu nhạy cảm, coverage security và khả năng kiểm tra trace có thể quan trọng hơn vài phút runtime.

## 19. Một quy trình đánh giá công cụ có thể lặp lại

```mermaid
flowchart TD
    A["Xác định rủi ro và thuộc tính cần tìm"] --> B["Chốt scope, JDK, build và rule"]
    B --> C["Tạo tập lỗi đã xác minh và ca an toàn"]
    C --> D["Chạy tool trên cùng commit/config"]
    D --> E["Review finding và mẫu không được báo"]
    E --> F["Tách TP, FP, FN đã tìm thấy và unknown"]
    F --> G["Đo coverage, effort, runtime và stability"]
    G --> H{"Bằng chứng đủ để chọn?"}
    H -->|Chưa| I["Mở rộng mẫu, bổ sung model hoặc review"]
    I --> C
    H -->|Đủ trong phạm vi| J["Pilot/shadow mode và ghi quyết định"]
    J --> K["Rollout theo rủi ro; tiếp tục theo dõi"]
```

### Bước 1 — Xác định câu hỏi trước khi chạy tool

Không bắt đầu bằng “công cụ nào tốt nhất?”. Hãy xác định:
- Thuộc tính nào quan trọng: nullness, resource, injection, authorization, concurrency hay convention?
- Hệ thống nào chịu tác động?
- Entry points và sink nào có liên quan?
- Code mới hay toàn repository?
- Cần feedback IDE, gate build hay scan sâu trước release?

### Bước 2 — Cố định điều kiện

Ghi commit, JDK, dependency, build tool, rule version, config hash, source set, classpath và analyzer mode. Nếu điều kiện khác nhau, ghi rõ để tránh so sánh không công bằng.

### Bước 3 — Tạo tập đánh giá đa nguồn

Kết hợp bug lịch sử, regression test, seeded defect, negative control và sample review. Gắn nhãn với bằng chứng và confidence.

### Bước 4 — Chạy và lưu đầy đủ kết quả

Lưu raw reports, logs, exit codes, thời gian, module coverage và task state. Không coi timeout hoặc task skip là scan sạch.

### Bước 5 — Review cả finding và vùng im lặng

Review finding để ước lượng precision trên mẫu có nhãn; review code không có finding để tìm FN. Không chỉ xem warning list.

### Bước 6 — Ra quyết định theo rủi ro

Chọn tool/rule set đáp ứng các thuộc tính ưu tiên, trong điều kiện tích hợp và chi phí có thể duy trì. Ghi giới hạn chưa được kiểm chứng.

### Bước 7 — Pilot và cập nhật

Chạy shadow mode hoặc gate mềm trong thời gian đủ để đo noise, coverage và effort. Sau đó bật gate theo rủi ro; bổ sung case mới từ incident/review.

## 20. Shadow mode: quan sát trước khi chặn

Trong **shadow mode**, analyzer chạy trên commit/PR nhưng kết quả chưa trực tiếp chặn merge. Nhóm dùng giai đoạn này để:
- Xác nhận scope và build integration.
- Đo finding thật/sai/chưa rõ.
- Tìm rule gây nhiễu.
- Phát hiện module hoặc entrypoint bị bỏ sót.
- Ước lượng thời gian triage.
- Xây waiver có lý do và owner.
- Đào tạo developer đọc trace.

Shadow mode không có nghĩa bỏ qua finding bảo mật khẩn cấp. Nếu tool báo một rủi ro có bằng chứng mạnh, nhóm vẫn cần quy trình xử lý theo chính sách bảo mật hiện hành. Điểm khác là **quality gate tự động chưa được dùng làm tiêu chí merge duy nhất** trong giai đoạn hiệu chỉnh.

### Khi nào kết thúc shadow mode?

Không nên chỉ dựa vào một mốc “đã chạy 2 tuần”. Cần điều kiện:
- Scope scan ổn định và được xác minh.
- Các rule ưu tiên có positive/negative control.
- Tỷ lệ finding đã triage đủ để hiểu noise.
- Các unknown quan trọng đã được điều tra hoặc được quản lý.
- Thời gian và độ ổn định đáp ứng build/CI.
- Owner và quy trình waiver đã rõ.
- Các giới hạn còn lại được chấp nhận bởi người có thẩm quyền.

## 21. Đánh giá theo loại lỗi thay vì một con số chung

Một công cụ có thể mạnh ở nullness nhưng yếu ở taint; tốt ở source pattern nhưng thiếu call graph; phát hiện resource leak nhưng không hiểu ownership API nội bộ.

Nên có scorecard theo thuộc tính:

| Thuộc tính | Bộ bằng chứng cần có | Kết quả cần báo |
| --- | --- | --- |
| **Nullness** | Guard, annotation, field, interprocedural caller, negative control | TP/FP/FN đã biết, unknown và scope |
| **SQL/command injection** | Source, propagation, sink, sanitizer/parameterization | Tỷ lệ phát hiện trên fixture, trace quality, custom model gaps |
| **Resource lifecycle** | Open/close, ownership transfer, exception path, caller contract | Phát hiện leak và hiểu transfer/cleanup |
| **Authorization** | Entrypoint, identity, permission check, policy contract | Phần rule nào được hỗ trợ, model nội bộ nào còn thiếu |
| **Concurrency** | Shared state, lock, visibility, lifecycle | Các pattern hỗ trợ và giới hạn interleaving |
| **Bug patterns** | API misuse, equals/hashCode, collection, exception | Rule coverage và mức actionable |
| **Style/maintainability** | Convention, threshold, generated code | Noise, consistency và adoption |

Một điểm trung bình có thể che việc tool bỏ sót hoàn toàn một nhóm rủi ro quan trọng. Nếu thuộc tính có impact rất khác nhau, báo riêng từng nhóm.

## 22. Ví dụ đánh giá theo SQL injection trong ứng dụng Java

Giả sử dự án có controller, service và repository. Tập đánh giá cần hơn một đoạn nối chuỗi.

### Ca dương: input tới SQL sink

```java
String keyword = request.getParameter("q");
String sql = "SELECT id FROM docs WHERE title = '" + keyword + "'";
statement.executeQuery(sql);
```

Expected behavior: analyzer có model source HTTP, nhận diện propagation qua biến và báo sink có dữ liệu không tin cậy ảnh hưởng cú pháp SQL.

### Ca âm: tham số hóa giá trị

```java
String keyword = request.getParameter("q");
String sql = "SELECT id FROM docs WHERE title = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, keyword);
statement.executeQuery();
```

Expected behavior: không báo SQL injection do giá trị `keyword` đi vào placeholder theo semantics JDBC được model. Vẫn phải xem identifier, query fragment và các sink khác nếu ứng dụng nối chuỗi ở nơi khác.

### Ca khó: custom wrapper

```java
String keyword = request.getParameter("q");
String sql = SqlFactory.forTitle(keyword);
queryGateway.execute(sql);
```

Nếu `SqlFactory` và `queryGateway` là API nội bộ, analyzer cần model hoặc khả năng liên thủ tục để theo dõi. Một finding không xuất hiện có thể do:
- Rule không hỗ trợ wrapper.
- Source/sink không được khai báo.
- Call graph thiếu module.
- Method nằm trong generated code bị loại.
- Engine timeout hoặc không resolve classpath.

Kết quả đánh giá cần ghi nguyên nhân, không chỉ kết luận “tool không tốt”.

## 23. Ví dụ đánh giá resource leak và ownership

Một analyzer báo stream chưa đóng ở callee:

```java
static InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Nếu contract chuyển ownership cho caller, đây có thể là ca an toàn tại callee. Nhưng cần một ca đối chứng:

```java
static String readFirstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

Ở ca thứ hai, method giữ ownership và không đóng reader, nên có cơ sở báo resource leak.

Một benchmark resource tốt cần có:
- Resource được đóng trên mọi exit path.
- Resource được chuyển ownership qua return.
- Resource được đóng trong `finally`.
- Try-with-resources.
- Exception xảy ra giữa open và close.
- Wrapper hoặc factory nội bộ.
- Caller quên đóng resource được chuyển giao.

Nếu chỉ có ca leak đơn giản, tool có thể trông tốt nhưng không đánh giá được ownership model.

## 24. Không dùng test runtime làm ground truth duy nhất

Test động và phân tích tĩnh bổ trợ nhau, nhưng có giới hạn khác nhau:

| Phương pháp | Có thể xác nhận | Không tự chứng minh |
| --- | --- | --- |
| Unit test | Hành vi của code với input cụ thể | Không có lỗi với mọi input |
| Integration test | Tương tác giữa các thành phần được dựng | Mọi cấu hình production đều đúng |
| Fuzz/property test | Tìm lỗi trên nhiều input và thuộc tính | Không vét cạn toàn bộ không gian input |
| Penetration test | Khai thác được một số đường trong môi trường thử | Không có lỗ hổng chưa tìm được |
| Static analysis | Claim của rule trên mô hình source/bytecode | Không có lỗi ngoài rule/scope/model |
| Code review | Lập luận và ngữ cảnh của người review | Không tránh được mọi sai sót con người |

Nếu một test không tái hiện finding, có thể test chưa chạm đường lỗi. Nếu static analyzer báo finding, cần kiểm tra claim và assumptions. Không phương pháp nào một mình cung cấp ground truth đầy đủ.

## 25. Chỉ số báo cáo trung thực khi nhãn còn thiếu

Một dashboard tốt nên có các chỉ số kèm mẫu số và trạng thái nhãn:

| Chỉ số | Cách ghi phù hợp | Tránh ghi |
| --- | --- | --- |
| Finding đã review | `reviewed = 80 / reported = 120` | `120 finding đã phân loại` |
| Precision | `TP 48 / (TP 48 + FP 32) trên 80 finding đã review` | `Precision toàn dự án = 60%` |
| Recall benchmark | `30 / 40 known positive cases` | `Tool phát hiện 75% mọi bug` |
| FN từ audit | `2 confirmed misses in 40 sampled unreported methods` | `FN rate toàn codebase = 5%` nếu mẫu không hỗ trợ |
| Unknown | `40 findings pending review` | Gộp vào FP hoặc TP |
| Coverage | `9/10 modules scanned; 1 skipped` | `Project scanned` |
| Runtime | `Median 6m; p95 9m trên runner/config đã nêu` | So runtime từ hai môi trường khác nhau |
| Waiver | `12 active, 3 overdue, 4 expired` | Chỉ đếm warning còn hiện trên dashboard |

### Cách viết một kết luận có giới hạn

Ví dụ:

```text
Trong bộ benchmark nội bộ gồm 40 ca lỗi đã xác minh và 25 ca an toàn,
Analyzer X phát hiện 30/40 ca lỗi và báo sai 5/25 ca an toàn.
Trong 80 finding thực tế được review, có 48 TP và 32 FP.
Đã review ngẫu nhiên 40 method không có finding và phát hiện 2 vấn đề
cần xác minh thêm, trong đó 1 được xác nhận là lỗi.
Kết quả chưa xác định recall toàn dự án vì ground truth chưa đầy đủ,
và module worker chưa được quét trong lần chạy này.
```

Đây là kết luận có giá trị hơn một con số “75% chính xác”, vì nó cho biết **đo trên cái gì, còn thiếu gì và phát hiện được điều gì**.

## 26. Quyết định chọn công cụ khi chưa có ground truth đầy đủ

Khi chưa thể xác minh mọi lỗi, quyết định vẫn cần được đưa ra. Có thể dùng nguyên tắc:

1. **Bắt đầu từ rủi ro và thuộc tính**, không bắt đầu từ tên sản phẩm.
2. **Yêu cầu bằng chứng trên các ca quan trọng**, nhất là lỗi lịch sử và fixture đại diện.
3. **Đặt ngưỡng chấp nhận theo từng loại lỗi**, không dùng một score tổng duy nhất.
4. **Xem coverage và giới hạn mô hình** trước khi diễn giải kết quả.
5. **Tính chi phí vận hành**, gồm thời gian triage, runtime và bảo trì model.
6. **Chạy pilot/shadow mode** để thu dữ liệu thực tế.
7. **Ghi điều chưa biết** và người chịu trách nhiệm theo dõi.
8. **Tái đánh giá sau incident hoặc thay đổi kiến trúc/toolchain**.

### Ma trận quyết định minh họa

| Tiêu chí | Trọng số ví dụ | Bằng chứng |
| --- | ---: | --- |
| Phát hiện thuộc tính bảo mật ưu tiên | 30% | Benchmark, seeded tests, review mẫu |
| Coverage module/entrypoint | 20% | Scan manifest, build graph, scope |
| Precision/actionability | 15% | Finding review, triage effort |
| False-negative investigation | 15% | Holdout, audit vùng không báo |
| Tích hợp IDE/build/CI | 10% | Pilot thực tế |
| Runtime và bảo trì | 10% | Đo runner, model upkeep |

Trọng số chỉ là ví dụ. Nếu một thuộc tính là yêu cầu bắt buộc, nên dùng **điều kiện loại trừ (must-have)** thay vì cho phép điểm tổng cao bù cho việc không hỗ trợ thuộc tính đó.

## 27. Hồ sơ quyết định và danh sách giới hạn đã biết

Một mẫu:

```yaml
evaluation:
  project_commit: "REPLACE_WITH_COMMIT"
  jdk: "REPLACE_WITH_VERSION"
  analyzer: "REPLACE_WITH_TOOL_AND_VERSION"
  ruleset_hash: "REPLACE_WITH_HASH"
  scope:
    modules: ["api", "service", "worker"]
    source_sets: ["main", "test"]
    entrypoints: ["http", "scheduled-jobs"]
  benchmark:
    known_positive: 40
    known_negative: 25
    unknown: 12
  results:
    detected_known_positive: 30
    missed_known_positive: 10
    confirmed_fp: 5
    reviewed_findings: 80
    pending_review: 40
  limitations:
    - "Worker module incomplete in this run"
    - "Custom authorization framework model not validated"
    - "Reflection-based plugin entrypoints require separate review"
  decision:
    disposition: "PILOT"
    owner: "TEAM_PLACEHOLDER"
    review_trigger:
      - "New framework or entrypoint"
      - "Analyzer or JDK upgrade"
      - "New incident in a covered rule category"
```

Các số liệu là placeholder minh họa, không phải kết quả của một dự án cụ thể. **Không được sao chép số mẫu thành số liệu thực.** Nếu chưa biết, ghi `null`, `unknown` hoặc bỏ field theo schema quản lý của tổ chức.

### Limitations register

Có thể duy trì một danh sách riêng gồm:
- Thuộc tính chưa có rule.
- Framework/API nội bộ chưa có summary.
- Module chưa thể quét.
- Entry point chưa được xác minh.
- Generated source bị loại.
- Timeout ở phân tích liên thủ tục.
- Finding cần review thêm.
- Ca benchmark chưa có ground truth.
- Version/config cần tái đánh giá.

Mỗi mục cần owner, tác động, kế hoạch giảm rủi ro và review trigger.

## 28. Khi nào phải đánh giá lại?

Ground truth, kiến trúc và công cụ đều thay đổi. Cần mở lại đánh giá khi:

- Có incident hoặc bug mới mà analyzer đã bỏ sót.
- Thêm framework, dependency, entrypoint hoặc module.
- Thay đổi cách authentication/authorization hoặc data validation.
- Nâng JDK, compiler, analyzer hoặc ruleset.
- Thay model sanitizer, source, sink, ownership hoặc nullness.
- Tỷ lệ unknown/FP tăng bất thường.
- Scan scope thay đổi, module bị skip hoặc timeout.
- Build/CI chuyển runner, cache hoặc cấu trúc multi-module.
- Công cụ thay đổi định dạng report hoặc cách tính severity.
- Policy chất lượng hoặc mức rủi ro của hệ thống thay đổi.

Không nhất thiết chạy lại toàn bộ benchmark sau mọi thay đổi nhỏ, nhưng cần test hồi quy phù hợp và ghi rõ phạm vi tái xác minh.

## 29. Những kết luận không được rút ra

| Quan sát | Kết luận sai | Kết luận có căn cứ |
| --- | --- | --- |
| Tool không báo warning | Không có bug | Không có finding trong rule/scope đã chạy |
| Tool báo nhiều hơn | Tool tốt hơn | Tool tạo nhiều output hơn; cần review chất lượng |
| Không có ticket bug | Code không có lỗi | Chưa có lỗi được ghi nhận |
| Test không tái hiện | Finding là FP | Chưa tái hiện trong input/môi trường test |
| Hai tool cùng không báo | Lỗi không tồn tại | Chưa thấy lỗi theo hai mô hình/rule đã chạy |
| Benchmark 100% | Tool không bao giờ bỏ sót | Tool phát hiện mọi ca trong benchmark cụ thể |
| Scan hoàn thành | Mọi code đã được kiểm tra | Chỉ scope đã xác minh được phân tích |
| Precision 90% | 90% cảnh báo production luôn đúng | 90% finding trong mẫu đã review là TP theo nhãn hiện tại |
| Không có FN trong mẫu | Không có false negative | Chưa tìm thấy FN trong mẫu và phương pháp review đã nêu |
| Nâng tool làm warning giảm | Chất lượng code tốt hơn | Output thay đổi; cần phân tích nguyên nhân |

## 30. Các sai lầm phổ biến khi chọn công cụ

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ dùng bug ticket làm ground truth | Bỏ qua lỗi chưa được phát hiện | Bổ sung seeded cases và review vùng không báo |
| Gán mọi finding chưa tái hiện là FP | Che rủi ro và làm sai precision | Giữ unknown cho đến khi đủ bằng chứng |
| Gán mọi dòng không báo là TN | Recall giả tạo cao | Chỉ gán TN cho phần đã review phù hợp |
| Chỉ đo tổng warning | Khuyến khích tool ồn | Đo TP/FP/unknown, scope, effort và risk |
| Chỉ test một pattern đơn giản | Overfit benchmark | Dùng nhiều pattern, path và độ khó |
| Tuning trên toàn bộ benchmark | Holdout không còn độc lập | Tách development, validation và holdout |
| So tool khác scope | Kết luận thiếu công bằng | Chuẩn hóa commit, classpath, ruleset và module |
| Tin tool đồng thuận là đúng | Lỗi model chung có thể bị bỏ sót | Dùng bằng chứng độc lập và review thủ công |
| Bỏ qua module timeout | Scan incomplete bị coi là pass | Ghi scope và gate theo completeness |
| Dùng precision làm đại diện mọi thuộc tính | Che nhóm lỗi có impact cao | Scorecard riêng theo rule category |
| Chỉ review finding, không review vùng im lặng | Không tìm được FN | Audit mẫu không có finding |
| Chỉ nhìn kết quả một lần | Không phát hiện drift | Theo dõi qua version, incident và rollout |
| Chọn tool theo điểm tổng duy nhất | Điểm cao che thiếu tính năng bắt buộc | Đặt must-have và ngưỡng theo rủi ro |
| Không lưu nhãn/bằng chứng | Không tái lập được đánh giá | Version hóa dataset và review record |

## 31. Bài tập thực hành

### Bài 1 — Ground truth chưa đầy đủ

Dự án có 25 bug ticket trong năm vừa qua. Analyzer A phát hiện 18 bug trong số đó. Có thể kết luận recall của A là 72% trên toàn dự án không? Cần diễn đạt thế nào?

### Bài 2 — Finding chưa review

Analyzer báo 100 finding. Nhóm xác nhận 20 TP, 10 FP và chưa review 70 finding. Precision hiện có là bao nhiêu trên tập đã review? Có thể gán 70 finding còn lại thành FP không?

### Bài 3 — Vùng không có cảnh báo

Một module có 5.000 method không có finding. Nhóm muốn ghi 5.000 true negative. Điều kiện nào còn thiếu?

### Bài 4 — Verification bias

Nhóm chỉ review finding được tool báo và không kiểm tra code không có warning. Thiếu sót này ảnh hưởng đến khả năng đo loại lỗi nào?

### Bài 5 — Ca SQL an toàn

Một query dùng `PreparedStatement` với placeholder cho giá trị đầu vào. Có thể dùng nó làm negative control cho rule SQL injection không? Những trường hợp nào vẫn cần kiểm tra?

### Bài 6 — Ca resource ownership

Method tạo `InputStream` rồi trả cho caller. Analyzer báo leak. Bằng chứng nào giúp phân biệt FP do transfer ownership với leak thật?

### Bài 7 — So sánh hai công cụ

Tool A báo 200 finding, tool B báo 70. Tool B chỉ quét `main` và thiếu module `worker`; tool A quét cả `main` và `test`. Có thể so số lượng trực tiếp không? Cần chuẩn hóa gì?

### Bài 8 — Benchmark hoàn hảo

Analyzer phát hiện 100% trong 30 fixture seeded. Có thể tuyên bố không bỏ sót lỗi trong production không? Vì sao?

### Bài 9 — Unknown không phải FP

Một finding race condition không tái hiện trong 1.000 lần test. Có đủ cơ sở kết luận false positive không? Cần review những yếu tố nào?

### Bài 10 — False negative từ incident

Một incident mới cho thấy analyzer bỏ sót đường source–sink qua một wrapper nội bộ. Nhóm nên làm gì với bộ đánh giá và model?

### Bài 11 — Soundness

Nhà cung cấp mô tả analyzer là sound. Bạn cần hỏi những câu nào trước khi dùng tuyên bố đó làm căn cứ chọn công cụ?

### Bài 12 — Mẫu ngẫu nhiên và mẫu rủi ro

Vì sao nên kết hợp review ngẫu nhiên và review phân tầng theo rủi ro trong vùng không có finding?

### Bài 13 — Nhãn tranh chấp

Hai reviewer bất đồng về việc một finding có thể khai thác hay không. Nên gán nhãn nào trong lúc chờ adjudication?

### Bài 14 — Overfitting

Nhóm sửa model liên tục cho đến khi tất cả fixture hiện tại pass. Vì sao cần holdout set và cách chia tập nào giúp tránh trùng pattern?

### Bài 15 — Chọn công cụ theo rủi ro

Một công cụ có precision cao ở style nhưng không có taint analysis; công cụ khác có taint analysis nhưng runtime lớn hơn. Dự án xử lý dữ liệu người dùng và truy vấn SQL nên quyết định thế nào?

### Bài 16 — Đọc dashboard

Dashboard ghi: `Recall = 90%`, nhưng không nêu dataset, commit, số positive case hoặc module đã quét. Chỉ số này có đủ để ra quyết định không?

### Gợi ý đáp án

1. Chỉ nói A phát hiện 18/25 bug ticket đã xác minh, tức 72% trên tập ticket đó. Không gọi đây là recall toàn dự án vì còn lỗi chưa được ghi nhận và tập ticket có thiên lệch.
2. Precision trên 30 finding đã review là 20/(20+10) = 66,7%. Không được tự gán 70 finding còn lại là FP; chúng vẫn pending/unknown.
3. Cần review hoặc bằng chứng độc lập để xác nhận không có lỗi theo claim/rule. Không có warning chỉ phản ánh analyzer output, không phải ground truth.
4. Thiếu khả năng phát hiện false negative. Không có nhãn từ vùng analyzer im lặng nên không thể biết các lỗi bị bỏ sót.
5. Có thể làm negative control cho việc tham số hóa **giá trị** nếu contract/sink phù hợp. Vẫn cần kiểm tra identifier, dynamic SQL fragment, query khác và model JDBC.
6. Kiểm tra API contract có chuyển ownership, caller có trách nhiệm đóng, mọi caller trong scope có đóng và exception path có được quản lý. Nếu callee giữ ownership hoặc caller không đóng, có thể là leak thật.
7. Không. Chuẩn hóa commit, module, source set, generated code, classpath, rule, entrypoint, analyzer mode và scan completeness; sau đó mới so trên phần scope chung hoặc báo riêng.
8. Không. Nó chỉ chứng minh phát hiện 30 fixture cụ thể. Fixture có thể dễ và không đại diện framework, call graph, concurrency hay custom API production.
9. Không. Giữ unknown/potential issue. Review shared state, synchronization, happens-before, visibility, lock ordering, thread lifecycle và các đường gọi; test lặp lại không chứng minh không có race.
10. Thêm incident làm regression case, tái hiện wrapper, kiểm tra source/sink/summary/call graph, cập nhật model nếu cần, bổ sung positive/negative controls và chạy lại holdout phù hợp.
11. Sound cho thuộc tính nào, trong ngữ nghĩa nào, trên source hay bytecode, có bao gồm framework/reflection/native code không, assumptions/entrypoints là gì, exclusions và timeout ra sao, bảo đảm áp dụng cho phiên bản/rule nào?
12. Mẫu ngẫu nhiên giảm thiên lệch do chỉ xem vùng nghi ngờ; mẫu rủi ro tăng cơ hội kiểm tra khu vực hậu quả cao. Kết hợp giúp nhìn cả rủi ro phổ biến lẫn vùng nhạy cảm.
13. Gán `UNKNOWN` hoặc `NEEDS_REVIEW`, ghi hai lập luận và yêu cầu adjudication. Không ép thành TP/FP khi thiếu đồng thuận và bằng chứng.
14. Tuning trên toàn bộ fixture có thể khiến model chỉ khớp ví dụ đã biết. Giữ holdout không dùng trong quá trình chỉnh; chia theo nguồn gốc/commit/pattern family để tránh bản sao gần giống nằm ở hai tập.
15. Đặt taint analysis vào nhóm must-have nếu SQL injection là rủi ro trọng yếu. Đo runtime và pilot để tối ưu scope; precision style không bù được việc thiếu thuộc tính bảo mật bắt buộc.
16. Không. Cần dataset/label protocol, positive count, TP/FN, commit, tool/rule version, scope, cách lấy mẫu và trạng thái unknown để hiểu mẫu số.

## 32. Checklist trước khi kết luận đã chọn được công cụ

- [ ] Đã xác định thuộc tính/rủi ro cần phát hiện.
- [ ] Đã ghi rõ ground truth hiện có và phần chưa biết.
- [ ] Dataset có bug lịch sử, seeded positives và negative controls.
- [ ] Mỗi label có scope, evidence, confidence và version.
- [ ] Có holdout để tránh overfit.
- [ ] Tool được chạy trên cùng commit, JDK, dependency và scope.
- [ ] Module, source set, bytecode và entrypoint được xác minh.
- [ ] Task skip, timeout và partial scan được ghi rõ.
- [ ] Finding đã review được tách TP, FP và unknown.
- [ ] Có review mẫu vùng không có finding để tìm FN.
- [ ] Precision/recall ghi rõ dataset và mẫu số.
- [ ] Có scorecard theo loại lỗi và mức impact.
- [ ] Đã đo runtime, memory, triage effort và integration cost.
- [ ] Đã ghi framework/model gaps và giới hạn đã biết.
- [ ] Có owner, pilot plan và review trigger sau incident/tool upgrade.

**Ghi nhớ:** Khi chưa biết đầy đủ các lỗi thực tế trong dự án, ta không thể đo chính xác mọi false negative hoặc tuyên bố một công cụ không bỏ sót bug. Hãy đánh giá trên **tập lỗi đã xác minh**, **ca an toàn đối chứng**, **mẫu finding được review** và **mẫu code không có cảnh báo**; ghi rõ commit, rule, phạm vi, cách lấy mẫu và phần còn unknown. Precision/recall chỉ mô tả tập dữ liệu và nhãn đã dùng. Quyết định chọn công cụ cần dựa thêm vào coverage, mô hình framework, khả năng giải thích, chi phí triage và rủi ro của thuộc tính cần bảo vệ. **Kết luận trung thực về điều đã biết và điều chưa biết** giúp nhóm chọn công cụ có căn cứ, cải tiến sau incident và tránh nhầm một lần quét không có cảnh báo với bằng chứng rằng phần mềm không còn lỗi.
