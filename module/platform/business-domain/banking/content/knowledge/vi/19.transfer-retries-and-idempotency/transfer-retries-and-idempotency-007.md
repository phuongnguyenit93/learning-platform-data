# Gửi lại khi chưa nhận phản hồi từ ngân hàng

Khi khách hàng lập lệnh chuyển tiền nhưng ứng dụng, quầy hoặc kênh doanh nghiệp không nhận được phản hồi, khách hàng thường không biết ngân hàng đã tiếp nhận lệnh hay chưa. Có thể yêu cầu chưa đến ngân hàng; ngân hàng đã tiếp nhận nhưng chưa xử lý xong; lệnh đã ghi Nợ và gửi sang hệ thống thanh toán nhưng phản hồi bị mất; hoặc người hưởng đã được ghi Có trong khi kênh gửi vẫn hiển thị đang chờ.

Vì vậy, **không nhận được phản hồi không đồng nghĩa giao dịch thất bại**. Trước khi gửi lại, ngân hàng phải xác định lần gửi lại có phải cùng một yêu cầu ban đầu hay là một lệnh chuyển tiền mới do khách hàng chủ động lập. Với cùng một yêu cầu, ngân hàng phải tra cứu và tiếp tục xử lý giao dịch hiện có, bảo đảm không tạo thêm lần giữ tiền, ghi Nợ, ghi Có hoặc thu phí. Hai lệnh độc lập có mã yêu cầu và ý định riêng vẫn phải được xử lý riêng, kể cả khi cùng tài khoản nguồn, cùng người hưởng và cùng số tiền.

Bài này tập trung vào nghiệp vụ chuyển tiền khi không có phản hồi cuối. Trọng tâm là danh tính lệnh, trạng thái xử lý, số dư khả dụng, bút toán, phí, quyền phê duyệt và đối soát. Mã trạng thái, thời hạn phản hồi và tài khoản kế toán cụ thể có thể khác theo kênh, sản phẩm và hệ thống thanh toán; ngân hàng phải định nghĩa nhất quán trong từng phương thức.

## 1. Vì sao khách hàng không nhận được phản hồi?

Một yêu cầu chuyển tiền đi qua nhiều bước. Việc mất phản hồi ở một bước không cho biết chắc các bước trước đó đã xảy ra đến đâu.

| Tình huống | Điều có thể đã xảy ra | Kết luận nghiệp vụ |
|---|---|---|
| Mạng khách hàng gián đoạn trước khi gửi yêu cầu | Yêu cầu có thể chưa rời thiết bị/kênh | Chưa có bằng chứng ngân hàng đã tiếp nhận; cần tra cứu theo mã yêu cầu nếu đã được tạo |
| Ngân hàng đã nhận yêu cầu nhưng kênh không nhận được xác nhận | Hồ sơ lệnh có thể đã được tạo | Không tạo lệnh mới nếu mã yêu cầu ban đầu đã được lưu; tra cứu trạng thái hiện có |
| Lệnh đang chờ xác thực hoặc phê duyệt | Ngân hàng đã nhận yêu cầu nhưng chưa được phép thực hiện | Tiếp tục xác thực/phê duyệt hoặc hủy theo quy tắc; chưa coi là đã thanh toán |
| Lệnh đã giữ tiền nhưng chưa ghi Nợ | Số dư khả dụng đã giảm, sổ cái có thể chưa đổi | Một khoản giữ đang hiệu lực; gửi lại cùng lệnh không được tạo khoản giữ thứ hai |
| Lệnh đã ghi Nợ nhưng chưa có phản hồi từ hệ thống thanh toán | Tiền đã rời số dư tiền gửi của khách hàng và có thể đang ở tài khoản trung gian | Kết quả chưa rõ; phải tra cứu tham chiếu gốc, không hoàn tiền hoặc gửi lệnh mới chỉ vì timeout |
| Hệ thống thanh toán đã quyết toán nhưng ngân hàng chưa cập nhật trạng thái | Tiền có thể đã đến ngân hàng nhận | Đối soát và cập nhật giao dịch gốc; không ghi Nợ lần hai |
| Ngân hàng nhận đã ghi Có nhưng phản hồi bị mất trên đường về | Người hưởng có thể đã nhận tiền | Trả kết quả hiện có khi tra cứu; không gửi lại bằng mã mới |
| Ngân hàng đã từ chối nhưng phản hồi từ chối không đến khách hàng | Lệnh có thể đã kết thúc ở trạng thái từ chối | Xác minh kết quả từ chối cuối cùng rồi mới cho phép tạo lệnh mới |

### 1.1. Phân biệt trạng thái trên kênh với trạng thái giao dịch

Màn hình ứng dụng hiển thị `PENDING`, vòng quay xử lý hoặc thông báo “không nhận được phản hồi” chỉ phản ánh việc kênh chưa có kết quả để hiển thị. Đây không phải bằng chứng rằng giao dịch chưa được tạo hoặc chưa ghi sổ.

Ngân hàng cần lưu trạng thái nghiệp vụ của lệnh tại nguồn xử lý. Khi khách hàng tra cứu hoặc gửi lại cùng yêu cầu, kênh phải lấy trạng thái từ hồ sơ giao dịch gốc. Không suy ra trạng thái tài chính từ trạng thái kết nối, mã lỗi giao diện hoặc việc người dùng không nhìn thấy biên nhận.

### 1.2. Không có phản hồi cuối là trạng thái chưa rõ

Nếu ngân hàng chưa xác định được lệnh đã thành công hay thất bại, trạng thái phù hợp là `UNKNOWN`, `PENDING_RECONCILIATION` hoặc trạng thái tương đương. Trạng thái này phải có người/đơn vị phụ trách, thời điểm bắt đầu, thời hạn tra soát và số tiền đang bị giữ hoặc đã ghi Nợ.

Không tự chuyển `UNKNOWN` thành `FAILED` chỉ vì quá thời gian chờ của ứng dụng. Hết thời gian phản hồi của kênh và hết thời gian xử lý của hệ thống thanh toán là hai mốc khác nhau.

## 2. Danh tính của một lệnh chuyển tiền

Muốn phân biệt gửi lại với giao dịch mới, ngân hàng cần một định danh ổn định cho ý định chuyển tiền ban đầu. Định danh đó phải được giữ qua các lần gửi lại từ khách hàng và các lần truyền lại giữa các hệ thống.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Mã yêu cầu của kênh | Nhận diện lần khách hàng tạo yêu cầu tại ứng dụng/quầy/kênh doanh nghiệp | `REQ-20261215-001` |
| Khóa idempotency | Khóa nhận diện cùng một ý định chuyển tiền qua các lần gửi lại | `IDEM-8F31...` |
| Mã lệnh ngân hàng | Mã hồ sơ lệnh được ngân hàng tạo sau khi tiếp nhận | `PAY-700001` |
| Mã giao dịch | Mã sự kiện xử lý/hạch toán trong ngân hàng | `TXN-700001` |
| Mã tham chiếu hệ thống thanh toán | Mã dùng để tra cứu ở hệ thống thanh toán hoặc đối tác | Mã tham chiếu theo phương thức |
| Mã end-to-end | Mã theo dõi xuyên suốt các bên nếu phương thức hỗ trợ | End-to-end ID/UETR hoặc mã tương đương |

Không phải mọi phương thức đều có tất cả các mã trên. Tuy nhiên, hồ sơ ngân hàng phải có một định danh nội bộ ổn định và lưu các mã tham chiếu liên quan để tra cứu được từ kênh đến sổ phụ, tài khoản trung gian và đối tác.

### 2.1. Khóa idempotency gắn với một ý định cụ thể

Một khóa idempotency đại diện cho một yêu cầu chuyển tiền đã được khách hàng xác nhận. Khi khách hàng gửi lại vì chưa nhận phản hồi, kênh phải dùng lại khóa đó. Khóa không được tạo mới mỗi lần bấm nút gửi lại.

Khóa cần có phạm vi rõ ràng, chẳng hạn theo khách hàng/kênh/loại nghiệp vụ hoặc theo định danh yêu cầu do kênh cấp. Phạm vi phải đủ để tránh hai khách hàng hoặc hai nghiệp vụ khác nhau vô tình dùng chung khóa. Thời gian lưu khóa phải bao phủ vòng đời xử lý, thời gian retry, thời gian tra soát và thời gian đối soát theo chính sách.

### 2.2. Nội dung lệnh phải được ràng buộc với khóa

Ngân hàng cần lưu nội dung chuẩn hóa hoặc dấu kiểm tra nội dung của lệnh gắn với khóa idempotency. Các trường trọng yếu thường gồm:

- Tài khoản nguồn và chủ tài khoản.
- Tên, ngân hàng và tài khoản người hưởng.
- Số tiền, đồng tiền và nội dung chuyển.
- Phương thức thanh toán, kênh và ngày thực hiện.
- Bên chịu phí, phương thức thu phí và các khoản phí đã xác định.
- Mã lịch/kỳ/lô nếu lệnh được tạo từ thanh toán theo lịch hoặc theo lô.
- Kết quả xác thực, phê duyệt và phiên bản chỉ thị đã được chấp thuận.

Nếu cùng khóa được gửi lại với nội dung trọng yếu khác, ngân hàng phải từ chối xử lý như lệnh cũ và báo xung đột nội dung. Không tự sửa lệnh đã lưu theo dữ liệu mới của lần gửi lại.

### 2.3. Mã lệnh mới không tự động chứng minh ý định mới

Kênh có thể tạo mã yêu cầu mới do lỗi thiết kế hoặc do người dùng mở phiên khác. Vì vậy, ngân hàng cần kết hợp mã yêu cầu, khóa idempotency, bằng chứng khách hàng xác nhận và lịch sử xử lý để phân biệt retry với một lệnh mới. Không dùng riêng tổ hợp tài khoản, số tiền và thời điểm gần nhau để tự động gộp hai yêu cầu.

## 3. Quy trình xử lý khi khách hàng chưa nhận phản hồi

Khi nhận yêu cầu tra cứu hoặc gửi lại, ngân hàng trước tiên tìm giao dịch theo định danh gốc. Nếu tìm thấy, trả trạng thái hiện có hoặc tiếp tục bước còn thiếu của cùng giao dịch. Chỉ tạo giao dịch mới khi đã xác định đó là ý định mới hoặc lệnh cũ đã kết thúc ở trạng thái cho phép thực hiện lại.

```mermaid
flowchart TD
    A[Khách hàng chưa nhận phản hồi] --> B[Tra cứu mã yêu cầu/khóa idempotency gốc]
    B --> C{Đã có hồ sơ lệnh?}
    C -- Có --> D[Đọc trạng thái, khoản giữ và bút toán]
    C -- Không --> E[Kiểm tra nhật ký tiếp nhận và mã yêu cầu]
    E --> F{Có bằng chứng yêu cầu đã được tiếp nhận?}
    F -- Có --> D
    F -- Không --> G[Xác nhận chưa tạo lệnh; cho phép gửi yêu cầu theo quy tắc]
    D --> H{Kết quả đã cuối?}
    H -- Thành công --> I[Trả mã giao dịch và kết quả cũ]
    H -- Từ chối/hủy cuối --> J[Trả kết quả; xử lý tiền/phí theo trạng thái]
    H -- Chưa rõ --> K[Tra cứu hệ thống thanh toán/đối tác bằng tham chiếu gốc]
    K --> L{Có kết quả cuối?}
    L -- Có --> M[Cập nhật giao dịch gốc và bút toán tương ứng]
    L -- Chưa --> N[Giữ UNKNOWN; mở hồ sơ đối soát]
    M --> O[Trả trạng thái cập nhật cho khách hàng]
    N --> O
    I --> P[Kết thúc yêu cầu tra cứu/gửi lại]
    J --> P
    G --> P
    O --> P
```

### 3.1. Tra cứu trước khi xử lý lại

Tra cứu theo khóa idempotency và mã lệnh gốc; sau đó đối chiếu tài khoản nguồn, số tiền, người hưởng, đồng tiền và mã tham chiếu. Nếu tìm thấy hồ sơ, trả trạng thái hiện tại cùng mã giao dịch cũ. Nếu lệnh đang chờ, thông báo đang xử lý và cung cấp mã tra cứu.

Nếu không tìm thấy hồ sơ ở hệ thống tiếp nhận, kiểm tra nhật ký kênh hoặc trạng thái tiếp nhận theo mã yêu cầu. Chỉ khi có căn cứ xác định yêu cầu chưa được tiếp nhận và chưa có tác động tài chính, ngân hàng mới cho phép tạo lệnh. Nếu không thể xác định, chuyển tra soát thay vì mặc định thất bại.

### 3.2. Trả kết quả hiện có

Khi cùng lệnh được gửi lại, ngân hàng có thể trả kết quả đã lưu hoặc trạng thái mới nhất của cùng giao dịch. Phản hồi phải bao gồm mã lệnh/giao dịch gốc, trạng thái, số tiền và thông tin cần thiết để khách hàng hiểu liệu tiền đã bị ghi Nợ, đang giữ hay đã chuyển thành công.

Nếu giao dịch đang `PROCESSING`, không trả một thông báo chung “thành công” chỉ vì đã tiếp nhận yêu cầu. Nếu đã hoàn tất, trả kết quả cuối và biên nhận gắn với giao dịch gốc. Nếu bị từ chối cuối, nêu trạng thái từ chối theo phạm vi được phép và hướng xử lý tiếp theo.

### 3.3. Không tạo tác động tài chính khi chỉ tra cứu/gửi lại

Tra cứu trạng thái, tải lại biên nhận hoặc gửi lại cùng yêu cầu không được tạo khoản giữ, bút toán, giao dịch phí hoặc thông báo thanh toán mới. Những thao tác cung cấp tài liệu có thể có nhật ký cấp tài liệu riêng, nhưng không được làm thay đổi số dư tài khoản.

## 4. Trạng thái lệnh và cách xử lý retry

Các mã dưới đây là ví dụ. Mỗi ngân hàng phải định nghĩa trạng thái nào là đang xử lý, trạng thái nào là cuối và trạng thái nào cho phép khách hàng tạo lệnh mới.

| Trạng thái lệnh | Ý nghĩa | Cách xử lý khi gửi lại cùng khóa |
|---|---|---|
| `RECEIVED` / `CREATED` | Đã tiếp nhận/tạo hồ sơ lệnh | Trả mã lệnh hiện có; tiếp tục kiểm tra hoặc xác thực, không tạo lệnh thứ hai |
| `VALIDATED` | Dữ liệu và điều kiện ban đầu đã được kiểm tra | Trả kết quả kiểm tra; tiếp tục bước phê duyệt/thực hiện theo quy tắc |
| `PENDING_AUTH` | Chờ khách hàng xác thực | Trả trạng thái chờ; không tạo thêm lệnh hoặc yêu cầu xác thực khác cho cùng ý định nếu chưa hết hiệu lực |
| `PENDING_APPROVAL` | Chờ người có thẩm quyền duyệt | Trả trạng thái chờ; không nhân đôi yêu cầu phê duyệt |
| `APPROVED` | Đã duyệt, chưa gửi thanh toán | Tiếp tục xử lý lệnh hiện có; không dùng phê duyệt đó cho nội dung khác |
| `RESERVED` / `FUNDS_HELD` | Đã giữ tiền cho lệnh | Giữ nguyên một khoản giữ; retry không tạo khoản giữ thứ hai |
| `DEBITED` / `POSTED` | Đã ghi Nợ tài khoản nguồn | Trả trạng thái đã ghi Nợ; tra cứu chặng thanh toán, không ghi Nợ lần nữa |
| `SENT` / `SUBMITTED` | Đã gửi lệnh sang hệ thống thanh toán | Tra cứu bằng mã tham chiếu gốc; không gửi lệnh mới với mã khác |
| `PROCESSING` | Đang xử lý tại ngân hàng hoặc đối tác | Trả trạng thái đang xử lý; tiếp tục theo dõi cùng giao dịch |
| `SETTLED` / `COMPLETED` | Đã đạt kết quả hoàn tất theo phương thức | Trả kết quả cũ và biên nhận; không phát sinh thêm tác động tài chính |
| `REJECTED` | Bị từ chối cuối cùng | Trả kết quả từ chối; lệnh mới chỉ được tạo khi khách hàng có ý định mới hoặc quy tắc cho phép gửi lại sau từ chối |
| `CANCELLED` | Đã hủy thành công | Trả kết quả hủy; khoản giữ đã được xử lý theo trạng thái; lệnh mới phải có định danh riêng |
| `CANCEL_REQUESTED` | Đã yêu cầu hủy nhưng chưa có xác nhận | Tiếp tục tra cứu; chưa giải phóng tiền chỉ vì yêu cầu hủy đã gửi |
| `UNKNOWN` / `PENDING_RECONCILIATION` | Chưa xác định được kết quả cuối | Giữ nguyên định danh; tra soát và đối soát; không tạo lệnh thay thế |
| `RETURNED` | Tiền đã được trả lại sau giao dịch gốc | Trả trạng thái hoàn trả; ghi nhận giao dịch hoàn riêng, không thực hiện lại lệnh cũ |

### 4.1. Trạng thái cuối và điều kiện gửi lệnh mới

Thành công, từ chối cuối, hủy đã xác nhận và hoàn trả là các kết quả khác nhau. Nếu lệnh bị từ chối trước khi ghi Nợ và không còn nghĩa vụ thanh toán, khách hàng có thể lập lệnh mới sau khi sửa nguyên nhân. Lệnh đã thành công không được gửi lại như giao dịch mới nếu khách hàng chỉ muốn nhận biên nhận. Lệnh đã hoàn trả là một giao dịch đã xảy ra và được trả lại; muốn chuyển lại phải có chỉ thị mới.

Nếu lệnh `UNKNOWN`, chưa đủ căn cứ cho phép tạo lệnh thay thế. Việc tạo lệnh mới trong lúc lệnh cũ có thể đã được thực hiện sẽ tạo rủi ro thanh toán trùng.

### 4.2. Hết thời gian lưu khóa

Không được coi khóa hết thời gian lưu là bằng chứng giao dịch chưa xảy ra. Nếu khách hàng gửi lại sau thời gian lưu khóa, ngân hàng phải tra cứu theo mã lệnh, mã giao dịch, mã tham chiếu thanh toán và dữ liệu sổ phụ trước khi tạo lệnh mới. Chính sách lưu khóa phải đủ dài để bao phủ thời gian xử lý và tra soát; với lệnh chưa rõ kết quả, hồ sơ phải được giữ ở trạng thái đối soát cho đến khi đóng.

## 5. Phân biệt retry cùng lệnh với hai lệnh hợp lệ độc lập

Đây là quy tắc cốt lõi. Một lệnh gửi lại là cùng một ý định thanh toán chưa nhận được phản hồi; hai lệnh độc lập là hai ý định riêng biệt mà khách hàng đã xác nhận riêng. Nội dung giống nhau không đủ để kết luận hai lệnh là một.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Ý định khách hàng | Một lần yêu cầu; gửi lại vì chưa nhận phản hồi | Khách hàng chủ động xác nhận hai yêu cầu riêng |
| Mã yêu cầu/khóa idempotency | Dùng lại mã/khóa của lệnh ban đầu | Mỗi lệnh có mã/khóa riêng |
| Nội dung | Phải khớp với dữ liệu đã lưu cho khóa gốc | Có thể giống hoàn toàn nhưng có hai lần xác nhận độc lập |
| Xử lý | Tra cứu và trả kết quả của lệnh hiện có | Kiểm tra và xử lý từng lệnh riêng |
| Giữ tiền | Một khoản giữ cho cùng nghĩa vụ | Mỗi lệnh có khoản giữ riêng nếu sản phẩm áp dụng |
| Ghi Nợ | Tối đa một lần cho cùng lệnh | Có thể ghi Nợ hai lần nếu cả hai lệnh hợp lệ và đủ điều kiện |
| Phí | Một nghĩa vụ phí cho cùng lệnh | Tính phí riêng cho từng lệnh theo biểu phí |
| Đối soát | Mọi lần gửi lại liên kết với một mã giao dịch gốc | Mỗi lệnh có hồ sơ và kết quả riêng |

### 5.1. Ví dụ retry cùng lệnh

Tài khoản nguồn có số dư khả dụng 12.000.000 đồng. Khách hàng tạo lệnh `PAY-1001` chuyển 4.000.000 đồng, phí 5.000 đồng. Ngân hàng đã giữ 4.005.000 đồng và gửi lệnh đi, nhưng ứng dụng bị timeout trước khi nhận phản hồi.

Khách hàng bấm gửi lại cùng yêu cầu với khóa idempotency `IDEM-1001`. Ngân hàng tra cứu `PAY-1001`, trả trạng thái hiện có và tiếp tục theo dõi. Khoản giữ vẫn là 4.005.000 đồng; không tạo khoản giữ thứ hai 4.005.000 đồng. Nếu giao dịch thành công, chỉ ghi Nợ 4.005.000 đồng một lần. Nếu bị từ chối cuối trước khi ghi Nợ, giải phóng khoản giữ đúng một lần.

### 5.2. Ví dụ hai lệnh độc lập cùng trừ một tài khoản

Tài khoản có số dư khả dụng 12.000.000 đồng. Khách hàng chủ động xác nhận hai lệnh riêng `PAY-2001` và `PAY-2002`, mỗi lệnh chuyển 4.000.000 đồng và phí 5.000 đồng. Hai lệnh có khóa idempotency khác nhau và có bằng chứng xác nhận riêng.

Ngân hàng phải xử lý từng lệnh. Nếu cả hai đều được chấp nhận và thực hiện thành công, tổng số tiền ghi Nợ là 8.010.000 đồng; tổng tiền chuyển là 8.000.000 đồng; tổng phí là 10.000 đồng. Không gộp hai lệnh thành một chỉ vì cùng tài khoản nguồn, cùng người hưởng và cùng số tiền.

### 5.3. Hai lệnh độc lập nhưng không đủ số dư cho cả hai

Tài khoản có số dư khả dụng 10.000.000 đồng. Khách hàng xác nhận hai lệnh độc lập, mỗi lệnh chuyển 6.000.000 đồng, chưa tính phí. Nếu không có hạn mức thấu chi hợp lệ, ngân hàng không được để cả hai cùng đọc số dư cũ 10.000.000 đồng rồi cùng được chấp nhận. Khi một lệnh đã giữ 6.000.000 đồng, số dư khả dụng còn 4.000.000 đồng; lệnh thứ hai phải bị từ chối hoặc chờ theo chính sách vì không đủ tiền.

Nếu khách hàng có số dư 12.000.000 đồng và hai lệnh riêng mỗi lệnh 5.000.000 đồng, cả hai có thể được chấp nhận nếu phí, hạn mức và phê duyệt đều đáp ứng. Đây là hai lần thanh toán hợp lệ, không phải giao dịch trùng.

### 5.4. Cùng khóa nhưng nội dung thay đổi

Khách hàng gửi `PAY-3001` chuyển 2.000.000 đồng đến tài khoản A, sau đó do chưa nhận phản hồi gửi lại cùng khóa nhưng đổi người hưởng sang tài khoản B. Ngân hàng phải phát hiện xung đột. Không thay đổi lệnh gốc, không tạo khoản giữ cho tài khoản B và không áp dụng phê duyệt cũ cho nội dung mới. Nếu khách hàng thực sự muốn chuyển cho B, phải tạo lệnh mới sau khi xử lý rõ trạng thái lệnh A.

## 6. Tác động lên số dư khả dụng và số dư sổ cái

Retry đúng cách không làm thay đổi số dư thêm lần nữa. Tác động số dư phụ thuộc lệnh đã ở bước giữ tiền, ghi Nợ hay hoàn tất.

### 6.1. Lệnh mới được giữ tiền

Ví dụ tài khoản có số dư sổ cái 12.000.000 đồng, không có khoản giữ khác. Lệnh chuyển 4.000.000 đồng, phí 5.000 đồng do bên gửi chịu. Khi ngân hàng giữ 4.005.000 đồng:

| Thành phần | Trước khi giữ | Sau khi giữ |
|---|---:|---:|
| Số dư sổ cái | 12.000.000 | 12.000.000 |
| Khoản giữ của lệnh | 0 | 4.005.000 |
| Số dư khả dụng | 12.000.000 | 7.995.000 |

Khi khách hàng gửi lại cùng khóa, các giá trị trên không thay đổi. Hệ thống không được giảm số dư khả dụng xuống 3.990.000 đồng bằng cách tạo thêm một khoản giữ.

### 6.2. Lệnh đã ghi Nợ nhưng chưa có kết quả cuối

Nếu ngân hàng ghi Nợ tài khoản khách hàng ngay khi gửi lệnh, số dư sổ cái giảm và tiền được chuyển sang tài khoản thanh toán/clearing hoặc tài khoản trung gian theo sơ đồ kế toán. Ví dụ ghi Nợ 4.005.000 đồng, trong đó 4.000.000 đồng là tiền chuyển và 5.000 đồng là phí:

| Thành phần | Trước ghi Nợ | Sau ghi Nợ |
|---|---:|---:|
| Số dư tiền gửi khách hàng | 12.000.000 | 7.995.000 |
| Nghĩa vụ thanh toán/tiền chuyển chờ xử lý | 0 | 4.000.000 |
| Phí đã ghi nhận | 0 | 5.000 |

Nếu phản hồi bị mất, retry cùng lệnh không ghi Nợ thêm. Ngân hàng tiếp tục tra cứu trạng thái thanh toán và theo dõi số tiền ở tài khoản trung gian.

### 6.3. Lệnh thành công

Với chuyển tiền liên ngân hàng, bút toán minh họa tại ngân hàng gửi khi ghi Nợ:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng bên gửi | 4.005.000 |  |
| Tiền thanh toán liên ngân hàng/clearing |  | 4.000.000 |
| Thu nhập phí dịch vụ |  | 5.000 |
| **Tổng** | **4.005.000** | **4.005.000** |

Khi ngân hàng nhận ghi Có người hưởng, bút toán tại ngân hàng nhận có thể là Nợ tài khoản thanh toán/clearing phải thu 4.000.000 đồng, Có tiền gửi khách hàng người hưởng 4.000.000 đồng, nếu không có phí nhận. Cấu trúc tài khoản thực tế tùy phương thức quyết toán.

Retry cùng lệnh sau khi thành công chỉ trả kết quả cũ; không tạo bút toán mới ở ngân hàng gửi hoặc ngân hàng nhận.

### 6.4. Lệnh bị từ chối trước khi ghi Nợ

Nếu lệnh bị từ chối cuối cùng khi tiền chỉ đang giữ, ngân hàng giải phóng khoản giữ 4.005.000 đồng. Số dư sổ cái không đổi; số dư khả dụng trở lại mức trước khi giữ. Nếu có phí từ chối riêng, chỉ thu khi biểu phí và điều khoản quy định rõ, có bằng chứng phát sinh và khách hàng đã được thông tin.

### 6.5. Lệnh đã ghi Nợ rồi được trả lại

Nếu lệnh đã ghi Nợ nhưng sau đó bị ngân hàng nhận/hệ thống thanh toán trả lại, đây là một sự kiện hoàn trả hoặc đảo riêng. Ngân hàng chỉ ghi Có lại khách hàng khi có căn cứ tiền đã được trả về hoặc nghĩa vụ hoàn trả đã được xác nhận theo mô hình sản phẩm. Bút toán hoàn phải tham chiếu mã giao dịch gốc và thể hiện phí được hoàn/giữ theo điều khoản.

Không giải phóng một khoản giữ đã được chuyển thành ghi Nợ như thể giao dịch chưa từng xảy ra. Không ghi Có lại toàn bộ số tiền nếu thực tế chỉ nhận lại một phần sau phí hoặc chênh lệch tỷ giá, trừ khi ngân hàng có nghĩa vụ bù phần thiếu.

## 7. Phí, hạn mức và quyền phê duyệt khi gửi lại

Phí, hạn mức và quyền phê duyệt gắn với lệnh gốc. Việc gửi lại cùng lệnh không tạo một nghĩa vụ phí mới và không làm mới hạn mức đã sử dụng. Hai lệnh độc lập được tính phí, kiểm tra hạn mức và phê duyệt riêng.

### 7.1. Phí

- Lưu phiên bản biểu phí, bên chịu phí, phương thức thu và số tiền phí đã tính cho lệnh gốc.
- Retry cùng khóa trả lại kết quả tính phí đã lưu; không tính hoặc thu phí lần hai.
- Nếu phí đã giữ nhưng lệnh bị từ chối cuối, giải phóng khoản giữ phí theo quy tắc.
- Nếu phí đã ghi Nợ và giao dịch bị trả lại, xử lý hoàn phí theo điều khoản và nguyên nhân; không xóa dòng phí gốc.
- Nếu hai lệnh độc lập đều thành công, mỗi lệnh có thể phát sinh một khoản phí riêng.

### 7.2. Hạn mức và số dư

Kiểm tra hạn mức phải tính theo quy tắc sản phẩm: hạn mức mỗi giao dịch, ngày, kênh, khách hàng hoặc người dùng. Retry cùng lệnh không được tính thành giao dịch mới làm tiêu hao hạn mức lần hai. Tuy nhiên, nếu giao dịch gốc đã ghi Nợ hoặc đã được tính vào hạn mức trong ngày, lần gửi lại không được bỏ qua việc lệnh đó đã sử dụng hạn mức.

Hai lệnh độc lập phải được kiểm tra riêng và tổng hợp đúng theo hạn mức. Nếu hạn mức ngày còn 7.000.000 đồng, hai lệnh riêng mỗi lệnh 5.000.000 đồng không thể cùng được chấp nhận nếu không có cơ chế hạn mức khác cho phép.

### 7.3. Phê duyệt

Với tài khoản doanh nghiệp, retry cùng lệnh không tạo yêu cầu phê duyệt thứ hai nếu nội dung và phiên bản lệnh không đổi; hệ thống trả trạng thái phê duyệt đã có. Nếu cùng khóa nhưng thay số tiền, tài khoản nguồn, người hưởng hoặc đồng tiền, đó là xung đột và cần một lệnh mới với xác thực/phê duyệt phù hợp.

Nếu lệnh gốc còn `PENDING_APPROVAL`, gửi lại chỉ trả trạng thái chờ. Không coi thao tác gửi lại là phê duyệt. Nếu một người duyệt đã phê duyệt nhưng phản hồi bị mất, hệ thống phải lưu kết quả phê duyệt gốc và không ghi nhận hai lần sử dụng quyền duyệt.

## 8. Retry ở các chặng xử lý của ngân hàng

Khách hàng không phải bên duy nhất gửi lại. Kênh, hệ thống tiếp nhận, hệ thống thanh toán và ngân hàng đối tác cũng có thể truyền lại thông điệp. Các lần truyền lại ở các chặng phải giữ được mối liên hệ với cùng giao dịch gốc.

| Chặng | Tình huống gửi lại | Quy tắc nghiệp vụ |
|---|---|---|
| Kênh khách hàng → ngân hàng | Ứng dụng không nhận phản hồi và gửi lại | Dùng cùng khóa idempotency; trả mã lệnh/trạng thái hiện có |
| Hệ thống tiếp nhận → xử lý thanh toán | Tiến trình nội bộ chạy lại do lỗi hoặc timeout | Tra cứu mã lệnh và trạng thái bước đã hoàn thành; không tạo thêm bút toán/giữ tiền |
| Ngân hàng gửi → hệ thống thanh toán | Không nhận xác nhận tiếp nhận | Dùng tham chiếu gốc và cơ chế truy vấn/truyền lại của phương thức; không tạo mã thanh toán mới tùy tiện |
| Hệ thống thanh toán → ngân hàng nhận | Thông điệp được truyền lại | Ngân hàng nhận nhận diện cùng tham chiếu; không ghi Có người hưởng lần hai |
| Ngân hàng nhận → kênh/ngân hàng gửi | Phản hồi trạng thái được gửi lại | Trả cùng kết quả và tham chiếu giao dịch; không phát sinh tác động tiền |
| Dịch vụ thông báo → khách hàng | SMS/email/push không được gửi hoặc gửi lại | Có thể gửi lại thông báo nhưng nội dung phải tham chiếu cùng giao dịch; không tạo thanh toán mới |

### 8.1. Một lần gửi lại có thể đến sau khi giao dịch đã hoàn tất

Ví dụ hệ thống thanh toán đã quyết toán và ngân hàng nhận ghi Có, nhưng xác nhận trả về ngân hàng gửi bị mất. Khi hệ thống ngân hàng gửi truyền lại yêu cầu tra cứu, ngân hàng nhận phải trả kết quả đã ghi nhận theo mã tham chiếu. Không ghi Có người hưởng thêm lần nữa.

### 8.2. Không dùng mã tham chiếu mới để né kết quả chưa rõ

Nếu hệ thống không nhận được phản hồi, việc tạo mã tham chiếu mới có thể khiến đối tác coi đó là lệnh mới. Ngân hàng phải giữ mã tham chiếu gốc khi truy vấn hoặc truyền lại cùng giao dịch theo quy tắc hệ thống thanh toán. Chỉ tạo mã mới khi đã có chỉ thị mới và đã xác định giao dịch cũ không còn khả năng thực hiện.

### 8.3. Thông báo khách hàng có thể được gửi lại

Gửi lại SMS, email hoặc thông báo trong ứng dụng không phải là gửi lại lệnh chuyển tiền. Thông báo phải chứa cùng mã giao dịch và trạng thái đúng tại thời điểm phát hành. Nếu trạng thái đã thay đổi từ `PROCESSING` sang `COMPLETED`, thông báo mới có thể cập nhật kết quả; không phát sinh bút toán hoặc thu phí.

## 9. Hủy lệnh, tạo lệnh mới và xử lý khiếu nại

Khi khách hàng chưa nhận phản hồi, họ có thể yêu cầu hủy hoặc tạo lệnh mới. Ngân hàng phải xác định lệnh gốc đang ở trạng thái nào và có thể hủy tại chặng hiện tại hay không.

| Trạng thái lệnh gốc | Yêu cầu khách hàng | Hướng xử lý |
|---|---|---|
| Chưa tiếp nhận và chưa có tác động tài chính | Gửi lệnh | Cho phép gửi yêu cầu mới theo quy tắc, tạo mã/khóa cho ý định mới |
| Đã tạo nhưng chưa phê duyệt | Hủy hoặc sửa | Hủy/sửa theo quyền; thay đổi trường trọng yếu cần xác thực/phê duyệt lại |
| Đã giữ tiền nhưng chưa gửi | Hủy | Hủy theo quyền và giải phóng khoản giữ sau khi xác nhận |
| Đã gửi, chưa có kết quả cuối | Hủy hoặc gửi lại | Tra cứu mã tham chiếu; yêu cầu hủy nếu phương thức hỗ trợ; không tạo lệnh mới khi chưa rõ |
| Đã ghi Nợ, trạng thái `UNKNOWN` | Hoàn tiền hoặc chuyển lại | Tra soát trước; không ghi Có lại hoặc gửi lệnh mới khi chưa có căn cứ |
| Đã hoàn tất | Hủy | Không hủy giao dịch đã hoàn tất; tiếp nhận yêu cầu tra soát/hoàn trả theo quy định |
| Bị từ chối cuối | Gửi lại với nội dung đã sửa | Có thể tạo lệnh mới với mã riêng sau khi xử lý nguyên nhân và xác thực lại |
| Đã hủy thành công | Gửi lại cùng yêu cầu | Nếu khách hàng vẫn muốn chuyển, tạo lệnh mới với mã mới sau khi xác nhận lệnh cũ đã hủy và khoản giữ đã xử lý |

### 9.1. Yêu cầu hủy đang chờ

Gửi yêu cầu hủy không đồng nghĩa lệnh đã hủy. Trạng thái `CANCEL_REQUESTED` phải được theo dõi cho đến khi có xác nhận hủy hoặc kết quả cho biết lệnh đã hoàn tất. Trong thời gian đó, không giải phóng khoản giữ hoặc ghi Có lại tiền nếu chưa có căn cứ.

### 9.2. Khách hàng khẳng định người hưởng chưa nhận tiền

Việc người hưởng nói chưa thấy tiền trong tài khoản không tự chứng minh lệnh thất bại. Có thể ngân hàng nhận chưa cập nhật sao kê, tiền đang chờ phân bổ, người hưởng tra cứu sai tài khoản hoặc giao dịch bị treo ở chặng trung gian. Ngân hàng gửi cần tra cứu tham chiếu, đối chiếu trạng thái quyết toán và yêu cầu ngân hàng nhận xác minh.

### 9.3. Khách hàng đã gửi hai lần và cả hai đều thành công

Nếu điều tra xác nhận khách hàng đã tạo hai lệnh độc lập và cả hai đã thanh toán, ngân hàng không tự đảo một lệnh chỉ vì khách hàng cho rằng mình chỉ định gửi một lần. Cần xác minh bằng chứng xác nhận, mã lệnh, lịch sử kênh, thông tin phê duyệt và trạng thái từng giao dịch. Nếu thực sự là một ý định bị xử lý hai lần do lỗi nhận diện retry, ngân hàng phải mở sự cố giao dịch trùng và xử lý thu hồi/hoàn trả theo thẩm quyền.

## 10. Đối soát giao dịch chưa rõ kết quả

Đối soát là căn cứ xác định lệnh đã được thực hiện ở đâu, tiền đang ở tài khoản nào và có thể tiếp tục, hủy hoặc hoàn trả hay không. Mỗi lệnh `UNKNOWN` phải được quản lý riêng; không chỉ tổng hợp số tiền treo mà thiếu mã giao dịch.

### 10.1. Nguồn dữ liệu cần đối chiếu

| Nguồn | Nội dung cần kiểm tra |
|---|---|
| Hồ sơ yêu cầu của kênh | Mã yêu cầu, khóa idempotency, nội dung khách hàng xác nhận và lịch sử gửi lại |
| Hồ sơ lệnh ngân hàng | Mã lệnh, trạng thái, người lập, xác thực, phê duyệt và thời điểm xử lý |
| Hồ sơ khoản giữ | Số tiền ban đầu/còn giữ, tài khoản nguồn, trạng thái và lịch sử giải phóng |
| Sổ phụ tài khoản nguồn | Đã ghi Nợ chưa, số tiền, phí, ngày hạch toán và số dư sau giao dịch |
| Sổ cái/tài khoản trung gian | Tiền đã chuyển sang clearing/tài khoản thanh toán/phải trả nào |
| Hệ thống thanh toán | Mã tham chiếu, đã nhận, đang xử lý, quyết toán, từ chối hay trả lại |
| Ngân hàng nhận | Đã ghi Có người hưởng chưa, số tiền và ngày giá trị |
| Sổ phụ người hưởng (khi có thể xác minh) | Dòng ghi Có, phí nhận và trạng thái khả dụng |
| Hồ sơ phí | Phí đã tính, giữ, ghi Nợ, thu, miễn hoặc hoàn |
| Nhật ký xử lý | Lần gửi, lần retry, phản hồi, lỗi, người xử lý và thời điểm |

### 10.2. Trình tự xử lý một lệnh `UNKNOWN`

1. Khóa việc tạo thêm lệnh thay thế cho cùng ý định; giữ mã lệnh và khóa idempotency gốc.
2. Xác định tiền đang ở trạng thái chưa giữ, đang giữ hay đã ghi Nợ.
3. Tra cứu hệ thống thanh toán/đối tác bằng mã tham chiếu gốc.
4. Đối chiếu tài khoản clearing/tài khoản thanh toán và dữ liệu quyết toán.
5. Nếu đã thanh toán, cập nhật trạng thái lệnh gốc và xác minh số tiền ghi Có người hưởng.
6. Nếu bị từ chối cuối, giải phóng khoản giữ hoặc xử lý hoàn trả theo trạng thái hạch toán.
7. Nếu đã hoàn trả, ghi nhận dòng tiền về và xử lý phí/chênh lệch theo điều khoản.
8. Nếu chưa có kết quả, giữ `UNKNOWN`, tạo hồ sơ tra soát có người phụ trách và thời hạn xử lý.
9. Chỉ đóng ngoại lệ khi trạng thái lệnh, số dư, khoản giữ/bút toán và kết quả đối tác đã khớp.

### 10.3. Các sai lệch phải nhận diện

- Kênh báo timeout nhưng lệnh đã ghi Nợ và đã quyết toán.
- Lệnh đã ghi Nợ nhưng không tìm thấy tham chiếu tại hệ thống thanh toán.
- Hệ thống thanh toán báo đã quyết toán nhưng ngân hàng nhận chưa ghi Có.
- Ngân hàng nhận đã ghi Có nhưng ngân hàng gửi vẫn hiển thị `PROCESSING`.
- Cùng khóa idempotency tạo ra hai mã giao dịch hoặc hai khoản giữ.
- Hai lệnh độc lập bị gộp thành một vì cùng tài khoản, người hưởng và số tiền.
- Khoản giữ được giải phóng trong khi lệnh thực tế đã thanh toán.
- Lệnh đã ghi Nợ nhưng hệ thống tiếp tục giữ thêm cùng số tiền làm giảm khả dụng hai lần.
- Phí bị thu hai lần khi khách hàng hoặc hệ thống gửi lại.
- Giao dịch hoàn trả đã về nhưng chưa ghi Có lại hoặc chưa tất toán tài khoản trung gian.
- Trạng thái từ chối được ghi nhận nhưng không có bằng chứng từ hệ thống thanh toán.
- Khóa idempotency hết hạn trong khi lệnh vẫn chưa rõ kết quả.

Mỗi ngoại lệ cần có mã lệnh, mã tham chiếu, số tiền, đồng tiền, tài khoản nguồn/đích, trạng thái từng nguồn, số dư và khoản giữ/bút toán, tuổi ngoại lệ, đơn vị phụ trách và bằng chứng đóng. Không dùng bút toán tổng hợp để làm khớp số dư khi chưa xác định giao dịch nguồn.

## 11. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều khách hàng có thể gửi lại lệnh cùng lúc do ứng dụng phản hồi chậm. Một lệnh cũng có thể được truyền lại qua nhiều chặng. Nếu mỗi lần gửi lại tạo thêm hồ sơ tài chính, ngân hàng có thể ghi Nợ trùng, thu phí trùng hoặc ghi Có người hưởng nhiều lần.

### 11.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian tiếp nhận yêu cầu và tạo mã lệnh.
- Thời gian xác thực, phê duyệt và kiểm tra số dư/hạn mức.
- Thời gian tạo khoản giữ và cập nhật số dư khả dụng.
- Thời gian ghi Nợ và gửi lệnh sang hệ thống thanh toán.
- Thời gian nhận xác nhận tiếp nhận, quyết toán và kết quả ghi Có người hưởng.
- Thời gian tra cứu trạng thái sau timeout và trả kết quả cho kênh.
- Thời gian xử lý ngoại lệ `UNKNOWN` và đối soát cuối ngày.

Mục tiêu p95/p99 và thời hạn tối đa cần được xác định theo kênh, loại thanh toán và phụ thuộc đối tác. Phản hồi “đã nhận yêu cầu” khác “đã ghi Nợ”; “đã ghi Nợ” khác “đã thanh toán”; “đã thanh toán” khác “đã ghi Có người hưởng”. Nếu giao dịch xử lý bất đồng bộ, kênh cần cung cấp mã tra cứu ổn định và trạng thái rõ ràng thay vì yêu cầu khách hàng gửi lệnh mới.

### 11.2. Tính đúng số dư khi nhiều lệnh đồng thời

- Kiểm tra số dư khả dụng và tạo khoản giữ phải tính đến mọi lệnh độc lập đang giữ tiền trên cùng tài khoản.
- Cùng một khóa idempotency chỉ tạo một hồ sơ lệnh và một khoản giữ hiệu lực cho cùng nghĩa vụ.
- Hai khóa khác nhau có bằng chứng hai ý định riêng phải được kiểm tra độc lập; tổng nghĩa vụ không được vượt số dư/hạn mức hợp lệ.
- Khi ghi Nợ, khoản giữ tương ứng phải được tất toán/điều chỉnh để không giảm khả dụng hai lần.
- Khi từ chối cuối, giải phóng đúng khoản giữ của lệnh đó; không giải phóng khoản giữ của lệnh khác.
- Phí chỉ được tính/thu một lần cho cùng lệnh; hai lệnh độc lập có thể có hai khoản phí.
- Kết quả ghi Có người hưởng phải được liên kết với mã lệnh gốc để ngăn ghi Có trùng.
- Giao dịch `UNKNOWN` không được tự giải phóng hoặc ghi Nợ lại khi chưa tra cứu.
- Bút toán Nợ/Có và tài khoản trung gian phải đối chiếu được theo mã tham chiếu.

### 11.3. Cạnh tranh giữa retry và lệnh mới

Nếu khách hàng gửi lại cùng lúc từ ứng dụng và kênh quầy, ngân hàng phải nhận diện cùng khóa và trả cùng giao dịch. Nếu khách hàng chủ động tạo lệnh mới trong khi lệnh cũ chưa rõ kết quả, hệ thống cần cảnh báo trạng thái cũ và yêu cầu xác nhận rõ đây là ý định mới; việc xác nhận không được bỏ qua kiểm tra số dư/hạn mức hoặc quy trình cảnh báo rủi ro trùng.

Không tự động chặn mọi lệnh giống nhau vì hai giao dịch hợp lệ có thể cùng số tiền và người hưởng. Cũng không tự động chấp nhận mọi lệnh có mã mới vì mã mới có thể được tạo do lỗi kênh. Cần kết hợp định danh, bằng chứng xác nhận và trạng thái tài chính của lệnh trước.

### 11.4. Đối soát liên tục và cuối ngày

Đối soát các lệnh chưa rõ phải diễn ra trong ngày theo mức độ ưu tiên và thời hạn của phương thức. Cuối ngày, đối chiếu số lệnh đã tiếp nhận, đã giữ tiền, đã ghi Nợ, đã gửi, đã quyết toán, đã ghi Có người hưởng, bị từ chối, bị hủy, hoàn trả và còn `UNKNOWN`.

Các chỉ tiêu cần theo dõi gồm tổng tiền đang giữ, tổng tiền đã ghi Nợ nhưng chưa có kết quả cuối, số lệnh đã ghi Nợ nhưng không tìm thấy ở đối tác, số lệnh đã quyết toán nhưng chưa ghi Có, số lần retry theo khóa, số giao dịch có nhiều mã tham chiếu và số khoản phí thu trùng. Mỗi ngoại lệ phải có người phụ trách, tuổi ngoại lệ và kết quả xử lý; không đóng ngày chỉ bằng cách điều chỉnh số dư tổng.

## 12. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Khách hàng gửi lệnh chuyển tiền hợp lệ và nhận mã lệnh | Có mã yêu cầu, mã lệnh và khóa idempotency liên kết; lưu nội dung đã xác nhận |
| AC-02 | Kênh timeout sau khi ngân hàng đã tiếp nhận lệnh | Tra cứu cùng khóa trả hồ sơ lệnh cũ; không tạo lệnh mới |
| AC-03 | Kênh timeout trước khi yêu cầu được ngân hàng tiếp nhận và có bằng chứng chưa tạo hồ sơ/tác động tài chính | Cho phép gửi yêu cầu theo quy tắc; mã/khóa mới chỉ được tạo cho ý định chưa từng được tiếp nhận |
| AC-04 | Cùng khóa idempotency được gửi lại nhiều lần khi lệnh đang `PROCESSING` | Trả cùng mã lệnh/giao dịch và trạng thái hiện tại; không tạo thêm khoản giữ hoặc bút toán |
| AC-05 | Cùng khóa idempotency được gửi lại sau khi lệnh đã thành công | Trả kết quả và biên nhận giao dịch gốc; không ghi Nợ/Có hoặc thu phí lần hai |
| AC-06 | Cùng khóa idempotency được gửi lại sau khi lệnh bị từ chối cuối | Trả kết quả từ chối cũ; lệnh mới chỉ được tạo với ý định mới và mã riêng |
| AC-07 | Cùng khóa được gửi lại nhưng thay tài khoản nguồn | Phát hiện xung đột nội dung; không sửa lệnh gốc hoặc dùng phê duyệt cũ |
| AC-08 | Cùng khóa được gửi lại nhưng thay người hưởng | Phát hiện xung đột; không chuyển tiền đến người hưởng mới bằng lệnh cũ |
| AC-09 | Cùng khóa được gửi lại nhưng thay số tiền/đồng tiền/phí | Phát hiện xung đột; không tính lại phí hoặc ghi Nợ theo nội dung mới |
| AC-10 | Một lệnh đã giữ 4.005.000 đồng và được gửi lại cùng khóa | Chỉ có một khoản giữ 4.005.000 đồng; số dư khả dụng không giảm thêm |
| AC-11 | Lệnh đã ghi Nợ nhưng chưa có phản hồi hệ thống thanh toán | Trạng thái `UNKNOWN`/đang xử lý; không ghi Nợ lần hai hoặc tự hoàn tiền |
| AC-12 | Hệ thống thanh toán đã quyết toán nhưng phản hồi về ngân hàng gửi bị mất | Tra cứu tham chiếu gốc trả kết quả quyết toán; cập nhật giao dịch gốc, không gửi lệnh mới |
| AC-13 | Ngân hàng nhận đã ghi Có nhưng thông báo về khách hàng bị mất | Retry trả trạng thái đã ghi Có; không ghi Có người hưởng lần hai |
| AC-14 | Lệnh bị từ chối cuối trước khi ghi Nợ nhưng đã giữ tiền | Giải phóng đúng khoản giữ một lần; số dư sổ cái không đổi |
| AC-15 | Lệnh đã ghi Nợ và sau đó được hoàn trả | Tạo giao dịch hoàn/đảo có tham chiếu gốc; ghi Có theo số tiền thực nhận/nghĩa vụ hoàn |
| AC-16 | Cùng lệnh được gửi lại sau khi đã thu phí | Không tạo nghĩa vụ phí hoặc bút toán thu phí thứ hai |
| AC-17 | Cùng lệnh được gửi lại khi phí mới chỉ được giữ | Duy trì một khoản giữ phí; khi lệnh bị từ chối cuối thì giải phóng theo điều khoản |
| AC-18 | Hai lệnh độc lập cùng số tiền và người hưởng có mã/khóa riêng | Xử lý hai lệnh riêng; nếu cả hai thành công thì có hai lần ghi Nợ/Có và phí tương ứng |
| AC-19 | Hai lệnh độc lập cùng tài khoản có tổng tiền vượt số dư khả dụng | Không chấp nhận cả hai dựa trên cùng số dư cũ nếu không có hạn mức/thấu chi hợp lệ |
| AC-20 | Hai lệnh độc lập cùng tài khoản nằm trong số dư/hạn mức | Có thể xử lý cả hai; mỗi lệnh có khoản giữ, phê duyệt, bút toán và trạng thái riêng |
| AC-21 | Khách hàng gửi lại cùng lệnh từ hai kênh khác nhau | Cùng khóa/định danh được nhận diện; trả cùng mã giao dịch, không tạo tác động tài chính trùng |
| AC-22 | Khách hàng tạo lệnh mới khi lệnh cũ còn `UNKNOWN` | Hiển thị/cảnh báo trạng thái cũ và yêu cầu xác nhận ý định mới; không bỏ qua kiểm tra trùng và số dư |
| AC-23 | Lệnh `PENDING_APPROVAL` được gửi lại | Trả trạng thái chờ phê duyệt; không tự phê duyệt hoặc tạo yêu cầu duyệt trùng |
| AC-24 | Người duyệt đã phê duyệt nhưng phản hồi bị mất | Tra cứu và trả quyết định phê duyệt gốc; không sử dụng quyền duyệt hai lần hoặc thay nội dung lệnh |
| AC-25 | Hệ thống nội bộ chạy lại bước ghi Nợ sau lỗi | Kiểm tra trạng thái bút toán gốc; chỉ ghi một lần, không nhân đôi tác động sổ cái |
| AC-26 | Ngân hàng nhận nhận lại cùng thông điệp thanh toán | Nhận diện cùng mã tham chiếu; không ghi Có người hưởng lần hai |
| AC-27 | Khóa idempotency hết hạn nhưng lệnh cũ chưa rõ kết quả | Tra cứu mã lệnh/tham chiếu/sổ phụ trước khi tạo lệnh mới; không kết luận thất bại chỉ vì khóa hết hạn |
| AC-28 | Giao dịch có nhiều lần retry nhưng chỉ một lần thực hiện | Lưu đầy đủ lịch sử gửi lại; một khoản giữ, một lần ghi Nợ/Có và một nghĩa vụ phí |
| AC-29 | Một lệnh có hai mã giao dịch do lỗi xử lý | Tạo ngoại lệ trùng; ngăn xử lý tiếp và điều tra tác động tiền trước khi điều chỉnh/hoàn trả |
| AC-30 | Đối soát thấy ngân hàng gửi ghi Nợ nhưng đối tác chưa có tham chiếu | Mở tra soát theo mã gốc; duy trì trạng thái chưa rõ; không tạo lệnh thay thế |
| AC-31 | Đối soát thấy đối tác đã quyết toán nhưng sổ phụ người gửi chưa ghi Nợ | Tạo ngoại lệ và xử lý bút toán theo thẩm quyền; không bỏ qua nghĩa vụ thanh toán |
| AC-32 | Đối soát thấy khoản giữ còn hiệu lực sau khi lệnh đã ghi Nợ | Tất toán khoản giữ tương ứng; số dư khả dụng không bị giảm hai lần |
| AC-33 | Tải cao có nhiều retry cùng khóa | Mỗi lệnh chỉ có một tác động tài chính; trạng thái trả về nhất quán và p95/p99 theo mục tiêu |
| AC-34 | Tải cao có hai lệnh độc lập đồng thời trên cùng tài khoản | Kiểm tra số dư/hạn mức nhất quán; không chấp nhận vượt số dư do đọc cùng số dư cũ |
| AC-35 | Cuối ngày còn lệnh `UNKNOWN` | Có danh sách mã lệnh/tham chiếu, số tiền, khoản giữ/bút toán, tuổi ngoại lệ và đơn vị phụ trách |
| AC-36 | Đóng hồ sơ giao dịch sau tra soát | Có bằng chứng kết quả cuối, số dư/bút toán khớp, phí được xử lý và lịch sử retry được lưu |

### Checklist dữ liệu cần có để tra soát

- Mã yêu cầu kênh, khóa idempotency, mã lệnh ngân hàng và mã giao dịch.
- Mã tham chiếu hệ thống thanh toán/đối tác và mã end-to-end nếu có.
- Tài khoản nguồn, người hưởng, ngân hàng nhận, số tiền và đồng tiền.
- Nội dung lệnh đã xác nhận, dấu kiểm tra nội dung và lịch sử thay đổi.
- Bằng chứng xác thực, phê duyệt, người lập/duyệt và hạn mức tại thời điểm xử lý.
- Trạng thái lệnh theo từng chặng, thời điểm gửi/nhận phản hồi và lịch sử retry.
- Số dư sổ cái, số dư khả dụng, khoản giữ, số tiền đã ghi Nợ/Có và tài khoản trung gian.
- Phí, phiên bản biểu phí, bên chịu phí, trạng thái giữ/thu/hoàn và bút toán đối ứng.
- Dữ liệu quyết toán, xác nhận ngân hàng nhận và kết quả ghi Có người hưởng.
- Hồ sơ tra soát, tuổi ngoại lệ, đơn vị phụ trách và bằng chứng đóng.

Khi các dữ liệu này được liên kết đầy đủ, ngân hàng có thể xác định một yêu cầu đã được tiếp nhận hay chưa, tiền đang bị giữ hay đã ghi Nợ, giao dịch đã đến ngân hàng nhận chưa và có được phép tạo lệnh mới hay không. Gửi lại cùng ý định phải trả về cùng giao dịch và không tạo tác động tài chính lần hai; hai lệnh độc lập phải được xử lý riêng theo số dư, hạn mức và quyền phê duyệt.
