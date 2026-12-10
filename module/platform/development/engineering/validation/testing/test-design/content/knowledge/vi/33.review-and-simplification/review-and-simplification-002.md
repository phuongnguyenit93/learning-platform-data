# Tìm trường hợp trùng, thiếu hoặc mâu thuẫn

Trong **VALIDATION_TESTING_TEST_DESIGN**, một bộ test case cần bao phủ các quy tắc quan trọng với dữ liệu, điều kiện và kết quả mong đợi rõ ràng. Khi bộ test lớn dần, các trường hợp có thể bị lặp, bỏ sót hoặc mô tả những kết quả không thể đồng thời đúng. Những vấn đề này làm tăng chi phí thực thi và bảo trì, nhưng vẫn có thể để lọt lỗi quan trọng.

Rà soát và tối giản test case là quá trình so sánh các test với yêu cầu, quy tắc nghiệp vụ, rủi ro và nhau để xác định:

- **Trùng:** nhiều test kiểm tra cùng một hành vi trong cùng điều kiện và không tạo thêm bằng chứng có ý nghĩa.
- **Thiếu:** có yêu cầu, lớp dữ liệu, nhánh quyết định, trạng thái, ranh giới hoặc rủi ro chưa có test phù hợp.
- **Mâu thuẫn:** test, expected result, tiền điều kiện hoặc yêu cầu mô tả các hành vi không tương thích.

Mục tiêu không phải làm cho số lượng test nhỏ nhất. Mục tiêu là giữ lại các trường hợp tạo ra bằng chứng độc lập, bổ sung những khoảng trống có ý nghĩa và giải quyết mâu thuẫn dựa trên nguồn yêu cầu có thẩm quyền. Hai test trông giống nhau có thể vẫn cần thiết nếu kiểm tra hai quyền khác nhau, hai đường tích hợp khác nhau hoặc hai rủi ro khác nhau.

Sau bài học, người học có thể:

- Xây dựng cơ sở đối chiếu test với yêu cầu và quy tắc nghiệp vụ.
- Phát hiện test trùng về điều kiện, hành động, expected result và bằng chứng.
- Phân biệt test trùng thật với test có vẻ giống nhưng kiểm tra rủi ro khác nhau.
- Tìm khoảng trống coverage bằng ma trận truy vết và kỹ thuật thiết kế test.
- Phát hiện expected result, precondition và yêu cầu mâu thuẫn.
- Phân loại mâu thuẫn theo nguồn gốc và mức độ ảnh hưởng.
- Tối giản test bằng cách hợp nhất hoặc loại bỏ trường hợp dư thừa có căn cứ.
- Giữ nguyên độ bao phủ quan trọng và khả năng phát hiện lỗi sau khi tối giản.
- Ghi nhận quyết định, giả định và câu hỏi cần làm rõ.
- Duy trì liên kết giữa requirement, risk, test case và bằng chứng.

## 1. Vì sao cần rà soát bộ test?

Test case thường được tạo bởi nhiều người, ở nhiều thời điểm và từ nhiều nguồn: yêu cầu, bug report, phân tích rủi ro, kiểm thử thăm dò, API contract hoặc phản hồi vận hành. Khi các nguồn thay đổi, bộ test có thể tích lũy các trường hợp giống nhau, điều kiện cũ và expected không còn phù hợp.

### Hệ quả của test trùng

- Suite chạy lâu hơn mà không tăng khả năng phát hiện lỗi tương ứng.
- Cùng một quy tắc phải sửa ở nhiều nơi.
- Kết quả test có thể bị đếm trùng khi báo cáo coverage.
- Người review khó nhận ra đâu là trường hợp đại diện.
- Một thay đổi nhỏ có thể làm nhiều test cùng fail nhưng chỉ phản ánh một nguyên nhân.

### Hệ quả của test thiếu

- Một nhánh quyết định không được kiểm tra.
- Giá trị biên hoặc lớp dữ liệu không hợp lệ bị bỏ qua.
- Quyền truy cập, trạng thái hoặc tenant scope chưa được xác minh.
- Lỗi đã biết không có regression test.
- Coverage số lượng cao nhưng rủi ro quan trọng vẫn chưa được kiểm tra.

### Hệ quả của mâu thuẫn

- Hai test yêu cầu kết quả khác nhau cho cùng một điều kiện.
- Test pass/fail phụ thuộc vào cách hiểu của người thực thi.
- Người phát triển không biết hành vi nào là hợp đồng đúng.
- Một test có thể che giấu lỗi vì expected được viết theo giả định cũ.
- Nhóm có thể sửa implementation theo một test và làm sai yêu cầu thật.

Rà soát định kỳ giúp bộ test phản ánh trạng thái hiện hành của yêu cầu và rủi ro, đồng thời làm cho kết quả kiểm thử đáng tin cậy hơn.

## 2. Xác định phạm vi và nguồn chuẩn trước khi rà soát

Không thể kết luận test trùng, thiếu hoặc mâu thuẫn nếu chưa biết test đang bảo vệ yêu cầu nào và nguồn nào có thẩm quyền khi thông tin khác nhau.

### Thu thập đầu vào

Một lượt review thường cần:

- Requirement ID và nội dung yêu cầu hiện hành.
- Business rule, acceptance criteria và API/contract specification.
- Risk ID và mức ưu tiên.
- Danh sách test case, precondition, input, action và expected result.
- Kết quả thực thi và defect liên quan.
- Phiên bản hoặc trạng thái hiệu lực của tài liệu.

### Xác định thứ tự ưu tiên nguồn

Thứ tự có thể khác theo quy trình tổ chức, nhưng cần được thống nhất. Ví dụ:

1. Quyết định nghiệp vụ đã được phê duyệt hoặc hợp đồng có thẩm quyền.
2. Requirement và acceptance criteria đã được xác nhận.
3. API/schema/architecture contract được quản lý phiên bản.
4. Risk treatment hoặc security policy đã được phê duyệt.
5. Test case hiện có và ghi chú của người viết.
6. Hành vi quan sát được của implementation.

Implementation hiện tại không tự động là nguồn đúng nếu nó đang có defect. Test cũ cũng không tự động có thẩm quyền chỉ vì đã tồn tại lâu.

### Chốt phiên bản và phạm vi

Ghi:

- Phạm vi module, feature hoặc workflow.
- Phiên bản requirement/specification.
- Bộ test và phiên bản đang rà soát.
- Môi trường hoặc biến thể sản phẩm liên quan.
- Ngày review và người chịu trách nhiệm.

Nếu hai nguồn chính thức xung đột, ghi thành câu hỏi cần quyết định. Không tự chọn một expected chỉ để hoàn thành bảng review.

## 3. Chuẩn hóa test case để có thể so sánh

Test case thường được viết bằng cách diễn đạt khác nhau. Trước khi tìm trùng, chuyển mỗi trường hợp về một cấu trúc chung.

### Các trường cần chuẩn hóa

| Trường | Câu hỏi |
|---|---|
| Test ID | Trường hợp nào đang được review? |
| Requirement/Rule ID | Quy tắc nào được kiểm tra? |
| Risk ID | Rủi ro nào được giảm thiểu? |
| Preconditions | Trạng thái ban đầu là gì? |
| Input | Dữ liệu và biến thể nào được dùng? |
| Action | Hành động chính nào được thực hiện? |
| Expected result | Kết quả nào phải xảy ra? |
| Observable evidence | Đọc response, state, event hay audit nào? |
| Environment/scope | Vai trò, tenant, cấu hình hoặc nền tảng nào áp dụng? |

### Chuẩn hóa cách diễn đạt

Ví dụ:

- “Không cho lưu khi thiếu email.”
- “Email rỗng phải bị validation từ chối.”
- “Gửi request không có email và nhận lỗi bắt buộc.”

Ba mô tả có thể cùng nói về một quy tắc. Hãy chuẩn hóa thành:

~~~text
Rule: email is required
Precondition: registration form is available
Input: email is absent
Action: submit registration
Expected: validation error; no customer record is created
Evidence: response validation code and database state
~~~

### Không bỏ mất khác biệt có ý nghĩa

Khi chuẩn hóa, giữ lại:

- Vai trò hoặc principal.
- Tenant hoặc ownership scope.
- Loại dữ liệu và giá trị biên.
- Trạng thái ban đầu.
- Kênh gọi hoặc giao thức.
- Mức side effect.
- Nguồn dữ liệu được đọc.

Nếu xóa các thuộc tính này, hai test khác rủi ro có thể bị coi nhầm là trùng.

## 4. Phát hiện test trùng ở mức ý nghĩa

Test trùng không chỉ là hai dòng có cùng tên hoặc cùng input. Cần so sánh mục tiêu và bằng chứng mà test tạo ra.

### Các chiều so sánh

Hai test có khả năng trùng nếu chúng cùng:

- Kiểm tra một requirement/rule.
- Có precondition tương đương.
- Dùng cùng lớp input hoặc cùng giá trị đại diện.
- Thực hiện cùng hành động.
- Mong đợi cùng kết quả.
- Quan sát cùng loại bằng chứng.
- Không bao phủ thêm rủi ro hoặc biến thể độc lập.

### Ví dụ test trùng

| Test | Input | Action | Expected |
|---|---|---|---|
| TC-REG-01 | Email rỗng | Submit registration | Validation error; không tạo user |
| TC-REG-09 | Không gửi trường email | Submit registration | Validation error; không tạo user |

Nếu “email rỗng” và “không gửi trường” thuộc cùng lớp theo contract và cùng kiểm tra một rule, hai test có thể được hợp nhất hoặc một test trở thành data row của parameterized test.

### Ví dụ không trùng dù giống nhau

| Test | Khác biệt quan trọng | Vì sao giữ riêng |
|---|---|---|
| User A đọc hóa đơn của A | Chủ sở hữu hợp lệ | Kiểm tra allow path |
| User A đọc hóa đơn của B | Khác chủ sở hữu | Kiểm tra object authorization |
| Admin tenant A đọc hóa đơn tenant A | Vai trò admin | Kiểm tra quyền quản trị trong scope |
| Admin tenant A đọc hóa đơn tenant B | Khác tenant | Kiểm tra tenant isolation |

Input có thể đều là invoice ID, nhưng actor, ownership và expected khác nhau.

### Phân loại mức trùng

- **Exact duplicate:** cùng precondition, input, action và expected.
- **Semantic duplicate:** diễn đạt hoặc ID khác nhau nhưng kiểm tra cùng điều kiện và bằng chứng.
- **Partial overlap:** có phần coverage chung nhưng mỗi test còn một mục tiêu riêng.
- **Intentional overlap:** cố ý kiểm tra cùng rule qua nhiều lớp hoặc boundary khác nhau.

Chỉ exact và semantic duplicate mới là ứng viên loại bỏ rõ ràng. Partial overlap cần phân tích. Intentional overlap phải ghi lý do.

## 5. Phân biệt trùng lặp với kiểm tra chéo có chủ đích

Một quy tắc quan trọng có thể cần được xác minh ở nhiều lớp:

- Unit test kiểm tra logic domain.
- Repository test kiểm tra constraint và mapping.
- API test kiểm tra contract bên ngoài.
- Integration test kiểm tra transaction hoặc event.

Các test này cùng liên quan một rule nhưng không nhất thiết trùng vì chúng cung cấp bằng chứng khác nhau.

### Ví dụ cùng rule ở nhiều lớp

Rule: tổng tiền hoàn không vượt tổng tiền đã thu.

| Lớp | Hành động | Bằng chứng |
|---|---|---|
| Unit | Gọi domain method với số tiền vượt giới hạn | Domain từ chối |
| API | Gửi request refund vượt giới hạn | Response theo contract |
| Integration | Thực hiện refund qua transaction | Không có refund record/side effect trái phép |

Không xóa hai lớp chỉ vì cả ba cùng có expected “từ chối”. Chúng bảo vệ các boundary khác nhau.

### Kiểm tra cùng rule qua nhiều giao thức

Nếu hệ thống cho phép cập nhật qua REST và message consumer, có thể cần test ở cả hai đường. Quy tắc chung không bảo đảm cả hai đường đều thực thi cùng kiểm soát.

### Ghi lý do overlap

Khi giữ các test có overlap, ghi:

- Boundary khác nhau.
- Rủi ro khác nhau.
- Bằng chứng khác nhau.
- Regression history.
- Khác biệt môi trường hoặc cấu hình.

Điều này giúp người review sau không xóa nhầm test quan trọng.

## 6. Tìm test thiếu bằng ma trận truy vết

Ma trận truy vết nối yêu cầu với test. Một requirement không có test phù hợp là tín hiệu thiếu coverage; một test không có nguồn yêu cầu hoặc rủi ro cũng cần được xem xét.

### Ma trận requirement-test

| Requirement | Test ID | Coverage |
|---|---|---|
| REQ-01: Email bắt buộc | TC-REG-01, TC-REG-02 | Có |
| REQ-02: Email phải đúng định dạng | TC-REG-03 | Có |
| REQ-03: Email duy nhất | — | Thiếu |
| REQ-04: User mới có trạng thái PENDING | TC-REG-05 | Có |

REQ-03 chưa có test. Cần bổ sung trường hợp email đã tồn tại và xác minh không tạo user trùng.

### Hai hướng truy vết

- **Forward traceability:** mỗi requirement/risk có test tương ứng không?
- **Backward traceability:** mỗi test có requirement, rule, risk hoặc defect giải thích vì sao nó tồn tại không?

Forward traceability tìm test thiếu. Backward traceability tìm test mồ côi, test lỗi thời hoặc test chỉ phản ánh chi tiết implementation không còn cần thiết.

### Phân biệt “có liên kết” với “được bao phủ”

Một requirement có Test ID trong bảng chưa chắc đã được bao phủ. Test có thể chỉ kiểm tra một nhánh hoặc dùng input không đại diện. Cần đọc điều kiện và expected result, không chỉ đếm liên kết.

### Ghi coverage theo trạng thái

Có thể dùng:

- Covered: có test phù hợp và có bằng chứng.
- Partial: chỉ kiểm tra một phần điều kiện hoặc biến thể.
- Missing: chưa có test phù hợp.
- Blocked: chưa thể kiểm tra vì thiếu môi trường hoặc quyết định.
- Not applicable: có lý do được xác nhận vì sao không áp dụng.

Không gán Covered chỉ vì có test cùng tên hoặc cùng module.

## 7. Tìm khoảng trống theo kỹ thuật thiết kế test

Ma trận requirement-test cho biết yêu cầu nào chưa có test, nhưng không luôn chỉ ra nhánh dữ liệu nào còn thiếu. Kết hợp các kỹ thuật thiết kế để tìm khoảng trống sâu hơn.

### Equivalence partitioning

Với mỗi input, liệt kê các lớp hợp lệ và không hợp lệ. Kiểm tra xem mỗi lớp có đại diện phù hợp chưa.

Ví dụ tuổi hợp lệ từ 18 đến 65:

| Lớp | Ví dụ | Trạng thái |
|---|---:|---|
| Nhỏ hơn 18 | 17 | Cần test |
| Từ 18 đến 65 | 30 | Có thể đã test |
| Lớn hơn 65 | 66 | Cần test |
| Không phải số | "abc" | Cần test nếu input cho phép kiểu này |
| Thiếu/null | null | Cần test theo contract |

### Boundary value analysis

Kiểm tra ngay dưới, tại và ngay trên biên:

- 17, 18, 19.
- 64, 65, 66.

Nếu chỉ có test tuổi 30, lớp hợp lệ đã có đại diện nhưng các biên chưa được kiểm tra.

### Decision table

Liệt kê điều kiện và kết quả. Tìm tổ hợp điều kiện chưa có test hoặc có expected không thống nhất.

Ví dụ giảm giá thành viên:

| Thành viên? | Đơn từ 500.000? | Expected |
|---|---|---|
| Có | Có | Giảm 10% |
| Có | Không | Giảm 5% |
| Không | Có | Giảm 2% |
| Không | Không | Không giảm |

Nếu chỉ có hai hàng test, cần xác định hai tổ hợp còn thiếu.

### State transition

Liệt kê trạng thái và chuyển tiếp hợp lệ/không hợp lệ. Kiểm tra test có bao phủ cả transition được phép và transition bị từ chối.

Ví dụ:

~~~text
PENDING -> CONFIRMED
PENDING -> CANCELLED
CONFIRMED -> SHIPPED
SHIPPED -> CANCELLED  // không hợp lệ theo rule giả định
~~~

Một test kiểm tra PENDING sang CONFIRMED không chứng minh các chuyển tiếp còn lại.

### Risk-based coverage

Đối chiếu test với rủi ro có tác động cao: mất tiền, rò dữ liệu, vượt quyền, mất dữ liệu, retry trùng hoặc phục hồi sai. Ưu tiên khoảng trống ở rủi ro cao trước khi thêm các trường hợp ít tác động.

## 8. Phát hiện mâu thuẫn trong expected result

Mâu thuẫn phổ biến nhất là cùng một điều kiện nhưng các test kỳ vọng kết quả khác nhau.

### Ví dụ

Yêu cầu: đơn PENDING_PAYMENT không được giao.

| Test | Precondition | Action | Expected |
|---|---|---|---|
| TC-ORD-04 | PENDING_PAYMENT | Request shipment | Từ chối |
| TC-ORD-12 | PENDING_PAYMENT | Request shipment | Tạo shipment |

Hai expected không thể cùng đúng nếu các điều kiện còn lại tương đương. Cần kiểm tra:

- Có khác phiên bản requirement không?
- Có khác actor, role hoặc tenant không?
- Có feature flag hoặc cấu hình làm thay đổi rule không?
- Một test có dùng trạng thái ban đầu khác nhưng ghi thiếu không?
- Có một test cũ chưa được cập nhật không?

Nếu không có khác biệt hợp lệ, ghi mâu thuẫn và yêu cầu chủ sở hữu requirement quyết định. Không tự chọn expected thuận tiện hơn.

### Mâu thuẫn giữa response và state

Một test có thể kỳ vọng HTTP 200 nhưng database không đổi, trong khi yêu cầu nói thao tác đã được lưu. Hoặc response báo lỗi nhưng side effect vẫn được tạo.

Review phải so sánh:

- Response/API contract.
- Persisted state.
- Event/message.
- Audit record.
- Side effect bị cấm.

Các kết quả phải nhất quán với định nghĩa thành công/thất bại của workflow.

### Mâu thuẫn về thời điểm

Một test có thể kỳ vọng dữ liệu xuất hiện ngay, test khác cho phép eventual consistency. Cần xác định consistency contract và thời điểm assertion. Không coi hai test mâu thuẫn nếu một test kiểm tra primary ngay sau commit và test kia kiểm tra replica sau thời gian hội tụ.

## 9. Phát hiện mâu thuẫn trong precondition và dữ liệu

Test có thể mô tả trạng thái đầu vào không thể tồn tại hoặc vi phạm ràng buộc.

### Mâu thuẫn dữ liệu

Ví dụ:

- Customer có status DELETED nhưng test giả định customer đang ACTIVE.
- Order thuộc tenant A nhưng owner lại là user chỉ thuộc tenant B, trong khi rule cấm quan hệ này.
- Payment có status REFUNDED nhưng test giả định chưa từng capture.
- Version là 4 nhưng expected nói update thành công dựa trên version 2.

### Mâu thuẫn giữa các điều kiện

Một test có thể ghi:

- “Người dùng chưa xác thực” và “token hợp lệ đã được cấp”.
- “Tài khoản bị khóa” và “đăng nhập thành công bình thường”.
- “Không có sản phẩm trong kho” và “đơn được xác nhận ngay”.

Những điều kiện này có thể hợp lệ trong một scenario đặc biệt, nhưng phải giải thích quan hệ và expected. Nếu không, precondition cần sửa.

### Kiểm tra tính khả thi của fixture

Hỏi:

- Các record có thể cùng tồn tại theo schema và business rule không?
- Quan hệ foreign key và ownership có hợp lệ không?
- Timestamp và trạng thái có đúng thứ tự không?
- Version, counter và event sequence có nhất quán không?
- Test setup có thể tạo ra trạng thái này không?

Fixture không thể tạo được thường là dấu hiệu test mô tả sai hoặc thiếu bước chuẩn bị.

## 10. Phát hiện mâu thuẫn giữa requirement và test

Mâu thuẫn có thể xuất hiện khi test cũ không theo kịp requirement mới hoặc requirement chưa được thống nhất.

### Các tình huống thường gặp

- Requirement đổi ngưỡng nhưng test vẫn dùng giá trị cũ.
- Acceptance criteria nói deny nhưng API contract mô tả allow.
- Security policy yêu cầu tenant isolation nhưng test chỉ kiểm tra role.
- Một tài liệu cho phép cache stale trong 5 phút, tài liệu khác yêu cầu read-after-write tức thì.
- Một test giả định retry ba lần, policy mới chỉ cho hai attempts.

### Cách xử lý

1. Ghi chính xác hai nguồn và phiên bản.
2. Xác định nguồn có thẩm quyền theo quy trình.
3. Đánh giá test nào bị ảnh hưởng.
4. Tạo câu hỏi cần quyết định nếu nguồn chính thức chưa rõ.
5. Cập nhật requirement hoặc test sau khi có quyết định.
6. Ghi lại lý do và liên kết thay đổi.

Không sửa test để khớp implementation nếu implementation chưa được xác nhận là đúng.

## 11. Phân loại và ưu tiên phát hiện

Không phải mọi trùng lặp, thiếu coverage hoặc mâu thuẫn đều có mức ảnh hưởng như nhau.

### Mức độ trùng

- Low: hai test gần giống nhưng khác mô tả hoặc metadata.
- Medium: overlap lớn, có thể hợp nhất sau khi xác minh.
- High: exact duplicate, làm tăng chi phí mà không thêm bằng chứng.

### Mức độ thiếu

- Critical: thiếu test cho rủi ro nghiêm trọng như phân quyền, giao dịch tài chính hoặc mất dữ liệu.
- High: thiếu nhánh nghiệp vụ quan trọng hoặc boundary.
- Medium: thiếu biến thể ít phổ biến nhưng có tác động đáng kể.
- Low: thiếu trường hợp hiếm, ít tác động hoặc đã được bảo vệ ở lớp khác.

### Mức độ mâu thuẫn

- Critical: hai expected đối lập có thể dẫn đến hành vi nguy hiểm.
- High: mâu thuẫn về quyền, dữ liệu, tiền hoặc trạng thái chính.
- Medium: khác biệt về thông báo, timing hoặc xử lý phụ trợ.
- Low: tên, mô tả hoặc metadata không nhất quán nhưng không đổi hành vi.

### Ma trận ưu tiên

| Phát hiện | Tác động | Hành động |
|---|---|---|
| Thiếu test authorization chéo tenant | Rất cao | Bổ sung và review sớm |
| Expected cho cùng trạng thái vừa allow vừa deny | Cao | Chặn kết luận cho tới khi làm rõ |
| Exact duplicate trong unit suite | Thấp/trung bình | Hợp nhất sau khi kiểm tra traceability |
| Thiếu test cho thông báo phụ | Thấp | Xếp theo rủi ro và thời gian |

Ưu tiên dựa trên tác động, khả năng xảy ra, exposure và mức độ phát hiện, không chỉ dựa vào số lượng test bị ảnh hưởng.

## 12. Tối giản test mà không làm mất coverage

Tối giản có thể là xóa duplicate, hợp nhất data row, thay fixture dư thừa hoặc chia một test quá rộng. Mọi thay đổi cần bảo toàn các mục tiêu và bằng chứng cần thiết.

### Điều kiện trước khi loại bỏ

Trước khi xóa test, xác nhận:

- Không có requirement/risk riêng chỉ test đó bao phủ.
- Không có boundary hoặc lớp test khác.
- Không có regression history quan trọng.
- Không có cấu hình hoặc actor khác.
- Bằng chứng của test được giữ lại đã bao phủ đầy đủ mục tiêu.

### Hợp nhất thành parameterized test

Các trường hợp cùng hành vi và cùng cấu trúc expected có thể thành nhiều data row:

~~~text
cases:
    email missing      -> required validation error
    email empty        -> required validation error
    email whitespace   -> required validation error

for each case:
    Arrange: create registration input
    Act: submit
    Assert: expected validation response and no record
~~~

Chỉ hợp nhất nếu contract xem các input đó tương đương. Nếu whitespace được trim và xử lý khác, cần giữ expected riêng.

### Hợp nhất fixture, không hợp nhất mục tiêu

Hai test có thể dùng chung factory nhưng vẫn cần test riêng vì kiểm tra allow và deny, hoặc kiểm tra hai trạng thái khác nhau. Tái sử dụng helper không có nghĩa gộp test.

### Loại bỏ assertion dư

Nếu nhiều assertion lặp cùng một bằng chứng, có thể giữ một assertion rõ nhất. Nhưng không bỏ assertion cho bất biến khác như state, audit hoặc side effect.

### Tối giản không đồng nghĩa giảm số test bằng mọi giá

Nếu một test bổ sung bảo vệ một rủi ro mới, hãy giữ nó dù test suite tăng. Mục tiêu là tỷ lệ bằng chứng hữu ích trên chi phí, không phải số test nhỏ nhất.

## 13. Đánh giá tác động trước và sau khi tối giản

Mọi thay đổi test cần có lý do và đánh giá coverage bị ảnh hưởng.

### Trước khi thay đổi

Ghi:

- Test ID bị xem xét.
- Requirement và risk được liên kết.
- Các lớp dữ liệu, boundary và state được bao phủ.
- Lịch sử defect hoặc lý do tồn tại.
- Test nào có thể thay thế bằng chứng.

### Sau khi thay đổi

Xác minh:

- Mỗi requirement/risk quan trọng vẫn có test.
- Các lớp equivalence và boundary cần thiết vẫn có đại diện.
- Decision rule và transition quan trọng không bị mất.
- Expected result vẫn rõ.
- Test mới hoặc data row có thể chạy và truy vết.
- Không phát sinh phụ thuộc giữa test.

### Coverage delta

Có thể ghi thay đổi:

| Chỉ số | Trước | Sau | Giải thích |
|---|---:|---:|---|
| Test case | 42 | 36 | Hợp nhất 6 duplicate đã xác minh |
| Requirement được cover | 18/20 | 18/20 | Không giảm |
| Risk cao có test | 9/9 | 9/9 | Giữ nguyên |
| Boundary được cover | 14/16 | 14/16 | Hai boundary còn thiếu được ghi nhận |
| Test không có trace | 3 | 1 | Hai test đã được liên kết hoặc loại bỏ |

Số liệu chỉ là ví dụ. Không nên dùng số test giảm làm chỉ số thành công duy nhất.

## 14. Sử dụng kết quả thực thi để phát hiện vấn đề

Kết quả chạy test có thể cung cấp tín hiệu về duplicate, missing hoặc contradictory case, nhưng không thay thế việc đọc nội dung.

### Test luôn pass nhưng không tạo bằng chứng mới

Một test có thể lặp lại cùng assertion, cùng fixture và cùng boundary. Kiểm tra coverage, mutation result hoặc thay đổi đầu vào để xem test có phát hiện lỗi khác biệt không.

### Nhiều test fail cùng một nguyên nhân

Có thể là duplicate hoặc shared dependency, nhưng cũng có thể là nhiều boundary thực sự cùng bị ảnh hưởng. So sánh precondition và evidence trước khi hợp nhất.

### Test flaky hoặc kết quả trái nhau

Kiểm tra:

- Data race hoặc shared state.
- Environment/config khác nhau.
- Thời điểm assertion.
- Replica/cache consistency.
- Seed và thứ tự thực thi.
- Expected dựa trên giả định không được ghi.

Không gọi hai test là mâu thuẫn chỉ vì một lần chạy pass và lần khác fail. Mâu thuẫn là xung đột trong đặc tả hoặc expected dưới điều kiện tương đương; flaky behavior là tính không ổn định cần điều tra.

### Mutation và defect history

Nếu có dữ liệu mutation testing, xem test nào phát hiện cùng một nhóm thay đổi và test nào bắt được mutant độc nhất. Nếu một test là test duy nhất phát hiện một lỗi quan trọng, không nên loại chỉ vì input gần giống test khác.

Defect history cũng giúp nhận diện regression test cần giữ dù hiện tại có vẻ overlap.

## 15. Ví dụ review: đăng ký tài khoản

Yêu cầu:

- Email bắt buộc và đúng định dạng.
- Email không được trùng.
- User mới có trạng thái PENDING.
- Không tạo record khi validation thất bại.

### Bộ test ban đầu

| Test ID | Input | Expected |
|---|---|---|
| TC-REG-01 | Email không có trường | Required error; không tạo user |
| TC-REG-02 | Email là chuỗi rỗng | Required error; không tạo user |
| TC-REG-03 | Email sai định dạng | Format error; không tạo user |
| TC-REG-04 | Email đã tồn tại | Duplicate error; không tạo user mới |
| TC-REG-05 | Email hợp lệ, mới | Tạo user PENDING |
| TC-REG-06 | Email không có trường | Required error; không tạo user |

### Phát hiện

- TC-REG-01 và TC-REG-06 có vẻ là exact duplicate nếu precondition, endpoint và expected giống nhau.
- TC-REG-02 có thể trùng về ý nghĩa với TC-REG-01 nếu contract coi absent và empty cùng lớp; nếu khác, giữ riêng.
- TC-REG-04 kiểm tra uniqueness, không trùng với validation format.
- Chưa có test cho email chỉ gồm whitespace nếu contract có quy tắc trim.
- Chưa có test xác minh status mặc định PENDING sau khi đọc dữ liệu đã lưu qua context mới.

### Đề xuất sau review

| Test ID | Hành động | Quyết định |
|---|---|---|
| TC-REG-01 | Giữ một đại diện absent/empty theo contract | Hợp nhất TC-REG-06 nếu tương đương |
| TC-REG-02 | Giữ nếu empty khác absent | Chờ xác nhận rule |
| TC-REG-03 | Giữ | Lớp invalid format riêng |
| TC-REG-04 | Giữ | Kiểm tra duplicate business key |
| TC-REG-05 | Bổ sung read-back state assertion | Tăng bằng chứng persistence |
| TC-REG-07 | Thêm whitespace nếu rule yêu cầu | Bổ sung coverage |

Không xóa TC-REG-02 trước khi xác minh semantics của absent và empty.

## 16. Ví dụ review: trạng thái đơn hàng

Giả sử rule:

- PENDING_PAYMENT có thể chuyển sang CONFIRMED khi thanh toán thành công.
- PENDING_PAYMENT có thể chuyển sang CANCELLED.
- SHIPPED không thể chuyển về CANCELLED.

### Test ban đầu

| Test ID | Initial state | Action | Expected |
|---|---|---|---|
| TC-ORD-01 | PENDING_PAYMENT | Confirm with CAPTURED | CONFIRMED |
| TC-ORD-02 | PENDING_PAYMENT | Confirm with CAPTURED | CONFIRMED |
| TC-ORD-03 | PENDING_PAYMENT | Cancel | CANCELLED |
| TC-ORD-04 | SHIPPED | Cancel | Rejected; remains SHIPPED |
| TC-ORD-05 | SHIPPED | Cancel | CANCELLED |

### Phát hiện

- TC-ORD-01 và TC-ORD-02 có thể trùng nếu actor, payment state và expected giống nhau.
- TC-ORD-04 và TC-ORD-05 mâu thuẫn dưới cùng điều kiện.
- Chưa có test payment DECLINED giữ đơn ở trạng thái không được xác nhận.
- Chưa có test transition không hợp lệ từ CONFIRMED về PENDING_PAYMENT nếu rule cấm.

### Cách xử lý

1. So sánh metadata và precondition của TC-ORD-01/02 trước khi hợp nhất.
2. Đối chiếu TC-ORD-04/05 với state transition policy.
3. Ghi mâu thuẫn và yêu cầu chủ sở hữu rule xác nhận nếu tài liệu không rõ.
4. Bổ sung test cho nhánh thanh toán bị từ chối và transition còn thiếu.
5. Chạy lại test sau khi cập nhật expected.

## 17. Ghi nhận quyết định review

Mỗi phát hiện cần có trạng thái và lý do để tránh cùng một vấn đề bị thảo luận lại.

### Các loại quyết định

- Keep: giữ nguyên vì có coverage độc lập.
- Merge: hợp nhất vào test hoặc data set khác.
- Remove: loại bỏ vì exact/semantic duplicate đã được xác minh.
- Add: bổ sung test cho khoảng trống.
- Rewrite: sửa precondition, action hoặc expected.
- Clarify: chờ chủ sở hữu yêu cầu giải quyết mâu thuẫn.
- Defer: chưa xử lý do thiếu môi trường hoặc ngoài phạm vi, có owner và thời hạn.

### Nội dung decision record

Ghi:

- Review ID và ngày.
- Test ID bị ảnh hưởng.
- Requirement/risk liên quan.
- Phân loại: duplicate, missing hoặc conflict.
- Bằng chứng và phân tích.
- Quyết định.
- Người phê duyệt nếu cần.
- Test hoặc tài liệu được cập nhật.
- Coverage delta.

### Không âm thầm xóa test

Khi loại bỏ test, giữ lịch sử hoặc decision record theo quy trình quản lý test. Nếu test từng phát hiện defect, liên kết defect và giải thích bằng chứng được bảo toàn ở đâu.

## 18. Mẫu review và ma trận truy vết

### Mẫu phát hiện

| Trường | Nội dung |
|---|---|
| Finding ID | Mã phát hiện |
| Type | Duplicate, Missing hoặc Contradictory |
| Test IDs | Các test liên quan |
| Requirement/Rule ID | Nguồn quy tắc |
| Risk ID | Rủi ro liên quan |
| Evidence | Precondition, input, action, expected hoặc run result |
| Impact | Ảnh hưởng đến coverage, chi phí hoặc quyết định |
| Recommendation | Keep, Merge, Remove, Add, Rewrite hoặc Clarify |
| Owner | Người xử lý |
| Status | Open, Accepted, Resolved hoặc Deferred |

### Mẫu test review record

~~~text
Review ID:
Scope:
Requirement/spec version:
Reviewer:
Date:

Test ID:
Requirement / Rule / Risk ID:
Preconditions:
Input class / boundary:
Action:
Expected result:
Observable evidence:

Duplicate analysis:
- Candidate test IDs:
- Same behavior?
- Same boundary?
- Same evidence?
- Unique risk or regression value?

Coverage analysis:
- Covered classes:
- Missing classes:
- Missing boundaries:
- Missing decisions/transitions:

Conflict analysis:
- Conflicting source/test:
- Exact condition:
- Authority/version:
- Clarification needed:

Decision:
Rationale:
Coverage delta:
Follow-up owner:
~~~

### Ma trận review ví dụ

| Requirement | Test hiện có | Phát hiện | Quyết định |
|---|---|---|---|
| REQ-REG-01 Email bắt buộc | TC-REG-01, 02, 06 | 01/06 có thể trùng | So sánh và hợp nhất nếu tương đương |
| REQ-REG-02 Email duy nhất | TC-REG-04 | Có coverage | Giữ |
| REQ-REG-03 User mới PENDING | TC-REG-05 | Thiếu read-back persistence | Bổ sung assertion |
| REQ-ORDER-01 SHIPPED không hủy | TC-ORD-04, 05 | Expected mâu thuẫn | Clarify và sửa theo rule đã xác nhận |
| REQ-ORDER-02 Payment DECLINED | — | Missing | Thêm test |

Các ID và dữ liệu trong ví dụ chỉ để minh họa.

## 19. Quy trình rà soát và tối giản bộ test

1. **Chốt nguồn chuẩn:** thu thập requirement, rule, risk và phiên bản có hiệu lực.
2. **Chuẩn hóa test:** đưa precondition, input, action, expected và evidence về cùng cấu trúc.
3. **Lập ma trận truy vết:** nối requirement/risk với test hiện có.
4. **Tìm duplicate:** so sánh ý nghĩa, boundary, actor, state và bằng chứng.
5. **Tìm missing:** kiểm tra equivalence class, boundary, decision, transition và risk.
6. **Tìm contradiction:** so sánh expected, precondition và nguồn yêu cầu.
7. **Phân loại và ưu tiên:** đánh giá tác động và mức độ khẩn cấp.
8. **Đề xuất thay đổi:** keep, merge, remove, add, rewrite hoặc clarify.
9. **Đánh giá coverage delta:** chứng minh không mất coverage quan trọng.
10. **Cập nhật và chạy xác minh:** thực thi test bị ảnh hưởng và kiểm tra traceability.
11. **Lưu decision record:** ghi lý do, owner và trạng thái xử lý.

## 20. Checklist trước khi hoàn tất review

- [ ] Phạm vi và phiên bản requirement/spec đã được xác định.
- [ ] Có nguồn chuẩn để giải quyết expected mâu thuẫn.
- [ ] Test case được chuẩn hóa về precondition, input, action, expected và evidence.
- [ ] Duplicate được đánh giá theo ý nghĩa, không chỉ theo tên hoặc ID.
- [ ] Overlap có chủ đích giữa unit/API/integration được giữ hoặc ghi lý do.
- [ ] Test thiếu được tìm bằng ma trận truy vết.
- [ ] Equivalence class và boundary quan trọng có đại diện.
- [ ] Decision table và state transition có coverage cần thiết.
- [ ] Rủi ro cao có test phù hợp.
- [ ] Expected result được so sánh với persisted state và side effect khi cần.
- [ ] Mâu thuẫn precondition và dữ liệu được phát hiện.
- [ ] Mâu thuẫn giữa requirement và test có owner làm rõ.
- [ ] Không tự chọn expected khi nguồn chính thức chưa thống nhất.
- [ ] Mọi test bị merge/remove có lý do và bằng chứng thay thế.
- [ ] Coverage delta được đánh giá trước và sau thay đổi.
- [ ] Test regression quan trọng vẫn được bảo toàn.
- [ ] Decision record có người xử lý và trạng thái.
- [ ] Requirement, risk, test và evidence vẫn truy vết được.

## Kết luận

Rà soát test case cần tìm ba loại vấn đề bằng cách đối chiếu ý nghĩa của test với requirement, risk và bằng chứng: trường hợp trùng, khoảng trống coverage và mâu thuẫn. Test giống nhau về tên hoặc input chưa chắc là duplicate nếu khác actor, boundary, lớp kiểm thử hoặc rủi ro. Test thiếu cần được tìm bằng ma trận truy vết cùng equivalence partitioning, boundary, decision table và state transition. Khi có expected xung đột, phải xác định nguồn chuẩn và làm rõ trước khi sửa. Tối giản chỉ có giá trị khi giảm phần dư thừa mà vẫn giữ nguyên các bằng chứng cần thiết và khả năng truy vết.
