# Chuẩn bị dữ liệu, thủ tục, công cụ và môi trường

Một ca kiểm thử có thể được viết rất rõ nhưng vẫn không tạo ra kết luận đáng tin nếu dữ liệu ban đầu sai, môi trường thiếu dịch vụ phụ thuộc, cấu hình không đúng phiên bản hoặc người thực hiện không biết cách khôi phục trạng thái sau khi chạy. Chẳng hạn, kiểm thử đặt hàng cần một sản phẩm còn tồn kho, khách hàng có quyền mua, giá và thuế đúng, dịch vụ thanh toán ở chế độ giả lập, cùng một cách quan sát trạng thái đơn sau giao dịch. Nếu dữ liệu đã bị một lần chạy trước thay đổi, test có thể thất bại dù chức năng đúng; nếu thanh toán thật bị gọi nhầm, phép thử có thể gây tác động ngoài ý muốn.

Vì vậy, **chuẩn bị dữ liệu, thủ tục, công cụ và môi trường** là một phần thiết yếu của quy trình kiểm thử. Công việc này biến test case thành một phép thử có thể thực thi, lặp lại, quan sát và khôi phục an toàn. Chuẩn bị tốt giúp giảm kết quả giả, rút ngắn thời gian điều tra và làm cho bằng chứng có thể truy vết tới bản build, cấu hình và trạng thái dữ liệu cụ thể.

Bài học thuộc chương **Quy trình kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung kết nối các nền tảng về error, defect, failure; verification và validation; test condition, test case, test procedure; các cấp độ/loại kiểm thử; kiểm thử thủ công/tự động; ghi nhận lỗi và bao phủ theo rủi ro. Trọng tâm là trả lời bốn câu hỏi thực tế: **cần dữ liệu gì, sẽ chạy theo trình tự nào, dùng công cụ nào và môi trường phải sẵn sàng ra sao?**

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định dữ liệu kiểm thử cần có từ test basis, test condition, test case và rủi ro; phân biệt dữ liệu đầu vào, fixture, trạng thái ban đầu và dữ liệu quan sát.
2. Chọn cách tạo, nạp, cô lập, làm sạch và tái sử dụng dữ liệu phù hợp; nhận biết rủi ro về dữ liệu cá nhân, bí mật, tính nhất quán và nhiễu giữa các lần chạy.
3. Chuẩn bị thủ tục thực thi với setup, kiểm tra sẵn sàng, thứ tự chạy, đồng bộ, thu bằng chứng, teardown và xử lý khi bị chặn.
4. Chọn công cụ kiểm thử theo mục đích, độ tin cậy, khả năng tích hợp, chi phí bảo trì và yêu cầu bảo mật.
5. Phân biệt môi trường local, test, integration, staging và production; kiểm soát cấu hình, phiên bản, phụ thuộc, quyền và dữ liệu giữa các môi trường.
6. Thiết kế một kế hoạch chuẩn bị hoàn chỉnh cho luồng nghiệp vụ có nhiều dịch vụ, bao gồm phương án dự phòng khi môi trường hoặc phụ thuộc không sẵn sàng.
7. Đánh giá tính sẵn sàng trước khi chạy và giải thích vì sao một ca BLOCKED hoặc INCONCLUSIVE không được tính là PASS.

## 1. Bốn thành phần cần chuẩn bị và mối liên hệ

Trước một lần kiểm thử, nhóm cần xác định:

- **Dữ liệu kiểm thử (test data):** giá trị và trạng thái cần thiết để kích hoạt hành vi, bao gồm tài khoản, bản ghi, tệp, thời gian, quyền, dữ liệu liên quan và dữ liệu mong đợi.
- **Thủ tục kiểm thử (test procedure):** cách chuẩn bị, thực hiện một hay nhiều ca, chờ điều kiện hoàn tất, thu bằng chứng và khôi phục.
- **Công cụ kiểm thử (test tools):** phương tiện hỗ trợ tạo dữ liệu, gửi yêu cầu, tự động hóa, đo đạc, ghi nhận, phân tích và quản lý kết quả.
- **Môi trường kiểm thử (test environment):** phần cứng, phần mềm, cấu hình, mạng, dịch vụ, dữ liệu nền và quyền truy cập nơi test được thực thi.

Các phần này phụ thuộc lẫn nhau. Test data có thể cần một công cụ seed; công cụ cần thông tin endpoint và quyền của môi trường; procedure phải biết dữ liệu được tạo ở đâu, kiểm tra bằng cách nào và dọn dẹp ra sao.

~~~mermaid
flowchart TD
    A["Test basis, test condition, rủi ro"] --> B["Thiết kế dữ liệu"]
    A --> C["Thiết kế thủ tục"]
    B --> D["Công cụ tạo / nạp / quan sát dữ liệu"]
    C --> E["Trình tự setup - execute - teardown"]
    D --> F["Môi trường và phụ thuộc"]
    E --> F
    F --> G["Kiểm tra readiness"]
    G --> H["Thực thi test"]
    H --> I["Actual, evidence, verdict"]
    I --> J["Dọn dẹp và phản hồi"]
~~~

Không nên xem bốn thành phần là checklist hình thức. Mỗi lựa chọn phải phục vụ một **mục tiêu kiểm chứng và rủi ro cụ thể**. Một unit test tính thuế có thể chỉ cần dữ liệu số và đồng hồ giả; một end-to-end test đặt hàng cần nhiều dịch vụ, quyền, tồn kho, thanh toán giả lập và khả năng truy xuất đơn.

### 1.1. Bắt đầu từ test case, không bắt đầu từ công cụ

Trước khi tạo tài khoản hoặc dựng môi trường, hãy đọc test case và xác định:

1. Đối tượng/hành vi nào được kiểm tra?
2. Tiền điều kiện và trạng thái ban đầu là gì?
3. Đầu vào nào kích hoạt hành vi? Có giá trị biên hoặc dữ liệu âm không?
4. Oracle nằm ở đâu: response, giao diện, bản ghi, log hay chỉ số?
5. Những phụ thuộc nào cần thật, những phụ thuộc nào có thể mô phỏng?
6. Sau khi chạy, trạng thái nào phải được dọn hoặc giữ lại làm bằng chứng?

Nếu chưa biết **expected** hoặc chưa có nguồn dữ liệu có thẩm quyền để kiểm tra actual, cần làm rõ trước. Công cụ mạnh không thể bù cho oracle mơ hồ.

## 2. Thiết kế dữ liệu kiểm thử từ yêu cầu và rủi ro

**Dữ liệu kiểm thử** không chỉ là vài giá trị nhập vào form. Nó bao gồm mọi dữ liệu và trạng thái có ảnh hưởng tới kết quả: tài khoản, vai trò, bản ghi liên quan, cấu hình nghiệp vụ, dữ liệu tệp, trạng thái giao dịch, đồng hồ và dữ liệu phụ thuộc.

### 2.1. Phân loại dữ liệu cần chuẩn bị

| Loại dữ liệu | Mục đích | Ví dụ trong hệ thống bán hàng |
| --- | --- | --- |
| **Input data** | Giá trị trực tiếp gửi vào | Mã sản phẩm, số lượng, địa chỉ giao hàng |
| **Precondition/fixture data** | Tạo trạng thái trước khi test | Khách hàng ACTIVE, giỏ hàng có một sản phẩm |
| **Reference/master data** | Dữ liệu nền để tính toán/quyết định | Danh mục, bảng giá, thuế, vùng giao hàng |
| **Identity and permission data** | Xác định ai thực hiện và quyền gì | Khách thường, nhân viên, quản trị viên |
| **State/transaction data** | Trạng thái giao dịch trước và sau hành động | Đơn DRAFT, tồn kho, trạng thái thanh toán |
| **Boundary/negative data** | Kích hoạt biên và trường hợp không hợp lệ | Số lượng 0, vượt tồn, mã giảm giá hết hạn |
| **Dependency data** | Phục vụ dịch vụ bên ngoài hoặc tích hợp | Kết quả giả lập từ cổng thanh toán, mã vận đơn |
| **Expected/reference data** | Làm oracle so sánh | Tổng tiền độc lập, trạng thái đơn mong đợi |
| **Observability data** | Giúp truy vết lần chạy | Request ID, order ID, timestamp, correlation ID |

Một giá trị có thể thuộc nhiều loại tùy vai trò trong test case. Ví dụ mã khách hàng vừa là input, vừa định danh fixture và là khóa truy vết để tìm đơn.

### 2.2. Tạo ma trận dữ liệu từ các chiều quan trọng

Với chức năng checkout, không nên chỉ thử một khách hàng và một sản phẩm. Hãy liệt kê các chiều làm thay đổi kết quả:

| Chiều dữ liệu | Nhóm/giá trị cần xem xét | Rủi ro có thể phát hiện |
| --- | --- | --- |
| Tài khoản | ACTIVE, bị khóa, thiếu quyền, khách mới | Sai phân quyền hoặc trạng thái |
| Sản phẩm | Còn hàng, hết hàng, bị ngừng bán, giá thay đổi | Bán quá tồn hoặc tính giá cũ |
| Số lượng | 0, 1, tồn kho cuối cùng, vượt tồn, giá trị lớn | Sai biên và kiểm tra số lượng |
| Giá/tiền | 0, số lẻ, giá trị lớn, giảm giá tối đa | Sai làm tròn, tràn số hoặc tính tổng |
| Mã khuyến mãi | Hợp lệ, hết hạn, sai điều kiện, đã dùng | Áp dụng sai quy tắc |
| Thanh toán | Thành công, từ chối, timeout, response mất sau khi xử lý | Đơn không nhất quán, thu trùng |
| Giao hàng | Vùng hỗ trợ, vùng không hỗ trợ, phí thay đổi | Sai phí hoặc chấp nhận địa chỉ không hợp lệ |
| Thời gian | Trước/sau hạn, cuối ngày, múi giờ khác | Sai mốc thời gian |

Không cần chạy mọi tổ hợp của mọi chiều. Nếu có 5 chiều, mỗi chiều 4 giá trị thì toàn bộ tổ hợp có thể tăng rất nhanh. Hãy dùng **phân hoạch tương đương, giá trị biên, bảng quyết định, pairwise hoặc lựa chọn dựa trên rủi ro** để giảm số ca mà vẫn giữ được các tương tác quan trọng. Với rủi ro nghiêm trọng như thu tiền trùng hoặc truy cập trái quyền, không nên bỏ tổ hợp quan trọng chỉ vì nó làm số ca tăng.

### 2.3. Phân hoạch tương đương và giá trị biên

Giả sử quy tắc cho phép đặt số lượng nguyên từ 1 đến số lượng tồn kho hiện có, tối đa 10 sản phẩm trong một đơn. Với tồn kho 5, các nhóm đầu vào có thể là:

| Phân hoạch | Giá trị đại diện | Kỳ vọng theo quy tắc giả định |
| --- | ---: | --- |
| Nhỏ hơn tối thiểu | 0 | Từ chối |
| Tại biên dưới | 1 | Chấp nhận nếu còn hàng |
| Bên trong hợp lệ | 3 | Chấp nhận nếu còn hàng |
| Đúng tồn kho | 5 | Chấp nhận, tồn cuối về 0 |
| Vượt tồn kho | 6 | Từ chối, tồn không âm |
| Vượt giới hạn đơn | 11 | Từ chối dù kho còn nhiều |

Các con số chỉ là ví dụ. Nếu giới hạn đơn khác tồn kho, cần thử **hai ranh giới độc lập**: giới hạn số lượng mỗi đơn và tồn kho khả dụng. Dữ liệu biên phải gắn với đúng trạng thái kho tại thời điểm test; chỉ nhập số 5 mà không xác minh tồn thực sẽ không tạo được bằng chứng đáng tin.

### 2.4. Dữ liệu cho trạng thái và chuyển trạng thái

Nhiều defect chỉ xuất hiện khi một bản ghi đã ở trạng thái nhất định. Ví dụ:

- Đơn chưa thanh toán có thể hủy.
- Đơn đã giao không thể chuyển về DRAFT.
- Mã khuyến mãi đã sử dụng không được áp dụng lần nữa nếu quy tắc cấm.
- Giao dịch đang chờ không được hiển thị như đã thanh toán.

Khi chuẩn bị fixture, cần biết **trạng thái hiện tại**, **sự kiện tạo chuyển đổi** và **hậu trạng thái mong đợi**. Tránh seed trực tiếp một trạng thái không hợp lệ nếu test đang đánh giá luồng chuyển trạng thái thông thường. Nếu mục tiêu là kiểm tra khả năng phục hồi dữ liệu legacy không hợp lệ, phải ghi rõ đây là một điều kiện đặc biệt.

### 2.5. Dữ liệu thời gian, vùng giờ và locale

Ngày giờ dễ tạo lỗi khó tái hiện khi mỗi thành phần dùng đồng hồ hoặc múi giờ khác nhau. Nên:

- Dùng timestamp có múi giờ hoặc quy tắc lưu UTC rõ ràng.
- Ghi timezone của dữ liệu nghiệp vụ, môi trường và người dùng khi có ảnh hưởng.
- Dùng đồng hồ giả/clock injection trong test logic thời gian nếu kiến trúc hỗ trợ.
- Không phụ thuộc vào ngày hiện tại của máy chạy test; tạo thời điểm xác định.
- Kiểm tra các mốc qua ngày, cuối tháng, năm nhuận và giờ chuyển đổi DST nếu sản phẩm có hỗ trợ vùng áp dụng.
- Ghi định dạng số, dấu thập phân, tiền tệ và locale khi chúng ảnh hưởng hiển thị hoặc tính toán.

Một ca kiểm thử có thể PASS hôm nay và FAIL vào ngày mai nếu dùng dữ liệu phụ thuộc đồng hồ thật. Dữ liệu thời gian xác định giúp kết quả có thể lặp lại.

## 3. Nguồn dữ liệu: tự tạo, dữ liệu tổng hợp, masking và môi trường thật

Không phải dữ liệu production nào cũng phù hợp để đưa vào test. Chọn nguồn dựa trên tính đại diện, quyền sử dụng, tính nhạy cảm, khả năng tái tạo và chi phí bảo trì.

### 3.1. Các chiến lược phổ biến

| Chiến lược | Cách dùng | Ưu điểm | Hạn chế/rủi ro |
| --- | --- | --- | --- |
| **Synthetic data – dữ liệu tổng hợp** | Sinh dữ liệu giả theo schema/quy tắc | An toàn hơn, kiểm soát được biên và tính lặp lại | Có thể không phản ánh phân phối/phức tạp thực |
| **Fixture/seed cố định** | Tạo bộ dữ liệu nhỏ có ID và trạng thái xác định | Dễ tái hiện, nhanh, phù hợp unit/integration | Dễ cũ khi schema hoặc nghiệp vụ đổi |
| **Factory/generator** | Tạo bản ghi qua hàm hoặc API dùng chung | Linh hoạt, tránh lặp code setup | Generator có thể tạo dữ liệu không hợp lệ hoặc không ổn định |
| **Masked data – dữ liệu đã che** | Thay/che trường nhạy cảm trong bản sao được phép sử dụng | Giữ một phần cấu trúc và phân phối gần thực tế | Masking chưa chắc đã loại bỏ khả năng nhận diện lại |
| **Anonymized/de-identified data** | Loại bỏ hoặc biến đổi định danh theo quy trình phù hợp | Có thể hỗ trợ phân tích với rủi ro thấp hơn | Không được tự tuyên bố vô danh nếu chưa đánh giá nguy cơ tái nhận diện |
| **Snapshot/clone môi trường** | Tạo bản sao trạng thái phục vụ test | Tái hiện được dữ liệu phức tạp | Có thể mang theo bí mật, dữ liệu cá nhân hoặc cấu hình nhạy cảm |
| **Production-like synthetic** | Dữ liệu giả nhưng gần phân phối và quy mô vận hành | Kiểm thử tải/tích hợp thực tế hơn | Chi phí tạo, lưu trữ và quản lý cao |

Ưu tiên dữ liệu giả hoặc tổng hợp khi có thể. Nếu cần dữ liệu từ production để tái hiện sự cố, phải có **quyền và quy trình được phê duyệt**, giảm thiểu trường nhạy cảm, kiểm soát truy cập, thời hạn lưu giữ và cách xóa. Không sao chép dữ liệu cá nhân, thông tin thanh toán, token hoặc bí mật vào máy cá nhân hay log không được phép.

### 3.2. Masking không đồng nghĩa an toàn tuyệt đối

Thay tên khách hàng bằng “User 001” có thể chưa đủ nếu tổ hợp địa chỉ, ngày mua, số tiền và lịch sử giao dịch vẫn nhận diện được người đó. Việc biến đổi dữ liệu cần xem xét **khả năng liên kết và tái nhận diện**, không chỉ che một cột. Quy trình áp dụng phụ thuộc chính sách tổ chức và nghĩa vụ pháp lý liên quan.

Khi chỉ cần kiểm tra thuật toán tính phí, dùng dữ liệu tổng hợp thường tốt hơn bản sao giao dịch thật. Khi cần điều tra một lỗi production phức tạp, hãy xin dữ liệu đã được chuẩn bị theo quy trình bảo vệ phù hợp thay vì tự tải bản sao.

### 3.3. Quy tắc chất lượng dữ liệu

Một bộ dữ liệu test đáng tin cần:

- **Hợp lệ theo schema:** kiểu dữ liệu, quan hệ khóa, ràng buộc và trạng thái có thể tồn tại.
- **Đủ quan hệ:** bản ghi cha/con, tham chiếu, quyền sở hữu và dữ liệu phụ thuộc nhất quán.
- **Có tính xác định:** cùng seed và phiên bản generator tạo kết quả tương đương khi cần tái hiện.
- **Có phạm vi:** chỉ chứa dữ liệu cần cho mục tiêu test; không tạo dữ liệu thừa gây chậm hoặc nhiễu.
- **Có nhãn và nguồn:** biết bộ dữ liệu dành cho ca nào, tạo khi nào, bởi phiên bản nào.
- **Có vòng đời:** biết ai sở hữu, khi nào làm mới, thời điểm hết hạn và cách xóa.
- **Không chứa bí mật ngoài phạm vi:** không hardcode credential, token hoặc dữ liệu cá nhân không cần thiết.

## 4. Tạo, nạp, cô lập và dọn dẹp dữ liệu

### 4.1. Bốn cách tạo dữ liệu thường gặp

1. **Qua giao diện người dùng:** phù hợp kiểm thử E2E và validation, nhưng chậm và phụ thuộc UI.
2. **Qua API quản trị/test API:** nhanh hơn và có thể kiểm tra quy trình tạo dữ liệu theo hợp đồng.
3. **Qua factory/fixture hoặc script seed:** hiệu quả với unit/integration và pipeline tự động, nếu schema và quyền được kiểm soát.
4. **Nạp snapshot/backup đã được phép:** hữu ích khi cần dữ liệu quan hệ phức tạp hoặc quy mô lớn, nhưng cần quản lý bảo mật và phiên bản.

Không nên ghi trực tiếp vào database để tạo fixture nếu mục tiêu của test là xác minh chính luồng API ghi dữ liệu. Ngược lại, nếu cần tạo nhanh trạng thái nền mà không thuộc phạm vi kiểm thử, seed có thể phù hợp. **Cách setup phải tránh đi vòng qua hành vi đang được kiểm tra.**

### 4.2. Seed data và fixture phải có thể tái lập

Ví dụ cấu trúc fixture:

~~~yaml
# Ví dụ mô tả dữ liệu giả cho test checkout; không chứa credential.
fixture: checkout-stock-boundary
version: 1
customer:
  id: test-customer-001
  status: ACTIVE
product:
  id: test-product-010
  price_minor_units: 125000
  available_quantity: 5
cart:
  items:
    - product_id: test-product-010
      quantity: 5
payment:
  mode: SANDBOX
~~~

Đây là cấu trúc minh họa, không phải schema của một dự án cụ thể. Khi thay đổi schema hoặc quy tắc giá, cần version fixture hoặc factory tương ứng. Không nên tái sử dụng ID cố định trên môi trường dùng chung nếu nhiều test có thể chạy song song và ghi đè lẫn nhau.

### 4.3. Cô lập dữ liệu giữa các ca

Một ca độc lập nên tự tạo hoặc nhận một fixture được quản lý riêng. Các phương pháp:

- Tạo namespace, tenant, schema hoặc ID duy nhất theo test run.
- Mỗi ca dùng tài khoản và bản ghi riêng khi có thể.
- Dùng transaction rollback cho test chỉ đọc/ghi trong một database hỗ trợ và không có tác động ngoài transaction.
- Dùng API cleanup hoặc teardown được thiết kế để xóa tài nguyên thử.
- Không chia sẻ một giỏ hàng hoặc mã khuyến mãi dùng một lần giữa nhiều bài chạy song song.
- Đặt timeout và quy trình dọn rác cho tài nguyên còn sót khi pipeline bị hủy.

Nếu ca phụ thuộc vào trạng thái do ca trước tạo, hãy nêu rõ dependency và thứ tự trong procedure. Tuy nhiên, với test quan trọng cần điều tra độc lập, nên có fixture riêng để không phải chạy lại toàn bộ suite mới tái hiện được.

### 4.4. Teardown và khôi phục trạng thái

Cleanup không phải việc phụ. Test có thể tạo đơn, giữ tồn kho, gửi thông báo, tạo tệp hoặc khởi chạy job bất đồng bộ. Nếu không dọn:

- Test sau có thể đọc dữ liệu cũ và FAIL giả.
- Tồn kho hoặc quota có thể bị cạn.
- Tài nguyên đám mây tiếp tục phát sinh chi phí.
- Hàng đợi còn message cũ làm sai thứ tự xử lý.
- Dữ liệu thử có thể bị người khác hiểu nhầm là giao dịch thật.

Thủ tục nên xác định **cleanup idempotent** nếu có thể: chạy nhiều lần không gây lỗi thêm. Với dữ liệu cần giữ làm evidence, lưu ID và thời hạn giữ; sau thời hạn, xóa theo chính sách.

### 4.5. Tránh phụ thuộc dữ liệu thời gian thực không kiểm soát

Những test dùng “mã khuyến mãi còn hạn”, “đơn vừa tạo”, “tồn kho hiện tại” hoặc “ngày mai” cần xác định nguồn thời gian và trạng thái. Tránh để fixture tự hết hạn trong lúc test chạy hoặc dùng dữ liệu bị người khác sửa. Có thể:

- Đặt thời điểm rõ ràng và điều khiển đồng hồ trong môi trường test.
- Tạo mã có thời hạn đủ dài nhưng vẫn kiểm tra biên bằng clock giả.
- Tạo dữ liệu mới cho mỗi lần chạy.
- Ghi timestamp, timezone và trạng thái trước/sau.

## 5. Chuẩn bị thủ tục kiểm thử có thể thực thi

Thủ tục phải mô tả cách chạy trong điều kiện cụ thể, không chỉ lặp lại expected của test case. Một thủ tục hoàn chỉnh thường có **preflight, setup, execution, observation, verdict, teardown**.

### 5.1. Preflight – kiểm tra trước khi bắt đầu

Xác nhận:

- Build/commit/tag và cấu hình đúng phạm vi.
- Môi trường và endpoint đúng, không trỏ nhầm production.
- Người thực hiện có đúng quyền; credential lấy từ cơ chế bảo mật được phê duyệt.
- Dịch vụ phụ thuộc ở trạng thái dự kiến (thật, sandbox, mock/stub).
- Dữ liệu fixture được tạo và xác minh; không có bản ghi cũ gây nhiễu.
- Công cụ/driver/agent tương thích với phiên bản đang test.
- Thời gian hệ thống, timezone và đồng hồ giả nếu có được kiểm soát.
- Cơ chế log, trace, request ID và lưu evidence hoạt động.
- Cơ chế cleanup/khôi phục đã được xác định.

Nếu một điều kiện bắt buộc không đạt, dừng ca hoặc ghi BLOCKED theo quy ước; không tiếp tục rồi kết luận FAIL cho sản phẩm.

### 5.2. Setup – thiết lập trạng thái ban đầu

Setup có thể bao gồm tạo người dùng, sản phẩm, giỏ, tồn kho, cấu hình khuyến mãi, quyền, dữ liệu tham chiếu và trạng thái dịch vụ. Sau setup, **xác minh fixture** trước khi chạy:

~~~text
given customer.status == ACTIVE
and product.available_quantity == 5
and cart.quantity == 5
and payment.mode == SANDBOX
and no existing order for this test_run_id
~~~

Đây là ví dụ kiểm tra trạng thái setup. Nếu một điều kiện sai, test chưa được chạy hợp lệ. Không nên chỉ tin rằng script seed trả mã thành công; hãy xác minh dữ liệu thực theo nguồn quan sát được.

### 5.3. Execution – thực hiện theo trình tự và điều kiện chờ

Một thủ tục tốt ghi:

1. Hành động nào được thực hiện, bằng UI/API/script nào.
2. Đầu vào và ID liên quan.
3. Trình tự có quan trọng không; có bước nào cần đồng thời?
4. Chờ điều kiện nào được coi là hoàn tất?
5. Khi timeout, retry hay lỗi phụ thuộc thì ghi trạng thái ra sao?

Tránh dùng thời gian chờ cố định như sleep(5) nếu có thể chờ **điều kiện nghiệp vụ**: đơn chuyển sang PAID, message được xử lý, bản ghi tồn tại hoặc trạng thái upload hoàn tất. Nếu vẫn cần timeout, phải xác định thời hạn dựa trên mục tiêu/đặc điểm hệ thống và ghi actual.

### 5.4. Observation – thu bằng chứng ở đúng điểm

Không phải lúc nào response đầu tiên cũng là trạng thái cuối. Chọn điểm đo phù hợp:

| Câu hỏi | Nguồn quan sát |
| --- | --- |
| API có nhận yêu cầu không? | HTTP response, mã lỗi, request ID |
| Đơn có được tạo không? | Order ID và bản ghi từ nguồn dữ liệu có thẩm quyền |
| Thanh toán có được ghi nhận không? | Giao dịch sandbox, payment reference, trạng thái đơn |
| Tồn kho có giảm đúng không? | Số lượng trước/sau và log cập nhật |
| Thông báo có được gửi không? | Hàng đợi/notification sandbox và trạng thái delivery |
| Người dùng hiểu kết quả không? | Quan sát tác vụ, lời giải thích và hành vi tiếp theo |

Evidence nên có timestamp, build, môi trường, test case ID và correlation/request ID. Che dữ liệu nhạy cảm; chỉ lưu những gì cần để xác minh.

### 5.5. Verdict và teardown

Sau khi so actual với expected:

- **PASS:** mọi tiêu chí bắt buộc của ca khớp trong điều kiện hợp lệ.
- **FAIL:** có sai lệch đã xác minh so với oracle.
- **BLOCKED:** không thể thực thi/kết thúc vì thiếu điều kiện hoặc phụ thuộc.
- **INCONCLUSIVE:** có dữ liệu nhưng chưa đủ oracle/evidence để kết luận.

Sau verdict, thực hiện cleanup theo procedure; nếu cleanup thất bại, ghi lại vì nó có thể làm nhiễu các lần chạy sau. Không gắn PASS chỉ vì thao tác hoàn tất mà không so sánh expected/actual.

## 6. Môi trường kiểm thử: kiểm soát nơi test chạy

**Môi trường kiểm thử** gồm hạ tầng, hệ điều hành, runtime, database, dịch vụ, mạng, cấu hình, tài khoản, chứng thư, thiết bị và dữ liệu nền. Kết quả chỉ có thể diễn giải trong **môi trường đã ghi nhận**.

### 6.1. Các môi trường thường gặp

| Môi trường | Mục đích điển hình | Điểm cần kiểm soát |
| --- | --- | --- |
| **Local/developer** | Phát triển, debug, unit/component test | Khác biệt máy cá nhân, mock, phiên bản runtime |
| **CI/ephemeral test** | Chạy tự động mỗi commit/PR, tạo môi trường tạm | Khởi tạo nhanh, cô lập, seed, cleanup |
| **Integration/test** | Kiểm tra giao tiếp giữa các dịch vụ | Hợp đồng, endpoint, dữ liệu chia sẻ, phụ thuộc |
| **Staging/pre-production** | Mô phỏng gần cấu hình phát hành, UAT/smoke | Tính tương đồng, bảo mật, dữ liệu giả, quyền và rollout |
| **Production** | Hệ thống phục vụ người dùng thật | Chỉ kiểm tra/quan sát theo chính sách an toàn; không mặc định dùng làm test bed |

Tên môi trường khác nhau giữa tổ chức. Có nơi dùng QA, SIT, UAT, PREPROD; cần ghi **mục đích và cấu hình thực** thay vì chỉ dựa vào tên.

### 6.2. Mức độ tương đồng với production

Staging càng gần production về phiên bản, kiến trúc, cấu hình, mạng và phụ thuộc thì bằng chứng tích hợp/hiệu năng thường càng có giá trị. Tuy nhiên, staging không nhất thiết phải chứa dữ liệu production hoặc mọi tài nguyên có cùng quy mô. Cần chọn mức tương đồng theo rủi ro:

- Test logic: môi trường nhỏ, nhanh và cô lập có thể đủ.
- Test tích hợp: cần các hợp đồng và hành vi phụ thuộc đại diện.
- Test hiệu năng: cấu hình tải, tài nguyên, dữ liệu và mạng phải đủ gần mục tiêu để diễn giải.
- Test bảo mật: ranh giới tin cậy, quyền và cấu hình cần phản ánh kiến trúc thật; chỉ thử mock có thể bỏ sót vấn đề.
- Validation người dùng: thiết bị, cách dùng và bối cảnh phải đại diện cho câu hỏi cần phục vụ.

Một staging khác production không làm kết quả vô dụng, nhưng phải nêu rõ **điều gì được xác nhận và điều gì chưa thể suy ra**.

### 6.3. Cấu hình phải được quản lý như một phần của sản phẩm

Những giá trị thường gây sai lệch:

- Base URL, endpoint và tài khoản của dịch vụ phụ thuộc.
- Timeout, retry, giới hạn payload và concurrency.
- Feature flag, tenant, locale, timezone và đơn vị đo.
- Quyền database, storage bucket, queue và service account.
- Chế độ sandbox/production của thanh toán, email, SMS hoặc vận chuyển.
- Phiên bản schema, migration và thư viện runtime.

Nên quản lý cấu hình bằng nguồn có version, schema validation và quy trình review; ghi lại phiên bản cấu hình khi chạy test. **Không ghi secret trực tiếp vào tài liệu, source code hoặc log**; dùng secret manager/biến môi trường theo cơ chế được tổ chức phê duyệt. Chỉ cấp quyền tối thiểu cần cho phép thử.

Ví dụ cấu hình phi bí mật:

~~~yaml
environment: integration
services:
  order_api: https://order-api.test.invalid
  payment_mode: SANDBOX
  notification_mode: STUB
timeouts:
  request_seconds: 10
  async_completion_seconds: 60
features:
  new_checkout: true
~~~

Các endpoint .invalid là địa chỉ giữ chỗ minh họa, không phải dịch vụ thật. Không lưu URL/credential nội bộ vào tài liệu dùng chung nếu không được phép. Giá trị timeout phải được thống nhất theo mục tiêu test, không sao chép mù quáng giữa mọi môi trường.

### 6.4. Kiểm soát phiên bản và tính nhất quán

Để tái hiện một kết quả, nên ghi:

- commit/build/image tag hoặc release identifier;
- phiên bản database schema và migration;
- phiên bản công cụ, browser/driver hoặc runtime khi có ảnh hưởng;
- cấu hình/feature flag đã áp dụng (không gồm secret);
- phiên bản dữ liệu fixture/generator;
- phụ thuộc thật hay mock/stub, cùng phiên bản hợp đồng;
- thời điểm chạy và trạng thái môi trường.

Nếu hai node chạy cấu hình khác nhau, lỗi có thể chỉ xuất hiện ở một phần request. Cần kiểm tra **configuration drift** và rollout status thay vì chỉ xem một node.

### 6.5. Cô lập môi trường và tác động ngoài ý muốn

Môi trường dùng chung dễ bị ảnh hưởng bởi test khác hoặc người phát triển:

- Hai test cùng sửa tồn kho của một sản phẩm.
- Một test xóa tài khoản mà test khác đang dùng.
- Queue còn message cũ.
- Job nền tiếp tục chạy sau khi test đã kết thúc.
- Dịch vụ thanh toán bị trỏ nhầm sang hệ thống thật.

Giải pháp gồm namespace riêng, dữ liệu theo run ID, reset có kiểm soát, sandbox cho dịch vụ ngoài, quota và quyền tối thiểu. Nếu không thể cô lập, procedure phải ghi thứ tự, cửa sổ chạy và phối hợp với người quản lý môi trường.

## 7. Chọn và quản lý công cụ kiểm thử

Công cụ là phương tiện tạo và thu bằng chứng, không phải mục tiêu tự thân. Chọn công cụ dựa trên **câu hỏi kiểm thử, loại đối tượng, khả năng tích hợp và chi phí vận hành**.

### 7.1. Nhóm công cụ và công việc phù hợp

| Nhóm công cụ | Công việc | Ví dụ khả năng cần có |
| --- | --- | --- |
| **Test management** | Quản lý test condition, case, run, defect và truy vết | ID ổn định, lịch sử, liên kết requirement/risk |
| **API client/HTTP tool** | Gửi request, kiểm tra response, auth và hợp đồng | Collection có version, environment variable, lưu evidence |
| **UI automation** | Thực thi hành trình giao diện lặp lại | Locator ổn định, đồng bộ theo điều kiện, screenshot/trace |
| **Unit/integration framework** | Tạo fixture, assertion, mock và test lifecycle | Setup/teardown, parallelization, báo cáo |
| **Data generation/seed tools** | Tạo dữ liệu hợp lệ, biên và quan hệ phức tạp | Seed xác định, schema-aware, cleanup |
| **Database/queue inspector** | Kiểm tra trạng thái và message | Quyền đọc phù hợp, query có giới hạn, che dữ liệu |
| **Mock/service virtualization** | Mô phỏng phụ thuộc hoặc tình huống khó tái hiện | Response có thể cấu hình, lỗi/timeout có kiểm soát |
| **Performance/load tools** | Tạo tải, đo latency và throughput | Mô hình tải, percentile, resource metrics |
| **Security tools** | Phân tích tĩnh, dependency, dynamic/security checks | Báo cáo có thể xử lý, phạm vi rõ |
| **CI/CD and observability** | Tự động chạy, lưu artifact, log, metric, trace | Gắn kết quả với commit/build và cảnh báo |

Tên sản phẩm cụ thể có thể thay đổi. Hãy ưu tiên khả năng, tính phù hợp với kiến trúc, giấy phép, bảo mật, hỗ trợ và năng lực đội ngũ.

### 7.2. Tiêu chí chọn công cụ

1. **Phù hợp mục tiêu:** công cụ có đo được điều cần kiểm không?
2. **Độ tin cậy:** kết quả có ổn định, minh bạch và tái hiện được không?
3. **Tích hợp:** có thể dùng trong CI, test management, hệ thống log và quy trình issue không?
4. **Bảo mật/quyền:** lưu credential, dữ liệu, log và artifact như thế nào? Có đáp ứng chính sách?
5. **Khả năng bảo trì:** script, selector, fixture và report có dễ cập nhật khi sản phẩm thay đổi?
6. **Chi phí tổng thể:** license, hạ tầng, thời gian học, bảo trì, thời gian chạy và xử lý flaky.
7. **Khả năng mở rộng và cộng tác:** chạy song song, phân quyền, lịch sử, chia sẻ evidence.

Không nên chọn công cụ chỉ vì phổ biến hoặc có nhiều tính năng. Một API client đơn giản có thể phù hợp cho phép kiểm tra hợp đồng thủ công; một hệ thống automation lớn có thể không đáng đầu tư cho một tác vụ hiếm và thay đổi liên tục.

### 7.3. Mock, stub và service virtualization

Mô phỏng phụ thuộc giúp kiểm tra những tình huống khó điều khiển:

- Cổng thanh toán trả thành công, từ chối, timeout hoặc mất response.
- Dịch vụ giao hàng trả phí thay đổi hoặc không hỗ trợ vùng.
- Email/SMS được gửi vào sink giả thay vì tới người thật.
- Kho lưu trữ trả lỗi trong khi đang ghi.

Nhưng mock có giới hạn: nó có thể phản hồi đúng kịch bản đã cấu hình trong khi dịch vụ thật có hợp đồng, timeout hoặc lỗi khác. Vì vậy:

- Dùng mock cho unit và kiểm soát lỗi có chủ đích.
- Dùng contract test để kiểm tra giao diện giữa thành phần.
- Dùng integration với phụ thuộc thật/sandbox ở các rủi ro cần xác minh.
- Ghi rõ trong report đâu là mô phỏng và đâu là tích hợp thật.

Không nên kết luận “thanh toán production hoạt động” chỉ từ test chạy với một mock trả SUCCESS.

### 7.4. Quản lý phiên bản công cụ và script

Driver trình duyệt, runtime, thư viện assertion hoặc plugin có thể thay đổi hành vi. Nên:

- Khóa phiên bản phụ thuộc phù hợp trong môi trường CI.
- Review thay đổi script như code sản phẩm.
- Có owner cho bộ test, fixture và công cụ dùng chung.
- Lưu report/artifact gắn với commit/build.
- Cập nhật theo kế hoạch; không nâng cấp tùy tiện giữa một đợt regression cần tái hiện.
- Theo dõi test flaky và thời gian chạy để cải thiện độ tin cậy.

## 8. Readiness: xác nhận mọi thứ sẵn sàng trước khi chạy

Một thủ tục tốt nên có **readiness check** để phân biệt vấn đề sản phẩm với vấn đề setup.

### 8.1. Checklist sẵn sàng

| Nhóm | Câu hỏi xác nhận | Nếu không đạt |
| --- | --- | --- |
| **Phạm vi** | Test item, build và test case có đúng mục tiêu? | Làm rõ phạm vi/version |
| **Oracle** | Expected có nguồn, phiên bản và người xác nhận? | BLOCKED/INCONCLUSIVE; làm rõ trước |
| **Dữ liệu** | Fixture đúng, quan hệ đầy đủ, không bị test khác sửa? | Tạo lại hoặc cô lập |
| **Quyền** | Tài khoản có quyền đúng, không quá rộng? | Cấp quyền tối thiểu theo quy trình |
| **Môi trường** | Endpoint, database, queue, storage và phụ thuộc đúng? | Sửa readiness hoặc dừng |
| **Cấu hình** | Feature flag, timezone, timeout, sandbox mode đúng? | Xác minh và ghi lại config |
| **Công cụ** | Phiên bản driver/framework tương thích? | Khôi phục toolchain đã định |
| **Quan sát** | Có request ID, log, trace và nơi lưu evidence? | Bật cơ chế theo quy định trước khi chạy |
| **An toàn** | Không gọi nhầm production, không dùng dữ liệu nhạy cảm trái phép? | Dừng cho tới khi được kiểm soát |
| **Cleanup** | Có cách dọn fixture, message, tệp và tài nguyên? | Bổ sung teardown hoặc owner |

### 8.2. Phân biệt môi trường chưa sẵn sàng với sản phẩm bị lỗi

Ví dụ API đăng nhập trả lỗi 503 vì database test đang dừng. Nếu ca đang kiểm tra tính toán giảm giá, nó **chưa được chạy hợp lệ**; thường là BLOCKED do môi trường. Nếu database hoạt động nhưng API vẫn trả sai dữ liệu theo hợp đồng, đó có thể là FAIL.

Tuy nhiên, nếu mục tiêu kiểm thử chính là **khả năng chịu lỗi khi database ngừng**, 503 có thể là actual cần đánh giá. Trạng thái không phụ thuộc chỉ vào mã phản hồi; nó phụ thuộc **mục tiêu test, điều kiện dự kiến và oracle**.

### 8.3. Một preflight tự động ở mức khái niệm

~~~text
assert build.version == expected_build
assert environment.name == "integration"
assert payment.mode == "SANDBOX"
assert test_database.is_reachable()
assert test_storage.is_reachable()
assert fixture.customer.status == "ACTIVE"
assert fixture.product.available_quantity == 5
assert evidence_sink.is_ready()
assert cleanup_handler.is_configured()
~~~

Đây là mã giả để diễn tả ý tưởng, không phải script thực thi. Preflight không được in secret hoặc đọc dữ liệu vượt quyền. Nếu một assertion setup thất bại, cần báo rõ **điều kiện nào chưa sẵn sàng** để người phụ trách xử lý.

## 9. Ví dụ xuyên suốt: chuẩn bị kiểm thử luồng đặt hàng và thanh toán sandbox

Giả sử hệ thống bán hàng có luồng:

1. Khách hàng chọn sản phẩm và số lượng.
2. Hệ thống kiểm tra tồn kho, giá và khuyến mãi.
3. Khách xác nhận đơn.
4. Dịch vụ thanh toán sandbox xử lý giao dịch.
5. Hệ thống cập nhật trạng thái đơn và tồn kho.

Nhóm muốn kiểm chứng các rủi ro: **bán vượt tồn**, **tính sai tổng tiền**, **đơn báo đã thanh toán khi chưa có giao dịch**, **retry gây thu tiền trùng**.

### 9.1. Căn cứ và dữ liệu cần chuẩn bị

Giả sử quy tắc minh họa:

- Sản phẩm P-100 có giá **125.000 VND** và tồn kho **5**.
- Mỗi đơn không đặt số lượng lớn hơn tồn khả dụng.
- Phí vận chuyển cố định **20.000 VND** cho vùng giao thử.
- Mã SAVE10 giảm 10% tiền hàng, tối đa **50.000 VND**; phí giao không giảm.
- Chỉ cập nhật đơn sang PAID khi sandbox xác nhận giao dịch thành công.
- Gửi lại cùng yêu cầu thanh toán theo khóa idempotency hợp lệ không tạo thêm giao dịch thu thành công.

Đây là quy tắc phục vụ ví dụ. Hệ thống thật cần xác nhận chính sách làm tròn, thời điểm giữ/giảm tồn, cách giải phóng tồn khi thanh toán thất bại và mã lỗi trước khi viết expected chi tiết.

Fixture cơ bản:

| Entity | Dữ liệu | Trạng thái cần xác minh |
| --- | --- | --- |
| Customer | C-TEST-01 | ACTIVE, có quyền đặt |
| Product | P-100, 125.000 VND | ACTIVE, available_quantity = 5 |
| Promotion | SAVE10 | ACTIVE, còn hiệu lực, đúng vùng áp dụng |
| Address | ADDR-TEST-01 | Thuộc vùng giao thử, không chứa dữ liệu cá nhân thật |
| Payment | Sandbox account/reference | Chỉ gọi môi trường giả lập |
| Order | Chưa tồn tại cho run ID | Không có đơn cũ gây nhiễu |

### 9.2. Ma trận test data theo tình huống

| Test ID | Điều kiện dữ liệu | Mục tiêu |
| --- | --- | --- |
| TC-ORD-01 | Số lượng 1, tồn 5, không mã | Đơn cơ bản và tổng tiền |
| TC-ORD-02 | Số lượng 5, tồn 5 | Đặt đúng lượng tồn cuối |
| TC-ORD-03 | Số lượng 6, tồn 5 | Từ chối vượt tồn, không âm kho |
| TC-ORD-04 | Số lượng 2, SAVE10 hợp lệ | Giảm đúng 10% tiền hàng, không giảm phí |
| TC-ORD-05 | SAVE10 hết hạn | Không áp mã theo quy tắc |
| TC-ORD-06 | Sandbox từ chối thanh toán | Không chuyển đơn sang PAID |
| TC-ORD-07 | Sandbox xử lý thành công nhưng response bị mất, client retry cùng khóa | Không tạo giao dịch thu trùng |
| TC-ORD-08 | Dịch vụ kho timeout sau khi xác nhận đơn | Kiểm tra trạng thái và khả năng phục hồi theo hợp đồng |

TC-ORD-08 cần làm rõ thiết kế giao dịch và chính sách giữ tồn. Không tự kết luận tồn phải giảm hay được hoàn ngay nếu quy tắc nghiệp vụ chưa chốt.

### 9.3. Tính expected độc lập

Với TC-ORD-04: số lượng 2, giá 125.000 VND mỗi sản phẩm:

~~~text
goods_total = 2 × 125.000 = 250.000 VND
discount = min(10% × 250.000, 50.000) = 25.000 VND
shipping = 20.000 VND
expected_total = 250.000 - 25.000 + 20.000 = 245.000 VND
~~~

Expected cần được tính từ quy tắc đã duyệt, không gọi lại chính hàm tính tiền của sản phẩm để lấy kết quả mong đợi. Nếu có quy tắc làm tròn, phải áp dụng độc lập và ghi rõ.

### 9.4. Môi trường và công cụ

| Thành phần | Chuẩn bị | Kiểm tra sẵn sàng |
| --- | --- | --- |
| Order API | Build được chỉ định, endpoint integration | Health/readiness và version |
| Inventory service | Database test, fixture tồn kho | Query được P-100 và tồn đúng 5 |
| Pricing/promotion | Bảng giá và mã thử | Giá/mã đúng, thời hạn và vùng |
| Payment gateway | Sandbox, credential được cấp theo quy trình | Xác minh mode SANDBOX, không phải production |
| Shipping | Mock hoặc sandbox vùng giao | Trả phí đúng 20.000 VND theo fixture |
| Database/queue | Schema/migration tương thích | Kết nối, trạng thái queue, log/trace |
| Test tools | API client/framework, data factory, report | Phiên bản cố định, evidence sink hoạt động |

### 9.5. Procedure minh họa cho TC-ORD-07

**Mục tiêu:** xác minh retry cùng khóa không tạo giao dịch thanh toán thu thành công thứ hai.

1. Tạo namespace/test run riêng; chuẩn bị khách hàng C-TEST-01, giỏ hợp lệ, tồn kho và địa chỉ thử.
2. Xác minh thanh toán ở chế độ sandbox, khóa idempotency mới, không có order/payment record trước đó cho run ID.
3. Gửi yêu cầu đặt hàng/thanh toán theo hợp đồng; dùng cơ chế sandbox có thể mô phỏng xử lý thành công nhưng làm mất response phía client.
4. Gửi lại cùng yêu cầu với **cùng khóa idempotency và cùng payload** theo hợp đồng.
5. Chờ trạng thái giao dịch cuối; quan sát response của cả hai lần, payment reference, order ID, số giao dịch thu thành công và trạng thái đơn.
6. So với oracle: cùng ý định thanh toán chỉ có một giao dịch thu thành công; đơn và payment reference nhất quán theo hợp đồng.
7. Lưu evidence có request ID, timestamp, build và cấu hình sandbox; che token/credential.
8. Cleanup order, payment sandbox, fixture và dữ liệu liên quan theo API/quy trình được phép.

Nếu sandbox không hỗ trợ mô phỏng “đã xử lý nhưng response thất lạc”, ca **BLOCKED hoặc INCONCLUSIVE** tùy phần nào đã thực hiện và bằng chứng còn thiếu. Không được kết luận retry an toàn chỉ vì gửi hai request liên tiếp đều nhận success.

### 9.6. Điều tra khi kết quả sai

Nếu đơn ở PAID nhưng không có payment reference, kiểm tra:

- Mode sandbox và endpoint có đúng không?
- Response của gateway có thực sự báo thành công?
- Correlation ID có nối được request, order và payment không?
- Có một giao dịch được tạo nhưng query quan sát chưa cập nhật do eventual consistency?
- Test fixture có dùng nhầm order cũ?
- Expected có phản ánh đúng hợp đồng thời điểm cập nhật trạng thái không?

Không kết luận “payment service lỗi” chỉ từ UI. Hãy thu bằng chứng theo các ranh giới và xác minh nguồn dữ liệu có thẩm quyền.

## 10. Chuẩn bị cho các loại kiểm thử khác nhau

Mỗi loại kiểm thử đòi hỏi dữ liệu, công cụ và môi trường khác nhau.

| Loại/cấp độ | Dữ liệu | Công cụ | Môi trường |
| --- | --- | --- | --- |
| **Unit** | Input nhỏ, biên, dữ liệu giả | Unit framework, assertion, clock mock | Local/CI, cô lập |
| **Component** | Fixture theo schema của component | Component harness, stub | Môi trường nhẹ với phụ thuộc kiểm soát |
| **API/contract** | Payload hợp lệ/không hợp lệ, token/vai trò thử | API client, schema/contract checker | Integration/test endpoint |
| **Integration** | Bản ghi liên quan, trạng thái giữa dịch vụ | Test framework, DB/queue inspector, virtualization | Các dịch vụ thật hoặc sandbox cần thiết |
| **System/E2E** | Tài khoản, dữ liệu nghiệp vụ, luồng đầu cuối | Browser/mobile automation, API, observability | Staging/pre-production gần thực tế |
| **Performance** | Dữ liệu quy mô và phân phối đại diện | Load generator, profiler, monitoring | Hạ tầng có cấu hình/tải đủ ý nghĩa |
| **Security** | Vai trò, dữ liệu nhạy cảm giả, input tấn công an toàn | Static/dynamic scanner, proxy, manual tools | Môi trường được phép, ranh giới rõ |
| **Usability/validation** | Tài khoản và nhiệm vụ gần bối cảnh người dùng | Prototype, recording/observation theo đồng ý | Lab, mô phỏng hoặc bối cảnh thật có kiểm soát |
| **Recovery/resilience** | Trạng thái trước lỗi, snapshot và dữ liệu phục hồi | Fault injection, log/trace, backup tools | Môi trường cô lập, có khả năng rollback |

Không nên dùng cùng một bộ dữ liệu hoặc môi trường cho mọi test. Ví dụ dữ liệu nhỏ và xác định tốt cho unit test; dữ liệu lớn, có phân phối gần thực tế cho performance; tài khoản hai vai trò cho security; người tham gia phù hợp và nhiệm vụ thực cho validation.

## 11. Xử lý sự cố chuẩn bị và các trạng thái bất thường

### 11.1. Dữ liệu fixture sai

**Dấu hiệu:** expected nói tồn kho 5 nhưng query cho thấy 4; test thất bại không ổn định giữa các lần chạy.

**Xử lý:**

1. Dừng phán định sản phẩm cho ca đó.
2. Xác minh fixture, nguồn seed, quan hệ bản ghi và run ID.
3. Tạo lại trạng thái độc lập, ghi actual setup.
4. Chạy lại theo procedure; lưu cả sự kiện setup sai nếu nó ảnh hưởng đánh giá.

### 11.2. Môi trường không ổn định

**Dấu hiệu:** API lúc truy cập được lúc không, queue xử lý trễ, database restart, một node có cấu hình khác.

**Xử lý:** ghi thời gian, build, node, request ID và trạng thái phụ thuộc; xác minh readiness/health; phân biệt lỗi hạ tầng với failure của sản phẩm theo mục tiêu test. Không tự tăng timeout vô hạn để làm test xanh.

### 11.3. Công cụ hoặc script sai

**Dấu hiệu:** assertion đọc nhầm trường, browser driver không tương thích, script cleanup xóa nhầm fixture, mock khác hợp đồng.

**Xử lý:** kiểm tra phiên bản toolchain, log, input thực, expected độc lập và hành vi setup/teardown. Test script cũng là phần mềm cần review và bảo trì.

### 11.4. Dịch vụ bên ngoài không sẵn sàng

**Dấu hiệu:** sandbox thanh toán hoặc API giao hàng bảo trì.

**Xử lý:** nếu phụ thuộc thật là đối tượng kiểm tra, ghi BLOCKED và làm theo kế hoạch khôi phục; nếu mục tiêu là logic nội bộ, có thể dùng virtualization đã được phê duyệt nhưng phải nêu rõ giới hạn bằng chứng. Không đổi một ca integration thành unit mà không cập nhật phạm vi báo cáo.

### 11.5. Dữ liệu hoặc cấu hình nhạy cảm bị lộ

Nếu phát hiện log, screenshot hoặc fixture chứa secret/dữ liệu cá nhân:

- Ngừng chia sẻ artifact và xử lý theo quy trình sự cố dữ liệu của tổ chức.
- Hạn chế truy cập, lưu dấu vết và thông báo đúng người phụ trách.
- Thay/thu hồi secret nếu cần theo chính sách.
- Làm sạch bản sao ở nơi được phép và sửa pipeline để không lặp lại.

Không đưa nội dung nhạy cảm vào bug report công khai hoặc gửi qua kênh không được phê duyệt.

## 12. Ghi nhận bằng chứng và bảo đảm khả năng tái hiện

Một kết quả kiểm thử chỉ có giá trị khi người khác hiểu **đã chạy cái gì, ở đâu, với dữ liệu nào và quan sát gì**.

### 12.1. Metadata tối thiểu của test run

| Trường | Ý nghĩa |
| --- | --- |
| Test run ID / test case ID | Định danh lần chạy và ca |
| Build/commit/version | Mã sản phẩm đã được kiểm tra |
| Environment/config version | Nơi chạy và cấu hình không bí mật |
| Test data fixture/seed version | Bộ dữ liệu và cách tạo |
| Tool/framework version | Phiên bản công cụ có ảnh hưởng |
| Start/end timestamp và timezone | Thời điểm thực thi |
| Actor/role | Tài khoản/role thử, không lưu password/token |
| Request/correlation/order ID | Liên kết các tầng dữ liệu/log |
| Expected/actual/verdict | Căn cứ và kết quả |
| Evidence reference | Log, trace, response, ảnh hoặc artifact đã bảo vệ |
| Cleanup status | Dữ liệu/tài nguyên đã được dọn chưa |

### 12.2. Một mẫu báo cáo ngắn

~~~text
Test run: RUN-2026-ORD-007
Case: TC-ORD-07 – retry thanh toán cùng idempotency key
Build: B-2026.12.14
Environment: integration, payment SANDBOX
Fixture: checkout-stock-boundary v1, namespace RUN-2026-ORD-007
Tool: API test framework version đã khóa trong pipeline
Precondition: customer ACTIVE, cart hợp lệ, chưa có order/payment
Action: gửi request; mô phỏng mất response; gửi lại cùng key/payload
Expected: một giao dịch thu thành công và một trạng thái đơn nhất quán
Actual: ghi response, payment reference, order ID và trạng thái cuối
Verdict: PASS / FAIL / BLOCKED / INCONCLUSIVE
Evidence: request IDs, trace, bản ghi sandbox đã che dữ liệu nhạy cảm
Cleanup: hoàn tất / chưa hoàn tất, owner và lý do
~~~

Mẫu trên không thay thế bug report. Nếu FAIL, tạo issue có bước tái hiện, expected/actual, mức tác động và evidence; nếu BLOCKED, ghi điều kiện thiếu và người phụ trách khôi phục.

## 13. Liên hệ với quy trình kiểm thử và quản lý rủi ro

Chuẩn bị không phải một hoạt động diễn ra một lần rồi kết thúc. Khi yêu cầu, build, schema hoặc rủi ro thay đổi, dữ liệu, procedure, tool và environment có thể cần cập nhật.

### 13.1. Chu trình chuẩn bị và thực thi

~~~mermaid
flowchart TD
    A["Đọc test basis, case và risk"] --> B["Thiết kế fixture/dữ liệu"]
    B --> C["Chọn procedure và tool"]
    C --> D["Dựng, cấu hình môi trường"]
    D --> E["Preflight và xác minh setup"]
    E --> F{"Sẵn sàng?"}
    F -- "Không" --> G["Khắc phục hoặc ghi BLOCKED"]
    G --> D
    F -- "Có" --> H["Execute và quan sát"]
    H --> I["Đánh giá actual với expected"]
    I --> J["Lưu evidence, report defect/risk"]
    J --> K["Teardown, reset, cập nhật fixture"]
~~~

### 13.2. Ưu tiên chuẩn bị theo rủi ro

| Rủi ro | Chuẩn bị cần ưu tiên | Bằng chứng cần bảo đảm |
| --- | --- | --- |
| Thu tiền trùng | Khóa idempotency, sandbox có khả năng mô phỏng response mất, trạng thái giao dịch | Payment reference, số giao dịch thu thành công, order state |
| Bán vượt tồn | Fixture tồn kho sát biên, hai yêu cầu đồng thời, DB/transaction quan sát được | Tồn trước/sau, số đơn được xác nhận |
| Lộ dữ liệu | Hai tài khoản khác chủ sở hữu, token/role đúng, API trực tiếp | Response không chứa dữ liệu trái quyền |
| Sai tổng tiền | Giá, phí, thuế, khuyến mãi và oracle độc lập | Các thành phần tổng tiền, đơn đã lưu |
| Lỗi cấu hình | Build/config version, endpoint, feature flag và timezone | Giá trị cấu hình hiệu lực, node và thời điểm |
| Không dùng được trong bối cảnh thực | Thiết bị, mạng, nhóm người dùng và tác vụ đại diện | Kết quả nhiệm vụ, phản hồi, giới hạn mẫu |

Với rủi ro tác động nghiêm trọng, chuẩn bị dữ liệu và công cụ có thể tốn công hơn nhưng cần thiết để có bằng chứng đủ mạnh. Không nên giảm chất lượng bằng cách bỏ fixture, dùng dữ liệu sai hoặc chạy trong môi trường không phù hợp chỉ để đạt số lượng test.

### 13.3. Khi yêu cầu thay đổi

Ví dụ giới hạn tồn kho hoặc cách tính phí thay đổi:

- Xác định fixture, generator và expected bị ảnh hưởng.
- Tìm các test case/procedure dùng dữ liệu cũ.
- Cập nhật version và ghi rõ baseline mới.
- Tái chạy các ca rủi ro liên quan; không sửa kết quả lịch sử.
- Xác minh môi trường và schema tương thích với build mới.

Truy vết yêu cầu → condition → case → procedure → fixture/tool/environment giúp phân tích tác động nhanh hơn khi có thay đổi.

## 14. Checklist thực hành trước khi chạy một test cycle

### Dữ liệu

- [ ] Dữ liệu có xuất phát từ test condition, case và rủi ro cụ thể?
- [ ] Có đủ phân hoạch, biên, trường hợp âm, trạng thái và quan hệ cần thiết?
- [ ] Fixture có thể tái tạo, được version và xác minh trước khi chạy?
- [ ] Dữ liệu cá nhân/nhạy cảm được xử lý theo quyền và chính sách?
- [ ] Các ca song song được cô lập, không dùng chung tài nguyên gây nhiễu?
- [ ] Có cleanup, reset và xử lý dữ liệu sót khi test bị hủy?

### Thủ tục

- [ ] Có preflight, setup, execution, observation, verdict và teardown?
- [ ] Thứ tự, điểm đồng bộ, timeout và điều kiện hoàn tất rõ?
- [ ] Khi setup/phụ thuộc lỗi, biết ghi BLOCKED hay INCONCLUSIVE?
- [ ] Bằng chứng có ID, timestamp và nguồn quan sát phù hợp?

### Công cụ

- [ ] Công cụ phù hợp mục tiêu, phiên bản được kiểm soát?
- [ ] Script/fixture được review và có owner?
- [ ] Mock/stub được ghi rõ; các rủi ro cần phụ thuộc thật có bài test tương ứng?
- [ ] Credential và artifact được bảo vệ?

### Môi trường

- [ ] Build, schema, endpoint, timezone, feature flag và cấu hình đúng?
- [ ] Không trỏ nhầm production; thanh toán/email/SMS ở sandbox hoặc sink phù hợp?
- [ ] Phụ thuộc, database, queue, storage và observability sẵn sàng?
- [ ] Khác biệt với production được ghi rõ để giới hạn kết luận?
- [ ] Có cơ chế cô lập, rollback và người phụ trách khi môi trường bất thường?

### Kết quả và rủi ro

- [ ] Expected được xác định từ oracle đáng tin trước khi chạy?
- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE được dùng đúng?
- [ ] Có evidence để tái hiện và điều tra?
- [ ] Rủi ro ưu tiên cao chưa kiểm tra được công khai?
- [ ] Teardown hoàn tất hoặc có owner xử lý?

## 15. Bài tập thực hành: chuẩn bị kiểm thử hoàn tiền đơn hàng

Một hệ thống bán hàng có tính năng hoàn tiền cho đơn đã thanh toán. Quy tắc nghiệp vụ giả định:

- Chỉ đơn PAID mới được yêu cầu hoàn.
- Không hoàn vượt số tiền thực đã thanh toán trừ đi số tiền đã hoàn trước đó.
- Mỗi yêu cầu hoàn có refund ID riêng.
- Khi nhà cung cấp thanh toán xác nhận hoàn thành, hệ thống cập nhật số tiền đã hoàn; khi nhà cung cấp từ chối, không được tăng số tiền đã hoàn.
- Gửi lại cùng yêu cầu theo idempotency key hợp lệ không tạo khoản hoàn trùng.

Nhóm cần kiểm thử các rủi ro: hoàn vượt tiền, hoàn trùng sau timeout, đơn chưa thanh toán vẫn được hoàn, và trạng thái UI khác dữ liệu thực.

### Yêu cầu

1. Liệt kê dữ liệu và trạng thái cần chuẩn bị cho một ca hoàn thành công và một ca nhà cung cấp từ chối.
2. Đề xuất ít nhất bốn test condition.
3. Chọn chiến lược tạo dữ liệu và giải thích vì sao không nên dùng dữ liệu production trực tiếp.
4. Nêu công cụ và môi trường phù hợp để kiểm tra retry sau timeout.
5. Viết các bước preflight/setup/execute/observe/teardown cho một ca.
6. Nếu sandbox không thể mô phỏng “đã hoàn nhưng response bị mất”, nên kết luận thế nào?

### Lời giải định hướng

**1. Dữ liệu:**

- Đơn O-TEST-01 có trạng thái PAID, tổng đã thanh toán 500.000 VND, chưa hoàn.
- Đơn O-TEST-02 có trạng thái PAID, đã hoàn trước 200.000 VND trên tổng 500.000 VND.
- Đơn O-TEST-03 có trạng thái CREATED/UNPAID.
- Tài khoản nhân viên có quyền hoàn và tài khoản không có quyền.
- Payment sandbox có thể trả SUCCESS, DECLINED, TIMEOUT; cần khả năng mô phỏng response thất lạc nếu test retry.
- Fixture ID/seed riêng cho từng test run, không chứa dữ liệu khách hàng thật.

**2. Test condition:**

| ID | Điều kiện |
| --- | --- |
| CT-REF-01 | Chỉ đơn đã PAID mới đủ điều kiện hoàn |
| CT-REF-02 | Tổng số tiền hoàn không vượt số tiền đã thanh toán |
| CT-REF-03 | Nhà cung cấp từ chối thì số tiền đã hoàn không tăng |
| CT-REF-04 | Retry cùng idempotency key không tạo khoản hoàn trùng |
| CT-REF-05 | Trạng thái UI/API khớp với dữ liệu hoàn đã được xác nhận |

**3. Chiến lược dữ liệu:** ưu tiên synthetic fixture vì có thể tạo các số tiền và trạng thái biên chính xác, không đưa thông tin tài chính/cá nhân thật vào môi trường test. Nếu cần tái hiện sự cố production, sử dụng dữ liệu đã được xử lý theo quy trình được phê duyệt và đánh giá nguy cơ tái nhận diện.

**4. Công cụ/môi trường:** API test framework, payment sandbox có fault simulation, DB/transaction inspector chỉ đọc theo quyền, log/trace và test management. Môi trường integration phải có mode sandbox được xác minh, cấu hình idempotency đúng và dữ liệu cô lập.

**5. Procedure gợi ý:**

1. **Preflight:** xác minh build, endpoint, sandbox mode, credential theo secret manager, DB/queue và evidence sink.
2. **Setup:** tạo đơn PAID 500.000 VND, xác minh chưa có refund; tạo khóa idempotency và run ID riêng.
3. **Execute:** gửi yêu cầu hoàn 200.000 VND; cấu hình sandbox xử lý thành công nhưng làm mất response; gửi lại cùng key/payload.
4. **Observe:** chờ trạng thái cuối; đọc response, refund ID, payment reference và tổng đã hoàn từ nguồn có thẩm quyền; xác nhận chỉ một khoản hoàn.
5. **Verdict:** so expected với actual; FAIL nếu tạo hai khoản hoàn hoặc tổng vượt; BLOCKED nếu không tạo được điều kiện; INCONCLUSIVE nếu không thể xác minh trạng thái cuối.
6. **Teardown:** xóa fixture/refund sandbox theo cơ chế được phép, giữ evidence đã che thông tin nhạy cảm, xác nhận không còn tài nguyên thử.

**6. Nếu sandbox không mô phỏng được response thất lạc:** test retry đó chưa có bằng chứng cần thiết; ghi BLOCKED nếu không thể thực hiện hoặc INCONCLUSIVE nếu đã chạy một phần nhưng thiếu quan sát. Có thể dùng service virtualization đã được phê duyệt để kiểm tra logic client/API, nhưng phải ghi rõ nó **không thay thế** bằng chứng tích hợp với nhà cung cấp thật/sandbox. Không kết luận retry an toàn chỉ từ test từ chối hoặc test thành công thông thường.

## 16. Những sai lầm thường gặp khi chuẩn bị kiểm thử

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng một bộ dữ liệu chung cho mọi test | Nhiễu, xung đột và khó tái hiện | Fixture riêng, namespace/run ID, quản lý vòng đời |
| Chỉ kiểm tra seed script trả success | Dữ liệu thực có thể sai hoặc thiếu quan hệ | Xác minh trạng thái fixture trước test |
| Lấy dữ liệu production tùy tiện | Rủi ro riêng tư, bí mật và tuân thủ | Synthetic/masked data theo quy trình được phép |
| Chỉ dùng mock cho mọi tích hợp | Không phát hiện lệch hợp đồng hoặc lỗi dịch vụ thật | Kết hợp contract và integration thật/sandbox theo rủi ro |
| Không ghi build/cấu hình | Không tái hiện được lỗi theo phiên bản | Gắn metadata vào test run |
| Chờ cố định vài giây | Flaky hoặc đọc trạng thái quá sớm | Chờ điều kiện nghiệp vụ, timeout có căn cứ |
| Không cleanup | Dữ liệu cũ gây lỗi và tài nguyên tồn | Teardown idempotent, theo dõi cleanup |
| Dùng chung tài khoản giữa test song song | Quyền/trạng thái bị thay đổi chéo | Tài khoản/namespace riêng |
| Trỏ nhầm endpoint thật | Tác động ngoài ý muốn | Preflight xác minh sandbox, allowlist và quyền tối thiểu |
| Coi môi trường staging giống hệt production | Kết luận vượt quá bằng chứng | Ghi rõ khác biệt và phạm vi suy luận |
| Tăng timeout để làm test xanh | Che giấu lỗi hiệu năng hoặc phụ thuộc | Đối chiếu ngưỡng đã thống nhất, điều tra nguyên nhân |
| Ghi log toàn bộ payload/secret | Rò rỉ thông tin nhạy cảm | Redaction, quyền truy cập và lưu giữ có kiểm soát |

**Ghi nhớ:** chuẩn bị dữ liệu giúp tạo đúng tình huống; thủ tục giúp chạy có trình tự và lặp lại; công cụ giúp điều khiển và thu bằng chứng; môi trường tạo bối cảnh thực thi. Một test chỉ đáng tin khi **fixture đúng, oracle rõ, cấu hình được kiểm soát, phụ thuộc được hiểu, quan sát đủ mạnh và cleanup an toàn**. Nếu điều kiện chuẩn bị chưa đạt, hãy ghi đúng BLOCKED hoặc INCONCLUSIVE thay vì biến sự thiếu sẵn sàng thành PASS/FAIL giả.
