# Phân biệt lệnh giao dịch, giao dịch đã thực hiện và bút toán

Trong nghiệp vụ ngân hàng, một yêu cầu chuyển tiền, một giao dịch đã được ngân hàng thực hiện và bút toán ghi nhận biến động tài chính là ba đối tượng có liên quan nhưng không đồng nhất. Phân biệt đúng ba đối tượng này giúp ngân hàng trả lời chính xác các câu hỏi: khách hàng mới gửi yêu cầu hay tiền đã thực sự được xử lý; số dư đã thay đổi hay mới chỉ bị giữ chỗ; giao dịch đã được ghi sổ chưa; và khi kết quả chưa rõ thì phải tra soát thế nào để không trừ tiền hai lần.

Trong phạm vi nghiệp vụ ngân hàng, bài học này xem xét chuỗi từ lệnh giao dịch đến giao dịch thực hiện, bút toán, biến động số dư, hạn mức, phê duyệt và đối soát. Đây là phần kiến thức cốt lõi của dịch vụ ngân hàng: từ tài khoản, tiền gửi và tín dụng đến chuyển tiền, ghi sổ và đối soát cuối ngày.

## 1. Ba đối tượng trả lời ba câu hỏi khác nhau

| Đối tượng | Câu hỏi nghiệp vụ | Bản chất | Bằng chứng cần tra cứu |
|---|---|---|---|
| **Lệnh giao dịch** (instruction/order) | Khách hàng hoặc hệ thống yêu cầu ngân hàng làm gì? | Ý định/yêu cầu cần được kiểm tra, xác thực, phê duyệt và xử lý | Mã lệnh, người lập, kênh nhận, nội dung yêu cầu, thời điểm, trạng thái xác thực và phê duyệt |
| **Giao dịch đã thực hiện** (executed transaction) | Ngân hàng đã thực hiện hành động nghiệp vụ nào? | Sự kiện nghiệp vụ được ngân hàng chấp nhận và xử lý theo quy tắc của sản phẩm | Mã giao dịch, trạng thái xử lý, tài khoản liên quan, số tiền, thời điểm thực hiện, mã tham chiếu bên ngoài nếu có |
| **Bút toán** (accounting entry/journal) | Việc thực hiện đó được phản ánh vào sổ kế toán ra sao? | Ghi nhận Nợ/Có vào các tài khoản kế toán hoặc tài khoản khách hàng | Mã bút toán, tài khoản Nợ/Có, số tiền, tiền tệ, ngày hạch toán, ngày giá trị và mã giao dịch nguồn |

### 1.1. Lệnh giao dịch là yêu cầu, chưa phải bằng chứng tiền đã dịch chuyển

Lệnh giao dịch hình thành khi khách hàng, nhân viên ngân hàng hoặc một hệ thống nghiệp vụ yêu cầu thực hiện một hành động. Ví dụ: khách hàng tạo lệnh chuyển 1.000.000 đồng từ tài khoản A sang tài khoản B. Lệnh cần có đủ thông tin để ngân hàng xác định đúng chủ thể, tài khoản, người thụ hưởng, số tiền, loại tiền, phí, kênh, thời điểm và điều kiện xử lý.

Tùy nghiệp vụ, lệnh có thể còn phải qua xác thực khách hàng, kiểm tra trạng thái tài khoản, kiểm tra số dư khả dụng, hạn mức, quy tắc phòng chống gian lận hoặc phê duyệt của người có thẩm quyền. Một lệnh bị từ chối ở các bước này vẫn là một yêu cầu đã được tiếp nhận hoặc ghi nhận, nhưng không tạo ra giao dịch chuyển tiền thành công và không được ghi giảm số dư sổ cái của tài khoản nguồn.

Mã lệnh phải đủ ổn định để ngân hàng nhận diện cùng một yêu cầu khi kênh gửi lại do mất kết nối hoặc không nhận được phản hồi. Không dùng riêng tổ hợp tài khoản nguồn, người thụ hưởng, số tiền và thời điểm gần nhau để kết luận hai lệnh là một.

### 1.2. Giao dịch đã thực hiện là sự kiện nghiệp vụ

Giao dịch ghi nhận hành động ngân hàng đã thực hiện theo một lệnh hoặc theo một sự kiện nghiệp vụ hợp lệ. Ví dụ: ngân hàng đã ghi nợ tài khoản nguồn và ghi có tài khoản thụ hưởng trong một giao dịch chuyển tiền nội bộ; hoặc đã tiếp nhận và xử lý một khoản giải ngân theo hợp đồng tín dụng.

Một bản ghi giao dịch có thể được tạo trước khi hoàn tất toàn bộ vòng đời, vì vậy phải đọc trạng thái của nó. Các trạng thái như `PENDING`, `PROCESSING` hoặc `UNKNOWN` không chứng minh giao dịch đã hoàn tất. Chỉ trạng thái được định nghĩa rõ là đã thực hiện/đã ghi sổ/đã thanh toán theo quy tắc của từng sản phẩm mới được dùng làm căn cứ xác nhận kết quả tương ứng.

Khái niệm “đã thực hiện” phải gắn với điểm hoàn tất nghiệp vụ cụ thể. Với chuyển tiền nội bộ, điểm này thường là lúc hai phía tài khoản được ghi nhận nhất quán. Với chuyển tiền liên ngân hàng, việc ngân hàng gửi lệnh sang hệ thống thanh toán chưa nhất thiết đồng nghĩa ngân hàng thụ hưởng đã nhận và ghi có tiền. Trạng thái gửi đi, chấp nhận tại hệ thống trung gian, quyết toán liên ngân hàng và ghi có người thụ hưởng cần được phân biệt.

### 1.3. Bút toán là bằng chứng ghi nhận kế toán

Bút toán phản ánh tác động tài chính của giao dịch lên sổ cái hoặc sổ phụ. Một giao dịch có thể sinh một nhóm bút toán gồm nhiều dòng Nợ/Có, chẳng hạn phần tiền chuyển, phí, thuế hoặc tài khoản trung gian. Một lệnh bị từ chối trước khi phát sinh tác động tài chính sẽ không có bút toán ghi giảm tiền của khách hàng.

Trong một bút toán kép, tổng phát sinh Nợ phải bằng tổng phát sinh Có theo đồng tiền và quy tắc hạch toán áp dụng. Mỗi dòng cần liên kết được với giao dịch nguồn, tài khoản kế toán, số tiền, tiền tệ, ngày hạch toán và ngày giá trị. Không thể kết luận giao dịch đã ghi sổ chỉ vì có mã lệnh, cũng không thể kết luận khách hàng đã yêu cầu giao dịch chỉ từ một dòng sổ cái không có tham chiếu nguồn.

## 2. Quan hệ giữa lệnh, giao dịch và bút toán

Một lệnh có thể bị từ chối hoặc hết hạn trước khi tạo giao dịch thực hiện. Khi được xử lý, lệnh thường liên kết với một giao dịch nghiệp vụ; giao dịch có thể sinh một hoặc nhiều nhóm bút toán. Phí, thuế, phân bổ vào tài khoản trung gian hoặc các bước nghiệp vụ riêng có thể khiến một giao dịch có nhiều dòng hạch toán. Việc điều chỉnh sau đó phải có tham chiếu tới giao dịch và bút toán ban đầu.

```mermaid
flowchart TD
    A[Khách hàng / hệ thống gửi lệnh] --> B[Tiếp nhận và kiểm tra lệnh]
    B --> C{Hợp lệ và đủ điều kiện?}
    C -- Không --> D[Từ chối / hết hạn]
    C -- Có --> E{Cần xác thực hoặc phê duyệt?}
    E -- Có --> F[Chờ xác thực / phê duyệt]
    F --> G{Được chấp thuận?}
    G -- Không --> D
    G -- Có --> H[Thực hiện giao dịch]
    E -- Không --> H
    H --> I[Phát sinh bút toán]
    I --> J[Đối chiếu và xác nhận trạng thái]
```

Sơ đồ thể hiện luồng khái quát. Tên trạng thái, thứ tự giữ chỗ và thời điểm ghi sổ có thể khác nhau theo sản phẩm, kênh và quy định thanh toán. Hồ sơ lệnh, hồ sơ giao dịch và dữ liệu bút toán phải liên kết bằng mã tham chiếu có thể truy vết xuyên suốt.

| Tình huống | Lệnh | Giao dịch | Bút toán tài khoản khách hàng |
|---|---|---|---|
| Lệnh sai thông tin và bị từ chối | Có, trạng thái từ chối | Không có giao dịch thực hiện thành công | Không ghi giảm tiền; nếu có phí từ chối thì phải theo quy tắc riêng và có bút toán riêng |
| Lệnh hợp lệ, đang chờ phê duyệt | Có, đang chờ | Chưa thực hiện | Chưa ghi sổ; có thể giữ chỗ nếu quy định sản phẩm cho phép |
| Chuyển tiền nội bộ đã ghi sổ | Có, được chấp thuận | Có, hoàn tất theo quy tắc chuyển nội bộ | Có bút toán ghi giảm nguồn và ghi tăng đích, cùng các khoản phí nếu có |
| Chuyển tiền liên ngân hàng đã gửi nhưng chưa có kết quả cuối | Có | Có hồ sơ xử lý, trạng thái đang chờ kết quả | Có thể đã ghi nợ khách hàng và ghi Có tài khoản thanh toán/chờ xử lý; chưa được khẳng định người thụ hưởng đã nhận tiền |
| Giao dịch đã ghi sổ nhưng kênh không nhận được phản hồi | Có | Có, trạng thái đã thực hiện | Bút toán đã tồn tại; gửi lại cùng lệnh phải trả về kết quả cũ, không ghi nợ lần nữa |

## 3. Trạng thái nghiệp vụ và điểm làm thay đổi số dư

Không nên gộp mọi trạng thái thành “thành công” hoặc “thất bại”. Một vòng đời chuyển tiền điển hình có thể gồm:

| Trạng thái | Ý nghĩa nghiệp vụ | Tác động thường gặp lên tiền |
|---|---|---|
| `CREATED` / `RECEIVED` | Lệnh được tạo hoặc đã được kênh gửi đến ngân hàng | Chưa ghi sổ; chưa thay đổi số dư sổ cái |
| `VALIDATED` | Đã qua kiểm tra dữ liệu, tài khoản và điều kiện ban đầu | Chưa ghi sổ; có thể chuẩn bị kiểm tra/giữ hạn mức |
| `PENDING_AUTH` / `PENDING_APPROVAL` | Đang chờ khách hàng xác thực hoặc người có thẩm quyền duyệt | Chưa thực hiện; có thể giữ chỗ theo quy tắc sản phẩm |
| `ACCEPTED` / `QUEUED` | Ngân hàng chấp nhận xử lý và đưa vào hàng đợi | Chưa mặc nhiên đồng nghĩa đã ghi sổ |
| `PROCESSING` | Đang thực hiện các bước nghiệp vụ hoặc chờ hệ thống thanh toán | Có thể đang giữ tiền, đã ghi một phần theo mô hình sản phẩm, hoặc chưa ghi sổ; phải kiểm tra hồ sơ thực tế |
| `POSTED` / `EXECUTED` | Bút toán đã được ghi nhận và hành động tương ứng đã thực hiện theo quy tắc sản phẩm | Số dư sổ cái thay đổi theo bút toán |
| `SETTLED` / `COMPLETED` | Đã đạt điểm hoàn tất/đối soát cuối được định nghĩa cho nghiệp vụ | Được xác nhận hoàn tất trong phạm vi nghiệp vụ đó |
| `REJECTED` / `CANCELLED` / `EXPIRED` | Bị từ chối, hủy hợp lệ hoặc hết hạn trước khi hoàn tất | Không có bút toán ghi giảm nếu chưa ghi sổ; phải giải phóng khoản giữ chỗ nếu có |
| `UNKNOWN` / `PENDING_RECONCILIATION` | Chưa xác định được kết quả do mất phản hồi hoặc dữ liệu giữa các bên chưa khớp | Không được tự động tạo một lần ghi nợ mới; phải tra cứu và đối soát |

`POSTED` và `SETTLED` không phải lúc nào cũng đồng nghĩa. Với giao dịch nội bộ, ghi sổ hai tài khoản có thể là điểm hoàn tất. Với giao dịch qua mạng thanh toán bên ngoài, ngân hàng có thể đã ghi nhận nghĩa vụ thanh toán nhưng vẫn chờ kết quả quyết toán hoặc xác nhận từ ngân hàng thụ hưởng. Quy tắc trạng thái phải nêu rõ điểm nào được phép hiển thị “đã chuyển thành công” cho khách hàng.

### 3.1. Phân biệt số dư sổ cái và số dư khả dụng

- **Số dư sổ cái** phản ánh các khoản đã được ghi sổ vào tài khoản theo quy tắc hạch toán.
- **Số dư khả dụng** phản ánh số tiền khách hàng có thể sử dụng tại thời điểm tra cứu sau khi xét các khoản giữ chỗ, phong tỏa, hạn mức thấu chi và các ràng buộc liên quan.
- **Khoản giữ chỗ** làm giảm số tiền có thể sử dụng nhưng chưa nhất thiết tạo bút toán ghi giảm số dư sổ cái.
- **Hạn mức** là giới hạn sử dụng theo sản phẩm, khách hàng, tài khoản, kênh, loại giao dịch hoặc khoảng thời gian. Hạn mức được kiểm tra và có thể được giữ/tiêu thụ theo quy tắc riêng; không đồng nhất với số dư tiền gửi.

Ví dụ, tài khoản có số dư sổ cái 10.000.000 đồng. Khách hàng lập lệnh chuyển 1.000.000 đồng, phí dự kiến 5.000 đồng. Nếu ngân hàng giữ chỗ tổng 1.005.000 đồng khi chấp nhận lệnh, số dư khả dụng giảm còn 8.995.000 đồng trong khi số dư sổ cái vẫn là 10.000.000 đồng. Khi giao dịch được ghi sổ, bút toán mới làm giảm số dư sổ cái của tài khoản nguồn 1.005.000 đồng và khoản giữ chỗ được tất toán. Nếu lệnh bị hủy hợp lệ trước khi ghi sổ, ngân hàng giải phóng khoản giữ chỗ; số dư sổ cái không cần bút toán hoàn lại vì chưa từng bị ghi giảm.

Không được cộng khoản giữ chỗ vào số tiền đã ghi sổ hoặc vừa trừ số dư khả dụng do giữ chỗ, vừa trừ thêm lần nữa khi tính số dư khả dụng sau ghi sổ. Cách tính phải loại trừ khoản giữ chỗ đã được chuyển thành bút toán.

## 4. Đọc tác động của bút toán lên tài khoản

Trong kế toán ngân hàng, Nợ/Có được xác định theo loại tài khoản kế toán. Với tài khoản tiền gửi khách hàng, ngân hàng ghi nhận tiền gửi là một khoản nợ phải trả đối với khách hàng:

- Ghi **Nợ** tài khoản tiền gửi khách hàng làm giảm nghĩa vụ tiền gửi của ngân hàng, tương ứng số dư tiền gửi của khách hàng giảm.
- Ghi **Có** tài khoản tiền gửi khách hàng làm tăng nghĩa vụ tiền gửi của ngân hàng, tương ứng số dư tiền gửi của khách hàng tăng.
- Với tài khoản tài sản như dư nợ cho vay, chiều tăng/giảm theo Nợ/Có khác với tài khoản tiền gửi. Vì vậy không diễn giải “Nợ luôn là giảm” hoặc “Có luôn là tăng” cho mọi tài khoản.

### 4.1. Ví dụ chuyển tiền nội bộ có thu phí

Khách hàng A chuyển 1.000.000 đồng cho khách hàng B. Phí chuyển tiền là 5.000 đồng và được thu cùng lúc. Giả sử cả hai tài khoản đều là tài khoản tiền gửi bằng VND và giao dịch được ghi sổ thành công.

| Dòng bút toán | Tài khoản | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---|---:|---:|---|
| 1 | Tiền gửi khách hàng A | 1.005.000 |  | Giảm nghĩa vụ tiền gửi đối với A, gồm tiền chuyển và phí |
| 2 | Tiền gửi khách hàng B |  | 1.000.000 | Tăng nghĩa vụ tiền gửi đối với B |
| 3 | Thu nhập phí dịch vụ |  | 5.000 | Ghi nhận doanh thu phí theo chính sách kế toán |
| **Tổng** |  | **1.005.000** | **1.005.000** | **Tổng Nợ bằng tổng Có** |

Sau khi ghi sổ, số dư tiền gửi của A giảm 1.005.000 đồng, số dư tiền gửi của B tăng 1.000.000 đồng. Phí 5.000 đồng được ghi nhận theo tài khoản thu nhập phí. Không được chỉ nhìn thấy bút toán ghi Nợ tài khoản A rồi kết luận toàn bộ 1.005.000 đồng đã được chuyển cho B.

Nếu phí được thu riêng hoặc ghi nhận qua tài khoản trung gian, cấu trúc dòng bút toán sẽ khác, nhưng tổng Nợ và Có vẫn phải cân bằng và từng dòng phải có căn cứ nghiệp vụ.

### 4.2. Bút toán không phải bản sao của lệnh

Lệnh thể hiện điều khách hàng yêu cầu; bút toán thể hiện ngân hàng ghi nhận tác động tài chính thực tế. Ví dụ, khách hàng yêu cầu chuyển 1.000.000 đồng nhưng ngân hàng tính phí 5.000 đồng. Lệnh có thể lưu số tiền chuyển là 1.000.000 đồng và biểu phí áp dụng; nhóm bút toán có tổng ghi Nợ tài khoản khách hàng là 1.005.000 đồng. Khi tra soát, phải đối chiếu cả số tiền chuyển, phí, tổng số tiền bị ghi nợ và các dòng hạch toán, không lấy một trường số tiền duy nhất để đại diện mọi ý nghĩa.

Một giao dịch giải ngân khoản vay cũng cho thấy sự khác biệt: lệnh giải ngân được lập và phê duyệt theo hợp đồng; giao dịch giải ngân ghi nhận việc ngân hàng thực hiện giải ngân; bút toán phản ánh tăng dư nợ cho vay và giảm tiền tại tài khoản nguồn hoặc tăng tiền gửi của khách hàng, tùy phương thức giải ngân. Hồ sơ lệnh, giao dịch và bút toán cần liên kết để giải thích được dư nợ và số tiền khách hàng thực nhận.

## 5. Phê duyệt, số dư và hạn mức

Phê duyệt là điều kiện cho phép lệnh được tiếp tục xử lý; phê duyệt tự nó không phải bút toán và không chứng minh tiền đã được chuyển. Quy tắc có thể phụ thuộc vào số tiền, loại tài khoản, sản phẩm, kênh, nhóm khách hàng, người thụ hưởng, quốc gia, mức độ rủi ro hoặc vai trò của người lập lệnh.

Với lệnh cần kiểm soát nhiều cấp, hồ sơ phải thể hiện người lập, người xác thực, người phê duyệt, thời điểm, quyết định và phạm vi được duyệt. Người phê duyệt phải có thẩm quyền phù hợp với hạn mức. Nếu nội dung lệnh thay đổi sau khi duyệt — chẳng hạn đổi tài khoản thụ hưởng hoặc tăng số tiền — quyết định duyệt cũ không mặc nhiên áp dụng cho nội dung mới.

Khi kiểm tra khả năng thực hiện, ngân hàng cần xác định rõ:

1. Số dư khả dụng tại thời điểm kiểm tra có đủ cho tiền chuyển, phí và các khoản phải thu hay không.
2. Hạn mức theo giao dịch, ngày, kênh hoặc người dùng còn đủ hay không.
3. Có khoản giữ chỗ hoặc giao dịch đang xử lý nào đã chiếm dụng số dư/hạn mức hay chưa.
4. Lệnh có cần phê duyệt bổ sung theo ngưỡng giá trị hoặc quy tắc sản phẩm hay không.
5. Khi lệnh bị từ chối, hủy hoặc hết hạn, khoản giữ chỗ và phần hạn mức đã giữ được giải phóng đúng thời điểm hay không.

Hai lệnh đồng thời trên cùng tài khoản phải được kiểm tra trên số dư và hạn mức có tính đến các lệnh đang được xử lý. Nếu mỗi lệnh đều đọc cùng một số dư cũ rồi cùng được chấp nhận, tổng tiền ghi nợ có thể vượt số dư khả dụng. Ngân hàng phải bảo đảm việc kiểm tra và chiếm dụng tiền/hạn mức có hiệu lực nhất quán khi có cạnh tranh đồng thời.

## 6. Gửi lại một lệnh và hai lệnh hợp lệ là hai tình huống khác nhau

Đây là điểm đặc biệt quan trọng trong chuyển tiền. Một yêu cầu được gửi lại do timeout hoặc mất phản hồi vẫn có thể là cùng một lệnh ban đầu. Ngược lại, hai lệnh riêng biệt có thể có cùng tài khoản nguồn, người thụ hưởng và số tiền nhưng vẫn là hai yêu cầu hợp lệ, mỗi lệnh có thể tạo một lần ghi nợ.

| Dấu hiệu | Gửi lại cùng một lệnh | Hai lệnh hợp lệ riêng biệt |
|---|---|---|
| Danh tính nghiệp vụ | Cùng mã lệnh hoặc khóa idempotency | Hai mã lệnh/khóa idempotency khác nhau |
| Nội dung | Cùng một nội dung nghiệp vụ | Có thể giống hệt nội dung nhưng được khách hàng tạo thành hai lệnh riêng |
| Nguyên nhân thường gặp | Kênh không nhận được phản hồi, tự retry, người dùng tra cứu/gửi lại cùng yêu cầu | Khách hàng chủ động lập hai lệnh hoặc hai yêu cầu độc lập được xác thực riêng |
| Xử lý đúng | Trả lại trạng thái và mã giao dịch của lần xử lý ban đầu; không tạo thêm giao dịch hoặc bút toán ghi nợ | Xử lý từng lệnh độc lập; mỗi lệnh phải qua kiểm tra số dư, hạn mức và phê duyệt |
| Tác động số dư | Tối đa một lần ghi nợ cho cùng một lệnh | Có thể có hai lần ghi nợ nếu cả hai lệnh đều hợp lệ và đủ điều kiện |

### 6.1. Ví dụ gửi lại cùng một lệnh

Khách hàng A gửi lệnh `ORD-1001` chuyển 2.000.000 đồng cho B. Ngân hàng đã ghi sổ thành công nhưng phản hồi về ứng dụng bị mất do kết nối gián đoạn. Ứng dụng gửi lại yêu cầu với cùng định danh lệnh/khóa idempotency và cùng nội dung. Ngân hàng phải nhận diện đây là lần gửi lại của `ORD-1001`, trả về mã giao dịch và trạng thái hiện có. Tài khoản A chỉ bị ghi nợ một lần.

Nếu cùng khóa idempotency được gửi lại nhưng số tiền hoặc người thụ hưởng khác với nội dung đã lưu, ngân hàng phải từ chối xung đột dữ liệu hoặc yêu cầu tạo lệnh mới theo quy trình. Không được âm thầm thay nội dung của lệnh cũ.

### 6.2. Ví dụ hai lệnh riêng biệt cùng trừ một tài khoản

Tài khoản A có số dư khả dụng 5.000.000 đồng. Khách hàng chủ động lập hai lệnh riêng: `ORD-2001` chuyển 1.000.000 đồng cho B và `ORD-2002` cũng chuyển 1.000.000 đồng cho B. Hai lệnh có mã riêng, được xác thực và đáp ứng điều kiện sản phẩm. Nếu không có phí hoặc khoản chiếm dụng khác, cả hai lệnh có thể được thực hiện; số dư tài khoản A giảm tổng cộng 2.000.000 đồng.

Ngân hàng không được gộp hai lệnh thành một chỉ vì tài khoản nguồn, tài khoản đích và số tiền giống nhau. Ngân hàng cũng không được bỏ qua lần ghi nợ thứ hai chỉ vì nội dung giao dịch trùng nhau. Việc xác định cùng lệnh phải dựa trên định danh yêu cầu được tạo và duy trì xuyên suốt quá trình retry, không dựa trên so sánh gần đúng các thuộc tính kinh doanh.

### 6.3. Quy tắc nhận diện và lưu vết

- Mỗi yêu cầu cần có mã lệnh ổn định; kênh phải giữ nguyên mã này khi retry cùng một yêu cầu.
- Khóa idempotency phải được xác định trong phạm vi phù hợp, chẳng hạn theo khách hàng/kênh/loại nghiệp vụ, và được lưu đủ lâu để bao phủ thời gian retry, xử lý chậm và tra soát.
- Ngân hàng cần lưu dấu vết nội dung chuẩn hóa hoặc dấu kiểm tra nội dung gắn với khóa để phát hiện trường hợp cùng khóa nhưng payload khác.
- Việc ghi nhận kết quả idempotency và tạo giao dịch/bút toán phải nhất quán. Không để một yêu cầu đã ghi nợ nhưng mất dấu khóa, khiến lần retry sau tạo thêm giao dịch.
- Với giao dịch đi qua hệ thống thanh toán bên ngoài, cần duy trì mã tham chiếu gửi đi và mã tham chiếu nhận về để phát hiện việc gửi lại ở các chặng khác nhau.

## 7. Xử lý kết quả chưa rõ và đối soát

Timeout chỉ cho biết bên gửi chưa nhận được phản hồi trong thời gian chờ. Nó không chứng minh ngân hàng chưa nhận lệnh, chưa thực hiện giao dịch hoặc chưa ghi sổ. Nếu ngân hàng đã ghi bút toán nhưng phản hồi bị mất, gửi một lệnh mới có thể làm khách hàng bị trừ tiền hai lần.

Khi kết quả chưa rõ, hồ sơ cần được giữ ở trạng thái như `UNKNOWN` hoặc `PENDING_RECONCILIATION`. Kênh và bộ phận vận hành phải tra cứu theo mã lệnh, mã giao dịch, khóa idempotency và mã tham chiếu thanh toán. Không tự tạo lệnh mới với mã khác chỉ để thử lại.

### 7.1. Đối chiếu các bằng chứng

| Nguồn dữ liệu | Cần xác minh điều gì? |
|---|---|
| Hồ sơ lệnh | Có nhận được đúng lệnh không; nội dung, người lập, xác thực và phê duyệt có hợp lệ không; có lệnh gửi lại hay lệnh mới |
| Hồ sơ giao dịch | Có mã giao dịch không; trạng thái hiện tại là gì; giao dịch đã đi đến bước nào; có tham chiếu hệ thống thanh toán không |
| Sổ phụ tài khoản khách hàng | Tài khoản nguồn đã bị ghi nợ chưa; số tiền và phí có đúng không; có giao dịch ghi có tương ứng không |
| Sổ cái và nhật ký bút toán | Nhóm bút toán có tồn tại, cân bằng và liên kết đúng mã giao dịch không; có bút toán đảo hoặc điều chỉnh không |
| Hệ thống thanh toán/đối tác | Lệnh đã được gửi, chấp nhận, từ chối, quyết toán hay trả lại; mã tham chiếu bên ngoài là gì |
| Tài khoản chờ xử lý/tài khoản trung gian | Có khoản tiền đang chờ ghép nối hoặc chưa xác định được bên nhận không; số dư tài khoản trung gian có khớp dữ liệu đối tác không |

### 7.2. Cách xử lý theo kết quả tra soát

1. **Đã có bút toán và giao dịch hoàn tất:** giữ nguyên kết quả đã ghi nhận; trả trạng thái và mã giao dịch cũ cho kênh gửi lại. Không ghi nợ thêm.
2. **Chưa có bút toán và chưa gửi sang hệ thống ngoài:** xác nhận lệnh chưa thực hiện; có thể tiếp tục xử lý chính lệnh đó hoặc cho phép khách hàng lập lệnh mới theo quy tắc sản phẩm.
3. **Đã gửi sang hệ thống ngoài nhưng chưa có phản hồi cuối:** giữ trạng thái chờ; truy vấn hoặc đối chiếu theo mã tham chiếu. Không gửi lệnh thay thế với mã mới khi chưa xác định trạng thái lệnh cũ.
4. **Đối tác xác nhận đã thanh toán nhưng sổ nội bộ chưa ghi nhận đầy đủ:** xử lý phần hạch toán còn thiếu theo quy trình kiểm soát, dùng tài khoản trung gian nếu quy định cho phép và bảo đảm liên kết tới giao dịch gốc.
5. **Đối tác từ chối hoặc trả lại sau khi ngân hàng đã ghi nợ:** xử lý hoàn trả/đảo theo quy tắc sản phẩm. Bút toán hoàn trả phải tham chiếu giao dịch gốc; không xóa dấu vết ghi sổ ban đầu.
6. **Dữ liệu không khớp hoặc không đủ bằng chứng:** chuyển tra soát có kiểm soát, lưu nguyên trạng các tham chiếu và không tự kết luận thành công/thất bại chỉ dựa trên timeout.

### 7.3. Đối soát cuối ngày

Đối soát cuối ngày cần so khớp tối thiểu giữa hồ sơ giao dịch, sổ phụ khách hàng, sổ cái và dữ liệu từ hệ thống thanh toán/đối tác. Các tiêu chí ghép nối thường gồm mã tham chiếu, số tiền, đồng tiền, tài khoản liên quan, ngày giao dịch, ngày giá trị và trạng thái. Ngân hàng phải nhận diện được các trường hợp:

- Có lệnh nhưng không có giao dịch hoặc bút toán tương ứng.
- Có giao dịch nhưng thiếu hoặc thừa dòng bút toán.
- Có bút toán ghi nợ nhưng không tìm được kết quả xử lý ở chặng thanh toán.
- Đối tác báo đã thanh toán nhưng sổ nội bộ chưa ghi nhận.
- Một giao dịch bị ghi nhận hai lần hoặc một mã tham chiếu xuất hiện nhiều lần.
- Số tiền, đồng tiền, tài khoản, phí hoặc ngày giá trị khác nhau giữa các nguồn.
- Giao dịch bị trả lại, đảo hoặc điều chỉnh sau thời điểm chốt dữ liệu.

Khoản chưa khớp phải được đưa vào danh sách ngoại lệ hoặc tài khoản chờ xử lý theo quy định, có người/đơn vị chịu trách nhiệm, thời hạn xử lý và bằng chứng đóng ngoại lệ. Không xóa giao dịch gốc để làm cho số liệu cuối ngày khớp giả tạo. Khi có bút toán đảo hoặc điều chỉnh, cần lưu quan hệ giữa bản ghi gốc và bản ghi phát sinh sau đó.

## 8. Yêu cầu khi tải giao dịch cao

Khi số lượng lệnh tăng mạnh, ngân hàng phải đồng thời đáp ứng độ trễ xử lý, tính đúng của số dư và khả năng xác định kết quả của giao dịch. Chỉ tăng tốc phản hồi mà không bảo đảm tính nhất quán có thể tạo ra ghi nợ trùng, chi vượt số dư hoặc trạng thái hiển thị sai.

### 8.1. Độ trễ phải đo theo từng mốc nghiệp vụ

Không dùng một chỉ số thời gian duy nhất cho toàn bộ vòng đời. Cần phân biệt:

- Thời gian tiếp nhận và xác nhận đã nhận lệnh.
- Thời gian kiểm tra điều kiện, xác thực và phê duyệt.
- Thời gian ghi sổ và cập nhật số dư khả dụng.
- Thời gian hoàn tất thanh toán/nhận xác nhận từ đối tác.
- Thời gian đối soát và xử lý ngoại lệ.

Mục tiêu p95/p99 và thời hạn tối đa phải được xác định theo cam kết dịch vụ của từng kênh và loại giao dịch. Phản hồi “đã tiếp nhận” phải được phân biệt với phản hồi “đã ghi sổ” hoặc “đã hoàn tất”. Nếu xử lý tiếp tục bất đồng bộ, kênh cần nhận được mã tra cứu ổn định và trạng thái có thể truy vấn.

### 8.2. Tính đúng của số dư khi nhiều lệnh chạy đồng thời

- Kiểm tra số dư khả dụng và chiếm dụng số tiền phải có hiệu lực nhất quán; hai lệnh đồng thời không được cùng sử dụng một phần số dư như thể khoản tiền đó vẫn còn nguyên.
- Việc ghi nhận giao dịch và các dòng bút toán liên quan phải nguyên tử theo ranh giới nghiệp vụ: không để chỉ ghi nợ tài khoản nguồn mà thiếu phía đối ứng nếu nghiệp vụ yêu cầu ghi sổ đồng thời.
- Tổng tiền giữ chỗ và tổng tiền đã ghi nợ phải được tính đúng, tránh giữ chỗ trùng cho cùng lệnh hoặc giải phóng nhầm khoản giữ chỗ của lệnh khác.
- Hạn mức ngày/kênh/người dùng phải được cập nhật đồng bộ với việc chấp nhận lệnh; không để nhiều yêu cầu cùng vượt hạn mức do đọc một giá trị cũ.
- Nếu sản phẩm cho phép thấu chi hoặc vượt hạn mức trong trường hợp đặc biệt, phải áp dụng đúng quyền, ngưỡng và phê duyệt; không coi việc số dư âm là kết quả chấp nhận được mặc định.

### 8.3. Retry, hàng đợi và kết quả chưa rõ

Khi hàng đợi hoặc hệ thống thanh toán chậm, kênh có thể retry vì không nhận được phản hồi. Mỗi lần retry cùng một yêu cầu phải dùng lại định danh lệnh/khóa idempotency. Hệ thống xử lý cần trả lại trạng thái hiện có của lệnh, kể cả khi lệnh vẫn đang chờ, thay vì tạo giao dịch mới.

Nếu timeout xảy ra sau thời điểm ghi sổ, kết quả phải được tra cứu từ hồ sơ giao dịch và bút toán đã lưu. Nếu timeout xảy ra trước khi xác định được kết quả ghi sổ, trạng thái phải thể hiện chưa rõ và được đưa vào luồng đối soát. Không tự động giải phóng giữ chỗ hoặc tạo lệnh thay thế khi chưa xác minh giao dịch có được hệ thống ngoài chấp nhận hay không.

Hệ thống cần duy trì khả năng truy vết từ mã lệnh đến mã giao dịch, mã bút toán và mã tham chiếu đối tác. Khi xử lý lại một thông điệp trong hàng đợi, phải nhận diện được thông điệp đã xử lý để tránh phát sinh thêm tác động tài chính.

## 9. Điều chỉnh và đảo giao dịch

Sau khi bút toán đã ghi sổ, ngân hàng không nên sửa hoặc xóa lịch sử như thể giao dịch chưa từng xảy ra. Nếu phát hiện sai sót, phải dùng nghiệp vụ đảo, hoàn trả hoặc điều chỉnh được phép, có lý do, người thực hiện, người phê duyệt và tham chiếu đến giao dịch/bút toán gốc.

- **Hủy lệnh trước khi ghi sổ:** cập nhật trạng thái lệnh và giải phóng khoản giữ chỗ/hạn mức đã chiếm dụng; không tạo bút toán đảo nếu chưa có bút toán gốc.
- **Đảo bút toán sau khi ghi sổ:** tạo bút toán đối ứng theo quy tắc kế toán, liên kết với bút toán gốc và lưu thời điểm đảo.
- **Hoàn trả từ ngân hàng thụ hưởng/đối tác:** ghi nhận một sự kiện hoàn trả riêng, có mã tham chiếu và lý do; không coi đó là xóa giao dịch chuyển tiền ban đầu.
- **Điều chỉnh một phần:** xác định rõ phần số tiền, phí, tiền tệ và tài khoản bị điều chỉnh; bảo đảm tổng phát sinh sau điều chỉnh có thể truy vết và đối chiếu.

Lịch sử phải cho phép người tra soát dựng lại chuỗi sự kiện: lệnh được tạo, được xác thực/phê duyệt, giao dịch được thực hiện, bút toán được ghi sổ, kết quả thanh toán được xác nhận và các lần đảo/hoàn trả/điều chỉnh phát sinh sau đó.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây giúp xác nhận ngân hàng phân biệt đúng lệnh, giao dịch và bút toán trong những tình huống phổ biến.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Tạo lệnh chuyển tiền hợp lệ nhưng đang chờ phê duyệt | Lệnh có trạng thái chờ; chưa ghi nhận giao dịch hoàn tất; số dư sổ cái không giảm. Nếu có giữ chỗ thì số dư khả dụng giảm đúng số tiền và phí dự kiến |
| AC-02 | Từ chối lệnh trước khi ghi sổ | Lệnh lưu trạng thái từ chối và lý do; không có bút toán ghi nợ tiền chuyển; khoản giữ chỗ/hạn mức liên quan được giải phóng theo quy tắc |
| AC-03 | Thực hiện chuyển tiền nội bộ có phí | Có mã giao dịch và nhóm bút toán liên kết; tài khoản nguồn giảm đúng tiền chuyển cộng phí; tài khoản đích tăng đúng tiền chuyển; tổng Nợ bằng tổng Có |
| AC-04 | Gửi lại cùng một lệnh sau khi ngân hàng đã ghi sổ nhưng phản hồi bị mất | Hệ thống trả lại cùng mã giao dịch và trạng thái hiện tại; chỉ có một lần ghi nợ và một bộ tác động tài chính cho lệnh đó |
| AC-05 | Gửi lại cùng khóa idempotency nhưng thay đổi số tiền hoặc người thụ hưởng | Hệ thống phát hiện xung đột nội dung và từ chối xử lý như lệnh cũ; không âm thầm sửa lệnh đã lưu |
| AC-06 | Tạo hai lệnh riêng biệt, có mã lệnh/khóa khác nhau, cùng tài khoản nguồn, người thụ hưởng và số tiền | Mỗi lệnh được kiểm tra độc lập; nếu cả hai đủ số dư, hạn mức và phê duyệt thì có hai giao dịch và hai lần ghi nợ tương ứng |
| AC-07 | Hai lệnh đồng thời cùng sử dụng số dư khả dụng gần hết | Không thể để cả hai cùng được chấp nhận dựa trên cùng số dư cũ nếu tổng nghĩa vụ vượt số dư/hạn mức được phép |
| AC-08 | Lệnh liên ngân hàng đã gửi nhưng chưa nhận xác nhận quyết toán | Trạng thái thể hiện đang chờ/chưa rõ theo quy tắc; không hiển thị hoàn tất chỉ dựa trên việc đã gửi; có mã tham chiếu để tra cứu và đối soát |
| AC-09 | Timeout xảy ra sau khi bút toán đã được ghi sổ | Tra cứu bằng mã lệnh/khóa idempotency trả về giao dịch đã ghi sổ; retry không tạo bút toán mới |
| AC-10 | Đối tác báo trả lại một giao dịch đã ghi nợ | Có hồ sơ hoàn trả/đảo liên kết giao dịch gốc; số dư được điều chỉnh theo đúng số tiền và phí; lịch sử gốc vẫn được lưu |
| AC-11 | Chạy đối soát cuối ngày với giao dịch thiếu bút toán hoặc lệch số tiền | Giao dịch được đưa vào ngoại lệ có nguyên nhân/tham chiếu; không tự đánh dấu khớp hoặc xóa dữ liệu gốc |
| AC-12 | Tra cứu một giao dịch từ mã lệnh | Có thể lần theo mã lệnh đến giao dịch, các dòng bút toán, trạng thái thanh toán và mọi bản ghi đảo/hoàn trả liên quan |

### Checklist dữ liệu cần có để tra soát

- Mã lệnh ổn định và khóa idempotency; nội dung lệnh đã chuẩn hóa.
- Mã giao dịch nghiệp vụ và trạng thái theo từng mốc xử lý.
- Tài khoản nguồn, tài khoản đích, số tiền, đồng tiền, phí và ngày giá trị.
- Kết quả xác thực, phê duyệt, người thực hiện và thời điểm tương ứng.
- Số dư sổ cái, số dư khả dụng và khoản giữ chỗ trước/sau các mốc quan trọng.
- Mã bút toán, các dòng Nợ/Có và tài khoản đối ứng.
- Mã tham chiếu của hệ thống thanh toán/đối tác và kết quả quyết toán/hoàn trả.
- Quan hệ giữa giao dịch gốc với bút toán đảo, hoàn trả hoặc điều chỉnh.

Khi các dữ liệu này liên kết đầy đủ, ngân hàng có thể xác định một lệnh mới chỉ đang chờ, một giao dịch đã thực sự được thực hiện hay một khoản tiền đã được ghi sổ; đồng thời phân biệt chính xác việc retry cùng lệnh với hai lệnh riêng biệt cùng làm giảm số dư của một tài khoản.
