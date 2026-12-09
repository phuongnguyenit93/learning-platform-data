# Phân biệt lỗi đặc tả, lỗi dữ liệu, lỗi công cụ và giả định sai

Khi một chương trình khai báo trả kết quả không mong muốn, nguyên nhân không nhất thiết nằm ở câu truy vấn hoặc đoạn cấu hình vừa viết. Kết quả có thể sai vì yêu cầu nghiệp vụ được mô tả thiếu hoặc mâu thuẫn; dữ liệu đầu vào sai, thiếu hoặc đã lỗi thời; engine, compiler hay công cụ thực thi gặp lỗi; hoặc người thiết kế dựa vào một giả định không đúng về kiểu dữ liệu, thứ tự, tính thuần, thời gian hay trạng thái hệ thống.

Bốn nhóm nguyên nhân này thường tạo ra triệu chứng giống nhau. Một truy vấn SQL không trả về đơn hàng có thể do điều kiện lọc sai, cột chứa NULL, collation khác dự kiến, hoặc database đang đọc replica chưa cập nhật. Một Java Stream bỏ mất phần tử có thể do predicate sai, nguồn dữ liệu thiếu, thao tác dùng chung state không an toàn, hoặc giả định sai rằng parallel stream giữ thứ tự hoàn tất. Một constraint solver báo không có nghiệm có thể do yêu cầu thật sự mâu thuẫn, dữ liệu đầu vào nằm ngoài miền cho phép, mô hình hóa sai đơn vị, hoặc giới hạn thời gian bị hiểu nhầm thành infeasible.

Gỡ lỗi hiệu quả bắt đầu từ việc xác định điều gì đã quan sát được, điều gì được kỳ vọng và bằng chứng nào phân biệt được các giả thuyết. Bài viết trình bày cách phân loại bốn nguồn lỗi, xây dựng quy trình điều tra theo từng lớp của hệ thống khai báo, dùng log/metric/trace/plan để quan sát engine, thu nhỏ ví dụ tái hiện và ghi lại kết luận có thể kiểm chứng.

## 1. Bốn nhóm nguyên nhân cần phân biệt

Ta dùng bốn nhóm để định hướng điều tra:

| Nhóm | Bản chất | Câu hỏi chẩn đoán |
|---|---|---|
| Lỗi đặc tả (specification error) | Điều kiện, quy tắc hoặc kết quả mong muốn được mô tả sai, thiếu hoặc mâu thuẫn | Hệ thống đang thực hiện đúng điều được viết, nhưng điều được viết có đúng ý nghiệp vụ không? |
| Lỗi dữ liệu (data error) | Input sai, thiếu, trùng, lỗi thời, sai kiểu hoặc không thỏa hợp đồng dữ liệu | Engine có nhận đúng dữ liệu và đúng phiên bản dữ liệu không? |
| Lỗi công cụ (tool/engine error) | Parser, compiler, optimizer, runtime, connector, database hoặc cấu hình công cụ hoạt động sai | Với cùng đặc tả và cùng input, công cụ có thực thi đúng semantics đã cam kết không? |
| Giả định sai (false assumption) | Một tiền đề ngầm về kiểu, thứ tự, thời gian, trạng thái hoặc tác dụng phụ không đúng | Ta đang tin điều gì mà chưa có bằng chứng hoặc hợp đồng bảo đảm? |

### 1.1. Phân loại nguyên nhân, không phân loại triệu chứng

Thông báo timeout, no rows returned, unsatisfied hay NullPointerException là triệu chứng. Nó chưa đủ để kết luận nhóm lỗi. Ví dụ, timeout có thể do công cụ chậm, dữ liệu lớn bất thường, đặc tả tạo truy vấn không chọn lọc hoặc giả định sai về cardinality.

### 1.2. Một sự cố có thể có nhiều nguyên nhân

Một cột được cho là NOT NULL nhưng lại chứa NULL có thể là lỗi dữ liệu. Nếu optimizer dựa vào metadata NOT NULL sai và loại bỏ một nhánh kiểm tra, còn có lỗi công cụ hoặc hợp đồng metadata. Nếu nhóm phát triển chỉ “biết” cột không null mà schema không bảo đảm điều đó, còn có giả định sai.

Đừng ép mọi sự cố vào đúng một nhãn quá sớm. Ghi nhận nguyên nhân trực tiếp, điều kiện góp phần và cơ chế khiến lỗi lọt qua kiểm soát.

## 2. Bắt đầu bằng expected và actual

Trước khi đọc code hoặc sửa query, hãy viết rõ:

- **Expected:** kết quả nào phải xuất hiện theo yêu cầu?
- **Actual:** kết quả thực tế là gì?
- **Input:** dữ liệu, schema, cấu hình và context nào đã được dùng?
- **Execution:** engine, phiên bản, optimizer pass và execution mode nào đã chạy?
- **Observation:** kết quả được quan sát ở log, database, API, dashboard hay trạng thái nào?

Ví dụ:

~~~text
Expected:
Đơn hàng READY có total > 0 được đưa vào danh sách xử lý.

Actual:
Đơn hàng O-1042 không xuất hiện.

Input evidence:
O-1042 có status = READY, total = 250000.

Execution evidence:
Query chạy trên read replica, lúc 10:04 UTC, phiên bản service 3.8.

Observation:
Query trả 0 hàng cho order_id O-1042.
~~~

Mô tả này giúp tránh sửa một biểu thức khi chưa biết dữ liệu có thực sự đi vào engine hay không.

### 2.1. Expected phải đến từ hợp đồng có thẩm quyền

Nếu hai tài liệu nghiệp vụ mô tả quy tắc khác nhau, đừng tự chọn tài liệu thuận tiện. Xác định owner của quy tắc, phiên bản hợp đồng và thời điểm hiệu lực. “Tôi nghĩ hệ thống phải làm vậy” không phải oracle đủ mạnh.

### 2.2. Actual cần được đo tại đúng ranh giới

Một dashboard có thể làm mới chậm; API có thể cache; database có thể đọc replica. Hãy kiểm tra kết quả ngay tại ranh giới mà lỗi được cho là xảy ra, đồng thời ghi lại các lớp trung gian.

## 3. Lỗi đặc tả: hệ thống làm đúng câu lệnh nhưng sai ý định

Lỗi đặc tả xuất hiện khi biểu thức khai báo không phản ánh đúng yêu cầu nghiệp vụ hoặc hợp đồng kỹ thuật.

Các dạng thường gặp:

- điều kiện thiếu hoặc thừa;
- dùng AND thay vì OR hoặc ngược lại;
- nhầm > với >=;
- quên trường hợp NULL;
- nhầm inclusive/exclusive boundary;
- nhầm đơn vị, currency hoặc timezone;
- bỏ sót duplicate hoặc thứ tự;
- quy tắc ưu tiên chưa được định nghĩa;
- các constraint mâu thuẫn;
- desired state được mô tả không đầy đủ.

### 3.1. Ví dụ: sai dấu biên

Yêu cầu là đơn hàng có tổng tiền từ 100.000 trở lên được xét duyệt. Đặc tả viết:

~~~sql
WHERE total > 100000
~~~

Đơn hàng đúng bằng 100.000 bị loại. Database có thể thực thi chính xác query; lỗi nằm ở đặc tả dùng > thay vì >=.

### 3.2. Ví dụ: nhầm AND và OR

Yêu cầu: đơn hàng được xử lý nếu khách hàng VIP hoặc có coupon hợp lệ. Đặc tả:

~~~text
isVip AND hasValidCoupon
~~~

đòi hỏi cả hai điều kiện cùng đúng. Nếu yêu cầu thực sự là một trong hai, biểu thức đúng là OR. Đây là lỗi logic của specification, không phải lỗi optimizer.

### 3.3. Ví dụ: đặc tả thiếu chính sách NULL

Yêu cầu nói “chỉ lấy đơn đã xác nhận”, nhưng không định nghĩa status NULL là chưa xác nhận, không xác định hay lỗi dữ liệu. SQL status = 'CONFIRMED' loại hàng NULL vì điều kiện là UNKNOWN. Hành vi đó phù hợp với SQL nhưng có thể chưa giải quyết câu hỏi nghiệp vụ.

### 3.4. Ví dụ: đặc tả mâu thuẫn

~~~text
quantity >= 1
quantity <= 0
~~~

Không có giá trị quantity nào thỏa cả hai điều kiện. Solver báo infeasible có thể đang phản ánh chính xác một đặc tả mâu thuẫn.

### 3.5. Cách xác nhận lỗi đặc tả

1. Viết lại yêu cầu bằng câu nghiệp vụ độc lập với ngôn ngữ truy vấn.
2. Tạo ví dụ nhỏ ở các ranh giới.
3. Tính expected result bằng tay hoặc bằng bảng quyết định đã được duyệt.
4. So sánh điều kiện nghiệp vụ với AST/query/config thực tế.
5. Xác nhận lại với owner khi câu chữ còn nhiều cách hiểu.

Không sửa đặc tả chỉ để khớp output hiện tại. Cần chứng minh output nào mới là đúng theo hợp đồng.

## 4. Lỗi dữ liệu: đặc tả đúng nhưng input không đáp ứng hợp đồng

Dữ liệu có thể sai theo nhiều cách:

- thiếu bản ghi hoặc thiếu field;
- NULL ở nơi được giả định là bắt buộc;
- duplicate key hoặc duplicate event;
- giá trị ngoài miền hợp lệ;
- encoding hoặc normalization không đồng nhất;
- timestamp sai timezone hoặc clock lệch;
- đơn vị không nhất quán;
- dữ liệu cũ hoặc replica chưa đồng bộ;
- schema drift giữa producer và consumer;
- event đến trễ hoặc sai thứ tự.

### 4.1. Kiểm tra dữ liệu tại nguồn và sau biến đổi

Đừng chỉ nhìn dữ liệu ở bảng cuối. Hãy xác định:

1. Producer đã phát gì?
2. Ingestion đã nhận gì?
3. Parser/schema đã chuyển đổi ra sao?
4. Transformation có loại hoặc đổi dữ liệu không?
5. Sink đã ghi gì?

Nếu số lượng giảm từ 10.000 event xuống 9.800, cần biết ở bước nào 200 event biến mất và lý do tương ứng.

### 4.2. Kiểm tra chất lượng dữ liệu bằng invariant

Ví dụ:

~~~sql
SELECT COUNT(*) AS invalid_count
FROM orders
WHERE order_id IS NULL
   OR total < 0
   OR status NOT IN ('READY', 'PENDING', 'CANCELLED');
~~~

Query này chỉ minh họa kiểm tra. Nếu status có thể NULL, điều kiện NOT IN không tự bắt được mọi hàng NULL vì SQL dùng UNKNOWN; cần thêm status IS NULL nếu đó là trường hợp cần đếm.

### 4.3. Đối chiếu count và key

Các phép kiểm tra hữu ích:

- count theo partition hoặc khoảng thời gian;
- distinct key count;
- số NULL theo field;
- duplicate theo business key;
- min/max timestamp;
- số bản ghi bị reject;
- số bản ghi ở dead-letter queue;
- checksum hoặc aggregate theo batch.

Một tổng count bằng nhau không chứng minh dữ liệu giống nhau. Có thể mất một bản ghi và nhân đôi một bản ghi khác. Kết hợp count với key, checksum và phân bố giá trị.

### 4.4. Phân biệt dữ liệu sai với dữ liệu đến muộn

Một event chưa xuất hiện tại thời điểm truy vấn có thể chưa đến chứ không phải bị mất. Với hệ thống streaming, phải kiểm tra event time, ingestion time, watermark và allowed lateness trước khi kết luận data loss.

## 5. Lỗi công cụ: parser, compiler, optimizer và runtime

Lỗi công cụ xảy ra khi thành phần kỹ thuật không thực hiện đúng hợp đồng của nó.

Ví dụ:

- parser từ chối cú pháp hợp lệ;
- compiler sinh biểu thức sai;
- optimizer áp dụng rewrite không tương đương;
- runtime xử lý song song sai;
- connector bỏ mất field;
- database engine trả kết quả sai do bug;
- schema registry trả schema version không đúng;
- tool dùng cấu hình hoặc phiên bản khác với dự kiến.

### 5.1. Tách lỗi ứng dụng khỏi lỗi engine

Hãy tạo ví dụ nhỏ nhất có thể chạy độc lập. Nếu query sai trên production nhưng đúng trên fixture nhỏ, cần so sánh schema, data, config và execution plan. Nếu cùng query, cùng input snapshot và cùng context cho kết quả khác giữa optimized và unoptimized execution, nghi vấn optimizer tăng lên.

### 5.2. Kiểm tra phiên bản và cấu hình

Ghi lại:

- application build/version;
- database/engine version;
- driver và connector version;
- optimizer flags;
- SQL dialect hoặc DSL version;
- schema version;
- timezone/locale;
- execution mode (sequential/parallel, batch/stream).

Một bug đã được sửa ở phiên bản mới vẫn có thể xuất hiện nếu môi trường đang chạy binary cũ.

### 5.3. Tái hiện bằng đường thực thi đơn giản hơn

Nếu nghi optimizer:

- chạy cùng biểu thức với optimization tắt nếu engine hỗ trợ;
- so sánh execution plan;
- loại từng rewrite pass;
- dùng reference evaluator;
- giảm query còn một phép biến đổi nghi vấn.

Nếu hai đường thực thi khác nhau trên cùng input và semantics, đó là bằng chứng mạnh cho lỗi compiler/optimizer.

### 5.4. Phân biệt lỗi công cụ với giới hạn được thiết kế

Timeout, memory limit, unsupported operator hoặc rate limit có thể là hành vi đúng theo cấu hình. Chỉ gọi là bug khi công cụ vi phạm hợp đồng hoặc tài liệu cam kết. Nếu yêu cầu vượt giới hạn được thiết kế, vấn đề có thể nằm ở đặc tả, sizing hoặc giả định.

## 6. Giả định sai: tiền đề ngầm không được bảo đảm

Giả định sai thường khó phát hiện nhất vì nó không nằm rõ trong query hoặc code.

Ví dụ:

- “Field này không bao giờ NULL.”
- “Hai predicate có thể đổi thứ tự vì chúng chỉ là Boolean.”
- “Stream luôn xử lý tuần tự.”
- “Event đến đúng thứ tự.”
- “Database đọc ngay dữ liệu vừa ghi.”
- “Một key chỉ có một event.”
- “Function này không có side effect.”
- “Solver luôn trả cùng một nghiệm.”
- “Desired state đã gửi nghĩa là hệ thống đã hội tụ.”
- “Timezone của máy chạy giống timezone nghiệp vụ.”

### 6.1. Giả định về tính thuần

Một hàm được dùng trong map/filter hoặc optimizer rewrite có thể đọc clock, random, database hoặc sửa state. Khi đó, số lần gọi và thứ tự đánh giá có thể ảnh hưởng kết quả.

Hãy xác định function volatility/purity trong metadata hoặc API. Không suy ra tính thuần chỉ từ tên hàm.

### 6.2. Giả định về thứ tự

SQL không bảo đảm thứ tự hàng nếu thiếu ORDER BY. Parallel stream không bảo đảm thứ tự hoàn tất tác vụ. Broker có thể bảo đảm thứ tự trong partition nhưng không bảo đảm thứ tự toàn cục.

Nếu thứ tự có ý nghĩa, hãy đưa nó vào hợp đồng và kiểm tra tại đúng ranh giới.

### 6.3. Giả định về tính nhất quán

Một write thành công không đồng nghĩa mọi read replica đã nhìn thấy dữ liệu. Cache có thể giữ giá trị cũ. Một desired-state controller có thể cần nhiều vòng reconcile trước khi trạng thái thực tế đạt trạng thái mong muốn.

Hãy xác định consistency model, thời gian hội tụ và nguồn trạng thái có thẩm quyền.

### 6.4. Biến giả định thành điều kiện kiểm tra được

Nếu một phép tối ưu cần field NOT NULL, kiểm tra schema metadata. Nếu pipeline cần event theo thứ tự, kiểm tra partitioning/sequence. Nếu một hàm phải thuần, thiết kế interface không cho phép effect hoặc test số lần gọi. Giả định được biểu diễn thành contract sẽ dễ kiểm chứng hơn giả định chỉ tồn tại trong đầu người viết.

## 7. Bảng quyết định chẩn đoán ban đầu

| Quan sát | Giả thuyết cần kiểm tra trước | Bằng chứng hữu ích |
|---|---|---|
| Kết quả luôn sai theo cùng một cách | Đặc tả hoặc mapping sai | Business examples, AST, query, expected table |
| Chỉ một số bản ghi sai | Dữ liệu biên hoặc giả định về NULL/type | Raw input, schema, rejected records |
| Kết quả khác giữa optimized và unoptimized | Optimizer/compiler hoặc assumption bị vi phạm | Same snapshot, plans, rewrite trace |
| Chỉ sai khi chạy song song | Race, shared mutable state hoặc order assumption | Thread trace, deterministic replay |
| Sai sau deploy hoặc upgrade | Version/config/schema drift | Build id, engine version, config diff |
| Chỉ sai trong một khoảng thời gian | Timezone, clock, watermark hoặc stale replica | Timestamp, clock offset, watermark, lag |
| Solver báo infeasible | Constraint mâu thuẫn hoặc dữ liệu ngoài miền | Constraint set, input bounds, unsat core |
| Desired state chưa thành actual state | Reconcile chưa hội tụ hoặc công cụ/permission lỗi | Desired/observed diff, controller events |

Bảng này giúp chọn bước điều tra tiếp theo, không thay thế việc xác minh nguyên nhân.

## 8. Quy trình điều tra theo bằng chứng

Một quy trình có thể lặp lại:

1. Ghi expected, actual và mức ảnh hưởng.
2. Chụp lại input snapshot, schema, cấu hình và phiên bản công cụ.
3. Xác định ranh giới đầu tiên mà dữ liệu hoặc kết quả lệch khỏi kỳ vọng.
4. Kiểm tra đặc tả độc lập với implementation.
5. Kiểm tra chất lượng và lineage dữ liệu.
6. Tắt hoặc cô lập optimizer/tool path nếu có thể.
7. Liệt kê giả định ngầm và tìm bằng chứng xác nhận/phủ định.
8. Thu nhỏ ví dụ để tái hiện ổn định.
9. Phân loại nguyên nhân trực tiếp và nguyên nhân góp phần.
10. Sửa ở đúng lớp, thêm regression test và xác minh lại.

~~~mermaid
flowchart TD
    A["Unexpected result"] --> B["Capture expected / actual / context"]
    B --> C["Find first boundary where output diverges"]
    C --> D{"Specification matches business contract?"}
    D -->|"No"| S["Specification error"]
    D -->|"Yes"| E{"Input data satisfies schema and invariants?"}
    E -->|"No"| DATA["Data error"]
    E -->|"Yes"| F{"Same input differs across tool paths or versions?"}
    F -->|"Yes"| TOOL["Tool / engine error"]
    F -->|"No"| G["List and test hidden assumptions"]
    G --> H{"An assumption is false?"}
    H -->|"Yes"| ASSUME["False assumption"]
    H -->|"No"| I["Expand evidence; inspect interacting causes"]
    S --> J["Fix contract and add regression case"]
    DATA --> J
    TOOL --> J
    ASSUME --> J
    I --> C
~~~

### 8.1. Tìm ranh giới đầu tiên bị lệch

Giả sử nguồn có 1.000 event, parser nhận 1.000, filter còn 820, sink ghi 818. Sự cố có thể nằm ở filter hoặc sink. Đo count và key set tại từng boundary giúp khoanh vùng. Chỉ kiểm tra tổng cuối cùng sẽ không chỉ ra nơi mất hai event.

### 8.2. Giữ context không đổi khi so sánh

Hai lần chạy phải dùng cùng dữ liệu, cùng clock, cùng timezone, cùng config và cùng schema version. Nếu không, khác biệt có thể đến từ context chứ không phải thay đổi đang điều tra.

## 9. Gỡ lỗi đặc tả bằng ví dụ và bảng quyết định

Đặc tả khai báo thường cô đọng, nên một toán tử hoặc điều kiện nhỏ có thể thay đổi nhiều trường hợp.

### 9.1. Viết decision table

Ví dụ chính sách chấp nhận đơn hàng:

| VIP | Coupon hợp lệ | Kết quả |
|---|---|---|
| false | false | Từ chối |
| true | false | Chấp nhận |
| false | true | Chấp nhận |
| true | true | Chấp nhận |

Từ bảng này, điều kiện là:

~~~text
isVip OR hasValidCoupon
~~~

Nếu có trường hợp cả hai đúng nhưng chỉ một ưu đãi được áp dụng, cần thêm chính sách chọn ưu đãi. Điều kiện chấp nhận và chiến lược lựa chọn là hai phần đặc tả khác nhau.

### 9.2. Kiểm tra biên

Với ngưỡng total >= 100000, test ít nhất:

- 99.999;
- 100.000;
- 100.001;
- NULL nếu field có thể nullable.

Với khoảng thời gian nửa mở [start, end), kiểm tra event đúng tại start, ngay trước end và đúng tại end.

### 9.3. Kiểm tra mâu thuẫn

Với constraint, thử tìm một assignment thỏa mọi điều kiện bằng cách liệt kê miền nhỏ hoặc dùng solver đơn giản độc lập. Nếu không có nghiệm, xác định constraint nào tạo mâu thuẫn thay vì nới điều kiện một cách tùy tiện.

## 10. Gỡ lỗi dữ liệu bằng lineage và profiling

Dữ liệu cần được truy vết từ producer đến consumer.

### 10.1. Data lineage

Ghi nhận mỗi field đến từ đâu, qua phép biến đổi nào và được ghi vào đâu. Ví dụ total được tính từ item subtotal, discount và tax; khi tổng sai, lineage chỉ ra phép tính nào cần kiểm tra.

### 10.2. Profiling

Theo dõi phân bố dữ liệu:

- null rate;
- distinct count;
- min/max;
- histogram;
- duplicate rate;
- late-event rate;
- schema version distribution.

Một thay đổi đột ngột trong phân bố có thể chỉ ra producer deploy sai hoặc dữ liệu nguồn thay đổi.

### 10.3. Raw và normalized values

Lưu hoặc truy xuất được raw value cùng normalized value trong phạm vi retention cho phép. Nếu " ready " được chuẩn hóa thành "READY", cần biết normalization có chạy hay không và có làm mất thông tin không.

### 10.4. Không ghi dữ liệu nhạy cảm vào log

Observability cần đủ để điều tra nhưng không nên log password, token, payment data hoặc thông tin cá nhân không cần thiết. Dùng identifier giả danh, field allowlist, redaction và quyền truy cập có kiểm soát.

## 11. Gỡ lỗi SQL và query engine

Khi query trả kết quả sai hoặc chậm, điều tra cả semantics lẫn execution plan.

### 11.1. Kiểm tra query và parameter thực tế

Ứng dụng có thể tạo SQL đúng nhưng bind nhầm parameter, kiểu dữ liệu hoặc timezone. Log query template cùng metadata parameter đã redact, không chỉ log source DSL.

### 11.2. Dùng EXPLAIN

EXPLAIN cho biết database dự định thực hiện query bằng kế hoạch nào; EXPLAIN ANALYZE (nếu được hỗ trợ và an toàn) cho biết số liệu thực tế. So sánh estimated rows với actual rows để tìm sai lệch cardinality.

### 11.3. Kiểm tra predicate và NULL

Điều kiện WHERE chỉ giữ hàng có kết quả TRUE. FALSE và UNKNOWN bị loại. Kiểm tra NULL trước khi kết luận optimizer bỏ hàng.

### 11.4. Kiểm tra join

Xác minh join key, kiểu dữ liệu, collation, duplicate và loại join. Đổi INNER JOIN thành LEFT JOIN hoặc đẩy predicate từ WHERE vào ON có thể đổi semantics.

### 11.5. Phân biệt query chậm với query sai

Query plan kém có thể là vấn đề hiệu năng dù kết quả đúng. Query sai có thể chạy rất nhanh. Ghi nhận hai loại outcome riêng trong incident.

## 12. Gỡ lỗi Java Stream và pipeline

Java Stream mô tả các phép toán trên nguồn dữ liệu. Khi kết quả không như mong muốn, hãy kiểm tra semantics của source, intermediate operations và terminal operation.

### 12.1. Xác nhận source và encounter order

Collection có thể có encounter order; HashSet thường không cam kết thứ tự. forEach trên parallel stream không bảo đảm thứ tự thực thi. Nếu cần thứ tự, chọn source/operation phù hợp và dùng forEachOrdered khi đúng semantics.

### 12.2. Kiểm tra side effect trong lambda

Ví dụ không an toàn:

~~~java
List<Order> accepted = new ArrayList<>();

orders.parallelStream()
        .filter(order -> {
            if (isValid(order)) {
                accepted.add(order);
                return true;
            }
            return false;
        })
        .toList();
~~~

ArrayList dùng chung bị sửa từ nhiều thread. Hãy giữ lambda thuần và dùng kết quả terminal operation:

~~~java
List<Order> accepted = orders.parallelStream()
        .filter(this::isValid)
        .toList();
~~~

### 12.3. Stream là single-use

Sau terminal operation, không tái sử dụng cùng Stream object. Nếu cần chạy lại, tạo stream mới từ nguồn hoặc materialize dữ liệu.

### 12.4. Kiểm tra short-circuit và lazy evaluation

Intermediate operations thường chỉ chạy khi terminal operation tiêu thụ stream. limit, findFirst, anyMatch có thể dừng sớm, nên không phải mọi mapper/predicate đều được gọi cho tất cả phần tử.

## 13. Gỡ lỗi constraint và rule engine

Khi solver hoặc rule engine trả kết quả bất ngờ, cần phân biệt tính đúng của mô hình với hành vi tìm kiếm/thực thi.

### 13.1. Infeasible, timeout và unknown là khác nhau

- **Infeasible/unsatisfiable:** engine chứng minh không có nghiệm trong mô hình.
- **Timeout/unknown:** engine chưa tìm được nghiệm hoặc chưa chứng minh được vô nghiệm trong giới hạn.
- **Feasible:** tìm được ít nhất một nghiệm thỏa constraint.
- **Optimal:** tìm được nghiệm tối ưu theo objective và đã đạt điều kiện chứng minh tối ưu của solver.

Không diễn giải timeout thành “đặc tả không có nghiệm”.

### 13.2. Kiểm tra đơn vị và miền biến

Nếu một constraint dùng milliseconds nhưng biến đầu vào là seconds, mô hình có thể đúng cú pháp nhưng sai nghiệp vụ. Ghi rõ đơn vị, scale, miền giá trị và conversion.

### 13.3. Dùng unsat core hoặc conflict explanation

Nếu solver hỗ trợ, lấy tập constraint liên quan đến mâu thuẫn. Kiểm tra xem lỗi đến từ quy tắc nào, dữ liệu nào và constraint nào do hệ thống tự sinh.

### 13.4. Rule firing và state mutation

Với rule engine, ghi rule id, activation, fact trước/sau và lý do kích hoạt. Nếu nhiều rule cùng ghi một field, kiểm tra priority/conflict policy. Thứ tự agenda không nên trở thành chính sách nghiệp vụ ngầm.

## 14. Gỡ lỗi DSL và compiler

DSL thường có nhiều tầng từ source text đến kết quả:

~~~text
Source
  -> Lexer
  -> Parser
  -> AST
  -> Semantic validation
  -> Optimizer
  -> Evaluator / SQL compiler
  -> Runtime result
~~~

### 14.1. Phân biệt lỗi lexical, syntax và semantic

- Lexical: ký tự hoặc literal không hợp lệ.
- Syntax: token không tạo thành cấu trúc grammar hợp lệ.
- Semantic: field không tồn tại, kiểu không tương thích hoặc operator không được phép.

### 14.2. Kiểm tra AST trước và sau optimizer

Lưu biểu diễn AST/IR có thể đọc được. Nếu AST trước đúng mà sau rewrite sai, thu hẹp pass đã làm thay đổi node hoặc metadata.

### 14.3. Kiểm tra source map và diagnostic span

Một lỗi có thể được báo sai vị trí vì offset/column tính khác nhau với Unicode, newline hoặc source transformation. Phân biệt vị trí lỗi thật với lỗi mapping diagnostic.

### 14.4. Không thực thi DSL bằng eval tổng quát

Chỉ cho phép node, field, operator và function được whitelist. Nếu DSL có thể truy cập mọi method hoặc object host, bề mặt lỗi và quyền thực thi vượt quá ngôn ngữ đã định nghĩa.

## 15. Gỡ lỗi desired-state và hệ thống reconcile

Với hệ thống desired state, người dùng khai báo trạng thái mong muốn; controller quan sát trạng thái thực tế và thực hiện hành động để đưa hệ thống tiến gần trạng thái đó.

~~~text
Desired state
     |
     v
Controller / reconciler
     |
     v
Actual state
     |
     +---- observe diff ----+
                           |
                           +--> reconcile again
~~~

### 15.1. Desired và actual khác nhau chưa chắc là bug

Controller có thể đang chờ scheduler, network, quota hoặc dependency. Cần xem trạng thái tiến trình, retry, condition và thời gian hội tụ.

### 15.2. Phân biệt drift với lỗi công cụ

Drift là khác biệt giữa cấu hình mong muốn và trạng thái thực tế. Drift có thể do thay đổi thủ công, controller chưa chạy, quyền thiếu hoặc dependency không sẵn sàng. Chỉ sau khi xem event và reconcile log mới kết luận được.

### 15.3. Reconcile phải idempotent

Controller thường chạy lặp. Nếu cùng desired state tạo thêm resource mỗi lần reconcile, hành động không idempotent hoặc thiếu cơ chế nhận diện resource đã tồn tại.

### 15.4. Kiểm tra quyền và scope

Một controller có thể hiểu đúng desired state nhưng không có quyền sửa resource. Phân biệt authorization error với specification error; log cần chỉ rõ resource, operation và principal đã redact phù hợp.

## 16. Observability: log, metric, trace và diagnostic

Observability giúp suy luận trạng thái nội bộ từ những gì hệ thống phát ra.

### 16.1. Structured logs

Log nên có field có cấu trúc:

- timestamp;
- service/build/version;
- correlation id hoặc trace id;
- operation/query id;
- source/partition/offset;
- rule id hoặc optimizer pass;
- status/error code;
- duration;
- số input/output/rejected;
- schema/config version.

Không nhồi mọi thông tin vào một message tự do khó tìm kiếm.

### 16.2. Metrics

Metric cho biết xu hướng và quy mô:

- input/output/rejected count;
- error rate theo error code;
- query latency và rows scanned;
- optimizer pass count/fallback count;
- stream lag, watermark lag, late-event count;
- state size, checkpoint duration;
- solver duration, status và explored nodes;
- desired/actual drift count và reconcile retries.

### 16.3. Distributed tracing

Trace liên kết một yêu cầu qua nhiều service, queue, database và worker. Span nên đánh dấu thời gian, dependency và lỗi. Trace giúp phân biệt chậm ở producer, network, engine hay sink.

### 16.4. Diagnostic và explain output

Diagnostic là giải thích gần với một biểu thức hoặc rule cụ thể. EXPLAIN, AST dump, solver unsat core và desired/actual diff là các dạng bằng chứng chuyên biệt.

### 16.5. Cardinality và chi phí quan sát

Không đưa order id, customer id hoặc raw query tùy ý làm label metric có cardinality cao. Dùng metric label có tập giá trị hữu hạn; chi tiết theo từng request nằm ở log/trace có kiểm soát.

## 17. Chọn tín hiệu quan sát phù hợp với câu hỏi

| Câu hỏi | Tín hiệu nên xem |
|---|---|
| Đặc tả nào thực sự chạy? | Source DSL/SQL đã chuẩn hóa, AST, config version |
| Dữ liệu có bị mất giữa các bước? | Input/output count, key sample, lineage, reject reason |
| Optimizer đã viết lại gì? | Rewrite trace, plan, AST/IR trước và sau |
| Query chậm ở đâu? | EXPLAIN ANALYZE, span, rows scanned, wait time |
| Event trễ ở đâu? | Event time, ingestion time, watermark, partition lag |
| Solver không có nghiệm vì sao? | Constraint set, domain, unsat core |
| Desired state chưa hội tụ vì sao? | Desired/actual diff, controller conditions, retry/event |
| Lỗi chỉ xảy ra khi chạy song song? | Thread/partition trace, shared state, execution mode |

Không thu thập mọi loại log mặc định. Bắt đầu từ câu hỏi cần trả lời, chọn tín hiệu tối thiểu có thể phân biệt các giả thuyết và tăng mức chi tiết khi tái hiện sự cố.

## 18. Thu nhỏ ví dụ và tái hiện ổn định

Một lỗi xuất hiện trong hệ thống lớn thường khó hiểu vì có quá nhiều dữ liệu và bước xử lý. Hãy giảm dần cho đến khi còn ví dụ nhỏ nhất vẫn tái hiện.

### 18.1. Giảm dữ liệu

- giảm số hàng hoặc event;
- giữ lại key gây lỗi;
- giữ các giá trị biên;
- loại bỏ field không liên quan;
- cố định schema và version.

### 18.2. Giảm đặc tả

- bỏ từng predicate;
- bỏ từng join hoặc transformation;
- tắt từng optimizer pass;
- giảm số constraint;
- rút gọn AST.

### 18.3. Cố định context

Đóng băng clock, random seed, timezone, locale, schema version, config và snapshot dữ liệu. Với stream, lưu source offset và event sequence. Với solver, lưu model, bounds, seed và solver version.

### 18.4. So sánh hai đường thực thi

Chạy reference/unoptimized và optimized trên cùng input. Nếu chỉ một đường sai, có điểm tập trung điều tra. Nếu cả hai cùng sai, kiểm tra specification, data và oracle.

### 18.5. Lưu minimized reproduction

Một bug report tốt chứa input nhỏ, source expression, context, expected/actual và lệnh tái hiện. Đừng chỉ gửi screenshot dashboard hoặc log dài không có correlation id.

## 19. Phân tích nguyên nhân gốc và tránh sửa triệu chứng

Sau khi có bằng chứng, phân biệt:

- **Nguyên nhân trực tiếp:** bước nào tạo ra kết quả sai?
- **Điều kiện góp phần:** vì sao bước đó nhận input hoặc context bất thường?
- **Lỗ hổng phát hiện:** vì sao test/monitoring không bắt được?
- **Phạm vi ảnh hưởng:** dữ liệu hoặc workload nào bị tác động?

Ví dụ: query bỏ sót hàng NULL vì đặc tả không định nghĩa NULL. Nguyên nhân trực tiếp là WHERE chỉ giữ TRUE; điều kiện góp phần là schema cho phép NULL; lỗ hổng phát hiện là test không có NULL. Sửa đúng có thể gồm cập nhật contract, data validation và regression tests.

### 19.1. Tránh workaround làm che lỗi

Thêm COALESCE, retry vô hạn, nới constraint hoặc tăng timeout có thể làm triệu chứng biến mất nhưng thay đổi semantics hoặc che nguyên nhân. Trước khi thêm workaround, ghi rõ hành vi mới có đúng với yêu cầu không.

### 19.2. Sửa ở đúng lớp

- Lỗi đặc tả: làm rõ yêu cầu, cập nhật biểu thức và test nghiệp vụ.
- Lỗi dữ liệu: sửa producer/ingestion, backfill hoặc quarantine dữ liệu.
- Lỗi công cụ: tạo reproduction, pin/fix version, báo bug hoặc áp dụng workaround được xác minh.
- Giả định sai: đưa tiền đề vào schema/contract/config và sửa code để xử lý trường hợp thực tế.

### 19.3. Kiểm tra tác động phụ của bản sửa

Một thay đổi query có thể tăng rows scanned; một thay đổi filter có thể giữ lại nhiều event; một constraint nới lỏng có thể làm tăng không gian nghiệm. Kiểm tra correctness, performance, resource và downstream effects.

## 20. Mẫu ghi nhận một sự cố

Có thể dùng cấu trúc sau trong issue hoặc incident report:

~~~text
Title:
Unexpected result in <query / pipeline / rule / reconciler>

Expected:
<Kết quả theo hợp đồng và ví dụ cụ thể>

Actual:
<Kết quả quan sát được>

Scope:
<Phiên bản, workload/partition và khoảng thời gian>

Input and context:
<Snapshot hoặc fixture, schema version, config, clock/timezone>

Execution:
<Engine/version, optimizer flags, plan/AST, sequential/parallel>

Evidence:
<Log, trace, metrics, query plan, unsat core, desired/actual diff>

Root cause:
<Specification / Data / Tool / False assumption / Combination>

Contributing conditions:
<Điều kiện làm lỗi xuất hiện>

Fix:
<Thay đổi đúng lớp>

Regression:
<Test tái hiện, expected result và cách chạy>

Impact and recovery:
<Phạm vi dữ liệu bị ảnh hưởng, backfill/rollback nếu cần>
~~~

## 21. Các lỗi điều tra thường gặp

- **Tin thông báo lỗi như kết luận:** error message chỉ là một bằng chứng, không phải root cause.
- **Sửa query trước khi xác minh yêu cầu:** có thể làm hệ thống khớp dữ liệu hiện tại nhưng sai nghiệp vụ.
- **Chỉ xem dữ liệu cuối:** bỏ qua ranh giới nơi event bị mất hoặc biến đổi.
- **Không kiểm tra schema/version:** producer và consumer có thể dùng contract khác nhau.
- **So sánh hai lần chạy với input khác nhau:** tạo false positive trong differential debugging.
- **Bỏ qua NULL và duplicate:** che lỗi semantics SQL/bag.
- **Giả định thứ tự:** SQL, parallel stream, broker và rule agenda có hợp đồng khác nhau.
- **Coi timeout là infeasible:** nhầm giới hạn công cụ với tính đúng của mô hình.
- **Coi desired state là actual state:** quên vòng reconcile và thời gian hội tụ.
- **Log quá ít hoặc quá nhiều:** thiếu correlation để điều tra hoặc tạo chi phí/cardinality và lộ dữ liệu.
- **Dùng retry thay cho sửa dữ liệu:** lặp lại cùng một input sai không làm nó hợp lệ.
- **Không lưu reproduction:** lỗi quay lại nhưng không có fixture để bắt.

## 22. Quy trình vận hành khi có kết quả bất thường

Khi nhận một incident, hãy làm theo thứ tự:

1. Xác định kết quả sai, thời điểm và phạm vi ảnh hưởng.
2. Ghi expected/actual cùng nguồn hợp đồng.
3. Lưu input snapshot, schema/config version và execution metadata.
4. Truy vết count/key/value qua các boundary để tìm chỗ lệch đầu tiên.
5. Kiểm tra specification bằng ví dụ và decision table.
6. Kiểm tra data quality, freshness, duplicate, NULL và timestamp.
7. So sánh engine path, phiên bản, plan, AST hoặc solver status.
8. Liệt kê assumption về purity, ordering, consistency, clock và uniqueness.
9. Thu nhỏ reproduction, phân loại nguyên nhân trực tiếp và góp phần.
10. Sửa ở đúng lớp, thêm regression test và xác minh tác động downstream.
11. Theo dõi metric sau sửa và xác nhận trạng thái đã phục hồi.

~~~mermaid
flowchart TD
    A["Incident detected"] --> B["Expected vs actual"]
    B --> C["Capture snapshot and versions"]
    C --> D["Trace data across boundaries"]
    D --> E["Validate specification"]
    E --> F["Validate data"]
    F --> G["Inspect tool and execution"]
    G --> H["Test hidden assumptions"]
    H --> I["Minimize reproduction"]
    I --> J["Root cause and scoped fix"]
    J --> K["Regression test and monitor"]
~~~

## 23. Bài tập tự kiểm tra

### Bài 1: Sai đặc tả hay sai dữ liệu?

Một query lọc status = 'READY' không trả về một đơn hàng. Raw record cho thấy status là ready có khoảng trắng cuối. Hãy liệt kê bằng chứng cần có để phân biệt data normalization thiếu với specification chưa quy định case/whitespace.

### Bài 2: Lỗi optimizer hay giả định sai?

Query trả cùng kết quả khi tắt optimizer nhưng khác khi bật optimizer. Hãy cố định input/context và mô tả các bước thu hẹp rewrite pass, NULL semantics và function volatility.

### Bài 3: Infeasible hay timeout?

Constraint solver trả UNKNOWN sau 10 giây. Vì sao không thể kết luận không có nghiệm? Cần lưu những thông tin nào để tái hiện?

### Bài 4: Lỗi thứ tự trong Stream

Một pipeline dùng parallelStream và ghi kết quả vào ArrayList dùng chung. Phân loại nguyên nhân, giải thích cơ chế lỗi và đề xuất cách viết lại.

### Bài 5: Desired state chưa hội tụ

Manifest yêu cầu ba replica nhưng hệ thống chỉ có hai. Hãy nêu tín hiệu cần xem để phân biệt controller chưa reconcile, thiếu quota, thiếu quyền và đặc tả selector sai.

### Bài 6: Chọn observability

Một stream mất event giữa broker và sink. Thiết kế log, metric và trace fields đủ để tìm partition/offset gây mất dữ liệu mà không ghi raw payload nhạy cảm.

### Bài 7: Thu nhỏ reproduction

Một query join năm bảng sai với dữ liệu production. Hãy mô tả cách giảm bảng, hàng, field và điều kiện để tạo fixture nhỏ nhất vẫn tái hiện.

### Bài 8: Root cause và regression

Một field được giả định NOT NULL nhưng thực tế có NULL. Hãy phân biệt nguyên nhân trực tiếp, điều kiện góp phần và lỗ hổng test; đề xuất sửa ở từng lớp.

## 24. Ghi nhớ

Kết quả khai báo bất thường có thể bắt nguồn từ đặc tả sai, dữ liệu sai, công cụ thực thi sai hoặc giả định ngầm không đúng. Triệu chứng như query rỗng, timeout, solver không có nghiệm hay desired state chưa hội tụ không tự chỉ ra nguyên nhân. Hãy xác định expected/actual, giữ nguyên input và context, rồi tìm ranh giới đầu tiên mà kết quả lệch khỏi hợp đồng.

Dùng decision table để xác minh đặc tả; schema, lineage và profiling để kiểm tra dữ liệu; version, plan, AST và đường thực thi đối chứng để điều tra công cụ; contract và test có chủ đích để kiểm tra giả định. Log, metric, trace và diagnostic cần gắn correlation id, phiên bản và boundary nhưng phải kiểm soát dữ liệu nhạy cảm. Sau khi xác nhận root cause, sửa ở đúng lớp, lưu reproduction nhỏ và thêm regression test để lỗi không quay lại.
