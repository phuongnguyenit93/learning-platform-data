# Quan hệ giữa phân tích kiểm thử, thiết kế test và triển khai thực thi

Một bộ kiểm thử có giá trị phải đi từ yêu cầu đến kết quả theo một chuỗi có thể giải thích và truy vết. Phân tích kiểm thử xác định **điều gì cần được kiểm tra**; thiết kế kiểm thử xác định **cần kiểm tra bằng những trường hợp nào và kỳ vọng ra sao**; triển khai kiểm thử chuẩn bị **cách tổ chức và phương tiện để chạy các trường hợp đó**. Thực thi kiểm thử chạy chúng, ghi nhận kết quả và đưa thông tin trở lại các hoạt động trước đó.

Ba hoạt động đầu có đầu ra khác nhau nhưng liên kết chặt chẽ. Nếu phân tích bỏ sót một quy tắc nghiệp vụ, thiết kế sẽ không tạo được trường hợp kiểm tra cho quy tắc đó. Nếu thiết kế không xác định dữ liệu và kết quả mong đợi, người triển khai khó tạo được kịch bản chạy đáng tin cậy. Nếu triển khai chuẩn bị sai môi trường hoặc dữ liệu, kết quả thực thi không phản ánh đúng chất lượng của sản phẩm.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Các kỹ thuật như phân lớp tương đương, phân tích giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro giúp quá trình này có độ bao phủ có ý nghĩa, thay vì chỉ tăng số lượng test case.

## 1. Bức tranh tổng thể

| Hoạt động | Câu hỏi chính | Công việc cốt lõi | Đầu ra tiêu biểu |
|---|---|---|---|
| Phân tích kiểm thử (test analysis) | Cần kiểm tra điều gì? | Đọc cơ sở kiểm thử, xác định điều kiện kiểm thử, đánh giá khả năng kiểm thử, tìm điểm chưa rõ và nhận diện rủi ro | Điều kiện kiểm thử, quy tắc cần xác minh, rủi ro, câu hỏi cần làm rõ |
| Thiết kế kiểm thử (test design) | Kiểm tra bằng cách nào? | Chọn kỹ thuật, xác định dữ liệu, bước kiểm tra và kết quả mong đợi; xây dựng test case | Test case, dữ liệu kiểm thử, tiêu chí bao phủ, liên kết với yêu cầu |
| Triển khai kiểm thử (test implementation) | Chuẩn bị gì để có thể chạy? | Sắp xếp test case, xây dựng thủ tục hoặc script, chuẩn bị dữ liệu và môi trường, xác định thứ tự chạy | Test procedure, test script, test suite, dữ liệu và môi trường sẵn sàng |
| Thực thi kiểm thử (test execution) | Hệ thống thực tế phản hồi thế nào? | Chạy test, so sánh kết quả thực tế với kỳ vọng, ghi bằng chứng và báo lỗi | Kết quả chạy, log, bằng chứng, defect report, trạng thái hoàn tất |

Các thuật ngữ này mô tả những mục tiêu công việc khác nhau, không nhất thiết là bốn giai đoạn tách biệt theo lịch. Trong nhóm Agile hoặc CI/CD, chúng thường diễn ra lặp lại và đan xen. Một test case có thể được thiết kế trong buổi refinement, triển khai thành script trong cùng sprint và chạy tự động ở mỗi lần tích hợp. Dù quy trình tổ chức thế nào, vẫn cần giữ rõ đầu ra của từng hoạt động để biết quyết định kiểm thử được hình thành từ đâu.

### 1.1. Dòng công việc và vòng phản hồi

~~~mermaid
flowchart TD
    A["Cơ sở kiểm thử<br/>Yêu cầu, tiêu chí chấp nhận, quy tắc nghiệp vụ"] --> B["Phân tích kiểm thử<br/>Điều kiện, rủi ro, điểm chưa rõ"]
    B --> C["Thiết kế kiểm thử<br/>Test case, dữ liệu, kết quả kỳ vọng"]
    C --> D["Triển khai kiểm thử<br/>Thủ tục, script, suite, môi trường"]
    D --> E["Thực thi kiểm thử<br/>Chạy và thu thập kết quả"]
    E --> F["Đánh giá kết quả<br/>Pass, fail, blocked, defect"]
    F --> B
    F --> C
    F --> D
~~~

Mũi tên quay lại thể hiện vòng phản hồi. Kết quả chạy có thể cho thấy yêu cầu còn mơ hồ, test case thiếu điều kiện, dữ liệu chuẩn bị không đúng hoặc môi trường không đáp ứng. Nhóm kiểm thử cần quay lại đúng hoạt động để xử lý nguyên nhân. Ví dụ, nếu không biết thời điểm hết hạn voucher được tính theo múi giờ nào, đây là câu hỏi cần làm rõ ở phân tích; không nên tự chọn một múi giờ rồi coi kết quả chạy là kết luận về sản phẩm.

## 2. Phân tích kiểm thử: xác định điều cần kiểm tra

Phân tích kiểm thử bắt đầu từ **cơ sở kiểm thử (test basis)**: tài liệu yêu cầu, user story, tiêu chí chấp nhận, quy trình nghiệp vụ, quy định, thiết kế giao diện hoặc hợp đồng API. Người kiểm thử đọc các nguồn này để tìm hành vi có thể xác minh, điều kiện đầu vào, quy tắc xử lý, trạng thái, đầu ra và các giới hạn.

Một câu mô tả tính năng thường chứa nhiều điều kiện kiểm thử. Chẳng hạn, câu “khách hàng đủ điều kiện có thể áp dụng voucher cho đơn hàng” chưa đủ cụ thể để tạo test case. Cần làm rõ “đủ điều kiện” nghĩa là gì, giá trị đơn hàng được tính trước hay sau phí vận chuyển, voucher nào được chấp nhận, voucher đã dùng xử lý ra sao và hệ thống phản hồi thế nào khi không đủ điều kiện.

### 2.1. Từ yêu cầu đến điều kiện kiểm thử

Giả sử có quy tắc nghiệp vụ minh họa sau:

- Voucher chỉ áp dụng khi đang ở trạng thái **ACTIVE**.
- Tài khoản phải thuộc hạng **GOLD** hoặc **PLATINUM**.
- Tổng tiền hàng trước phí vận chuyển phải từ 500.000 đồng trở lên.
- Tài khoản chưa sử dụng voucher đó.
- Khi hợp lệ, hệ thống giảm 10% tổng tiền hàng, tối đa 100.000 đồng.

Từ các quy tắc này, phân tích kiểm thử có thể xác định những điều kiện cần xác minh:

1. Hệ thống có nhận diện đúng hạng thành viên đủ và không đủ điều kiện không?
2. Ngưỡng tổng tiền hàng được áp dụng đúng, kể cả tại giá trị biên không?
3. Trạng thái voucher có ảnh hưởng đúng đến khả năng áp dụng không?
4. Hệ thống có ngăn tài khoản sử dụng lại voucher đã đổi không?
5. Phần trăm giảm giá và mức giảm tối đa được tính đúng không?
6. Tổng tiền dùng để xét điều kiện có loại trừ phí vận chuyển không?

Đây là **điều kiện kiểm thử (test condition)**, tức một khía cạnh có thể được kiểm tra. Điều kiện có thể được phân rã thành các điều kiện nhỏ hơn khi quy tắc phức tạp. Ví dụ, “tính giảm giá đúng” có thể tách thành tính phần trăm, áp dụng mức trần và tính số tiền phải trả.

### 2.2. Đánh giá khả năng kiểm thử và điểm chưa rõ

Một yêu cầu chỉ hữu ích cho kiểm thử khi có thể xác định được dữ liệu đầu vào và kết quả có thể quan sát. Trong lúc phân tích, cần ghi nhận các điểm còn thiếu, mâu thuẫn hoặc có nhiều cách hiểu.

Với ví dụ voucher, các câu hỏi cần được xác nhận có thể gồm:

- Mốc 500.000 đồng được tính trên tổng tiền hàng trước hay sau các khuyến mãi khác?
- Voucher hết hạn vào đầu hay cuối thời điểm ghi trong cấu hình? Múi giờ nào được dùng?
- Nếu tài khoản không đủ hạng và đơn hàng cũng dưới ngưỡng, hệ thống hiển thị lỗi nào trước?
- Khi hai yêu cầu đổi cùng một voucher đến gần như đồng thời, hệ thống có bảo đảm chỉ một yêu cầu thành công không?
- Số tiền giảm được làm tròn theo quy tắc nào?

Các câu hỏi này ảnh hưởng trực tiếp đến kết quả kỳ vọng. Người kiểm thử nên ghi lại câu hỏi, tác động và người có trách nhiệm xác nhận. Không nên âm thầm biến một giả định cá nhân thành quy tắc sản phẩm.

### 2.3. Gắn phân tích với rủi ro

Không phải điều kiện nào cũng có mức độ quan trọng như nhau. Phân tích kiểm thử cần cân nhắc khả năng xảy ra lỗi và hậu quả của lỗi. Trong ví dụ voucher, lỗi tính giảm giá hoặc cho phép đổi trùng có thể gây thất thoát doanh thu; lỗi hiển thị một câu hướng dẫn ít quan trọng hơn nhưng vẫn ảnh hưởng trải nghiệm.

Một cách đơn giản để xếp ưu tiên là đánh giá:

- **Tác động:** lỗi có thể gây thiệt hại tài chính, sai dữ liệu, vi phạm quy định hay làm gián đoạn luồng nghiệp vụ đến mức nào?
- **Khả năng xảy ra:** logic có phức tạp, thường xuyên thay đổi, có nhiều tích hợp hoặc từng phát sinh lỗi không?
- **Khả năng phát hiện:** lỗi có dễ nhận ra trong vận hành hay có thể âm thầm tồn tại?

Kết quả phân tích rủi ro giúp nhóm quyết định điều kiện nào cần thiết kế sâu hơn, chạy sớm hơn hoặc được tự động hóa.

## 3. Thiết kế kiểm thử: chuyển điều kiện thành test case

Sau khi xác định điều cần kiểm tra, thiết kế kiểm thử trả lời cách kiểm tra. Một test case tốt nêu được điều kiện tiên quyết, dữ liệu đầu vào, hành động hoặc bước thực hiện và kết quả mong đợi. Người khác có thể đọc test case và hiểu vì sao trường hợp đó tồn tại, cần chuẩn bị gì và dựa vào đâu để kết luận pass hay fail.

Không phải mỗi điều kiện kiểm thử chỉ cần một test case. Một điều kiện có thể cần nhiều test case để bao phủ các lớp dữ liệu, giá trị biên, tổ hợp quy tắc và chuyển trạng thái khác nhau. Ngược lại, một test case có thể xác minh nhiều điều kiện nếu việc kết hợp đó vẫn rõ ràng và dễ chẩn đoán khi thất bại.

### 3.1. Chọn kỹ thuật phù hợp

**Phân lớp tương đương (equivalence partitioning)** chia miền dữ liệu thành các lớp mà các giá trị trong cùng lớp được kỳ vọng xử lý tương tự. Với hạng thành viên, có thể có lớp **GOLD/PLATINUM** và lớp **SILVER/BRONZE/khách chưa đăng nhập**. Với trạng thái voucher, có lớp **ACTIVE** và lớp không hoạt động như **DRAFT** hoặc **EXPIRED**. Chọn một hoặc một số đại diện từ mỗi lớp giúp giảm số trường hợp mà vẫn kiểm tra được các nhóm hành vi khác nhau.

**Phân tích giá trị biên (boundary value analysis)** tập trung vào ranh giới giữa các lớp, nơi lỗi thường xuất hiện do dùng sai toán tử so sánh, làm tròn hoặc xử lý giới hạn. Với ngưỡng tổng tiền hàng là 500.000 đồng, các giá trị tiêu biểu là 499.999, 500.000 và 500.001 đồng. Nếu yêu cầu quy định “từ 500.000 đồng trở lên”, giá trị đúng bằng 500.000 phải được chấp nhận. Kiểm tra riêng giá trị bằng ngưỡng giúp phát hiện lỗi dùng phép so sánh lớn hơn thay vì lớn hơn hoặc bằng.

**Bảng quyết định (decision table)** phù hợp khi kết quả phụ thuộc vào nhiều điều kiện kết hợp. Với voucher, các điều kiện gồm hạng thành viên đủ điều kiện, tổng tiền đạt ngưỡng, voucher đang hoạt động và tài khoản chưa sử dụng. Bảng quyết định làm rõ tổ hợp nào được chấp nhận và tổ hợp nào phải bị từ chối. Nó cũng giúp phát hiện quy tắc bị bỏ quên hoặc các tổ hợp chưa có kết quả được định nghĩa.

| Điều kiện / kết quả | R1: hợp lệ | R2: sai hạng | R3: dưới ngưỡng | R4: hết hạn | R5: đã dùng |
|---|---:|---:|---:|---:|---:|
| Hạng **GOLD/PLATINUM** | Có | Không | Có | Có | Có |
| Tổng tiền hàng từ 500.000 đồng | Có | Có | Không | Có | Có |
| Voucher **ACTIVE** | Có | Có | Có | Không | Có |
| Chưa sử dụng voucher | Có | Có | Có | Có | Không |
| **Kết quả mong đợi** | **Áp dụng** | **Từ chối** | **Từ chối** | **Từ chối** | **Từ chối** |

Bảng trên thể hiện một trường hợp hợp lệ và bốn trường hợp chỉ thay đổi một điều kiện so với trường hợp hợp lệ. Cách chọn này giúp kiểm tra riêng ảnh hưởng của từng điều kiện. Nếu nghiệp vụ có quy tắc ưu tiên thông báo lỗi hoặc xử lý nhiều điều kiện sai cùng lúc, cần bổ sung các tổ hợp tương ứng; không thể suy ra thứ tự thông báo chỉ từ bảng này.

**Kiểm thử chuyển trạng thái (state transition testing)** phù hợp khi hành vi phụ thuộc vào trạng thái hiện tại và sự kiện làm thay đổi trạng thái. Với vòng đời voucher minh họa, có thể kiểm tra chuyển từ **DRAFT** sang **ACTIVE** khi quản trị viên phát hành và từ **ACTIVE** sang **EXPIRED** khi đến thời điểm hết hạn. Cần xác minh cả trạng thái sau chuyển đổi lẫn hành vi sử dụng voucher ở từng trạng thái. Một voucher **DRAFT** hoặc **EXPIRED** không được áp dụng theo quy tắc đã nêu.

**Kiểm thử theo rủi ro (risk-based testing)** quyết định mức độ và thứ tự kiểm tra dựa trên rủi ro. Các trường hợp tính sai mức giảm tối đa, đổi trùng voucher hoặc áp dụng voucher sau khi hết hạn thường cần ưu tiên cao hơn một biến thể nội dung thông báo. Kỹ thuật này không thay thế các kỹ thuật thiết kế khác; nó giúp chọn nơi cần đầu tư độ sâu và nguồn lực trước.

### 3.2. Tạo test case có đầu vào và kết quả kỳ vọng

Một test case nên có mã định danh ổn định, mục tiêu, liên kết yêu cầu hoặc điều kiện, tiền điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi. Khi cần, bổ sung mức ưu tiên, loại kiểm thử, môi trường và ghi chú.

Ví dụ dưới đây minh họa một phần bộ test case cho quy tắc voucher:

| ID | Dữ liệu / tiền điều kiện | Hành động | Kết quả mong đợi |
|---|---|---|---|
| TC-VCH-01 | Tài khoản **GOLD**; voucher **ACTIVE**, chưa dùng; tổng tiền hàng 800.000 đồng | Áp dụng voucher | Được áp dụng; giảm 80.000 đồng; phí vận chuyển không được đưa vào cơ sở tính giảm |
| TC-VCH-02 | Như TC-VCH-01 nhưng tổng tiền hàng 499.999 đồng | Áp dụng voucher | Bị từ chối vì chưa đạt ngưỡng tối thiểu |
| TC-VCH-03 | Như TC-VCH-01 nhưng tổng tiền hàng đúng 500.000 đồng | Áp dụng voucher | Được áp dụng vì ngưỡng là “từ 500.000 đồng trở lên” |
| TC-VCH-04 | Tài khoản **SILVER**; các điều kiện khác hợp lệ | Áp dụng voucher | Bị từ chối vì hạng thành viên không đủ điều kiện |
| TC-VCH-05 | Tài khoản đã sử dụng voucher; các điều kiện khác hợp lệ | Áp dụng lại voucher | Bị từ chối; không phát sinh lần đổi thứ hai |
| TC-VCH-06 | Voucher **EXPIRED**; các điều kiện khác hợp lệ | Áp dụng voucher | Bị từ chối vì voucher đã hết hạn |
| TC-VCH-07 | Tài khoản **GOLD**; voucher hợp lệ; tổng tiền hàng 1.500.000 đồng | Áp dụng voucher | Mức giảm là 100.000 đồng do giới hạn tối đa |
| TC-VCH-08 | Voucher ở trạng thái **DRAFT** | Thử áp dụng trước khi phát hành | Bị từ chối; sau khi chuyển sang **ACTIVE**, hành vi phải phù hợp với các điều kiện còn lại |

TC-VCH-01 kiểm tra luồng thành công; TC-VCH-02 và TC-VCH-03 tập trung vào hai phía của ngưỡng; TC-VCH-04 đến TC-VCH-06 kiểm tra từng điều kiện loại trừ; TC-VCH-07 xác minh mức giảm tối đa; TC-VCH-08 kiểm tra ảnh hưởng của trạng thái.

Bộ test case trên chưa tự định nghĩa quy tắc làm tròn cho phần giảm giá có phần thập phân, múi giờ hết hạn hoặc thứ tự thông báo khi nhiều điều kiện cùng sai. Các nội dung đó phải được xác nhận trong cơ sở kiểm thử trước khi ghi một kết quả kỳ vọng chính xác. Đây là ví dụ về việc thiết kế tốt cần quay lại phân tích khi phát hiện thiếu thông tin.

### 3.3. Xác định độ bao phủ có ý nghĩa

Đếm số test case không cho biết đầy đủ chất lượng thiết kế. Cần xem bộ kiểm thử bao phủ những gì:

- **Bao phủ yêu cầu:** mỗi yêu cầu hoặc tiêu chí chấp nhận quan trọng có test case liên quan.
- **Bao phủ điều kiện:** từng điều kiện nghiệp vụ có ít nhất trường hợp xác minh đúng và sai phù hợp.
- **Bao phủ giá trị biên:** các giá trị sát dưới, đúng tại và sát trên ranh giới được kiểm tra.
- **Bao phủ quyết định:** các nhánh quyết định quan trọng và tổ hợp điều kiện có rủi ro được kiểm tra.
- **Bao phủ trạng thái và chuyển trạng thái:** trạng thái hợp lệ, sự kiện chuyển đổi và hành vi tại các trạng thái quan trọng được xác minh.
- **Bao phủ rủi ro:** các tình huống có tác động cao được ưu tiên và có bằng chứng kiểm thử.

Mức bao phủ cần gắn với phạm vi và tiêu chí đã thống nhất. Ví dụ, bảng quyết định năm quy tắc ở trên không đồng nghĩa đã kiểm tra toàn bộ mọi tổ hợp của bốn điều kiện. Nếu cần bao phủ toàn bộ tổ hợp, cần xác định rõ tiêu chí đó và thiết kế đủ trường hợp; nếu dùng bao phủ theo rủi ro hoặc theo từng điều kiện, cần ghi rõ giới hạn.

## 4. Triển khai kiểm thử: biến test case thành thứ có thể chạy

Triển khai kiểm thử (test implementation) chuẩn bị tài sản và điều kiện vận hành để test case có thể được thực thi lặp lại. Đây là bước nối thiết kế với hoạt động chạy thực tế.

### 4.1. Tổ chức test procedure, test suite và script

- **Test procedure** mô tả trình tự thực hiện một hoặc nhiều test case, bao gồm chuẩn bị, bước thao tác, kiểm tra và dọn dẹp.
- **Test suite** nhóm các test case theo mục tiêu, tính năng, mức rủi ro hoặc thời điểm chạy, chẳng hạn suite kiểm tra điều kiện áp dụng voucher.
- **Test script** là các chỉ dẫn hoặc mã tự động hóa một phần hay toàn bộ thao tác và phép kiểm tra.
- **Test data** là dữ liệu cần thiết để tạo tiền điều kiện và đầu vào, chẳng hạn tài khoản **GOLD**, voucher đang hoạt động và giỏ hàng có tổng tiền xác định.
- **Test environment** gồm ứng dụng, dịch vụ phụ thuộc, cấu hình, cơ sở dữ liệu, quyền truy cập và các thành phần cần thiết để chạy kiểm thử.

Không phải test case nào cũng cần tự động hóa. Một trường hợp có thể được chạy thủ công nếu thao tác khó tự động hóa hoặc chỉ cần xác minh một lần. Ngược lại, các quy tắc ổn định, lặp lại thường xuyên và có kết quả xác định có thể phù hợp với tự động hóa.

### 4.2. Chuẩn bị dữ liệu và môi trường

Với TC-VCH-01, người triển khai cần chuẩn bị một tài khoản **GOLD**, một voucher **ACTIVE** chưa được tài khoản sử dụng và giỏ hàng có tổng tiền hàng 800.000 đồng. Dữ liệu phải được kiểm soát để test case không phụ thuộc vào trạng thái còn sót lại từ lần chạy trước.

Một thủ tục triển khai có thể gồm:

1. Tạo hoặc chọn tài khoản kiểm thử có hạng **GOLD**.
2. Tạo voucher với trạng thái, tỷ lệ giảm và mức giảm tối đa đã xác định.
3. Đảm bảo tài khoản chưa có bản ghi đổi voucher.
4. Tạo giỏ hàng với tổng tiền hàng đúng giá trị cần kiểm tra.
5. Xác nhận môi trường đang dùng đúng phiên bản ứng dụng và cấu hình.
6. Chạy test case, lưu dữ liệu đầu vào và kết quả quan sát.
7. Xóa hoặc khôi phục dữ liệu kiểm thử để lần chạy sau có tiền điều kiện giống nhau.

Với kiểm thử phụ thuộc thời gian, cần có cách kiểm soát đồng hồ hoặc thiết lập thời điểm dữ liệu rõ ràng. Với kiểm thử đồng thời, cần chuẩn bị cách gửi các yêu cầu gần như cùng lúc và thu thập kết quả từ cả hai yêu cầu. Nếu môi trường không thể tái tạo tiền điều kiện, test case có thể bị **blocked**; không nên ghi **fail** khi chưa có bằng chứng rằng sản phẩm xử lý sai.

### 4.3. Giữ nguyên ý nghĩa của test case khi tự động hóa

Khi chuyển test case thành script, các điều kiện và kết quả kỳ vọng đã được thiết kế phải được giữ nguyên. Script chỉ kiểm tra mã phản hồi HTTP nhưng bỏ qua trạng thái voucher hoặc số tiền giảm thực tế thì chưa thực hiện đầy đủ mục tiêu của test case.

Nên tách rõ:

- Phần chuẩn bị dữ liệu và tiền điều kiện.
- Phần thao tác hoặc gọi API.
- Phần xác minh kết quả thực tế với kết quả mong đợi.
- Phần thu thập log, mã giao dịch và bằng chứng.
- Phần dọn dẹp hoặc khôi phục dữ liệu.

Script nên có thể chạy lại an toàn. Nếu một lần chạy làm voucher chuyển sang trạng thái đã dùng, lần chạy tiếp theo phải tạo lại dữ liệu hoặc khôi phục trạng thái theo cách được kiểm soát. Nếu không, kết quả có thể thay đổi chỉ vì thứ tự chạy.

## 5. Thực thi và phản hồi kết quả

Khi thực thi, người kiểm thử hoặc hệ thống tự động chạy test procedure/script trên môi trường đã chuẩn bị. Kết quả thực tế được so sánh với kết quả mong đợi của test case. Mỗi lần chạy cần lưu đủ thông tin để người khác có thể hiểu và tái hiện kết quả.

Các trạng thái thường dùng:

- **Pass:** kết quả thực tế đáp ứng kết quả mong đợi.
- **Fail:** có bằng chứng kết quả thực tế khác với kết quả mong đợi do hành vi sản phẩm.
- **Blocked:** không thể chạy hoặc kết luận vì thiếu môi trường, dữ liệu, quyền truy cập hay phụ thuộc.
- **Not run:** chưa được thực thi trong đợt kiểm thử.

Khi test fail, cần ghi lại phiên bản ứng dụng, môi trường, dữ liệu, bước tái hiện, kết quả mong đợi, kết quả thực tế và bằng chứng liên quan. Defect report nên liên kết với test case và yêu cầu tương ứng. Sau khi lỗi được sửa, chạy lại test case để xác minh; đồng thời cân nhắc chạy các test liên quan để phát hiện hồi quy.

Một kết quả **blocked** cần được xử lý khác với **fail**. Ví dụ, nếu dịch vụ thanh toán thử nghiệm ngừng hoạt động, không thể kết luận logic voucher sai chỉ vì test không hoàn tất. Ghi đúng trạng thái giúp báo cáo phản ánh trung thực mức độ kiểm thử đã thực hiện.

## 6. Truy vết xuyên suốt các hoạt động

Truy vết (traceability) liên kết cơ sở kiểm thử với điều kiện, test case, tài sản thực thi và kết quả. Mục tiêu là trả lời được ba câu hỏi: yêu cầu nào đang được kiểm tra, test case nào xác minh yêu cầu đó và kết quả chạy nào chứng minh việc xác minh đã diễn ra.

Ví dụ, với quy tắc ngưỡng 500.000 đồng:

| Mức truy vết | Ví dụ |
|---|---|
| Yêu cầu | BR-VCH-02: tổng tiền hàng phải từ 500.000 đồng |
| Điều kiện kiểm thử | CON-VCH-02: chỉ chấp nhận đơn hàng đạt ngưỡng |
| Test case | TC-VCH-02: 499.999 đồng bị từ chối; TC-VCH-03: 500.000 đồng được chấp nhận |
| Tài sản triển khai | PROC-VCH-BOUNDARY và script kiểm tra ngưỡng |
| Kết quả thực thi | RUN-2026-001: trạng thái từng test case, phiên bản, môi trường và bằng chứng |
| Defect nếu có | BUG-123 liên kết đến test case thất bại và lần chạy phát hiện lỗi |

Liên kết này hỗ trợ phân tích tác động khi yêu cầu thay đổi. Nếu ngưỡng được đổi từ 500.000 thành 600.000 đồng, nhóm có thể tìm các điều kiện, test case và script liên quan để cập nhật. Truy vết cũng giúp phát hiện yêu cầu chưa có kiểm thử hoặc test case không còn liên kết với nhu cầu hiện tại.

Nên dùng mã định danh ổn định thay vì chỉ dựa vào tên hiển thị. Khi test case được sửa hoặc chia nhỏ, giữ lịch sử và cập nhật liên kết để người xem hiểu được thay đổi. Không cần ép mọi dự án dùng cùng một công cụ; bảng tính, hệ thống quản lý kiểm thử, issue tracker hoặc liên kết trong repository đều có thể đáp ứng nếu thông tin nhất quán và dễ tra cứu.

## 7. Ví dụ về sự phối hợp giữa ba hoạt động

Giả sử trong lúc thực thi, TC-VCH-03 với tổng tiền hàng đúng 500.000 đồng bị từ chối. Cách xử lý phụ thuộc vào bằng chứng:

1. **Kiểm tra kết quả và dữ liệu thực tế.** Xác nhận giỏ hàng có đúng 500.000 đồng tiền hàng, không bị cộng hoặc trừ phí vận chuyển, tài khoản đủ hạng và voucher đang hoạt động, chưa sử dụng.
2. **Kiểm tra thủ tục và script.** Nếu dữ liệu được chuẩn bị sai, sửa bước triển khai rồi chạy lại. Đây chưa phải bằng chứng lỗi sản phẩm.
3. **Nếu dữ liệu và thao tác đúng, kiểm tra yêu cầu.** Cơ sở kiểm thử nói rõ “từ 500.000 đồng trở lên” thì kỳ vọng được chấp nhận đã có căn cứ. Nếu yêu cầu chỉ ghi “đơn hàng tối thiểu 500.000 đồng” nhưng không định nghĩa cơ sở tính, cần làm rõ ở phân tích.
4. **Ghi nhận lỗi nếu hành vi sản phẩm trái với yêu cầu đã xác nhận.** Liên kết defect với test case và yêu cầu, kèm dữ liệu, bước tái hiện và bằng chứng.
5. **Cập nhật bộ kiểm thử khi cần.** Sau khi sửa lỗi, chạy lại TC-VCH-03 và các trường hợp biên liên quan như TC-VCH-02. Nếu nguyên nhân cho thấy còn một lớp dữ liệu chưa được xét, bổ sung test case ở bước thiết kế.

Ví dụ này cho thấy kết quả thực thi có thể phát hiện vấn đề ở bất kỳ mắt xích nào. Một quy trình kiểm thử tốt cho phép xác định vấn đề nằm ở yêu cầu, thiết kế, chuẩn bị hay hành vi sản phẩm trước khi đưa ra kết luận.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hệ quả | Cách xử lý |
|---|---|---|
| Xem phân tích và thiết kế là một việc | Điều kiện kiểm thử và test case bị trộn lẫn; khó nhận ra yêu cầu chưa rõ | Ghi riêng điều kiện cần kiểm tra và trường hợp cụ thể dùng để kiểm tra |
| Viết test case mà không có kết quả mong đợi | Người chạy không có căn cứ kết luận pass/fail | Xác định kết quả quan sát được và tiêu chí chấp nhận cho từng trường hợp |
| Coi triển khai kiểm thử là viết script | Bỏ sót dữ liệu, môi trường, thủ tục và khả năng chạy lại | Xem xét toàn bộ tài sản cần thiết để thực thi |
| Dùng một test case cho mọi lớp dữ liệu | Bỏ sót biên, ngoại lệ hoặc nhánh nghiệp vụ | Chọn kỹ thuật theo cấu trúc điều kiện và rủi ro |
| Đánh giá chất lượng bằng số lượng test case | Có thể nhiều test nhưng vẫn thiếu yêu cầu quan trọng | Theo dõi bao phủ yêu cầu, điều kiện, biên, trạng thái và rủi ro |
| Ghi **fail** khi môi trường không sẵn sàng | Báo cáo sai về chất lượng sản phẩm | Dùng **blocked** khi chưa thể thực thi hoặc kết luận |
| Không duy trì liên kết truy vết | Khó đánh giá tác động khi yêu cầu thay đổi | Liên kết mã yêu cầu, điều kiện, test case, lần chạy và defect |

## 9. Checklist kiểm tra chất lượng đầu ra

Trước khi chuyển từ hoạt động này sang hoạt động tiếp theo, có thể dùng các câu hỏi sau:

**Sau phân tích kiểm thử**
- Các yêu cầu và quy tắc nghiệp vụ liên quan đã được đọc và xác định nguồn chưa?
- Điều kiện kiểm thử có thể quan sát và xác minh được không?
- Điểm mơ hồ, giả định và phụ thuộc đã được ghi nhận để xác nhận chưa?
- Rủi ro đã được đánh giá để định hướng độ sâu kiểm thử chưa?

**Sau thiết kế kiểm thử**
- Mỗi test case có mục tiêu, tiền điều kiện, đầu vào, bước thực hiện và kết quả mong đợi không?
- Các lớp tương đương, giá trị biên, tổ hợp điều kiện và trạng thái quan trọng đã được cân nhắc chưa?
- Mức bao phủ được chọn có phù hợp với yêu cầu và rủi ro không?
- Test case có liên kết về yêu cầu hoặc điều kiện kiểm thử không?

**Sau triển khai kiểm thử**
- Dữ liệu và môi trường có thể tạo lại tiền điều kiện một cách ổn định không?
- Test procedure hoặc script có giữ nguyên ý nghĩa của test case không?
- Test suite và thứ tự chạy có phù hợp với mục tiêu và phụ thuộc không?
- Có cách thu thập bằng chứng và dọn dẹp dữ liệu sau chạy không?

**Sau thực thi kiểm thử**
- Mỗi trường hợp đã chạy có trạng thái và kết quả thực tế rõ ràng không?
- Các trường hợp fail có đủ thông tin để tái hiện và liên kết defect không?
- Các trường hợp blocked có nguyên nhân và hành động xử lý rõ ràng không?
- Việc sửa lỗi có được retest và đánh giá hồi quy phù hợp không?

## 10. Kết luận

Phân tích kiểm thử, thiết kế test và triển khai thực thi là những hoạt động liên tiếp về mục tiêu và liên tục về phản hồi. Phân tích tạo ra điều kiện kiểm thử từ yêu cầu và quy tắc nghiệp vụ. Thiết kế biến điều kiện thành test case với dữ liệu và kết quả mong đợi. Triển khai chuẩn bị thủ tục, script, suite, dữ liệu và môi trường để chạy. Thực thi cung cấp bằng chứng về hành vi thực tế và phản hồi để cải thiện các hoạt động trước đó.

Khi duy trì ranh giới đầu ra rõ ràng, áp dụng kỹ thuật thiết kế phù hợp và giữ truy vết xuyên suốt, nhóm có thể giải thích được vì sao một test case tồn tại, nó bao phủ rủi ro nào và kết quả chạy chứng minh điều gì. Đó là nền tảng để tăng độ bao phủ có ý nghĩa và đưa ra đánh giá chất lượng đáng tin cậy.
