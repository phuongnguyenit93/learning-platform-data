# Thực hành chứng minh gửi lại không tạo thêm lần trừ tiền

Khi khách hàng chuyển tiền nhưng không nhận được phản hồi, họ có thể bấm gửi lại, ứng dụng có thể tự gửi lại yêu cầu hoặc kênh ngân hàng có thể truyền lại cùng một thông điệp. Ngân hàng phải chứng minh những lần gửi lại đó chỉ đại diện cho **một chỉ thị chuyển tiền và một lần tác động tài chính**. Việc nhận nhiều thông điệp không được làm phát sinh nhiều lần giữ chỗ, ghi Nợ, thu phí hoặc tiêu thụ hạn mức cho cùng một chỉ thị.

Cần phân biệt rõ hai tình huống:

- **Gửi lại cùng một lệnh:** cùng chỉ thị đã được khách hàng xác nhận, chỉ được truyền lại do timeout, mất phản hồi hoặc lỗi kết nối. Ngân hàng phải tra cứu và trả trạng thái của giao dịch gốc.
- **Hai lệnh hợp lệ:** khách hàng chủ động xác nhận hai chỉ thị riêng, mỗi chỉ thị có mã giao dịch riêng. Dù cùng tài khoản nguồn, người nhận, số tiền và nội dung, ngân hàng vẫn xử lý thành hai giao dịch nếu cả hai đủ điều kiện.

Bằng chứng không chỉ là màn hình hiển thị một giao dịch. Ngân hàng phải đối chiếu mã chỉ thị, lịch sử các lần truyền, khoản giữ chỗ, bút toán, số dư trước/sau, phí, hạn mức và trạng thái thanh toán. Bài này hướng dẫn cách lập bộ bằng chứng và kiểm thử nghiệp vụ để chứng minh điều đó.

## 1. Điều cần chứng minh

Với một chỉ thị chuyển tiền duy nhất, số lần khách hàng hoặc kênh gửi lại có thể lớn hơn một, nhưng tác động tài chính của chỉ thị đó chỉ được ghi nhận một lần.

| Thành phần | Điều cần chứng minh khi gửi lại cùng lệnh |
|---|---|
| Chỉ thị chuyển tiền | Chỉ có một mã giao dịch nghiệp vụ gốc. |
| Lần truyền thông điệp | Có thể có nhiều lần truyền, nhưng tất cả liên kết với chỉ thị gốc. |
| Giữ chỗ nguồn | Chỉ có một khoản giữ chỗ còn hiệu lực cho cùng nghĩa vụ. |
| Ghi Nợ tài khoản nguồn | Chỉ có một bút toán ghi Nợ cho số tiền chuyển của chỉ thị. |
| Ghi Có tài khoản nhận | Chỉ có một lần ghi Có theo giao dịch gốc, nếu giao dịch thành công. |
| Phí giao dịch | Thu một lần theo sự kiện tính phí của lệnh gốc, trừ khi biểu phí quy định một loại phí khác cho từng yêu cầu riêng. |
| Hạn mức | Chỉ tiêu thụ một lần theo quy tắc sản phẩm. |
| Kết quả trả về | Các lần gửi lại nhận cùng trạng thái hoặc trạng thái mới nhất của giao dịch gốc. |
| Đối soát | Có thể lần theo toàn bộ lần truyền về cùng một kết quả tài chính và bộ bút toán. |

Không thể chứng minh bằng cách chỉ đếm số thông điệp nhận được. Cần đếm **số chỉ thị nghiệp vụ**, **số khoản giữ chỗ đang hiệu lực** và **số bút toán tài chính thực sự**.

### 1.1. Một lệnh có nhiều lần truyền

Ví dụ khách hàng tạo lệnh chuyển 10.000.000 đồng. Ứng dụng gửi yêu cầu lần đầu nhưng không nhận được phản hồi trong thời gian chờ. Khách hàng bấm gửi lại hai lần. Ngân hàng có thể ghi nhận ba lần tiếp nhận thông điệp, nhưng cả ba phải liên kết với cùng một mã chỉ thị gốc.

Nếu lệnh đã ghi Nợ ở lần đầu, hai lần gửi lại không được ghi Nợ thêm. Nếu lệnh chưa được chấp nhận, lần gửi lại có thể tiếp tục xử lý chỉ thị gốc theo trạng thái hiện tại; không tạo một giao dịch mới.

### 1.2. Hai lệnh riêng có thể giống hệt nội dung

Khách hàng có thể thực sự muốn chuyển 10.000.000 đồng hai lần cho cùng người nhận, ví dụ thanh toán hai hóa đơn riêng hoặc gửi hai khoản tiền đã được phê duyệt độc lập. Nếu có hai lần xác nhận và hai mã chỉ thị riêng, ngân hàng xử lý thành hai giao dịch. Không được tự động gộp chỉ vì tài khoản, người nhận, số tiền và nội dung giống nhau.

## 2. Các mã cần phân biệt

Muốn chứng minh gửi lại không tạo thêm lần trừ tiền, ngân hàng cần phân biệt mã chỉ thị nghiệp vụ với mã của từng lần truyền.

| Mã | Phạm vi | Ví dụ ý nghĩa |
|---|---|---|
| Mã chỉ thị/giao dịch gốc | Định danh một yêu cầu chuyển tiền đã được khách hàng xác nhận. | TRF-2026-000123 |
| Mã lần truyền/yêu cầu | Định danh một lần ứng dụng hoặc kênh gửi thông điệp. | REQ-001, REQ-002, REQ-003 |
| Mã tham chiếu thanh toán | Định danh giao dịch trên tuyến thanh toán hoặc tại ngân hàng nhận. | Mã do ngân hàng/trung gian trả về. |
| Mã giữ chỗ | Định danh khoản tiền dành riêng cho lệnh. | HOLD-123 |
| Mã bút toán | Định danh bút toán ghi Nợ, Ghi Có, phí hoặc hoàn tiền. | JRN-456 |
| Mã phí | Định danh khoản phí được tính theo biểu phí. | FEE-123 |
| Mã hoàn/trả lại | Định danh một nghiệp vụ trả tiền liên kết với lệnh gốc. | RET-789 |

Mã lần truyền có thể thay đổi giữa các lần gửi lại. Mã chỉ thị nghiệp vụ gốc phải được giữ nguyên để ngân hàng nhận ra đây vẫn là cùng một lệnh. Nếu chỉ dùng mã lần truyền để chống trùng, mỗi lần gửi lại có mã mới sẽ bị hiểu nhầm là lệnh mới.

### 2.1. Dữ liệu nhận diện chỉ thị gốc

Hồ sơ chỉ thị nên bao gồm:

- Chủ thể và kênh tạo lệnh.
- Tài khoản nguồn và đồng tiền.
- Ngân hàng nhận, tài khoản/người thụ hưởng.
- Số tiền, đồng tiền và nội dung chuyển.
- Loại giao dịch, ngày giá trị và phí/bên chịu phí.
- Thời điểm khách hàng xác nhận.
- Mã chỉ thị duy nhất.
- Phiên bản nội dung được xác nhận.
- Trạng thái và lịch sử phê duyệt.

Các trường cốt lõi phải bất biến sau khi lệnh được chấp nhận. Nếu khách hàng muốn đổi số tiền, tài khoản nhận hoặc đồng tiền, đó là nội dung chỉ thị khác và phải đi qua quy trình sửa/hủy hoặc tạo lệnh mới theo trạng thái cho phép.

### 2.2. Mã giống nhau nhưng nội dung khác

Nếu cùng mã chỉ thị được gửi lại nhưng số tiền, tài khoản nhận hoặc đồng tiền thay đổi, ngân hàng không được âm thầm coi nội dung mới là bản cập nhật. Đây là xung đột: cùng định danh nhưng khác nội dung đã xác nhận. Cần từ chối yêu cầu xung đột và yêu cầu khách hàng tạo chỉ thị mới hoặc thực hiện quy trình sửa lệnh có kiểm soát.

## 3. Hồ sơ cần thu thập để chứng minh

Bằng chứng phải bao phủ cả yêu cầu khách hàng và kết quả ghi sổ.

| Hồ sơ | Dữ liệu cần lưu | Dùng để chứng minh |
|---|---|---|
| Xác nhận của khách hàng | Mã chỉ thị, người xác nhận, thời điểm, tài khoản, người nhận, số tiền và nội dung. | Có một hay hai chỉ thị độc lập. |
| Nhật ký tiếp nhận | Mã từng lần truyền, mã chỉ thị gốc, kênh, thời điểm và kết quả tra cứu. | Nhiều lần truyền có cùng trỏ về một chỉ thị. |
| Hồ sơ phê duyệt | Người lập/duyệt, cấp quyền, hạn mức và thời điểm duyệt. | Lệnh được phép thực hiện. |
| Sổ giữ chỗ | Mã giữ chỗ, số tiền, trạng thái tạo/chuyển đổi/giải phóng. | Không giữ tiền nhiều lần cho cùng lệnh. |
| Sổ phụ tài khoản nguồn | Số dư trước/sau, bút toán ghi Nợ/hoàn và mã tham chiếu. | Chỉ có một lần trừ tiền hoặc một lần hoàn hợp lệ. |
| Sổ phụ tài khoản nhận | Bút toán Ghi Có và mã giao dịch gốc. | Người nhận không được Ghi Có lặp. |
| Hồ sơ phí | Biểu phí, sự kiện tính phí, số tiền, trạng thái thu/hoàn. | Không thu phí trùng do retry. |
| Hồ sơ hạn mức | Hạn mức trước/sau, mốc tiêu thụ/giải phóng. | Retry không tiêu thụ hạn mức lần hai. |
| Phản hồi thanh toán | Mã tham chiếu, trạng thái tiếp nhận, quyết toán, từ chối hoặc trả lại. | Xác định kết quả cuối của giao dịch. |
| Hồ sơ tra soát | Lý do timeout, lần tra cứu, kết quả và người xử lý. | Không nhầm trạng thái chưa rõ với thất bại. |

### 3.1. Bộ bằng chứng tối thiểu

Một hồ sơ chứng minh đạt yêu cầu cần có ít nhất:

1. Một mã chỉ thị gốc.
2. Danh sách tất cả lần truyền gắn với mã đó.
3. Một lịch sử giữ chỗ nhất quán, không có hai khoản giữ chỗ cùng còn hiệu lực.
4. Một bút toán ghi Nợ cho số tiền chuyển, nếu lệnh đã được thực hiện.
5. Một kết quả Ghi Có hoặc kết quả từ chối/chờ có thể truy vết.
6. Một khoản phí theo đúng chính sách, không phát sinh do retry.
7. Bảng số dư và hạn mức trước/sau.
8. Bằng chứng tra cứu khi có timeout.

## 4. Vòng đời của một chỉ thị chuyển tiền

Các lần gửi lại phải đi vào cùng hồ sơ giao dịch và nhận kết quả theo trạng thái hiện tại.

~~~mermaid
stateDiagram-v2
    [*] --> Created: Khách hàng xác nhận chỉ thị
    Created --> Validating: Kiểm tra quyền, số dư, hạn mức
    Validating --> Rejected: Không đủ điều kiện
    Validating --> Reserved: Giữ chỗ nguồn
    Reserved --> Debited: Ghi Nợ nguồn
    Debited --> Sent: Gửi tuyến thanh toán
    Sent --> Pending: Chưa rõ kết quả
    Sent --> Settled: Đã quyết toán
    Pending --> Settled: Tra cứu xác nhận thành công
    Pending --> Rejected: Tra cứu xác nhận từ chối
    Settled --> Credited: Ghi Có người nhận
    Rejected --> Reversed: Hoàn/giải phóng theo trạng thái
    Credited --> [*]
    Reversed --> [*]
~~~

| Trạng thái | Tác động tài chính | Khi nhận lại cùng chỉ thị |
|---|---|---|
| Mới tạo/chưa xác nhận | Chưa giữ chỗ, chưa ghi Nợ. | Tiếp tục xác thực chỉ thị gốc nếu cùng phiên xác nhận. |
| Đang kiểm tra | Chưa có bút toán cuối. | Trả trạng thái đang kiểm tra; không tạo lệnh khác. |
| Đã giữ chỗ | Số dư khả dụng giảm một khoản. | Trả mã giữ chỗ/trạng thái hiện tại; không giữ thêm. |
| Đã ghi Nợ | Số dư sổ cái nguồn giảm. | Trả kết quả đang xử lý hoặc kết quả mới nhất; không ghi Nợ lại. |
| Đã gửi/đang chờ | Có thể đã phát sinh nghĩa vụ thanh toán. | Tra cứu mã gốc; không gửi lệnh mới bằng mã khác. |
| Đã quyết toán | Nghĩa vụ thanh toán đã được xác nhận. | Trả trạng thái đã quyết toán; không tạo khoản thanh toán thứ hai. |
| Đã Ghi Có người nhận | Giao dịch hoàn tất theo tuyến. | Trả kết quả thành công của giao dịch gốc. |
| Bị từ chối | Không có kết quả thanh toán thành công. | Trả cùng mã lý do; không tự đổi nội dung lệnh. |
| Đã trả lại/hoàn tiền | Có giao dịch trả riêng liên kết lệnh gốc. | Trả trạng thái trả lại/hoàn; không tạo khoản hoàn mới. |

Retry không làm giao dịch quay về trạng thái đầu. Một lệnh đã Ghi Nợ không được xử lý như lệnh mới chỉ vì khách hàng gửi lại.

## 5. Ví dụ thực hành: một lệnh gửi lại ba lần

Giả sử khách hàng A chuyển 10.000.000 đồng từ tài khoản nguồn S sang tài khoản nhận R. Phí chuyển tiền là 5.000 đồng, thu từ tài khoản nguồn khi giao dịch thành công. Không có giữ chỗ hoặc giao dịch nào khác.

**Số dư và hạn mức trước giao dịch**

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dư sổ cái tài khoản S | 50.000.000 VND |
| Số dư khả dụng tài khoản S | 50.000.000 VND |
| Hạn mức chuyển còn lại trong ngày | 30.000.000 VND |
| Số dư tài khoản R | 2.000.000 VND |
| Số tiền chuyển | 10.000.000 VND |
| Phí dự kiến | 5.000 VND |

Khách hàng xác nhận một lệnh có mã TRF-2026-000123. Do timeout, ứng dụng truyền lại hai lần. Ba lần truyền có mã yêu cầu riêng nhưng cùng mã chỉ thị gốc và cùng nội dung.

| Lần truyền | Mã yêu cầu | Mã chỉ thị gốc | Phản hồi |
|---|---|---|---|
| 1 | REQ-001 | TRF-2026-000123 | Timeout sau khi ngân hàng ghi Nợ |
| 2 | REQ-002 | TRF-2026-000123 | Trả trạng thái đang xử lý của lệnh gốc |
| 3 | REQ-003 | TRF-2026-000123 | Trả trạng thái thành công khi đã có xác nhận Ghi Có |

### 5.1. Kết quả tài chính đúng

| Chỉ tiêu | Trước | Sau | Biến động |
|---|---:|---:|---:|
| Số dư sổ cái S | 50.000.000 | 39.995.000 | -10.005.000 |
| Số dư khả dụng S | 50.000.000 | 39.995.000 | -10.005.000 |
| Số dư R | 2.000.000 | 12.000.000 | +10.000.000 |
| Hạn mức chuyển còn lại | 30.000.000 | 20.000.000 | -10.000.000 |
| Số bút toán ghi Nợ chuyển tiền | 0 | 1 | +1 |
| Số khoản phí chuyển tiền | 0 | 1 | +1 |

Kết quả chứng minh:

- Có ba lần truyền nhưng chỉ một chỉ thị gốc.
- Tài khoản S bị ghi Nợ 10.000.000 đồng tiền chuyển đúng một lần.
- Phí 5.000 đồng được thu một lần.
- Hạn mức giảm 10.000.000 đồng một lần.
- Tài khoản R được Ghi Có 10.000.000 đồng một lần.
- Hai lần truyền lại không tạo thêm giữ chỗ, bút toán hoặc phí.

### 5.2. Bút toán minh họa

Khi ghi Nợ nguồn và ghi nhận nghĩa vụ thanh toán:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng A | 10.000.000 |  |
| Khoản phải trả thanh toán/chuyển tiền |  | 10.000.000 |

Khi Ghi Có tài khoản R:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả thanh toán/chuyển tiền | 10.000.000 |  |
| Nghĩa vụ tiền gửi khách hàng R |  | 10.000.000 |

Thu phí theo biểu phí:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng A | 5.000 |  |
| Thu nhập phí dịch vụ |  | 5.000 |

Tổng giảm nghĩa vụ tiền gửi của A là 10.005.000 đồng. Không được ghi ba bộ bút toán chỉ vì hệ thống nhận ba lần truyền.

## 6. Đối chiếu với hai lệnh hợp lệ cùng số tiền

Giả sử A chủ động xác nhận hai lệnh riêng, mỗi lệnh 10.000.000 đồng cho cùng tài khoản R. Hai chỉ thị có hai mã khác nhau: TRF-2026-000123 và TRF-2026-000124, mỗi lệnh có xác nhận riêng.

| Chỉ tiêu | Một lệnh gửi lại ba lần | Hai lệnh hợp lệ |
|---|---:|---:|
| Số mã chỉ thị gốc | 1 | 2 |
| Số lần truyền | 3 | Có thể 2 hoặc nhiều hơn |
| Số tiền chuyển | 10.000.000 | 20.000.000 |
| Số lần ghi Nợ tiền chuyển | 1 | 2 |
| Phí (5.000 đồng/lệnh) | 5.000 | 10.000 |
| Tổng giảm số dư nguồn | 10.005.000 | 20.010.000 |
| Tổng tăng số dư người nhận | 10.000.000 | 20.000.000 |
| Hạn mức bị tiêu thụ | 10.000.000 | 20.000.000 |

Hai lệnh độc lập là hợp lệ nếu từng lệnh được xác nhận và đáp ứng số dư, hạn mức, quyền phê duyệt. Không được chặn lệnh thứ hai chỉ vì nội dung giống lệnh thứ nhất. Ngược lại, không được coi ba lần truyền của một mã chỉ thị là ba lệnh chỉ vì mã yêu cầu truyền khác nhau.

### 6.1. Dấu hiệu nhận diện hai lệnh độc lập

- Có hai mã chỉ thị nghiệp vụ riêng.
- Có hai lần xác nhận/chấp thuận riêng của khách hàng hoặc người duyệt.
- Mỗi lệnh có lịch sử phê duyệt và thời điểm chấp nhận riêng.
- Mỗi lệnh có thể có một khoản giữ chỗ, bút toán, phí và tham chiếu thanh toán riêng.
- Tổng số tiền được kiểm tra trên số dư và hạn mức sau khi tính lệnh trước.

### 6.2. Không chỉ dựa vào nội dung giống nhau

Cùng tài khoản nguồn, cùng người nhận, cùng số tiền, cùng nội dung và cùng ngày không đủ để kết luận lệnh trùng. Ngân hàng phải dựa vào mã chỉ thị và bằng chứng xác nhận. Việc phát hiện giao dịch đáng ngờ có thể tạo cảnh báo kiểm tra, nhưng không tự động gộp hai chỉ thị riêng thành một.

## 7. Tác động đến số dư và khoản giữ chỗ

Gửi lại cùng lệnh không được tạo thêm nghĩa vụ giữ tiền. Số dư khả dụng phải phản ánh một khoản giữ chỗ hoặc một bút toán ghi Nợ cho chỉ thị gốc.

### 7.1. Trước khi ghi Nợ

Giả sử A có 50 triệu đồng khả dụng và lệnh chuyển 10 triệu đồng được giữ chỗ.

| Chỉ tiêu | Trước giữ chỗ | Sau giữ chỗ lần đầu | Sau hai lần retry |
|---|---:|---:|---:|
| Số dư sổ cái | 50.000.000 | 50.000.000 | 50.000.000 |
| Giữ chỗ cho lệnh gốc | 0 | 10.000.000 | 10.000.000 |
| Số dư khả dụng | 50.000.000 | 40.000.000 | 40.000.000 |

Số dư khả dụng không được giảm còn 30 triệu đồng sau hai lần retry. Hai lần truyền lại phải tham chiếu khoản giữ chỗ 10 triệu đồng đã có.

### 7.2. Khi chuyển giữ chỗ thành ghi Nợ

Khi lệnh được thực hiện, khoản giữ chỗ được chuyển sang trạng thái đã sử dụng/được tất toán theo quy trình:

- Số dư sổ cái giảm 10 triệu đồng.
- Khoản giữ chỗ của lệnh gốc được tất toán một lần.
- Không vừa giữ chỗ 10 triệu đồng vừa trừ thêm 10 triệu đồng khỏi khả dụng sau khi bút toán ghi Nợ đã phản ánh cùng nghĩa vụ.
- Retry sau ghi Nợ không tạo khoản giữ chỗ mới.

### 7.3. Khi lệnh bị từ chối

Nếu lệnh bị từ chối trước ghi Nợ, ngân hàng giải phóng khoản giữ chỗ. Nếu lệnh đã ghi Nợ rồi mới nhận kết quả từ chối cuối, ngân hàng phải ghi bút toán hoàn theo trạng thái thực tế. Không giải phóng giữ chỗ và ghi Có hoàn thêm một lần cho cùng khoản tiền.

## 8. Phí, hạn mức và quyền phê duyệt

Chống ghi Nợ trùng phải bao gồm cả các tác động phụ của giao dịch.

| Thành phần | Quy tắc với retry cùng lệnh | Quy tắc với hai lệnh độc lập |
|---|---|---|
| Hạn mức giao dịch/ngày | Chỉ tiêu thụ một lần theo lệnh gốc. | Tiêu thụ riêng cho từng lệnh. |
| Phí chuyển tiền | Không thu thêm vì lần truyền lại. | Tính theo biểu phí cho từng giao dịch nếu điều kiện phát sinh. |
| Phí tra soát | Chỉ phát sinh nếu khách hàng yêu cầu dịch vụ tra soát có thu phí và đủ điều kiện. | Tính riêng nếu mỗi lệnh phát sinh yêu cầu dịch vụ độc lập. |
| Quyền phê duyệt | Không yêu cầu phê duyệt lại chỉ vì truyền lại cùng nội dung đã được duyệt. | Mỗi lệnh phải đáp ứng quy tắc phê duyệt riêng hoặc cơ chế phê duyệt lô. |
| Số dư tối thiểu | Không kiểm tra/trừ tiền như một giao dịch mới. | Kiểm tra số dư cập nhật cho từng lệnh. |
| Hạn mức người nhận | Không tiêu thụ hai lần cho cùng khoản nhận. | Tính tổng các khoản nhận độc lập theo quy tắc sản phẩm. |

Nếu biểu phí có phí cho một yêu cầu dịch vụ riêng, ví dụ phí tra soát do khách hàng chủ động yêu cầu, phải phân biệt phí đó với phí chuyển tiền. Không thu phí chuyển tiền lần hai chỉ vì ứng dụng gửi lại cùng lệnh.

### 8.1. Phê duyệt sau khi thay đổi nội dung

Nếu khách hàng đổi số tiền, tài khoản nhận hoặc đồng tiền, nội dung đã xác nhận không còn giống lệnh gốc. Ngân hàng phải yêu cầu xác nhận/phê duyệt lại theo quy tắc. Không sử dụng mã chỉ thị cũ để thay thế nội dung mới.

### 8.2. Hai lệnh đồng thời cùng dùng nguồn tiền

Nếu A có 15 triệu đồng khả dụng và tạo hai lệnh riêng, mỗi lệnh 10 triệu đồng, chỉ một lệnh có thể được giữ chỗ/ghi Nợ nếu không có hạn mức bổ sung. Đây là hai chỉ thị hợp lệ nhưng một lệnh sẽ bị từ chối hoặc chờ theo quy tắc số dư. Không được nhầm kết quả này với chống retry.

## 9. Timeout ở từng thời điểm và cách chứng minh

Timeout có thể xảy ra trước hoặc sau khi ngân hàng đã tạo tác động tài chính. Cách xử lý phải căn cứ trạng thái gốc.

| Thời điểm timeout | Bằng chứng cần tra cứu | Kết quả khi gửi lại cùng lệnh |
|---|---|---|
| Trước khi ngân hàng tiếp nhận | Nhật ký tiếp nhận theo mã chỉ thị. | Nếu chưa có hồ sơ gốc, tiếp nhận chỉ thị một lần; nếu đã có, trả trạng thái gốc. |
| Sau tiếp nhận, trước kiểm tra | Mã chỉ thị và trạng thái đang kiểm tra. | Tiếp tục/tra cứu cùng hồ sơ; không tạo hồ sơ thứ hai. |
| Sau giữ chỗ, trước ghi Nợ | Mã giữ chỗ và số tiền còn hiệu lực. | Trả trạng thái giữ chỗ; không tạo giữ chỗ thứ hai. |
| Sau ghi Nợ, trước gửi thanh toán | Bút toán ghi Nợ và trạng thái lệnh. | Tiếp tục lệnh gốc hoặc trả trạng thái đang xử lý; không ghi Nợ lại. |
| Sau gửi thanh toán, trước phản hồi | Mã tham chiếu tuyến và trạng thái quyết toán. | Tra cứu lệnh gốc; không gửi lệnh thanh toán mới bằng mã khác. |
| Sau quyết toán, trước Ghi Có người nhận | Báo cáo quyết toán và trạng thái ngân hàng nhận. | Tiếp tục xử lý/tra cứu Ghi Có; không tạo khoản thanh toán thứ hai. |
| Sau Ghi Có người nhận, trước phản hồi khách hàng | Sổ phụ người nhận và mã tham chiếu. | Trả trạng thái thành công; không ghi Có lần hai. |
| Sau hoàn tiền, trước phản hồi hoàn | Bút toán hoàn và mã giao dịch hoàn. | Trả trạng thái hoàn gốc; không Ghi Có nguồn lần hai. |

### 9.1. Timeout sau ghi Nợ không phải thất bại

Nếu sổ phụ nguồn đã có bút toán ghi Nợ, ngân hàng phải coi lệnh đã có tác động tài chính. Không được tự giải phóng tiền hoặc cho phép tạo lệnh mới có thể làm trừ tiền lần hai. Cần tra cứu kết quả tại tuyến thanh toán và tiếp tục xử lý giao dịch gốc.

### 9.2. Timeout trước ghi Nợ

Nếu chưa có bút toán ghi Nợ và chưa có khoản giữ chỗ, lệnh có thể vẫn đang kiểm tra hoặc chưa được tiếp nhận. Khi gửi lại cùng chỉ thị, ngân hàng chỉ tạo một hồ sơ gốc. Nếu hai lần truyền đến gần như đồng thời, chỉ một lần được quyền tạo/chuyển trạng thái chỉ thị; lần còn lại nhận kết quả của hồ sơ đó.

### 9.3. Timeout sau khi người nhận đã được Ghi Có

Nếu người nhận đã được Ghi Có nhưng ngân hàng gửi chưa trả được phản hồi cho khách hàng, lần gửi lại phải trả kết quả thành công của giao dịch gốc. Không tạo bút toán Ghi Có hoặc ghi Nợ mới.

## 10. Xử lý lệnh cùng mã nhưng khác nội dung

Một mã chỉ thị phải gắn với nội dung đã được khách hàng xác nhận. Nếu cùng mã nhưng nội dung khác, cần phân loại xung đột.

| Trường thay đổi | Cách xử lý |
|---|---|
| Số tiền | Từ chối xung đột; yêu cầu lệnh mới hoặc sửa theo quy trình có phê duyệt. |
| Tài khoản/người hưởng | Từ chối xung đột; không chuyển sang người nhận mới dưới mã cũ. |
| Đồng tiền | Từ chối xung đột; yêu cầu xác nhận chỉ thị mới và kiểm tra quyền ngoại tệ. |
| Phí/bên chịu phí | Kiểm tra có phải sửa điều khoản trước chấp nhận; không tự đổi sau khi đã khóa phí. |
| Ngày thực hiện | Chỉ sửa theo quy tắc lịch và trạng thái; lưu phiên bản và phê duyệt. |
| Nội dung chuyển tiền | Có thể là dữ liệu mô tả nhưng vẫn phải giữ lịch sử; không thay đổi mã gốc để che khác biệt. |

Nếu chỉ thay đổi trường mô tả không ảnh hưởng nội dung kinh tế, ngân hàng vẫn phải lưu lịch sử. Nếu thay đổi trường ảnh hưởng số tiền, đích, đồng tiền hoặc quyền thanh toán, cần một chỉ thị mới hoặc quy trình sửa lệnh được phép.

## 11. Phân biệt retry với hủy, trả lại và hoàn tiền

Không phải mọi giao dịch xuất hiện sau lệnh gốc đều là retry.

| Nghiệp vụ | Có tạo giao dịch tài chính mới? | Ảnh hưởng số dư |
|---|---|---|
| Retry cùng chỉ thị | Không tạo giao dịch kinh tế mới. | Không thêm lần giữ chỗ/ghi Nợ/Ghi Có/phí. |
| Hủy trước khi ghi Nợ | Không tạo giao dịch chuyển mới; hủy chỉ thị gốc nếu được chấp nhận. | Giải phóng giữ chỗ nếu có. |
| Từ chối sau ghi Nợ | Có bút toán hoàn/đảo theo trạng thái. | Số dư nguồn tăng lại một lần. |
| Return sau quyết toán | Có giao dịch trả lại riêng tham chiếu lệnh gốc. | Tiền về rồi mới hoàn khách hàng theo số thực nhận. |
| Refund thương mại | Là một giao dịch thanh toán mới. | Tạo dòng tiền mới về người gửi nếu hợp lệ. |
| Hai lệnh chuyển độc lập | Hai giao dịch kinh tế riêng. | Có hai lần ghi Nợ và có thể hai lần Ghi Có. |

Một giao dịch return hoặc hoàn tiền không làm cho lệnh gốc biến mất. Sổ phụ phải giữ cả bút toán gốc và bút toán trả lại/hoàn để có thể giải thích số dư.

## 12. Xử lý lệnh trong lô và lệnh định kỳ

Với lô chuyển tiền, cần chống lặp ở cả cấp lô và cấp dòng. Một lô có thể được gửi lại toàn bộ vì khách hàng không nhận được báo cáo, nhưng một số dòng đã thành công, một số bị từ chối và một số đang chờ.

| Cấp | Định danh cần giữ | Quy tắc |
|---|---|---|
| Lô | Mã lô và phiên bản nội dung | Gửi lại cùng lô không tạo batch tài chính thứ hai. |
| Dòng lệnh | Mã giao dịch thành phần | Dòng đã thành công không được ghi Nợ lại. |
| Lần truyền | Mã yêu cầu/tệp truyền | Có thể nhiều lần truyền nhưng liên kết về cùng mã lô/dòng. |
| Kỳ định kỳ | Mã lịch/kỳ thực hiện | Retry của cùng kỳ khác với kỳ thanh toán tiếp theo. |

### 12.1. Gửi lại cùng lô

Nếu lô L có 100 dòng và 95 dòng đã thành công, 3 dòng bị từ chối, 2 dòng đang chờ, lần tải lại cùng lô phải trả trạng thái hiện hữu của từng dòng. Không ghi Nợ lại 95 dòng đã thành công. Hai dòng đang chờ phải được tra cứu trước khi xử lý tiếp.

### 12.2. Kỳ định kỳ mới không phải retry

Lệnh trả lương ngày 25 tháng này và lệnh trả lương ngày 25 tháng sau là hai kỳ riêng, kể cả danh sách và số tiền giống hệt nhau. Định danh cần bao gồm kỳ thực hiện hoặc mã lịch và số kỳ. Không dùng nội dung giống nhau để gộp hai kỳ.

### 12.3. Hai dòng độc lập trong cùng một lô

Nếu cùng một lô có hai dòng riêng cùng chuyển 10 triệu đồng cho một người hưởng, hai dòng vẫn là hai chỉ thị độc lập nếu có hai mã dòng và hai xác nhận. Tổng số tiền cần giữ chỗ/ghi Nợ là 20 triệu đồng cộng phí theo quy tắc.

## 13. Tải cao và nhiều yêu cầu đồng thời

Khi nhiều lần gửi cùng một lệnh đến đồng thời, ngân hàng phải bảo đảm chỉ một yêu cầu tạo tác động tài chính. Khi hai lệnh độc lập đến đồng thời, ngân hàng phải kiểm tra tổng tác động trên số dư và hạn mức cập nhật.

### 13.1. Nhiều retry đồng thời của cùng lệnh

Giả sử ba lần truyền cùng mã chỉ thị đến gần như đồng thời:

- Chỉ một lần được xác lập/chuyển trạng thái chỉ thị gốc.
- Hai lần còn lại liên kết với chỉ thị đã có.
- Chỉ một khoản giữ chỗ được tạo.
- Chỉ một bút toán ghi Nợ được ghi.
- Chỉ một lần tính phí và tiêu thụ hạn mức.
- Tất cả lần truyền nhận cùng kết quả hoặc trạng thái mới nhất.

Không để hai tiến trình cùng kiểm tra “chưa có lệnh” rồi cùng tạo hai hồ sơ giao dịch.

### 13.2. Hai lệnh độc lập đồng thời

Giả sử số dư khả dụng là 15 triệu đồng. Hai lệnh riêng, mỗi lệnh 10 triệu đồng, được xác nhận gần như đồng thời. Ngân hàng phải xử lý theo quy tắc thứ tự/ưu tiên đã công bố. Tối đa một lệnh có thể được giữ chỗ nếu không có hạn mức bổ sung. Lệnh còn lại phải bị từ chối hoặc chờ; không để cả hai cùng sử dụng số dư 15 triệu đồng cũ.

Đây là kiểm soát số dư và hạn mức, không phải chống retry.

### 13.3. Batch chạy lại

Nếu batch bị dừng giữa chừng, ngân hàng phải tra cứu từng mã giao dịch thành phần và bút toán đã ghi. Chỉ tiếp tục dòng chưa xử lý; không chạy lại các dòng thành công như giao dịch mới. Dòng timeout cần tra cứu theo mã gốc trước khi quyết định tiếp tục.

### 13.4. Độ trễ và SLA

Cần xác định SLA riêng cho:

- Tra cứu chỉ thị gốc khi nhận retry.
- Trả trạng thái hiện tại của giao dịch.
- Kiểm tra số dư và hạn mức.
- Giữ chỗ và ghi Nợ.
- Gửi/tra cứu kết quả thanh toán.
- Ghi Có người nhận và trả thông báo.
- Đối soát giao dịch chưa rõ kết quả.

Theo dõi P95/P99 cho phản hồi retry, tỷ lệ retry trả đúng trạng thái gốc, số lần ghi Nợ trùng, số khoản giữ chỗ trùng, tuổi giao dịch chờ và thời gian đối soát. SLA phản hồi retry không đồng nghĩa giao dịch đã thanh toán cuối cùng.

## 14. Đối soát để chứng minh không trừ tiền hai lần

Đối soát cần đi từ mã chỉ thị gốc đến sổ phụ và bút toán. Không chỉ dựa vào số dư cuối ngày.

### 14.1. Bảng đối chiếu một chỉ thị

| Dữ liệu | Giá trị kỳ vọng trong ví dụ | Bằng chứng |
|---|---:|---|
| Mã chỉ thị gốc | 1 mã | Hồ sơ lệnh đã xác nhận |
| Số lần truyền | 3 lần | Nhật ký tiếp nhận |
| Mã giữ chỗ còn hiệu lực | 0 sau khi ghi Nợ | Sổ giữ chỗ |
| Bút toán ghi Nợ tiền chuyển | 1 bút toán 10.000.000 | Sổ phụ tài khoản nguồn |
| Bút toán phí | 1 bút toán 5.000 | Sổ phí |
| Bút toán Ghi Có người nhận | 1 bút toán 10.000.000 | Sổ phụ tài khoản nhận |
| Hạn mức tiêu thụ | 10.000.000 | Hồ sơ hạn mức |
| Kết quả cuối | Thành công | Phản hồi tuyến và mã tham chiếu |

### 14.2. Kiểm tra số dư nguồn

Số dư sau phải giải thích được:

\[
\text{Số dư cuối}
=
\text{Số dư đầu}
- \text{Tổng ghi Nợ hợp lệ}
+ \text{Tổng ghi Có/hoàn hợp lệ}
\]

Với ví dụ một lệnh 10 triệu đồng và phí 5.000 đồng, không có giao dịch khác:

\[
50.000.000 - 10.000.000 - 5.000 = 39.995.000
\]

Nếu số dư thực tế là 29.990.000 đồng, cần kiểm tra có hai lần ghi Nợ và hai lần thu phí hay không. Không kết luận lỗi chỉ từ số dư; phải ghép từng bút toán với mã chỉ thị.

### 14.3. Đối chiếu giữ chỗ

Tại một thời điểm, cùng một chỉ thị không được có hai khoản giữ chỗ đang hiệu lực cho cùng số tiền. Nếu có lịch sử tạo và giải phóng nhiều bản ghi, cần xác định khoản nào là lịch sử, khoản nào còn hiệu lực. Không cộng tất cả bản ghi giữ chỗ trong lịch sử như các khoản đang bị giữ.

### 14.4. Đối chiếu phí và hạn mức

Một lệnh có nhiều lần truyền nhưng chỉ một sự kiện chuyển tiền thành công thì phí giao dịch và hạn mức phải theo một lần xử lý. Nếu có khoản phí dịch vụ riêng do khách hàng yêu cầu tra soát, phải có mã phí và sự kiện riêng, không gộp vào phí chuyển tiền.

### 14.5. Đối chiếu phía người nhận

Số tiền Ghi Có ở phía người nhận phải khớp với số tiền của giao dịch gốc sau khi xét phí theo tuyến. Nếu phía nguồn chỉ có một bút toán ghi Nợ nhưng phía nhận có hai bút toán Ghi Có, cần tra soát ngay và xác định giao dịch Ghi Có trùng. Không tự ghi Nợ lại tài khoản người nhận nếu thiếu quyền thu hồi.

## 15. Sai lệch thường gặp và cách xử lý

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Cùng chỉ thị tạo hai giao dịch | Một mã chỉ thị có hai bút toán ghi Nợ. | Khoanh vùng khoản trùng, đối chiếu trạng thái thanh toán và điều chỉnh/hoàn theo căn cứ. |
| Retry tạo hai khoản giữ chỗ | Số dư khả dụng giảm nhiều lần trước ghi Nợ. | Xác định giữ chỗ gốc, giải phóng khoản trùng và tính lại khả dụng. |
| Retry thu phí hai lần | Cùng mã chỉ thị có nhiều khoản phí chuyển tiền. | Xác định phí hợp lệ, hoàn/điều chỉnh khoản trùng. |
| Retry tiêu thụ hạn mức hai lần | Hạn mức còn lại giảm theo số lần truyền. | Khôi phục hạn mức phần tiêu thụ trùng theo chính sách. |
| Timeout bị coi là từ chối | Giao dịch đã quyết toán nhưng ngân hàng hoàn tiền nguồn. | Tra cứu tuyến; xác định dòng tiền thực tế và xử lý khoản phải thu/điều chỉnh. |
| Hai lệnh độc lập bị gộp | Hai mã chỉ thị riêng nhưng chỉ một lần ghi Nợ. | Kiểm tra hai xác nhận và xử lý lệnh còn thiếu nếu đủ điều kiện. |
| Cùng mã nhưng nội dung đổi | Mã gốc trùng, số tiền/tài khoản nhận khác. | Từ chối xung đột; giữ nội dung gốc và yêu cầu lệnh mới. |
| Hoàn tiền bị thực hiện hai lần | Một lệnh gốc có hai bút toán hoàn cho cùng phần tiền. | Đối chiếu mã hoàn và số tiền đã trả; xử lý khoản hoàn trùng. |
| Giao dịch thành công bị chạy lại trong batch | Batch có dòng đã ghi Nợ lại sau khi khởi động lại. | Đối chiếu mã dòng, giữ trạng thái gốc và chỉ tiếp tục dòng chưa xử lý. |
| Nhật ký thiếu liên kết | Mã lần truyền không trỏ về mã chỉ thị gốc. | Đưa vào tra soát; không kết luận không trùng nếu thiếu bằng chứng liên kết. |

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra khả năng chứng minh retry không tạo thêm lần trừ tiền, đồng thời bảo đảm hai lệnh hợp lệ không bị gộp nhầm. Mức phí, hạn mức và SLA cụ thể lấy theo cấu hình sản phẩm và thỏa thuận dịch vụ.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Một lệnh chuyển được gửi một lần và xử lý thành công. | Có một mã chỉ thị, một lần giữ chỗ/ghi Nợ, một phí theo biểu phí và một kết quả Ghi Có. |
| AC-02 | Cùng một lệnh được gửi lại hai lần sau timeout trước phản hồi. | Ba lần truyền liên kết một mã chỉ thị; chỉ một giao dịch kinh tế và một lần ghi Nợ. |
| AC-03 | Retry đến sau khi lệnh đã giữ chỗ nhưng chưa ghi Nợ. | Trả trạng thái/mã giữ chỗ gốc; không tạo khoản giữ chỗ thứ hai. |
| AC-04 | Retry đến sau khi tài khoản nguồn đã bị ghi Nợ. | Trả trạng thái đang xử lý hoặc kết quả mới nhất; không ghi Nợ lần hai. |
| AC-05 | Retry đến sau khi người nhận đã được Ghi Có. | Trả trạng thái thành công gốc; không Ghi Có người nhận lần hai. |
| AC-06 | Retry đến sau khi lệnh bị từ chối cuối. | Trả cùng kết quả và mã lý do; không tạo giao dịch mới dưới cùng chỉ thị. |
| AC-07 | Cùng mã chỉ thị nhưng số tiền thay đổi. | Từ chối xung đột; không thay thế nội dung gốc hoặc ghi Nợ theo số tiền mới. |
| AC-08 | Cùng mã chỉ thị nhưng tài khoản nhận/đồng tiền thay đổi. | Từ chối xung đột hoặc yêu cầu quy trình sửa lệnh mới có phê duyệt. |
| AC-09 | Hai lệnh độc lập cùng số tiền và người nhận. | Hai mã chỉ thị và hai xác nhận riêng được xử lý riêng; có thể có hai lần ghi Nợ nếu đủ điều kiện. |
| AC-10 | Hai lệnh độc lập đồng thời cạnh tranh cùng số dư nguồn. | Tổng giữ chỗ/ghi Nợ không vượt số dư và hạn mức; kết quả theo thứ tự/quy tắc đã công bố. |
| AC-11 | Ba lần retry đồng thời cùng một mã chỉ thị. | Chỉ một lần tạo tác động tài chính; các lần còn lại trả cùng trạng thái gốc. |
| AC-12 | Timeout sau ghi Nợ nhưng trước gửi tuyến thanh toán. | Tra cứu bút toán và tiếp tục lệnh gốc; không tạo ghi Nợ hoặc lệnh thanh toán mới. |
| AC-13 | Timeout sau gửi tuyến nhưng chưa có phản hồi quyết toán. | Giữ trạng thái chờ, tra cứu mã tham chiếu; không tự hoàn hoặc gửi lệnh mới. |
| AC-14 | Timeout sau khi ngân hàng nhận đã Ghi Có. | Tra cứu sổ phụ người nhận; retry trả thành công và không ghi Có lại. |
| AC-15 | Cùng chỉ thị bị chạy lại trong batch. | Dòng đã xử lý giữ nguyên trạng thái; chỉ tiếp tục dòng chưa xử lý. |
| AC-16 | Phí chuyển tiền được thu khi lệnh thành công. | Retry không tạo thêm phí; hai lệnh độc lập có phí riêng nếu biểu phí quy định. |
| AC-17 | Hạn mức ngày được tính theo số tiền chuyển. | Retry chỉ tiêu thụ hạn mức một lần; hai lệnh riêng tiêu thụ riêng. |
| AC-18 | Lệnh bị từ chối sau khi đã giữ chỗ. | Giữ chỗ được giải phóng một lần; không vừa giải phóng vừa hoàn ghi Nợ nếu chưa ghi Nợ. |
| AC-19 | Lệnh đã ghi Nợ rồi bị từ chối cuối. | Có đúng một bút toán hoàn liên kết với ghi Nợ gốc; số dư được khôi phục đúng một lần. |
| AC-20 | Lệnh thành công rồi phát sinh return. | Giữ lịch sử ghi Nợ/Ghi Có gốc; ghi nhận return riêng, không coi retry là hoàn tiền. |
| AC-21 | Một lệnh có nhiều lần truyền và nhiều mã yêu cầu. | Tất cả lần truyền tra cứu được về cùng mã chỉ thị gốc và cùng kết quả tài chính. |
| AC-22 | Một mã chỉ thị có nhiều khoản giữ chỗ lịch sử, một khoản đã giải phóng. | Chỉ tính khoản còn hiệu lực; số dư khả dụng không bị trừ theo bản ghi lịch sử đã đóng. |
| AC-23 | Đối soát sổ phụ nguồn, sổ phụ đích, phí, hạn mức và nhật ký truyền. | Số bút toán và số tiền khớp; không có lần trừ/thu phí/Ghi Có trùng chưa xử lý. |
| AC-24 | Tải cao với nhiều lệnh độc lập và nhiều retry đồng thời. | Retry cùng mã chỉ tạo một tác động; lệnh độc lập được xét trên số dư cập nhật; P95/P99 đạt SLA. |
| AC-25 | Khách hàng khiếu nại bị trừ tiền hai lần. | Ngân hàng xuất được mã chỉ thị, lần truyền, bút toán, số dư trước/sau và kết quả tuyến để kết luận có hay không có ghi Nợ trùng. |

Một ca nghiệm thu phải lưu dữ liệu trước/sau, mã chỉ thị, mã lần truyền, mã giữ chỗ, mã bút toán, phí, hạn mức, phản hồi thanh toán và kết quả đối soát. Không chấp nhận kết luận “không trùng” chỉ dựa trên giao diện chỉ hiển thị một giao dịch nếu sổ phụ và bút toán chưa được đối chiếu.

## 17. Checklist chứng minh retry không tạo thêm lần trừ tiền

- Khách hàng đã xác nhận một chỉ thị hay hai chỉ thị riêng?
- Mỗi chỉ thị có mã giao dịch gốc riêng không?
- Các lần truyền lại có liên kết về đúng mã gốc không?
- Nội dung của cùng mã có bất biến về tài khoản nguồn, người nhận, số tiền và đồng tiền không?
- Có bao nhiêu khoản giữ chỗ đang hiệu lực cho lệnh?
- Có bao nhiêu bút toán ghi Nợ tiền chuyển trên tài khoản nguồn?
- Có bao nhiêu bút toán Ghi Có tại người nhận?
- Phí chuyển tiền đã thu bao nhiêu lần và theo sự kiện nào?
- Hạn mức đã bị tiêu thụ bao nhiêu lần?
- Timeout xảy ra trước hay sau giữ chỗ, ghi Nợ, gửi tuyến, quyết toán hoặc Ghi Có?
- Kết quả cuối đã được tra cứu bằng mã tham chiếu gốc chưa?
- Nếu lệnh bị từ chối, đã giải phóng giữ chỗ hoặc hoàn ghi Nợ đúng một lần chưa?
- Nếu lệnh được trả lại, khoản return có được tách khỏi retry không?
- Hai lệnh độc lập có hai xác nhận và hai mã riêng không?
- Số dư đầu/cuối có khớp với tổng ghi Nợ, phí và khoản hoàn không?
- Bằng chứng có đủ để giải thích từng lần truyền và từng bút toán không?

Ngân hàng chứng minh được gửi lại không tạo thêm lần trừ tiền khi nhiều lần truyền cùng trỏ về một chỉ thị gốc, chỉ có một tác động tài chính cho chỉ thị đó và mọi trạng thái timeout được tra cứu trước khi xử lý tiếp. Đồng thời, ngân hàng vẫn phải công nhận hai lệnh độc lập khi có hai xác nhận riêng và kiểm tra tổng số tiền trên số dư cập nhật. Bằng chứng cuối cùng phải nằm ở hồ sơ giao dịch, sổ giữ chỗ, sổ phụ, bút toán, phí, hạn mức và kết quả thanh toán, để giải thích chính xác số dư của cả người chuyển lẫn người nhận.

