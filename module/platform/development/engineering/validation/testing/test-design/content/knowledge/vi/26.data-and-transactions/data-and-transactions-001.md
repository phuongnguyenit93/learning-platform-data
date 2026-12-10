# Thiết kế test cho constraint, quan hệ và bất biến dữ liệu

Trong **VALIDATION_TESTING_TEST_DESIGN**, một thao tác có thể trả về thành công nhưng vẫn để lại dữ liệu sai: bản ghi mồ côi, mã định danh trùng, số lượng âm, tổng tiền không khớp hoặc một nửa giao dịch đã được ghi. Vì vậy, kiểm thử dữ liệu cần xác minh cả kết quả của thao tác lẫn các quy tắc phải luôn đúng trong database và trong mô hình nghiệp vụ.

Constraint của schema bảo vệ dữ liệu ở cấp lưu trữ. Quan hệ giữa các bản ghi xác định cách dữ liệu liên kết. Bất biến nghiệp vụ mô tả điều kiện phải được giữ qua các thao tác và chuyển trạng thái. Transaction quy định những thay đổi nào phải cùng thành công hoặc cùng thất bại. Một bộ test có ý nghĩa cần bao phủ cả bốn lớp này.

Bài học này trình bày cách chuyển quy tắc dữ liệu thành test case có đầu vào, trạng thái ban đầu, hành động, expected result và assertion rõ ràng. Nội dung gồm constraint, quan hệ tham chiếu, cardinality, invariant, transaction atomicity/isolation, dữ liệu biên, kiểm thử đồng thời và cách tạo fixture đáng tin cậy.

## 1. Phân biệt constraint, quan hệ và bất biến

Các khái niệm có liên quan nhưng phạm vi khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Constraint | Quy tắc được database hoặc schema thực thi | quantity > 0, email không null, mã đơn duy nhất |
| Relationship | Quan hệ giữa các bản ghi hoặc aggregate | Order có nhiều OrderLine; OrderLine tham chiếu Product |
| Cardinality | Số lượng liên kết được phép | Một order có ít nhất một dòng hàng |
| Business invariant | Điều kiện nghiệp vụ phải luôn đúng trong phạm vi áp dụng | Tổng đơn bằng tổng dòng hàng cộng phí trừ giảm giá |
| Transaction invariant | Điều kiện phải đúng sau một giao dịch hoàn tất | Ghi nợ và ghi có chuyển tiền phải nhất quán |

Constraint thường có thể kiểm tra trực tiếp bằng thao tác insert/update/delete. Relationship cần kiểm tra cả khóa và ý nghĩa liên kết. Invariant có thể trải qua nhiều bảng hoặc nhiều bước nghiệp vụ, vì vậy một constraint đơn lẻ chưa chắc bảo vệ được.

Ví dụ, CHECK (quantity > 0) có thể ngăn số lượng không hợp lệ trong một dòng hàng. Nhưng nó không chứng minh tổng đơn được tính đúng hoặc tổng số lượng đã giữ không vượt tồn kho.

## 2. Bắt đầu từ quy tắc dữ liệu có thể kiểm chứng

Trước khi viết test, chuyển yêu cầu thành mệnh đề rõ ràng:

- Trường nào bắt buộc có giá trị?
- Giá trị nào phải duy nhất và trong phạm vi nào?
- Miền giá trị hợp lệ là gì?
- Bản ghi nào được phép tham chiếu bản ghi khác?
- Một quan hệ cho phép bao nhiêu bản ghi ở mỗi phía?
- Khi xóa hoặc thay đổi bản ghi cha, dữ liệu con phải xử lý thế nào?
- Những trường nào phải thay đổi cùng nhau?
- Điều kiện nào phải giữ đúng sau mọi thao tác?
- Điều gì xảy ra khi một bước giữa transaction thất bại?

Mỗi quy tắc nên có một expected result quan sát được. Tránh yêu cầu mơ hồ như “dữ liệu phải nhất quán”. Hãy viết thành điều kiện có thể kiểm tra, ví dụ: “mỗi order line phải tham chiếu một product đang tồn tại tại thời điểm tạo đơn” hoặc “số dư sau chuyển tiền bằng số dư trước cộng/trừ đúng số tiền”.

## 3. Kiểm thử NOT NULL và trường bắt buộc

NOT NULL bảo đảm một cột không lưu giá trị SQL NULL. Nó không đồng nghĩa với chuỗi rỗng, số 0 hoặc collection rỗng là không hợp lệ; những điều kiện đó cần quy tắc riêng.

Với trường bắt buộc, nên phân biệt:

| Đầu vào | Câu hỏi cần xác định |
|---|---|
| Trường bị bỏ khỏi request | API có dùng default hay từ chối? |
| SQL NULL | Database có từ chối không? |
| Chuỗi rỗng | Có hợp lệ theo miền nghiệp vụ không? |
| Chuỗi chỉ có khoảng trắng | Có được trim và từ chối không? |
| Giá trị mặc định | Có được tự động gán không? |
| Giá trị 0 hoặc false | Đây có phải giá trị hợp lệ không? |

Ví dụ, display_name có thể NOT NULL nhưng chuỗi rỗng vẫn được database chấp nhận. Nếu yêu cầu cần ít nhất một ký tự không phải khoảng trắng, phải có validation hoặc CHECK phù hợp và test riêng.

Test nên kiểm tra cả hai lớp khi cần:

1. API/service trả lỗi validation có thể hiểu được cho đầu vào không hợp lệ.
2. Database vẫn từ chối dữ liệu không hợp lệ nếu một đường ghi khác bỏ qua service validation.

Không dùng mock repository để kết luận rằng NOT NULL constraint tồn tại. Cần gửi thao tác tới database kiểm thử có schema thật và quan sát lỗi hoặc trạng thái sau thao tác.

## 4. Kiểm thử UNIQUE và tính duy nhất

UNIQUE constraint bảo vệ một cột hoặc một nhóm cột khỏi các giá trị trùng theo semantics của database. Test cần làm rõ phạm vi duy nhất:

- Toàn hệ thống hay trong từng tenant?
- Mã có phân biệt chữ hoa/thường không?
- Có trim khoảng trắng trước khi so sánh không?
- Bản ghi đã soft-delete có còn chiếm mã không?
- Giá trị NULL được xử lý thế nào theo database đang dùng?
- Tính duy nhất áp dụng cho một cột hay một tổ hợp?

Ví dụ, nếu email duy nhất trong mỗi tenant, quy tắc có thể tương ứng với unique key trên (tenant_id, normalized_email), chứ không phải email toàn cục.

### Bộ test cơ bản

| Test | Dữ liệu | Expected |
|---|---|---|
| U1 | Insert mã mới | Thành công |
| U2 | Insert lại cùng mã trong cùng phạm vi | Bị từ chối |
| U3 | Cùng mã nhưng tenant khác | Theo chính sách phạm vi duy nhất |
| U4 | Khác chữ hoa/thường | Theo quy tắc chuẩn hóa/collation |
| U5 | Bản ghi bị soft-delete rồi tạo lại mã | Theo chính sách tái sử dụng |
| U6 | Hai transaction đồng thời tạo cùng mã | Chỉ một thao tác thành công nếu uniqueness là toàn cục trong phạm vi đó |

Test đồng thời quan trọng vì kiểm tra trước bằng câu SELECT rồi mới INSERT không bảo đảm duy nhất khi hai request chạy cùng lúc. Constraint ở database phải là lớp bảo vệ cuối cùng.

### UNIQUE nhiều cột

Với unique key tổng hợp, phải kiểm tra cả tổ hợp:

~~~sql
UNIQUE (tenant_id, external_reference)
~~~

Test nên chứng minh:
- Cùng tenant và cùng reference bị từ chối.
- Cùng tenant nhưng reference khác được chấp nhận.
- Tenant khác với cùng reference được xử lý theo đúng quy tắc.
- Cập nhật một thành phần của key không tạo duplicate.

Không chỉ thử hai giá trị giống hệt trên mọi cột; cần thay từng thành phần để xác minh phạm vi của constraint.

## 5. Kiểm thử CHECK và miền giá trị

CHECK constraint giới hạn giá trị theo biểu thức. Ví dụ:

~~~sql
CHECK (quantity > 0)
CHECK (discount_percent >= 0 AND discount_percent <= 100)
CHECK (valid_to > valid_from)
~~~

Với mỗi miền giá trị, chọn dữ liệu ở:

- Giá trị thấp nhất được phép.
- Giá trị ngay dưới biên.
- Đúng tại biên.
- Giá trị ngay trên biên.
- Giá trị điển hình ở giữa miền.
- Giá trị cực trị trong kiểu dữ liệu.
- NULL nếu cột cho phép hoặc có quy tắc riêng.

Ví dụ với discount từ 0 đến 100:

| Input | Expected theo miền [0, 100] |
|---:|---|
| -1 | Từ chối |
| 0 | Chấp nhận |
| 50 | Chấp nhận |
| 100 | Chấp nhận |
| 101 | Từ chối |

Lưu ý: trong SQL, CHECK thường chỉ từ chối biểu thức FALSE; kết quả UNKNOWN do NULL có thể không bị từ chối. Vì vậy, nếu NULL không hợp lệ, cần NOT NULL hoặc điều kiện tương ứng và test riêng. Semantics chi tiết cũng cần được xác minh trên engine thực tế.

## 6. Kiểm thử FOREIGN KEY và tham chiếu

Foreign key bảo đảm giá trị khóa ngoại tham chiếu tới một khóa tồn tại hoặc được xử lý theo chính sách của schema. Test nên bao gồm:

- Insert bản ghi con với khóa cha hợp lệ.
- Insert bản ghi con với khóa cha không tồn tại.
- Thay khóa ngoại sang một cha khác hợp lệ.
- Thay khóa ngoại sang một cha không tồn tại.
- Xóa bản ghi cha khi còn bản ghi con.
- Xóa bản ghi cha khi không còn bản ghi con.
- Hành vi ON DELETE/ON UPDATE theo hợp đồng.

Các chính sách thường gặp:

| Chính sách | Hành vi cần kiểm tra |
|---|---|
| RESTRICT/NO ACTION | Từ chối xóa/thay khóa cha khi còn bản ghi con theo semantics của engine |
| CASCADE | Xóa hoặc cập nhật bản ghi con theo thao tác cha |
| SET NULL | Đặt khóa ngoại con thành NULL nếu cột cho phép |
| SET DEFAULT | Gán default nếu schema và engine hỗ trợ |

Không chỉ assert thao tác cha thành công hoặc thất bại. Hãy đọc lại dữ liệu con để xác minh trạng thái thực tế. Với cascade, kiểm tra đúng tập bản ghi bị tác động và bảo đảm dữ liệu không liên quan còn nguyên.

### Tránh nhầm validation với referential integrity

Service có thể kiểm tra product tồn tại trước khi tạo OrderLine. Nhưng nếu product bị xóa giữa lần kiểm tra và lần insert, chỉ validation ở service có thể không đủ. Foreign key giúp bảo vệ tính toàn vẹn ở thời điểm ghi. Test cần kiểm tra constraint thực trên database và cách service xử lý lỗi vi phạm.

## 7. Kiểm thử cardinality và quan hệ một-nhiều, nhiều-nhiều

Quan hệ dữ liệu có thể có các cardinality:

- Một-một (1:1).
- Một-nhiều (1:N).
- Nhiều-nhiều (N:M) thông qua bảng liên kết.
- Không-một (0:1) hoặc không-nhiều (0:N) tùy yêu cầu.

Ví dụ Order và OrderLine là 1:N. Test cần xác minh:

- Một order có thể có nhiều line hợp lệ.
- Một line thuộc đúng một order.
- Không thể tạo line tham chiếu order không tồn tại.
- Quy tắc có cho phép order rỗng không.
- Xóa order xử lý các line theo chính sách.
- Một line không bị gắn đồng thời vào hai order.

Một số cardinality không thể biểu diễn chỉ bằng foreign key. Ví dụ “mỗi order phải có ít nhất một line” thường cần logic giao dịch, trigger hoặc mô hình lưu trữ phù hợp. Test phải kiểm tra qua thao tác nghiệp vụ hoàn chỉnh, không giả định FK đã bảo vệ điều kiện đó.

Với quan hệ N:M, test bảng liên kết:
- Cặp khóa (student_id, course_id) có duy nhất không?
- Có thể thêm cùng một liên kết hai lần không?
- Xóa một phía có xử lý các liên kết đúng không?
- Các thuộc tính trên quan hệ như role hoặc enrolled_at có được lưu đúng không?

## 8. Kiểm thử quan hệ cha-con và vòng đời dữ liệu

Quan hệ không chỉ là khóa. Cần kiểm tra vòng đời của các đối tượng liên quan:

Ví dụ Customer, Order và Invoice:
- Order phải thuộc một customer hợp lệ.
- Invoice phải tham chiếu đúng order.
- Không tạo invoice cho order đã bị hủy nếu quy tắc cấm.
- Không xóa customer nếu lịch sử order cần được giữ.
- Nếu customer bị vô hiệu hóa, lịch sử giao dịch vẫn truy xuất được.

Phân biệt:
- Hard delete: xóa bản ghi khỏi lưu trữ.
- Soft delete: đánh dấu bản ghi không còn hoạt động.
- Archive: chuyển dữ liệu sang vùng lưu trữ.

Test cần xác minh truy vấn mặc định có lọc soft-deleted record không, quan hệ FK có còn tồn tại không và quy tắc duy nhất áp dụng thế nào với dữ liệu đã xóa mềm.

## 9. Bất biến nghiệp vụ trên nhiều bản ghi

Nhiều invariant không thể kiểm tra chỉ bằng constraint trên một hàng:

- Tổng các dòng hàng bằng tổng đơn.
- Số lượng giữ không vượt tồn kho khả dụng.
- Tổng tiền ghi nợ và ghi có cân bằng, trừ phí được định nghĩa.
- Một invoice chỉ có một payment thành công tương ứng.
- Một tài khoản không có số dư âm.
- Một reservation chỉ được giải phóng một lần.
- Tổng số phần đã phân bổ không vượt hạn mức.

Ví dụ tổng đơn:

\[
OrderTotal = \sum_i (LineQuantity_i \times UnitPrice_i) + ShippingFee - Discount
\]

Test cần chuẩn bị dữ liệu nhiều dòng, nhiều mức giá, số lượng, phí và giảm giá; sau thao tác, đọc lại dữ liệu lưu và tính expected độc lập từ quy tắc. Không dùng chính hàm tính tổng của ứng dụng để tạo expected result vì lỗi có thể lặp lại ở cả implementation và oracle.

### Invariant toàn cục và invariant theo trạng thái

- Invariant toàn cục: luôn đúng, ví dụ quantity của một order line phải dương.
- Invariant theo trạng thái: đúng khi đối tượng ở một trạng thái nhất định, ví dụ đơn PAID phải có payment reference.
- Invariant theo chuyển tiếp: phải đúng sau một thao tác, ví dụ hủy đơn phải giải phóng reservation còn hiệu lực.

Ghi rõ phạm vi áp dụng để không assert quá mức ở trạng thái trung gian hợp lệ.

## 10. Kiểm thử dữ liệu trùng và tính nhất quán giữa các trường

Có những quy tắc phụ thuộc nhiều trường trong cùng một bản ghi:

- start_at < end_at.
- status = PAID yêu cầu paid_at có giá trị.
- status = CANCELLED yêu cầu cancelled_at có giá trị.
- currency phải tương thích với precision hoặc loại amount.
- country_code quyết định định dạng postal code.
- Một trường chỉ được phép có giá trị khi trường khác ở trạng thái tương ứng.

Test nên xây dựng bảng quyết định cho các tổ hợp:

| Status | paid_at | Expected |
|---|---|---|
| PENDING | NULL | Hợp lệ |
| PAID | Có giá trị | Hợp lệ |
| PAID | NULL | Từ chối nếu invariant yêu cầu |
| CANCELLED | Có paid_at | Theo chính sách hoàn tiền/lịch sử |
| PENDING | Có paid_at | Từ chối nếu không cho phép |

Nếu quy tắc trải qua nhiều bảng hoặc nhiều bước, test ở service/transaction boundary để kiểm tra toàn bộ invariant.

## 11. Transaction và tính nguyên tử (atomicity)

Transaction nhóm nhiều thao tác thành một đơn vị logic. Atomicity yêu cầu tất cả thay đổi thuộc transaction cùng được commit hoặc cùng rollback theo hợp đồng.

Ví dụ chuyển tiền:

1. Trừ số dư tài khoản nguồn.
2. Cộng số dư tài khoản đích.
3. Ghi transfer record.

Nếu bước 2 hoặc 3 thất bại, không được để trạng thái cuối chỉ trừ tiền mà không có khoản nhận hoặc bản ghi giao dịch phù hợp.

### Ma trận kiểm thử lỗi giữa chừng

| Điểm lỗi | Expected |
|---|---|
| Trước khi ghi nợ | Không thay đổi dữ liệu |
| Sau ghi nợ, trước ghi có | Rollback ghi nợ nếu cùng transaction |
| Sau ghi có, trước transfer record | Rollback cả hai thay đổi nếu cùng transaction |
| Commit thành công | Hai số dư và transfer record cùng phản ánh giao dịch |
| Commit thất bại | Không có trạng thái commit một phần |

Test nên tạo lỗi có kiểm soát tại từng điểm cần thiết, sau đó mở một transaction/connection mới để đọc trạng thái đã commit. Đọc từ cùng transaction chưa commit có thể không phản ánh trạng thái mà client khác nhìn thấy.

### Không nhầm rollback của test framework với rollback của ứng dụng

Một số test framework tự bọc mỗi test trong transaction và rollback khi kết thúc. Cách này tiện cho cleanup nhưng có thể che giấu lỗi nếu ứng dụng mở transaction lồng, commit hoặc dùng connection khác.

Khi kiểm tra atomicity, cần bảo đảm test đang quan sát đúng transaction của ứng dụng. Có thể dùng database riêng cho test, connection độc lập và chủ động kiểm tra sau khi thao tác hoàn tất.

## 12. Kiểm thử isolation và transaction anomalies

Isolation xác định các transaction đồng thời nhìn thấy và tác động lên dữ liệu của nhau như thế nào. Tùy mức isolation và engine, có thể xuất hiện:

- Dirty read: đọc dữ liệu chưa commit từ transaction khác.
- Non-repeatable read: cùng một lần transaction đọc một hàng nhưng giá trị thay đổi giữa các lần đọc.
- Phantom read: truy vấn cùng điều kiện trả về tập hàng khác do transaction khác thêm/xóa hàng.
- Lost update: một cập nhật ghi đè cập nhật khác.
- Write skew: hai transaction cập nhật các hàng khác nhau nhưng cùng vi phạm một invariant tổng thể.

Không nên giả định mọi database đều có cùng hành vi ở cùng isolation level. Test cần chạy trên engine và cấu hình gần production, ghi rõ mức isolation và xác minh hành vi theo hợp đồng.

Ví dụ invariant: luôn có ít nhất một bác sĩ trực. Hai transaction cùng đọc rằng có hai người trực, rồi mỗi transaction cho một người nghỉ. Nếu không có khóa hoặc constraint phù hợp, cả hai có thể commit và làm số người trực bằng 0. Test cần điều khiển hai transaction để cùng đọc snapshot trước khi cập nhật, sau đó xác minh ít nhất một transaction bị từ chối/retry hoặc invariant vẫn được giữ.

## 13. Kiểm thử đồng thời và race condition

Để test concurrency có ý nghĩa:

1. Tạo trạng thái ban đầu xác định.
2. Mở hai hoặc nhiều transaction độc lập.
3. Dùng barrier/latch để đồng bộ điểm đọc hoặc ghi.
4. Thực hiện các thao tác cạnh tranh theo kịch bản.
5. Cho các transaction hoàn tất.
6. Đọc trạng thái cuối bằng connection mới.
7. Kiểm tra invariant và số lần tác dụng phụ.

Không dựa vào sleep cố định để tạo race; lịch chạy có thể khác giữa máy và CI. Dùng primitive đồng bộ hoặc hook test tại ranh giới phù hợp.

### Ví dụ: hai request cùng đặt hàng đơn vị cuối

Trạng thái ban đầu: tồn kho khả dụng bằng 1. Hai transaction cùng cố giữ 1 đơn vị.

Expected:
- Tối đa một reservation thành công.
- Tồn kho không âm.
- Không có hai đơn hàng cùng nhận một đơn vị cuối.
- Lịch sử reservation phản ánh đúng kết quả.

Nếu cả hai request trả thành công nhưng số lượng tồn kho bị âm hoặc reservation trùng, invariant đã bị phá.

## 14. Kiểm thử optimistic locking và version field

Optimistic locking thường dùng version number hoặc updated timestamp để phát hiện hai cập nhật dựa trên cùng một phiên bản.

Kịch bản:
1. Hai transaction đọc cùng một bản ghi ở version 5.
2. Transaction A cập nhật và tăng version lên 6.
3. Transaction B cố cập nhật với điều kiện version vẫn là 5.
4. Database cập nhật 0 hàng hoặc trả conflict theo adapter.
5. Service xử lý conflict theo hợp đồng: trả lỗi, retry hoặc đọc lại và tính lại.

Assertion:
- Không mất cập nhật của A.
- B không âm thầm ghi đè dữ liệu mới.
- Version tăng đúng số lần.
- Conflict được phân loại rõ.
- Nếu retry, quy tắc nghiệp vụ được tính lại trên trạng thái mới.

Không chỉ kiểm tra HTTP status. Đọc lại bản ghi và xác minh giá trị, version cùng invariant.

## 15. Kiểm thử idempotency và giao dịch lặp

Request có thể được gửi lại do timeout, retry của client hoặc xử lý message ít nhất một lần. Idempotency bảo đảm cùng một yêu cầu logic không tạo tác dụng phụ trùng ngoài chính sách.

Ví dụ với idempotency_key:
- Lần đầu: tạo đơn và payment attempt.
- Lần hai với cùng key và payload: trả kết quả tương đương hoặc tham chiếu cùng đơn.
- Cùng key nhưng payload khác: xử lý theo hợp đồng, thường từ chối conflict.
- Key khác: là một yêu cầu mới.
- Hai request cùng key chạy đồng thời: chỉ một hiệu ứng nghiệp vụ được tạo.

Test cần xác minh cả dữ liệu và tác dụng phụ:
- Chỉ một order được tạo.
- Chỉ một payment intent/charge theo hợp đồng.
- Response retry liên kết cùng kết quả.
- Payload conflict không ghi đè dữ liệu cũ.
- Key hết hạn hoặc được tái sử dụng theo chính sách đã định nghĩa.

Unique constraint trên idempotency key thường là một phần quan trọng, nhưng logic xử lý request lặp còn cần kiểm tra payload, trạng thái và response được lưu.

## 16. Kiểm thử outbox và nhất quán giữa database với event

Trong kiến trúc event-driven, một nghiệp vụ có thể vừa cập nhật database vừa phát event. Nếu ghi database thành công nhưng gửi event thất bại, consumer không biết thay đổi đã xảy ra. Nếu gửi event trước rồi transaction rollback, consumer có thể nhận một sự kiện không có dữ liệu tương ứng.

Transactional outbox lưu event trong cùng transaction với dữ liệu nghiệp vụ. Một publisher riêng gửi event sau khi commit.

Test có thể kiểm tra:
- Khi thao tác nghiệp vụ rollback, không có outbox event đã commit.
- Khi commit thành công, dữ liệu và outbox record cùng tồn tại.
- Publisher gửi event và đánh dấu trạng thái theo hợp đồng.
- Retry không làm mất event.
- Gửi lại có thể xảy ra, vì vậy consumer cần idempotency nếu delivery là at-least-once.

Không assert event đã được gửi ra broker ngay trong transaction nếu thiết kế dùng outbox bất đồng bộ. Kiểm tra đúng ranh giới: outbox row sau commit, rồi publisher/broker trong integration test.

## 17. Kiểm thử dữ liệu tiền, số lượng và độ chính xác

Dữ liệu tiền và số lượng thường có invariant quan trọng:

- Amount không âm hoặc phải dương theo thao tác.
- Currency được xác định rõ.
- Precision và scale phù hợp.
- Tổng thành phần khớp tổng cuối.
- Không overflow hoặc wrap.
- Làm tròn theo quy tắc được công bố.

Test nên chọn:
- 0, giá trị nhỏ nhất hợp lệ và ngay dưới nó.
- Giá trị lớn nhất được hỗ trợ và ngay trên giới hạn.
- Giá trị có phần thập phân ở scale cho phép và vượt scale.
- Số âm, số dương và giá trị rất lớn.
- Các tổ hợp làm tổng vượt giới hạn.
- Nhiều dòng hàng với phép làm tròn từng dòng so với làm tròn tổng.

Với tiền, ưu tiên decimal hoặc integer ở đơn vị nhỏ nhất. Không tạo expected bằng phép tính floating point cùng cách với implementation nếu có thể dẫn đến cùng sai số.

Ví dụ:

\[
Total = \sum_i (Quantity_i \times UnitPrice_i) + Fee - Discount
\]

Test phải xác định rõ làm tròn từng dòng hay chỉ làm tròn tổng, currency scale và cách xử lý discount vượt subtotal.

## 18. Kiểm thử thời gian và khoảng hiệu lực

Các quan hệ thời gian thường có biên dễ sai:

- start_at < end_at hay start_at <= end_at?
- Khoảng thời gian là [start, end), (start, end] hay dạng khác?
- Hai khoảng chồng lấn có được phép không?
- Múi giờ được lưu UTC hay local?
- DST hoặc chuyển ngày ảnh hưởng thế nào?
- Bản ghi hết hạn có còn được xem là active tại đúng thời điểm biên không?

Ví dụ, một reservation hiệu lực trong khoảng [created_at, expires_at):
- Trước expires_at một đơn vị thời gian nhỏ: còn hiệu lực.
- Đúng expires_at: hết hiệu lực.
- Sau expires_at: hết hiệu lực.

Dùng clock được kiểm soát trong service test và dữ liệu timestamp rõ timezone trong database test. Không dùng thời gian hiện tại của máy làm expected ngầm định.

## 19. Test dữ liệu lịch sử và cập nhật schema

Migration có thể thay đổi constraint, kiểu dữ liệu, default hoặc quan hệ. Test migration nên kiểm tra:
- Schema mới có đúng constraint.
- Dữ liệu cũ được chuyển đổi đúng.
- Dữ liệu không hợp lệ được xử lý theo kế hoạch.
- Unique index có thể tạo sau khi xử lý duplicate hiện có.
- Foreign key không tạo bản ghi mồ côi.
- Rollback migration nếu hệ thống yêu cầu hỗ trợ.
- Ứng dụng phiên bản mới đọc/ghi được dữ liệu đã migrate.

Không chỉ kiểm tra migration chạy exit code 0. Hãy đọc schema hoặc thực hiện insert/update có chủ đích để xác minh constraint đã thực sự được tạo.

Với dữ liệu lớn, migration test có thể cần fixture đại diện cho các lớp dữ liệu cũ: null, duplicate, giá trị biên, quan hệ thiếu và record đã soft-delete.

## 20. Chuẩn bị fixture và cô lập dữ liệu test

Dữ liệu test cần có trạng thái ban đầu rõ ràng, không phụ thuộc thứ tự chạy:

- Dùng ID hoặc namespace riêng cho mỗi test.
- Tạo dữ liệu theo dependency order: parent trước child.
- Không dùng chung mutable fixture giữa các test song song.
- Dọn dữ liệu theo quan hệ và chính sách FK.
- Dùng transaction rollback cho test phù hợp, nhưng không để nó che hành vi commit cần kiểm tra.
- Kiểm tra cleanup không xóa nhầm dữ liệu ngoài phạm vi.
- Dùng database riêng hoặc schema riêng cho job CI khi cần.

Với test transaction/concurrency, tránh bọc toàn bộ test trong một transaction của framework nếu các connection độc lập phải nhìn thấy commit. Chọn cleanup bằng schema/database riêng hoặc xóa theo test namespace.

### Fixture builder

Fixture builder giúp tạo dữ liệu hợp lệ theo mặc định:

~~~ts
const order = anOrder()
  .forCustomer(customerId)
  .withLine({ productId, quantity: 2, unitPrice: 10000 })
  .withStatus("PENDING_PAYMENT")
  .build();
~~~

Khi test constraint, chủ động sửa đúng một thuộc tính cần kiểm tra để tạo dữ liệu không hợp lệ. Cách này giảm nguy cơ test thất bại vì một trường khác bị thiếu ngoài ý muốn.

## 21. Phân biệt lỗi validation, constraint và lỗi transaction

Một input sai có thể bị từ chối ở nhiều lớp:

| Lớp | Ví dụ | Expected |
|---|---|---|
| API validation | Thiếu email bắt buộc | Lỗi request có field cụ thể |
| Domain validation | Không thể hủy đơn đã giao | Lỗi nghiệp vụ |
| Database constraint | Insert duplicate key qua đường ghi trực tiếp | Unique violation được xử lý |
| Transaction | Bước ghi thứ hai thất bại | Rollback hoặc trạng thái bù trừ theo hợp đồng |
| Concurrency control | Version đã thay đổi | Conflict/retry theo chính sách |

Không nên chỉ assert mọi trường hợp đều trả một lỗi chung. Phân loại lỗi giúp client biết có thể sửa request, retry, đối soát hay cần can thiệp.

Đồng thời, không để service validation trở thành lý do bỏ qua database constraint. Nhiều đường ghi khác nhau có thể tồn tại; database vẫn cần bảo vệ những quy tắc dữ liệu cốt lõi.

## 22. Ma trận test tổng hợp cho Order

Giả sử một order gồm header và nhiều line, tham chiếu customer và product, có tổng tiền, trạng thái và payment record.

| Test | Điều kiện/Thao tác | Assertion chính |
|---|---|---|
| D1 | Tạo order với customer hợp lệ | Header được lưu và FK đúng |
| D2 | Customer không tồn tại | Bị từ chối; không có order mồ côi |
| D3 | Tạo line với quantity = 0 | Bị từ chối bởi validation/constraint |
| D4 | Tạo hai line có product hợp lệ | Cardinality và quan hệ đúng |
| D5 | Duplicate idempotency key | Không tạo order thứ hai |
| D6 | Tổng line và header không khớp | Bị từ chối hoặc được tính lại theo hợp đồng |
| D7 | Lưu header thành công nhưng line insert lỗi | Transaction rollback không để order một phần |
| D8 | Hai request giữ đơn vị tồn kho cuối | Tối đa một reservation thành công |
| D9 | Payment declined | Không đánh dấu PAID và không tạo payment success |
| D10 | Retry cùng key sau timeout | Không tạo charge/record trùng |

Ma trận này là điểm khởi đầu. Mỗi test cần fixture, expected result và điểm quan sát cụ thể. Có thể tách test ở cấp repository, service hoặc integration tùy mục tiêu.

## 23. Chọn assertion và điểm quan sát

Assertion nên kiểm tra trạng thái thực sau thao tác:
- Đọc lại bản ghi qua repository hoặc query có thẩm quyền.
- Kiểm tra số hàng được tạo/cập nhật/xóa.
- Kiểm tra FK và unique key bằng thao tác database thật.
- Kiểm tra tổng hợp bằng phép tính độc lập.
- Kiểm tra transaction qua connection khác sau commit/rollback.
- Kiểm tra outbox/event ở đúng giai đoạn xử lý.
- Kiểm tra số lần tác dụng phụ và idempotency.

Không chỉ assert exception được ném. Một exception có thể xảy ra sau khi một phần dữ liệu đã commit. Cần đọc lại trạng thái và xác minh invariant.

Không assert toàn bộ object nếu có trường metadata không thuộc hợp đồng. Chọn các trường, quan hệ và aggregate có ý nghĩa; khi cần, assert cả số lượng và tập ID để phát hiện mất hoặc nhân đôi bản ghi.

## 24. Khi nào cần kiểm thử trên database thật?

Dùng database engine thật trong test khi mục tiêu liên quan đến semantics của database:
- Unique, foreign key, check và not-null constraints.
- Transaction, rollback và isolation.
- Locking, optimistic version và concurrency.
- Kiểu số, precision, collation và timezone.
- Trigger, generated column hoặc stored procedure.
- Query, index và migration.

In-memory database hoặc fake có thể khác engine production. Nếu dùng chúng, ghi rõ giới hạn và bổ sung test trên engine tương thích. Một test dùng mock repository không thể chứng minh database constraint đang tồn tại.

Không cần mọi unit test đều khởi tạo database. Chỉ dùng integration test ở nơi cần bằng chứng về persistence và transaction thật.

## 25. Các lỗi thường gặp khi thiết kế test dữ liệu

1. **Chỉ kiểm tra API response.** Bỏ sót dữ liệu sai hoặc tác dụng phụ đã commit.
2. **Chỉ test đường ghi qua service.** Không chứng minh constraint database bảo vệ mọi đường ghi.
3. **Mock repository khi kiểm tra FK/UNIQUE.** Mock không thực thi semantics database.
4. **Không test dữ liệu biên.** Bỏ sót lỗi >/>=, precision và null.
5. **Không phân biệt NULL với chuỗi rỗng.** Test không đúng miền dữ liệu.
6. **Không kiểm tra phạm vi unique key.** Bỏ sót tenant hoặc composite key.
7. **Chỉ test FK insert.** Bỏ qua update, delete và cascade.
8. **Không kiểm tra cardinality.** Quan hệ có thể sai dù FK hợp lệ.
9. **Tính expected bằng chính implementation.** Oracle lặp lại cùng lỗi.
10. **Không gây lỗi ở giữa transaction.** Không chứng minh rollback/atomicity.
11. **Dùng một connection để kiểm tra commit.** Có thể không quan sát được trạng thái client khác nhìn thấy.
12. **Dùng sleep để tạo race.** Test không xác định.
13. **Không kiểm soát isolation level.** Kết quả khác giữa engine hoặc môi trường.
14. **Bọc test trong transaction khiến commit thật không xảy ra.** Có thể che lỗi transaction.
15. **Không kiểm tra idempotency đồng thời.** Hai request có thể cùng tạo tác dụng phụ.
16. **Bỏ qua soft delete và dữ liệu lịch sử.** Unique/FK semantics có thể sai.
17. **Không kiểm tra migration.** Constraint có trong code nhưng thiếu ở schema thực.
18. **Cleanup không cô lập.** Test phụ thuộc thứ tự hoặc xóa nhầm dữ liệu.

## 26. Checklist thiết kế test cho constraint, quan hệ và invariant

- [ ] Mỗi quy tắc dữ liệu được viết thành điều kiện có thể kiểm tra.
- [ ] Đã phân biệt constraint schema, relationship, cardinality và business invariant.
- [ ] NOT NULL được kiểm tra riêng với empty string, missing và default.
- [ ] UNIQUE được kiểm tra đúng phạm vi, composite key và trường hợp đồng thời.
- [ ] CHECK có test biên và trường hợp NULL nếu liên quan.
- [ ] Foreign key được kiểm tra cho insert, update, delete và hành vi cascade.
- [ ] Cardinality và vòng đời cha-con được xác minh.
- [ ] Invariant nhiều bản ghi được tính từ oracle độc lập.
- [ ] Transaction được kiểm tra ở các điểm lỗi giữa chừng.
- [ ] Isolation/concurrency test dùng connection và đồng bộ có kiểm soát.
- [ ] Idempotency được kiểm tra cho retry và request đồng thời.
- [ ] Outbox/event được kiểm tra đúng ranh giới commit và publish.
- [ ] Tiền, số lượng, thời gian và precision có test biên phù hợp.
- [ ] Fixture độc lập, có thứ tự tạo và cleanup xác định.
- [ ] Test chạy trên database phù hợp khi cần xác minh semantics thật.
- [ ] Assertion kiểm tra dữ liệu đã lưu, không chỉ exception hoặc response.
- [ ] Test có liên kết tới yêu cầu và invariant được bảo vệ.

## 27. Bài tập áp dụng

Một hệ thống quản lý kho có các bảng Product, Warehouse, StockBalance, Reservation và OrderLine. Quy tắc:

- Mỗi StockBalance thuộc đúng một product và một warehouse.
- Cặp (product_id, warehouse_id) là duy nhất.
- Số lượng tồn và số lượng reservation không âm.
- Tổng reservation còn hiệu lực không vượt số lượng có thể giữ.
- Một OrderLine tham chiếu product tồn tại.
- Khi hai đơn cùng yêu cầu đơn vị hàng cuối, tối đa một reservation được xác nhận.

Hãy thực hiện:

1. Liệt kê NOT NULL, UNIQUE, CHECK và FOREIGN KEY cần có.
2. Viết test cho duplicate composite key và các giá trị âm/0/biên.
3. Thiết kế test cho quan hệ Product–StockBalance–Reservation–OrderLine.
4. Viết invariant về tồn kho khả dụng và tổng reservation.
5. Mô phỏng lỗi giữa lúc tạo reservation và cập nhật stock balance; xác định expected state.
6. Thiết kế hai transaction đồng thời giữ đơn vị cuối bằng barrier thay vì sleep.
7. Kiểm tra retry cùng idempotency key không tạo reservation trùng.
8. Chọn assertion và điểm đọc dữ liệu sau commit.
9. Xác định test nào cần database engine thật và test nào có thể dùng fake.

**Tiêu chí tự đánh giá:** Constraint được kiểm tra trực tiếp; quan hệ và cardinality có test riêng; invariant đúng sau thành công, từ chối và lỗi; transaction không để lại dữ liệu một phần; concurrency test xác định; expected result độc lập với implementation.

Thiết kế test cho dữ liệu cần nhìn xuyên suốt từ một cột, một quan hệ đến toàn bộ giao dịch. Khi constraint được kiểm tra trên database thật, quan hệ và cardinality được xác minh, invariant được tính độc lập và các đường lỗi giữa transaction được bao phủ, test cung cấp bằng chứng rằng dữ liệu vẫn nhất quán sau những thao tác thực tế và cạnh tranh.
