# Giữ tiền cho lệnh thanh toán chưa có kết quả cuối cùng

Khi ngân hàng nhận một lệnh thanh toán, kết quả có thể chưa rõ ngay lập tức. Lệnh đã được tiếp nhận hoặc gửi sang hệ thống thanh toán nhưng ngân hàng chưa biết chắc giao dịch đã được chấp nhận, quyết toán, ghi có cho người thụ hưởng, bị từ chối hay sẽ được hoàn trả. Trong thời gian đó, ngân hàng có thể cần giữ một khoản tiền trên tài khoản nguồn để bảo đảm khách hàng không sử dụng cùng số tiền cho một giao dịch khác.

Giữ tiền cho lệnh thanh toán chưa có kết quả cuối cùng là biện pháp kiểm soát số dư gắn với một lệnh cụ thể. Ngân hàng phải liên kết khoản giữ với mã lệnh, mã giao dịch, mã tham chiếu của hệ thống thanh toán, số tiền, đồng tiền, phí, tài khoản nguồn và trạng thái xử lý. Khoản giữ chỉ được chuyển thành ghi Nợ hoặc được giải tỏa khi có bằng chứng nghiệp vụ phù hợp.

Điểm quan trọng là **timeout hoặc mất phản hồi không chứng minh lệnh thất bại**. Lệnh có thể đã được thanh toán dù kênh gửi không nhận được kết quả. Nếu ngân hàng giải phóng tiền rồi khách hàng gửi lại bằng mã lệnh mới, một khoản thanh toán có thể bị thực hiện hai lần. Ngược lại, giữ tiền vô thời hạn khi lệnh đã bị từ chối hoặc hủy cũng làm giảm sai số dư khả dụng của khách hàng.

## 1. Mục đích và phạm vi giữ tiền

Khoản giữ phục vụ việc kiểm soát tiền trong khoảng thời gian ngân hàng chưa xác định được kết quả cuối của lệnh thanh toán. Mục tiêu là bảo đảm khả năng thanh toán cho lệnh đã được chấp nhận xử lý, đồng thời ngăn sử dụng trùng nguồn tiền và duy trì khả năng tra soát.

| Tình huống | Vì sao cần giữ tiền? | Điều kiện kết thúc giữ |
|---|---|---|
| Chuyển tiền liên ngân hàng đã gửi nhưng chưa có xác nhận cuối | Lệnh có thể đã đến hệ thống thanh toán hoặc ngân hàng thụ hưởng; chưa thể kết luận thất bại | Xác nhận đã thanh toán/đã ghi nhận, từ chối cuối cùng, hủy hợp lệ hoặc kết quả tra soát đủ căn cứ |
| Thanh toán hóa đơn qua đơn vị trung gian | Đơn vị thu hộ có thể đã nhận yêu cầu nhưng phản hồi về ngân hàng bị chậm | Xác nhận thu tiền, từ chối hoặc hoàn trả theo mã tham chiếu |
| Lệnh thanh toán theo lô | Một phần lô có thể đã xử lý, phần khác đang chờ | Đối soát từng giao dịch thành phần và trạng thái tổng của lô |
| Chuyển tiền quốc tế | Ngân hàng trung gian, hệ thống thanh toán hoặc ngân hàng thụ hưởng có thể đang xử lý | Xác nhận chặng thanh toán, kết quả cuối, từ chối hoặc trả lại; xử lý chênh lệch phí/tỷ giá theo quy tắc |
| Thanh toán thẻ hoặc giao dịch có ủy quyền | Đơn vị chấp nhận thẻ có thể gửi quyết toán sau khi ủy quyền | Bản ghi quyết toán, thông điệp hủy/giải phóng hoặc hết thời hạn theo quy tắc thẻ áp dụng |
| Thanh toán định kỳ hoặc trích nợ tự động | Lệnh có thể đã được gửi đến bên nhận nhưng chưa có phản hồi | Xác nhận thu thành công, thất bại cuối cùng hoặc hủy theo quy tắc ủy quyền |

Không phải mọi lệnh được tiếp nhận đều cần giữ tiền. Ngân hàng phải xác định điểm mà lệnh được chấp nhận xử lý và khoản tiền cần được chiếm dụng theo sản phẩm. Một yêu cầu mới chỉ được tạo nhưng chưa qua kiểm tra điều kiện, xác thực hoặc phê duyệt không tự động được giữ tiền, trừ khi điều khoản sản phẩm quy định rõ một khoản giữ tạm thời.

## 2. Phân biệt lệnh thanh toán, khoản giữ, giao dịch và bút toán

| Đối tượng | Ý nghĩa | Dữ liệu/bằng chứng cần tra cứu |
|---|---|---|
| Lệnh thanh toán | Yêu cầu của khách hàng hoặc hệ thống yêu cầu chuyển/thu một khoản tiền | Mã lệnh, người lập, tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền, phí, nội dung và phê duyệt |
| Khoản giữ | Phần tiền bị chiếm dụng để bảo đảm lệnh trong lúc chờ kết quả | Mã khoản giữ, mã lệnh, số tiền còn giữ, ngày tạo, lý do, trạng thái và điều kiện giải tỏa |
| Giao dịch thanh toán | Sự kiện nghiệp vụ ghi nhận lệnh đã đi đến một bước xử lý cụ thể | Mã giao dịch, trạng thái từng chặng, mã tham chiếu thanh toán, thời điểm và bên xử lý |
| Bút toán | Ghi nhận tác động tài chính vào sổ phụ/sổ cái | Tài khoản Nợ/Có, số tiền, đồng tiền, ngày hạch toán, ngày giá trị và tham chiếu giao dịch |

Một lệnh có thể tạo khoản giữ nhưng chưa tạo bút toán ghi Nợ tiền gửi. Khi kết quả cuối được xác nhận, khoản giữ có thể chuyển thành ghi Nợ. Một số sản phẩm hoặc phương thức thanh toán ghi Nợ tài khoản khách hàng ngay khi gửi lệnh; khi đó tiền được phản ánh ở tài khoản thanh toán/chờ xử lý hoặc tài khoản trung gian theo sơ đồ kế toán. Không được vừa giữ nguyên khoản giữ như một khoản trừ khả dụng, vừa trừ thêm toàn bộ số tiền đã ghi Nợ khi tính số dư khả dụng.

Việc giữ tiền không đồng nghĩa ngân hàng đã chuyển tiền cho người thụ hưởng. Việc ghi Nợ tài khoản khách hàng cũng không nhất thiết đồng nghĩa người thụ hưởng đã nhận tiền nếu thanh toán còn qua hệ thống trung gian hoặc đang chờ quyết toán.

## 3. Các trạng thái của lệnh thanh toán và khoản giữ

Ngân hàng cần định nghĩa rõ ý nghĩa từng trạng thái. Tên mã có thể khác nhau giữa sản phẩm, nhưng trạng thái phải cho biết lệnh đang ở bước nào và tiền có còn bị chiếm dụng hay không.

| Trạng thái lệnh | Ý nghĩa nghiệp vụ | Xử lý khoản giữ |
|---|---|---|
| `CREATED` | Lệnh vừa được tạo, chưa được kiểm tra đầy đủ | Chưa giữ tiền, trừ khi sản phẩm quy định giữ tạm thời |
| `VALIDATED` | Đã kiểm tra thông tin, tài khoản và điều kiện ban đầu | Có thể chuẩn bị giữ tiền; chưa mặc nhiên là đã gửi thanh toán |
| `PENDING_AUTH` / `PENDING_APPROVAL` | Chờ khách hàng xác thực hoặc người có thẩm quyền duyệt | Chỉ giữ theo quy tắc được công bố; chưa coi là đã thực hiện |
| `ACCEPTED` | Ngân hàng chấp nhận xử lý lệnh | Tạo khoản giữ nếu mô hình thanh toán yêu cầu chiếm dụng tiền |
| `QUEUED` / `SENT` | Lệnh đang trong hàng đợi hoặc đã gửi sang hệ thống thanh toán | Giữ khoản tiền theo số tiền và phí dự kiến cho đến khi có kết quả đủ căn cứ |
| `ACKNOWLEDGED` | Hệ thống/đối tác xác nhận đã nhận lệnh | Chưa nhất thiết là đã quyết toán; tiếp tục giữ nếu chưa có kết quả cuối |
| `PROCESSING` | Đang xử lý hoặc chờ kết quả ở một chặng | Duy trì giữ theo số tiền còn có khả năng phải thanh toán |
| `POSTED` | Bút toán đã ghi sổ theo mô hình sản phẩm | Chuyển khoản giữ tương ứng thành ghi Nợ/tất toán khoản giữ để không trừ hai lần |
| `SETTLED` / `COMPLETED` | Đạt điểm hoàn tất được định nghĩa cho phương thức thanh toán | Ghi nhận kết quả cuối; tất toán khoản giữ và xử lý phần chênh lệch |
| `REJECTED` | Có xác nhận từ chối cuối cùng | Giải tỏa khoản giữ sau khi xác minh đúng lệnh và không còn chặng thanh toán đang mở |
| `CANCELLED` | Lệnh đã được hủy hợp lệ | Giải tỏa theo xác nhận hủy; không chỉ dựa trên yêu cầu hủy đã gửi |
| `RETURNED` | Tiền đã được trả lại sau một giao dịch trước đó | Ghi nhận giao dịch hoàn trả riêng; xử lý khoản giữ và bút toán theo số tiền thực nhận |
| `UNKNOWN` / `PENDING_RECONCILIATION` | Chưa xác định được kết quả cuối | Tiếp tục kiểm soát tiền theo chính sách; tra cứu và đối soát, không tự giải tỏa hoặc gửi lệnh mới |

`ACKNOWLEDGED`, `POSTED` và `SETTLED` không nhất thiết là cùng một mốc. Hệ thống thanh toán có thể xác nhận nhận lệnh trước khi quyết toán; ngân hàng nguồn có thể ghi Nợ trước khi ngân hàng thụ hưởng ghi Có. Quy tắc sản phẩm phải chỉ rõ trạng thái nào được dùng để thông báo “đã chuyển thành công” và trạng thái nào chỉ có nghĩa là “đã tiếp nhận/đang xử lý”.

## 4. Cách xác định số tiền cần giữ

Số tiền giữ phải tương ứng với nghĩa vụ thanh toán còn có thể phát sinh. Ngân hàng cần xác định số tiền gốc, phí dự kiến, thuế nếu có, đồng tiền, tỷ giá và khoản dự phòng được phép theo sản phẩm. Không giữ tùy ý một số tiền lớn hơn nghĩa vụ chỉ để phòng ngừa chung.

| Thành phần | Cách xác định |
|---|---|
| Tiền thanh toán | Số tiền khách hàng yêu cầu chuyển hoặc số tiền đã được xác nhận theo lệnh |
| Phí ngân hàng | Theo biểu phí và phương thức thu phí tại thời điểm chấp nhận lệnh |
| Phí bên thứ ba/ngân hàng trung gian | Theo quy tắc sản phẩm và lựa chọn chịu phí; nếu chưa biết chính xác phải công bố cách xử lý phần chênh lệch |
| Thuế/khoản phải thu | Theo căn cứ áp dụng, không tự thêm khoản chưa được xác định |
| Chênh lệch tỷ giá | Với lệnh ngoại tệ, theo cơ chế khóa tỷ giá hoặc xác định tỷ giá tại thời điểm quy định |
| Số tiền giữ | Tổng phần tiền cần chiếm dụng theo quy tắc, sau khi loại trừ khoản đã ghi Nợ hoặc đã được giữ ở nơi khác |

Ví dụ, khách hàng yêu cầu chuyển 5.000.000 đồng và phí ngân hàng là 10.000 đồng, thu cùng tài khoản nguồn. Nếu ngân hàng giữ cả tiền chuyển và phí, khoản giữ là 5.010.000 đồng. Nếu phí được thu riêng hoặc chưa đến thời điểm thu, số tiền giữ có thể chỉ là 5.000.000 đồng; hồ sơ phải thể hiện rõ cách tính.

### 4.1. Giao dịch ngoại tệ

Với lệnh ngoại tệ, cần phân biệt đồng tiền tài khoản, đồng tiền thanh toán và đồng tiền phí. Nếu tỷ giá được khóa tại lúc chấp nhận lệnh, số tiền giữ bằng VND phải dựa trên tỷ giá đã xác nhận và quy tắc làm tròn. Nếu tỷ giá chỉ được xác định tại thời điểm xử lý, ngân hàng phải công bố cơ chế giữ dự kiến, cách xử lý thiếu/thừa và quyền khách hàng khi số tiền cuối thay đổi.

Không được giữ theo một tỷ giá tạm tính nhưng ghi Nợ theo tỷ giá khác mà không có căn cứ/điều khoản. Chênh lệch sau quyết toán phải có dòng hạch toán và tham chiếu riêng, không được âm thầm sửa khoản giữ ban đầu.

### 4.2. Lệnh thanh toán một phần hoặc nhiều đợt

Nếu một lệnh được phép thanh toán từng phần, số tiền còn giữ phải giảm theo từng phần đã được xác nhận. Ví dụ lệnh 10.000.000 đồng được quyết toán 4.000.000 đồng ở đợt đầu, phần còn có thể phải thanh toán là 6.000.000 đồng. Hồ sơ phải thể hiện số đã thanh toán, số còn giữ, số đã giải phóng và số chưa rõ. Không đánh dấu toàn bộ lệnh hoàn tất nếu còn phần chưa được xử lý.

## 5. Tác động lên số dư khả dụng và số dư sổ cái

Khi ngân hàng giữ tiền cho lệnh thanh toán, số dư khả dụng giảm theo số tiền chiếm dụng. Số dư sổ cái thường không đổi nếu khoản giữ chưa được hạch toán thành ghi Nợ. Khi giao dịch được ghi sổ, số dư sổ cái giảm theo bút toán và khoản giữ tương ứng phải được tất toán hoặc điều chỉnh.

Ví dụ, tài khoản có số dư sổ cái 20.000.000 đồng. Ngân hàng chấp nhận lệnh chuyển 6.000.000 đồng, phí 10.000 đồng và giữ tổng 6.010.000 đồng:

| Thành phần | Trước khi giữ | Sau khi giữ |
|---|---:|---:|
| Số dư sổ cái | 20.000.000 | 20.000.000 |
| Khoản giữ cho lệnh | 0 | 6.010.000 |
| Số dư khả dụng (giả định không có hạn chế khác) | 20.000.000 | 13.990.000 |

Nếu giao dịch thành công và ngân hàng ghi Nợ 6.010.000 đồng, số dư sổ cái giảm còn 13.990.000 đồng. Khoản giữ được tất toán. Số dư khả dụng vẫn là 13.990.000 đồng nếu không có hạn chế khác. Không trừ thêm 6.010.000 đồng từ số dư khả dụng sau khi đã ghi Nợ.

### 5.1. Lệnh bị từ chối hoặc hủy

Nếu lệnh bị từ chối cuối cùng trước khi ghi Nợ, khoản giữ được giải phóng và số dư khả dụng tăng lại đúng số tiền đã giữ. Số dư sổ cái không đổi. Nếu phí xử lý vẫn được phép thu theo điều khoản, khoản phí đó phải có giao dịch thu riêng; không được giữ lại toàn bộ tiền chuyển khi chỉ có phí còn phải thu.

Yêu cầu hủy mới được gửi chưa đủ để giải phóng. Ngân hàng phải xác định lệnh đã bị hủy tại điểm xử lý có thẩm quyền hay chưa. Nếu lệnh đã quyết toán, yêu cầu hủy có thể không còn hiệu lực và phải chuyển sang quy trình hoàn trả/tra soát.

### 5.2. Lệnh đã ghi Nợ nhưng chưa có kết quả cuối

Một số mô hình thanh toán ghi Nợ tài khoản khách hàng ngay khi lệnh được gửi. Khi đó, tiền có thể được chuyển sang tài khoản thanh toán, tài khoản clearing hoặc tài khoản trung gian trong sổ kế toán. Khách hàng không còn thấy số tiền đó trong số dư tiền gửi, nhưng ngân hàng vẫn phải theo dõi nghĩa vụ cho đến khi biết kết quả cuối.

Nếu tiền đã ghi Nợ, không tiếp tục giữ cùng số tiền thêm một lần trong công thức số dư khả dụng. Hồ sơ cần thể hiện trạng thái “đã ghi Nợ, chờ kết quả thanh toán” và số tiền nằm ở tài khoản đối ứng/chờ xử lý. Nếu giao dịch bị từ chối hoặc trả lại, ngân hàng ghi nhận hoàn trả/đảo theo quy tắc và liên kết với giao dịch gốc.

## 6. Hồ sơ khoản giữ cho lệnh thanh toán

Mỗi khoản giữ cần được liên kết với một lệnh cụ thể và có thể tra cứu độc lập.

| Trường dữ liệu | Nội dung cần lưu |
|---|---|
| Mã khoản giữ | Định danh duy nhất cho khoản chiếm dụng tiền |
| Mã lệnh thanh toán | Mã yêu cầu ban đầu được khách hàng/kênh tạo |
| Khóa idempotency | Định danh nhận diện lần gửi lại cùng yêu cầu |
| Mã giao dịch nội bộ | Mã giao dịch đã được tạo trong ngân hàng nếu có |
| Mã tham chiếu thanh toán | Mã gửi sang hệ thống trung gian/đối tác và mã nhận về |
| Tài khoản nguồn | Tài khoản bị chiếm dụng tiền |
| Người thụ hưởng | Tên, tài khoản, ngân hàng và thông tin cần thiết theo phương thức |
| Số tiền và đồng tiền | Tiền gốc, phí, tỷ giá, số tiền ban đầu và số còn giữ |
| Trạng thái lệnh | Trạng thái từng chặng và kết quả cuối nếu có |
| Trạng thái khoản giữ | Đang giữ, chờ giải tỏa, giải tỏa một phần, đã giải tỏa hoặc chuyển thành ghi Nợ |
| Thời điểm | Tiếp nhận, chấp nhận, gửi, xác nhận, ghi sổ, quyết toán và cập nhật khả dụng |
| Căn cứ | Điều khoản sản phẩm, yêu cầu khách hàng và quy tắc thanh toán áp dụng |
| Phê duyệt | Người lập, người xác thực, người duyệt và hạn mức áp dụng |
| Lịch sử thay đổi | Số tiền trước/sau, trạng thái, người thao tác, lý do và bằng chứng |

Không chỉ lưu trạng thái cuối. Lịch sử cần cho phép dựng lại vì sao tiền bị giữ, lệnh đã đi đến chặng nào, phản hồi nào được nhận, khi nào tiền được ghi Nợ hoặc giải phóng và ai phê duyệt thao tác.

## 7. Quy trình xử lý lệnh chưa có kết quả cuối

```mermaid
flowchart TD
    A[Khách hàng tạo lệnh thanh toán] --> B[Kiểm tra tài khoản, số dư, hạn mức và phê duyệt]
    B --> C{Đủ điều kiện?}
    C -- Không --> D[Từ chối lệnh]
    C -- Có --> E[Chấp nhận lệnh và giữ tiền theo quy tắc]
    E --> F[Gửi sang hệ thống thanh toán]
    F --> G{Nhận kết quả?}
    G -- Đã thanh toán --> H[Đối chiếu kết quả và ghi Nợ/tất toán khoản giữ]
    G -- Từ chối cuối --> I[Xác minh từ chối và giải tỏa khoản giữ]
    G -- Chưa rõ/timeout --> J[Giữ trạng thái UNKNOWN và tra cứu tham chiếu]
    J --> K[Đối soát với sổ phụ, đối tác và tài khoản trung gian]
    K --> G
    H --> L[Cập nhật số dư và trạng thái cuối]
    I --> L
    L --> M[Thông báo kết quả và đóng hồ sơ]
```

### 7.1. Kiểm tra trước khi giữ

Trước khi chấp nhận lệnh, ngân hàng kiểm tra trạng thái tài khoản, quyền ghi Nợ, xác thực khách hàng, quyền lập/phê duyệt, số dư khả dụng, hạn mức giao dịch và quy tắc sản phẩm. Nếu cần giữ tiền, phải kiểm tra số tiền khả dụng sau khi tính các khoản giữ khác. Với tài khoản doanh nghiệp, người lập và người duyệt phải đáp ứng cấu hình chữ ký/hạn mức; việc có đủ tiền không thay thế quyền phê duyệt.

Nếu lệnh bị từ chối trước khi được gửi đi, không tạo khoản giữ lâu dài. Nếu có khoản giữ tạm thời trong quá trình kiểm tra, phải giải phóng ngay khi lệnh bị từ chối và lưu dấu vết.

### 7.2. Gửi lệnh và nhận xác nhận

Khi lệnh được gửi sang hệ thống thanh toán, ngân hàng lưu mã tham chiếu gửi đi, thời điểm và trạng thái gửi. Xác nhận nhận lệnh chỉ chứng minh bên nhận đã tiếp nhận thông điệp, không nhất thiết chứng minh tiền đã quyết toán.

Ngân hàng phải phân biệt phản hồi kỹ thuật, phản hồi nghiệp vụ và kết quả thanh toán. Phản hồi kỹ thuật có thể chỉ báo thông điệp đã đến; phản hồi nghiệp vụ có thể cho biết lệnh hợp lệ/được chấp nhận; kết quả cuối mới xác định khoản tiền được thanh toán, từ chối hoặc trả lại theo quy tắc của phương thức.

### 7.3. Timeout hoặc mất phản hồi

Khi hết thời gian chờ, lệnh chuyển sang `UNKNOWN` hoặc trạng thái tương đương. Khoản giữ tiếp tục được quản lý theo chính sách vì lệnh có thể đã được thực hiện. Ngân hàng tra cứu theo mã lệnh, mã giao dịch và mã tham chiếu của hệ thống thanh toán; không tự động gửi lệnh mới với mã khác.

Nếu hệ thống thanh toán hỗ trợ truy vấn trạng thái, ngân hàng dùng mã tham chiếu gốc để truy vấn. Nếu không có kết quả tự động, chuyển tra soát cho đơn vị vận hành/đối tác theo thời hạn. Khi nhận được bằng chứng cuối, cập nhật trạng thái và xử lý khoản giữ đúng số tiền.

### 7.4. Kết quả một phần hoặc số tiền khác

Nếu đối tác xác nhận chỉ thanh toán một phần, khoản giữ phải được phân bổ theo số đã thanh toán và số còn chờ. Nếu số tiền quyết toán khác số tiền giữ, cần xác định nguyên nhân: phí, tỷ giá, điều chỉnh hợp lệ, giao dịch một phần hoặc sai lệch. Không giải phóng hoặc ghi Nợ phần chênh lệch khi chưa có căn cứ.

## 8. Phân biệt retry cùng lệnh và hai lệnh thanh toán riêng biệt

Đây là quy tắc trọng yếu để tránh thanh toán trùng. Một lệnh bị gửi lại vì timeout có cùng danh tính nghiệp vụ với lệnh ban đầu. Hai lệnh do khách hàng chủ động tạo riêng có thể giống hoàn toàn về tài khoản nguồn, người thụ hưởng, số tiền và nội dung nhưng vẫn là hai yêu cầu hợp lệ.

| Tiêu chí | Retry cùng lệnh | Hai lệnh riêng biệt |
|---|---|---|
| Mã lệnh/khóa idempotency | Giữ nguyên mã lệnh/khóa của yêu cầu ban đầu | Mỗi lệnh có mã riêng |
| Ý định khách hàng | Một lần yêu cầu, kênh gửi lại do chưa nhận phản hồi | Khách hàng xác nhận hai lần yêu cầu độc lập |
| Nội dung | Phải khớp với nội dung đã lưu cho khóa đó | Có thể giống hệt nhau nhưng có định danh và bằng chứng riêng |
| Xử lý | Trả trạng thái/mã giao dịch hiện có; không tạo thêm khoản giữ hoặc ghi Nợ | Kiểm tra số dư, hạn mức và phê duyệt riêng cho từng lệnh |
| Tác động số dư | Một lần chiếm dụng và tối đa một lần ghi Nợ cho cùng lệnh | Có thể có hai khoản giữ và hai lần ghi Nợ nếu cả hai lệnh được thực hiện |

### 8.1. Ví dụ retry cùng lệnh

Khách hàng gửi lệnh `PAY-1001` chuyển 3.000.000 đồng. Ngân hàng đã gửi lệnh sang hệ thống thanh toán và giữ 3.000.000 đồng nhưng ứng dụng bị timeout. Ứng dụng gửi lại cùng `PAY-1001` và cùng khóa idempotency. Ngân hàng phải tra cứu trạng thái của lệnh cũ, trả về cùng mã giao dịch và tiếp tục giữ một khoản 3.000.000 đồng. Không tạo khoản giữ thứ hai.

Nếu sau đó hệ thống thanh toán xác nhận đã quyết toán, ngân hàng ghi Nợ/tất toán khoản giữ theo mô hình hạch toán. Nếu xác nhận từ chối cuối, ngân hàng giải tỏa khoản giữ. Nếu vẫn chưa rõ, tiếp tục tra soát.

Nếu cùng khóa idempotency được gửi lại với số tiền 4.000.000 đồng hoặc người thụ hưởng khác, ngân hàng phải phát hiện xung đột nội dung và từ chối xử lý như lệnh cũ. Khách hàng cần tạo lệnh mới nếu thực sự muốn thay đổi yêu cầu.

### 8.2. Ví dụ hai lệnh riêng biệt cùng trừ tiền một tài khoản

Tài khoản có số dư khả dụng 10.000.000 đồng. Khách hàng chủ động tạo hai lệnh riêng `PAY-2001` và `PAY-2002`, mỗi lệnh chuyển 3.000.000 đồng cho cùng một người thụ hưởng. Hai lệnh có mã khác nhau, được xác thực và đáp ứng hạn mức/phê duyệt. Nếu cả hai được xử lý, ngân hàng phải giữ hoặc ghi Nợ tổng cộng 6.000.000 đồng. Không được gộp hai lệnh thành một chỉ vì nội dung giống nhau.

Nếu hai lệnh được gửi đồng thời và tổng nghĩa vụ vượt số dư khả dụng, ngân hàng phải bảo đảm việc kiểm tra và chiếm dụng tiền tính đến lệnh còn lại. Không thể để cả hai cùng đọc số dư cũ 5.000.000 đồng rồi cùng được chấp nhận với số tiền 3.000.000 đồng, trừ khi có hạn mức/thấu chi hợp lệ cho phép.

### 8.3. Định danh và thời gian lưu khóa

Khóa idempotency phải ổn định trong toàn bộ vòng đời xử lý, kể cả khi lệnh được chuyển qua nhiều hệ thống. Phạm vi khóa cần xác định theo khách hàng/kênh/loại nghiệp vụ hoặc quy tắc tương đương. Thời gian lưu phải đủ để bao phủ thời gian retry, xử lý chậm, tra soát và đối soát sau giao dịch.

Ngân hàng cần lưu dấu kiểm tra nội dung lệnh gắn với khóa để phát hiện cùng khóa nhưng số tiền, người thụ hưởng hoặc đồng tiền khác. Không dùng tổ hợp tài khoản, số tiền và thời điểm gần nhau thay cho định danh yêu cầu; cách đó có thể gộp nhầm hai lệnh hợp lệ.

## 9. Hủy lệnh, từ chối, hoàn trả và giải phóng tiền

Các kết quả này có bản chất khác nhau và phải được ghi nhận riêng.

| Kết quả | Ý nghĩa | Cách xử lý tiền |
|---|---|---|
| Từ chối trước khi gửi | Ngân hàng không chấp nhận lệnh do điều kiện không đạt | Giải phóng khoản giữ tạm thời; không ghi Nợ tiền chuyển |
| Từ chối cuối từ hệ thống thanh toán | Lệnh không được xử lý tiếp theo quy tắc thanh toán | Giải phóng khoản giữ sau khi xác minh kết quả và các chặng liên quan |
| Hủy trước khi hệ thống ngoài chấp nhận | Lệnh được hủy hợp lệ trước điểm không thể hủy | Giải phóng khoản giữ theo xác nhận hủy |
| Yêu cầu hủy đang chờ | Đã gửi yêu cầu hủy nhưng chưa biết kết quả | Tiếp tục giữ tiền cho đến khi có xác nhận; không coi yêu cầu hủy là hủy thành công |
| Đã thanh toán rồi yêu cầu hoàn trả | Giao dịch gốc đã hoàn tất; phát sinh yêu cầu trả tiền | Thực hiện quy trình hoàn trả riêng; không giải tỏa khoản giữ như thể lệnh chưa thanh toán |
| Tiền được đối tác trả lại | Đã có dòng tiền hoàn trả về ngân hàng | Ghi nhận khoản hoàn trả và bút toán Có theo số tiền thực nhận, liên kết giao dịch gốc |

Nếu lệnh đã được ghi Nợ trước khi có kết quả cuối, giải phóng khoản giữ không phải là ghi Có tiền gửi. Ngân hàng cần ghi nhận khoản hoàn trả/đảo phù hợp khi có căn cứ và tiền thực tế hoặc nghĩa vụ hoàn trả đã được xác nhận. Nếu khoản giữ chưa từng tạo bút toán, giải tỏa chỉ cập nhật số dư khả dụng.

## 10. Phê duyệt, hạn mức và quyền giao dịch

Giữ tiền không thay thế phê duyệt. Một lệnh có thể đủ tiền nhưng chưa được người có thẩm quyền duyệt; hoặc đã được duyệt nhưng tài khoản không còn đủ số dư khả dụng khi đến thời điểm thực hiện.

Trước khi giữ và gửi lệnh, ngân hàng phải kiểm tra:

1. Tài khoản nguồn ở trạng thái cho phép loại thanh toán.
2. Người lập lệnh được xác thực và có quyền tạo lệnh.
3. Người phê duyệt có quyền, hạn mức và điều kiện đồng ký phù hợp.
4. Số dư khả dụng đủ cho tiền chuyển, phí và khoản cần giữ.
5. Hạn mức theo giao dịch, ngày, kênh, khách hàng hoặc người dùng còn đủ.
6. Không có phong tỏa hoặc hạn chế khác cấm giao dịch.

Nếu lệnh chờ phê duyệt, việc giữ tiền phải theo chính sách sản phẩm. Nếu người phê duyệt từ chối hoặc lệnh hết hạn, ngân hàng giải phóng khoản giữ tạm thời. Nếu nội dung lệnh thay đổi sau khi duyệt, phê duyệt cũ không tự động áp dụng cho số tiền/người thụ hưởng mới.

Khi có nhiều lệnh đồng thời, việc kiểm tra số dư và hạn mức phải tính đến khoản giữ đã tạo cho các lệnh đang chờ. Hai lệnh độc lập cùng sử dụng một tài khoản phải được đánh giá riêng nhưng trên số dư khả dụng đã cập nhật nhất quán.

## 11. Đối soát khi kết quả thanh toán chưa rõ

Đối soát là cách xác định lệnh đã đi đến đâu và tiền đang ở đâu. Timeout không phải bằng chứng từ chối; trạng thái “đã gửi” cũng không phải bằng chứng quyết toán. Cần đối chiếu nhiều nguồn dữ liệu.

| Nguồn | Nội dung cần xác minh |
|---|---|
| Hồ sơ lệnh | Mã lệnh, nội dung, người lập, xác thực, phê duyệt, khóa idempotency và các lần gửi lại |
| Hồ sơ khoản giữ | Số tiền ban đầu/còn lại, trạng thái, thời điểm tạo, điều chỉnh và yêu cầu giải tỏa |
| Hồ sơ giao dịch nội bộ | Mã giao dịch, trạng thái từng chặng, thời điểm gửi/nhận phản hồi |
| Sổ phụ tài khoản khách hàng | Đã ghi Nợ chưa, số tiền thực tế, phí, ngày hạch toán và ngày giá trị |
| Sổ cái/tài khoản trung gian | Tiền đã chuyển sang tài khoản thanh toán, clearing, phải thu hay tài khoản chờ nào |
| Hệ thống thanh toán/đối tác | Đã nhận, chấp nhận, từ chối, quyết toán hay trả lại; mã tham chiếu cuối |
| Dữ liệu ngân hàng thụ hưởng | Kết quả ghi Có người thụ hưởng nếu có thể truy vấn/đối soát |

### 11.1. Quy trình tra soát

1. Giữ nguyên mã lệnh, khóa idempotency và mã tham chiếu gốc; không tạo lệnh thay thế.
2. Kiểm tra lệnh đã được ghi Nợ hay chỉ đang giữ tiền; xác định số dư khả dụng thực tế.
3. Tra cứu trạng thái tại hệ thống thanh toán/đối tác bằng mã tham chiếu gốc.
4. Đối chiếu sổ phụ và tài khoản trung gian để xác định tiền đã rời tài khoản khách hàng/chuyển sang chặng nào.
5. Nếu kết quả chưa có, chuyển tra soát cho đơn vị vận hành/đối tác và giữ trạng thái `UNKNOWN`.
6. Khi có kết quả cuối, cập nhật trạng thái, ghi Nợ/hoàn trả hoặc giải tỏa khoản giữ theo đúng số tiền.
7. Đối soát lại số dư khả dụng, số dư sổ cái, khoản giữ và các bút toán liên quan trước khi thông báo hoàn tất.

### 11.2. Các trường hợp lệch cần nhận diện

- Lệnh đã gửi nhưng không tìm thấy mã tham chiếu tại đối tác.
- Đối tác xác nhận thanh toán nhưng ngân hàng chưa ghi Nợ hoặc chưa tất toán khoản giữ.
- Ngân hàng đã ghi Nợ nhưng đối tác từ chối hoặc không có kết quả tương ứng.
- Giao dịch đã quyết toán nhưng khoản giữ vẫn còn, làm giảm khả dụng hai lần.
- Khoản giữ đã được giải phóng nhưng lệnh thực tế đã thanh toán.
- Số tiền quyết toán khác số tiền giữ do phí, tỷ giá hoặc thanh toán một phần.
- Một lệnh có nhiều bản ghi gửi lại nhưng chỉ được xử lý một lần.
- Hai lệnh độc lập bị nhận diện nhầm thành một và một giao dịch hợp lệ bị bỏ sót.
- Tiền hoàn trả đã về nhưng chưa được ghi Có hoặc chưa ghép với giao dịch gốc.

Mỗi ngoại lệ cần có mã, số tiền, đồng tiền, trạng thái ở từng nguồn, thời điểm, người/đơn vị phụ trách, thời hạn xử lý và bằng chứng đóng. Không dùng bút toán tổng hợp để làm khớp số dư nếu chưa xác định được giao dịch nguồn.

## 12. Yêu cầu khi tải cao

Khi lượng lệnh thanh toán tăng mạnh, ngân hàng phải vừa đáp ứng độ trễ, vừa giữ chính xác số dư và khả năng truy vết kết quả. Không được rút ngắn thời gian chờ bằng cách tự động kết luận thất bại hoặc giải phóng khoản giữ khi chưa có bằng chứng cuối.

### 12.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian tiếp nhận, xác thực và phê duyệt lệnh.
- Thời gian kiểm tra số dư/hạn mức và tạo khoản giữ.
- Thời gian gửi lệnh và nhận xác nhận tiếp nhận.
- Thời gian nhận kết quả cuối từ hệ thống thanh toán.
- Thời gian ghi sổ/tất toán khoản giữ hoặc giải phóng tiền.
- Thời gian cập nhật số dư khả dụng trên các kênh.
- Thời gian tra soát và xử lý giao dịch `UNKNOWN`.

Mục tiêu p95/p99 và thời hạn tối đa phải được xác định theo kênh, loại thanh toán và phụ thuộc đối tác. Phản hồi “đã tiếp nhận” phải khác “đã thanh toán”. Nếu xử lý bất đồng bộ, khách hàng cần mã tra cứu ổn định, trạng thái và thời điểm cập nhật tiếp theo.

### 12.2. Tính đúng của số dư và khoản giữ

- Việc kiểm tra số dư khả dụng và tạo khoản giữ phải tính đến các lệnh đang xử lý trên cùng tài khoản.
- Mỗi lệnh chỉ có một khoản giữ hiệu lực cho cùng nghĩa vụ, trừ trường hợp sản phẩm quy định rõ giữ theo từng phần.
- Khi ghi Nợ, khoản giữ tương ứng phải được tất toán/điều chỉnh để không trừ hai lần.
- Khi giải phóng, số dư khả dụng chỉ tăng đúng số tiền được xác nhận giải phóng.
- Không cho hai lệnh độc lập cùng chiếm dụng một phần số dư cũ nếu tổng nghĩa vụ vượt số dư/hạn mức.
- Lệnh đã ghi Nợ nhưng chờ kết quả phải được phản ánh trong tài khoản trung gian/trạng thái chờ; không vừa giữ thêm tiền như chưa ghi Nợ.
- Giao dịch hoàn trả phải làm tăng số dư theo tiền thực nhận hoặc căn cứ ghi nhận được phép, không chỉ theo yêu cầu hoàn tiền.

### 12.3. Đối soát liên tục và cuối ngày

Không chờ đến cuối ngày mới phát hiện toàn bộ giao dịch chưa rõ. Với lệnh giá trị lớn hoặc quá thời hạn xử lý, cần có đối soát trong ngày theo quy tắc vận hành. Cuối ngày phải so khớp hồ sơ lệnh, khoản giữ, sổ phụ, sổ cái/tài khoản trung gian và dữ liệu đối tác.

Các chỉ tiêu cần kiểm tra gồm tổng số tiền giữ còn hiệu lực, tổng số tiền đã ghi Nợ nhưng chờ kết quả, số lệnh `UNKNOWN`, số lệnh đã thanh toán nhưng chưa tất toán khoản giữ, số khoản giữ đã giải phóng nhưng giao dịch chưa có kết quả cuối, giao dịch trùng tham chiếu và chênh lệch phí/tỷ giá. Ngoại lệ phải có đơn vị xử lý, tuổi ngoại lệ và trạng thái giải quyết.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Tạo lệnh thanh toán hợp lệ, được chấp nhận và cần giữ 5.000.000 đồng | Có mã lệnh/giao dịch/khoản giữ; số dư khả dụng giảm đúng 5.000.000 đồng; số dư sổ cái không đổi nếu chưa ghi Nợ |
| AC-02 | Lệnh chờ phê duyệt | Chỉ giữ tiền theo quy tắc sản phẩm; chưa coi là đã gửi/thanh toán; từ chối hoặc hết hạn phải giải phóng giữ tạm thời |
| AC-03 | Lệnh được gửi và hệ thống thanh toán xác nhận đã nhận nhưng chưa quyết toán | Trạng thái thể hiện đang xử lý; khoản giữ tiếp tục có hiệu lực; không thông báo đã hoàn tất |
| AC-04 | Lệnh timeout sau khi đối tác đã nhận và xử lý | Trạng thái `UNKNOWN`; tra cứu bằng mã tham chiếu; không giải phóng tiền hoặc tạo lệnh mới trước khi có kết quả |
| AC-05 | Retry cùng mã lệnh/khóa idempotency sau timeout | Trả trạng thái và mã giao dịch hiện có; không tạo khoản giữ hoặc giao dịch ghi Nợ thứ hai |
| AC-06 | Cùng khóa idempotency nhưng thay số tiền/người thụ hưởng | Phát hiện xung đột nội dung và từ chối xử lý như lệnh cũ; không thay đổi lệnh đã lưu |
| AC-07 | Khách hàng chủ động tạo hai lệnh riêng cùng số tiền/người thụ hưởng | Hai mã lệnh được xử lý độc lập; nếu đủ điều kiện thì có hai khoản giữ/giao dịch và hai lần ghi Nợ tương ứng |
| AC-08 | Hai lệnh đồng thời có tổng tiền vượt số dư khả dụng | Không chấp nhận cả hai dựa trên cùng số dư cũ nếu không có hạn mức/thấu chi hợp lệ |
| AC-09 | Đối tác từ chối cuối cùng trước khi ghi Nợ | Giải phóng khoản giữ đúng một lần; số dư sổ cái không đổi |
| AC-10 | Khách hàng yêu cầu hủy nhưng chưa có xác nhận hủy | Giữ nguyên trạng thái chờ; không giải phóng tiền chỉ dựa trên yêu cầu hủy đã gửi |
| AC-11 | Đối tác xác nhận thanh toán 4.800.000 đồng từ khoản giữ 5.000.000 đồng | Ghi Nợ đúng 4.800.000 đồng, giải phóng 200.000 đồng; khoản giữ được tất toán |
| AC-12 | Lệnh đã ghi Nợ và đang chờ kết quả cuối | Không tiếp tục trừ khoản giữ lần hai vào số dư khả dụng; thể hiện tiền ở trạng thái/tài khoản chờ phù hợp |
| AC-13 | Giao dịch được xác nhận hoàn tất | Cập nhật trạng thái cuối, bút toán và số dư; khoản giữ tương ứng không còn hiệu lực |
| AC-14 | Lệnh bị từ chối sau khi đã ghi Nợ theo mô hình sản phẩm | Xử lý hoàn trả/đảo có tham chiếu gốc; chỉ ghi Có khi có căn cứ và số tiền được xác nhận |
| AC-15 | Giao dịch thanh toán một phần | Cập nhật số đã thanh toán, số còn giữ và số đã giải phóng; không đánh dấu toàn bộ lệnh hoàn tất khi còn phần chưa xử lý |
| AC-16 | Lệnh ngoại tệ có tỷ giá khóa và phí | Số tiền giữ tính đúng theo tỷ giá/phí đã chấp thuận; chênh lệch quyết toán có căn cứ và bút toán riêng |
| AC-17 | Phí phát sinh khác với dự kiến | Xử lý theo điều khoản và giới hạn được công bố; không âm thầm giữ hoặc ghi Nợ vượt số tiền được phép |
| AC-18 | Gửi lại cùng yêu cầu giải phóng khoản giữ sau khi lần đầu thành công | Trả kết quả cũ; số dư khả dụng không tăng lần hai |
| AC-19 | Có hai khoản giữ độc lập cùng số tiền trên một tài khoản | Theo dõi và giải tỏa từng khoản theo mã riêng; không gộp nhầm hoặc bỏ sót |
| AC-20 | Đối tác xác nhận thanh toán nhưng sổ nội bộ chưa tất toán khoản giữ | Tạo ngoại lệ đối soát; xử lý bút toán/tất toán có kiểm soát; không giữ giảm khả dụng hai lần |
| AC-21 | Đối tác chưa phản hồi đến thời hạn xử lý | Chuyển tra soát theo SLA; duy trì trạng thái và căn cứ giữ phù hợp; có người chịu trách nhiệm |
| AC-22 | Chạy đối soát cuối ngày với lệnh `UNKNOWN` | Có danh sách mã lệnh, mã tham chiếu, số tiền, tuổi ngoại lệ và đơn vị xử lý; không tự kết luận thành công/thất bại |
| AC-23 | Tải cao với nhiều lệnh độc lập và retry đồng thời | Mỗi lệnh hợp lệ chỉ được giữ/ghi Nợ một lần; số dư khả dụng không âm trái phép và trạng thái không bị cập nhật sai |
| AC-24 | Giao dịch hoàn trả về sau khi tài khoản đã bị hạn chế | Xử lý khoản hoàn trả theo quy tắc tài khoản và căn cứ hạn chế; không bỏ mất hoặc ghi Có nhầm tài khoản |

### Checklist dữ liệu cần có để tra soát

- Mã lệnh thanh toán, khóa idempotency và nội dung lệnh đã xác nhận.
- Mã khoản giữ, mã giao dịch nội bộ và mã tham chiếu hệ thống thanh toán.
- Tài khoản nguồn, người thụ hưởng, ngân hàng nhận và phương thức thanh toán.
- Số tiền gốc, đồng tiền, phí, tỷ giá, số tiền giữ và số tiền còn giữ.
- Kết quả xác thực, phê duyệt, hạn mức và thời điểm chấp nhận lệnh.
- Thời điểm gửi, xác nhận tiếp nhận, kết quả cuối, ghi sổ và cập nhật khả dụng.
- Số dư sổ cái, số dư khả dụng, khoản giữ khác và khoản đã ghi Nợ/chờ xử lý.
- Bút toán Nợ/Có, tài khoản trung gian và giao dịch hoàn trả/đảo nếu có.
- Lịch sử retry, hủy, giải tỏa, điều chỉnh một phần và kết quả đối soát.
- Đơn vị phụ trách, tuổi ngoại lệ, thời hạn xử lý và bằng chứng đóng.

Khi các dữ liệu này được liên kết đầy đủ, ngân hàng có thể xác định lệnh đang ở chặng nào, tiền còn bị giữ hay đã ghi Nợ, kết quả thanh toán đã đủ căn cứ chưa và số tiền nào được phép sử dụng. Khoản giữ chỉ kết thúc theo kết quả nghiệp vụ được xác nhận; retry cùng lệnh không tạo thêm tác động tài chính, còn hai lệnh độc lập vẫn được xử lý riêng theo số dư, hạn mức và quyền phê duyệt.
