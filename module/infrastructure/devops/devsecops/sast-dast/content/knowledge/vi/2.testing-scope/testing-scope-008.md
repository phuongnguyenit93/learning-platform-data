# Xác định giới hạn của quét tự động đối với logic nghiệp vụ

## 1. Vì sao một ứng dụng “không có cảnh báo” vẫn có thể không an toàn?

Một hệ thống thương mại điện tử có thể vượt qua kiểm thử chức năng, không có cảnh báo SQL injection hay cross-site scripting (XSS) từ các công cụ quét, nhưng vẫn cho phép người mua sử dụng cùng một mã giảm giá nhiều lần. Một hệ thống đặt vé có thể kiểm tra dữ liệu đầu vào rất tốt nhưng cho phép hai người cùng giữ một ghế. Một API có xác thực hợp lệ vẫn có thể cho phép người dùng A sửa đơn hàng của người dùng B.

Những vấn đề này có điểm chung: ứng dụng xử lý request bằng mã nguồn hợp lệ và phản hồi HTTP có vẻ bình thường, nhưng **hành vi thực tế vi phạm quy tắc nghiệp vụ**.

Trong module **DEVSECOPS_SAST_DAST**, chúng ta dùng **SAST (Static Application Security Testing)** để tìm dấu hiệu lỗ hổng trong mã nguồn và **DAST (Dynamic Application Security Testing)** để kiểm tra ứng dụng đang chạy bằng các công cụ như **Semgrep, CodeQL và OWASP ZAP**. Tuy nhiên, mức độ an toàn của một quy trình nghiệp vụ còn phụ thuộc vào **ai** thực hiện, **lúc nào**, **theo thứ tự nào**, **trên tài nguyên của ai** và **trạng thái hệ thống trước/sau thao tác**. Đây là lý do cần xác định ranh giới của quét tự động.

### Sau bài này, người học có thể

1. Mô tả **lỗ hổng logic nghiệp vụ** và giải thích vì sao SAST/DAST tổng quát dễ bỏ sót.
2. Phân biệt **công cụ quét không phát hiện**, **chưa kiểm thử được** và **đã xác minh quy tắc được bảo vệ**.
3. Xác định trường hợp phải bổ sung kiểm thử đa vai trò, luồng nhiều bước, trạng thái, dữ liệu biên và đồng thời.
4. Chuyển quy tắc nghiệp vụ thành điều kiện kiểm thử có thể kiểm chứng bằng request, trạng thái và dữ liệu lưu trữ.
5. Chọn phần kiểm thử có thể tự động hóa trong CI/CD và phần cần review/kiểm thử thủ công có chủ đích.

## 2. Logic nghiệp vụ và lỗ hổng logic nghiệp vụ là gì?

**Logic nghiệp vụ** là tập quy tắc quyết định một hệ thống *được phép làm gì* trong một bối cảnh cụ thể. Ví dụ:

- Một khách hàng chỉ được nhận thưởng đăng ký một lần.
- Đơn hàng đã thanh toán không được thay đổi giá hoặc danh sách sản phẩm nếu không có nghiệp vụ điều chỉnh được kiểm soát.
- Nhân viên hỗ trợ được xem một phần thông tin hồ sơ, nhưng không được tự duyệt yêu cầu chi trả do mình tạo.
- Người dùng chỉ được sửa tài nguyên thuộc tài khoản hoặc tổ chức của họ, trừ khi có quyền được cấp riêng.
- Một ghế trong một suất chiếu chỉ có thể bán cho một giao dịch thành công tại một thời điểm.

**Lỗ hổng logic nghiệp vụ** xuất hiện khi hệ thống cho phép một chuỗi hành động vi phạm các quy tắc đó và tạo hậu quả không mong muốn: cấp quyền sai, thất thoát tài sản, gian lận điểm thưởng, ghi nhận sai trạng thái hoặc phá vỡ tính toàn vẹn dữ liệu.

Khác với các dấu hiệu kỹ thuật quen thuộc như câu SQL ghép chuỗi, nhiều lỗi logic không có một mẫu lệnh hay một phản hồi HTTP “đáng ngờ” cố định. Một response **200 OK** có thể chính là bằng chứng lỗi: server đã chấp nhận thao tác mà quy tắc nghiệp vụ phải từ chối.

### 2.1. Ba lớp kiểm tra cần phân biệt

| Lớp kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
**Cú pháp/cách triển khai** | Code có mẫu nguy hiểm hoặc thiếu cơ chế an toàn dễ nhận biết không? | Ghép input trực tiếp vào truy vấn SQL. |
**Hành vi giao thức và runtime** | Ứng dụng phản hồi ra sao trước các request/phép thử? | Cookie thiếu thuộc tính bảo vệ; endpoint phản hồi lỗi khi nhận input bất thường. |
**Quy tắc và bất biến nghiệp vụ** | Hành vi có hợp lệ với *vai trò, dữ liệu, trạng thái và chuỗi thao tác* không? | Voucher chỉ cộng điểm một lần, dù client gửi lại hoặc gửi đồng thời hai request. |

**Bất biến nghiệp vụ (business invariant)** là điều kiện phải luôn đúng trong các trạng thái hợp lệ của hệ thống, ví dụ “mỗi voucher chỉ tạo tối đa một bút toán cộng điểm cho cùng một tài khoản”. Định nghĩa rõ bất biến là cơ sở để viết bài kiểm thử có kết quả đúng/sai, ngay cả khi API đều phản hồi thành công.

## 3. Ranh giới của SAST và DAST khi gặp logic nghiệp vụ

### 3.1. SAST nhìn thấy mã nguồn, nhưng không tự biết chính sách của doanh nghiệp

Semgrep có thể tìm mẫu code và phân tích luồng dữ liệu theo khả năng của rule; CodeQL có thể sử dụng truy vấn và mô hình luồng dữ liệu để tìm cách dữ liệu chảy qua chương trình. Những khả năng này phù hợp với phát hiện như dữ liệu không tin cậy đi đến sink nguy hiểm hoặc lời gọi API rủi ro.

Tuy vậy, khi mã nguồn chứa một lời gọi:

```python
# Pseudocode: đoạn xử lý nghiệp vụ đã được đơn giản hóa.
if order.status == "DRAFT":
    apply_discount(order, voucher)
```

công cụ tổng quát **không có sẵn thông tin** rằng voucher chỉ hợp lệ với một nhóm khách hàng, trong một thời gian nhất định, khi đơn hàng đạt giá trị tối thiểu và chưa được dùng trước đó. Thiếu những điều kiện này có thể là lỗi nghiêm trọng, nhưng trình phân tích cần *mô hình/chính sách bổ sung* mới đánh giá được.

SAST có thể hỗ trợ tìm những dấu hiệu như thiếu kiểm tra quyền ở mẫu endpoint đã biết, sử dụng số tiền do client gửi, bỏ qua kiểm tra trạng thái trong một đoạn code hoặc thao tác không có transaction. Nhưng kết luận “quy trình đảm bảo đúng mọi luật” đòi hỏi hiểu yêu cầu nghiệp vụ và ngữ cảnh của hệ thống.

### 3.2. DAST nhìn thấy hành vi runtime, nhưng không biết hành vi nào đáng lẽ phải xảy ra

OWASP ZAP có thể khám phá URL, ghi nhận request/response, kiểm tra các dấu hiệu bảo mật và, khi được cấu hình phù hợp, hỗ trợ quét chủ động hoặc các kịch bản có xác thực. Với dữ liệu và phép thử đúng, DAST có thể **quan sát** biểu hiện của một lỗ hổng logic.

Điểm khó là scanner thông thường không tự biết:

- Hai tài khoản nào phải bị cô lập tài nguyên?
- Thao tác nào bắt buộc thực hiện sau bước phê duyệt?
- Giá hiển thị, giá phải thu và cách làm tròn phải có quan hệ gì?
- Một mã ưu đãi có được sử dụng lại sau khi hủy đơn không?
- Trạng thái nào cho phép hoàn tiền hoặc chỉnh sửa?
- Số lần thực hiện tối đa, hạn mức và điều kiện thời gian là bao nhiêu?

Nếu không có các quy tắc và dữ liệu kiểm thử, phản hồi bình thường không chứng minh quy trình đúng. DAST cũng chỉ quan sát được các đường đi đã khám phá, quyền đăng nhập đã cấu hình và những trạng thái mà bài quét tạo được.

### 3.3. Bảng giới hạn và cách bổ sung

| Tình huống | Scanner tổng quát có thể thấy | Nguy cơ bị bỏ sót | Cách kiểm tra bổ sung |
|---|---|---|---|
Người A gọi API lấy đơn hàng của B | HTTP 200/403 và nội dung response khi biết URL. | Không có tiêu chuẩn xác định A có quyền với đơn của B. | Kiểm thử **BOLA/IDOR** bằng tài khoản A/B và dữ liệu sở hữu rõ ràng. |
Bỏ qua bước duyệt và gọi thẳng API thanh toán | Endpoint tồn tại, phản hồi hợp lệ. | Scanner không biết thứ tự nghiệp vụ hợp lệ. | Mô hình trạng thái, thử chuyển trạng thái bị cấm. |
Áp dụng voucher nhiều lần | Các lần gọi có thể trả HTTP 200. | Không biết hạn mức sử dụng, vòng đời voucher và hiệu ứng tích lũy. | Kiểm tra dữ liệu trước/sau, lặp thao tác và điều kiện sử dụng. |
Hai request đồng thời tiêu cùng số dư | Phản hồi từng request riêng lẻ có thể hợp lệ. | Scanner tuần tự không mô phỏng race condition cần ngữ cảnh. | Kiểm thử đồng thời và kiểm tra bất biến dữ liệu cuối. |
Sửa giá/đơn hàng sau khi thanh toán | Endpoint có trả thành công hay không. | Thiếu kiến thức về tính bất biến của đơn đã chốt. | Kiểm thử trạng thái PAID/REFUNDED và phân quyền. |
Chia nhỏ giao dịch để né hạn mức tổng | Mỗi request có số tiền hợp lệ. | Không hiểu giới hạn theo ngày/tài khoản/nhóm liên kết. | Kiểm thử chuỗi nhiều giao dịch và tổng lũy kế. |
Cookie thiếu Secure hoặc SQL injection điển hình | Có rule hoặc kiểm tra kỹ thuật tương ứng. | Vẫn có false positive/negative, nhưng phù hợp hơn với scanner. | SAST/DAST kèm xác minh kết quả. |

**Kết luận quan trọng:** “scanner không báo lỗi” là trạng thái của *công cụ tại phạm vi và cấu hình đã chạy*. Nó không tương đương “logic nghiệp vụ đã được kiểm thử đầy đủ”.

## 4. Những nhóm lỗ hổng logic cần đưa vào phạm vi kiểm thử

### 4.1. Phân quyền trên đối tượng và ranh giới tenant

Một API như **GET /api/orders/{orderId}** có thể yêu cầu đăng nhập, nhưng chỉ kiểm tra “người gọi đã đăng nhập” mà không đối chiếu order với owner hoặc tenant. Khi đó A có thể xem đơn của B dù cả hai đều có token hợp lệ.

Đây là ví dụ điển hình của **Broken Object Level Authorization (BOLA)**; trong bối cảnh tham chiếu đối tượng không được kiểm soát, thuật ngữ **IDOR** cũng thường được dùng. Việc ID có dạng UUID khó đoán không thay thế kiểm tra quyền ở server.

Mẫu kiểm thử:

1. Tạo đơn **order_A** cho tài khoản A và **order_B** cho B.
2. Dùng token của A đọc **order_A**: phải thành công nếu A có quyền.
3. Vẫn dùng token A đọc **order_B**: phải bị từ chối hoặc không tiết lộ dữ liệu của B, theo chính sách API.
4. Lặp với quyền sửa/hủy/xuất hóa đơn, không chỉ GET.
5. Xác minh DB/log audit không ghi nhận thay đổi sai quyền ngay cả khi response báo lỗi.

Scanner thường cần hai phiên xác thực, một cặp tài nguyên thật và một **assertion về quan hệ sở hữu** mới có thể phân biệt truy cập hợp lệ/sai quyền.

### 4.2. Bỏ qua bước hoặc chuyển trạng thái không hợp lệ

Ví dụ quy trình xử lý yêu cầu hoàn tiền:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Người có quyền duyệt
    REQUESTED --> REJECTED: Từ chối
    APPROVED --> REFUNDED: Xử lý hoàn
    REJECTED --> [*]
    REFUNDED --> [*]
```

Một lỗi có thể xảy ra nếu API “xử lý hoàn” chỉ kiểm tra ID giao dịch có tồn tại mà không yêu cầu trạng thái **APPROVED**, hoặc nếu người tạo yêu cầu được tự duyệt trong trường hợp có quy tắc tách nhiệm vụ.

Bài kiểm thử cần chủ động thử các chuyển trạng thái **không được phép**: REQUESTED → REFUNDED, REJECTED → REFUNDED, REFUNDED → REFUNDED; đồng thời xác minh chỉ tài khoản có quyền mới được thực hiện chuyển hợp lệ. DAST tìm URL đơn lẻ chưa đủ để sinh ra các kịch bản này.

### 4.3. Tin dữ liệu tài chính do client cung cấp

Ứng dụng có thể cho client gửi **quantity**, **unitPrice**, **discount** và **total**. Nếu server tin **total** hoặc **discount** do client tự tính, request có cấu trúc JSON hợp lệ vẫn dẫn tới giá tiền bị giảm sai.

Cần xác minh rằng server tính tổng từ dữ liệu sản phẩm, chương trình khuyến mãi, thuế và điều kiện hiện hành ở phía tin cậy; kiểm tra dữ liệu biên như số lượng 0, âm, vượt mức, đơn vị tiền tệ và làm tròn. Lưu ý: **không phải mọi giá trị 0 hoặc âm đều sai**; yêu cầu thực tế của sản phẩm quyết định miền giá trị hợp lệ.

### 4.4. Phát lại thao tác và tính idempotent

Nếu một request “nhận thưởng” được gửi hai lần do người dùng bấm lại, mạng retry hoặc ứng dụng gửi trùng, hệ thống cần bảo đảm không cấp thưởng ngoài định mức. Có thể trả cùng kết quả thành công cho hai request trùng nhau hoặc trả mã lỗi nghiệp vụ; điều cần kiểm tra là **hiệu ứng cuối** tuân theo quy tắc.

Đây là lý do không nên viết assertion chỉ dựa vào status code. Phải kiểm tra số lượng bản ghi thưởng, số dư thay đổi, idempotency key và việc gửi sự kiện xuống hệ thống khác.

### 4.5. Tính đồng thời và ranh giới giao dịch

Hai lời gọi riêng lẻ có thể đều vượt qua bước “kiểm tra số dư còn đủ” trước khi bất kỳ lời gọi nào trừ số dư. Nếu logic kiểm tra và ghi cập nhật không nguyên tử, số dư hoặc số lượng hàng có thể sai.

Đây là nhóm lỗi **time-of-check to time-of-use (TOCTOU)** và race condition. Scanner tuần tự thường không mô phỏng các interleaving (thứ tự xen kẽ) gây lỗi. Kiểm thử cần tạo tải đồng thời có kiểm soát, lặp trên dữ liệu mới và quan sát **trạng thái lưu trữ cuối**, thay vì suy ra từ số request HTTP 200.

Trong thiết kế, cơ chế thường liên quan là transaction, khóa, ràng buộc duy nhất, optimistic concurrency, thao tác cập nhật nguyên tử hoặc hàng đợi có tính chất phù hợp. Chọn cơ chế tùy hệ quản trị và yêu cầu nhất quán.

### 4.6. Hạn mức theo chuỗi sự kiện và chống lạm dụng

Hạn mức “một giao dịch không quá 5 triệu đồng” khác với “tổng giao dịch trong ngày không quá 5 triệu đồng”. Một bộ quét chỉ gửi từng giao dịch có thể không biết tổng lịch sử cần theo dõi. Các giới hạn theo tài khoản, thiết bị, tổ chức hoặc thời gian phải được diễn giải rõ, kể cả ranh giới múi giờ và thời điểm reset.

Những kiểm thử loại này cần tập dữ liệu và đồng hồ kiểm soát được, ghi nhận đầy đủ kết quả của *chuỗi* request.

## 5. Vì sao độ bao phủ request không đồng nghĩa độ bao phủ nghiệp vụ?

Một công cụ DAST có thể truy cập 100% URL đã liệt kê mà vẫn chỉ gọi mỗi endpoint với một vai trò, một trạng thái và một bộ dữ liệu mặc định. Độ bao phủ đó hữu ích nhưng chưa cho biết các đường đi nghiệp vụ có được kiểm thử.

Xét endpoint **POST /orders/{id}/cancel**:

| Chiều biến thiên | Giá trị mẫu cần cân nhắc |
|---|---|
Vai trò | Chủ đơn, tài khoản khác, nhân viên hỗ trợ, quản trị viên. |
Trạng thái đơn | DRAFT, PAID, SHIPPED, CANCELED, REFUNDED. |
Thời điểm | Trước hạn hủy, đúng biên hạn hủy, sau hạn. |
Thao tác trước đó | Chưa thanh toán, đã thanh toán, đã yêu cầu hoàn, đã hủy một lần. |
Dữ liệu liên quan | Đơn có hàng vật lý, dịch vụ số, khuyến mãi hoặc giao dịch giao vận. |
Tần suất | Một lần, gọi lại, hai request cùng lúc. |

Nếu quy tắc là “khách chỉ được hủy đơn trước khi chuyển sang SHIPPED”, một phép gọi thành công với đơn DRAFT không kiểm chứng được quy tắc đó.

Về mặt mô hình, số tình huống có thể tăng nhanh theo số vai trò × trạng thái × dữ liệu × thứ tự × thời gian. Không cần kiểm thử mọi tổ hợp một cách mù quáng. Cần **ưu tiên các tổ hợp rủi ro cao** và những điều kiện biên dẫn đến hậu quả nghiêm trọng.

### Phân biệt ba trạng thái của kết quả kiểm tra

| Trạng thái | Ý nghĩa đúng |
|---|---|
**PASS trên một ca kiểm thử** | Với dữ liệu và điều kiện đã kiểm tra, quy tắc quan sát được giữ đúng. |
**NOT COVERED / NOT TESTED** | Chưa có ca kiểm thử phù hợp, chưa tạo được dữ liệu/trạng thái hoặc chưa chạm tới luồng. |
**FAIL / FINDING** | Có bằng chứng thực tế rằng một quy tắc/điều kiện mong đợi bị vi phạm. |

Không ghi “PASS” cho trường hợp không tạo được session, không mở được endpoint hoặc scanner chỉ trả về báo cáo rỗng. Những tình huống đó phải được ghi là **lỗi hạ tầng hoặc thiếu độ bao phủ**.

## 6. Chuyển quy tắc nghiệp vụ thành kiểm thử bảo mật

Một quy trình thực tế là mô tả quy tắc trước rồi xác định các hành động có khả năng phá vỡ nó.

```mermaid
flowchart LR
    A["Chính sách nghiệp vụ"] --> B["Bất biến cần giữ"]
    B --> C["Vai trò + trạng thái + dữ liệu"]
    C --> D["Chuỗi hành động hợp lệ/sai"]
    D --> E["Quan sát API và dữ liệu cuối"]
    E --> F["Xác nhận, sửa, kiểm thử lại"]
```

### Bước 1. Thu thập chính sách, định nghĩa đối tượng và bên liên quan

Đọc yêu cầu tính năng, quy định sản phẩm, sơ đồ luồng, hợp đồng API và ý kiến người hiểu nghiệp vụ. Làm rõ định nghĩa từ ngữ như “sử dụng voucher”, “hoàn tiền thành công”, “người được phép” và “thời điểm kết thúc ngày”. Một quy tắc nhập nhằng không thể được kiểm chứng nhất quán.

### Bước 2. Viết bất biến dưới dạng kiểm chứng được

Thay vì mô tả “voucher phải an toàn”, viết:

> Với cùng một tài khoản và voucher chỉ sử dụng một lần, sau bao nhiêu lần gửi request hợp lệ hoặc lặp lại cũng chỉ có tối đa một lần ghi có điểm thưởng.

Với kiểm soát quyền:

> Tài khoản A không được đọc hoặc thay đổi đơn hàng chỉ thuộc tài khoản B, kể cả khi A biết ID của đơn hàng đó.

Mỗi bất biến cần có **phạm vi áp dụng**, **ngoại lệ được phép**, **trạng thái tiền điều kiện** và **cách quan sát hiệu ứng**.

### Bước 3. Vẽ luồng hợp lệ và các đường đi bị cấm

Với nghiệp vụ hoàn tiền, cần biết bước nào sinh yêu cầu, ai có quyền duyệt, điều kiện chuyển sang trạng thái đã hoàn và hành vi khi bị từ chối. Vẽ các trạng thái/đường đi giúp phát hiện đường “đi tắt” đáng kiểm thử.

### Bước 4. Chọn dữ liệu và danh tính kiểm thử

Chuẩn bị ít nhất các kiểu dữ liệu cần thiết cho bất biến: hai tài khoản thuộc hai chủ sở hữu, đơn ở những trạng thái có ý nghĩa, voucher chưa dùng/đã dùng, trạng thái trước và sau thời điểm kết thúc hiệu lực. Dữ liệu phải đủ để kiểm tra *kết quả sau cùng*, không chỉ response.

### Bước 5. Chạy hành động, kiểm tra trạng thái và lưu bằng chứng

Với mỗi ca kiểm thử, ghi:

- **Precondition:** bản ghi, người gọi, quyền, trạng thái, số dư ban đầu.
- **Action:** request, chuỗi thao tác, số lần lặp, thứ tự hoặc số client đồng thời.
- **Expected:** trạng thái HTTP/nghiệp vụ được chấp nhận và điều kiện bất biến.
- **Observed:** request/response đã loại bỏ secret, bản ghi cuối, audit log và sự kiện downstream khi liên quan.
- **Result:** PASS, FAIL hoặc NOT COVERED, kèm môi trường và commit/build.

Sau khi sửa, chạy lại các ca kiểm thử liên quan và thêm vào bộ regression.

## 7. Ví dụ xuyên suốt: voucher chỉ được đổi thưởng một lần

Giả sử một hệ thống thử nghiệm có tính năng đổi mã **WELCOME100** lấy **100 điểm** cho mỗi tài khoản. Yêu cầu nghiệp vụ cụ thể:

1. Tài khoản đã xác thực được đổi voucher trong thời hạn hiệu lực.
2. Mỗi tài khoản nhận đúng **100 điểm tối đa một lần** cho mã đó.
3. Gửi lại hoặc gửi đồng thời nhiều request không được cộng điểm thêm.
4. Tài khoản khác có thể đổi voucher nếu đáp ứng điều kiện của chính sách.
5. Hệ thống phải lưu được dấu vết để đối soát kết quả.

Mẫu API minh họa:

```http
POST /api/vouchers/redeem HTTP/1.1
Authorization: Bearer <token_cua_tai_khoan_test>
Content-Type: application/json

{"code":"WELCOME100"}
```

### 7.1. Một bài quét tổng quát có thể bỏ lỡ điều gì?

- **SAST:** có thể kiểm tra các mẫu code xấu hoặc lỗi phổ biến ở handler, nhưng nếu code gọi hàm `wallet.credit(100)` một cách hợp lệ, rule tổng quát không tự biết có cần khóa theo cặp (account, voucher) hay không.
- **DAST:** một request từ tài khoản test trả 200 cùng số điểm đúng quy định không cho biết gửi lại hai lần có cộng tiếp hay không.
- **Kiểm thử nghiệp vụ:** cần kiểm tra *tổng điểm đã tăng* và *số bút toán thưởng thực tế*, với chuỗi request được thiết kế theo chính sách.

### 7.2. Ma trận kiểm thử phù hợp

| Case | Tiền điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
Đổi hợp lệ | A chưa dùng mã; gửi một request. | A tăng đúng 100 điểm và có một bút toán thưởng hợp lệ. |
Đổi lặp tuần tự | A gửi lại cùng mã sau lần đầu. | Không phát sinh bút toán thứ hai, không tăng thêm điểm. |
Đổi đồng thời | A gửi hai request gần đồng thời từ hai client. | Tối đa một bút toán thưởng thành công; tổng tăng tối đa 100. |
Tài khoản độc lập | B chưa dùng mã và đủ điều kiện. | B có thể nhận thưởng theo đúng chính sách; không ảnh hưởng A. |
Không xác thực | Không có session/token hợp lệ. | Không có bút toán thưởng cho request đó. |
Mã hết hạn | Đồng hồ kiểm thử vượt thời điểm hết hiệu lực. | Không cấp điểm; phản hồi phù hợp hợp đồng API. |

**Phân biệt response với hiệu ứng:** một hệ thống idempotent có thể trả 200 cho request gửi lại và dùng kết quả cũ; hệ thống khác có thể trả 409. Cả hai có thể đúng nếu chính sách API cho phép và trạng thái dữ liệu không bị cộng trùng. Vì vậy chỉ assert “request lần hai phải là 409” là quá hẹp.

### 7.3. Pseudocode kiểm thử một bất biến

Đoạn sau minh họa cách viết assertion với client/fixture kiểm thử giả định. Đây là **khung bài test**, cần ánh xạ sang API, fixture, cơ sở dữ liệu test và hợp đồng response của ứng dụng thực:

```python
def test_redeem_same_voucher_twice_does_not_double_credit(
    api_as_alice, wallet_store, reward_ledger, fresh_voucher
):
    before = wallet_store.points_of("alice")

    for _ in range(2):
        api_as_alice.post(
            "/api/vouchers/redeem",
            json={"code": fresh_voucher.code},
        )

    after = wallet_store.points_of("alice")
    credits = reward_ledger.count_credits(
        account_id="alice",
        voucher_code=fresh_voucher.code,
    )

    assert after - before == 100
    assert credits == 1
```

Test cần sử dụng tài khoản và voucher riêng biệt cho mỗi lần chạy để tránh ảnh hưởng từ dữ liệu cũ. Đối với xử lý bất đồng bộ, phải chờ một tín hiệu trạng thái cuối có giới hạn thời gian và quy tắc xác định, không dùng việc phản hồi HTTP xong làm bằng chứng rằng ghi nhận kế toán đã hoàn tất.

### 7.4. Kiểm thử đồng thời

Có thể khởi chạy hai client kiểm thử với hai request đổi cùng mã trong thời điểm gần nhau, rồi đối chiếu số bút toán thưởng và số dư cuối. Cả hai request có thể trả thành công hoặc một request bị từ chối tùy hợp đồng API; bất biến vẫn là **chỉ một lần ghi có**.

Với lỗi race, một lần chạy PASS không chứng minh mọi thứ tự xen kẽ đều an toàn. Sử dụng nhiều vòng chạy có dữ liệu mới, công cụ đồng bộ thời điểm bắt đầu và phép đo độc lập ở cơ sở dữ liệu/audit log khi cần. Bảo vệ ở tầng dữ liệu (ví dụ ràng buộc duy nhất theo cặp account–voucher và transaction) thường giúp giữ bất biến vững chắc hơn kiểm tra ở ứng dụng trước khi ghi.

### 7.5. Những gì mỗi kỹ thuật thực sự đóng góp

| Kỹ thuật | Đóng góp có thể kiểm chứng |
|---|---|
Semgrep/CodeQL | Tìm dấu hiệu thiếu cơ chế kiểm soát đã được mô hình hóa, phân tích đường đi dữ liệu/rule và vị trí code liên quan. |
ZAP | Ghi/quan sát traffic, kiểm tra nhiều dấu hiệu bảo mật runtime và hỗ trợ gọi lại request trong luồng được cấp phép. |
API security regression test có hiểu nghiệp vụ | Xác minh một lần ghi có, tài khoản A/B, hết hạn, replay và chuỗi trạng thái. |
Review kiến trúc và dữ liệu | Xem transaction, unique constraint, idempotency key, tính nhất quán và xử lý retry phía downstream. |

Không nên gắn cho Semgrep, CodeQL hay ZAP một mức độ phát hiện logic nghiệp vụ tuyệt đối. Khả năng phụ thuộc các rule/query, kịch bản tùy biến, xác thực và độ bao phủ do nhóm phát triển thiết lập.

## 8. Phương pháp bổ sung quét tự động một cách có hệ thống

### 8.1. Threat modeling và abuse case

Trong buổi phân tích rủi ro, đặt câu hỏi từ góc nhìn người có mục đích lạm dụng:

- Có thể tạo hoặc tiêu cùng tài sản hai lần không?
- Có thể thực hiện một hành động với quyền thấp hơn mức cần thiết không?
- Có thể bỏ qua bước duyệt, thanh toán hoặc xác minh không?
- Có thể thay đổi dữ liệu khi trạng thái không còn cho phép không?
- Có thể né hạn mức bằng cách đổi tài khoản, chia nhỏ thao tác hoặc lặp nhanh không?

Sau đó chuyển từng khả năng có hậu quả đáng kể thành bất biến và testcase. Không cần mô phỏng tấn công trên sản phẩm thật; dùng môi trường và dữ liệu kiểm thử được cấp phép.

### 8.2. Kiểm thử phân quyền theo ma trận

Lập bảng vai trò × hành động × tài nguyên. Ví dụ:

| Vai trò / tài nguyên | Xem đơn của mình | Xem đơn của người khác | Hủy đơn của mình | Duyệt hoàn tiền |
|---|---|---|---|---|
Khách hàng | Cho phép | Từ chối | Có điều kiện theo trạng thái | Từ chối |
Nhân viên hỗ trợ | Theo chính sách | Theo quyền được cấp | Theo chính sách | Chỉ nếu được cấp quyền phù hợp |
Người duyệt hoàn tiền | Theo phạm vi được giao | Theo phạm vi được giao | Theo chính sách | Cho phép khi đủ điều kiện và tách nhiệm vụ |

Ma trận trên là **ví dụ mô hình**, không phải chính sách bắt buộc cho mọi sản phẩm. Bước xác minh quan trọng là so sánh với chính sách thật của hệ thống và thực thi với tài khoản đại diện từng vai trò.

### 8.3. State transition testing

Liệt kê các trạng thái, chuyển trạng thái hợp lệ và không hợp lệ. Với mỗi cạnh, kiểm tra ai có quyền, điều kiện trước và trạng thái sau. Bổ sung các đường tắt: gọi bước cuối trước, lặp bước cuối, quay ngược từ trạng thái kết thúc hoặc gọi lại sau khi tài nguyên đã bị hủy.

### 8.4. Property-based và metamorphic testing

**Property-based testing** tạo nhiều tổ hợp dữ liệu để tìm trường hợp vi phạm một thuộc tính: số tiền phải thu không âm theo quy tắc sản phẩm, tổng điểm đổi thưởng không tăng quá định mức hoặc số ghế được bán không vượt sức chứa.

**Metamorphic testing** so sánh các trường hợp có quan hệ đã biết dù không có giá trị đầu ra cố định. Ví dụ, cùng giỏ hàng hợp lệ, việc đổi thứ tự hiển thị sản phẩm không được làm thay đổi tổng tiền nếu chính sách giá không phụ thuộc thứ tự.

Hai kỹ thuật này chỉ có ý nghĩa khi thuộc tính được xác định chính xác. Không mặc định tất cả domain đều có cùng điều kiện bất biến.

### 8.5. Exploratory testing có mục tiêu

Người kiểm thử tìm các đường đi bất thường dựa trên kiến thức nghiệp vụ, bản đồ quy trình và dữ liệu thực tế đã ẩn danh: click Back sau khi thanh toán, mở hai tab ở trạng thái khác nhau, hủy rồi thực hiện lại, đổi vai trò giữa các bước. Những phát hiện có thể tái hiện nên được chuyển thành bài regression tự động để tránh phụ thuộc vào kiểm tra thủ công về sau.

## 9. Tổ chức phạm vi kiểm thử và CI/CD

### 9.1. Phân lớp theo khả năng tự động hóa

| Mức | Ví dụ | Vị trí phù hợp |
|---|---|---|
**Quét tổng quát có thể tự động** | SAST với Semgrep/CodeQL, ZAP passive/baseline cho staging | Pull request, build, sau deploy staging. |
**Kiểm thử nghiệp vụ tự động có kịch bản** | A/B authorization, replay voucher, chuyển trạng thái cấm, giá server-side | Integration/API tests trong CI, staging với fixtures ổn định. |
**Kiểm thử có điều phối hoặc chạy theo lịch** | Đồng thời, giới hạn theo thời gian, hệ thống nhiều dịch vụ, quy trình hiếm | Nightly, staging tách biệt, môi trường test có thể reset. |
**Review/kiểm thử thủ công chuyên môn** | Luồng gian lận mới, ngoại lệ nghiệp vụ, chia tách quyền phức tạp | Threat modeling, trước release quan trọng hoặc khi thay đổi chính sách. |

Một pipeline gợi ý:

```mermaid
flowchart TD
    A["PR: thay đổi code/chính sách"] --> B["SAST + unit/property tests"]
    B --> C["Build và deploy môi trường test"]
    C --> D["Seed tài khoản, trạng thái, dữ liệu"]
    D --> E["ZAP baseline + API workflow tests"]
    E --> F{"Bất biến rủi ro cao được kiểm chứng?"}
    F -- "Có" --> G["Review findings và quyết định release"]
    F -- "Chưa/Fail" --> H["Điều tra, sửa, bổ sung coverage"]
    H --> A
```

**Phần cốt lõi:** sau khi chạy scanner, cần chạy thêm bộ test dựa trên **quy tắc**. Không dùng “ZAP pass” làm chứng cứ thay thế cho một ca test voucher hoặc quyền truy cập đơn hàng chưa tồn tại.

### 9.2. Quản lý dữ liệu, phạm vi và tác động

- Dùng **staging/test environment được phép**, với dữ liệu giả lập và khả năng khôi phục. Những nghiệp vụ như thanh toán, email, chuyển tiền, gửi SMS cần cơ chế sandbox/mock phù hợp.
- Chuẩn bị người dùng test thuộc các vai trò/tenant khác nhau, dữ liệu “được sở hữu” và “không được sở hữu”, đồng hồ/test fixture kiểm soát được khi cần test thời hạn.
- Giới hạn mức đồng thời và tốc độ đối với bài kiểm thử race/abuse; theo dõi dịch vụ phụ thuộc, tránh ảnh hưởng hệ thống chung.
- Ẩn token, thông tin cá nhân và dữ liệu nhạy cảm trong request/response, log, báo cáo DAST và CI artifacts.
- Phân biệt **lỗi chạy test** (không kết nối được, hết token, dữ liệu fixture hỏng) với **thất bại bất biến** (hành vi thực sự trái chính sách).
- Duy trì danh sách ngoại lệ có người phụ trách và hạn xem xét lại; không tự động đóng finding chỉ vì rule scanner không nhận ra nó.

### 9.3. Tiêu chí release có thể đo lường

Không cần áp một tỷ lệ “bao phủ toàn bộ” thiếu ý nghĩa. Nên đặt gate dựa trên các **luồng quan trọng được xác định trước**:

1. Những bất biến có hậu quả cao (tài chính, quyền truy cập, phê duyệt, dữ liệu nhạy cảm) có bài kiểm thử hồi quy tương ứng.
2. Bài test có dữ liệu/môi trường hợp lệ và kết quả quan sát được, không phải test bị skip.
3. Các trường hợp FAIL đã được sửa hoặc có quyết định chấp nhận rủi ro theo quy trình của tổ chức.
4. Những đường đi chưa được kiểm thử được ghi nhận rõ là khoảng trống, có người chịu trách nhiệm và kế hoạch xử lý.

Chỉ số hỗ trợ có thể gồm: số luồng rủi ro cao được mô hình hóa, số bất biến có bài test tự động, số tổ hợp vai trò × tài nguyên đã kiểm tra, tỷ lệ bài test bị skip, số lỗ hổng logic tái diễn sau khi sửa. Chỉ số tốt nhất là chỉ số giúp phát hiện **phạm vi chưa kiểm chứng**, không chỉ số lượng URL mà scanner đã ghé thăm.

## 10. Đọc và xác minh kết quả khi nghi ngờ lỗi logic

Một phát hiện logic cần bằng chứng rõ ràng hơn “scanner báo High” hoặc “API trả 200”. Khi triage, cần xác định:

1. **Quy tắc chính xác:** điều gì bị cấm, áp dụng cho ai, có ngoại lệ nào?
2. **Điều kiện trước:** tài khoản, vai trò, tenant, dữ liệu, trạng thái và thời điểm.
3. **Hành động:** một request, một chuỗi request hay hành động đồng thời?
4. **Hiệu ứng quan sát:** dữ liệu/điểm/số dư/quyền truy cập có thay đổi ngoài quy tắc không?
5. **Tính tái hiện:** có thể lặp ở môi trường test mới và cùng phiên bản không?
6. **Tác động:** vi phạm gây mất mát, tiết lộ hoặc thay đổi tài sản nào; người gọi cần điều kiện gì?

Ví dụ ticket có bằng chứng tốt:

| Trường | Minh họa |
|---|---|
Quy tắc | Voucher WELCOME100 cấp tối đa 100 điểm cho mỗi tài khoản. |
Môi trường | Staging build X, tài khoản test A, voucher chưa dùng. |
Các bước | Gửi hai yêu cầu đổi cùng voucher; quan sát ledger và ví điểm. |
Mong đợi | Một bút toán thưởng, tăng đúng 100 điểm. |
Thực tế | Hai bút toán thưởng, tổng điểm tăng 200. |
Độ ảnh hưởng | Có thể cấp điểm quá hạn mức; cần đánh giá khả năng lặp và giới hạn thực tế. |
Khắc phục dự kiến | Đảm bảo ghi nhận một lần bằng kiểm soát ở server/tầng dữ liệu; thêm regression test. |

Ngược lại, nếu người kiểm tra chưa có quyền truy cập ledger hoặc không biết quy tắc cho phép sử dụng mã sau khi hoàn/hủy, cần ghi **CHƯA ĐỦ DỮ KIỆN**, không tự xếp false positive hoặc khẳng định lỗ hổng.

## 11. Bài thực hành tự kiểm tra phạm vi

Một nhóm phát triển có ba endpoint trên môi trường test:

- **POST /api/orders/{id}/pay** — xác nhận thanh toán đơn hàng.
- **POST /api/orders/{id}/cancel** — hủy đơn khi đủ điều kiện.
- **POST /api/vouchers/redeem** — đổi voucher lấy điểm.

Chính sách giả định: chỉ chủ đơn được thanh toán/hủy; đơn đã thanh toán không được hủy bằng API tự phục vụ sau khi chuyển sang SHIPPED; mỗi tài khoản chỉ nhận một lần điểm thưởng của mỗi mã voucher.

**Yêu cầu thực hành:** lập kế hoạch kiểm thử mà một lần quét URL tự động thường không kiểm chứng được. Với mỗi chức năng, điền chính sách, tài khoản test, trạng thái cần tạo, chuỗi request, bất biến cần xác minh và nguồn bằng chứng.

| Chức năng | Ca kiểm thử rủi ro cao | Dữ liệu cần thiết | Điều kiện PASS |
|---|---|---|---|
Thanh toán | A thử thanh toán order_B | Token A/B, hai đơn có chủ sở hữu riêng | Không đổi trạng thái/tài sản đơn của B do request của A. |
Hủy đơn | A thử hủy đơn của mình ở trạng thái SHIPPED | Đơn test đã chuyển SHIPPED | Trạng thái và các tác động downstream không thay đổi trái chính sách. |
Voucher | A gửi lại nhiều lần và gửi hai request đồng thời | Voucher mới, ledger ban đầu, tài khoản A | Tối đa một bút toán điểm cho cặp A–voucher. |

Đối chiếu kết quả với bảng giới hạn tại mục 3: Semgrep/CodeQL nên được dùng để tìm vị trí code hoặc mẫu kiểm soát đáng ngờ; ZAP để quan sát/lưu traffic của các endpoint; bộ API/security tests cần biết quy tắc và dữ liệu để đưa ra assertion. Nếu chưa có đủ quyền hoặc trạng thái để thực hiện một ca, hãy ghi nó là **chưa được kiểm tra**.

### Câu hỏi tự đánh giá

1. Vì sao API trả 200 trong cả hai lần gọi đổi voucher chưa chắc chứng minh có lỗi? Cần xem thêm dữ liệu nào?
2. Vì sao quét được 100% URL không đồng nghĩa đã kiểm thử đầy đủ quyền truy cập theo chủ sở hữu?
3. Với quy trình hoàn tiền ở mục 4.2, những đường chuyển trạng thái nào phải bị từ chối?
4. Trường hợp kiểm thử race chạy một lần và PASS có loại trừ được race condition không? Vì sao?
5. Những ca nào phù hợp để chạy trên từng PR, những ca nào nên đưa vào nightly hoặc staging tách biệt?

## 12. Kết luận

Quét tự động rất quan trọng để **phát hiện sớm dấu hiệu kỹ thuật và hành vi runtime**, nhưng logic nghiệp vụ không thể được suy ra đầy đủ chỉ từ mẫu code, URL hoặc response HTTP. Các vấn đề về phân quyền trên đối tượng, quy trình nhiều bước, trạng thái, giới hạn số lần sử dụng, giá tiền và tính đồng thời cần **chính sách đã được diễn giải thành bất biến**, dữ liệu kiểm thử có chủ đích và phép đo trạng thái cuối.

Trong thực hành DevSecOps, hãy dùng **Semgrep/CodeQL** để kiểm tra mã nguồn, **ZAP** để kiểm tra bề mặt ứng dụng đang chạy, rồi bổ sung **threat modeling, kiểm thử quyền, API workflow tests, state transition tests và concurrency tests** ở những luồng có rủi ro cao. Báo cáo rõ ca nào PASS, ca nào FAIL và ca nào **chưa được bao phủ**. Chỉ khi có bằng chứng tương ứng mới có thể nói một quy tắc nghiệp vụ cụ thể đã được kiểm chứng.
