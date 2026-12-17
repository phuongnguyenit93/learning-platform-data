# Gửi lại sau khi lệnh đã được ghi nợ và chờ xác nhận

## 1. Bản chất nghiệp vụ

Trong chuyển tiền, ngân hàng có thể đã ghi Nợ tài khoản nguồn nhưng chưa nhận được kết quả cuối từ hệ thống thanh toán hoặc ngân hàng nhận. Khách hàng nhìn thấy tiền đã giảm, trong khi trạng thái người thụ hưởng đã nhận tiền hay chưa vẫn chưa được xác nhận. Tình huống này thường xảy ra khi phản hồi bị timeout, kênh giao dịch mất kết nối, thông điệp xác nhận đến chậm hoặc một bên đã xử lý nhưng bên còn lại chưa cập nhật trạng thái.

Khi khách hàng hoặc kênh gửi lại yêu cầu, ngân hàng phải xác định yêu cầu đó có phải **lần truyền lại của cùng một chỉ thị thanh toán** hay là **một chỉ thị thanh toán mới được khách hàng xác nhận độc lập**. Đây là hai trường hợp có tác động số dư khác nhau:

- Gửi lại cùng chỉ thị: chỉ tiếp tục tra cứu/trả trạng thái hoặc truyền lại thông điệp gốc theo quy tắc; không ghi Nợ tài khoản nguồn lần thứ hai và không tạo nghĩa vụ thanh toán thứ hai.
- Lệnh mới độc lập: nếu khách hàng chủ động lập và xác nhận một lệnh khác, ngân hàng kiểm tra lại số dư, hạn mức và quyền phê duyệt; nếu hợp lệ thì ghi Nợ thêm một lần cho lệnh mới.

Không được xem một giao dịch là thất bại chỉ vì khách hàng chưa nhận được thông báo. Cũng không được xem một lần gửi lại là lệnh mới chỉ vì thời điểm nhận yêu cầu khác nhau. Mốc ghi Nợ, gửi thông điệp, clearing, settlement và ghi Có người thụ hưởng phải được theo dõi riêng theo quy tắc của sản phẩm và hệ thống thanh toán.

Bài này tập trung vào nghiệp vụ sau khi tài khoản nguồn đã bị ghi Nợ và lệnh đang chờ xác nhận: nhận diện chỉ thị gốc, giữ nguyên tác động tài chính, xác định trạng thái thực tế, xử lý hoàn tiền và đối soát. Các khái niệm BA cơ bản và kỹ thuật hệ thống chung không thuộc phạm vi.

## 2. Các định danh phải phân biệt

### 2.1. Mã chỉ thị thanh toán và mã lần truyền

Một lệnh có thể được truyền nhiều lần qua các kênh nhưng vẫn là một nghĩa vụ thanh toán. Ngân hàng cần phân biệt ít nhất:

| Định danh | Ý nghĩa nghiệp vụ | Cách sử dụng |
|---|---|---|
| Mã chỉ thị của khách hàng | Định danh duy nhất cho ý định chuyển tiền đã được khách xác nhận | Dùng để nhận diện cùng một lệnh qua các lần gửi lại |
| Mã giao dịch ngân hàng | Tham chiếu nội bộ được gán khi ngân hàng tiếp nhận lệnh | Liên kết hồ sơ, bút toán, trạng thái và tra soát |
| Mã lần truyền/yêu cầu kênh | Định danh một lần gửi dữ liệu từ ứng dụng/quầy tới ngân hàng | Có thể khác nhau giữa các lần retry; không tự tạo nghĩa vụ tài chính mới |
| Mã end-to-end/đối tác | Tham chiếu xuyên suốt hoặc mã lệnh tại hệ thống thanh toán/đối tác | Liên kết thông điệp, clearing, settlement và xác nhận người nhận |
| Mã bút toán | Định danh lần ghi Nợ, ghi Có hoặc bút toán điều chỉnh | Chứng minh tác động sổ cái đã thực hiện |

Ví dụ: khách hàng xác nhận lệnh `TR-1001`. Ứng dụng gửi lần đầu bằng request `REQ-01`, bị timeout rồi gửi lại bằng `REQ-02`. Nếu cả hai lần đều tham chiếu `TR-1001`, đây vẫn là một chỉ thị. `REQ-02` là lần truyền khác, không phải lệnh chuyển tiền thứ hai.

### 2.2. Khóa nhận diện lệnh gốc

Ngân hàng phải lưu một định danh nghiệp vụ ổn định cho chỉ thị đã được xác nhận. Khi nhận lại cùng định danh, ngân hàng tra cứu giao dịch gốc và đối chiếu các dữ liệu không được thay đổi:

- Tài khoản nguồn và chủ thể ra lệnh.
- Người thụ hưởng và tài khoản nhận.
- Số tiền, đồng tiền và loại giao dịch.
- Phí, tỷ giá và cách chịu phí đã xác nhận.
- Nội dung/mục đích có ảnh hưởng đến điều kiện thanh toán.
- Thời điểm, kênh và bằng chứng xác thực/phê duyệt ban đầu.

Nếu cùng mã nhưng dữ liệu tài chính hoặc người thụ hưởng thay đổi, ngân hàng phải trả lỗi xung đột và yêu cầu khách lập lệnh mới hoặc sửa đổi theo quy trình được phép. Không ghi đè thông tin lệnh gốc để biến một lần gửi lại thành giao dịch khác.

### 2.3. Không nhận diện trùng chỉ bằng nội dung giống nhau

Hai lệnh độc lập có thể cùng tài khoản nguồn, người nhận, số tiền, đồng tiền và nội dung chuyển. Những thuộc tính giống nhau không đủ chứng minh đó là retry. Ngược lại, một lệnh gốc có thể được truyền lại với mã request mới, thời điểm mới hoặc qua kênh khác.

Ưu tiên đối chiếu mã chỉ thị gốc và tham chiếu xuyên suốt. Không tự gộp hai lệnh chỉ vì cùng số tiền/người nhận trong một khoảng thời gian ngắn. Nếu thiếu mã định danh đáng tin cậy và không thể xác định giao dịch cũ đã xử lý hay chưa, đưa vào tra soát; không tự tạo bút toán mới dựa trên phỏng đoán.

## 3. Trạng thái sau khi ghi Nợ

### 3.1. Phân biệt các mốc

| Trạng thái | Ý nghĩa | Khách hàng cần được thông báo |
|---|---|---|
| `ACCEPTED` | Ngân hàng đã chấp nhận chỉ thị sau kiểm tra | Đã tiếp nhận/chấp nhận lệnh, chưa khẳng định người nhận đã có tiền |
| `DEBITED` | Tài khoản nguồn đã được ghi Nợ thành công | Tiền đã giảm trên số dư ghi sổ |
| `SENT` | Thông điệp thanh toán đã được gửi tới hệ thống/đối tác | Lệnh đang được xử lý ở tuyến thanh toán |
| `PENDING_CONFIRMATION` | Đã ghi Nợ/gửi lệnh nhưng chưa có kết quả cuối đáng tin cậy | Đang chờ xác nhận; không nên gửi lệnh mới cho cùng ý định |
| `CLEARED` | Lệnh đã qua bước clearing theo quy tắc hệ thống | Nghĩa vụ đã được xác định, có thể vẫn chờ settlement |
| `SETTLED` | Nghĩa vụ liên ngân hàng đã được quyết toán theo quy tắc | Tiền đã được quyết toán giữa các thành viên; cần kiểm tra mốc ghi Có người nhận theo sản phẩm |
| `CREDITED` | Ngân hàng nhận đã ghi Có tài khoản người thụ hưởng | Người nhận đã được ghi Có; khả năng sử dụng tiền còn phụ thuộc hạn chế tài khoản |
| `REJECTED` | Lệnh bị từ chối với kết quả cuối theo quy tắc | Cần xác định tiền đã được giải phóng/hoàn trả hay chưa |
| `RETURN_PENDING` | Đang xử lý yêu cầu hoàn trả | Chưa được thông báo là tiền đã về tài khoản nguồn |
| `RETURNED` | Tiền hoàn trả đã được xác nhận và ghi Có lại cho khách hàng | Số dư nguồn đã được phục hồi theo bút toán hoàn trả |
| `UNKNOWN`/`PENDING_RECONCILIATION` | Chưa xác định được kết quả từ các nguồn có thẩm quyền | Đang tra soát; chưa kết luận thành công hay thất bại |

Tên mã trạng thái có thể khác theo hệ thống. Điều quan trọng là phân biệt trạng thái ghi Nợ khách hàng với trạng thái clearing, settlement và ghi Có người thụ hưởng. `DEBITED` không đồng nghĩa `CREDITED`; `RETURN_PENDING` không đồng nghĩa `RETURNED`; timeout không phải bằng chứng `REJECTED`.

### 3.2. Ghi Nợ thành công nhưng chưa có xác nhận

Khi sổ cái đã ghi Nợ, ngân hàng phải lưu mã bút toán và thời điểm ghi nhận. Lệnh chuyển vẫn tiếp tục được theo dõi bằng mã gốc cho tới khi có kết quả cuối. Nếu kênh không nhận được ACK, ngân hàng tra cứu trạng thái của chính lệnh đó.

Trong giai đoạn chờ:

- Số dư ghi sổ của tài khoản nguồn đã giảm theo bút toán ghi Nợ.
- Khoản tiền được theo dõi ở nghĩa vụ chuyển tiền/chờ quyết toán hoặc trạng thái tương ứng theo mô hình kế toán.
- Khách hàng không được yêu cầu ghi Nợ lần nữa chỉ để nhận lại thông báo.
- Ngân hàng không được hoàn tiền chỉ vì chưa có phản hồi nếu chưa xác định lệnh đã thất bại và tiền chưa được chuyển đi.

### 3.3. Ghi Nợ chưa rõ kết quả

Có trường hợp lệnh ghi Nợ đã gửi vào sổ cái nhưng phản hồi từ sổ cái về kênh bị timeout. Khi đó, ngay cả việc ghi Nợ thành công hay chưa cũng chưa rõ. Ngân hàng phải tra cứu bằng mã chỉ thị/mã bút toán gốc trước khi thử lại. Không được mặc định timeout nghĩa là bút toán chưa chạy.

Nếu tra cứu xác nhận chưa có bút toán và không có giao dịch đang xử lý, ngân hàng có thể tiếp tục xử lý lệnh gốc theo điều kiện còn hiệu lực. Nếu đã có bút toán, phải tiếp tục từ trạng thái hiện tại, không tạo lần ghi Nợ mới.

## 4. Quy trình xử lý khi khách hàng gửi lại

### 4.1. Nhận yêu cầu gửi lại

Khi nhận yêu cầu có khả năng là retry, ngân hàng cần:

1. Xác thực khách hàng/kênh và lấy mã chỉ thị gốc.
2. Tra cứu lệnh gốc theo mã chỉ thị, mã ngân hàng và tham chiếu xuyên suốt.
3. Đối chiếu tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền và dữ liệu đã xác nhận.
4. Đọc trạng thái sổ cái, trạng thái gửi, clearing, settlement và xác nhận ghi Có nếu có.
5. Xác định bút toán ghi Nợ đã được tạo hay chưa và có bao nhiêu lần.
6. Trả trạng thái hiện tại hoặc tiếp tục xử lý lệnh gốc theo quy tắc.
7. Chỉ tạo một giao dịch tài chính mới khi có chỉ thị mới độc lập được khách hàng xác nhận.

### 4.2. Hành vi theo trạng thái lệnh gốc

| Trạng thái lệnh gốc khi nhận retry | Hành động đúng |
|---|---|
| Đã tiếp nhận, chưa ghi Nợ | Tiếp tục kiểm tra lệnh gốc; chỉ ghi Nợ một lần khi đủ điều kiện |
| Đang xử lý ghi Nợ, kết quả chưa rõ | Tra cứu sổ cái theo mã gốc; không phát sinh bút toán mới |
| Đã ghi Nợ, chưa gửi thông điệp | Tiếp tục gửi thông điệp của lệnh gốc nếu điều kiện còn hiệu lực; không ghi Nợ lại |
| Đã gửi, chưa có ACK | Tra cứu hệ thống thanh toán/đối tác; nếu cần truyền lại, dùng tham chiếu gốc để nhận diện cùng giao dịch |
| Clearing thành công, chờ settlement | Trả trạng thái đang chờ; không tạo lệnh thanh toán thứ hai |
| Settlement thành công, chờ xác nhận ghi Có | Tra soát ngân hàng nhận; không ghi Nợ lại và không kết luận thất bại |
| Người nhận đã ghi Có | Trả kết quả thành công của lệnh gốc; không tạo thêm bút toán |
| Đã bị từ chối cuối và tiền chưa được ghi Nợ | Trả từ chối; không tạo giao dịch mới nếu khách chưa xác nhận |
| Đã bị từ chối cuối nhưng nguồn đã ghi Nợ | Kiểm tra bút toán hoàn/giải phóng; chỉ báo tiền đã về khi số dư đã được phục hồi |
| Đang hoàn trả | Trả trạng thái hoàn trả đang xử lý; không khởi tạo hoàn trả hoặc ghi Nợ mới |
| Đã hoàn trả | Trả trạng thái và tham chiếu hoàn tiền; không hoàn lần hai |
| Không tìm thấy hoặc trạng thái mâu thuẫn | Chuyển tra soát, giữ mã gốc và không tạo giao dịch thay thế theo suy đoán |

### 4.3. Truyền lại thông điệp thanh toán

Nếu lệnh gốc đã ghi Nợ nhưng chưa được gửi đi do lỗi ở bước truyền, ngân hàng có thể tiếp tục gửi lệnh gốc. Nếu thông điệp có thể đã tới hệ thống thanh toán nhưng ACK bị mất, trước hết phải tra cứu bằng tham chiếu gốc. Trường hợp quy tắc hệ thống cho phép truyền lại, bản tin truyền lại phải giữ định danh giao dịch gốc để hệ thống nhận biết đây là cùng một nghĩa vụ.

Không tạo mã giao dịch thanh toán mới chỉ để vượt lỗi timeout. Nếu hệ thống thanh toán yêu cầu mã lần truyền mới, mã mới đó vẫn phải được liên kết với cùng mã chỉ thị và mã end-to-end gốc; nó không được tạo một khoản ghi Nợ hay nghĩa vụ thanh toán khác.

## 5. Phân biệt retry với lệnh chuyển tiền mới

### 5.1. Retry cùng chỉ thị

Khách hàng tạo lệnh `TR-1001` chuyển 8.000.000 VND từ tài khoản A đến B. Ngân hàng đã ghi Nợ A 8 triệu đồng, gửi thông điệp nhưng phản hồi bị timeout. Ứng dụng gửi lại cùng mã chỉ thị `TR-1001`, cùng người nhận và cùng số tiền.

Đây là một chỉ thị được truyền lại. Ngân hàng tra cứu và trả trạng thái hiện tại. Nếu lệnh đã ghi Nợ, số dư ghi sổ A vẫn chỉ giảm 8 triệu đồng. Nếu lệnh đã được ghi Có cho B, retry chỉ trả trạng thái thành công; không ghi Nợ A thêm và không ghi Có B thêm.

### 5.2. Hai lệnh hợp lệ có nội dung giống nhau

Khách hàng chủ động xác nhận hai lệnh độc lập `TR-2001` và `TR-2002`, mỗi lệnh chuyển 8.000.000 VND từ A đến B. Hai mã chỉ thị khác nhau và khách hàng xác nhận riêng từng lần.

Đây là hai nghĩa vụ thanh toán riêng. Nếu mỗi lệnh đáp ứng số dư, hạn mức, quyền phê duyệt và điều kiện người nhận, ngân hàng ghi Nợ A hai lần, mỗi lần 8 triệu đồng, và xử lý hai giao dịch riêng. Không được tự động gộp thành một lệnh chỉ vì thông tin giống nhau.

| Tiêu chí | Retry cùng lệnh | Hai lệnh mới độc lập |
|---|---|---|
| Mã chỉ thị | Cùng mã `TR-1001` | Hai mã `TR-2001`, `TR-2002` |
| Ý định khách hàng | Một lần chuyển được gửi lại | Hai lần chuyển được xác nhận riêng |
| Hồ sơ giao dịch | Một hồ sơ gốc, nhiều lần truyền | Hai hồ sơ và hai xác nhận |
| Kiểm tra số dư | Không kiểm tra để ghi Nợ thêm; tra cứu bút toán gốc | Kiểm tra lại số dư sau từng lệnh |
| Ghi Nợ tài khoản A | Tối đa một lần cho lệnh gốc | Một lần cho mỗi lệnh hợp lệ |
| Ghi Có tài khoản B | Tối đa một lần cho lệnh gốc | Một lần cho mỗi lệnh thành công |
| Hạn mức/quyền duyệt | Không tiêu thụ lại cho cùng lệnh | Tính riêng theo từng lệnh và chính sách hạn mức |

### 5.3. Khách hàng bấm “chuyển lại” hay “tạo lệnh mới”

Nội dung nút trên kênh phải phản ánh đúng nghiệp vụ:

- “Kiểm tra trạng thái” hoặc “Thử lại yêu cầu” phải tham chiếu lệnh gốc.
- “Tạo giao dịch mới” phải tạo mã chỉ thị mới và yêu cầu khách xác nhận lại người nhận, số tiền, phí và điều kiện.
- Nếu lệnh cũ đang `PENDING_CONFIRMATION`, kênh cần cảnh báo rõ tiền đã bị ghi Nợ và kết quả chưa xác định trước khi khách chủ động lập một lệnh mới.

Không dùng một nút “Gửi lại” mơ hồ khiến khách tưởng đang truy vấn lệnh cũ nhưng ngân hàng lại tạo một lệnh mới. Nếu khách vẫn muốn chuyển thêm lần nữa, phải thể hiện đó là giao dịch thứ hai và yêu cầu xác nhận riêng.

## 6. Tác động đến số dư và bút toán

### 6.1. Trường hợp ngân hàng ghi Nợ trước khi quyết toán

Khách hàng A chuyển 8.000.000 VND sang ngân hàng khác. Khi ghi Nợ thành công, bút toán minh họa tại ngân hàng chuyển:

| Tài khoản kế toán | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A | 8.000.000 | |
| Phải trả chuyển tiền/chờ quyết toán | | 8.000.000 |

Số dư ghi sổ A giảm 8 triệu đồng. Khoản phải trả chuyển tiền tăng 8 triệu đồng và được theo dõi tới khi settlement hoặc xử lý hoàn trả. Retry cùng mã không tạo bút toán này lần thứ hai.

Khi settlement liên ngân hàng hoàn tất, bút toán giản lược:

| Tài khoản kế toán | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả chuyển tiền/chờ quyết toán | 8.000.000 | |
| Tiền gửi thanh toán tại ngân hàng quyết toán | | 8.000.000 |

Khoản phải trả được tất toán theo kết quả quyết toán. Trạng thái người thụ hưởng được ghi Có cần được xác nhận riêng theo quy tắc hệ thống.

### 6.2. Trường hợp giữ tiền trước, ghi Nợ sau

Một số sản phẩm giữ tiền trước khi ghi Nợ sổ cái. Khi giữ 8 triệu đồng:

- Số dư ghi sổ A chưa giảm nếu mới chỉ tạo khoản giữ.
- Số dư khả dụng giảm 8 triệu đồng.
- Khoản giữ phải gắn với mã lệnh gốc và không được tạo thêm khi retry.

Khi ghi Nợ cuối cùng, ngân hàng giải phóng khoản giữ tương ứng và ghi Nợ tiền gửi đúng một lần. Không vừa duy trì khoản giữ vừa trừ thêm lần nữa vào số dư khả dụng sau khi đã ghi Nợ. Cách tính số dư khả dụng phải tránh tính trùng cùng một khoản tiền.

### 6.3. Hai lệnh độc lập cùng tài khoản nguồn

Giả sử A có số dư ghi sổ 30 triệu đồng, không có khoản giữ/hạn chế khác. Khách xác nhận hai lệnh riêng, mỗi lệnh 8 triệu đồng:

| Thời điểm | Số dư ghi sổ A | Giao dịch |
|---|---:|---|
| Ban đầu | 30.000.000 | Chưa có lệnh |
| Sau `TR-2001` ghi Nợ | 22.000.000 | Ghi Nợ 8 triệu lần thứ nhất |
| Sau `TR-2002` ghi Nợ | 14.000.000 | Ghi Nợ 8 triệu lần thứ hai |
| Retry `TR-2001` | 14.000.000 | Không thay đổi số dư |

Hai lệnh hợp lệ làm số dư giảm tổng cộng 16 triệu đồng. Retry lệnh thứ nhất không làm số dư giảm thêm. Nếu số dư khả dụng sau lệnh thứ nhất không đủ cho lệnh thứ hai, lệnh thứ hai phải bị từ chối/chờ theo chính sách; việc hai lệnh độc lập không bảo đảm cả hai đều thành công.

### 6.4. Phí chuyển tiền

Nếu phí 5.000 VND được thu cùng lệnh gốc, phí cũng chỉ được thu một lần cho chỉ thị đó. Bút toán minh họa:

| Tài khoản kế toán | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A | 5.000 | |
| Thu nhập phí dịch vụ | | 5.000 |

Nếu retry cùng mã, không thu phí lần hai. Nếu khách tạo lệnh mới độc lập, phí được tính lại theo biểu phí áp dụng cho lệnh mới và phải được thông báo/xác nhận.

## 7. Quyền phê duyệt, hạn mức và xác thực

### 7.1. Retry không phải một lần phê duyệt mới

Khi retry được xác định là cùng chỉ thị, ngân hàng sử dụng kết quả xác thực và phê duyệt đã gắn với lệnh gốc, nếu chúng còn hiệu lực theo chính sách. Không yêu cầu khách ký duyệt lại chỉ vì kênh cần truyền lại hoặc tra cứu trạng thái. Cũng không tiêu thụ hạn mức giao dịch lần thứ hai cho cùng một lệnh.

Nếu phê duyệt gốc đã hết hiệu lực, lệnh đã bị hủy hoặc điều kiện quan trọng thay đổi, phải xử lý theo quy tắc sửa đổi/hủy và phê duyệt lại; không âm thầm tái sử dụng một phê duyệt không còn hiệu lực.

### 7.2. Lệnh mới phải kiểm tra lại

Hai lệnh có mã riêng là hai nghĩa vụ riêng. Với lệnh thứ hai, ngân hàng phải kiểm tra:

- Số dư khả dụng sau khi lệnh thứ nhất đã ghi Nợ/giữ tiền.
- Hạn mức theo giao dịch, ngày, kênh, khách hàng và người thụ hưởng.
- Quyền lập lệnh và quyền phê duyệt của người dùng.
- Quy tắc phê duyệt kép hoặc cấp duyệt theo số tiền cộng dồn nếu chính sách quy định.
- Cảnh báo giao dịch bất thường và kiểm soát tuân thủ.

Không được dùng kết quả kiểm tra số dư hoặc phê duyệt của lệnh thứ nhất để mặc nhiên chấp nhận lệnh thứ hai.

### 7.3. Thay đổi dữ liệu sau khi ghi Nợ

Nếu khách muốn đổi người nhận, số tiền hoặc đồng tiền sau khi lệnh đã ghi Nợ, đây là yêu cầu sửa đổi/hủy chứ không phải retry. Ngân hàng phải xác định lệnh cũ còn có thể dừng hay không. Nếu đã settlement hoặc người nhận đã ghi Có, không thể sửa lịch sử giao dịch; việc thu hồi/hoàn trả phải theo quy trình riêng và có căn cứ.

## 8. Xử lý kết quả cuối và hoàn tiền

### 8.1. Lệnh thành công

Khi có xác nhận cuối phù hợp với quy tắc sản phẩm, ngân hàng cập nhật trạng thái lệnh gốc, lưu mã settlement/ghi Có và thông báo khách hàng. Nếu khách retry sau đó, ngân hàng trả lại trạng thái và tham chiếu của giao dịch gốc; không tạo bút toán mới.

### 8.2. Lệnh thất bại trước khi quyết toán

Nếu lệnh bị từ chối cuối cùng trước settlement nhưng tài khoản nguồn đã ghi Nợ, ngân hàng phải hoàn lại số tiền theo quy trình. Với bút toán ở mục 6.1, bút toán hoàn tiền giản lược:

| Tài khoản kế toán | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả chuyển tiền/chờ quyết toán | 8.000.000 | |
| Tiền gửi khách hàng A | | 8.000.000 |

Sau khi bút toán ghi Có lại tài khoản A thành công, số dư ghi sổ được phục hồi 8 triệu đồng. Nếu mới gửi yêu cầu hoàn tiền nhưng chưa ghi Có, trạng thái phải là `RETURN_PENDING`, chưa phải `RETURNED`.

### 8.3. Đã settlement nhưng người nhận không được ghi Có

Nếu ngân hàng chuyển đã quyết toán nhưng ngân hàng nhận không thể ghi Có do tài khoản đóng/sai thông tin, tiền có thể được giữ ở tài khoản chờ tại ngân hàng nhận hoặc được hoàn trả theo quy tắc hệ thống. Ngân hàng chuyển không được tự ghi Có lại A ngay khi gửi yêu cầu tra soát.

Chỉ khi xác nhận tiền đã quay về hoặc có căn cứ hạch toán hoàn trả theo thỏa thuận, ngân hàng mới ghi Có lại khách hàng. Bút toán nhận tiền hoàn về và bút toán ghi Có khách hàng phải được liên kết với mã giao dịch gốc; không xóa bút toán ghi Nợ ban đầu.

### 8.4. Không hoàn tiền khi kết quả còn chưa rõ

Nếu lệnh ở trạng thái `UNKNOWN` hoặc `PENDING_CONFIRMATION`, ngân hàng chưa có căn cứ kết luận tiền chưa tới người nhận. Hoàn tiền ngay có thể làm khách nhận được cả tiền chuyển ban đầu lẫn tiền hoàn, tạo rủi ro chi trả hai lần. Cần tra soát settlement, ngân hàng nhận và sổ phụ trước khi hoàn.

## 9. Các tình huống cần xử lý

| Tình huống | Cách xử lý nghiệp vụ | Tác động số dư |
|---|---|---|
| Khách gửi lại cùng mã sau khi ghi Nợ | Tra cứu lệnh gốc, trả trạng thái; không ghi Nợ lần hai | Không phát sinh biến động mới |
| Khách gửi lại cùng mã, lần ghi Nợ đầu chưa rõ kết quả | Tra cứu sổ cái theo mã gốc; tiếp tục lệnh gốc nếu chưa ghi Nợ | Tối đa một lần ghi Nợ |
| Đã ghi Nợ nhưng chưa gửi thông điệp | Tiếp tục gửi lệnh gốc; giữ trạng thái chờ | Không ghi Nợ thêm |
| Đã gửi nhưng ACK mất | Tra cứu đối tác; truyền lại cùng tham chiếu nếu được phép | Không tạo nghĩa vụ thứ hai |
| Settlement thành công nhưng chưa có xác nhận ghi Có | Tra soát ngân hàng nhận | Không ghi Nợ/hoàn tiền thêm |
| Đã ghi Có người nhận, phản hồi về nguồn bị mất | Trả trạng thái thành công của lệnh gốc | Không ghi Nợ nguồn hay ghi Có đích lần hai |
| Từ chối cuối trước settlement, nguồn đã ghi Nợ | Ghi Có hoàn tiền theo quy trình | Số dư nguồn tăng lại đúng một lần |
| Đã gửi yêu cầu hoàn tiền nhưng chưa ghi Có nguồn | Giữ `RETURN_PENDING` | Số dư nguồn chưa tăng |
| Hai mã lệnh riêng cùng số tiền/người nhận | Xử lý độc lập và kiểm tra số dư sau từng lệnh | Có thể ghi Nợ hai lần |
| Hai lệnh mới nhưng lệnh thứ hai thiếu số dư | Từ chối/chờ lệnh thứ hai theo chính sách | Chỉ lệnh đầu làm giảm số dư |
| Cùng mã nhưng đổi người nhận/số tiền | Từ chối xung đột, yêu cầu chỉ thị mới/sửa đổi hợp lệ | Không phát sinh bút toán mới |
| Không tìm được trạng thái từ các bên | Chuyển tra soát và giữ mã gốc | Không ghi Nợ/ghi Có/hoàn tiền theo suy đoán |

## 10. Giao dịch chưa rõ kết quả và đối soát

### 10.1. Các nguồn dữ liệu phải đối chiếu

Để kết luận lệnh đã đi đến đâu, ngân hàng đối chiếu ít nhất:

- Hồ sơ chỉ thị khách hàng và xác nhận/phê duyệt gốc.
- Sổ phụ tài khoản nguồn và mã bút toán ghi Nợ.
- Sổ theo dõi khoản phải trả/chờ quyết toán.
- Nhật ký gửi thông điệp và phản hồi từ hệ thống thanh toán.
- Trạng thái clearing, settlement và tài khoản quyết toán.
- Xác nhận ghi Có hoặc thông tin từ ngân hàng nhận.
- Bút toán hoàn trả/đảo và sổ phụ tài khoản nguồn nếu có.

Không lấy một màn hình kênh hoặc một ACK đơn lẻ làm bằng chứng duy nhất nếu trạng thái tài chính chưa được xác nhận. Số dư và bút toán sổ cái là căn cứ để xác định tiền đã bị ghi Nợ; sao kê/quyết toán và xác nhận ngân hàng nhận là căn cứ cho các mốc tiếp theo.

### 10.2. Đối soát theo mã lệnh

Mỗi lệnh cần đối chiếu:

| Nội dung | Điều kiện khớp |
|---|---|
| Mã chỉ thị gốc | Duy nhất cho một ý định thanh toán |
| Mã lần truyền | Có thể nhiều mã nhưng đều liên kết về cùng mã gốc khi retry |
| Số tiền/đồng tiền/người nhận | Không thay đổi giữa các lần truyền của cùng chỉ thị |
| Bút toán ghi Nợ | Tối đa một bút toán ghi Nợ cuối cùng cho một lệnh gốc |
| Nghĩa vụ thanh toán | Không có hai khoản phải trả do cùng một chỉ thị |
| Clearing/settlement | Một kết quả nghiệp vụ cho lệnh gốc, các lần truyền lặp không tạo nghĩa vụ mới |
| Ghi Có người nhận | Tối đa một lần ghi Có cuối cùng cho một lệnh, trừ cơ chế chi một phần được quy định rõ |
| Hoàn trả | Chỉ ghi Có lại nguồn sau khi đáp ứng điều kiện hoàn tiền và không quá một lần |

### 10.3. Xử lý chênh lệch

- Có hai bút toán ghi Nợ cùng mã gốc: xác minh bản ghi nào là trùng, kiểm tra nghĩa vụ chuyển đi và hoàn lại phần ghi Nợ trùng theo thẩm quyền.
- Có một bút toán ghi Nợ nhưng hai thông điệp thanh toán khác mã: tra cứu hệ thống thanh toán và ngân hàng nhận; xác định có nguy cơ ghi Có trùng và yêu cầu chặn/thu hồi theo quy tắc.
- Có hai mã chỉ thị riêng nhưng chỉ một bút toán: xác minh từng ý định; không gộp hoặc tự tạo bút toán còn thiếu nếu lệnh chưa được chấp nhận.
- Có ghi Nợ nhưng không có khoản phải trả tương ứng: kiểm tra lỗi hạch toán và tạo bút toán điều chỉnh có phê duyệt.
- Có khoản phải trả đã tất toán nhưng không có settlement: tra soát tài khoản quyết toán và trạng thái đối tác.
- Đã hoàn tiền nhưng lệnh gốc sau đó được xác nhận đã ghi Có người nhận: xử lý sai lệch theo quy trình thu hồi, không tự động ghi Nợ lại khách hàng.

Mọi điều chỉnh phải có lý do, mã giao dịch gốc, người lập/duyệt, bút toán liên quan và dấu vết đối soát. Không xóa lịch sử retry hoặc ghi đè trạng thái cũ.

## 11. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, cùng một lệnh có thể được gửi lại nhiều lần do kênh phản hồi chậm. Đồng thời, khách hàng có thể chủ động tạo thêm lệnh mới. Ngân hàng phải xử lý đúng cả hai tình huống mà không khóa nhầm các giao dịch độc lập.

Yêu cầu nghiệp vụ cần xác định:

- SLA p95/p99 cho tra cứu trạng thái lệnh gốc và trả kết quả retry.
- Thời gian tối đa từ ghi Nợ đến khi nhận ACK, clearing, settlement và xác nhận ghi Có theo từng tuyến.
- Số lệnh `PENDING_CONFIRMATION` theo giá trị, tuổi giao dịch và đối tác.
- Thời hạn tự động chuyển lệnh chưa rõ sang hàng đợi tra soát.
- Khả năng xử lý nhiều retry đồng thời cùng mã mà chỉ có một lần ghi Nợ.
- Khả năng xử lý hai mã mới cùng lúc trên một tài khoản với kiểm tra số dư/hạn mức tuần tự, chính xác.
- Tính nhất quán giữa số dư ghi sổ, số dư khả dụng, khoản giữ, khoản phải trả và trạng thái lệnh.

Ví dụ mục tiêu tham chiếu có thể là p95 dưới 1 giây cho truy vấn trạng thái nội bộ và p99 dưới 3 giây khi tải bình thường. Đây chỉ là giả định để xây dựng SLA; mốc chính thức phải dựa trên đo tải, tuyến thanh toán và cam kết đối tác. Không đặt SLA xác nhận settlement ngắn hơn thời gian xử lý thực tế của hệ thống thanh toán.

Các nguyên tắc kiểm soát:

- Một mã chỉ thị chỉ được ghi Nợ một lần, kể cả khi nhiều retry đến đồng thời.
- Hai mã chỉ thị khác nhau không bị loại bỏ chỉ vì nội dung giống nhau.
- Việc cập nhật số dư và trạng thái ghi Nợ phải nhất quán; không trả “đã ghi Nợ” nếu bút toán chưa được xác nhận.
- Không tính trừ hai lần một khoản đang giữ và đã ghi Nợ.
- Không tự hoàn tiền khi trạng thái settlement chưa rõ.
- Khi tra cứu quá hạn, chuyển xử lý theo hàng đợi và giữ nguyên mã gốc.

## 12. Thông tin khách hàng cần nhìn thấy

Khi tiền đã bị ghi Nợ nhưng chưa có kết quả cuối, thông báo cần nói rõ:

- Số tiền đã ghi Nợ và thời điểm ghi Nợ.
- Mã giao dịch gốc để tra cứu.
- Trạng thái đang chờ xác nhận.
- Khách có thể kiểm tra trạng thái bằng mã gốc; không nên tạo lệnh mới nếu chỉ muốn kiểm tra lệnh trước.
- Thời gian dự kiến cập nhật hoặc kênh tra soát theo cam kết dịch vụ.

Không hiển thị “thất bại” nếu chưa có kết quả cuối. Không hiển thị “thành công” nếu sản phẩm yêu cầu xác nhận ghi Có nhưng mới chỉ có ACK gửi đi. Nếu khách chủ động tạo lệnh mới, màn hình phải cho thấy mã lệnh mới, số tiền sẽ bị ghi Nợ thêm và việc đó là một giao dịch riêng.

## 13. Ví dụ nghiệp vụ tổng hợp

### Ví dụ 1: Retry sau khi đã ghi Nợ và chờ ACK

Tài khoản A có số dư ghi sổ 20.000.000 VND. Khách xác nhận `TR-1001` chuyển 6.000.000 VND đến B. Ngân hàng ghi Nợ A 6 triệu, số dư còn 14 triệu, sau đó gửi thông điệp nhưng không nhận ACK.

Khách gửi lại `TR-1001`. Ngân hàng tra cứu mã gốc, xác nhận bút toán ghi Nợ đã tồn tại và trả trạng thái `PENDING_CONFIRMATION`. Số dư A vẫn là 14 triệu đồng. Khi hệ thống thanh toán xác nhận thành công và ngân hàng nhận ghi Có B, ngân hàng cập nhật lệnh gốc thành công; không ghi Nợ A thêm.

### Ví dụ 2: Hai lệnh hợp lệ cùng số tiền

Tài khoản A có 20 triệu đồng. Khách xác nhận `TR-2001` và `TR-2002`, mỗi lệnh chuyển 6 triệu đồng cho B. Hai chỉ thị độc lập. Sau lệnh thứ nhất, A còn 14 triệu; lệnh thứ hai được kiểm tra lại và nếu đủ số dư thì ghi Nợ thêm 6 triệu, còn 8 triệu. Nếu khách gửi lại `TR-2001`, số dư vẫn 8 triệu.

### Ví dụ 3: Timeout ngay sau yêu cầu ghi Nợ

Kênh gửi lệnh `TR-3001` và không nhận được phản hồi từ sổ cái. Kênh không biết bút toán đã chạy hay chưa. Ngân hàng tra cứu sổ phụ bằng mã gốc. Nếu bút toán đã có, tiếp tục lệnh gốc; nếu chưa có và không có xử lý đang chạy, tiếp tục ghi Nợ một lần. Không phát sinh bút toán thứ hai do timeout.

### Ví dụ 4: Lệnh bị từ chối sau khi đã ghi Nợ

Lệnh `TR-4001` đã ghi Nợ A 4 triệu nhưng bị hệ thống thanh toán từ chối cuối trước settlement. Ngân hàng xác minh không có khoản tiền nào được chuyển cho người nhận, sau đó ghi Có lại A 4 triệu và cập nhật `RETURNED`/trạng thái hoàn tiền tương đương. Khách chỉ được thông báo đã hoàn tiền khi số dư đã được phục hồi.

### Ví dụ 5: Settlement thành công nhưng chưa rõ người nhận đã được ghi Có

Ngân hàng chuyển có xác nhận settlement cho `TR-5001`, nhưng chưa nhận được thông báo ghi Có từ ngân hàng nhận. Ngân hàng giữ trạng thái chờ xác nhận người nhận và tra soát theo mã end-to-end. Không ghi Nợ khách hàng lần hai và không hoàn tiền khi chưa có căn cứ.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận ngân hàng phân biệt đúng retry và lệnh mới, giữ chính xác số dư và xử lý đúng kết quả sau khi ghi Nợ. Hạn mức, SLA, thời điểm hoàn thành và quyền hoàn tiền thực tế phải theo chính sách ngân hàng, hợp đồng và quy tắc hệ thống thanh toán.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| RET-01 | Nhận lần đầu chỉ thị hợp lệ | Gán một mã chỉ thị gốc và lưu dữ liệu đã xác nhận |
| RET-02 | Cùng mã chỉ thị được gửi lại bằng request ID khác | Liên kết về lệnh gốc; không tạo lệnh tài chính mới |
| RET-03 | Cùng mã và cùng dữ liệu sau khi đã ghi Nợ | Trả trạng thái hiện tại; không ghi Nợ lần hai |
| RET-04 | Cùng mã và cùng dữ liệu sau khi đã ghi Có người nhận | Trả kết quả thành công gốc; không ghi Có lần hai |
| RET-05 | Cùng mã nhưng đổi số tiền | Từ chối xung đột; không thay đổi lệnh gốc |
| RET-06 | Cùng mã nhưng đổi người thụ hưởng/tài khoản nhận | Từ chối xung đột; yêu cầu chỉ thị mới hoặc sửa đổi hợp lệ |
| RET-07 | Retry qua kênh khác nhưng cùng mã chỉ thị | Tra cứu đúng giao dịch gốc; không tạo giao dịch thứ hai |
| RET-08 | Không có mã gốc đáng tin cậy và trạng thái chưa rõ | Chuyển tra soát; không tự gộp hoặc ghi Nợ theo suy đoán |
| BAL-01 | Ghi Nợ 8 triệu cho một lệnh | Số dư ghi sổ nguồn giảm đúng 8 triệu một lần |
| BAL-02 | Retry sau ghi Nợ | Số dư ghi sổ không thay đổi thêm |
| BAL-03 | Hai mã chỉ thị riêng cùng chuyển 8 triệu | Ghi Nợ hai lần nếu cả hai lệnh đủ điều kiện |
| BAL-04 | Lệnh thứ hai không đủ số dư khả dụng | Từ chối/chờ theo chính sách; không ảnh hưởng số dư do lệnh thứ hai |
| BAL-05 | Giữ tiền trước khi ghi Nợ | Số dư khả dụng giảm theo khoản giữ; không tạo khoản giữ thứ hai khi retry |
| BAL-06 | Chuyển từ giữ tiền sang ghi Nợ | Giải phóng khoản giữ và ghi Nợ một lần; không trừ trùng số dư khả dụng |
| BAL-07 | Thu phí cho lệnh gốc | Phí chỉ thu một lần cho cùng mã chỉ thị |
| BAL-08 | Hai lệnh mới độc lập | Tính phí riêng theo từng lệnh và biểu phí |
| STS-01 | Đã ghi Nợ nhưng chưa có ACK | Hiển thị đang chờ xác nhận; không báo thành công/thất bại khi chưa có căn cứ |
| STS-02 | Timeout ngay sau yêu cầu ghi Nợ | Tra cứu sổ cái theo mã gốc trước khi thử ghi lại |
| STS-03 | Đã ghi Nợ, chưa gửi thông điệp | Tiếp tục gửi lệnh gốc; không ghi Nợ lại |
| STS-04 | Đã gửi nhưng ACK bị mất | Tra cứu hệ thống thanh toán; truyền lại cùng tham chiếu nếu được phép |
| STS-05 | Clearing thành công, settlement chờ | Giữ trạng thái chờ và theo dõi nghĩa vụ; không tạo lệnh mới |
| STS-06 | Settlement thành công, chưa xác nhận ghi Có | Tra soát ngân hàng nhận; không ghi Nợ lại hoặc hoàn tiền theo suy đoán |
| STS-07 | Người nhận đã ghi Có | Cập nhật trạng thái cuối theo sản phẩm và trả trạng thái gốc khi retry |
| AUTH-01 | Retry cùng chỉ thị và phê duyệt còn hiệu lực | Dùng phê duyệt gốc; không yêu cầu duyệt như lệnh mới |
| AUTH-02 | Phê duyệt gốc hết hiệu lực/bị hủy | Không tự tái sử dụng; xử lý theo quy tắc phê duyệt lại |
| AUTH-03 | Hai lệnh mới độc lập | Kiểm tra quyền, hạn mức và phê duyệt riêng cho từng lệnh |
| AUTH-04 | Lệnh thứ hai vượt hạn mức ngày | Từ chối/chuyển duyệt theo chính sách; không dùng hạn mức lệnh thứ nhất |
| REF-01 | Lệnh thất bại cuối trước settlement, nguồn đã ghi Nợ | Ghi Có hoàn tiền đúng một lần sau khi xác minh điều kiện |
| REF-02 | Yêu cầu hoàn tiền đã gửi nhưng chưa ghi Có nguồn | Giữ `RETURN_PENDING`; chưa thông báo đã hoàn tiền |
| REF-03 | Settlement đã xong nhưng chưa rõ người nhận | Tra soát; không hoàn tiền cho tới khi có căn cứ |
| REF-04 | Tiền hoàn đã ghi Có nguồn, khách retry lệnh cũ | Trả trạng thái hoàn tiền; không tạo thêm bút toán |
| REC-01 | Một mã gốc có nhiều lần truyền | Đối soát tất cả lần truyền về một lệnh và tối đa một bút toán ghi Nợ |
| REC-02 | Một mã gốc có hai bút toán ghi Nợ | Phát hiện trùng, khóa xử lý tự động và chuyển hoàn/điều chỉnh có phê duyệt |
| REC-03 | Hai mã gốc riêng có nội dung giống nhau | Giữ hai hồ sơ riêng; không tự gộp |
| REC-04 | Ghi Nợ nguồn nhưng thiếu khoản phải trả | Đưa vào ngoại lệ kế toán và điều chỉnh có tham chiếu |
| REC-05 | Khoản phải trả đã tất toán nhưng thiếu settlement | Tra soát tài khoản quyết toán và đối tác |
| REC-06 | Đã hoàn tiền nhưng lệnh gốc sau đó được báo thành công | Chuyển xử lý sai lệch; không tự ghi Nợ lại khách hàng |
| PERF-01 | Nhiều retry cùng mã đến đồng thời | Chỉ một lần ghi Nợ và một nghĩa vụ thanh toán |
| PERF-02 | Hai lệnh mới cùng tài khoản đến đồng thời | Kiểm tra số dư/hạn mức chính xác; xử lý riêng từng lệnh |
| PERF-03 | Tải cao làm chậm phản hồi | Đạt SLA p95/p99 đã thống nhất; trạng thái chờ vẫn chính xác |
| PERF-04 | Lệnh chờ quá ngưỡng tuổi | Tự đưa vào hàng đợi tra soát, giữ mã gốc và thông tin người xử lý |

Khi nghiệm thu, cần đối chiếu mã chỉ thị, các lần truyền, bút toán ghi Nợ, số dư trước/sau, khoản phải trả, trạng thái clearing/settlement, xác nhận ghi Có và bút toán hoàn tiền. Một retry không được tạo biến động tài chính thứ hai; hai chỉ thị riêng được khách hàng xác nhận phải được đánh giá như hai giao dịch độc lập.

## 15. Những điểm cần nhớ

- Sau khi ghi Nợ, timeout hoặc thiếu ACK chỉ cho biết kết quả chưa rõ; không chứng minh lệnh thất bại.
- Mỗi ý định chuyển tiền đã xác nhận phải có mã gốc ổn định; mã lần truyền có thể thay đổi nhưng không tạo nghĩa vụ mới.
- Retry cùng mã phải tra cứu/tiếp tục lệnh gốc và không ghi Nợ lần hai.
- Hai mã chỉ thị riêng được khách hàng xác nhận là hai lệnh độc lập dù cùng tài khoản nguồn, người nhận và số tiền.
- Số dư ghi sổ, số dư khả dụng, khoản giữ và khoản phải trả phải được theo dõi nhất quán.
- Phê duyệt và hạn mức không bị tiêu thụ lại cho retry; lệnh mới phải được kiểm tra riêng.
- Chỉ hoàn tiền khi có kết quả cuối và căn cứ xác nhận tiền chưa tới người nhận/đã quay về; yêu cầu hoàn tiền chưa phải hoàn tiền thành công.
- Khi tải cao, phải giữ trạng thái trung thực, tra cứu mã gốc và đối soát sổ cái, clearing, settlement và ngân hàng nhận trước khi ghi thêm hoặc hoàn tiền.
