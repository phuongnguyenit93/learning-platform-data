# Định danh, ưu tiên và liên kết test với yêu cầu

## Mục tiêu và phạm vi

Một bộ kiểm thử có thể chứa hàng trăm hoặc hàng nghìn test case. Khi số lượng tăng, nhóm cần trả lời được ba câu hỏi: trường hợp kiểm thử nào đang được nói đến, trường hợp nào cần thực hiện trước và mỗi trường hợp đang xác minh yêu cầu nào. Ba câu hỏi này tương ứng với **định danh test case**, **ưu tiên kiểm thử** và **truy vết giữa test với yêu cầu**.

Định danh giúp tham chiếu ổn định đến từng test case trong kế hoạch, báo cáo lỗi và lịch sử thực thi. Ưu tiên giúp phân bổ thời gian và nguồn lực vào những kiểm tra có giá trị cao nhất. Truy vết cho biết yêu cầu nào đã có kiểm thử, test case nào đang chứng minh một quy tắc cụ thể và thay đổi ở một yêu cầu sẽ ảnh hưởng đến những phần nào của bộ kiểm thử.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, ba hoạt động này hỗ trợ biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng. Một test case được viết tốt nhưng không có định danh ổn định sẽ khó quản lý; một bộ kiểm thử có định danh nhưng không có ưu tiên sẽ khó sắp xếp khi thời gian hạn chế; một bộ kiểm thử có nhiều trường hợp nhưng không liên kết với yêu cầu sẽ khó chứng minh mức độ bao phủ.

Sau bài học, người học có thể:

- Thiết kế quy ước định danh test case ổn định, dễ đọc và không phụ thuộc quá mức vào cấu trúc dự án.
- Phân biệt định danh test case với tên, mã yêu cầu, mã lần chạy và mã lỗi.
- Xác định mức ưu tiên dựa trên rủi ro, tác động nghiệp vụ và điều kiện thực thi.
- Phân biệt ưu tiên test case với độ nghiêm trọng của lỗi và mức ưu tiên của yêu cầu.
- Xây dựng ma trận truy vết hai chiều giữa yêu cầu, điều kiện kiểm thử và test case.
- Phát hiện yêu cầu chưa được kiểm thử, test case không có nguồn và liên kết lỗi thời.
- Phân tích tác động khi yêu cầu, thiết kế hoặc dữ liệu kiểm thử thay đổi.
- Duy trì định danh, ưu tiên và truy vết trong suốt vòng đời kiểm thử.

## 1. Định danh test case là gì?

**Định danh test case (test case identification)** là việc gán một mã duy nhất cho mỗi test case để có thể tham chiếu đến nó một cách nhất quán trong tài liệu, công cụ quản lý kiểm thử, báo cáo thực thi, lỗi và lịch sử thay đổi.

Một test case thường có ít nhất hai thành phần nhận diện:

- **Test case ID:** mã duy nhất, ổn định, dùng để tham chiếu.
- **Test case title:** tên mô tả mục tiêu hoặc hành vi cần xác minh, giúp con người hiểu nhanh nội dung.

Ví dụ:

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-ORD-014 |
| Title | Từ chối tạo đơn khi giỏ hàng rỗng |
| Requirement ID | REQ-ORD-003 |
| Test condition ID | COND-ORD-007 |
| Priority | High |
| Test level | System |
| Test type | Functional |

Mã TC-ORD-014 nhận diện duy nhất trường hợp. Tên mô tả hành vi. REQ-ORD-003 cho biết nguồn yêu cầu. Các trường còn lại mô tả mục tiêu và cách quản lý test case. Không nên gộp mọi thông tin vào một chuỗi ID dài, vì các thuộc tính như ưu tiên, cấp độ hoặc liên kết yêu cầu có thể thay đổi theo thời gian.

### 1.1. Vì sao cần ID ổn định?

ID ổn định giúp:

- Tham chiếu test case trong trao đổi và báo cáo mà không phụ thuộc tên có thể được chỉnh sửa.
- Liên kết test case với requirement, defect, test run, test suite và bằng chứng.
- Theo dõi lịch sử thay đổi khi nội dung hoặc tên test case được cập nhật.
- Phân biệt các trường hợp có tên gần giống nhau.
- Tìm kiếm, lọc và tổng hợp kết quả trên nhiều phiên bản sản phẩm.
- Tránh nhầm lẫn khi nhiều nhóm cùng làm việc trên một bộ kiểm thử.

Nếu tên test case thay đổi từ “Kiểm tra tạo đơn lỗi” thành “Từ chối tạo đơn khi giỏ hàng rỗng”, ID vẫn có thể giữ nguyên nếu mục tiêu kiểm thử và phạm vi cơ bản không đổi. Các báo cáo cũ vì thế vẫn trỏ đến đúng trường hợp.

### 1.2. Phân biệt các loại mã

| Loại mã | Nhận diện điều gì? | Ví dụ |
|---|---|---|
| Requirement ID | Yêu cầu hoặc quy tắc cần đáp ứng. | REQ-ORD-003 |
| Test condition ID | Điều kiện hoặc khía cạnh cần kiểm tra. | COND-ORD-007 |
| Test case ID | Trường hợp kiểm thử được thiết kế. | TC-ORD-014 |
| Test suite ID | Nhóm test case được quản lý hoặc thực thi cùng nhau. | TS-ORDER-SMOKE |
| Test run ID | Một lần thực thi bộ kiểm thử trên môi trường và phiên bản cụ thể. | RUN-2026-12-10-01 |
| Defect ID | Lỗi được ghi nhận. | BUG-4821 |
| Test data ID | Bộ dữ liệu hoặc fixture được tái sử dụng. | DATA-ORDER-EMPTY-01 |

Các mã có quan hệ với nhau nhưng không thay thế nhau. Một test case có thể được chạy nhiều lần, trong nhiều test run; mỗi lần chạy có kết quả và bằng chứng riêng. Một test case cũng có thể phát hiện nhiều defect theo những lần thực thi khác nhau.

## 2. Nguyên tắc thiết kế quy ước ID

Quy ước định danh cần đủ rõ để áp dụng thống nhất, nhưng không nên chứa quá nhiều thông tin dễ thay đổi.

### 2.1. Các thuộc tính của ID tốt

Một ID tốt thường đáp ứng:

- **Duy nhất:** không có hai test case đang hoạt động cùng dùng một ID.
- **Ổn định:** không đổi chỉ vì đổi tên, chuyển thư mục hoặc thay người phụ trách.
- **Dễ tham chiếu:** ngắn vừa đủ để đọc, sao chép và trao đổi.
- **Có quy ước:** nhóm biết cách cấp mã mới và xử lý trường hợp bị trùng.
- **Có thể mở rộng:** hỗ trợ tăng số lượng test case mà không phải đổi toàn bộ mã.
- **Không mang ý nghĩa gây hiểu nhầm:** mã không nên hàm ý mức ưu tiên hoặc trạng thái nếu những thuộc tính đó có thể thay đổi.

### 2.2. Mẫu ID thường dùng

Một mẫu đơn giản:

~~~text
TC-<DOMAIN>-<SEQUENCE>
~~~

Ví dụ:

~~~text
TC-ORD-001
TC-ORD-002
TC-PAY-001
TC-AUTH-015
~~~

Trong đó:

- TC là tiền tố chỉ test case.
- DOMAIN là mã miền nghiệp vụ hoặc chức năng.
- SEQUENCE là số thứ tự được cấp duy nhất trong miền đó.

Một dự án có thể dùng số thứ tự toàn cục thay vì chia theo miền:

~~~text
TC-000001
TC-000002
TC-000003
~~~

Cách dùng số toàn cục đơn giản hơn khi quản lý tập trung. Cách dùng mã miền giúp người đọc nhận diện khu vực ngay từ ID. Chọn một quy ước phù hợp với công cụ, quy mô và cách tổ chức dự án; tránh dùng đồng thời nhiều kiểu không có quy định.

### 2.3. Có nên đưa priority vào ID?

Không nên mã hóa mức ưu tiên vào ID như TC-HIGH-ORD-014 nếu ưu tiên có thể thay đổi. Khi rủi ro được đánh giá lại, test case có thể chuyển từ High sang Medium, nhưng ID không nên phải đổi theo.

Tương tự, tránh đưa các thông tin dễ thay đổi như:

- Tên người phụ trách.
- Sprint hoặc release hiện tại.
- Tên môi trường.
- Trạng thái thực thi.
- Ngày chạy.
- Mức độ nghiêm trọng của lỗi.

Các thuộc tính này nên là trường dữ liệu riêng trong hệ thống quản lý kiểm thử.

### 2.4. Quy tắc cấp và quản lý ID

Nhóm nên xác định:

1. Ai hoặc hệ thống nào có quyền cấp ID.
2. ID được cấp theo miền hay theo dãy toàn cục.
3. ID đã sử dụng có được tái sử dụng sau khi xóa test case không.
4. Khi hợp nhất hai bộ kiểm thử, xử lý ID trùng như thế nào.
5. Khi tách một test case thành nhiều trường hợp, ID cũ được giữ cho trường hợp nào.
6. Khi gộp hai test case, mã nào được giữ và mã còn lại được đánh dấu ra sao.
7. Cách quản lý test case đã ngừng sử dụng hoặc thay thế.

Một nguyên tắc an toàn là không tái sử dụng ID đã phát hành. Nếu test case bị loại bỏ, giữ bản ghi lịch sử với trạng thái retired hoặc deprecated và tham chiếu đến test case thay thế nếu có. Việc tái sử dụng mã cũ có thể khiến báo cáo lịch sử trỏ nhầm sang nội dung mới.

### 2.5. Khi nào cần cấp ID mới?

Cấp ID mới khi mục tiêu, điều kiện kiểm thử hoặc phạm vi hành vi thay đổi đáng kể đến mức trường hợp cũ và mới cần được quản lý như hai test case khác nhau.

Có thể giữ ID khi:

- Chỉnh câu chữ để rõ hơn.
- Cập nhật dữ liệu nhưng vẫn kiểm tra cùng quy tắc.
- Sửa bước thực hiện mà mục tiêu và kết quả cần xác minh không đổi.
- Cập nhật liên kết yêu cầu do tài liệu được đánh số lại nhưng quy tắc vẫn là một.

Nên cấp ID mới khi:

- Tách một trường hợp tổng hợp thành các trường hợp độc lập có mục tiêu khác nhau.
- Thêm một nhánh nghiệp vụ cần quản lý kết quả riêng.
- Thay đổi điều kiện đầu vào khiến test case kiểm tra một quy tắc khác.
- Gộp hoặc thay thế trường hợp theo quyết định quản lý có lưu lịch sử.

Nếu một test case được tách, có thể giữ ID cũ cho trường hợp tiếp tục mục tiêu ban đầu và cấp ID mới cho những trường hợp phát sinh. Ghi quan hệ “derived from”, “replaced by” hoặc tương đương để giữ lịch sử.

## 3. Đặt tên test case rõ ràng

ID giúp tham chiếu; tên giúp hiểu. Tên test case nên mô tả hành vi hoặc điều kiện quan trọng, tránh những tiêu đề chung chung.

Tên chưa rõ:

- Kiểm tra đơn hàng.
- Test thanh toán.
- Kiểm tra dữ liệu sai.
- Case 14.

Tên rõ hơn:

- Từ chối tạo đơn khi giỏ hàng rỗng.
- Chỉ xác nhận thanh toán khi số tiền giao dịch khớp đơn hàng.
- Không ghi nhận hai lần khi nhận cùng webhook thanh toán.
- Giải phóng tồn kho khi hủy đơn chờ thanh toán hợp lệ.

Có thể dùng cấu trúc:

~~~text
<Động từ hành vi> + <đối tượng> + <điều kiện quan trọng>
~~~

Ví dụ:

- Chấp nhận mã giảm giá khi đơn hàng đạt ngưỡng tối thiểu.
- Từ chối đăng nhập khi tài khoản bị khóa.
- Giữ nguyên số dư khi giao dịch bị từ chối.
- Chuyển đơn hàng sang trạng thái PAID sau khi nhận xác nhận hợp lệ.

Tên nên ngắn nhưng phân biệt được các trường hợp. Tránh nhồi toàn bộ dữ liệu vào title; dữ liệu cụ thể thuộc phần precondition và test data.

## 4. Ưu tiên test case là gì?

**Ưu tiên kiểm thử (test case priority)** thể hiện mức độ cần thiết hoặc thứ tự tương đối mà nhóm nên dành nguồn lực để thiết kế, chuẩn bị và thực thi một test case. Ưu tiên giúp quyết định kiểm tra nào cần chạy trước khi thời gian, môi trường hoặc nhân lực bị giới hạn.

Ưu tiên không phải là kết quả thực thi và cũng không phải độ nghiêm trọng của một lỗi đã phát hiện. Một test case có ưu tiên cao vẫn có thể pass; một lỗi nghiêm trọng có thể được phát hiện bởi test case có mức ưu tiên khác nhau.

Ví dụ, test xác minh số tiền thanh toán đúng thường có ưu tiên cao vì lỗi có thể ảnh hưởng trực tiếp đến giao dịch tài chính. Test kiểm tra cách hiển thị một biểu tượng phụ có thể có ưu tiên thấp hơn nếu tác động nghiệp vụ hạn chế.

### 4.1. Vì sao cần ưu tiên?

Ưu tiên giúp:

- Chọn test case chạy trong smoke test hoặc kiểm tra nhanh sau triển khai.
- Sắp xếp kiểm thử khi thời gian regression bị giới hạn.
- Tập trung vào khu vực có tác động cao hoặc thay đổi lớn.
- Quyết định trường hợp nào cần môi trường, dữ liệu hoặc chuyên gia đặc biệt.
- Hỗ trợ lập kế hoạch kiểm thử theo release.
- Giải thích phần rủi ro còn lại khi không thể chạy toàn bộ bộ kiểm thử.

Ưu tiên là quyết định dựa trên rủi ro và bối cảnh. Nó cần được xem xét lại khi sản phẩm, yêu cầu, dữ liệu, môi trường hoặc lịch sử lỗi thay đổi.

## 5. Cơ sở đánh giá mức ưu tiên

Một cách phổ biến là đánh giá rủi ro theo **khả năng xảy ra lỗi** và **mức độ tác động nếu lỗi xảy ra**.

### 5.1. Khả năng xảy ra lỗi

Các yếu tố có thể làm tăng khả năng lỗi:

- Chức năng mới hoặc vừa thay đổi.
- Logic phức tạp, nhiều nhánh hoặc nhiều điều kiện.
- Nhiều thành phần và hệ thống bên ngoài phụ thuộc.
- Lịch sử có nhiều lỗi hoặc lỗi tái phát.
- Mã nguồn hoặc cấu hình thường xuyên thay đổi.
- Dữ liệu đầu vào đa dạng, khó kiểm soát.
- Xử lý đồng thời, bất đồng bộ hoặc phụ thuộc thời gian.
- Nhóm chưa có nhiều kinh nghiệm với khu vực đó.

Không nên đánh giá khả năng chỉ dựa trên cảm giác. Dùng dữ liệu defect, lịch sử thay đổi, độ phức tạp, phản hồi vận hành và hiểu biết miền nghiệp vụ làm căn cứ.

### 5.2. Mức độ tác động

Nếu lỗi xảy ra, hậu quả có thể gồm:

- Sai lệch tiền, giao dịch hoặc doanh thu.
- Mất, hỏng hoặc lộ dữ liệu.
- Vi phạm quyền truy cập hoặc quy định.
- Gián đoạn chức năng cốt lõi.
- Ảnh hưởng nhiều người dùng hoặc quy trình.
- Không thể phục hồi hoặc đối soát.
- Suy giảm trải nghiệm ở luồng quan trọng.
- Ảnh hưởng uy tín hoặc nghĩa vụ với khách hàng.

Mức tác động cần được đánh giá theo bối cảnh sản phẩm. Một lỗi nhỏ ở chức năng quản trị đặc biệt có thể gây tác động lớn nếu ảnh hưởng đến quyền truy cập toàn hệ thống.

### 5.3. Điểm rủi ro minh họa

Nhóm có thể dùng thang điểm 1 đến 5 cho khả năng và tác động:

\[
RiskScore = Likelihood \times Impact
\]

Ví dụ:

| Điểm | Khả năng xảy ra | Mức độ tác động |
|---:|---|---|
| 1 | Rất hiếm, ít dấu hiệu lỗi | Không đáng kể |
| 2 | Thấp | Nhỏ, dễ khắc phục |
| 3 | Trung bình | Ảnh hưởng một chức năng hoặc nhóm người dùng |
| 4 | Cao | Ảnh hưởng quy trình quan trọng hoặc nhiều người dùng |
| 5 | Rất cao | Có thể gây tổn thất lớn, mất dữ liệu hoặc gián đoạn nghiêm trọng |

Có thể phân nhóm kết quả như sau, nhưng ngưỡng phải được nhóm thống nhất:

| Risk score | Mức rủi ro minh họa |
|---:|---|
| 1–4 | Thấp |
| 5–9 | Trung bình |
| 10–16 | Cao |
| 17–25 | Rất cao |

Điểm số không phải phép đo chính xác tuyệt đối. Hai rủi ro cùng điểm có thể khác nhau về bản chất; ví dụ một lỗi bảo mật có tác động không thể bù đắp dù khả năng thấp. Vì vậy, các rủi ro về an toàn, bảo mật, pháp lý và dữ liệu nhạy cảm có thể cần quy tắc ưu tiên riêng.

### 5.4. Các yếu tố bổ sung

Ngoài khả năng và tác động, cần cân nhắc:

- **Mức độ thay đổi:** code, cấu hình hoặc dữ liệu vừa thay đổi có thể cần kiểm tra sớm.
- **Tần suất sử dụng:** luồng được dùng thường xuyên có thể ảnh hưởng nhiều người hơn.
- **Phạm vi phụ thuộc:** một thành phần dùng chung có thể ảnh hưởng nhiều tính năng.
- **Khả năng phát hiện:** lỗi khó quan sát có thể cần test chủ động.
- **Chi phí thực thi:** thời gian, dữ liệu, môi trường và quyền truy cập cần thiết.
- **Khả năng tự động hóa:** test có thể chạy nhanh và ổn định hay cần kiểm tra thủ công.
- **Thời điểm cần kết quả:** kiểm tra trước triển khai, sau triển khai hay trước một mốc nghiệp vụ.
- **Lịch sử sự cố:** các khu vực từng gây sự cố có thể cần ưu tiên cao hơn.

Không nên để chi phí thấp tự động làm test case có ưu tiên cao. Ưu tiên phản ánh giá trị và rủi ro; chi phí thực thi giúp lập lịch và chọn phạm vi trong điều kiện nguồn lực thực tế.

## 6. Mức ưu tiên và quy ước sử dụng

Nhóm nên thống nhất một thang ưu tiên đơn giản, có định nghĩa và ví dụ. Có thể dùng P0–P3 hoặc Critical–High–Medium–Low. Điều quan trọng là mọi người hiểu giống nhau.

### 6.1. Ví dụ thang P0–P3

| Mức | Ý nghĩa | Hướng xử lý |
|---|---|---|
| P0 – Khẩn cấp | Kiểm tra luồng cốt lõi hoặc rủi ro nghiêm trọng; nếu bỏ qua có thể khiến bản phát hành không an toàn hoặc không thể sử dụng. | Thực hiện đầu tiên; cần kết quả trước quyết định triển khai. |
| P1 – Cao | Rủi ro cao hoặc chức năng quan trọng; lỗi có thể ảnh hưởng đáng kể đến người dùng hay nghiệp vụ. | Thực hiện sớm trong chu kỳ kiểm thử. |
| P2 – Trung bình | Chức năng thông thường, tác động có giới hạn hoặc có cách xử lý thay thế. | Thực hiện sau các kiểm tra P0/P1 theo kế hoạch. |
| P3 – Thấp | Rủi ro thấp, ít dùng hoặc ảnh hưởng nhỏ. | Thực hiện khi còn nguồn lực hoặc theo phạm vi regression phù hợp. |

Không mặc định P0 luôn tương đương một điểm RiskScore cụ thể. Nhóm cần quy định tiêu chí riêng và ngoại lệ, nhất là khi có yêu cầu bắt buộc theo hợp đồng hoặc quy định.

### 6.2. Ví dụ phân loại

| Test case | Rủi ro chính | Ưu tiên minh họa | Lý do |
|---|---|---|---|
| Xác minh số tiền thanh toán khớp đơn hàng | Thu sai tiền hoặc xác nhận sai giao dịch | P0 | Ảnh hưởng trực tiếp đến tài chính và đối soát. |
| Người dùng không thể xem đơn của tài khoản khác | Lộ dữ liệu và vi phạm quyền truy cập | P0 | Tác động bảo mật nghiêm trọng. |
| Từ chối mã giảm giá hết hạn | Áp dụng khuyến mãi sai chính sách | P1 | Ảnh hưởng doanh thu và quy tắc nghiệp vụ. |
| Kiểm tra lọc danh sách theo trạng thái | Hiển thị sai một phần dữ liệu | P2 | Tác động chức năng có giới hạn. |
| Kiểm tra biểu tượng phụ ở trang trợ giúp | Sai lệch hiển thị nhỏ | P3 | Không ảnh hưởng luồng nghiệp vụ chính. |

Đây chỉ là phân loại minh họa. Mỗi dự án cần xác định mức ưu tiên dựa trên phạm vi người dùng, tác động, chính sách và rủi ro thực tế.

### 6.3. Ưu tiên không phải thứ tự chạy cố định

P0 và P1 thường cần được thực hiện trước, nhưng thứ tự thực thi còn phụ thuộc:

- Test data đã sẵn sàng chưa?
- Môi trường hoặc dịch vụ phụ thuộc có hoạt động không?
- Test nào là tiền điều kiện cho test khác?
- Có thể chạy song song an toàn không?
- Kết quả nào cần có trước một quyết định phát hành?
- Test nào mất nhiều thời gian chuẩn bị nhưng có thể bắt đầu sớm?

Vì vậy, ưu tiên là một đầu vào của lập lịch. Lịch thực thi còn phải xét phụ thuộc, tài nguyên và thời điểm.

## 7. Phân biệt test priority, requirement priority và defect severity

Ba khái niệm này thường bị dùng lẫn lộn:

| Khái niệm | Mô tả | Ví dụ |
|---|---|---|
| Requirement priority | Mức quan trọng hoặc thứ tự triển khai của yêu cầu. | Chức năng thanh toán là yêu cầu ưu tiên cao. |
| Test case priority | Mức cần thiết phải thực hiện test case để giảm rủi ro. | Kiểm tra số tiền thanh toán khớp đơn là P0. |
| Defect severity | Mức nghiêm trọng của hậu quả do lỗi gây ra. | Lỗi làm ghi nhận thanh toán sai số tiền có severity Critical. |
| Defect priority | Mức khẩn cấp cần sửa lỗi theo bối cảnh phát hành. | Lỗi hiển thị nhỏ nhưng nằm trên trang chủ chiến dịch có thể được đẩy lên trước. |

Yêu cầu ưu tiên cao không có nghĩa mọi test case liên quan đều có cùng mức ưu tiên. Một yêu cầu quan trọng có thể có nhiều test case, trong đó một số kiểm tra đường đi cốt lõi và một số kiểm tra cách hiển thị ít rủi ro.

Tương tự, test case có ưu tiên cao không đồng nghĩa lỗi phát hiện bởi nó luôn có severity cao. Severity được đánh giá sau khi có lỗi và hiểu tác động thực tế.

## 8. Truy vết test với yêu cầu là gì?

**Truy vết kiểm thử (test traceability)** là khả năng liên kết hai chiều giữa yêu cầu, quy tắc nghiệp vụ, điều kiện kiểm thử, test case, kết quả thực thi và defect. Truy vết cho biết một test case được tạo ra để xác minh điều gì và một yêu cầu đã được kiểm tra bằng những trường hợp nào.

Một chuỗi truy vết phổ biến:

~~~text
Requirement
    |
    v
Business Rule / Acceptance Criterion
    |
    v
Test Condition
    |
    v
Test Case
    |
    v
Test Run / Evidence
    |
    v
Defect (nếu phát hiện)
~~~

Không phải dự án nào cũng cần mọi lớp trung gian, nhưng quan hệ giữa yêu cầu và test case phải đủ rõ để đánh giá độ bao phủ và phân tích tác động thay đổi.

### 8.1. Truy vết xuôi và truy vết ngược

- **Truy vết xuôi (forward traceability):** đi từ yêu cầu đến test condition và test case. Mục tiêu là bảo đảm mọi yêu cầu trong phạm vi đều được xem xét và có kiểm thử phù hợp.
- **Truy vết ngược (backward traceability):** đi từ test case về yêu cầu hoặc rủi ro nguồn. Mục tiêu là bảo đảm mỗi test case có lý do tồn tại và không có kiểm thử không rõ mục đích.

Ví dụ truy vết xuôi: REQ-PAY-004 quy định không được ghi nhận cùng một giao dịch hai lần. Nhóm tìm các test case kiểm tra webhook trùng và gửi lại yêu cầu với cùng khóa idempotency.

Ví dụ truy vết ngược: TC-PAY-018 kiểm tra thông báo thanh toán đến muộn. Khi lần ngược, test case này phải dẫn đến quy tắc về sự kiện trễ, mô hình trạng thái hoặc rủi ro đã được chấp thuận.

### 8.2. Quan hệ một-nhiều và nhiều-nhiều

Một yêu cầu có thể cần nhiều test case để kiểm tra:

- Luồng thành công.
- Luồng từ chối.
- Giá trị biên.
- Các vai trò khác nhau.
- Trạng thái trước và sau.
- Lỗi tích hợp và phục hồi.

Một test case cũng có thể xác minh nhiều yêu cầu liên quan, ví dụ một luồng thanh toán vừa kiểm tra số tiền, trạng thái đơn hàng và tính duy nhất giao dịch. Tuy nhiên, không nên gắn một test case với quá nhiều yêu cầu nếu không thể giải thích rõ bằng chứng nào chứng minh từng yêu cầu.

Quan hệ truy vết thường là nhiều-nhiều. Công cụ quản lý kiểm thử nên lưu danh sách liên kết thay vì chỉ có một trường requirement ID duy nhất nếu dự án cần truy vết chi tiết.

## 9. Xây dựng ma trận truy vết

Ma trận truy vết yêu cầu–kiểm thử (Requirements Traceability Matrix – RTM) là bảng liên kết yêu cầu với test condition, test case và kết quả.

### 9.1. Cấu trúc tối thiểu

| Requirement ID | Requirement / Rule | Test condition ID | Test case ID | Priority | Coverage status |
|---|---|---|---|---|---|
| REQ-ORD-001 | Chỉ tài khoản hoạt động được tạo đơn | COND-ORD-001 | TC-ORD-001, TC-ORD-002 | P1 | Designed |
| REQ-ORD-002 | Giỏ hàng phải có ít nhất một sản phẩm | COND-ORD-002 | TC-ORD-003 | P1 | Designed |
| REQ-PAY-001 | Số tiền thanh toán phải khớp đơn hàng | COND-PAY-001 | TC-PAY-001, TC-PAY-002 | P0 | Executed |
| REQ-PAY-002 | Không ghi nhận cùng giao dịch hai lần | COND-PAY-002 | TC-PAY-003 | P0 | Not run |

Trạng thái trong bảng cần theo quy ước thống nhất. Ví dụ:

- Not designed: chưa có test case.
- Designed: đã thiết kế nhưng chưa thực thi.
- Ready: đã chuẩn bị dữ liệu và môi trường.
- Executed: đã thực thi; cần xem kết quả riêng.
- Blocked: không thể thực thi do phụ thuộc hoặc môi trường.
- Passed / Failed: kết quả thực thi theo test run cụ thể.
- Deferred / Out of scope: được hoãn hoặc loại khỏi phạm vi theo quyết định có căn cứ.

Không nên gộp trạng thái thiết kế và trạng thái thực thi thành một trường duy nhất nếu điều đó làm mất thông tin. Một test case có thể đã được thiết kế nhưng chưa sẵn sàng, hoặc đã chạy ở môi trường này nhưng chưa chạy ở môi trường khác.

### 9.2. Ví dụ truy vết hai chiều cho đơn hàng

Giả sử yêu cầu minh họa:

- REQ-ORD-001: Tài khoản phải hoạt động và có quyền tạo đơn.
- REQ-ORD-002: Giỏ hàng không được rỗng.
- REQ-INV-001: Không được giữ chỗ vượt tồn kho khả dụng.
- REQ-PAY-001: Số tiền giao dịch phải khớp số tiền phải trả.
- REQ-PAY-002: Một thông báo thanh toán không được tạo tác động trùng.

Ma trận:

| Requirement ID | Test case ID | Mục tiêu kiểm tra |
|---|---|---|
| REQ-ORD-001 | TC-ORD-001 | Tạo đơn với tài khoản hoạt động. |
| REQ-ORD-001 | TC-ORD-002 | Từ chối tài khoản bị khóa. |
| REQ-ORD-002 | TC-ORD-003 | Từ chối giỏ hàng rỗng. |
| REQ-INV-001 | TC-ORD-004 | Đặt đúng số lượng tồn kho khả dụng. |
| REQ-INV-001 | TC-ORD-005 | Từ chối số lượng vượt tồn kho. |
| REQ-PAY-001 | TC-PAY-001 | Chấp nhận giao dịch đúng số tiền. |
| REQ-PAY-001 | TC-PAY-002 | Từ chối giao dịch sai số tiền. |
| REQ-PAY-002 | TC-PAY-003 | Xử lý webhook lặp mà không ghi nhận trùng. |

Từ ma trận này, nhóm có thể nhìn xuôi: REQ-PAY-001 được kiểm tra bởi hai test case. Cũng có thể nhìn ngược: TC-PAY-003 tồn tại để xác minh REQ-PAY-002.

### 9.3. Phát hiện yêu cầu chưa được kiểm thử

Một yêu cầu không có liên kết test case là dấu hiệu cần xem xét. Tuy nhiên, không phải lúc nào cũng là lỗi:

- Yêu cầu có thể được xác minh bằng review, phân tích tĩnh hoặc kiểm tra khác ngoài test case.
- Yêu cầu có thể bị loại khỏi phạm vi với phê duyệt.
- Yêu cầu có thể chưa đủ rõ để thiết kế test.
- Yêu cầu có thể là yêu cầu quản lý hoặc ràng buộc không cần một test case độc lập.

Ghi trạng thái và lý do cho từng yêu cầu chưa có test case. Không đánh dấu đã bao phủ chỉ vì có một liên kết chung chung; cần xem test case thực sự xác minh thuộc tính nào.

### 9.4. Phát hiện test case không có nguồn

Một test case không liên kết với yêu cầu có thể vẫn hợp lệ nếu nó xuất phát từ rủi ro, quy định, lịch sử lỗi hoặc đặc tính chất lượng. Khi đó, phải ghi nguồn thay thế.

Ví dụ, test gửi webhook lặp có thể liên kết với rủi ro mất tính nhất quán hoặc yêu cầu kỹ thuật về idempotency. Không nên giữ test case chỉ vì “trước giờ vẫn chạy” mà không xác định mục tiêu.

## 10. Truy vết ở mức độ chi tiết phù hợp

Không phải mọi dự án đều cần truy vết đến từng bước trong test case. Mức độ chi tiết nên tương xứng với rủi ro, quy định và nhu cầu phân tích thay đổi.

Có thể chọn một trong các mức:

| Mức | Liên kết | Phù hợp khi |
|---|---|---|
| Cơ bản | Requirement ↔ Test case | Bộ kiểm thử nhỏ, ít quy tắc và thay đổi. |
| Trung bình | Requirement ↔ Test condition ↔ Test case | Có nhiều điều kiện và cần đánh giá độ bao phủ rõ hơn. |
| Chi tiết | Requirement ↔ Rule / Model ↔ Condition ↔ Test case ↔ Test run / Evidence ↔ Defect | Hệ thống phức tạp, nhiều nhóm, yêu cầu kiểm toán hoặc rủi ro cao. |

Truy vết quá ít khiến khó biết test case kiểm tra điều gì. Truy vết quá chi tiết nhưng không được duy trì sẽ tạo gánh nặng và dữ liệu lỗi thời. Chọn mức đủ để trả lời các câu hỏi quản lý và kỹ thuật thực tế.

### 10.1. Truy vết từng dòng Examples

Nếu Scenario Outline có nhiều dòng Examples, mỗi dòng có thể đại diện một trường hợp riêng. Khi công cụ hỗ trợ, nên lưu mã trường hợp hoặc tên ví dụ để truy vết từng lần thực thi.

Nếu chỉ liên kết cả Scenario Outline với một requirement, nhóm có thể không biết dòng nào kiểm tra ngưỡng, dòng nào kiểm tra mức trần. Có thể ghi thêm test case ID cho từng dòng hoặc tách các nhóm Examples theo quy tắc để báo cáo rõ.

### 10.2. Truy vết Data Table

Data Table thường là dữ liệu của một lần chạy, nên liên kết thường ở cấp test case chứa bước sử dụng bảng. Nếu từng hàng có ý nghĩa kiểm thử độc lập, chẳng hạn mỗi hàng đại diện một quy tắc hoặc một đối tượng có kết quả riêng, cân nhắc tách thành test case riêng hoặc gắn định danh hàng để theo dõi.

Không nên mặc định mỗi hàng Data Table là một test case. Cần xác định mục tiêu và đơn vị kết luận pass/fail.

## 11. Phân tích tác động khi yêu cầu thay đổi

Một trong những lợi ích quan trọng nhất của truy vết là xác định phạm vi ảnh hưởng khi yêu cầu thay đổi.

Ví dụ, ngưỡng áp dụng mã giảm giá đổi từ 500.000 lên 600.000 đồng. Nhóm có thể lần theo:

1. Requirement chứa ngưỡng.
2. Quy tắc nghiệp vụ và bảng quyết định.
3. Test condition kiểm tra ngưỡng.
4. Test case dưới ngưỡng, đúng ngưỡng và trên ngưỡng.
5. Dòng Examples hoặc test data liên quan.
6. Test run và báo cáo cũ cần được giữ lại để truy vết.

Sau đó cập nhật expected result và chạy lại các trường hợp chịu ảnh hưởng. Không cần thay đổi những test case không liên quan nếu đã có căn cứ, nhưng cần xem xét tác động gián tiếp đến các quy tắc kết hợp.

### 11.1. Quy trình phân tích tác động

1. Xác định Requirement ID hoặc Rule ID thay đổi.
2. Tìm tất cả test condition và test case liên kết.
3. Xác định test data, fixture, oracle và expected result phụ thuộc.
4. Kiểm tra các test case liên quan gián tiếp qua trạng thái hoặc quy trình.
5. Cập nhật tài liệu và liên kết.
6. Đánh giá mức ưu tiên chạy lại dựa trên rủi ro.
7. Lưu kết quả trong test run mới, không ghi đè lịch sử cũ.

### 11.2. Thay đổi không làm đổi ID

Nếu chỉ thay đổi nội dung yêu cầu nhưng test case vẫn kiểm tra cùng mục tiêu và phạm vi, có thể giữ ID test case và cập nhật liên kết hoặc dữ liệu. Nếu thay đổi làm test case có mục tiêu khác, nên tạo ID mới và đánh dấu trường hợp cũ đã được thay thế.

Không thay ID chỉ vì một requirement ID được đánh số lại nếu nội dung và quan hệ truy vết vẫn giữ nguyên. Có thể cập nhật liên kết nguồn và lưu lịch sử thay đổi.

## 12. Quản lý test case theo vòng đời

Định danh, ưu tiên và truy vết cần được duy trì từ lúc tạo test case đến khi ngừng sử dụng.

Một vòng đời minh họa:

~~~text
Draft
  |
  v
Reviewed
  |
  v
Approved
  |
  v
Ready
  |
  v
Executed
  |       \
  v        v
Maintained  Retired
~~~

Tên trạng thái có thể khác theo công cụ. Cần phân biệt:

- **Trạng thái thiết kế:** Draft, Reviewed, Approved, Retired.
- **Trạng thái sẵn sàng:** Ready, Blocked, Needs data.
- **Kết quả thực thi:** Passed, Failed, Blocked, Not run.
- **Mức ưu tiên:** P0, P1, P2, P3.

Đây là các chiều dữ liệu khác nhau. Không nên dùng một trường status để biểu diễn đồng thời “đã duyệt”, “đã chạy” và “ưu tiên cao”.

### 12.1. Khi test case không còn phù hợp

Một test case có thể được retired khi:

- Yêu cầu đã bị loại bỏ.
- Chức năng không còn tồn tại.
- Test case được thay thế bởi trường hợp rõ hơn.
- Hành vi đã chuyển sang một cấp độ kiểm thử khác.
- Dữ liệu hoặc môi trường không còn được hỗ trợ.

Trước khi retire, xác định các liên kết và báo cáo phụ thuộc. Giữ lịch sử, lý do và test case thay thế nếu có. Không xóa ID hoặc kết quả cũ nếu chúng còn cần cho kiểm toán, điều tra lỗi hay so sánh phiên bản.

## 13. Tổ chức bộ kiểm thử theo ưu tiên và phạm vi

Ưu tiên có thể hỗ trợ tạo các tập kiểm thử khác nhau:

- **Smoke suite:** một nhóm nhỏ kiểm tra các chức năng cốt lõi sau build hoặc triển khai.
- **Sanity suite:** kiểm tra nhanh khu vực vừa thay đổi và các luồng liên quan trực tiếp.
- **Regression suite:** kiểm tra các hành vi đã có để phát hiện tác động phụ.
- **Release-critical suite:** các test case có rủi ro cao cần kết quả trước khi phát hành.
- **Full suite:** tập kiểm thử rộng nhất có thể chạy trong điều kiện môi trường và nguồn lực cho phép.

Các suite này là nhóm thực thi, không phải mức ưu tiên. Một test case P0 có thể nằm trong nhiều suite; một suite có thể chứa nhiều mức ưu tiên. Cần quản lý quan hệ suite–test case riêng.

### 13.1. Chọn test khi thời gian bị giới hạn

Nếu không thể chạy toàn bộ regression, có thể:

1. Chạy test case P0 và P1.
2. Chạy test liên quan trực tiếp đến mã hoặc cấu hình thay đổi.
3. Chạy test cho các thành phần phụ thuộc.
4. Chạy các trường hợp từng phát hiện lỗi nghiêm trọng.
5. Chạy các kiểm tra có thể phát hiện lỗi ảnh hưởng rộng.
6. Ghi rõ test case bị bỏ qua và rủi ro còn lại.

Không nên chỉ chọn test dựa trên thời gian chạy ngắn. Một test lâu nhưng xác minh rủi ro nghiêm trọng có thể cần được ưu tiên hơn nhiều test nhanh có giá trị thấp.

### 13.2. Cân bằng ưu tiên với phụ thuộc

Một test case có thể chưa chạy được vì cần dữ liệu, trạng thái hoặc môi trường do test khác tạo ra. Khi lập lịch, hãy xác định phụ thuộc và chuẩn bị fixture trước.

Nếu test case có thể chạy độc lập, ưu tiên chạy song song khi môi trường và dữ liệu không xung đột. Nếu nhiều test cùng thay đổi một tài nguyên, cần cách ly dữ liệu hoặc sắp xếp tuần tự để kết quả không bị ảnh hưởng lẫn nhau.

## 14. Ví dụ tổng hợp: định danh, ưu tiên và truy vết cho thanh toán

Giả sử hệ thống thương mại điện tử có các yêu cầu minh họa:

- REQ-PAY-001: Số tiền thanh toán phải bằng số tiền phải trả của đơn hàng.
- REQ-PAY-002: Giao dịch chỉ được xác nhận khi phản hồi thanh toán hợp lệ.
- REQ-PAY-003: Thông báo thanh toán lặp không được tạo tác động nghiệp vụ trùng.
- REQ-PAY-004: Đơn hàng đã hủy không được chuyển sang trạng thái đã thanh toán nếu không có quy trình xử lý ngoại lệ được phê duyệt.

### 14.1. Danh sách test case

| Test case ID | Tên test case | Requirement ID | Priority |
|---|---|---|---|
| TC-PAY-001 | Chấp nhận thanh toán khi số tiền khớp đơn hàng | REQ-PAY-001, REQ-PAY-002 | P0 |
| TC-PAY-002 | Từ chối xác nhận khi số tiền thanh toán thấp hơn số tiền phải trả | REQ-PAY-001 | P0 |
| TC-PAY-003 | Từ chối xác nhận khi phản hồi thanh toán không hợp lệ | REQ-PAY-002 | P0 |
| TC-PAY-004 | Không ghi nhận trùng khi nhận cùng webhook hai lần | REQ-PAY-003 | P0 |
| TC-PAY-005 | Xử lý thông báo thanh toán đến sau khi đơn đã hủy | REQ-PAY-004 | P1 |

Các mã ID không chứa priority. Nếu đánh giá rủi ro thay đổi và TC-PAY-005 được nâng lên P0, ID vẫn giữ nguyên.

### 14.2. Chi tiết một test case

| Trường | Giá trị |
|---|---|
| Test case ID | TC-PAY-002 |
| Title | Từ chối xác nhận khi số tiền thanh toán thấp hơn số tiền phải trả |
| Requirement ID | REQ-PAY-001 |
| Test condition ID | COND-PAY-002 |
| Priority | P0 |
| Preconditions | Đơn hàng đang chờ thanh toán; số tiền phải trả là 1.000.000 đồng; giao dịch được xác thực. |
| Test data | Thông báo thanh toán có số tiền 900.000 đồng. |
| Steps | Gửi thông báo thanh toán hợp lệ về chữ ký nhưng có số tiền thấp hơn số tiền đơn hàng. |
| Expected result | Không xác nhận đơn là đã thanh toán; ghi nhận sai lệch theo quy tắc; trạng thái và dữ liệu tài chính không bị cập nhật thành công trái hợp đồng. |
| Oracle | Quy tắc thanh toán và hợp đồng tích hợp đã được phê duyệt. |
| Evidence | Request đã che dữ liệu nhạy cảm, response, trạng thái đơn và bản ghi giao dịch. |

### 14.3. Ma trận truy vết

| Requirement ID | Test condition | Test case | Coverage |
|---|---|---|---|
| REQ-PAY-001 | So sánh số tiền giao dịch và số tiền phải trả | TC-PAY-001, TC-PAY-002 | Positive và negative |
| REQ-PAY-002 | Xác thực phản hồi thanh toán | TC-PAY-001, TC-PAY-003 | Positive và negative |
| REQ-PAY-003 | Xử lý thông báo lặp | TC-PAY-004 | Duplicate event |
| REQ-PAY-004 | Xử lý sự kiện đến sau trạng thái hủy | TC-PAY-005 | Late event |

Từ bảng này có thể thấy mỗi yêu cầu có test case liên quan và từng test case có nguồn. Nếu REQ-PAY-003 thay đổi, nhóm có thể tìm TC-PAY-004 và các fixture, oracle hoặc test run liên quan.

## 15. Các chỉ số theo dõi định danh, ưu tiên và truy vết

Một số chỉ số có thể giúp đánh giá sức khỏe của bộ kiểm thử:

### 15.1. Độ bao phủ yêu cầu

\[
RequirementCoverage =
\frac{\text{Số yêu cầu có kiểm thử phù hợp}}
{\text{Tổng số yêu cầu trong phạm vi}}
\times 100\%
\]

Cần xác định “có kiểm thử phù hợp” nghĩa là gì. Một yêu cầu chỉ được xem là có bao phủ khi test case liên kết thực sự xác minh các điều kiện quan trọng, không chỉ vì có một liên kết bất kỳ.

### 15.2. Tỷ lệ test case có truy vết

\[
TraceabilityRate =
\frac{\text{Số test case có nguồn truy vết hợp lệ}}
{\text{Tổng số test case đang hoạt động}}
\times 100\%
\]

Nguồn hợp lệ có thể là requirement, risk, regulation hoặc model element đã được phê duyệt. Không nhất thiết mọi test case đều phải liên kết trực tiếp với một requirement nếu có nguồn kiểm thử khác rõ ràng.

### 15.3. Tỷ lệ yêu cầu chưa có test

\[
UncoveredRequirementRate =
\frac{\text{Số yêu cầu trong phạm vi chưa có kiểm thử phù hợp}}
{\text{Tổng số yêu cầu trong phạm vi}}
\times 100\%
\]

Chỉ số này cần được phân tích cùng trạng thái ngoài phạm vi, chờ làm rõ và cách xác minh thay thế. Không nên gộp yêu cầu bị loại trừ có phê duyệt với yêu cầu vô tình bị bỏ sót.

### 15.4. Phân bố ưu tiên

Theo dõi số lượng test case P0, P1, P2 và P3 giúp thấy bộ kiểm thử tập trung ở đâu. Nếu gần như mọi test đều là P0, thang ưu tiên có thể đang được dùng quá rộng và không còn giúp phân biệt.

Cũng cần xem tỷ lệ thực thi theo mức ưu tiên. Nhiều test P0 chưa chạy có thể là rủi ro phát hành đáng kể; nhiều test P3 chưa chạy có thể chấp nhận được tùy phạm vi.

### 15.5. Giới hạn của chỉ số

Các tỷ lệ không chứng minh chất lượng test case. Một test case có thể liên kết với yêu cầu nhưng dữ liệu yếu, expected result mơ hồ hoặc chỉ kiểm tra một phần hành vi. Chỉ số truy vết cần đi cùng review nội dung, chất lượng oracle, kết quả thực thi và đánh giá rủi ro.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Đưa priority vào ID. | Phải đổi mã khi mức ưu tiên thay đổi, làm đứt liên kết lịch sử. | Giữ ID ổn định và lưu priority ở trường riêng. |
| Tái sử dụng ID của test case đã xóa. | Báo cáo cũ có thể trỏ nhầm sang test case mới. | Không tái sử dụng ID đã phát hành; dùng trạng thái retired. |
| Tên test case quá chung chung. | Khó hiểu mục tiêu và khó phân biệt trường hợp. | Dùng động từ hành vi cùng đối tượng và điều kiện chính. |
| Đánh giá priority chỉ theo chi phí chạy. | Bỏ qua test có rủi ro cao nhưng tốn thời gian. | Đánh giá tác động, khả năng lỗi và phụ thuộc trước; dùng chi phí để lập lịch. |
| Nhầm test priority với defect severity. | Sắp xếp kiểm thử và xử lý lỗi sai mục tiêu. | Quản lý ưu tiên test và mức nghiêm trọng lỗi riêng biệt. |
| Chỉ truy vết xuôi. | Có test case không rõ nguồn hoặc kiểm tra dư thừa. | Thực hiện cả truy vết xuôi và ngược. |
| Gắn test case với requirement nhưng không xem nội dung. | Tạo cảm giác bao phủ giả. | Xác minh expected result thực sự chứng minh yêu cầu nào. |
| Một test case liên kết quá nhiều yêu cầu. | Khó xác định bằng chứng nào chứng minh từng yêu cầu. | Tách test case hoặc ghi rõ assertion và liên kết theo từng mục tiêu. |
| Không cập nhật ma trận khi yêu cầu thay đổi. | Liên kết lỗi thời và bỏ sót regression. | Dùng quy trình phân tích tác động và cập nhật truy vết theo phiên bản. |
| Coi mọi yêu cầu chưa có test là lỗi. | Bỏ qua các cách xác minh khác hoặc quyết định loại trừ hợp lệ. | Ghi rõ trạng thái, lý do và phương pháp xác minh thay thế. |
| Dùng số dòng test để đo độ bao phủ. | Số lượng lớn nhưng vẫn bỏ sót quy tắc quan trọng. | Đánh giá theo điều kiện, nhánh, dữ liệu, trạng thái và rủi ro. |
| Không lưu lịch sử test case đã retire. | Mất khả năng giải thích kết quả của các bản phát hành cũ. | Giữ ID, lý do retire và quan hệ thay thế. |

## 17. Danh sách rà soát trước khi bàn giao bộ test

Trước khi đưa bộ kiểm thử vào thực thi hoặc bàn giao cho nhóm khác, hãy xác nhận:

- [ ] Mỗi test case đang hoạt động có ID duy nhất và ổn định.
- [ ] ID tuân theo quy ước được thống nhất trong dự án.
- [ ] ID không chứa priority, trạng thái hoặc thông tin dễ thay đổi.
- [ ] Tên test case mô tả hành vi và điều kiện chính.
- [ ] Mã test case, requirement, test condition, test run và defect được phân biệt rõ.
- [ ] Mỗi test case có priority cùng căn cứ đánh giá.
- [ ] Thang priority có định nghĩa và ví dụ thống nhất.
- [ ] Đã phân biệt test priority, requirement priority và defect severity.
- [ ] Mọi yêu cầu trong phạm vi đã được truy vết xuôi.
- [ ] Mọi test case có nguồn truy vết ngược hoặc lý do kiểm thử độc lập.
- [ ] Các liên kết nhiều-nhiều được ghi đủ và có thể giải thích.
- [ ] Yêu cầu chưa có test hoặc test chưa có nguồn được ghi trạng thái xử lý.
- [ ] Đã xác định tác động khi yêu cầu hoặc quy tắc thay đổi.
- [ ] Test case đã retire có lịch sử và liên kết thay thế khi cần.
- [ ] Ma trận truy vết phản ánh trạng thái thiết kế và thực thi riêng biệt.
- [ ] Chỉ số bao phủ được diễn giải cùng chất lượng test và rủi ro còn lại.

## Kết luận

Định danh test case tạo ra một tham chiếu duy nhất và ổn định; ưu tiên kiểm thử giúp tập trung nguồn lực vào các trường hợp có giá trị giảm rủi ro cao; truy vết liên kết test với yêu cầu và các nguồn liên quan để chứng minh độ bao phủ cũng như phân tích tác động thay đổi.

Khi ba hoạt động được quản lý như những thuộc tính riêng nhưng liên kết với nhau, bộ kiểm thử dễ tìm kiếm, sắp xếp, kiểm toán và bảo trì hơn. ID ổn định giữ lịch sử, ưu tiên có căn cứ hỗ trợ quyết định thực thi, còn truy vết hai chiều giúp nhóm biết điều gì đã được kiểm tra và phần nào vẫn cần xử lý.

