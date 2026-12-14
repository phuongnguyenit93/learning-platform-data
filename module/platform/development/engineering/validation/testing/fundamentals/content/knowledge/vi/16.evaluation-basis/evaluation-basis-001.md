# Test oracle: dựa vào đâu để quyết định kết quả đúng hay sai

> **Chương: Căn cứ đánh giá** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một test có thể chạy thành công về mặt kỹ thuật nhưng vẫn không trả lời được câu hỏi quan trọng: kết quả phần mềm tạo ra có đúng hay không? Để kết luận, người kiểm thử cần một **test oracle** — căn cứ hoặc cơ chế xác định kết quả nào được chấp nhận trong điều kiện đã cho. Oracle có thể đến từ yêu cầu được phê duyệt, quy tắc nghiệp vụ, hợp đồng API, mô hình tham chiếu, bất biến dữ liệu, quan hệ giữa nhiều lần chạy hoặc đánh giá của con người theo tiêu chí rõ. Bài học này hướng dẫn chọn oracle đáng tin cậy, chuyển nó thành expected result có thể quan sát, và xử lý minh bạch khi chưa biết chắc điều gì là đúng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích test oracle và phân biệt oracle với test basis, expected result, actual result và assertion.
2. Nhận diện các nguồn oracle thường dùng: yêu cầu, acceptance criteria, quy tắc nghiệp vụ, contract, chuẩn, mô hình, dữ liệu tham chiếu và chuyên gia.
3. Chọn loại oracle phù hợp với đặc tính kiểm thử, từ kết quả xác định đến bất biến, metamorphic relation và đánh giá của con người.
4. Xây dựng expected result cụ thể, có điều kiện và có thể quan sát.
5. Phát hiện oracle yếu, phụ thuộc vào chính implementation hoặc dựa trên giả định chưa được phê duyệt.
6. Xử lý trường hợp kết quả không xác định, không ổn định, ngẫu nhiên hoặc phụ thuộc thời gian và môi trường.
7. Ghi nguồn, phiên bản, giới hạn và bằng chứng để kết luận pass/fail có thể truy vết.

## 2. Test oracle là gì?

**Test oracle** là nguồn thông tin, quy tắc hoặc cơ chế được dùng để xác định một kết quả quan sát được có đúng hay được chấp nhận hay không. Oracle trả lời câu hỏi:

> **Trong những điều kiện và dữ liệu này, hệ thống cần tạo ra kết quả nào, và căn cứ nào cho phép ta kết luận như vậy?**

Ví dụ, yêu cầu đã duyệt quy định: “Đơn hàng có tổng tiền hàng sau giảm giá từ 500.000 VND trở lên được miễn phí giao tiêu chuẩn nội địa.” Khi kiểm thử đơn có tổng sau giảm giá là 500.000 VND, quy tắc này là oracle cho expected shipping fee bằng 0 VND, với điều kiện đơn thuộc đúng khu vực và loại giao hàng trong phạm vi quy định.

Oracle không nhất thiết phải là một con số cố định. Nó có thể là:

- Một giá trị cụ thể, chẳng hạn tổng tiền phải bằng 470.000 VND.
- Một điều kiện, chẳng hạn người không có quyền không được xem hồ sơ.
- Một bất biến, chẳng hạn số lượng hàng đã giữ không vượt số lượng có thể bán.
- Một quan hệ giữa các lần chạy, chẳng hạn sắp xếp lại thứ tự đầu vào không làm thay đổi tổng.
- Một mô hình trạng thái, chẳng hạn đơn chỉ được chuyển sang CONFIRMED sau khi giữ hàng thành công.
- Một tiêu chí đánh giá của con người, chẳng hạn người dùng hoàn thành nhiệm vụ mà không cần trợ giúp trong điều kiện đã xác định.

Oracle có thể được thực thi thủ công hoặc tự động. Một assertion trong code chỉ là cách kiểm tra oracle; bản thân assertion không làm cho oracle trở nên đúng.

### 2.1. Phân biệt các khái niệm liên quan

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Test basis** | Tài liệu/thông tin làm cơ sở phân tích và thiết kế test | REQ-SHIP-01, hợp đồng API, mô hình trạng thái |
| **Test oracle** | Căn cứ hoặc cơ chế quyết định kết quả được chấp nhận | Quy tắc miễn phí giao hàng từ 500.000 VND sau giảm giá |
| **Expected result** | Kết quả cụ thể được dự đoán cho test case dựa trên oracle | Với đơn đủ điều kiện 500.000 VND, phí giao tiêu chuẩn là 0 VND |
| **Actual result** | Điều thực sự quan sát được khi chạy test | API trả shipping fee là 30.000 VND |
| **Assertion** | Điều kiện được kiểm tra để so sánh actual với expected/oracle | assert response.shipping_fee == 0 |
| **Evidence** | Bằng chứng hỗ trợ kết luận | Request/response, bản ghi đơn, log, trace, ảnh chụp |

Một test basis có thể chứa nhiều quy tắc, nhưng không phải mọi dòng tài liệu đều đã đủ rõ để làm oracle. Expected result là kết quả cho một tình huống cụ thể; oracle là căn cứ tạo ra và đánh giá kết quả đó.

### 2.2. Ví dụ một test case có oracle

| Thành phần | Nội dung |
| --- | --- |
| Requirement | REQ-SHIP-01: đơn đủ điều kiện được miễn phí giao tiêu chuẩn nội địa |
| Tiền điều kiện | Địa chỉ thuộc khu vực nội địa; phương thức giao là tiêu chuẩn; không có ngoại lệ khác |
| Dữ liệu | Tổng tiền hàng sau giảm giá: 500.000 VND |
| Hành động | Tính phí giao hàng |
| Oracle | Quy tắc ngưỡng đã được phê duyệt, bao gồm giá trị đúng bằng ngưỡng |
| Expected result | Phí giao hàng bằng 0 VND |
| Actual result | API trả phí giao hàng 30.000 VND |
| Kết luận | Fail, nếu build, dữ liệu và điều kiện thực tế khớp tiền điều kiện đã ghi |

Nếu yêu cầu chỉ ghi “đơn lớn được miễn phí” mà chưa định nghĩa “lớn”, không thể tự lấy 500.000 VND làm oracle. Trước hết phải làm rõ ngưỡng, cơ sở tính và phạm vi áp dụng với người có thẩm quyền.

## 3. Vì sao test oracle quan trọng?

Một test cần có cả hành động và cách đánh giá. Nếu chỉ thực hiện thao tác rồi ghi “không thấy lỗi”, kết quả chưa đủ để kết luận.

Oracle yếu hoặc sai có thể dẫn tới:

- **False positive:** báo defect dù hệ thống thực hiện đúng chính sách.
- **False negative:** bỏ sót defect vì expected result được viết quá dễ dãi hoặc chỉ kiểm tra phản hồi bề mặt.
- **Test không nhất quán:** các tester dùng quy tắc khác nhau cho cùng một tình huống.
- **Test tự xác nhận implementation:** code và expected result cùng dùng một thuật toán sai.
- **Coverage gây hiểu nhầm:** nhiều test pass nhưng không kiểm tra được các quy tắc quan trọng.
- **Tranh luận không có căn cứ:** nhóm bất đồng về đúng/sai nhưng không biết ai có quyền quyết định hoặc tài liệu nào có hiệu lực.

Ví dụ, API trả HTTP 200 sau khi tạo đơn. Nếu test chỉ assert status 200, test có thể pass dù đơn không được lưu, tổng tiền sai hoặc không có giữ hàng. Oracle cần bao gồm hậu điều kiện có ý nghĩa với yêu cầu, không chỉ một dấu hiệu kỹ thuật.

## 4. Các nguồn test oracle thường dùng

### 4.1. Yêu cầu và acceptance criteria đã được phê duyệt

Đây thường là nguồn chính cho hành vi sản phẩm:

- Requirement hoặc user story có ID và phiên bản.
- Acceptance criteria với điều kiện, hành động và kết quả rõ.
- Quy tắc nghiệp vụ được chủ sở hữu xác nhận.
- Quyết định làm rõ yêu cầu được lưu trong hệ thống quản lý công việc.

Khi dùng, cần xác minh nguồn còn hiệu lực, đúng phiên bản, đúng phạm vi và có người phê duyệt. Một ticket cũ hoặc một bình luận chưa được chấp thuận không tự động thay thế yêu cầu hiện hành.

### 4.2. Hợp đồng giao tiếp và đặc tả kỹ thuật

Với API, event hoặc tích hợp, oracle có thể đến từ:

- OpenAPI/JSON Schema hoặc schema tương đương.
- Quy tắc request/response, mã trạng thái và định dạng lỗi.
- Event schema, thứ tự, retry, idempotency và contract version.
- Giao thức, tiêu chuẩn hoặc đặc tả kỹ thuật được áp dụng.

Ví dụ, hợp đồng quy định request thiếu trường bắt buộc phải trả lỗi validation theo schema. Test có thể xác minh mã lỗi, cấu trúc response và không tạo bản ghi nghiệp vụ.

Hợp đồng kỹ thuật không nhất thiết xác định toàn bộ chính sách nghiệp vụ. API trả đúng mã lỗi theo contract vẫn có thể vi phạm quy tắc sản phẩm nếu dữ liệu được xử lý sai.

### 4.3. Quy định, tiêu chuẩn và yêu cầu bên ngoài

Một số oracle đến từ:

- Quy định pháp luật và yêu cầu tuân thủ áp dụng.
- Tiêu chuẩn ngành hoặc tiêu chuẩn kỹ thuật được dự án cam kết.
- Điều khoản hợp đồng với khách hàng hoặc đối tác.
- Chính sách bảo mật, quyền riêng tư và lưu giữ dữ liệu của tổ chức.

Với nguồn này, cần xác định đúng phiên bản, phạm vi áp dụng và người có thẩm quyền diễn giải. Tester có thể kiểm tra bằng chứng kỹ thuật, nhưng không tự thay chuyên gia pháp lý, bảo mật hoặc tuân thủ để đưa ra quyết định ngoài năng lực và thẩm quyền.

### 4.4. Mô hình, thuật toán tham chiếu và dữ liệu chuẩn

Có thể dùng một mô hình độc lập hoặc dữ liệu tham chiếu đã được xác nhận:

- Bảng quyết định hoặc decision table.
- Mô hình trạng thái.
- Công thức đã được nghiệp vụ/ chuyên gia xác nhận.
- Bộ dữ liệu chuẩn (reference/golden dataset).
- Phiên bản implementation độc lập đã được xác minh.

Ví dụ, hệ thống tính thuế có thể được đối chiếu với bảng tính chuẩn đã được chuyên gia tài chính kiểm tra. Cần lưu cách tạo dữ liệu, quy tắc làm tròn, phiên bản và nguồn phê duyệt của bảng chuẩn.

### 4.5. Chuyên gia và người dùng đại diện

Một số kết quả khó được đánh giá hoàn toàn bằng công thức:

- Mức độ dễ hiểu của thông báo.
- Khả năng hoàn thành nhiệm vụ.
- Chất lượng hình ảnh hoặc nội dung.
- Tính phù hợp của quy trình nghiệp vụ.

Khi dùng đánh giá con người làm oracle, cần tiêu chí, hướng dẫn, ngữ cảnh và cách ghi nhận thống nhất. Ví dụ, “giao diện đẹp” là tiêu chí mơ hồ; “người tham gia tìm thấy nút xác nhận và hoàn thành nhiệm vụ mà không cần trợ giúp trong kịch bản đã định” có thể quan sát và đánh giá rõ hơn.

### 4.6. Hành vi hiện tại hoặc phiên bản cũ

Hệ thống cũ có thể cung cấp dữ liệu tham khảo, nhưng không tự động là oracle đúng:

- Hành vi hiện tại có thể đã chứa defect.
- Chính sách có thể đã thay đổi.
- Dữ liệu lịch sử có thể được tạo bởi phiên bản khác.
- Tương thích ngược có thể chỉ áp dụng cho một phần API hoặc nhóm khách hàng.

Chỉ dùng hành vi cũ làm căn cứ khi yêu cầu hoặc quyết định được phê duyệt xác nhận cần duy trì hành vi đó. Nếu chưa rõ, hãy ghi nhận nó là actual behavior hoặc manh mối để đặt câu hỏi.

## 5. Các dạng oracle và khi nào nên dùng

Không phải lúc nào cũng biết trước một đầu ra duy nhất. Có thể chọn dạng oracle theo bản chất vấn đề.

| Dạng oracle | Cách đánh giá | Tình huống phù hợp |
| --- | --- | --- |
| **Exact-value oracle** | So sánh với giá trị cụ thể | Công thức, mã trạng thái, kết quả tính toán xác định |
| **Rule/condition oracle** | Kiểm tra điều kiện hoặc quy tắc | Phân quyền, điều kiện hợp lệ, ngưỡng |
| **Invariant oracle** | Kiểm tra bất biến luôn phải đúng | Số dư không âm, tồn kho không vượt giới hạn, không có đơn trùng |
| **Model-based oracle** | So sánh với trạng thái/hành vi của mô hình tham chiếu | Workflow, state machine, giao thức |
| **Metamorphic oracle** | Kiểm tra quan hệ giữa nhiều lần chạy khi không biết đầu ra chính xác | Thuật toán phức tạp, xử lý dữ liệu lớn, ML hoặc biến đổi |
| **Differential oracle** | So sánh nhiều implementation độc lập | Compiler, parser, thư viện hoặc engine có nhiều phiên bản |
| **Statistical oracle** | Kiểm tra phân bố, sai số hoặc ngưỡng thống kê | Hiệu năng, mô phỏng, hệ thống ngẫu nhiên |
| **Human/heuristic oracle** | Đánh giá theo rubric và chuyên môn | Usability, nội dung, hình ảnh, quy trình |

Các dạng có thể kết hợp. Ví dụ, một giao dịch thanh toán có exact-value oracle cho số tiền, invariant oracle cho tính duy nhất, model-based oracle cho trạng thái giao dịch và human oracle cho mức độ rõ ràng của thông báo.

### 5.1. Exact-value oracle — kết quả xác định

Đây là dạng trực quan nhất: với đầu vào và điều kiện đã biết, kết quả mong đợi được xác định cụ thể.

Ví dụ:

```python
def test_total_after_discount():
    subtotal = 200_000
    discount = 30_000
    expected_total = 170_000

    actual_total = calculate_total(subtotal, discount)

    assert actual_total == expected_total
```

Test chỉ đáng tin khi quy tắc tính tổng và cách làm tròn đã rõ. Nếu hệ thống còn thuế, phí hoặc nhiều loại giảm giá, test phải xác định thứ tự tính và đơn vị. Không nên tự đặt expected total chỉ vì phép tính trong test có vẻ hợp lý.

### 5.2. Rule/condition oracle — quy tắc và điều kiện

Kết quả có thể là đúng/sai của một điều kiện thay vì một giá trị duy nhất.

Ví dụ, người không sở hữu đơn và không có quyền hỗ trợ không được xem chi tiết đơn. Oracle có thể yêu cầu:

- API từ chối truy cập theo hợp đồng.
- Không trả dữ liệu nhạy cảm trong response.
- Không ghi hành động thành công vào audit log.
- Trạng thái đơn không bị thay đổi.

Chỉ kiểm tra mã 403 có thể chưa đủ nếu response vẫn rò rỉ dữ liệu hoặc endpoint khác bỏ qua kiểm tra quyền.

### 5.3. Invariant oracle — bất biến

**Invariant** là điều kiện phải luôn đúng trong phạm vi trạng thái được xác định, kể cả khi có nhiều thao tác hoặc nhiều lần chạy.

Ví dụ:

- Số lượng đã giữ không vượt lượng có thể bán.
- Tổng số tiền hoàn không vượt số tiền đã thu theo chính sách.
- Một idempotency key chỉ tạo một tác động nghiệp vụ logic.
- Tài khoản bị khóa không được cấp quyền mới.
- Tổng các khoản phân bổ bằng tổng cần phân bổ, trong sai số cho phép nếu quy tắc dùng số thực.

Invariant đặc biệt hữu ích cho test trạng thái, concurrency, property-based testing và hệ thống phân tán. Cần xác định chính xác phạm vi và thời điểm kiểm tra; ví dụ tồn kho có thể có trạng thái hàng đang giữ, hàng đã bán và hàng đang hoàn lại.

### 5.4. Model-based oracle — mô hình tham chiếu

Mô hình mô tả trạng thái hợp lệ và chuyển trạng thái được phép. Test thực thi chuỗi hành động rồi so sánh trạng thái hệ thống với trạng thái của mô hình.

Ví dụ mô hình đơn hàng:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: xác nhận đơn
    PENDING_PAYMENT --> PAID: thanh toán thành công
    PENDING_PAYMENT --> CANCELLED: hủy hợp lệ
    PAID --> REFUND_PENDING: yêu cầu hoàn tiền
    REFUND_PENDING --> REFUNDED: hoàn tiền hoàn tất
    PAID --> FULFILLING: bắt đầu xử lý giao hàng
    FULFILLING --> SHIPPED: bàn giao vận chuyển
```

Nếu hệ thống chuyển trực tiếp từ DRAFT sang SHIPPED mà không có quy tắc cho phép, mô hình có thể phát hiện chuyển trạng thái không hợp lệ. Mô hình phải phản ánh chính sách đã được phê duyệt; sơ đồ minh họa không tự trở thành nguồn chuẩn của dự án.

### 5.5. Metamorphic oracle — quan hệ giữa các lần chạy

Trong một số bài toán, khó biết chính xác kết quả đúng cho mọi đầu vào. Tuy nhiên, ta biết một phép biến đổi đầu vào phải tạo ra một quan hệ nhất định giữa các kết quả.

Ví dụ với hàm sắp xếp:

- Sắp xếp một danh sách rồi sắp xếp lại kết quả phải cho cùng danh sách.
- Thêm một phần tử vào đầu vào thì đầu ra vẫn phải chứa đúng tập phần tử ban đầu cộng phần tử mới.
- Kết quả phải theo thứ tự không giảm.

Ví dụ với phép tính tổng giỏ hàng:

- Đổi thứ tự các dòng hàng không được thay đổi tổng nếu không có quy tắc ưu tiên theo thứ tự.
- Chia một dòng số lượng 4 thành hai dòng cùng sản phẩm có tổng số lượng 4 không làm đổi tổng, nếu chính sách không phụ thuộc từng dòng.

Metamorphic testing không cần biết trước mọi giá trị đầu ra, nhưng cần biết **quan hệ metamorphic** là đúng theo bài toán. Nếu thứ tự dòng ảnh hưởng ưu đãi, không thể mặc định hoán vị luôn giữ nguyên kết quả.

### 5.6. Differential oracle — so sánh các implementation

Chạy cùng đầu vào trên hai hoặc nhiều implementation độc lập rồi so sánh kết quả. Cách này hữu ích khi không có oracle tuyệt đối cho từng đầu vào:

- So sánh parser giữa hai thư viện.
- So sánh phiên bản mới và cũ khi yêu cầu là giữ tương thích.
- So sánh kết quả truy vấn giữa hai engine theo cùng ngữ nghĩa.

Khác biệt không tự động có nghĩa một implementation sai. Cần biết implementation nào là tham chiếu, chuẩn nào được áp dụng và khác biệt có được cho phép không. Hai implementation cùng dùng chung thuật toán hoặc nguồn có lỗi cũng có thể cùng sai.

### 5.7. Statistical oracle — kết quả có tính biến thiên

Với hệ thống ngẫu nhiên, mô phỏng hoặc hiệu năng, expected result có thể là phân bố, khoảng sai số hoặc ngưỡng thống kê thay vì một số cố định.

Ví dụ:

- Thời gian phản hồi p95 không vượt ngưỡng được phê duyệt trong tải và cấu hình xác định.
- Sai số mô phỏng nằm trong khoảng cho phép so với dữ liệu tham chiếu.
- Một thuật toán ngẫu nhiên tạo phân bố kết quả nằm trong giới hạn thống kê qua số lần chạy đủ lớn.

Cần xác định kích thước mẫu, cách lấy mẫu, môi trường, tải, độ tin cậy và phương pháp tính. Không kết luận fail chỉ từ một lần chạy đơn lẻ nếu tiêu chí được định nghĩa theo phân bố; cũng không dùng trung bình để che giấu đuôi độ trễ hoặc nhóm người dùng có kết quả xấu.

### 5.8. Human oracle — đánh giá của con người

Một số thuộc tính cần chuyên gia hoặc người dùng đánh giá. Để kết quả nhất quán:

- Xác định tiêu chí trước khi xem kết quả.
- Dùng rubric hoặc thang đo có mô tả từng mức.
- Chọn người đánh giá có chuyên môn/ngữ cảnh phù hợp.
- Ghi nhiệm vụ, điều kiện, dữ liệu và phản hồi.
- Khi cần, dùng nhiều người đánh giá và quy trình giải quyết bất đồng.

Ví dụ, đánh giá thông báo lỗi:

| Tiêu chí | Đạt khi |
| --- | --- |
| Nêu vấn đề | Người dùng hiểu dữ liệu hoặc điều kiện nào không hợp lệ |
| Hướng xử lý | Có bước tiếp theo khả thi |
| Chính xác | Không khẳng định thao tác đã thành công khi thực tế thất bại |
| Dễ nhận biết | Thông báo gắn với trường hoặc hành động liên quan |

Rubric này giúp giảm tính chủ quan, nhưng vẫn cần thử với người dùng và bối cảnh thực tế.

## 6. Xây dựng oracle từ yêu cầu

Một yêu cầu có thể là nguồn tốt nhưng vẫn cần chuyển thành quy tắc kiểm thử cụ thể. Có thể thực hiện theo quy trình sau:

1. **Xác định nguồn:** requirement ID, phiên bản, người phê duyệt, ngày hiệu lực.
2. **Tách điều kiện:** vai trò, dữ liệu, trạng thái, thời điểm, cấu hình và phạm vi.
3. **Nêu quy tắc:** hệ thống phải làm gì và trong trường hợp nào.
4. **Xác định ngoại lệ:** dữ liệu sai, timeout, retry, quyền không đủ, trạng thái cạnh tranh.
5. **Chọn dạng oracle:** giá trị, điều kiện, bất biến, mô hình, quan hệ hoặc đánh giá.
6. **Tạo expected result:** mô tả kết quả cụ thể cho từng test case.
7. **Xác định điểm quan sát:** API, UI, DB, event, log, trace hoặc đánh giá nhiệm vụ.
8. **Review độc lập:** nhờ người có thẩm quyền hoặc chuyên môn kiểm tra oracle trước khi kết luận.

### 6.1. Ví dụ chuyển yêu cầu thành oracle

Yêu cầu:

> Người dùng có thể đặt lại mật khẩu bằng liên kết gửi qua email. Liên kết chỉ sử dụng được một lần và hết hạn sau khoảng thời gian do chính sách bảo mật quy định.

Những điểm cần làm rõ:

- “Người dùng” có bao gồm tài khoản bị khóa hoặc chưa xác minh email không?
- Thời hạn bắt đầu tính từ lúc tạo token hay lúc gửi email?
- Token có thể dùng lại sau khi mật khẩu đổi thành công không?
- Nếu hai request dùng cùng token gần như đồng thời, chỉ một request được thành công không?
- Nếu email đến trễ sau khi token hết hạn, thông báo và quy trình gửi lại thế nào?
- Thời gian hết hạn cụ thể là bao lâu và ai phê duyệt?

Sau khi chính sách được xác nhận, có thể tạo oracle:

| Claim | Oracle | Điểm quan sát |
| --- | --- | --- |
| Token đúng và còn hạn | Cho phép đặt lại mật khẩu theo chính sách | API trả thành công; mật khẩu mới dùng được |
| Token sai | Từ chối và không thay đổi mật khẩu | Response và trạng thái tài khoản |
| Token hết hạn | Từ chối; hướng dẫn yêu cầu liên kết mới | Response, UI và trạng thái |
| Token đã dùng | Không cho dùng lại | Lần dùng thứ hai bị từ chối |
| Hai request dùng cùng token đồng thời | Tối đa một lần đổi mật khẩu thành công | Audit/event và trạng thái credential |

Không tự chọn số phút hết hạn nếu yêu cầu chưa quy định. Có thể dùng một giá trị giả định trong test prototype, nhưng phải đánh dấu provisional và không dùng làm căn cứ pass/fail phát hành nếu chưa được phê duyệt.

## 7. Oracle cho dữ liệu biên, thời gian và phép tính

Các lỗi oracle thường xuất hiện khi dữ liệu phụ thuộc đơn vị, múi giờ, làm tròn hoặc thời điểm.

### 7.1. Giá trị biên và đơn vị

Với ngưỡng miễn phí giao hàng 500.000 VND:

| Đầu vào | Expected result theo quy tắc minh họa |
| ---: | --- |
| 499.999 VND | Có phí giao hàng |
| 500.000 VND | Miễn phí giao hàng |
| 500.001 VND | Miễn phí giao hàng |

Oracle cần xác định:

- Ngưỡng áp dụng trên tổng trước hay sau giảm giá?
- Có tính thuế, phí dịch vụ hoặc phí giao vào tổng không?
- Điều kiện có bao gồm giá trị đúng bằng ngưỡng không?
- Đơn vị là VND hay một đơn vị tiền khác?
- Số tiền có thể có phần thập phân không và làm tròn ở bước nào?

### 7.2. Làm tròn số

Không dùng số thực nhị phân cho phép tính tiền nếu hệ thống cần độ chính xác tiền tệ. Oracle cần chỉ rõ quy tắc làm tròn:

- Làm tròn half-up, half-even hay quy tắc khác?
- Làm tròn từng dòng hay tổng cuối?
- Lưu và truyền số tiền ở đơn vị nhỏ nhất hay dạng thập phân?
- Thuế được tính trên giá trước hay sau giảm?

Ví dụ minh họa Python dùng Decimal:

```python
from decimal import Decimal, ROUND_HALF_UP


def round_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def test_round_money_half_up():
    assert round_money(Decimal("10.5")) == Decimal("11")
    assert round_money(Decimal("10.4")) == Decimal("10")
```

Đây là ví dụ về một quy tắc làm tròn giả định. Chỉ dùng ROUND_HALF_UP làm oracle nếu chính sách tài chính của hệ thống xác nhận cách làm tròn đó.

### 7.3. Thời gian, múi giờ và ngày hết hạn

Với token hết hạn hoặc lịch đặt chỗ, cần xác định:

- Mốc thời gian lưu theo UTC hay múi giờ địa phương?
- “Hết hạn lúc 10:00” có bao gồm chính xác thời điểm 10:00 không?
- Đồng hồ hệ thống được lấy từ đâu và có sai lệch cho phép không?
- Thời gian daylight saving có liên quan không?
- Test có thể điều khiển clock hoặc dùng thời gian cố định không?

Một test tốt nên dùng clock giả lập hoặc dữ liệu thời gian xác định thay vì phụ thuộc đồng hồ thật, trừ khi mục tiêu là kiểm tra đồng bộ thời gian.

## 8. Oracle trong hệ thống không xác định hoặc bất đồng bộ

Một số hệ thống không trả kết quả tức thời hoặc không đảm bảo cùng một thứ tự xử lý. Oracle cần tính đến đặc tính đó.

### 8.1. Xử lý bất đồng bộ

Ví dụ, sau khi tạo đơn, hệ thống gửi event để dịch vụ thông báo gửi email. Test không nên giả định email xuất hiện ngay trong cùng mili giây nếu contract cho phép xử lý bất đồng bộ.

Oracle có thể quy định:

- Đơn được tạo ở trạng thái phù hợp ngay sau API response.
- Event được phát với đúng order ID.
- Trong khoảng thời gian đã thống nhất, thông báo được tạo hoặc có trạng thái retry/failure quan sát được.
- Retry không tạo thông báo trùng ngoài chính sách.

Thời hạn và cơ chế retry phải đến từ yêu cầu hoặc SLA đã duyệt. Test cần polling có timeout thay vì sleep cố định quá ngắn hoặc chờ vô hạn.

### 8.2. Kết quả ngẫu nhiên

Với thuật toán tạo mã ngẫu nhiên, không nên assert một chuỗi cố định nếu thuật toán không cam kết giá trị cụ thể. Có thể kiểm tra:

- Định dạng và độ dài.
- Mức entropy hoặc tiêu chí bảo mật theo đặc tả.
- Không trùng trong phạm vi và số lượng mẫu được xác định.
- Mã được xác minh đúng bởi hệ thống tương ứng.

Kiểm tra “không bao giờ trùng” bằng một mẫu hữu hạn là kết luận quá mạnh. Nên định nghĩa xác suất/rủi ro, cỡ mẫu và phương pháp đánh giá phù hợp.

### 8.3. Hệ thống có tính eventual consistency

Nếu một thay đổi được đồng bộ qua nhiều dịch vụ, trạng thái ở các nơi có thể khác nhau trong một khoảng thời gian hợp lệ. Oracle cần nêu:

- Trạng thái nào là nguồn chuẩn cho giao dịch?
- Độ trễ đồng bộ tối đa được chấp nhận?
- Khi nào được xem là lỗi?
- Có trạng thái trung gian nào hợp lệ?
- Cách phát hiện và xử lý đồng bộ thất bại?

Không assert rằng mọi bản sao dữ liệu phải cập nhật tức thời nếu kiến trúc đã định nghĩa eventual consistency. Nhưng cũng không được dùng “eventual” để bỏ qua một giới hạn thời gian hoặc bất biến đã cam kết.

## 9. Oracle cho kiểm thử phi chức năng

Oracle của kiểm thử phi chức năng thường gồm ngưỡng, điều kiện đo và phương pháp đánh giá.

| Loại | Ví dụ oracle | Điều kiện cần ghi |
| --- | --- | --- |
| Hiệu năng | p95 response time không vượt ngưỡng đã duyệt | Tải, dữ liệu, môi trường, thời lượng, số người dùng đồng thời |
| Khả năng mở rộng | Throughput tăng theo mục tiêu khi tăng tài nguyên | Cấu hình, mức tải và phương pháp đo |
| Bảo mật | Người không có quyền không truy cập được tài nguyên; không lộ dữ liệu nhạy cảm | Vai trò, token, endpoint, dữ liệu và mô hình đe dọa |
| Khả năng phục hồi | Dịch vụ phục hồi trong RTO/RPO đã xác định | Kịch bản lỗi, dữ liệu, thời điểm và cách đo |
| Khả năng sử dụng | Người dùng hoàn thành nhiệm vụ theo tiêu chí | Nhiệm vụ, nhóm người dùng, hướng dẫn và rubric |
| Khả năng tiếp cận | Giao diện đáp ứng tiêu chí/chuẩn đã chọn | Phiên bản chuẩn, công cụ và đánh giá thủ công phù hợp |

Ví dụ, “trang phải nhanh” không phải oracle đủ tốt. Một oracle có thể nêu “p95 của endpoint tìm kiếm không vượt 800 ms khi có 200 request đồng thời trên cấu hình staging được chỉ định, với tập dữ liệu tham chiếu đã ghi”. Con số trong ví dụ chỉ minh họa; ngưỡng thực tế phải được sản phẩm/vận hành phê duyệt.

## 10. Đánh giá chất lượng của một oracle

Một oracle tốt cần đáp ứng nhiều đặc tính:

| Đặc tính | Câu hỏi review |
| --- | --- |
| **Đúng và có thẩm quyền** | Nguồn có được phê duyệt, còn hiệu lực và đúng phạm vi? |
| **Rõ ràng** | Người khác có thể hiểu cùng một kết quả mà không phải đoán? |
| **Có thể quan sát** | Có điểm nào để xác minh kết quả, hậu điều kiện hoặc tác động phụ? |
| **Độc lập phù hợp** | Oracle có dựa trên cùng đoạn code/logic đang được kiểm tra không? |
| **Có thể lặp lại** | Cùng điều kiện có cho kết luận nhất quán không? |
| **Đủ nhạy** | Oracle có phát hiện được sai lệch quan trọng hay chỉ kiểm tra dấu hiệu bề mặt? |
| **Bảo trì được** | Khi yêu cầu đổi, có thể xác định test và oracle cần cập nhật? |
| **Có giới hạn rõ** | Những điều chưa chứng minh được có được nêu không? |

### 10.1. Tránh oracle phụ thuộc vào implementation

Một lỗi thường gặp là dùng chính hàm sản phẩm để tính expected result:

```python
# Anti-pattern: expected được tính bằng cùng logic đang kiểm tra
expected = production_calculate_total(order)
actual = production_calculate_total(order)
assert actual == expected
```

Test này gần như chỉ chứng minh hàm trả cùng kết quả với chính nó. Nếu hàm sai, expected cũng sai.

Thay vào đó, dùng dữ liệu tham chiếu độc lập hoặc quy tắc được review:

```python
def test_total_for_known_order():
    # Dữ liệu và kết quả được tính độc lập theo quy tắc đã duyệt.
    order = [
        {"unit_price": 100_000, "quantity": 2},
        {"unit_price": 50_000, "quantity": 1},
    ]

    expected = 250_000
    actual = calculate_subtotal(order)

    assert actual == expected
```

Trong dự án thực, dữ liệu expected có thể được lưu trong fixture hoặc bộ tham chiếu được quản lý phiên bản. Người review cần xác minh cách tạo giá trị chuẩn; việc hard-code một con số không tự làm nó đáng tin.

### 10.2. Oracle quá yếu

Ví dụ:

```python
# Assertion quá yếu: chỉ xác nhận response có mặt
assert response is not None

# Mạnh hơn: kiểm tra contract và hậu điều kiện có ý nghĩa
assert response.status_code == 201
assert response.json()["order_id"]
assert order_repository.exists(response.json()["order_id"])
```

Đoạn kiểm tra thứ hai chỉ phù hợp nếu contract quy định status 201 và test có quyền xác minh repository. Nếu API được thiết kế bất đồng bộ, cần dùng cơ chế chờ/truy vấn trạng thái phù hợp thay vì đọc ngay lập tức. Assertion phải khớp contract thật, không phải một khuôn mẫu dùng cho mọi API.

### 10.3. Oracle quá chặt

Oracle cũng có thể kiểm tra chi tiết không thuộc hợp đồng:

- So sánh toàn bộ thứ tự key trong JSON dù contract không quy định thứ tự.
- So sánh chuỗi thông báo có dấu câu chính xác trong khi yêu cầu chỉ quy định ý nghĩa.
- Assert thứ tự event nội bộ không được cam kết.
- So sánh timestamp chính xác tới mili giây khi hệ thống chỉ cam kết độ chính xác tới giây.

Oracle quá chặt tạo test brittle: implementation thay đổi hợp lệ nhưng test fail. Chỉ kiểm tra những thuộc tính được yêu cầu hoặc cần thiết để bảo vệ rủi ro.

## 11. Test oracle problem — khi không biết kết quả đúng

**Test oracle problem** là khó khăn trong việc xác định kết quả đúng cho một test. Vấn đề xuất hiện khi:

- Không có đặc tả đủ rõ.
- Đầu ra quá phức tạp để tính độc lập.
- Kết quả phụ thuộc dữ liệu, thời gian, mạng hoặc ngẫu nhiên.
- Không có implementation tham chiếu đáng tin.
- Đánh giá cần phán đoán của con người.
- Hệ thống có nhiều kết quả hợp lệ theo ngữ cảnh.

Không có oracle không có nghĩa là test vô ích. Có thể chuyển sang kiểm tra bất biến, quan hệ metamorphic, differential testing, mô hình, rubric hoặc thu thập thêm quyết định. Nhưng phải nói rõ mức độ chắc chắn.

### 11.1. Khi yêu cầu mơ hồ

Ví dụ yêu cầu: “Hệ thống chọn phương án giao hàng tốt nhất.”

“Tốt nhất” có thể nghĩa là rẻ nhất, nhanh nhất, đáng tin cậy nhất hoặc ưu tiên đối tác theo hợp đồng. Tester không nên tự chọn một cách hiểu.

Cách xử lý:

1. Ghi phần mơ hồ và tình huống cụ thể.
2. Đưa ra các cách hiểu có thể tạo kết quả khác nhau.
3. Nêu tác động tới expected result và rủi ro.
4. Hỏi chủ sản phẩm/nghiệp vụ quyết định tiêu chí ưu tiên.
5. Ghi quyết định, phạm vi và ngày hiệu lực.
6. Chuyển quyết định thành oracle và cập nhật test.

### 11.2. Khi chưa có oracle đầy đủ

Có thể thực hiện một số hoạt động:

- **Exploratory testing:** khám phá và ghi actual behavior, tìm câu hỏi/rủi ro mới.
- **Characterization testing:** ghi nhận hành vi hiện tại của hệ thống legacy để hỗ trợ hiểu và thay đổi, đánh dấu rõ đây là baseline quan sát chứ chưa chắc là hành vi đúng.
- **Metamorphic testing:** kiểm tra quan hệ đã biết giữa các lần chạy.
- **Invariant checking:** xác minh các điều kiện không được vi phạm.
- **Expert review:** nhờ người có chuyên môn xác định rubric hoặc mô hình.

Các hoạt động này có thể tạo bằng chứng hữu ích, nhưng không được tự động đổi actual behavior thành expected result chính thức.

### 11.3. Trạng thái test khi oracle chưa rõ

| Trạng thái | Khi dùng |
| --- | --- |
| **Ready** | Oracle và điều kiện đã đủ rõ để thực thi |
| **Pass** | Actual đáp ứng oracle trong điều kiện đã ghi |
| **Fail** | Actual vi phạm oracle có căn cứ |
| **Blocked / Pending clarification** | Chưa thể xác định expected result hoặc thiếu quyết định cần thiết |
| **Provisional** | Đang dùng giả định được phê duyệt tạm thời với phạm vi/hạn dùng rõ |
| **Not run** | Chưa thực hiện test |

Không tạo defect chỉ vì actual khác kỳ vọng cá nhân. Có thể tạo clarification issue nếu chính sách chưa rõ; chỉ tạo defect khi có bằng chứng actual vi phạm yêu cầu hoặc contract có hiệu lực.

## 12. Tổ chức và quản lý test oracle

Oracle là một phần của test basis và cần được quản lý khi yêu cầu thay đổi.

### 12.1. Thông tin cần lưu

| Trường | Mục đích |
| --- | --- |
| Oracle ID | Định danh quy tắc hoặc cơ chế đánh giá |
| Requirement/claim ID | Liên kết với điều cần chứng minh |
| Source/type | Yêu cầu, contract, invariant, model, expert rubric... |
| Source version | Phiên bản tài liệu, API hoặc chuẩn |
| Rule/expected behavior | Nội dung chính xác được dùng làm căn cứ |
| Preconditions | Vai trò, dữ liệu, trạng thái, thời gian và cấu hình |
| Observation point | API, UI, DB, event, log, trace hoặc người đánh giá |
| Owner/approver | Người có thẩm quyền xác nhận |
| Effective date | Ngày bắt đầu áp dụng |
| Limitations | Điều chưa được oracle chứng minh hoặc ngoại lệ |
| Related tests | Test case và assertion sử dụng oracle |

Không cần tạo một bản ghi phức tạp cho mọi assertion nhỏ. Nhưng các quy tắc quan trọng về tiền, quyền, dữ liệu, trạng thái và tuân thủ cần đủ thông tin để người khác hiểu căn cứ kết luận.

### 12.2. Khi yêu cầu thay đổi

Khi một chính sách đổi, cần:

1. Xác định oracle cũ và phiên bản đang dùng.
2. Xác định test case/assertion liên quan.
3. Cập nhật test basis và oracle theo quyết định mới.
4. Đánh giá test nào cần sửa, thêm, bỏ hoặc giữ để kiểm tra tương thích.
5. Chạy regression theo rủi ro.
6. Gắn kết quả với build và ngày hiệu lực.

Không nên chỉ sửa expected result trong test script mà không cập nhật nguồn chuẩn. Khi đó người review sau này không biết vì sao kết quả mong đợi thay đổi.

### 12.3. Review oracle trước khi chạy

Có thể review theo checklist:

- Nguồn có đúng và có thẩm quyền không?
- Có mâu thuẫn với yêu cầu hoặc contract khác không?
- Điều kiện và ngoại lệ đã đủ chưa?
- Expected result có thể quan sát được không?
- Assertion có kiểm tra hậu điều kiện quan trọng không?
- Oracle có phụ thuộc implementation không?
- Có chấp nhận biến thiên hoặc eventual consistency không?
- Giới hạn nào cần báo cáo?

## 13. Ví dụ tổng hợp: oracle cho quy trình đặt và thanh toán đơn

Giả sử yêu cầu được phê duyệt:

> Khi người mua xác nhận đơn hợp lệ, hệ thống tạo một đơn ở trạng thái chờ thanh toán. Sau khi nhận xác nhận thanh toán hợp lệ từ cổng thanh toán, đơn chuyển sang PAID. Callback lặp cho cùng giao dịch không được tạo thêm đơn hoặc khoản thanh toán logic.

### 13.1. Phân rã oracle

| Claim | Dạng oracle | Quy tắc |
| --- | --- | --- |
| Tạo đơn | Exact/rule | Đơn mới có ID duy nhất và trạng thái PENDING_PAYMENT |
| Thanh toán thành công | Model/state | Chỉ chuyển sang PAID sau xác nhận hợp lệ |
| Callback lặp | Invariant | Một giao dịch logic không tạo nhiều tác động thanh toán |
| Callback sai chữ ký | Security/condition | Từ chối; không đổi trạng thái đơn |
| Người mua xem trạng thái | Human/acceptance + system | UI phản ánh trạng thái đúng và dễ hiểu |

### 13.2. Test case minh họa

| Test ID | Điều kiện | Hành động | Expected result |
| --- | --- | --- | --- |
| TC-PAY-01 | Giỏ hợp lệ, người dùng có quyền | Xác nhận đơn | Một đơn PENDING_PAYMENT được tạo |
| TC-PAY-02 | Đơn đang chờ thanh toán, callback hợp lệ | Gửi callback thành công | Đơn chuyển PAID, ghi nhận giao dịch đúng |
| TC-PAY-03 | Giao dịch đã được xử lý | Gửi lại cùng callback | Không tạo khoản thanh toán logic thứ hai |
| TC-PAY-04 | Callback sai chữ ký | Gửi callback | Bị từ chối; trạng thái đơn không đổi |
| TC-PAY-05 | Người mua mở trang chi tiết sau thanh toán | Xem đơn | UI hiển thị trạng thái PAID và thông tin cần thiết |

### 13.3. Các cấp độ kiểm tra oracle

- **Unit:** kiểm tra hàm chuyển trạng thái và nhận diện idempotency key.
- **Component integration:** kiểm tra Payment Service lưu giao dịch và cập nhật đơn nhất quán.
- **System integration:** gửi callback từ sandbox hoặc simulator theo contract; kiểm tra chữ ký, retry và dữ liệu.
- **System:** chạy luồng đặt hàng và thanh toán, quan sát DB/API/UI.
- **Acceptance:** người mua hoặc người dùng đại diện xác nhận trạng thái và thông tin thanh toán dễ hiểu.

Không một test nào ở trên chứng minh tất cả claim. Ví dụ, unit test idempotency không chứng minh callback thật có chữ ký hợp lệ; acceptance test hiển thị PAID không chứng minh database không có bản ghi trùng nếu không có điểm quan sát phù hợp.

## 14. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Phân biệt oracle và expected result

Yêu cầu đã duyệt: “Đơn nội địa có tổng sau giảm giá từ 500.000 VND được miễn phí giao tiêu chuẩn.”

**Câu hỏi:** Với đơn có tổng sau giảm giá 520.000 VND, đâu là oracle và đâu là expected result?

**Đáp án gợi ý:** Oracle là quy tắc miễn phí giao tiêu chuẩn cho đơn nội địa có tổng sau giảm giá từ ngưỡng 500.000 VND. Expected result của test cụ thể là phí giao tiêu chuẩn bằng 0 VND, với điều kiện loại giao và khu vực phù hợp.

### Bài tập 2 — Tìm oracle yếu

Test tạo đơn chỉ kiểm tra response không rỗng.

**Câu hỏi:** Vì sao oracle này yếu? Nên bổ sung gì?

**Đáp án gợi ý:** Response có thể tồn tại dù status sai, đơn không được lưu hoặc tổng tiền sai. Cần kiểm tra contract, order ID, trạng thái, hậu điều kiện dữ liệu và các tác động liên quan theo yêu cầu.

### Bài tập 3 — Không dùng implementation làm oracle

Một developer dùng chính hàm production để tính expected total, rồi so sánh với kết quả hàm đó.

**Câu hỏi:** Test có giá trị gì? Cách cải thiện?

**Đáp án gợi ý:** Test gần như tự so sánh với chính nó nên không phát hiện lỗi logic. Dùng expected data được tính độc lập theo quy tắc đã duyệt, reference model hoặc bộ dữ liệu chuẩn được review.

### Bài tập 4 — Chọn invariant

Một hệ thống ví điện tử có nhiều request ghi nợ đồng thời.

**Câu hỏi:** Nêu hai invariant có thể dùng làm oracle.

**Đáp án gợi ý:** Số dư không âm nếu chính sách không cho phép thấu chi; mỗi giao dịch có định danh duy nhất và không bị ghi nợ hai lần khi retry. Cần xác nhận quy tắc thấu chi, trạng thái pending và cách xử lý giao dịch đang đối soát trước khi dùng invariant.

### Bài tập 5 — Metamorphic testing

Một hàm sắp xếp danh sách số không có sẵn expected output cho mọi danh sách lớn.

**Câu hỏi:** Nêu ba quan hệ có thể kiểm tra.

**Đáp án gợi ý:** Kết quả có thứ tự không giảm; số phần tử không đổi; đa tập phần tử đầu ra bằng đầu vào; sắp xếp kết quả lần nữa không đổi kết quả. Các quan hệ này giúp phát hiện lỗi mà không cần liệt kê expected output cho mọi đầu vào.

### Bài tập 6 — Khi oracle chưa rõ

Yêu cầu ghi “chọn phương án tốt nhất” nhưng chưa định nghĩa tiêu chí tốt nhất.

**Câu hỏi:** Tester nên làm gì?

**Đáp án gợi ý:** Ghi điểm mơ hồ, đưa ra tình huống phân biệt giữa rẻ nhất/nhanh nhất/ưu tiên đối tác, nêu tác động tới expected result và hỏi chủ sở hữu nghiệp vụ. Trong lúc chờ, có thể exploratory test để ghi actual và rủi ro, nhưng không kết luận pass/fail theo một giả định cá nhân.

### Bài tập 7 — Oracle cho thời gian bất đồng bộ

Sau khi tạo đơn, email xác nhận được gửi qua queue. Email đôi khi đến sau vài giây.

**Câu hỏi:** Vì sao không nên assert email xuất hiện ngay lập tức? Cần oracle nào?

**Đáp án gợi ý:** Quy trình bất đồng bộ có độ trễ hợp lệ. Cần xác định SLA/thời hạn, event được phát, trạng thái gửi, retry và điều kiện không gửi trùng. Test dùng polling với timeout đã thống nhất và ghi trace/correlation ID.

### Bài tập 8 — Đánh giá khác biệt giữa hai implementation

Hai thư viện tính cùng một mức phí nhưng trả kết quả khác nhau ở giá trị biên.

**Câu hỏi:** Có thể kết luận thư viện thứ nhất sai không?

**Đáp án gợi ý:** Chưa. Cần xác định quy tắc chính thức, đơn vị, phép làm tròn và implementation nào được xác nhận. Differential testing chỉ phát hiện khác biệt; nó không tự xác định bên nào đúng.

## 15. Checklist trước khi kết luận pass/fail

- [ ] Test basis có nguồn, phiên bản và phạm vi rõ.
- [ ] Oracle được xác định và có thẩm quyền phù hợp.
- [ ] Tiền điều kiện, dữ liệu, vai trò, thời gian và cấu hình được ghi.
- [ ] Expected result được suy ra từ oracle, không phải kỳ vọng cá nhân.
- [ ] Assertion kiểm tra đúng hành vi và hậu điều kiện cần thiết.
- [ ] Oracle không vô tình dùng lại implementation đang kiểm tra.
- [ ] Đã xem xét giá trị biên, ngoại lệ, trạng thái và tác động phụ.
- [ ] Nếu kết quả ngẫu nhiên/bất đồng bộ, đã định nghĩa quan hệ, ngưỡng hoặc thời hạn.
- [ ] Nếu dùng mock/sandbox/reference data, giới hạn được nêu rõ.
- [ ] Nếu oracle chưa rõ, test được đánh dấu blocked/pending clarification hoặc provisional theo quy ước.
- [ ] Actual result và evidence gắn với build, môi trường và thời điểm.
- [ ] Kết luận pass/fail không vượt quá phạm vi mà oracle và test đã chứng minh.

---

## Ghi nhớ

**Test oracle là căn cứ để quyết định kết quả quan sát được có đúng hay không.** Oracle có thể đến từ yêu cầu được phê duyệt, acceptance criteria, contract, tiêu chuẩn, mô hình, dữ liệu tham chiếu, bất biến, quan hệ giữa nhiều lần chạy hoặc đánh giá của con người theo rubric. Expected result là kết quả cụ thể được suy ra cho một test case; actual result là điều hệ thống thực sự làm; assertion là cách kiểm tra sự phù hợp. Oracle cần đúng, rõ, có thể quan sát, đủ độc lập và có giới hạn được ghi nhận. Khi chưa biết kết quả đúng, hãy làm rõ yêu cầu hoặc dùng invariant/metamorphic/model-based/human evaluation phù hợp, đồng thời giữ trạng thái blocked nếu chưa đủ căn cứ kết luận. Test đáng tin cậy không chỉ chạy được — nó phải có **lý do rõ ràng để tin rằng kết quả mong đợi thực sự đúng**.
