# Chọn nhóm luật có ích trước khi tăng độ bao phủ

## Mục tiêu học tập

Một dự án Java lâu năm có thể chứa nhiều module, framework, thư viện nội bộ, code sinh tự động và lịch sử quyết định thiết kế không còn được ghi đầy đủ. Khi lần đầu đưa static analysis vào, bật ngay hàng trăm luật thường tạo ra danh sách cảnh báo quá lớn. Nhóm phát triển không biết bắt đầu từ đâu, thời gian sửa lỗi mới bị tiêu tốn vào việc dọn nợ cũ, còn cảnh báo quan trọng có thể chìm trong nhiễu.

Cách áp dụng hiệu quả hơn là **chọn một nhóm luật nhỏ nhưng có giá trị rõ ràng**, thử nghiệm trên phạm vi đại diện, đo chất lượng cảnh báo và chi phí xử lý, rồi mở rộng có chủ đích. Mục tiêu không phải đạt số lượng rule hoặc tỷ lệ file được quét cao nhất. Mục tiêu là giảm rủi ro và ngăn lỗi mới với mức nhiễu, chi phí và độ gián đoạn mà nhóm có thể duy trì.

Bài thuộc chương **Áp dụng dự án cũ**, học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nội dung vận dụng các nguyên lý phân tích tĩnh mã nguồn và bytecode, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật vào việc đưa công cụ Java vào IDE, build và CI của một codebase đã tồn tại lâu năm.

Sau bài này, bạn có thể:

- Phân biệt **độ bao phủ rule** với **giá trị thực tế** của một chương trình phân tích tĩnh.
- Lập danh mục rule theo loại rủi ro, phạm vi phân tích, độ tin cậy, mức nhiễu và khả năng sửa.
- Chọn nhóm rule khởi đầu cho dự án Java cũ dựa trên bằng chứng thay vì bật toàn bộ cấu hình mặc định.
- Thiết kế pilot có đại diện cho nhiều module và kiểu code khác nhau.
- Đánh giá false positive, false negative, cảnh báo trùng lặp, baseline và chi phí sửa.
- Triển khai theo từng giai đoạn: quan sát, sửa có chọn lọc, chặn lỗi mới, rồi mở rộng phạm vi.
- Xây dựng chính sách severity, suppression, ownership và quality gate có thể duy trì.
- Đo hiệu quả bằng xu hướng lỗi, thời gian xử lý và mức giảm rủi ro, không chỉ bằng số finding đã đóng.

## 1. Bài toán đặc thù của codebase legacy

Trong dự án mới, nhóm có thể thống nhất coding standard và bật rule từ đầu. Với dự án legacy, tình hình phức tạp hơn:

- Mã đã tích lũy qua nhiều năm, nhiều nhóm và nhiều phong cách.
- Một số module không còn owner rõ ràng.
- Java version, compiler flags và framework có thể khác giữa module.
- Có generated source, vendor code, adapter, migration và test fixture.
- Một số lỗi đã tồn tại lâu nhưng chưa gây sự cố; một số khác mới được phát hiện khi thay đổi đường thực thi.
- Nhiều cảnh báo cùng gốc có thể lặp lại ở hàng trăm call site.
- Việc sửa một cảnh báo có thể làm thay đổi API hoặc hành vi được nhiều caller phụ thuộc.

Nếu bật tất cả rule rồi yêu cầu sửa hết trước khi tiếp tục phát triển, dự án có nguy cơ đình trệ. Nếu chỉ bật các rule dễ nhất và không bao giờ mở rộng, những rủi ro quan trọng có thể không được kiểm tra.

Vì vậy, cần coi static analysis là **một chương trình cải thiện chất lượng theo giai đoạn**, có mục tiêu, phạm vi, owner, ngân sách xử lý và cách đo.

### 1.1. Ba câu hỏi phải trả lời trước khi chọn rule

1. **Rủi ro nào cần giảm trước?** Ví dụ lỗi null gây crash, resource leak, injection, dependency sai tầng hoặc API Java nguy hiểm.
2. **Rule nào có khả năng nhận diện rủi ro ấy trong codebase này?** Cần biết rule phân tích source hay bytecode, có hiểu framework và đường gọi liên quan không.
3. **Nhóm có thể hành động với kết quả không?** Một finding đúng nhưng không có owner, không thể tái hiện hoặc không có lộ trình sửa có thể tạo thêm backlog mà không giảm rủi ro.

Một rule chỉ có ích khi có đủ chuỗi: **phát hiện đúng → người chịu trách nhiệm hiểu → có cách xử lý → kết quả được xác minh**.

### 1.2. Ví dụ: cùng một nhóm rule có giá trị khác nhau giữa hai dự án

| Bối cảnh | Rule có thể ưu tiên | Lý do |
| --- | --- | --- |
| Dịch vụ xử lý file và stream nhiều | Resource leak, close handling | Rủi ro rò file descriptor hoặc socket |
| API nhận dữ liệu từ bên ngoài và dựng SQL | Taint/source-to-sink, parameterized query | Dữ liệu không tin cậy có thể ảnh hưởng truy vấn |
| Monolith có package chồng chéo | Dependency direction, cycle | Giảm phụ thuộc vòng và chi phí thay đổi |
| Ứng dụng cũ dùng wrapper nullable rộng rãi | Nullness, unboxing, dereference | Lỗi runtime có thể xuất hiện ở đường ít được test |
| Thư viện dùng nhiều generic/raw type | Type safety, unchecked cast | Giảm lỗi kiểu bị dời tới runtime |
| Module có nhiều convention không thống nhất | Một nhóm style nhỏ | Tạo nền chung sau khi đã chọn chuẩn |

Không có một danh sách rule khởi đầu đúng cho mọi dự án. **Dữ liệu sử dụng, lịch sử sự cố và cấu trúc codebase** quyết định thứ tự ưu tiên.

## 2. Độ bao phủ không đồng nghĩa với hiệu quả

Độ bao phủ có thể được đo theo nhiều cách:

- Tỷ lệ module đã bật analyzer.
- Tỷ lệ source file hoặc class file đã được phân tích.
- Số rule đang enabled.
- Tỷ lệ rule có test fixture.
- Tỷ lệ finding đã được triage.
- Tỷ lệ thay đổi mới đi qua quality gate.

Các con số này hữu ích để biết hệ thống đang áp dụng tới đâu, nhưng **không trực tiếp cho biết rủi ro đã giảm bao nhiêu**.

Ví dụ:

- Bật 300 rule nhưng 250 rule chỉ tạo cảnh báo style ít tác động.
- Bật 8 rule có độ tin cậy cao, bắt được lỗi resource và SQL trong các entrypoint quan trọng.
- Quét 100% file nhưng analyzer không hiểu source framework hoặc không hoàn tất một số module.
- Quét 70% module, nhưng 30% còn lại là generated code hoặc thư viện vendor không thuộc phạm vi sửa.

Không thể kết luận cấu hình đầu tiên tốt hơn chỉ vì có nhiều rule hơn hoặc bao phủ file cao hơn.

### 2.1. Bốn loại coverage cần phân biệt

| Loại | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Module coverage** | Những module nào được đưa vào? | Danh sách module trong CI |
| **Code coverage** | Những source/class nào thực sự được quét? | Import scope, scan report |
| **Rule coverage** | Những thuộc tính/rule nào được kích hoạt? | Rule profile và config |
| **Analysis completeness** | Phân tích có hoàn tất trên scope đã cam kết không? | Scanner status, missing classpath, timeout |

Một báo cáo “100% scan” không có ý nghĩa nếu không nêu **100% của tập nào**, rule nào đã chạy và kết quả có hoàn tất không.

### 2.2. Coverage tốt phải gắn với rủi ro

Nếu module thanh toán chưa được quét nhưng một số module phụ trợ đã được quét toàn bộ, tỷ lệ tổng có thể vẫn cao. Tuy nhiên, rủi ro quan trọng có thể nằm ở đúng module chưa được phân tích.

Hãy gắn coverage với **tài sản và luồng quan trọng**: authentication, authorization, dữ liệu nhạy cảm, payment, file upload, xử lý message, truy vấn database và các API public.

## 3. Lập danh mục rule trước khi bật

Không nên bắt đầu bằng cách bật toàn bộ profile mặc định của công cụ. Hãy lập danh mục rule hoặc nhóm rule đang cân nhắc, tối thiểu có:

- Rule ID và tên.
- Loại thuộc tính: correctness, security, reliability, architecture, maintainability, style.
- Công cụ và phiên bản.
- Mô hình phân tích: source/AST, bytecode, CFG, dataflow, taint, dependency graph.
- Phạm vi và điều kiện cần để chạy.
- Mức độ ảnh hưởng nếu vi phạm.
- Độ tin cậy dự kiến trong codebase.
- Mức nhiễu/false positive đã quan sát.
- Khả năng sửa và ước lượng công sức.
- Owner hoặc nhóm chịu trách nhiệm.
- Cách kiểm thử rule và quality gate.

### 3.1. Mẫu inventory

```text
RULE_ID:
RULE_GROUP:
TOOL_AND_VERSION:
PROPERTY:
ANALYSIS_MODEL:
SCOPE:
SEVERITY_IF_TRUE:
CONFIDENCE_ESTIMATE:
OBSERVED_FINDINGS:
FALSE_POSITIVE_EXAMPLES:
FIXABILITY:
ESTIMATED_REMEDIATION_COST:
OWNER:
TEST_FIXTURES:
GATE_MODE:
KNOWN_LIMITATIONS:
```

Đây là mẫu quản trị do nhóm có thể điều chỉnh, không phải schema bắt buộc của Checkstyle, PMD, SpotBugs hoặc một SAST platform.

### 3.2. Phân biệt rule với policy

- **Rule** quyết định khi nào tạo finding.
- **Severity** phân loại tác động hoặc mức ưu tiên.
- **Confidence** thể hiện mức chắc chắn của bằng chứng theo định nghĩa công cụ/nhóm.
- **Baseline** ghi nhận finding đã tồn tại.
- **Suppression** loại một finding cụ thể khỏi kết quả hoặc gate theo điều kiện.
- **Quality gate** quyết định finding nào làm build/PR không đạt.

Không được dùng một thao tác ở tầng policy để giả vờ rule đã cải thiện. Ví dụ hạ severity hoặc thêm suppression có thể làm CI xanh nhưng không làm detector chính xác hơn.

## 4. Chọn nhóm rule theo rủi ro, không theo tên công cụ

Một cách phân nhóm hữu ích cho dự án Java:

| Nhóm | Thuộc tính cần bảo vệ | Ví dụ rule family | Dữ liệu phân tích thường cần |
| --- | --- | --- | --- |
| **Correctness** | Tránh hành vi sai hoặc exception không mong muốn | Null dereference, bad API usage, equals/hashCode contract | AST, type, CFG, dataflow hoặc bytecode |
| **Security** | Ngăn đường dữ liệu nguy hiểm | SQL injection, command injection, path traversal, weak crypto usage | Taint/source-sink, call graph, API model |
| **Reliability** | Quản lý vòng đời và trạng thái | Resource leak, thread misuse, ignored return value | CFG, ownership/typestate, bytecode |
| **Architecture** | Giữ ranh giới module | Dependency direction, cycle, forbidden package access | Bytecode dependency graph |
| **Maintainability** | Giảm độ phức tạp và coupling | Complexity, duplication, excessive coupling | AST, metrics, dependency graph |
| **Style/convention** | Chuẩn hóa cách viết | Naming, import, formatting, forbidden syntax | Token, AST, source |
| **Compatibility/API** | Giữ tương thích khi nâng cấp | Deprecated API, incompatible signature, unsafe migration | Compiler/type model, API diff |

Nhóm rule có thể chồng lấn. Một lỗi API có thể vừa là correctness vừa là security. Mục đích của phân nhóm là giúp **ưu tiên và phân công**, không phải ép mỗi finding vào đúng một nhãn duy nhất.

## 5. Chọn rule theo năm tiêu chí

Một rule khởi đầu tốt thường có:

1. **Tác động đáng kể:** nếu vi phạm xảy ra, hậu quả có ý nghĩa với hệ thống.
2. **Độ tin cậy đủ cao:** finding có bằng chứng cụ thể và ít phụ thuộc suy đoán.
3. **Khả năng xử lý:** có owner, cách sửa và cách xác minh.
4. **Chi phí vận hành chấp nhận được:** thời gian chạy và thời gian triage phù hợp.
5. **Phạm vi rõ ràng:** biết code nào được phân tích và giới hạn nào chưa được bao phủ.

### 5.1. Ma trận ưu tiên định tính

| Tác động nếu đúng | Độ tin cậy | Khả năng sửa | Gợi ý |
| --- | --- | --- | --- |
| Cao | Cao | Cao | Ưu tiên pilot sớm; cân nhắc gate sau khi xác minh |
| Cao | Cao | Thấp | Pilot và lập kế hoạch sửa; cần owner/nguồn lực |
| Cao | Thấp | Cao | Chạy advisory, thu thập mẫu và cải thiện mô hình |
| Cao | Thấp | Thấp | Chọn phạm vi hẹp, bổ sung chuyên gia/review |
| Thấp | Cao | Cao | Có thể áp dụng sau nhóm rủi ro cao |
| Thấp | Thấp | Thấp | Chưa nên đưa vào gate |

Không nên gộp mọi thứ thành một điểm số chính xác giả tạo. Ma trận này giúp **thảo luận minh bạch** và ghi lại lý do chọn hoặc hoãn.

### 5.2. Mô hình chấm điểm nếu cần so sánh nhiều ứng viên

Nhóm có thể dùng thang 1–5:

```text
Priority score =
  Impact × Confidence × Reachability × Fixability
  -----------------------------------------------
          Noise cost × Adoption cost
```

Trong đó:

- **Impact:** tác động khi vi phạm là thật.
- **Confidence:** mức bằng chứng rule có thể đưa ra.
- **Reachability:** mức liên quan tới đường code/entrypoint đang được sử dụng.
- **Fixability:** khả năng sửa trong kiến trúc hiện tại.
- **Noise cost:** chi phí false positive và triage.
- **Adoption cost:** chi phí cấu hình, runtime, tích hợp và duy trì.

Đây chỉ là **heuristic nội bộ**, không phải xác suất rủi ro hay công thức chuẩn. Nếu một biến bằng 0, kết quả không nên được hiểu như số đo khoa học. Hãy giữ cả lý do định tính và dữ liệu thực tế bên cạnh điểm số.

## 6. Chọn nhóm đầu tiên: ít nhưng có tác động

Một nhóm rule khởi đầu thường nên kết hợp:

- Một vài rule correctness có bằng chứng mạnh.
- Một nhóm security phù hợp với luồng dữ liệu thực tế.
- Một nhóm reliability cho tài nguyên hoặc API nguy hiểm thường dùng.
- Một nhóm architecture nhỏ nếu dự án có module boundary rõ.
- Một lượng rất hạn chế style/convention nếu giúp chuẩn hóa việc review.

Ví dụ với dịch vụ Java xử lý request, database và file:

| Nhóm khởi đầu | Ví dụ | Lý do chọn |
| --- | --- | --- |
| Correctness | Null dereference/unboxing có đường tới điểm dùng | Có thể gây lỗi runtime |
| Correctness | Misuse API có hậu quả rõ | Dễ tạo finding có vị trí cụ thể |
| Reliability | Resource không đóng trên đường exception | Phù hợp luồng file/socket |
| Security | Dữ liệu request tới SQL sink không qua parameterization | Gắn với trust boundary |
| Architecture | Web không truy cập persistence trực tiếp | Nếu kiến trúc đã có phân tầng rõ |
| Style | Một số convention có thể sửa tự động và ít nhiễu | Tạo baseline chung mà không lấn át rủi ro |

Không phải mọi dự án đều nên bật cả các ví dụ này. Nếu code không dùng file hoặc không có architecture boundary như trên, chọn nhóm khác.

### 6.1. Không bắt đầu bằng rule khó hành động

Một rule phân tích liên thủ tục sâu có thể báo hàng nghìn luồng dữ liệu phức tạp. Nếu nhóm chưa có người triage, source/sink model hoặc cách xác minh exploitability, việc bật nó làm gate ngay có thể gây phản tác dụng.

Có thể bắt đầu ở **advisory mode** trên một luồng cụ thể, ví dụ endpoint upload → xử lý path → file API, rồi mở rộng sau khi mô hình hóa và triage ổn định.

## 7. Đánh giá độ tin cậy bằng loại bằng chứng

Độ tin cậy không nên chỉ dựa trên nhãn high/medium/low do tool hiển thị. Hãy xem finding được hỗ trợ bởi gì:

| Bằng chứng | Ví dụ | Câu hỏi review |
| --- | --- | --- |
| **Cấu trúc cú pháp** | Gọi API bị cấm trực tiếp | Có phải đúng symbol/overload không? |
| **Kiểu và bytecode** | Dependency từ domain tới implementation | Phạm vi import có đầy đủ không? |
| **Đường điều khiển** | Nhánh null vẫn tới dereference | Đường có khả thi không? |
| **Luồng dữ liệu** | Giá trị chưa khởi tạo tới điểm dùng | Có alias hoặc assignment bị bỏ sót không? |
| **Taint flow** | Request input tới SQL execution | Source/sink và sanitizer model đúng không? |
| **Contract/annotation** | Nullable truyền tới non-null parameter | Annotation có đúng và được tôn trọng không? |
| **Pattern heuristic** | Method quá dài hoặc tên có vẻ nguy hiểm | Đây là lỗi thật hay chỉ tín hiệu review? |

Một finding có path từ source đến sink, location và điều kiện cụ thể thường dễ xác minh hơn một cảnh báo dựa trên tên method. Nhưng ngay cả một path đầy đủ cũng cần xem sanitizer, reachability và semantics của sink.

### 7.1. Tách confidence khỏi impact

- **Impact cao, confidence thấp:** không nên bỏ qua; cần điều tra, thu hẹp scope hoặc bổ sung bằng chứng.
- **Impact thấp, confidence cao:** có thể xử lý theo batch hoặc để advisory.
- **Impact cao, confidence cao:** ứng viên tốt cho gate bắt buộc sau pilot.
- **Impact thấp, confidence thấp:** thường không nên chiếm ngân sách triage đầu tiên.

Severity của tool có thể dựa trên rule taxonomy chung. Nhóm nên ánh xạ lại theo threat model và hệ thống của mình, có tài liệu.

## 8. Đo nhiễu trước khi áp dụng rộng

Một rule có thể bắt đúng một số lỗi nhưng đồng thời tạo nhiều false positive. Cần ước lượng **chi phí cảnh báo** trước khi dùng làm gate.

Các chỉ số hữu ích:

- Tổng số finding theo rule/module.
- Tỷ lệ finding đã triage.
- Tỷ lệ FP trên mẫu đã review.
- Số finding trùng nguyên nhân hoặc cùng call path.
- Thời gian trung bình để xác minh một finding.
- Thời gian sửa và kiểm thử hồi quy.
- Tỷ lệ finding tái xuất hiện sau khi đã sửa.
- Tỷ lệ finding mới trên mỗi thay đổi hoặc mỗi tuần.

### 8.1. Precision trên mẫu đã review

Nếu có ground truth cho các finding được chọn:

\[
Precision = \frac{TP}{TP+FP}
\]

Ví dụ nhóm review 40 finding của một rule: 30 là lỗi thật, 10 là false positive.

\[
Precision = \frac{30}{40}=75\%
\]

Đây là precision **trên mẫu đã review**, không phải toàn bộ codebase nếu mẫu được chọn có thiên lệch. Nếu chỉ review các finding nghiêm trọng hoặc dễ xác minh, không suy rộng trực tiếp.

### 8.2. Recall khó đo hơn trong code legacy

Để tính recall cần biết cả số lỗi thật bị bỏ sót. Thường không có ground truth đầy đủ cho toàn bộ codebase. Có thể dùng:
- Bộ fixture dương/âm có nhãn.
- Regression cases từ sự cố đã xác nhận.
- Review độc lập trên một mẫu module.
- Canary/negative test cho rule.
- So sánh với một phương pháp phân tích khác, nhưng không coi tool thứ hai là oracle tuyệt đối.

Nếu chưa biết FN, hãy báo **recall chưa đo được** thay vì dùng số finding đã phát hiện để suy đoán.

### 8.3. Số cảnh báo ít không có nghĩa rule tốt

Một rule có thể chỉ quét một package, bị disable trên phần lớn code hoặc không hiểu framework. Số finding thấp có thể là kết quả của **coverage thấp**, không phải code sạch.

Luôn xem finding count cùng scope, rule configuration, trạng thái hoàn tất và số module đã thực sự phân tích.

## 9. Thử nghiệm trên mẫu đại diện

Không nên chọn pilot chỉ từ module sạch nhất hoặc dễ build nhất. Chọn một số module đại diện cho độ phức tạp thực tế.

Một mẫu tốt có thể bao gồm:

- Module nghiệp vụ quan trọng.
- Module có nhiều integration với DB, HTTP, message queue hoặc filesystem.
- Module có code cũ và mới xen kẽ.
- Module dùng framework hoặc annotation processor đặc thù.
- Module có owner sẵn sàng triage.
- Module có lịch sử bug/incident liên quan tới nhóm rule đang chọn.

### 9.1. Ma trận chọn pilot

| Tiêu chí | Câu hỏi |
| --- | --- |
| Mức quan trọng | Module có nằm trên luồng nghiệp vụ cốt lõi không? |
| Độ đại diện | Có phản ánh framework, coding style và dependency thật không? |
| Khả năng build | Có thể tái lập compile/test trong CI không? |
| Owner | Ai đọc và xử lý findings? |
| Phạm vi | Có thể tách kết quả theo module và rule không? |
| An toàn thử nghiệm | Có thể bật analyzer mà không ảnh hưởng deploy không? |
| Học được điều gì | Pilot có giúp kiểm tra giả định về rule/noise không? |

Pilot quá nhỏ có thể không bộc lộ vấn đề classpath hoặc framework. Pilot quá lớn làm khó xác định nguyên nhân khi phát sinh nhiều finding. Chọn **vừa đủ đại diện và có khả năng phản hồi**.

### 9.2. Đừng chọn pilot chỉ để có kết quả đẹp

Nếu chỉ chọn module có test tốt, ít dependency và ít code legacy, nhóm có thể đánh giá quá lạc quan. Hãy ghi rõ vì sao module được chọn và phần nào chưa được đại diện.

## 10. Tách rule theo nhóm và theo giai đoạn triển khai

Một cách thực tế là xây các **rule pack** có mục tiêu riêng, sau đó bật dần.

| Pack | Nội dung điển hình | Chế độ đầu tiên |
| --- | --- | --- |
| Baseline correctness | Bug pattern có bằng chứng rõ, nullness đã cấu hình | Advisory/triage |
| Security paths | Source/sink và API misuse quan trọng | Advisory, review chuyên trách |
| Resource reliability | Leak/close/stream lifecycle | Advisory rồi gate với rule tin cậy |
| Architecture boundaries | Dependency direction/cycles | Gate cho module có boundary ổn |
| Type safety | Raw type, unchecked operations, unsafe casts | Advisory hoặc gate trên code mới |
| Style conventions | Import, naming, formatting | Auto-fix/batch, gate sau chuẩn hóa |
| Advanced analysis | Interprocedural, taint sâu, symbolic paths | Pilot riêng, theo dõi incomplete/noise |

Không bắt buộc tách thành nhiều công cụ hoặc nhiều job. Điều quan trọng là có thể biết **rule pack nào tạo finding, chi phí nào và gate nào quyết định**.

### 10.1. Đừng gộp style và security vào một ngưỡng chung

Nếu một warning về tên biến và một finding SQL injection cùng làm build fail theo một policy không phân biệt, nhóm có thể bị ép tắt cả gate khi style tạo quá nhiều nhiễu.

Tách profile hoặc ngưỡng cho từng nhóm giúp:
- Bảo vệ các rule rủi ro cao.
- Xử lý style theo batch.
- Định nghĩa owner phù hợp.
- Thay đổi một nhóm mà không làm suy yếu nhóm khác.

## 11. Chạy quan sát trước khi chặn build

Giai đoạn đầu nên cho analyzer chạy và xuất report nhưng chưa nhất thiết chặn merge. Mục đích là hiểu **phân bố finding và chất lượng bằng chứng**.

Trong chế độ quan sát:

1. Pin phiên bản tool và cấu hình rule.
2. Chọn module pilot.
3. Chạy trên cùng revision nhiều lần để kiểm tra tính tái lập.
4. Thu report theo rule, module và severity.
5. Review một mẫu finding.
6. Gắn nhãn true positive, false positive, duplicate, accepted risk hoặc inconclusive.
7. Ghi nguyên nhân FP/FN và đề xuất điều chỉnh.
8. Ước lượng ngân sách sửa.

### 11.1. Tách “finding chưa triage” khỏi “false positive”

Một cảnh báo chưa được xem xét không phải FP. Đừng tự đánh dấu toàn bộ backlog là false positive chỉ để dashboard sạch.

Taxonomy gợi ý:

| Trạng thái | Ý nghĩa |
| --- | --- |
| New | Chưa được triage |
| Confirmed | Có bằng chứng vi phạm |
| False positive | Không vi phạm theo đặc tả đã thống nhất |
| Accepted risk | Vi phạm thật hoặc có thể thật, được chấp nhận có kiểm soát |
| Duplicate | Cùng một nguyên nhân đã được ghi nhận ở finding khác |
| Inconclusive | Chưa đủ dữ liệu để kết luận |
| Fixed | Đã sửa và được xác minh |
| Suppressed | Được miễn theo policy cụ thể |

### 11.2. Tái lập kết quả

Cùng revision, JDK, tool version và configuration nên tạo kết quả tương đương theo contract của tool. Nếu số finding thay đổi do cache, concurrency, nondeterminism hoặc môi trường, cần điều tra trước khi dùng làm gate.

## 12. Baseline cho nợ cũ: đóng băng có kiểm soát

Dự án legacy có thể đã có nhiều finding trước khi bật rule. **Baseline** cho phép ghi nhận nợ đã biết để tập trung vào lỗi mới hoặc giảm nợ theo kế hoạch.

### 12.1. Baseline không phải danh sách “được phép mắc lỗi”

Baseline là mốc so sánh. Nó không chứng minh finding cũ an toàn, đúng hoặc không thể khai thác. Mỗi finding quan trọng vẫn cần owner và kế hoạch xử lý.

### 12.2. Hai chiến lược phổ biến

**Chiến lược A — Gate code mới:**
- Ghi baseline tại revision đã chọn.
- Chặn finding mới theo rule/threshold.
- Theo dõi nợ cũ riêng.
- Tránh để refactor đổi fingerprint làm finding cũ bị tính nhầm hoặc bị bỏ qua.

**Chiến lược B — Giảm backlog theo nhóm:**
- Chọn một rule pack.
- Chốt số finding và module.
- Sửa theo batch có review.
- Cập nhật baseline sau khi có bằng chứng và phê duyệt.
- Không refreeze toàn bộ finding mới một cách tự động.

### 12.3. Baseline cần owner và quy tắc thay đổi

Lưu:
- Tool/rule version.
- Revision tạo baseline.
- Scope và exclusions.
- Fingerprint hoặc định danh finding.
- Lý do chấp nhận nợ.
- Owner và mốc review.
- Cách cập nhật và kiểm tra diff.

Nếu baseline tăng sau mỗi lần chạy mà không review, quality gate dần mất tác dụng.

## 13. Ưu tiên sửa: rủi ro trước, số lượng sau

Không nên luôn sửa rule có nhiều finding nhất trước. Một rule style có 2.000 cảnh báo có thể ít rủi ro hơn một finding có path tới sink bảo mật ở một endpoint quan trọng.

Một thứ tự triage có thể xem xét:

1. Vi phạm bảo mật có bằng chứng rõ và nằm trên luồng dữ liệu nhạy cảm.
2. Lỗi correctness có thể gây crash, corruption hoặc mất dữ liệu.
3. Resource/concurrency issue có khả năng tác động production.
4. Dependency kiến trúc cản trở thay đổi hoặc tạo coupling nghiêm trọng.
5. Vấn đề type safety/API misuse.
6. Maintainability và style theo batch.

Đây là thứ tự tham khảo; threat model, incident history và mức phơi nhiễm của hệ thống có thể thay đổi thứ tự.

### 13.1. Đánh giá một finding cụ thể

Với mỗi finding, hỏi:

- Có thể tái hiện hoặc xây witness không?
- Đường code có được gọi trong production không?
- Input có thể do bên ngoài kiểm soát không?
- Có guard, sanitizer hoặc contract nào bị analyzer bỏ qua không?
- Hậu quả có thể xảy ra là gì?
- Fix có ảnh hưởng API, dữ liệu hoặc transaction không?
- Có test đủ để xác minh sau sửa không?

### 13.2. Ước lượng chi phí sửa

Chi phí không chỉ là số dòng thay đổi. Một finding có thể cần:
- Refactor nhiều module.
- Migration schema.
- Thay đổi API public.
- Bổ sung test và observability.
- Phối hợp với team sở hữu dependency.
- Kế hoạch rollout hoặc compatibility.

Ghi ước lượng theo nhóm (nhỏ/vừa/lớn hoặc ngày công) và cập nhật sau pilot. Không giả định một finding = một commit nhỏ.

## 14. Khi nào nên bật gate bắt buộc?

Không phải rule nào cũng nên chặn merge ngay từ ngày đầu. Một rule có thể chuyển qua ba mức:

- **Observe:** chỉ xuất report, chưa ảnh hưởng build.
- **Advisory:** yêu cầu triage/review nhưng có thể không block.
- **Enforce:** finding mới vượt ngưỡng làm build/PR không đạt.

### 14.1. Tiêu chí chuyển sang enforce

Trước khi bật gate, cần có:

- Đặc tả rule rõ và có test fixture dương/âm.
- Tỷ lệ FP trên mẫu đã review nằm trong mức nhóm chấp nhận.
- Owner và quy trình xử lý finding.
- Scope và analysis completeness được kiểm chứng.
- Baseline ổn định nếu dùng new-code gate.
- Build có thể fail đúng nguyên nhân.
- PR required check thực sự ngăn merge theo policy.
- Cách xử lý exception/suppression hẹp và audit được.
- Tài liệu cho developer về cách đọc finding.

### 14.2. Không đặt ngưỡng chỉ để đạt mục tiêu dashboard

Nếu một nhóm yêu cầu “giảm 50% số warning trong tháng”, người phát triển có thể tăng threshold, suppress hàng loạt hoặc tắt rule. Chỉ số giảm nhưng chất lượng không chắc tăng.

Mục tiêu nên gắn với **số finding thật được sửa, rủi ro mới bị ngăn và thời gian triage**, đồng thời theo dõi thay đổi cấu hình để phát hiện giảm cảnh báo giả tạo.

## 15. Tổ chức ownership để cảnh báo có người xử lý

Một rule pack nên có người chịu trách nhiệm:

| Vai trò | Trách nhiệm |
| --- | --- |
| Rule owner | Đặc tả, config, fixture và thay đổi version |
| Module owner | Triage finding trong module |
| Security reviewer | Đánh giá source/sink, exploitability và accepted risk |
| CI/platform owner | Build task, report, required check, runner |
| Tech lead/architect | Quyết định boundary và ngoại lệ kiến trúc |
| Developer sửa lỗi | Refactor, test và cung cấp bằng chứng |

Với team nhỏ, một người có thể kiêm nhiều vai trò. Nhưng **trách nhiệm phải được chỉ rõ**, tránh finding nằm trong dashboard mà không ai nhận.

### 15.1. Định tuyến theo module và rule

- Gắn CODEOWNERS hoặc cơ chế routing phù hợp.
- Đưa rule ID vào ticket/PR.
- Tránh chỉ gửi một file report hàng nghìn dòng.
- Gom finding trùng root cause nhưng giữ liên kết tới từng vị trí.
- Có SLA triage theo severity/risk đã định nghĩa.

### 15.2. Không để suppression thay thế ownership

Một suppression cần có lý do, scope, owner và ngày review. Nếu cùng một rule bị suppress lặp lại ở nhiều module, có thể vấn đề nằm ở rule model hoặc kiến trúc, không phải từng developer riêng lẻ.

## 16. Xử lý false positive có hệ thống

False positive kéo giảm niềm tin. Cách xử lý tốt là xác định nguyên nhân và sửa ở tầng phù hợp.

### 16.1. Phân loại nguyên nhân

| Nguyên nhân | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Scope sai | Generated/test code bị quét như production | Điều chỉnh source scope |
| Symbol resolution thiếu | Không resolve framework API | Bổ sung classpath/model |
| Dataflow quá thô | Không hiểu guard hoặc alias | Cải thiện analysis hoặc giới hạn claim |
| Source/sink model sai | Coi input đã validate là tainted hoặc ngược lại | Sửa model và test |
| Contract không rõ | Nullness annotation không nhất quán | Chuẩn hóa contract |
| Rule quá rộng | Convention không phù hợp kiến trúc | Thu hẹp predicate |
| Finding duplicate | Một root cause tạo nhiều cảnh báo | Gom theo nguyên nhân, không xóa evidence |

### 16.2. Sửa rule trước khi thêm suppression diện rộng

Nếu một mẫu hợp lệ phổ biến bị báo, hãy:
1. Tạo fixture tối thiểu.
2. Ghi expected result.
3. Xác định model/logic gây finding.
4. Sửa rule hoặc cấu hình có căn cứ.
5. Chạy regression suite.
6. Kiểm tra một fixture vi phạm tương tự vẫn bị phát hiện.
7. Chỉ dùng suppression cho trường hợp cá biệt không thể mô hình hóa hợp lý.

### 16.3. False positive và accepted risk khác nhau

- **False positive:** kết luận vi phạm là sai theo đặc tả.
- **Accepted risk:** finding có thể đúng, nhưng có người có thẩm quyền chấp nhận tạm.
- **Inconclusive:** chưa đủ bằng chứng.
- **Suppressed:** policy không hiển thị hoặc không gate finding.

Đừng đổi nhãn để backlog nhỏ đi.

## 17. Xử lý false negative và lỗ hổng coverage

False negative thường khó nhìn thấy hơn vì không có finding để triage. Có thể phát hiện bằng:

- Regression fixture từ bug/incident đã biết.
- Canary violation trong sandbox.
- Review thủ công một mẫu code nằm trong scope.
- Kiểm tra rule trên các đường gián tiếp, alias và exceptional path.
- So sánh với một công cụ hoặc phương pháp khác.
- Theo dõi sự cố production có thể thuộc loại rule đang áp dụng.

### 17.1. Không suy từ zero findings thành zero defects

Một module không có finding có thể vì:
- Rule không match package/API.
- Analyzer bị skip.
- Source set không được import.
- Missing dependency hoặc timeout.
- Finding bị baseline/suppression.
- Mô hình chưa hiểu framework hoặc reflection.
- Module thực sự không có vi phạm thuộc tính đó.

Báo cáo cần ghi **analysis status**, scope và các giới hạn.

### 17.2. Kiểm thử canary có kiểm soát

Với rule architecture, có thể thêm một dependency bị cấm trong fixture. Với rule style, có thể dùng một import wildcard. Với rule nullness, tạo một đường thiếu guard trong fixture. Với security, chỉ dùng một fixture an toàn, không deploy được, theo source/sink model được phê duyệt.

Phải xác nhận:
- Analyzer phát hiện đúng rule/location.
- Build/CI fail nếu policy yêu cầu.
- Khi revert canary, kết quả trở lại bình thường.
- Canary không lọt vào artifact sản phẩm.

Một canary chỉ chứng minh rule/đường pipeline đã thử, không chứng minh toàn bộ rule pack.

## 18. Đưa rule vào IDE, Maven/Gradle và CI theo mức trưởng thành

### 18.1. IDE

Giai đoạn đầu:
- Chia sẻ cùng rule profile/version với CI.
- Hiển thị finding ngay tại file và dòng.
- Cho developer chạy analyzer trên module đang sửa.
- Hướng dẫn phân biệt finding mới, baseline và suppression.
- Không bắt IDE và CI dùng hai cấu hình khác nhau mà không giải thích.

IDE feedback sớm giúp giảm chi phí sửa; nhưng **CI vẫn là điểm xác minh tập trung** vì máy developer có thể thiếu module, profile hoặc dependency.

### 18.2. Maven

Các analyzer thường được tích hợp bằng plugin/goal hoặc compiler integration. Khi cấu hình:
- Xác định plugin và version.
- Chọn goal và phase phù hợp.
- Đảm bảo compile trước tool cần bytecode.
- Cấu hình source/test/generated scope.
- Pin ruleset và properties.
- Lưu report như build artifact.
- Xác nhận exit code theo policy.

Lệnh `mvn verify` chỉ chạy những goal được bind/được gọi theo cấu hình thực tế; không tự bật tất cả static analyzer.

### 18.3. Gradle

Cần xác định task analyzer:
- Đã được khai báo và cấu hình chưa?
- Có nằm trong task graph của CI command không?
- Có chạy trên đúng source set/module không?
- Có bị `onlyIf`, exclusion hoặc flag skip không?
- Có đúng dependency/bytecode của module không?

Kiểm tra task graph và log; đừng suy từ việc `gradle test` thành công rằng static analysis đã chạy.

### 18.4. CI và quality gate

Một rule pack có thể được chia thành:
- Job correctness/reliability.
- Job security.
- Job architecture.
- Job style/conventions.

Việc chia job tùy runtime và quản trị; điều quan trọng là **một nhóm nhiễu không được làm suy yếu nhóm rủi ro cao khác**.

Khi bật required check, thử cả:
- Finding mới đúng rule làm job fail.
- Job không chạy/incomplete theo policy.
- PR chỉ thay cấu hình analyzer.
- Revert finding và rerun sạch.
- Suppression ngoài scope không che finding khác.

## 19. Đo hiệu quả sau khi rollout

Không chỉ báo cáo số finding đã đóng. Một chương trình có ích cần đo cả **chất lượng, rủi ro, tốc độ và khả năng duy trì**.

### 19.1. Nhóm chỉ số đề xuất

| Nhóm | Chỉ số | Cách đọc |
| --- | --- | --- |
| Adoption | Module/rule pack đã bật | Biết phạm vi triển khai |
| Completeness | Module scan hoàn tất | Phân biệt pass với incomplete |
| Signal quality | Precision trên mẫu đã review | Biết mức nhiễu |
| Triage | Thời gian từ finding đến phân loại | Biết chi phí vận hành |
| Remediation | Thời gian từ confirmed đến fixed | Biết khả năng xử lý |
| Prevention | Số finding mới bị chặn trước merge | Biết gate có tác dụng |
| Debt | Backlog theo severity/age/owner | Biết nợ cũ |
| Regression | Finding tái xuất hiện sau fix | Đánh giá test và enforcement |
| Risk outcome | Sự cố/bug thuộc loại rule | Theo dõi xu hướng, không quy kết nhân quả vội |

### 19.2. Chỉ số cần có mẫu số

“Đã đóng 100 finding” không cho biết nhiều nếu không biết tổng backlog, mức độ và finding trùng. Tương tự:
- Precision cần số finding đã review.
- Tỷ lệ triage cần tổng finding trong scope.
- Tỷ lệ module hoàn tất cần danh sách module dự kiến.
- Tỷ lệ fix cần số finding confirmed được giao xử lý.

Ghi rõ thời gian đo, mẫu số, exclusions và cách phân loại.

### 19.3. Tránh metric tạo hành vi sai

Nếu thưởng theo số finding đóng, nhóm có thể chọn các finding dễ sửa và bỏ qua finding nguy hiểm. Nếu thưởng theo số cảnh báo giảm, có thể tắt rule.

Dùng một bộ chỉ số cân bằng: **rủi ro đã xử lý, lỗi mới bị ngăn, chất lượng signal, thời gian triage và độ đầy đủ phân tích**.

## 20. Lộ trình rollout gợi ý

Một lộ trình thực tế có thể chia thành năm giai đoạn. Thời lượng cụ thể phụ thuộc kích thước codebase và nguồn lực.

```mermaid
flowchart TD
    A["1. Inventory và chọn rủi ro"] --> B["2. Pilot trên module đại diện"]
    B --> C["3. Triage, tune và baseline"]
    C --> D["4. Gate lỗi mới có độ tin cậy cao"]
    D --> E["5. Mở rộng pack và coverage"]
    E --> F["Đo, review và lặp lại"]
    F --> A
```

### Giai đoạn 1 — Inventory và chọn rủi ro

- Liệt kê module, JDK, build system, framework và owner.
- Xác định luồng nghiệp vụ/tài sản quan trọng.
- Chọn nhóm rule có tác động và độ tin cậy phù hợp.
- Chốt cách đo và người triage.

### Giai đoạn 2 — Pilot

- Chọn module đại diện.
- Pin tool/config.
- Chạy observe mode.
- Review mẫu finding.
- Kiểm tra canary và completeness.
- Ghi chi phí runtime và triage.

### Giai đoạn 3 — Tune và baseline

- Sửa rule model hoặc scope khi có bằng chứng.
- Xử lý FP/duplicate.
- Ghi baseline finding cũ.
- Xác định accepted risk và owner.
- Giữ regression fixtures.

### Giai đoạn 4 — Enforce finding mới có độ tin cậy cao

- Chọn rule đã được test và triage ổn.
- Chặn finding mới theo severity/policy.
- Required check được bảo vệ.
- Có hướng dẫn developer và quy trình ngoại lệ.
- Theo dõi false green/incomplete.

### Giai đoạn 5 — Mở rộng có chủ đích

- Thêm module hoặc rule pack theo rủi ro.
- Chỉ tăng scope khi có owner và ngân sách xử lý.
- Đánh giá rule advanced riêng.
- Review baseline và suppression.
- Đo kết quả trước khi thêm nhóm tiếp theo.

Không cần chờ toàn bộ backlog cũ bằng 0 mới chặn lỗi mới. Nhưng cũng không nên tăng phạm vi chỉ để đạt một con số coverage nếu chất lượng triage chưa theo kịp.

## 21. Tình huống thực hành: chọn rule pack cho monolith Java cũ

Giả sử một monolith có:
- Module `web`, `order`, `payment`, `reporting`, `legacy-import`.
- Java 11, Maven nhiều module.
- Một số endpoint nhận dữ liệu từ bên ngoài.
- JDBC/JPA, file import và scheduled jobs.
- 12 năm lịch sử, nhiều test thiếu và một số module ít owner.

### 21.1. Danh sách ứng viên

| Ứng viên | Tác động | Độ tin cậy dự kiến | Khả năng sửa | Quyết định pilot |
| --- | --- | --- | --- | --- |
| Direct SQL string construction | Cao | Trung bình/cao nếu scope rõ | Trung bình | Pilot security trên `web` và `order` |
| Resource leak ở import | Cao | Cao với path đơn giản, cần xem ownership | Trung bình | Pilot `legacy-import` |
| Null dereference | Trung bình/cao | Tùy nullness model | Trung bình/thấp | Observe trên `payment` |
| Dependency cycles | Trung bình | Cao nếu package boundary rõ | Trung bình | Pilot `order`/`payment` |
| Naming convention | Thấp | Cao | Cao/auto-fix | Chưa gate ngay |
| Complexity threshold | Thấp/trung bình | Metric rõ nhưng FP về ý nghĩa maintainability | Thấp/trung bình | Báo cáo trước, chưa block |
| Taint interprocedural toàn repo | Cao | Chưa rõ | Thấp nếu thiếu model | Không bật gate toàn repo ngay |

### 21.2. Quyết định triển khai

Bước đầu có thể chọn:
- Resource lifecycle cho `legacy-import`.
- Architecture dependency giữa `order` và `payment`.
- Security source-to-sink trên endpoint/SQL path đã xác định.
- Nullness advisory trên `payment` để hiểu chất lượng annotation và noise.

Style và complexity được giữ ở report-only hoặc xử lý theo batch. Taint toàn repo cần pilot riêng sau khi có source/sink model và người review.

### 21.3. Tiêu chí sau pilot

- Mỗi finding được phân loại, không chỉ đếm.
- Các ca positive/negative của rule pass đúng.
- CI scan hoàn tất trên module đã cam kết.
- Finding security có path và context đủ để review.
- Có owner cho backlog.
- Đã kiểm chứng một canary fail và một lần revert pass.
- Có ước lượng thời gian sửa và regression test cần thiết.

Nếu một rule có nhiều FP do framework chưa được mô hình hóa, đừng mở rộng sang toàn repo. Hãy bổ sung model hoặc thu hẹp claim, sau đó chạy lại pilot.

## 22. Quản lý thay đổi rule pack theo phiên bản

Rule pack là một phần của build contract. Khi thay đổi:
- Lưu cấu hình trong version control.
- Pin tool version và JDK tương ứng.
- Ghi changelog: rule thêm/bỏ/đổi severity.
- Chạy fixture suite trước khi rollout.
- So sánh report trên cùng revision để biết finding thay đổi vì code hay vì config.
- Xem lại baseline fingerprint.
- Thông báo owner bị ảnh hưởng.

### 22.1. Nâng version tool có thể đổi kết quả

Một version mới có thể:
- Thêm rule.
- Sửa detector.
- Thay parser hoặc bytecode support.
- Đổi severity/message.
- Cải thiện false positive.
- Tạo thêm finding hoặc làm finding cũ biến mất.

Không nên vừa nâng tool, vừa đổi profile, vừa refactor code trong cùng một thay đổi lớn nếu cần biết nguyên nhân kết quả khác nhau.

### 22.2. Đánh giá diff của report

Dùng cùng commit source và chạy hai cấu hình cũ/mới. Phân loại:
- Finding mới do rule mới.
- Finding mới do detector cải thiện.
- Finding biến mất do fix.
- Finding biến mất do rule bị loại/đổi scope.
- Finding đổi fingerprint do rename/refactor.

Report diff cần được review như một phần của nâng cấp analyzer.

## 23. Khi nào nên hoãn một nhóm rule?

Hoãn không có nghĩa là bỏ qua vĩnh viễn. Có thể hoãn khi:

- Chưa có owner để triage.
- Tool không phân tích được framework quan trọng.
- Classpath/build không tái lập.
- FP quá cao và chưa biết cách giảm.
- Fix đòi hỏi migration rộng chưa được lên kế hoạch.
- Rule không có fixture hoặc không giải thích được finding.
- Analyzer chạy không ổn định hoặc thường xuyên incomplete.
- Gate chưa thể ngăn merge theo đúng policy.
- Chưa xác định được nguồn dữ liệu/sink hoặc threat model.

Mỗi quyết định hoãn nên có:
- Lý do.
- Rủi ro còn lại.
- Phạm vi bị ảnh hưởng.
- Người chịu trách nhiệm.
- Điều kiện để mở lại.
- Ngày hoặc sự kiện review.

Không biến “hoãn” thành một suppression vô thời hạn không ai theo dõi.

## 24. Bài tập thực hành có lời giải

### Bài 1 — Chọn giữa nhiều rule

Một dự án có 3.000 cảnh báo naming, 14 cảnh báo resource leak có path rõ và 2 cảnh báo SQL injection trên endpoint public.

**Yêu cầu:** đề xuất thứ tự triage.

**Gợi ý đáp án:** xác minh hai finding SQL injection trước vì tác động và exposure có thể cao; sau đó resource leak với bằng chứng path; naming có thể xử lý batch/auto-fix. Cần xem severity, exploitability, production reachability và owner trước khi kết luận cuối.

### Bài 2 — Coverage tăng nhưng giá trị giảm

Sau khi bật thêm 200 rule, số module được scan tăng từ 60% lên 100%, nhưng CI tạo hàng nghìn cảnh báo trùng.

**Yêu cầu:** nên làm gì trước khi bật gate?

**Gợi ý đáp án:** phân nhóm theo rule/root cause, review mẫu FP/duplicate, kiểm tra scope và completeness, tách rule pack, tune model và đo chi phí triage. Chưa gate toàn bộ dựa trên số lượng rule mới.

### Bài 3 — Rule có impact cao nhưng confidence thấp

Taint analyzer báo đường dữ liệu từ request tới SQL nhưng thiếu model cho một helper validation nội bộ.

**Yêu cầu:** có nên bỏ rule hoặc gate ngay không?

**Gợi ý đáp án:** giữ advisory/pilot, xác minh helper và source/sink semantics, bổ sung model/fixture. Impact cao cần điều tra, nhưng confidence thấp không phù hợp để chặn merge rộng nếu chưa có bằng chứng.

### Bài 4 — Rule style có confidence cao

Checkstyle báo wildcard import trên nhiều module, quick-fix thay bằng import cụ thể và test compile pass.

**Yêu cầu:** có thể bật gate ngay không?

**Gợi ý đáp án:** có thể là ứng viên tốt sau khi xác minh config/scope, xử lý baseline và thử canary end-to-end. Nhưng cần xác định quy ước import của nhóm và generated/test source có nằm trong scope không.

### Bài 5 — Baseline tăng sau nâng version

Nâng SpotBugs làm finding tăng 20%. Team định refreeze toàn bộ để build xanh.

**Yêu cầu:** cần review gì?

**Gợi ý đáp án:** chạy version cũ/mới trên cùng revision, xác định rule/finding mới, kiểm tra FP/FN và mức rủi ro, review baseline diff, không tự động chấp nhận mọi finding. Nếu finding mới là lỗi thật, xử lý hoặc lập accepted risk có owner.

### Bài 6 — Không có owner

Một module legacy không còn maintainer, analyzer tìm nhiều finding correctness.

**Yêu cầu:** có nên bật gate cho module đó?

**Gợi ý đáp án:** chưa nên chặn merge nếu không có người triage/fix và có thể làm team khác không phát triển được. Cần chỉ định owner, xác định rủi ro, ưu tiên finding nghiêm trọng và lập kế hoạch quản trị; có thể giữ report-only trong lúc đó.

### Bài 7 — Finding trùng lặp

Một source-to-sink path tạo 40 finding ở 40 call site nhưng cùng một helper unsafe.

**Yêu cầu:** đo backlog như thế nào?

**Gợi ý đáp án:** giữ evidence từng call site nhưng gom root cause thành nhóm remediation, ghi số path/call site bị ảnh hưởng và owner helper. Đừng đếm như 40 lỗi độc lập nếu một sửa đổi có thể giải quyết cùng nguyên nhân.

### Bài 8 — Zero finding

Một module được scan và có zero finding.

**Yêu cầu:** có thể tuyên bố module không có lỗi thuộc nhóm rule không?

**Gợi ý đáp án:** chỉ có thể nói không có finding theo rule/scope/version đã chạy hoàn tất. Cần kiểm tra rule enabled, module coverage, exclusions, missing dependencies, timeout, baseline và canary. Không suy ra zero defects.

### Bài 9 — Security gate và style gate

Style warning làm CI fail hàng loạt, nhóm muốn tắt toàn bộ static analysis, gồm security rules.

**Yêu cầu:** giải pháp cấu hình nào tốt hơn?

**Gợi ý đáp án:** tách rule pack/job/threshold để style được xử lý riêng; giữ security gate đã được xác minh. Không để noise của một nhóm làm suy yếu nhóm rủi ro cao khác.

### Bài 10 — Chọn pilot đại diện

Nhóm chọn module dễ build nhất nhưng module này không có database, file hoặc framework annotation như phần còn lại.

**Yêu cầu:** giới hạn của kết luận pilot là gì?

**Gợi ý đáp án:** pilot chỉ chứng minh analyzer chạy trong module đơn giản đó. Không suy rộng source/sink, resource, classpath hoặc framework model sang các module khác. Chọn thêm module đại diện và ghi rõ coverage chưa có.

### Bài 11 — Severity cao nhưng đường không reachable

Rule báo critical ở một method không có caller production đã biết.

**Yêu cầu:** có nên hạ severity?

**Gợi ý đáp án:** chưa vội hạ. Phân biệt impact tiềm năng với reachability; xem reflection, framework entrypoint, plugin và public API. Có thể đánh dấu inconclusive hoặc accepted risk có bằng chứng, nhưng không đổi logic detector chỉ để hết cảnh báo.

### Bài 12 — Gate lỗi khi scanner incomplete

CI job xanh vì wrapper script bỏ qua exit code scanner timeout.

**Yêu cầu:** điều gì cần sửa?

**Gợi ý đáp án:** propagate lỗi/analysis status, phân biệt incomplete với zero findings, áp dụng fail/approval theo policy và thêm canary lỗi scanner trong sandbox. Gate không được coi timeout là pass.

### Bài 13 — Rule mới làm finding biến mất

Một rule bị xóa khỏi profile nhưng dashboard tổng finding giảm 30%.

**Yêu cầu:** metric nào ngăn diễn giải sai?

**Gợi ý đáp án:** theo dõi số rule enabled, rule change log, scope, report diff trên cùng revision, findings theo rule và lý do loại bỏ. Giảm finding do bỏ rule không phải remediation.

### Bài 14 — Ưu tiên theo chi phí sửa

Một finding architecture cycle cần refactor lớn; một null dereference có thể sửa nhỏ nhưng ở đường hiếm.

**Yêu cầu:** có nên luôn chọn finding sửa rẻ hơn?

**Gợi ý đáp án:** chi phí là một tiêu chí, không phải tiêu chí duy nhất. Xem impact, reachability, xác suất, owner, regression risk và lợi ích dài hạn. Có thể xử lý null issue sớm trong khi lập kế hoạch cycle refactor.

## 25. Checklist chọn nhóm rule cho dự án legacy

- [ ] Đã lập danh sách module, Java version, build system, framework và owner.
- [ ] Đã xác định luồng nghiệp vụ/tài sản có rủi ro cao.
- [ ] Mỗi nhóm rule có thuộc tính rõ, không chỉ tên công cụ.
- [ ] Biết analyzer dùng source, AST, bytecode, CFG, dataflow hay taint.
- [ ] Đã kiểm tra rule có hỗ trợ framework, annotation và generated code liên quan.
- [ ] Có ước lượng impact, confidence, noise, fixability và adoption cost.
- [ ] Chọn pilot đại diện, có owner và có thể tái lập build.
- [ ] Chạy observe mode trước khi enforce.
- [ ] Review finding theo true positive, false positive, duplicate, accepted risk, inconclusive.
- [ ] Precision/recall nếu báo cáo có mẫu và ground truth rõ.
- [ ] Baseline có revision, scope, owner và chính sách cập nhật.
- [ ] Không để style noise làm tắt security/correctness gate.
- [ ] Có regression fixture và canary cho rule quan trọng.
- [ ] Analysis incomplete không được xem như zero findings.
- [ ] CI thực sự chạy đúng task, đúng module, đúng config và propagate exit code.
- [ ] Required check đã được kiểm chứng nếu policy tuyên bố chặn merge.
- [ ] Có người xử lý finding và SLA triage phù hợp.
- [ ] Có metric cân bằng giữa adoption, signal quality, remediation và risk outcome.
- [ ] Mỗi nhóm bị hoãn có lý do, owner và điều kiện review lại.
- [ ] Mở rộng coverage theo kết quả pilot, không theo mục tiêu số lượng rule.

## 26. Tổng kết

1. **Chọn rule theo rủi ro và khả năng hành động, không theo số lượng rule hoặc coverage đơn thuần.** Một nhóm nhỏ, tin cậy và có owner thường tạo giá trị sớm hơn một profile lớn đầy nhiễu.
2. **Lập inventory trước khi bật:** biết thuộc tính, mô hình phân tích, scope, confidence, noise, fixability và chi phí vận hành của từng rule pack.
3. **Tách impact khỏi confidence.** Finding tác động cao nhưng chưa đủ bằng chứng cần được điều tra trong pilot, không bị bỏ qua và cũng không nhất thiết chặn merge rộng ngay.
4. **Chạy observe/pilot trước enforce.** Chọn module đại diện, review FP/FN, kiểm tra completeness và đo chi phí triage.
5. **Baseline chỉ ghi nhận nợ cũ.** Nó không chứng minh finding an toàn; cập nhật phải có owner và review.
6. **Tách rule pack và ngưỡng.** Style, architecture, correctness, reliability và security có chi phí nhiễu, mức tác động và owner khác nhau.
7. **Gate chỉ nên chặn khi detector, scope, build status và required check đã được kiểm chứng.** Incomplete analysis không phải zero findings.
8. **Đo kết quả bằng rủi ro được xử lý, lỗi mới bị ngăn, chất lượng signal và thời gian xử lý**, không chỉ số cảnh báo đã đóng.
9. **Mở rộng theo bằng chứng.** Mỗi lần thêm module hoặc nhóm rule cần có lý do, pilot, owner, tiêu chí thành công và cách quay lại nếu nhiễu tăng.

Câu hỏi hữu ích nhất trước khi bật thêm một nhóm luật là: **“Nhóm này bảo vệ tài sản nào, analyzer có đủ bằng chứng để nhận diện trong codebase của chúng ta không, ai sẽ xử lý finding và chúng ta sẽ biết nó thực sự giảm rủi ro bằng cách nào?”**. Khi trả lời được, việc tăng độ bao phủ trở thành một quyết định có mục tiêu và có thể duy trì, thay vì một cuộc chạy đua bật thêm rule.
