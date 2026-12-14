# Kiểm thử chức năng: hành vi và quy tắc nghiệp vụ

## Mục tiêu học tập

Một chức năng chỉ có giá trị khi nó giúp người dùng hoặc hệ thống hoàn thành một mục tiêu theo những quy tắc đã thống nhất. Nút “Đặt hàng” có thể phản hồi khi được nhấn, API có thể trả về HTTP 200 và cơ sở dữ liệu có thể tạo một bản ghi, nhưng những tín hiệu đó chưa đủ để kết luận chức năng đặt hàng đúng. Đơn hàng có thể chứa sai giá, áp dụng nhầm khuyến mãi, cho phép người không có quyền xác nhận hoặc ghi nhận thanh toán không nhất quán.

Kiểm thử chức năng tập trung vào điều hệ thống phải làm: hành vi, đầu vào, đầu ra, quy tắc nghiệp vụ, quyền, trạng thái và tương tác cần thiết để đáp ứng yêu cầu.

Sau bài học, người học có thể:

- Giải thích kiểm thử chức năng và phân biệt nó với kiểm thử phi chức năng.
- Xác định căn cứ, điều kiện, hành vi và kết quả mong đợi của một chức năng.
- Phân tích quy tắc nghiệp vụ thành các trường hợp có thể kiểm tra.
- Thiết kế ca kiểm thử tích cực, tiêu cực, giá trị biên và các tổ hợp điều kiện quan trọng.
- Kiểm tra hành vi qua giao diện, API, thành phần hoặc luồng tích hợp tùy mục tiêu.
- Chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động.
- Ghi nhận failure bằng bằng chứng và đánh giá mức bao phủ theo yêu cầu, quy tắc và rủi ro.

## 1. Kiểm thử chức năng là gì?

**Kiểm thử chức năng (functional testing)** đánh giá phần mềm có thực hiện đúng các chức năng và quy tắc được xác định hay không. Nó tập trung vào hành vi mà người dùng, hệ thống khác hoặc bên liên quan có thể quan sát từ một giao diện hoặc trong một luồng nghiệp vụ.

Một chức năng thường được mô tả qua:

- **Tác nhân:** người dùng, vai trò hoặc hệ thống khởi tạo hành động.
- **Điều kiện ban đầu:** trạng thái cần có trước khi thực hiện.
- **Đầu vào:** dữ liệu, lựa chọn hoặc sự kiện được gửi vào.
- **Quy tắc xử lý:** điều kiện, phép tính, ràng buộc và quyết định nghiệp vụ.
- **Đầu ra:** phản hồi, dữ liệu hoặc kết quả được cung cấp.
- **Tác động:** trạng thái được lưu, tài nguyên được thay đổi hoặc sự kiện được phát ra.
- **Kết quả mong đợi:** điều được quy định trong yêu cầu hoặc tiêu chí chấp nhận.

Ví dụ, chức năng áp dụng mã giảm giá cần xác minh mã có tồn tại, còn hiệu lực, áp dụng cho sản phẩm trong giỏ, đủ điều kiện giá trị đơn và chưa vượt giới hạn sử dụng. Nếu tất cả điều kiện hợp lệ, hệ thống phải tính đúng số tiền giảm và tổng tiền mới. Nếu không hợp lệ, hệ thống phải từ chối mã theo quy tắc và giữ tổng tiền chính xác.

Kiểm thử chức năng không chỉ là kiểm tra giao diện có hiển thị đúng hay không. Một hành vi có thể được kiểm tra ở nhiều điểm:

- Qua giao diện người dùng để xác minh luồng và phản hồi.
- Qua API để xác minh hợp đồng và quy tắc xử lý.
- Qua thành phần hoặc hàm để xác minh logic.
- Qua tích hợp để xác minh các dịch vụ phối hợp và dữ liệu nhất quán.
- Qua trạng thái lưu trữ hoặc sự kiện để xác minh tác động nghiệp vụ.

Chọn điểm kiểm tra theo mục tiêu và rủi ro. Nếu yêu cầu nói đơn hàng phải được lưu với đúng tổng tiền, chỉ thấy thông báo “Đặt hàng thành công” là chưa đủ bằng chứng.

## 2. Kiểm thử chức năng và kiểm thử phi chức năng

Hai nhóm kiểm thử trả lời những câu hỏi khác nhau, dù có thể cùng được thực hiện trong một kịch bản.

| Khía cạnh | Kiểm thử chức năng | Kiểm thử phi chức năng |
| --- | --- | --- |
| Trọng tâm | Hệ thống làm gì và có tuân thủ quy tắc không | Hệ thống thực hiện tốt đến mức nào hoặc có đáp ứng thuộc tính chất lượng không |
| Câu hỏi | Có tính đúng tổng tiền? Có từ chối người không có quyền? | Có phản hồi trong ngưỡng thời gian? Có chịu được tải? |
| Tiêu chí | Quy tắc nghiệp vụ, yêu cầu, hợp đồng, quyền, trạng thái | Hiệu năng, độ tin cậy, khả năng sử dụng, tương thích, bảo mật và các thuộc tính chất lượng |
| Ví dụ | Mã giảm giá hợp lệ được áp dụng đúng | Màn hình áp dụng mã phản hồi trong thời gian chấp nhận được |
| Bằng chứng | Đầu ra, trạng thái, quyết định và tác động nghiệp vụ | Số đo, kết quả đánh giá theo ngưỡng chất lượng và điều kiện đo |

Ví dụ với đăng nhập:

- **Chức năng:** thông tin xác thực đúng tạo phiên; mật khẩu sai bị từ chối; tài khoản bị khóa không được đăng nhập.
- **Phi chức năng:** quá trình đăng nhập đáp ứng ngưỡng độ trễ; hệ thống chịu được lưu lượng dự kiến; giao diện hoạt động trên các trình duyệt được hỗ trợ.

Một số chủ đề như bảo mật có cả khía cạnh chức năng và phi chức năng. Kiểm tra rằng vai trò nhân viên không được truy cập API quản trị là kiểm tra một quy tắc phân quyền chức năng. Đánh giá khả năng chống tấn công, cấu hình mã hóa hoặc mức độ chịu tải có thể thuộc các loại kiểm thử bảo mật khác. Cần xác định đúng mục tiêu và tiêu chí thay vì phân loại chỉ theo tên công cụ.

## 3. Căn cứ để kiểm thử chức năng

Trước khi viết test case, cần biết hành vi đúng được xác định từ đâu. **Căn cứ kiểm thử (test basis)** là thông tin dùng để suy ra điều kiện và kết quả mong đợi.

Nguồn căn cứ thường gặp:

- Yêu cầu chức năng và đặc tả hệ thống.
- User story và tiêu chí chấp nhận.
- Quy tắc nghiệp vụ, chính sách và quy định.
- Hợp đồng API hoặc giao diện tích hợp.
- Mô hình trạng thái, sơ đồ quy trình và thiết kế.
- Tài liệu hướng dẫn hoặc quy trình vận hành đã được phê duyệt.
- Quyết định sản phẩm được ghi nhận và xác nhận.

### 3.1. Đánh giá chất lượng yêu cầu

Một yêu cầu chức năng tốt cần đủ rõ để hai người có thể hiểu cùng một hành vi và xác định được cách kiểm tra. Hãy xem xét:

1. **Đầy đủ:** đã nêu điều kiện chính, nhánh thay thế và trường hợp từ chối quan trọng chưa?
2. **Nhất quán:** có mâu thuẫn với quy tắc hoặc yêu cầu khác không?
3. **Không mơ hồ:** các từ như “nhanh”, “hợp lệ”, “đủ điều kiện” đã có định nghĩa chưa?
4. **Kiểm chứng được:** có thể quan sát đầu ra hoặc trạng thái để đánh giá không?
5. **Có thể truy vết:** có mã hoặc nguồn để liên kết với test case và lỗi không?

Ví dụ, câu “đơn hàng đủ lớn được miễn phí giao hàng” chưa xác định ngưỡng. Nhóm cần hỏi giá trị tối thiểu, đơn vị tiền tệ, cách tính giá trị đơn, điều kiện khu vực và cách xử lý khi giá trị đúng bằng ngưỡng. Không nên tự đoán expected result rồi coi đó là yêu cầu.

### 3.2. Chuyển yêu cầu thành điều kiện kiểm thử

**Điều kiện kiểm thử (test condition)** là một khía cạnh có thể xác minh của yêu cầu hoặc rủi ro. Một yêu cầu có thể tạo ra nhiều điều kiện.

Yêu cầu: “Người dùng có thể hủy đơn trước khi đơn được bàn giao cho đơn vị vận chuyển.”

Các điều kiện có thể gồm:

- Người dùng có quyền hủy đơn của mình.
- Đơn ở trạng thái cho phép hủy.
- Đơn đã bàn giao vận chuyển không thể hủy theo luồng thông thường.
- Khi hủy thành công, trạng thái đơn được cập nhật.
- Tồn kho được giải phóng hoặc cập nhật theo chính sách.
- Nếu đã thanh toán, quy trình hoàn tiền được kích hoạt theo quy tắc.
- Yêu cầu hủy lặp không tạo nhiều lần hoàn tiền.

Việc phân rã như vậy giúp tránh chỉ kiểm tra một nút hoặc một thông báo mà bỏ qua các quy tắc phía sau.

## 4. Phạm vi và mức kiểm thử chức năng

Kiểm thử chức năng có thể thực hiện ở nhiều cấp độ. Mục tiêu chức năng vẫn là hành vi và quy tắc, nhưng đối tượng và ranh giới kiểm tra khác nhau.

| Cấp độ | Đối tượng thường gặp | Ví dụ kiểm thử chức năng |
| --- | --- | --- |
| Thành phần (component) | Hàm, lớp, module hoặc service | Hàm tính giảm giá trả đúng số tiền |
| Tích hợp thành phần | Hai hoặc nhiều thành phần giao tiếp | Order Service nhận kết quả giữ hàng và cập nhật trạng thái đúng |
| Hệ thống (system) | Ứng dụng hoặc hệ thống được xem như một sản phẩm | Người dùng hoàn tất luồng đặt hàng từ giao diện |
| Tích hợp hệ thống | Sản phẩm trao đổi với hệ thống bên ngoài | Đơn hàng gửi yêu cầu thanh toán và xử lý phản hồi đúng |
| Chấp nhận (acceptance) | Sản phẩm theo góc nhìn nghiệp vụ/người dùng | Quy trình mua hàng đáp ứng tiêu chí nghiệm thu |

Một yêu cầu có thể được xác minh ở nhiều cấp. Unit test xác minh logic tính giảm giá; integration test xác minh dịch vụ giá và đơn hàng trao đổi đúng; system test xác minh khách hàng nhìn thấy tổng tiền đúng trong luồng đặt hàng. Không nên suy luận rằng một cấp đã pass thì các cấp còn lại cũng pass.

## 5. Ví dụ xuyên suốt: quy trình đặt hàng

Giả sử cửa hàng có các quy tắc nghiệp vụ sau. Đây là dữ liệu minh họa; dự án thực tế cần lấy chính sách đã được Product xác nhận.

1. Chỉ khách hàng đã đăng nhập mới được đặt hàng.
2. Giỏ hàng phải có ít nhất một sản phẩm còn hàng.
3. Mỗi sản phẩm có giá và số lượng hợp lệ; tổng tiền hàng bằng tổng giá từng dòng.
4. Mã giảm giá chỉ áp dụng khi tồn tại, còn hạn, đúng nhóm sản phẩm và đáp ứng giá trị đơn tối thiểu.
5. Đơn có giá trị hàng hóa từ 500.000 VND trở lên được miễn phí giao hàng trong vùng tiêu chuẩn; dưới ngưỡng phí giao hàng là 30.000 VND.
6. Người dùng phải xem tổng tiền cuối cùng trước khi xác nhận.
7. Đơn chỉ được đánh dấu đã thanh toán khi nhận được kết quả thanh toán được xác minh.
8. Gửi lại cùng một yêu cầu xác nhận không được tạo đơn hoặc giao dịch trùng.

### 5.1. Luồng thông thường

| Bước | Tác nhân / hệ thống | Hành động và kết quả cần quan sát |
| --- | --- | --- |
| 1 | Khách hàng | Đăng nhập bằng tài khoản hợp lệ |
| 2 | Khách hàng | Mở giỏ hàng có sản phẩm còn hàng |
| 3 | Hệ thống | Tính tổng tiền hàng từ giá và số lượng |
| 4 | Khách hàng | Chọn địa chỉ giao hàng hợp lệ |
| 5 | Hệ thống | Tính phí giao hàng theo ngưỡng và vùng |
| 6 | Khách hàng | Xem tổng tiền cuối cùng và xác nhận |
| 7 | Hệ thống | Kiểm tra lại giá, tồn kho và điều kiện đơn |
| 8 | Hệ thống | Tạo đơn và thực hiện quy trình thanh toán |
| 9 | Hệ thống | Cập nhật trạng thái theo kết quả đã xác minh |
| 10 | Hệ thống | Hiển thị mã đơn và thông tin xác nhận |

### 5.2. Luồng thay thế và tình huống không hợp lệ

| Nhánh | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Chọn địa chỉ đã lưu | Địa chỉ tồn tại và còn trong vùng phục vụ | Địa chỉ được sử dụng và phí được tính theo đúng vùng |
| Dùng mã giảm giá hợp lệ | Mã còn hạn và đơn đáp ứng điều kiện | Mức giảm và tổng tiền được tính đúng |
| Nhận tại cửa hàng | Điểm nhận khả dụng | Lưu đúng điểm nhận và áp dụng chính sách phí tương ứng |
| Giỏ hàng rỗng | Không có sản phẩm | Không tạo đơn; hướng dẫn người dùng thêm sản phẩm |
| Sản phẩm hết hàng | Tồn kho không đủ tại thời điểm xác nhận | Không xác nhận số lượng vượt khả năng cung cấp |
| Mã giảm giá hết hạn | Mã không còn hiệu lực | Từ chối mã; tổng tiền không bị giảm sai |
| Thanh toán bị từ chối | Nhà cung cấp trả kết quả từ chối | Đơn không được đánh dấu đã thanh toán |
| Thanh toán timeout | Chưa biết nhà cung cấp đã xử lý hay chưa | Tra cứu trạng thái; không thu tiền trùng khi thử lại |

Những nhánh này là căn cứ để xây dựng ca kiểm thử chức năng. Với tình huống timeout, kết quả mong đợi phải làm rõ trạng thái trung gian, cách đối soát và hành vi retry. Không thể coi timeout luôn đồng nghĩa với thanh toán thất bại.

## 6. Kỹ thuật thiết kế kiểm thử chức năng

Kỹ thuật thiết kế giúp chọn đầu vào và đường đi có khả năng phát hiện sai lệch. Không cần thử mọi giá trị có thể; cần chọn trường hợp đại diện và có rủi ro.

### 6.1. Kiểm thử tích cực và tiêu cực

**Kiểm thử tích cực (positive testing)** kiểm tra hệ thống với dữ liệu và điều kiện hợp lệ để xác minh chức năng hoạt động đúng.

Ví dụ:

- Tài khoản hợp lệ đăng nhập thành công.
- Mã giảm giá còn hạn và đúng điều kiện được áp dụng.
- Đơn có đủ tồn kho được tạo thành công.

**Kiểm thử tiêu cực (negative testing)** kiểm tra cách hệ thống xử lý dữ liệu, trạng thái hoặc hành động không được phép.

Ví dụ:

- Mật khẩu sai bị từ chối.
- Người dùng không có quyền không thể xem đơn của người khác.
- Mã giảm giá hết hạn không làm giảm tổng tiền.
- Số lượng đặt lớn hơn tồn kho không được xác nhận.

Kiểm thử tiêu cực không chỉ kiểm tra có thông báo lỗi. Cần xác minh hệ thống từ chối đúng, không tạo tác động phụ sai và giữ trạng thái nhất quán.

### 6.2. Phân vùng tương đương (equivalence partitioning)

Chia đầu vào thành các nhóm mà hệ thống dự kiến xử lý theo cùng một quy tắc, sau đó chọn đại diện từ mỗi nhóm.

Ví dụ trường số lượng sản phẩm:

| Phân vùng | Giá trị ví dụ | Kỳ vọng |
| --- | --- | --- |
| Không hợp lệ: nhỏ hơn 1 | 0, -2 | Bị từ chối |
| Hợp lệ: trong giới hạn | 1, 3, 5 | Được chấp nhận nếu còn hàng |
| Không hợp lệ: vượt giới hạn đặt | 101 khi giới hạn là 100 | Bị từ chối hoặc yêu cầu điều chỉnh |
| Không đúng kiểu dữ liệu | Chuỗi chữ hoặc giá trị không thể chuyển đổi | Bị từ chối theo hợp đồng |

Một giá trị đại diện không chứng minh toàn bộ phân vùng hoàn toàn đúng, nhưng giúp giảm số ca trong khi vẫn kiểm tra các nhóm xử lý khác nhau.

### 6.3. Phân tích giá trị biên (boundary value analysis)

Lỗi thường xuất hiện tại điểm chuyển giữa hai quy tắc. Với ngưỡng miễn phí giao hàng 500.000 VND:

| Giá trị | Vị trí | Phí mong đợi |
| ---: | --- | ---: |
| 499.999 | Ngay dưới ngưỡng | 30.000 |
| 500.000 | Đúng ngưỡng | 0 |
| 500.001 | Ngay trên ngưỡng | 0 |

Hãy xác định đơn vị nhỏ nhất có ý nghĩa, cách làm tròn và thời điểm tính tổng tiền. Nếu hệ thống dùng số thập phân, cần kiểm tra độ chính xác và cách biểu diễn tiền tệ để tránh sai lệch do làm tròn.

### 6.4. Bảng quyết định (decision table)

Khi kết quả phụ thuộc vào nhiều điều kiện, bảng quyết định giúp nhìn thấy các tổ hợp và hành động tương ứng.

Ví dụ quy tắc áp dụng mã giảm giá:

| Điều kiện / quy tắc | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Mã tồn tại | Có | Có | Không | Có |
| Mã còn hạn | Có | Không | — | Có |
| Đơn đạt giá trị tối thiểu | Có | — | — | Không |
| Mã áp dụng cho sản phẩm | Có | — | — | Có |
| Áp dụng giảm giá | Có | Không | Không | Không |
| Tổng tiền được giảm | Có | Không | Không | Không |
| Lý do từ chối | — | Hết hạn | Không tồn tại | Chưa đủ điều kiện |

Ký hiệu “—” nghĩa là điều kiện không cần xét để đưa ra quyết định trong cột đó. Trong dự án thật, bảng có thể cần thêm giới hạn lượt dùng, khách hàng đủ điều kiện, khả năng cộng dồn và nhóm sản phẩm bị loại trừ.

### 6.5. Kiểm thử chuyển trạng thái (state transition testing)

Nhiều chức năng phụ thuộc trạng thái hiện tại. Cùng một hành động có thể hợp lệ ở trạng thái này nhưng bị từ chối ở trạng thái khác.

Ví dụ đơn hàng:

| Trạng thái hiện tại | Sự kiện | Trạng thái mong đợi |
| --- | --- | --- |
| Mới tạo | Thanh toán được xác minh thành công | Đã thanh toán hoặc đã xác nhận theo thiết kế |
| Chờ thanh toán | Thanh toán bị từ chối | Giữ trạng thái chờ hoặc chuyển thất bại theo chính sách |
| Chờ thanh toán | Hết thời gian chờ, kết quả chưa rõ | Chờ đối soát hoặc trạng thái chưa xác định |
| Đã bàn giao vận chuyển | Người dùng yêu cầu hủy | Bị từ chối theo quy tắc hoặc chuyển quy trình trả hàng |
| Đã hủy | Gửi lại yêu cầu hủy | Không tạo thêm tác động hoặc hoàn tiền trùng |

Nên kiểm tra cả chuyển trạng thái hợp lệ và hành động bị cấm. Hãy xác minh trạng thái cuối, lịch sử sự kiện và tác động liên quan, không chỉ kiểm tra nhãn trên giao diện.

### 6.6. Kiểm thử theo use case và luồng nghiệp vụ

Một use case mô tả mục tiêu của tác nhân và tương tác với hệ thống. Có thể tạo ca cho:

- Luồng thành công chính.
- Luồng thay thế được nghiệp vụ cho phép.
- Luồng từ chối hoặc ngoại lệ.
- Hủy hoặc quay lại giữa chừng.
- Thao tác lặp, đồng thời hoặc retry.

Kiểm thử theo luồng giúp phát hiện vấn đề xảy ra khi các chức năng riêng lẻ phối hợp. Ví dụ, hàm tính giảm giá có thể đúng nhưng màn hình xác nhận vẫn dùng tổng tiền cũ sau khi áp dụng mã.

### 6.7. Kết hợp kỹ thuật

Không có kỹ thuật duy nhất phù hợp cho mọi yêu cầu. Với quy tắc giảm giá, có thể dùng bảng quyết định cho điều kiện, phân vùng tương đương cho loại mã và giá trị biên cho ngưỡng đơn hàng. Với đơn hàng, dùng chuyển trạng thái để kiểm tra thanh toán, hủy và retry. Hãy chọn kỹ thuật dựa trên cấu trúc quy tắc và hậu quả khi sai.

## 7. Test oracle và kết quả mong đợi

**Test oracle** là căn cứ để xác định kết quả thực tế có đúng hoặc được chấp nhận hay không. Nếu không có oracle đáng tin cậy, test có thể chạy nhưng kết luận không có ý nghĩa.

Nguồn oracle có thể là:

- Yêu cầu hoặc tiêu chí chấp nhận đã được xác nhận.
- Công thức hoặc quy tắc nghiệp vụ độc lập.
- Hợp đồng API và schema.
- Bảng trạng thái hoặc chính sách quyền.
- Một hệ thống tham chiếu đã được xác nhận đúng.
- Invariant, tức thuộc tính luôn phải được giữ.

Ví dụ invariant của đặt hàng:

- Tổng tiền đơn bằng tổng các thành phần tiền theo quy tắc đã định.
- Số lượng tồn kho không âm.
- Một mã yêu cầu idempotency chỉ tạo tối đa một giao dịch logic.
- Đơn bị từ chối thanh toán không được ghi nhận là đã thanh toán.
- Người dùng chỉ đọc được dữ liệu thuộc phạm vi quyền của mình.

Tránh dùng kết quả của chính chương trình làm expected result. Ví dụ, gọi hàm tính tổng rồi lưu kết quả làm chuẩn cho lần chạy sau mà không kiểm tra với công thức độc lập có thể khiến một lỗi bị lưu thành chuẩn.

Nếu yêu cầu chưa đủ rõ, ghi câu hỏi hoặc giả định và xin xác nhận từ người có thẩm quyền. Không tự tạo quy tắc rồi đánh dấu test FAIL khi sản phẩm không tuân theo giả định cá nhân.

## 8. Thiết kế một test case chức năng

Một test case tốt có thể được người khác thực hiện và đánh giá. Mẫu cơ bản:

    Test ID:
    Tên ca:
    Yêu cầu / quy tắc liên quan:
    Mục tiêu và rủi ro:
    Điều kiện tiên quyết:
    Môi trường / phiên bản:
    Dữ liệu kiểm thử:
    Các bước thực hiện:
    Kết quả mong đợi:
    Hậu điều kiện / tác động dữ liệu:
    Bằng chứng cần thu thập:
    Mức ưu tiên:

### 8.1. Ví dụ test case: mã giảm giá hợp lệ

    Test ID: ORDER-DISCOUNT-01
    Tên: Áp dụng mã giảm giá hợp lệ cho đơn đủ điều kiện
    Yêu cầu: Mã SALE10 giảm 10% trên nhóm sản phẩm đủ điều kiện
    Điều kiện:
    - Khách hàng đã đăng nhập
    - Mã còn hạn và chưa vượt giới hạn sử dụng
    - Giỏ hàng có sản phẩm thuộc nhóm được áp dụng
    Dữ liệu:
    - Giá trị sản phẩm đủ điều kiện: 600.000 VND
    - Mã: SALE10
    Các bước:
    1. Mở giỏ hàng.
    2. Nhập mã SALE10.
    3. Chọn áp dụng.
    4. Quan sát chi tiết giảm giá và tổng tiền.
    Mong đợi:
    - Mã được chấp nhận.
    - Mức giảm là 60.000 VND nếu quy tắc áp dụng 10% trên toàn bộ giá trị đủ điều kiện.
    - Tổng tiền được cập nhật đúng.
    - Mã không bị áp dụng lặp khi tải lại trang.
    Bằng chứng:
    - Ảnh kết quả đã che dữ liệu cá nhân.
    - Giá trị tính toán và mã giỏ hàng thử nghiệm.

Giá trị giảm 60.000 VND trong ví dụ chỉ đúng theo giả định toàn bộ 600.000 VND đủ điều kiện và không có giới hạn giảm tối đa. Nếu chính sách có trần giảm, loại trừ sản phẩm hoặc thứ tự áp dụng thuế/phí, expected result phải phản ánh chính sách đó.

### 8.2. Ví dụ test case tiêu cực: mã hết hạn

    Test ID: ORDER-DISCOUNT-02
    Tên: Từ chối mã giảm giá hết hạn
    Điều kiện:
    - Giỏ hàng hợp lệ và có sản phẩm đủ điều kiện
    - Mã EXPIRED đã hết hạn theo thời gian hệ thống
    Các bước:
    1. Mở giỏ hàng.
    2. Nhập mã EXPIRED.
    3. Chọn áp dụng.
    Mong đợi:
    - Hệ thống từ chối mã.
    - Hiển thị lý do phù hợp.
    - Tổng tiền không bị giảm.
    - Giỏ hàng vẫn có thể tiếp tục đặt hàng nếu người dùng bỏ mã.

### 8.3. Test case cần tách theo mục tiêu

Không nên gom quá nhiều quy tắc vào một ca duy nhất nếu kết quả thất bại sẽ khó xác định nguyên nhân. Ví dụ một ca vừa kiểm tra mã giảm giá, phí giao hàng, tồn kho, thanh toán và gửi email có thể cho thấy luồng thất bại nhưng khó biết bước nào gây ra. Có thể dùng một ca đầu-cuối cho mục tiêu tích hợp, đồng thời có các ca tập trung cho từng quy tắc quan trọng.

## 9. Chuẩn bị dữ liệu và môi trường

Kiểm thử chức năng phụ thuộc mạnh vào trạng thái dữ liệu. Một ca có thể cho kết quả khác nếu tài khoản đã dùng hết lượt khuyến mãi, sản phẩm hết hàng hoặc đơn hàng đã được xử lý trước đó.

### 9.1. Dữ liệu cần kiểm soát

Trước khi chạy, xác định:

- Tài khoản và vai trò.
- Trạng thái ban đầu của giỏ hàng, đơn hàng hoặc giao dịch.
- Dữ liệu hợp lệ, không hợp lệ và giá trị biên.
- Quyền và phạm vi dữ liệu được phép truy cập.
- Thời hạn, múi giờ và đồng hồ hệ thống nếu có quy tắc thời gian.
- Giới hạn sử dụng, quota hoặc số lần thực hiện.
- Các bản ghi hoặc tài nguyên cần dọn dẹp sau test.

Ưu tiên dữ liệu riêng cho từng ca hoặc cơ chế tạo dữ liệu có thể lặp lại. Tránh để một ca phụ thuộc vào kết quả ngẫu nhiên của ca chạy trước.

### 9.2. Môi trường

Ghi nhận phiên bản ứng dụng, endpoint, cấu hình, cờ tính năng, trạng thái dịch vụ phụ thuộc, trình duyệt/thiết bị và dữ liệu môi trường. Với thanh toán hoặc gửi thông báo, dùng sandbox hoặc dịch vụ test có khả năng mô phỏng kết quả.

Không thực hiện giao dịch tiền thật, gửi thông báo thật hàng loạt hoặc thay đổi dữ liệu production để thử một ca chức năng thông thường. Nếu cần xác minh trong production, phải theo quy trình được phép, giới hạn tác động và có kế hoạch khôi phục.

### 9.3. Làm sạch và tái lập

Sau khi test, dọn dữ liệu thử hoặc khôi phục trạng thái theo quy định. Lưu cách tạo dữ liệu, seed hoặc fixture để người khác có thể tái lập. Nếu test phụ thuộc vào thời gian, dùng đồng hồ giả lập hoặc dữ liệu thời gian được kiểm soát khi kiến trúc hỗ trợ.

## 10. Kiểm thử chức năng thủ công và tự động

Cả hai cách đều có thể tạo bằng chứng chức năng nếu mục tiêu, oracle và kết quả được xác định rõ.

| Tiêu chí | Thủ công | Tự động |
| --- | --- | --- |
| Cách thực hiện | Người kiểm thử thao tác và quan sát | Script hoặc framework thực thi và đối chiếu |
| Phù hợp | Khám phá, đánh giá trải nghiệm, luồng mới, quan sát linh hoạt | Hồi quy lặp lại, dữ liệu nhiều, kiểm tra ổn định trong pipeline |
| Điểm mạnh | Linh hoạt, dễ nhận ra vấn đề bất ngờ trong trải nghiệm | Tốc độ lặp, tính nhất quán và phản hồi nhanh |
| Giới hạn | Tốn thời gian, dễ bỏ sót nếu checklist không rõ | Có chi phí xây dựng/bảo trì; có thể tự động hóa sai oracle |
| Bằng chứng | Ghi chú, ảnh, video, trạng thái và kết quả quan sát | Log, assertion, báo cáo, trace và artifact của lần chạy |

Nên cân nhắc tự động hóa khi:

- Ca được chạy thường xuyên và có expected result ổn định.
- Dữ liệu và môi trường có thể chuẩn bị lặp lại.
- Kết quả có thể xác minh bằng assertion đáng tin cậy.
- Chi phí bảo trì script hợp lý so với lợi ích.
- Ca quan trọng cần phản hồi sớm trong CI.

Kiểm thử thủ công hữu ích khi:

- Chức năng mới hoặc yêu cầu còn đang thay đổi.
- Cần quan sát trải nghiệm, nội dung hoặc khả năng khám phá.
- Cần điều tra failure khó tái hiện.
- Tần suất chạy thấp hoặc chi phí tự động hóa lớn hơn lợi ích.

Không cần tự động hóa mọi ca. Một bộ test nhỏ, ổn định, tập trung vào quy tắc cốt lõi thường hữu ích hơn một bộ lớn nhưng flaky và khó bảo trì.

## 11. Thực thi, ghi nhận kết quả và báo cáo lỗi

Khi chạy test, ghi kết quả thực tế và so sánh với expected result. Có thể sử dụng các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| PASS | Hành vi quan sát phù hợp với tiêu chí trong điều kiện đã chạy |
| FAIL | Có sai lệch rõ ràng so với tiêu chí |
| BLOCKED | Chưa thể đánh giá do môi trường, dữ liệu hoặc phụ thuộc |
| NOT RUN | Chưa thực hiện |

Một test FAIL cần báo cáo đủ thông tin:

- Test ID và yêu cầu liên quan.
- Phiên bản, môi trường, cấu hình và dữ liệu.
- Điều kiện ban đầu và các bước tái hiện.
- Kết quả mong đợi và kết quả thực tế.
- Tần suất và phạm vi ảnh hưởng nếu biết.
- Log, response, ảnh hoặc trạng thái dữ liệu phù hợp.
- Tác động nghiệp vụ và mức độ rủi ro.

### 11.1. Ví dụ báo cáo lỗi

    Tiêu đề: Đơn đúng ngưỡng 500.000 VND vẫn bị tính phí giao hàng
    Test ID: ORDER-SHIPPING-BOUNDARY-02
    Môi trường: staging, build 2.4.0
    Điều kiện: đơn hợp lệ, vùng giao tiêu chuẩn, không có mã giảm giá
    Đầu vào: giá trị hàng hóa 500.000 VND
    Mong đợi: phí giao hàng 0 VND
    Thực tế: phí giao hàng 30.000 VND
    Tái hiện:
    1. Tạo giỏ hàng có giá trị đúng 500.000 VND.
    2. Chọn địa chỉ trong vùng giao tiêu chuẩn.
    3. Xem tổng tiền.
    Bằng chứng: mã giỏ hàng test và response tính phí đã loại bỏ dữ liệu nhạy cảm.
    Tác động: khách hàng bị tính sai phí tại ngưỡng miễn phí.

Báo cáo mô tả hiện tượng và điều kiện. Không cần đoán nguyên nhân là toán tử so sánh sai trước khi điều tra mã nguồn. Nếu review sau đó xác nhận nguyên nhân, có thể liên kết finding hoặc commit vào ticket.

## 12. Đánh giá mức bao phủ kiểm thử chức năng

Không thể chỉ đếm số test case để kết luận chức năng đã được bao phủ tốt. Cần xem các yêu cầu, quy tắc, nhánh và rủi ro nào đã có bằng chứng.

### 12.1. Bao phủ yêu cầu

Liên kết từng yêu cầu hoặc tiêu chí chấp nhận với điều kiện và ca kiểm thử. Một yêu cầu không có ca tương ứng là vùng chưa có bằng chứng rõ ràng. Một ca không liên kết yêu cầu vẫn có thể hữu ích cho khám phá, nhưng cần ghi mục tiêu hoặc rủi ro mà nó kiểm tra.

### 12.2. Bao phủ quy tắc nghiệp vụ

Với mỗi quy tắc, xem đã kiểm tra:

- Điều kiện để quy tắc được áp dụng.
- Điều kiện không được áp dụng.
- Giá trị biên và trường hợp ngoại lệ.
- Kết quả tính toán hoặc quyết định.
- Trạng thái và tác động sau khi thực hiện.

### 12.3. Bao phủ nhánh và trạng thái

Đếm hoặc đánh dấu các nhánh quan trọng đã được thực thi: thành công, từ chối, thay thế, timeout, retry và chuyển trạng thái. Với quy trình nhiều trạng thái, kiểm tra cả chuyển đổi hợp lệ và hành động không được phép.

### 12.4. Bao phủ theo rủi ro

Ưu tiên các chức năng có tác động lớn nếu sai: thanh toán, phân quyền, dữ liệu cá nhân, tính tiền, giao dịch, hủy đơn và xử lý trùng. Một chức năng ít dùng nhưng có thể gây mất dữ liệu vẫn có thể có rủi ro cao.

### 12.5. Ma trận truy vết ví dụ

| Yêu cầu / quy tắc | Ca kiểm thử | Kết quả | Rủi ro còn lại |
| --- | --- | --- | --- |
| Chỉ người đăng nhập đặt hàng | ORDER-AUTH-01 | PASS | Chưa kiểm tra hết hạn phiên |
| Giỏ hàng không được rỗng | ORDER-CART-02 | PASS | Chưa kiểm tra đồng thời cập nhật giỏ |
| Mã giảm giá đúng điều kiện | ORDER-DISCOUNT-01, 02 | PASS / PASS | Cần kiểm tra giới hạn lượt dùng |
| Phí giao hàng tại ngưỡng | ORDER-SHIPPING-01 đến 03 | PASS / PASS / PASS | Chưa bao phủ vùng giao khác |
| Không tạo thanh toán trùng | ORDER-PAYMENT-RETRY-01 | BLOCKED | Sandbox chưa hỗ trợ mô phỏng timeout |

Ma trận này cho thấy trạng thái test và phần chưa kiểm tra. Không nên tính toàn bộ yêu cầu là “đạt” khi một ca quan trọng còn BLOCKED. Báo cáo cần thể hiện rõ phạm vi và lý do.

## 13. Ưu tiên kiểm thử chức năng theo rủi ro

Khi thời gian giới hạn, chọn ca dựa trên khả năng và hậu quả của failure, không chỉ theo thứ tự chức năng trong menu.

Các yếu tố thường xem xét:

- Mức độ ảnh hưởng nếu hành vi sai.
- Số lượng người dùng hoặc giao dịch bị ảnh hưởng.
- Khả năng xảy ra và điều kiện kích hoạt.
- Độ phức tạp của quy tắc hoặc số lượng tích hợp.
- Lịch sử lỗi và thay đổi gần đây.
- Khả năng phát hiện hoặc khôi phục khi xảy ra lỗi.
- Nghĩa vụ bảo mật, tài chính, pháp lý hoặc hợp đồng.

Ví dụ, kiểm tra phân quyền xem dữ liệu doanh thu và tính chính xác số tiền thanh toán thường có ưu tiên cao hơn kiểm tra một nhãn phụ ít ảnh hưởng. Tuy nhiên, nhãn giao diện có thể trở nên quan trọng nếu nó khiến người dùng xác nhận nhầm giao dịch. Luôn xét tác động trong ngữ cảnh sử dụng.

Một cách thực hành là lập danh sách rủi ro, đánh giá xác suất và tác động theo thang đo của nhóm, sau đó chọn ca kiểm tra rủi ro cao trước. Không nên tạo con số giả chính xác nếu chưa có dữ liệu; thang đánh giá chỉ hỗ trợ trao đổi và ưu tiên.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra nút có phản hồi | Bỏ sót quy tắc và tác động dữ liệu | Xác minh đầu ra, trạng thái và hậu điều kiện |
| Chỉ kiểm tra luồng thành công | Không phát hiện xử lý dữ liệu sai hoặc tình huống từ chối | Bổ sung nhánh tiêu cực, thay thế và ngoại lệ |
| Expected result dựa trên kết quả hiện tại | Có thể hợp thức hóa defect | Dựa trên yêu cầu hoặc oracle độc lập |
| Dùng dữ liệu không kiểm soát | Kết quả không tái lập hoặc phụ thuộc ca trước | Tạo fixture và dữ liệu riêng |
| Gom quá nhiều mục tiêu vào một ca | Khó xác định nguyên nhân khi FAIL | Tách ca theo quy tắc, vẫn giữ test đầu-cuối cho tích hợp |
| Chỉ nhìn HTTP 200 | Bỏ qua dữ liệu hoặc trạng thái sai trong response | Kiểm tra schema, nội dung, quyền và tác động |
| Tự động hóa mọi thứ | Tăng chi phí bảo trì và test flaky | Chọn ca lặp lại, ổn định và có giá trị cao |
| Đánh giá bao phủ bằng số lượng test | Không biết yêu cầu/rủi ro nào còn thiếu | Truy vết yêu cầu, quy tắc, nhánh và rủi ro |
| Gộp BLOCKED với PASS | Báo cáo chất lượng sai | Dùng trạng thái rõ và giải thích phần bị chặn |

## 15. Checklist trước khi kết luận một chức năng đã được kiểm thử

1. **Yêu cầu:** Hành vi và quy tắc đã rõ, có nguồn xác nhận chưa?
2. **Phạm vi:** Đã xác định tác nhân, giao diện, thành phần và hậu điều kiện chưa?
3. **Điều kiện:** Đã có dữ liệu hợp lệ, không hợp lệ, giá trị biên và trạng thái liên quan chưa?
4. **Oracle:** Expected result có độc lập và đáng tin cậy không?
5. **Nhánh:** Đã kiểm tra luồng thành công, thay thế và từ chối quan trọng chưa?
6. **Tác động:** Đã xác minh dữ liệu lưu, trạng thái và tác động phụ cần thiết chưa?
7. **Môi trường:** Phiên bản, cấu hình và phụ thuộc có được ghi nhận không?
8. **Thực thi:** Test đã thực sự chạy? Kết quả là PASS, FAIL, BLOCKED hay NOT RUN?
9. **Bằng chứng:** Người khác có thể hiểu hoặc tái hiện kết quả không?
10. **Rủi ro:** Những quy tắc hoặc nhánh nào chưa được kiểm tra và vì sao?
11. **Hồi quy:** Sau bản sửa, đã chạy lại ca xác nhận và các ca liên quan theo rủi ro chưa?

## 16. Bài tập tự kiểm tra

Một cửa hàng áp dụng các quy tắc giả định:

- Đơn từ 500.000 VND trở lên được miễn phí giao hàng.
- Mã giảm giá chỉ có hiệu lực đến hết ngày ghi trong hệ thống.
- Chỉ chủ đơn hàng mới được hủy đơn trước khi bàn giao vận chuyển.
- Khi thanh toán bị từ chối, đơn không được đánh dấu đã thanh toán.

Hãy xác định kỹ thuật kiểm thử phù hợp và kết quả mong đợi cho các tình huống:

**Tình huống A.** Đơn có giá trị 499.999, 500.000 và 500.001 VND.

**Tình huống B.** Mã giảm giá hợp lệ, hết hạn và không tồn tại.

**Tình huống C.** Chủ đơn và người dùng khác cùng gửi yêu cầu hủy đơn.

**Tình huống D.** Thanh toán bị từ chối, sau đó người dùng thử lại bằng cùng yêu cầu.

**Tình huống E.** Giao diện hiển thị “Đặt hàng thành công”, nhưng dữ liệu đơn không có tổng tiền hoặc trạng thái thanh toán chính xác.

<details>
<summary>Gợi ý đáp án</summary>

- **A — Phân tích giá trị biên.** Kỳ vọng lần lượt là phí 30.000 VND, 0 VND và 0 VND theo quy tắc đã nêu.
- **B — Phân vùng tương đương và bảng quyết định.** Mã hợp lệ được áp dụng; mã hết hạn hoặc không tồn tại bị từ chối và không làm thay đổi tổng tiền ngoài quy tắc.
- **C — Kiểm thử phân quyền và chuyển trạng thái.** Chủ đơn được phép hủy nếu trạng thái cho phép; người dùng khác bị từ chối và không làm thay đổi đơn.
- **D — Kiểm thử trạng thái và retry.** Đơn không được đánh dấu đã thanh toán khi bị từ chối; gửi lại cùng thao tác không được tạo giao dịch hoặc đơn trùng.
- **E — Kiểm thử chức năng chưa đạt.** Thông báo giao diện không đủ; phải xác minh dữ liệu và trạng thái lưu. Nếu sai lệch được xác nhận, ghi nhận failure với bằng chứng.

</details>

## Ghi nhớ

Kiểm thử chức năng xác minh hệ thống có thực hiện đúng hành vi và quy tắc nghiệp vụ đã xác định hay không. Hãy bắt đầu từ yêu cầu và test oracle, phân rã thành điều kiện kiểm thử, chọn dữ liệu và kỹ thuật phù hợp, rồi quan sát cả phản hồi lẫn tác động nghiệp vụ. Kết hợp ca tích cực, tiêu cực, biên, bảng quyết định, chuyển trạng thái và luồng đầu-cuối theo rủi ro. Một kết luận đáng tin cần chỉ rõ yêu cầu nào đã được kiểm tra, bằng chứng nào được thu thập, phần nào còn bị chặn và giới hạn của phạm vi đã thực hiện.
