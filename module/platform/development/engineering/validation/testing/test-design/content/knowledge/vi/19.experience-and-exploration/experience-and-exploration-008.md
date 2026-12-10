# Chuyển phát hiện có giá trị thành test hồi quy phù hợp

Kiểm thử khám phá (*exploratory testing*), phản hồi người dùng, sự cố production và quá trình điều tra lỗi thường tạo ra những phát hiện mà bộ test hiện tại chưa bao phủ. Một phát hiện có thể chỉ ra quy tắc nghiệp vụ bị hiểu sai, một nhánh xử lý bị bỏ sót, dữ liệu thay đổi theo thứ tự bất ngờ hoặc một tương tác giữa các thành phần gây ra lỗi. Nếu chỉ sửa lỗi mà không giữ lại tình huống đã phát hiện, lỗi có thể xuất hiện lại trong một lần thay đổi sau.

Tuy nhiên, không phải mọi quan sát đều nên được chuyển nguyên xi thành một test hồi quy. Cần xác nhận phát hiện có giá trị, hiểu hành vi cần bảo vệ, tái hiện tình huống, tìm mức kiểm thử phù hợp và viết oracle đủ rõ. Test hồi quy tốt bảo vệ một quy tắc hoặc hành vi đã được xác nhận, có thể chạy lặp lại và giúp phát hiện lỗi tái xuất hiện với chi phí bảo trì hợp lý.

Bài học này trình bày cách chuyển phát hiện có giá trị thành test hồi quy (*regression test*) trong quy trình thiết kế kiểm thử. Trọng tâm là thu thập bằng chứng, phân loại và ưu tiên phát hiện, thu nhỏ tình huống tái hiện, chọn cấp độ kiểm thử, xác định kết quả mong đợi, tự động hóa phù hợp và duy trì khả năng truy vết.

## 1. Phát hiện có giá trị là gì?

Phát hiện có giá trị là một quan sát làm thay đổi hiểu biết của nhóm về rủi ro, yêu cầu hoặc hành vi thực tế của hệ thống. Nó có thể xác nhận một lỗi, bộc lộ một khoảng trống trong đặc tả hoặc chỉ ra rằng một tình huống ít được nghĩ đến vẫn có thể xảy ra.

Ví dụ:

- Một đơn hàng bị tính phí giao hàng theo địa chỉ cũ sau khi khách hàng đổi địa chỉ.
- Người dùng không có quyền vẫn gọi được API dù nút thao tác đã bị ẩn trên giao diện.
- Hai yêu cầu đặt chỗ đồng thời cùng nhận một chỗ cuối cùng.
- Một callback thanh toán được gửi lặp và làm giao dịch được ghi nhận hai lần.
- Một ngày hợp lệ theo định dạng nhưng không tồn tại trong lịch, chẳng hạn ngày 30 tháng 2.
- Một thao tác import chấp nhận dữ liệu thiếu trường bắt buộc rồi tạo bản ghi không hoàn chỉnh.
- Một lỗi chỉ xuất hiện trên một phiên bản trình duyệt hoặc với một cấu hình nhất định.

Một phát hiện có thể có giá trị ngay cả khi chưa xác định được đó là defect. Ví dụ, người dùng kỳ vọng một hành vi khác với cách nhóm hiểu yêu cầu. Đây là tín hiệu cần làm rõ quy tắc và rủi ro. Không nên vội biến kỳ vọng chưa được xác nhận thành expected result của test.

### 1.1. Phân loại nguồn phát hiện

| Nguồn | Ví dụ | Giá trị có thể mang lại |
|---|---|---|
| Exploratory testing | Tester thử chuỗi thao tác ngoài kịch bản định sẵn | Phát hiện nhánh hoặc tương tác chưa được bao phủ |
| Defect report | Người dùng báo số tiền hoặc trạng thái sai | Bằng chứng về lỗi quan sát được |
| Production incident | Dịch vụ xử lý giao dịch trùng | Phát hiện rủi ro vận hành và tính toàn vẹn |
| Log, metric, trace | Tỷ lệ timeout tăng sau một thay đổi | Gợi ý tình huống cần điều tra |
| Customer support | Nhiều người không thể hoàn tất một luồng | Phát hiện vấn đề lặp lại hoặc ảnh hưởng rộng |
| Code review | Một nhánh mới chưa xử lý đầy đủ enum | Phát hiện nguy cơ trước khi lỗi xảy ra |
| Security review | API bỏ qua kiểm tra quyền theo phạm vi | Phát hiện rủi ro bảo mật |
| Thay đổi yêu cầu | Quy tắc mới làm mất hiệu lực một giả định cũ | Phát hiện cần cập nhật hoặc loại bỏ test |

Không phải nguồn nào cũng đủ bằng chứng để kết luận. Một metric bất thường có thể là dấu hiệu, nhưng cần điều tra thêm để xác định điều kiện và hành vi cụ thể.

### 1.2. Phân biệt phát hiện, triệu chứng và nguyên nhân

- **Phát hiện:** điều tester hoặc người dùng quan sát được.
- **Triệu chứng:** biểu hiện trực tiếp của vấn đề, chẳng hạn tổng tiền trên màn hình sai.
- **Nguyên nhân gốc (root cause):** lý do kỹ thuật hoặc nghiệp vụ khiến triệu chứng xảy ra, chẳng hạn phí giao hàng không được tính lại sau khi địa chỉ thay đổi.
- **Quy tắc cần bảo vệ:** hành vi được xác nhận mà test hồi quy phải kiểm tra, chẳng hạn phí giao hàng phải tương ứng với địa chỉ đang chọn khi chốt đơn.

Test chỉ kiểm tra triệu chứng có thể không bắt được nguyên nhân. Ngược lại, test gắn chặt vào một chi tiết triển khai có thể hỏng khi code được refactor dù hành vi vẫn đúng. Hãy thiết kế test quanh quy tắc và kết quả quan sát được.

## 2. Xác nhận phát hiện trước khi viết test hồi quy

Trước khi thêm test, cần xác định điều gì đã xảy ra và hành vi đúng phải là gì. Nếu chưa xác nhận được quy tắc, test có thể khóa một hành vi sai hoặc một giả định chưa thống nhất.

Một quy trình triage cơ bản:

1. Đọc mô tả phát hiện và thu thập bằng chứng gốc.
2. Xác định chức năng, actor, dữ liệu và môi trường liên quan.
3. Thử tái hiện bằng các bước có thể lặp lại.
4. So sánh actual result với requirement, business rule hoặc hợp đồng đã được phê duyệt.
5. Xác định phạm vi ảnh hưởng và mức rủi ro.
6. Phân loại phát hiện và quyết định hành động tiếp theo.

### 2.1. Các kết quả triage thường gặp

| Kết quả | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Defect đã xác nhận | Hành vi thực tế vi phạm yêu cầu hoặc hợp đồng | Sửa lỗi và thiết kế test hồi quy |
| Đặc tả chưa rõ | Chưa có căn cứ để xác định expected result | Làm rõ với chủ sở hữu nghiệp vụ trước khi chốt oracle |
| Hành vi đúng theo thiết kế | Kỳ vọng của người báo khác với quy tắc hiện hành | Giải thích, cập nhật tài liệu hoặc xem xét thay đổi yêu cầu |
| Trùng phát hiện | Đã có defect hoặc test khác ghi nhận cùng vấn đề | Liên kết bằng chứng; bổ sung điều kiện mới nếu có giá trị |
| Chưa tái hiện được | Chưa tìm thấy điều kiện tạo ra lỗi | Giữ lại bằng chứng, điều tra thêm hoặc theo dõi |
| Lỗi môi trường hoặc dữ liệu test | Vấn đề không thuộc hành vi sản phẩm | Sửa setup; chỉ tạo test nếu cần bảo vệ cơ chế môi trường |
| Rủi ro tiềm ẩn | Chưa có lỗi quan sát được nhưng có đường dẫn đến lỗi đáng kể | Đánh giá rủi ro và thiết kế test phòng ngừa nếu phù hợp |

“Chưa tái hiện được” không đồng nghĩa với “không có lỗi”. Có thể thiếu dữ liệu, thứ tự sự kiện, cấu hình hoặc điều kiện thời gian. Ghi rõ điều đã thử và bằng chứng còn thiếu để tránh đóng phát hiện quá sớm.

### 2.2. Xác định hành vi đúng từ nguồn có thẩm quyền

Expected result nên dựa trên một nguồn được xác nhận:

- Requirement hoặc acceptance criteria.
- Business rule đã được chủ sở hữu nghiệp vụ phê duyệt.
- API contract hoặc schema.
- State model hoặc decision table.
- Chính sách bảo mật và quyền.
- Quy tắc vận hành hoặc SLA đã công bố.

Nếu các nguồn mâu thuẫn, cần ghi nhận điểm chưa thống nhất và xin quyết định từ người có thẩm quyền. Không dùng kết quả hiện tại của hệ thống làm bằng chứng rằng hệ thống đang đúng.

## 3. Ghi lại phát hiện đủ chi tiết để tái hiện

Một mô tả như “đôi khi thanh toán sai” chưa đủ để tạo test. Cần ghi những điều kiện có khả năng làm thay đổi kết quả.

Thông tin nên thu thập:

- Mã phát hiện hoặc defect ID.
- Thời điểm xảy ra và múi giờ.
- Phiên bản ứng dụng, build hoặc release.
- Môi trường và cấu hình liên quan.
- Actor, vai trò và quyền.
- Trạng thái ban đầu của dữ liệu.
- Đầu vào cụ thể, đơn vị và nguồn dữ liệu.
- Các bước theo đúng thứ tự.
- Actual result và expected result theo nguồn đã xác nhận.
- Tần suất tái hiện hoặc tỷ lệ xuất hiện nếu biết.
- Request ID, correlation ID, log, trace hoặc ảnh chụp đã được làm sạch dữ liệu nhạy cảm.
- Tác động đến người dùng, dữ liệu, tiền hoặc hoạt động vận hành.

### 3.1. Mẫu ghi nhận phát hiện

| Trường | Nội dung |
|---|---|
| Finding ID | Mã duy nhất của phát hiện |
| Summary | Một câu mô tả hành vi quan sát được |
| Source | Exploratory, support, production, review hoặc nguồn khác |
| Build / environment | Phiên bản, môi trường, cấu hình |
| Actor | Vai trò, quyền và phạm vi tài nguyên |
| Preconditions | Trạng thái và dữ liệu trước khi thao tác |
| Input | Giá trị cụ thể, đơn vị, thời gian hoặc payload |
| Steps | Các bước theo thứ tự |
| Actual | Điều đã quan sát |
| Expected basis | Requirement, rule hoặc contract liên quan |
| Evidence | Request ID, trace, log, ảnh hoặc dữ liệu đã khử nhạy cảm |
| Impact | Hậu quả và phạm vi ảnh hưởng |
| Reproducibility | Luôn xảy ra, thỉnh thoảng hoặc chưa tái hiện |

Không đưa mật khẩu, token, thông tin thanh toán thật hoặc dữ liệu cá nhân không cần thiết vào test case. Hãy thay bằng fixture giả lập và tham chiếu an toàn đến bằng chứng được quản lý theo chính sách của tổ chức.

### 3.2. Tách sự kiện quan sát khỏi giả thuyết

Ví dụ:

| Loại | Nội dung |
|---|---|
| Quan sát | Hai đơn đặt cùng một chỗ cuối đều nhận trạng thái Confirmed |
| Bằng chứng | Hai request có thời gian chồng lấn; cả hai trả mã thành công; số chỗ còn lại thành -1 |
| Giả thuyết | Kiểm tra sức chứa và ghi đặt chỗ không nằm trong cùng thao tác nguyên tử |
| Cần xác minh | Có thể tái hiện với hai phiên đồng thời; dữ liệu và log xác định thứ tự đọc/ghi |
| Quy tắc cần bảo vệ | Không xác nhận số lượng đặt vượt sức chứa còn khả dụng |

Giả thuyết giúp định hướng điều tra nhưng không nên được ghi thành nguyên nhân đã xác nhận khi chưa có bằng chứng.

## 4. Đánh giá giá trị và mức ưu tiên của phát hiện

Không phải mọi phát hiện đều cần một test hồi quy mới hoặc cùng mức khẩn cấp. Hãy xem xét hậu quả, khả năng tái diễn, độ phơi nhiễm và chi phí phát hiện.

Các yếu tố thường dùng:

- **Impact:** mức độ hậu quả nếu lỗi xảy ra.
- **Likelihood:** khả năng lỗi xuất hiện lại hoặc xuất hiện trong điều kiện tương tự.
- **Exposure:** số người dùng, giao dịch, dữ liệu hoặc thành phần có thể bị ảnh hưởng.
- **Detectability:** khả năng phát hiện lỗi trước khi gây hậu quả.
- **Recurrence:** lỗi đã xuất hiện bao nhiêu lần hoặc có tái diễn sau sửa chưa.
- **Change proximity:** khu vực có vừa thay đổi hoặc có phụ thuộc thay đổi không.

Một cách chấm điểm đơn giản là Impact × Likelihood trên thang 1–5. Điểm dùng để xếp thứ tự tương đối; không phải xác suất thống kê. Nếu tổ chức có ma trận rủi ro chính thức, dùng ma trận đó và ghi căn cứ.

| Mức | Ví dụ | Hành động gợi ý |
|---|---|---|
| Critical | Mất tiền, lộ dữ liệu, vượt quyền nghiêm trọng, mất dữ liệu không phục hồi | Ưu tiên xử lý và bổ sung kiểm thử bảo vệ trước phát hành |
| High | Sai trạng thái giao dịch, đặt vượt sức chứa, lỗi ảnh hưởng nhiều người | Thêm test hồi quy ở cấp có thể bắt nguyên nhân; đưa vào bộ chạy quan trọng |
| Medium | Một nhánh ít dùng bị sai nhưng có workaround | Bổ sung test phù hợp và đưa vào regression theo phạm vi |
| Low | Sai lệch nhỏ, ảnh hưởng hẹp, dễ phát hiện và khôi phục | Cân nhắc test tự động, kiểm tra thủ công hoặc theo dõi |

Đừng chỉ xếp hạng theo tần suất. Một lỗi hiếm nhưng có hậu quả bảo mật hoặc tài chính nghiêm trọng vẫn có thể cần ưu tiên cao.

## 5. Tìm tình huống tái hiện tối thiểu

Một phát hiện thường chứa nhiều bước và dữ liệu không cần thiết. Hãy giảm tình huống về điều kiện nhỏ nhất vẫn làm lỗi xuất hiện. Đây là bước quan trọng để tạo test nhanh, ổn định và dễ chẩn đoán.

### 5.1. Cách thu nhỏ kịch bản

1. Giữ lại actor, trạng thái và dữ liệu liên quan trực tiếp đến lỗi.
2. Loại các thao tác không ảnh hưởng đến kết quả.
3. Giảm số lượng bản ghi hoặc sự kiện.
4. Đơn giản hóa giá trị đầu vào nhưng giữ nguyên lớp hoặc biên gây lỗi.
5. Giữ lại thứ tự sự kiện nếu lỗi phụ thuộc trình tự.
6. Giữ lại cấu hình hoặc phiên bản môi trường nếu chúng là điều kiện kích hoạt.
7. Chạy lại sau mỗi lần thu nhỏ để xác nhận lỗi vẫn xuất hiện.

Không xóa điều kiện chỉ vì nó có vẻ không quan trọng. Nếu lỗi phụ thuộc vào thời gian, đồng thời hoặc trạng thái trước đó, việc rút ngắn kịch bản có thể vô tình loại bỏ nguyên nhân.

### 5.2. Ví dụ thu nhỏ lỗi tính phí

Phát hiện ban đầu gồm nhiều bước: đăng nhập, thêm nhiều sản phẩm, thay đổi số lượng, chọn địa chỉ, đổi phương thức thanh toán, quay lại giỏ hàng và đặt đơn. Sau khi điều tra, lỗi chỉ xuất hiện khi phí được tính theo địa chỉ cũ.

Kịch bản tối thiểu có thể là:

1. Tạo giỏ hàng hợp lệ với một sản phẩm.
2. Chuẩn bị địa chỉ A có phí 20.000 đồng và địa chỉ B có phí 35.000 đồng.
3. Chọn A để hệ thống tính phí.
4. Đổi sang B.
5. Gửi yêu cầu đặt hàng.
6. Kiểm tra phí trong payload và đơn đã lưu.

Expected result: đơn phải dùng phí 35.000 đồng theo quy tắc tính phí tại thời điểm xác nhận. Kịch bản không cần giữ các thao tác không liên quan đến việc thay đổi địa chỉ.

### 5.3. Khi lỗi không tái hiện ổn định

Nếu lỗi chỉ xuất hiện thỉnh thoảng:

- Ghi lại tần suất và số lần thử.
- Dùng dữ liệu và seed xác định nếu có yếu tố ngẫu nhiên.
- Kiểm soát thời gian, timezone và thứ tự sự kiện.
- Dùng barrier hoặc hook xác định cho concurrency.
- Thu thập correlation ID và version.
- Tách độ trễ môi trường khỏi hành vi sản phẩm.

Không biến một test ngẫu nhiên khó kiểm soát thành test hồi quy bắt buộc nếu chưa có oracle và cơ chế tái hiện đủ tin cậy. Có thể giữ một kiểm thử khám phá hoặc stress test riêng để tiếp tục tìm điều kiện.

## 6. Từ nguyên nhân đến quy tắc cần bảo vệ

Trước khi viết test, hãy diễn đạt điều cần bảo vệ thành một quy tắc có thể kiểm chứng. Quy tắc nên độc lập với chi tiết triển khai, trừ khi chính hợp đồng kỹ thuật là mục tiêu.

Ví dụ:

| Phát hiện | Quy tắc cần bảo vệ |
|---|---|
| Đổi địa chỉ nhưng phí không đổi | Phí giao hàng phải được tính theo địa chỉ đang chọn khi xác nhận đơn |
| API cho người không có quyền xác nhận | Chỉ actor có quyền phù hợp và đúng phạm vi mới được xác nhận |
| Callback lặp cộng tiền hai lần | Một giao dịch thanh toán được áp dụng tối đa một lần theo idempotency key |
| Hai yêu cầu cùng lấy chỗ cuối | Tổng số chỗ được xác nhận không vượt sức chứa khả dụng |
| Ngày không tồn tại được chấp nhận | Trường ngày phải biểu diễn một ngày lịch hợp lệ |
| Response cũ ghi đè kết quả tìm kiếm mới | Chỉ kết quả thuộc truy vấn hiện hành được hiển thị |

Một quy tắc tốt có thể được kiểm tra bằng đầu vào, trạng thái và kết quả quan sát được. Nếu quy tắc chỉ mô tả “hàm X phải được gọi” hoặc “biến Y phải được reset”, hãy xem liệu có thể diễn đạt hành vi bên ngoài trước hay không.

## 7. Chọn cấp độ test phù hợp với nguyên nhân

Test hồi quy nên đặt ở cấp thấp nhất có thể bắt được nguyên nhân một cách đáng tin cậy. Cấp thấp thường chạy nhanh và dễ chẩn đoán; cấp cao cần thiết khi lỗi phụ thuộc tích hợp, giao diện hoặc hạ tầng.

| Cấp độ | Phù hợp khi phát hiện liên quan đến | Ví dụ |
|---|---|---|
| Unit | Quy tắc thuần, tính toán, nhánh, validation cục bộ | Làm tròn chiết khấu sai tại biên |
| Component | Tương tác giữa các lớp trong một thành phần | State không được reset khi đổi bản ghi |
| API / service | Hợp đồng request/response, quyền, trạng thái hoặc idempotency | API từ chối actor thiếu quyền |
| Integration | Giao tiếp giữa dịch vụ, database, cache, queue hoặc payment sandbox | Callback lặp làm cập nhật giao dịch hai lần |
| End-to-end | Hành trình người dùng qua nhiều thành phần và giao diện | Đổi địa chỉ trên UI rồi xác nhận đơn |
| Performance / concurrency | Tải, tranh chấp tài nguyên hoặc thứ tự xử lý | Hai request cùng giữ chỗ cuối |
| Security | Quyền, dữ liệu, ranh giới tin cậy và truy cập trái phép | Truy cập bản ghi ngoài tenant |

### 7.1. Chọn test ở nơi có thể bắt nguyên nhân

Nếu lỗi do hàm tính phí dùng sai địa chỉ, unit test cho quy tắc tính phí có thể bắt lỗi nhanh. Nhưng nếu nguyên nhân là UI không gửi lại địa chỉ mới, cần component hoặc API test. Nếu lỗi chỉ xảy ra khi request đi qua gateway và dịch vụ đơn hàng, cần integration test.

Một chiến lược hợp lý có thể giữ:

- Một test cấp thấp để bảo vệ quy tắc tính phí.
- Một test API hoặc integration để bảo vệ luồng cập nhật địa chỉ.
- Một test E2E chọn lọc nếu hành vi trên giao diện có rủi ro riêng.

Không cần sao chép toàn bộ tổ hợp dữ liệu lên mọi cấp. Hãy phân bổ test theo khả năng phát hiện nguyên nhân và chi phí chạy.

### 7.2. Không chỉ chọn cấp thấp nhất bằng mọi giá

Một unit test có thể chứng minh hàm tính phí đúng nhưng không phát hiện cache key sai hoặc dữ liệu không được truyền giữa các dịch vụ. Nếu phát hiện nằm ở ranh giới tích hợp, phải giữ test ở ranh giới đó.

Nguyên tắc thực hành:

- Unit cho quy tắc có thể cô lập.
- Integration cho hợp đồng và trạng thái xuyên thành phần.
- E2E cho hành vi người dùng có giá trị cao hoặc lỗi chỉ thấy qua toàn luồng.
- Performance/concurrency cho lỗi phụ thuộc tải và tranh chấp.

## 8. Thiết kế oracle cho test hồi quy

Oracle xác định test pass hay fail. Test hồi quy không nên chỉ kiểm tra rằng request trả thành công hoặc giao diện không hiển thị lỗi.

Một oracle tốt có thể gồm:

- Giá trị trả về chính xác.
- Trạng thái trước và sau.
- Dữ liệu được lưu trong nguồn có thẩm quyền.
- Số lượng bản ghi hoặc event được tạo.
- Mã lỗi và thông báo theo hợp đồng.
- Tác động phụ như trừ tồn kho, gửi thông báo hoặc ghi audit.
- Bất biến nghiệp vụ phải luôn đúng.

### 8.1. Kiểm tra kết quả và tác động phụ

Ví dụ API từ chối người dùng không có quyền:

- Response là mã từ chối theo contract.
- Trạng thái bản ghi không đổi.
- Không tạo audit event thành công.
- Không gửi thông báo xác nhận.
- Không làm lộ dữ liệu ngoài phạm vi.

Nếu chỉ assert HTTP 403, test có thể bỏ sót việc hệ thống đã cập nhật dữ liệu trước khi trả lỗi.

### 8.2. Dùng bất biến làm oracle

Bất biến là điều kiện phải đúng với mọi trạng thái hợp lệ. Ví dụ:

~~~text
confirmed_seats <= total_capacity
applied_payment_count(transaction_id) <= 1
final_balance = initial_balance + credits - debits
~~~

Chỉ dùng bất biến khi phạm vi dữ liệu và tập sự kiện được kiểm soát. Nếu có điều chỉnh ngoài kịch bản, phải đưa chúng vào phép tính hoặc cô lập fixture để oracle không bị nhiễu.

### 8.3. Không overfit vào thông báo hoặc chi tiết không ổn định

Nếu nội dung thông báo có thể thay đổi theo ngôn ngữ hoặc thiết kế, hãy assert mã lỗi, trạng thái hoặc nội dung cốt lõi theo contract. Nếu mục tiêu chính là nội dung UX, khi đó kiểm tra văn bản hiển thị có thể là một phần của oracle.

Không nên assert một ID ngẫu nhiên, timestamp chính xác hoặc thứ tự trường JSON nếu hợp đồng không bảo đảm những giá trị đó. Kiểm tra thuộc tính có ý nghĩa thay vì chi tiết tình cờ của lần chạy.

## 9. Ví dụ đầy đủ: callback thanh toán bị xử lý lặp

Giả sử một phát hiện production cho thấy cùng một callback thanh toán đã được gửi lại sau timeout. Đơn hàng được đánh dấu đã thanh toán hai lần trong lịch sử xử lý, gây sai lệch báo cáo.

### 9.1. Ghi nhận và triage

| Thành phần | Nội dung |
|---|---|
| Finding ID | FIND-PAY-014 |
| Nguồn | Production incident |
| Actor | Payment gateway sandbox trong môi trường kiểm thử |
| Điều kiện trước | Đơn ở trạng thái Pending; giao dịch có ID duy nhất |
| Đầu vào | Hai callback cùng transaction ID và cùng kết quả thành công |
| Actual | Hai lần áp dụng nghiệp vụ hoặc ghi nhận thanh toán trùng |
| Expected basis | Quy tắc idempotency của callback |
| Rủi ro | Sai số liệu tài chính và trạng thái đơn |
| Giả thuyết | Callback lặp không được nhận diện theo transaction ID |

Sau khi xác nhận contract quy định callback cùng transaction ID chỉ được áp dụng một lần, phát hiện trở thành defect đã xác nhận.

### 9.2. Quy tắc cần bảo vệ

Một transaction ID đã được xử lý thành công không được tạo thêm lần ghi nhận thanh toán hoặc tác động nghiệp vụ khi callback tương tự được gửi lại. Hệ thống có thể trả lại kết quả đã xử lý hoặc một phản hồi idempotent theo contract.

### 9.3. Chọn cấp độ test

- Unit test cho hàm kiểm tra trạng thái đã xử lý nếu logic được cô lập.
- Integration test cho transaction, unique constraint hoặc idempotency store.
- API test cho callback lặp với cùng transaction ID.
- Không nhất thiết tạo E2E cho mọi callback nếu integration test đã kiểm tra đúng ranh giới và UI không tham gia vào lỗi.

### 9.4. Test case hồi quy

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-PAY-IDEMP-001 |
| Requirement | REQ-PAY-CALLBACK-02 |
| Finding | FIND-PAY-014 |
| Mục tiêu | Callback thành công lặp lại không áp dụng thanh toán lần thứ hai |
| Tiền điều kiện | Đơn Pending; transaction ID chưa được xử lý; dữ liệu số tiền và tiền tệ hợp lệ |
| Đầu vào | Hai callback hợp lệ có cùng transaction ID, amount, currency và kết quả |
| Bước 1 | Gửi callback thứ nhất |
| Expected 1 | Giao dịch được ghi nhận thành công; đơn chuyển trạng thái theo workflow |
| Bước 2 | Gửi lại callback cùng nội dung |
| Expected 2 | Hệ thống trả kết quả idempotent theo contract; không tạo giao dịch thanh toán thứ hai |
| Expected cuối | Số lần áp dụng thanh toán bằng 1; số dư và trạng thái đơn đúng; không phát thông báo thành công trùng |
| Bằng chứng | Request ID, transaction ID, payment record, order state, event và audit log |
| Cleanup | Xóa fixture hoặc hoàn nguyên dữ liệu sandbox do test tạo |

### 9.5. Mở rộng có mục tiêu

Sau khi test cơ bản ổn định, có thể bổ sung:

- Cùng transaction ID nhưng payload khác amount.
- Callback lặp đến đồng thời.
- Callback thành công đến sau callback thất bại.
- Callback đến sau khi đơn đã bị hủy.
- Timeout sau khi ghi thành công nhưng trước khi trả response.
- Retry từ queue sau khi worker khởi động lại.

Mỗi trường hợp cần expected result riêng từ contract. Không gộp tất cả vào một test khiến khó xác định quy tắc nào bị vi phạm.

## 10. Ví dụ đầy đủ: lỗi quyền truy cập được phát hiện khi khám phá

Tester nhận thấy nút “Xác nhận” bị ẩn với nhân viên không có quyền, nhưng gửi trực tiếp API vẫn cập nhật trạng thái đặt chỗ.

### Quy tắc cần bảo vệ

Chỉ actor có quyền xác nhận và thuộc phạm vi tài nguyên được phép mới có thể chuyển yêu cầu sang trạng thái đã xác nhận.

### Test hồi quy

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-BOOK-AUTH-004 |
| Finding | FIND-AUTH-009 |
| Cấp độ | API / service |
| Actor | Nhân viên chỉ có quyền xem |
| Tài nguyên | Đặt chỗ thuộc đúng chi nhánh nhưng đang chờ xác nhận |
| Hành động | Gửi API xác nhận trực tiếp |
| Expected | API từ chối theo contract; trạng thái vẫn Pending; không có xác nhận hoặc thông báo thành công |
| Bằng chứng | Response, quyền hiệu lực, trạng thái trước/sau và audit |

Test API được chọn vì lỗi nằm ở điểm thực thi quyền phía server. Có thể giữ thêm một test giao diện để bảo vệ việc ẩn nút, nhưng test UI không thay thế test API.

## 11. Quyết định tự động hóa test hồi quy

Không phải test hồi quy nào cũng cần tự động hóa ngay. Hãy cân nhắc:

- Tần suất chạy và tần suất chức năng thay đổi.
- Mức rủi ro nếu lỗi tái xuất hiện.
- Khả năng tái hiện ổn định.
- Độ rõ của oracle.
- Chi phí chuẩn bị và dọn dữ liệu.
- Khả năng chạy trong CI hoặc môi trường kiểm thử.
- Chi phí bảo trì test và fixture.

### 11.1. Dấu hiệu nên tự động hóa

- Lỗi nghiêm trọng hoặc có khả năng tái diễn.
- Luồng được chạy thường xuyên trong mỗi lần phát hành.
- Dữ liệu và điều kiện có thể tạo lại một cách xác định.
- Oracle rõ ràng và có thể kiểm tra tự động.
- Test bắt được lỗi ở cấp unit, API hoặc integration với chi phí hợp lý.
- Có nhiều cấu hình cần lặp lại.

### 11.2. Khi nên giữ kiểm tra thủ công hoặc khám phá

- Đánh giá cảm nhận, khả năng sử dụng hoặc nội dung thị giác cần phán đoán.
- Điều kiện lỗi chưa được hiểu hoặc chưa tái hiện ổn định.
- Môi trường bên ngoài không có sandbox hoặc dữ liệu xác định.
- Kịch bản chỉ có giá trị trong một cuộc điều tra cụ thể.
- Chi phí tự động hóa và bảo trì cao hơn lợi ích dự kiến.

Có thể tự động hóa phần kiểm tra dữ liệu hoặc API ổn định, đồng thời giữ bước đánh giá UX bằng tay. Không cần chọn duy nhất một hình thức cho toàn bộ phát hiện.

## 12. Đưa test vào đúng bộ regression

Một test mới cần được gắn vào nhóm chạy phù hợp để vừa phát hiện lỗi sớm vừa giữ thời gian phản hồi hợp lý.

| Nhóm suite | Mục tiêu | Ví dụ |
|---|---|---|
| Smoke | Xác minh hệ thống và luồng lõi hoạt động sau deploy | Tạo đơn cơ bản, đăng nhập |
| Critical regression | Bảo vệ hành vi rủi ro cao | Quyền truy cập, thanh toán, tồn kho |
| Feature regression | Bảo vệ chức năng hoặc module cụ thể | Upload, import, tìm kiếm |
| Full regression | Kiểm tra phạm vi rộng trước mốc phát hành | Các luồng nghiệp vụ và tích hợp chính |
| Extended / scheduled | Kiểm tra dài, tải, concurrency hoặc nhiều cấu hình | Tranh chấp đặt chỗ, stress, browser matrix |

Việc phân nhóm phụ thuộc pipeline và quy ước của dự án. Một test critical có thể chạy trong smoke nếu thời gian và setup cho phép; test concurrency dài thường phù hợp với suite mở rộng.

### 12.1. Dùng tag có ý nghĩa

Tag có thể mô tả:

- Module hoặc capability.
- Risk level.
- Regression tier.
- Test level.
- Platform hoặc browser.
- Loại dữ liệu hoặc boundary.
- Finding hoặc requirement liên quan.

Tránh tạo tag trùng nghĩa hoặc tag theo tên cá nhân. Quy ước tag cần ổn định để pipeline có thể chọn test đáng tin cậy.

### 12.2. Xác định khi nào chạy

- Sau khi sửa defect: chạy test hồi quy trực tiếp và test liên quan.
- Khi thay đổi component: chạy test của component và các dependency quan trọng.
- Trước phát hành: chạy critical và full regression theo tiêu chí release.
- Theo lịch: chạy concurrency, performance hoặc cấu hình mở rộng.
- Khi có incident mới: cập nhật test và phạm vi suite theo rủi ro.

Không nên chỉ chạy test mới rồi kết luận sửa lỗi an toàn. Một thay đổi có thể ảnh hưởng đến các hành vi liên quan.

## 13. Làm cho test hồi quy ổn định và độc lập

Test hồi quy cần chạy lặp lại với cùng điều kiện và cho kết quả nhất quán. Nếu test phụ thuộc dữ liệu do test trước tạo ra hoặc môi trường không kiểm soát, lỗi có thể bị che lấp bởi flaky test.

Các nguyên tắc:

- Mỗi test tự chuẩn bị trạng thái cần thiết hoặc dùng fixture có hợp đồng rõ.
- Dữ liệu test có định danh riêng và tránh xung đột khi chạy song song.
- Không phụ thuộc thứ tự test trừ khi suite được thiết kế rõ ràng cho một hành trình đầu cuối.
- Kiểm soát clock, timezone, random seed và dữ liệu ngoài.
- Dùng mock hoặc sandbox khi phù hợp, nhưng giữ integration test cho hợp đồng dịch vụ thật.
- Cleanup chỉ xóa dữ liệu do test tạo.
- Assert trạng thái sau lỗi và sau cleanup nếu có tác động phụ.

### 13.1. Tránh sleep cố định

Với xử lý bất đồng bộ, đừng mặc định chờ một khoảng thời gian rồi kiểm tra. Hãy polling theo điều kiện có timeout hoặc chờ sự kiện đồng bộ mà harness hỗ trợ.

Ví dụ:

~~~text
until deadline:
    result = read_order_status(order_id)
    if result == CONFIRMED:
        pass
fail("Order did not reach CONFIRMED within the contract timeout")
~~~

Timeout cần dựa trên hợp đồng hoặc đặc tính môi trường. Polling không nên gây tải quá mức và phải có điều kiện dừng rõ ràng.

### 13.2. Không dùng retry để che flaky test

Chạy lại test tự động cho đến khi pass có thể che lỗi thật. Nếu cần retry để xử lý lỗi môi trường tạm thời, hãy ghi nhận lần fail đầu, nguyên nhân retry và kết quả cuối. Test flaky cần được điều tra, sửa hoặc cách ly có kiểm soát với người chịu trách nhiệm và thời hạn xử lý.

Không nên chuyển một test quan trọng sang quarantine vô thời hạn. Trong thời gian cách ly, cần có biện pháp thay thế để kiểm soát rủi ro.

## 14. Tránh tạo test hồi quy trùng lặp hoặc quá chi tiết

Một phát hiện có thể đã được bao phủ bởi test hiện có. Trước khi thêm test, hãy tìm test liên quan theo requirement, hành vi, dữ liệu, cấp độ và oracle.

Có thể:

- Mở rộng test hiện có nếu nó đã kiểm tra đúng quy tắc và thêm điều kiện không làm test quá khó hiểu.
- Thêm một test riêng nếu có nhánh, trạng thái hoặc oracle khác.
- Tạo test ở cấp khác nếu lỗi nằm ở một ranh giới mà test hiện tại không đi qua.
- Liên kết phát hiện với test cũ nếu test đã bao phủ và chỉ thiếu bằng chứng hoặc truy vết.

Tránh:

- Sao chép test chỉ đổi tên ID.
- Gộp nhiều quy tắc độc lập vào một test lớn.
- Assert chi tiết nội bộ không thuộc contract.
- Tạo test với dữ liệu ngẫu nhiên không lưu seed hoặc không thể tái hiện.
- Giữ test cho hành vi đã bị loại bỏ mà không còn rủi ro hoặc người dùng.

### 14.1. Khi nào nên sửa test cũ?

Nếu requirement thay đổi, test cũ có thể cần cập nhật expected result. Trước khi sửa, xác định thay đổi là:

- Thay đổi yêu cầu có chủ đích.
- Sửa lỗi trong test hoặc fixture.
- Regression mới làm hành vi cũ sai.
- Thay đổi môi trường hoặc contract ngoài phạm vi.

Không thay expected result chỉ để làm pipeline xanh khi chưa có căn cứ nghiệp vụ. Ghi lại quyết định và liên kết tới phiên bản yêu cầu mới.

## 15. Bảo đảm khả năng truy vết từ phát hiện đến test

Một chuỗi truy vết có thể là:

~~~text
Finding / Incident
   -> Reproduction steps and evidence
      -> Confirmed requirement / business rule
         -> Root cause and risk
            -> Regression test case
               -> Test suite and automation job
                  -> Test run / result / defect
~~~

Bảng truy vết ví dụ:

| Finding ID | Requirement / Rule | Root cause area | Test ID | Suite |
|---|---|---|---|---|
| FIND-PAY-014 | REQ-PAY-CALLBACK-02 | Idempotency handling | TC-PAY-IDEMP-001 | Critical regression |
| FIND-AUTH-009 | REQ-BOOK-AUTH-01 | Server-side authorization | TC-BOOK-AUTH-004 | Critical regression |
| FIND-CHECKOUT-006 | REQ-CHECKOUT-SHIPPING-02 | Fee recalculation | TC-SHIP-FEE-003 | Feature regression |

Truy vết cần hai chiều:

- Từ phát hiện biết test nào ngăn lỗi tái xuất hiện.
- Từ test biết requirement, risk hoặc incident nào giải thích vì sao test tồn tại.

Nếu requirement thay đổi hoặc test bị xóa, liên kết giúp xác định tác động và lý do.

## 16. Đo lường hiệu quả của regression test

Không nên đánh giá chất lượng bộ regression chỉ bằng số lượng test. Hãy xem xét:

- Tỷ lệ phát hiện lỗi hồi quy trước phát hành.
- Số lỗi đã biết tái xuất hiện.
- Tỷ lệ test ổn định qua nhiều lần chạy.
- Thời gian chạy và thời gian phản hồi.
- Tỷ lệ test có requirement, risk và finding liên kết.
- Số test trùng lặp hoặc không còn giá trị.
- Số test bị quarantine và thời gian tồn tại.
- Phạm vi hành vi rủi ro cao chưa được bảo vệ.

Coverage theo dòng code có thể bổ sung thông tin nhưng không chứng minh test kiểm tra đúng hành vi. Một test có thể chạy qua dòng code mà không assert kết quả có ý nghĩa.

### 16.1. Dùng lỗi tái xuất hiện để cải thiện suite

Khi một defect đã sửa quay lại:

1. Kiểm tra test hồi quy tương ứng có tồn tại không.
2. Nếu có, xác định vì sao test không phát hiện: sai cấp độ, thiếu dữ liệu, oracle yếu, test không chạy hay test flaky.
3. Nếu chưa có, tạo test từ kịch bản tái hiện.
4. Nếu test đã pass nhưng production vẫn lỗi, xem xét khác biệt môi trường, cấu hình, tải hoặc dữ liệu.
5. Cập nhật risk và suite selection.

Đây là vòng phản hồi giúp bộ regression phản ánh các rủi ro thực tế thay vì chỉ tăng số lượng test theo thời gian.

## 17. Những sai lầm thường gặp

- **Chuyển mọi ghi nhận thành test ngay:** chưa xác nhận quy tắc hoặc actual result.
- **Chỉ ghi triệu chứng:** không biết điều kiện nào tạo ra lỗi.
- **Bỏ qua môi trường và dữ liệu:** không thể tái hiện hoặc kết quả không ổn định.
- **Khóa giả định chưa được phê duyệt:** test biến cách xử lý hiện tại thành quy tắc.
- **Chọn sai cấp độ:** unit test không bắt được lỗi ở API hoặc tích hợp.
- **Chỉ assert response:** bỏ sót thay đổi dữ liệu hoặc tác động phụ.
- **Test quá lớn:** nhiều mục tiêu trong một kịch bản làm khó chẩn đoán.
- **Test quá nhỏ nhưng mất ngữ cảnh:** bỏ qua thứ tự hoặc trạng thái cần để lỗi xuất hiện.
- **Tự động hóa quá sớm:** test chưa tái hiện ổn định hoặc chưa có oracle.
- **Dùng retry che lỗi:** pipeline xanh nhưng lỗi vẫn tồn tại.
- **Để quarantine vô thời hạn:** giảm khả năng bảo vệ mà không có kế hoạch khôi phục.
- **Không liên kết finding và requirement:** khó biết vì sao test tồn tại hoặc cần cập nhật khi quy tắc đổi.
- **Đánh giá suite bằng số lượng:** nhiều test không đồng nghĩa với bao phủ rủi ro tốt.

## 18. Checklist chuyển phát hiện thành test hồi quy

| Nhóm | Câu hỏi rà soát |
|---|---|
| Bằng chứng | Phát hiện có bước, dữ liệu, môi trường và actual result rõ chưa? |
| Triage | Đã xác nhận defect hay còn là giả thuyết/đặc tả chưa rõ? |
| Nguồn chuẩn | Expected result có căn cứ từ requirement hoặc contract không? |
| Tái hiện | Có thể lặp lại với dữ liệu và thứ tự xác định không? |
| Thu nhỏ | Đã loại bước không liên quan mà vẫn giữ điều kiện kích hoạt chưa? |
| Root cause | Đã hiểu khu vực hoặc cơ chế gây lỗi ở mức cần thiết chưa? |
| Rủi ro | Impact, likelihood, exposure và khả năng phát hiện đã được cân nhắc chưa? |
| Quy tắc | Hành vi cần bảo vệ được diễn đạt độc lập với chi tiết triển khai chưa? |
| Cấp độ | Unit, component, API, integration, E2E hay concurrency phù hợp nhất? |
| Oracle | Có kiểm tra kết quả, trạng thái và tác động phụ cần thiết không? |
| Tự động hóa | Test có ổn định, có thể chạy lặp và có lợi ích bảo trì rõ không? |
| Suite | Test được đưa vào đúng nhóm và lịch chạy chưa? |
| Độc lập | Fixture, dữ liệu, clock và cleanup có được kiểm soát không? |
| Flakiness | Không dùng sleep hoặc retry để che lỗi; có cách điều tra test không ổn định không? |
| Truy vết | Finding, requirement, risk, test ID và test run có liên kết không? |
| Bảo trì | Có kiểm tra test trùng, test lỗi thời và rủi ro còn mở không? |

## 19. Quy trình thực hành

Khi chuyển một phát hiện có giá trị thành test hồi quy, hãy làm theo trình tự:

1. Ghi lại nguồn phát hiện, môi trường, actor, dữ liệu, bước và bằng chứng.
2. Phân biệt quan sát, triệu chứng, giả thuyết và nguyên nhân đã xác nhận.
3. Triage để xác định defect, đặc tả chưa rõ, hành vi đúng, phát hiện trùng hoặc vấn đề môi trường.
4. Xác nhận expected behavior từ requirement, business rule hoặc contract có thẩm quyền.
5. Đánh giá impact, likelihood, exposure và khả năng tái diễn để xác định ưu tiên.
6. Thu nhỏ tình huống thành kịch bản tái hiện tối thiểu nhưng vẫn giữ điều kiện kích hoạt.
7. Diễn đạt quy tắc cần bảo vệ bằng hành vi có thể quan sát.
8. Chọn cấp độ test có thể bắt nguyên nhân; bổ sung cấp khác khi có rủi ro ở ranh giới.
9. Viết oracle cho kết quả, trạng thái và tác động phụ.
10. Quyết định tự động hóa dựa trên độ ổn định, tần suất, rủi ro và chi phí bảo trì.
11. Đưa test vào suite và lịch chạy phù hợp.
12. Bảo đảm fixture, dữ liệu, đồng bộ, cleanup và cách xử lý flaky test rõ ràng.
13. Liên kết finding, requirement, risk, test case và test run.
14. Rà soát lại khi lỗi tái xuất hiện, yêu cầu đổi hoặc test không còn giá trị.

Một phát hiện chỉ trở thành test hồi quy hữu ích khi nhóm hiểu được điều gì đã xảy ra, hành vi đúng dựa trên nguồn nào và điều kiện nào cần được bảo vệ. Kịch bản tái hiện tối thiểu, cấp độ kiểm thử phù hợp, oracle rõ ràng và truy vết đầy đủ giúp test phát hiện lỗi tái xuất hiện mà không tạo gánh nặng bảo trì không cần thiết. Bộ regression nên phát triển theo rủi ro và bằng chứng thực tế, không chỉ theo số lượng phát hiện hoặc số test được thêm vào.
