# Tình huống đóng tài khoản có khoản giữ tiền chưa được giải tỏa

Khi khách hàng yêu cầu đóng tài khoản, ngân hàng phải xác định toàn bộ số dư, giao dịch đang xử lý, khoản giữ tiền và nghĩa vụ còn liên quan trước khi hoàn tất việc đóng. Một tài khoản có thể không còn giao dịch thường ngày nhưng vẫn có tiền bị giữ do giao dịch thẻ chưa quyết toán, lệnh chuyển tiền đang chờ kết quả, khoản tiền gửi chưa qua clearing, tranh chấp, tài sản bảo đảm hoặc quyết định phong tỏa. Những khoản này không được coi là tiền tự do để chi trả cho khách hàng.

Đóng tài khoản có khoản giữ tiền là tình huống cần phân biệt **yêu cầu đóng**, **trạng thái tài khoản**, **số dư sổ cái**, **số dư khả dụng**, **khoản bị giữ**, **nghĩa vụ chưa hoàn tất** và **số tiền cuối cùng được chi trả**. Việc nhận yêu cầu đóng không đồng nghĩa ngân hàng được giải tỏa mọi khoản giữ. Ngược lại, có khoản giữ chưa giải tỏa cũng không có nghĩa ngân hàng được tự ý giữ toàn bộ số dư không liên quan.

Mỗi khoản giữ phải có lý do, số tiền, nguồn phát sinh, chủ thể có quyền yêu cầu, ngày bắt đầu, điều kiện giải tỏa và trạng thái xử lý. Ngân hàng chỉ được giải tỏa khi điều kiện của chính khoản giữ đó đã được đáp ứng và có bằng chứng phù hợp. Nếu khoản giữ bắt nguồn từ quyết định của cơ quan có thẩm quyền, hợp đồng bảo đảm hoặc tranh chấp, yêu cầu đóng tài khoản của khách hàng không thay thế căn cứ giải tỏa.

## 1. Phân biệt đóng tài khoản và giải tỏa khoản giữ

Đóng tài khoản là kết thúc quan hệ tài khoản theo điều kiện sản phẩm, hợp đồng và quy định áp dụng. Giải tỏa khoản giữ là thay đổi trạng thái kiểm soát đối với một phần tiền. Hai việc có thể diễn ra cùng lúc hoặc ở các thời điểm khác nhau.

| Đối tượng | Câu hỏi nghiệp vụ | Bằng chứng cần có |
|---|---|---|
| Yêu cầu đóng tài khoản | Ai yêu cầu đóng, có quyền không, muốn đóng từ thời điểm nào? | Mã yêu cầu, xác thực khách hàng, người đại diện/ủy quyền, lý do và ngày tiếp nhận |
| Trạng thái tài khoản | Tài khoản đang hoạt động, bị hạn chế, chờ đóng hay đã đóng? | Trạng thái và lịch sử chuyển trạng thái, người duyệt, thời điểm hiệu lực |
| Số dư sổ cái | Ngân hàng đang ghi nhận bao nhiêu tiền gửi thuộc tài khoản? | Sổ phụ, các bút toán đã ghi sổ, ngày hạch toán và ngày giá trị |
| Số dư khả dụng | Bao nhiêu tiền có thể được rút/chuyển sau khi trừ các khoản giữ và hạn chế? | Kết quả tính số dư khả dụng tại thời điểm xử lý |
| Khoản giữ tiền | Vì sao một phần tiền chưa được sử dụng? | Mã khoản giữ, loại giữ, số tiền, nguồn phát sinh, căn cứ và điều kiện giải tỏa |
| Nghĩa vụ chưa hoàn tất | Có giao dịch, phí, khoản vay, tranh chấp hoặc nghĩa vụ nào còn chờ xử lý? | Mã giao dịch/hợp đồng, trạng thái, số tiền dự kiến và đơn vị chịu trách nhiệm |
| Số tiền chi trả khi đóng | Sau khi xử lý nghĩa vụ và khoản giữ, khách hàng được nhận bao nhiêu? | Bảng tính tất toán, các khoản khấu trừ hợp lệ, khoản giữ còn lại và chứng từ chi trả |

Không được lấy số dư sổ cái làm số tiền phải trả khách hàng khi còn khoản giữ hoặc nghĩa vụ chưa hoàn tất. Cũng không được mặc nhiên coi toàn bộ số dư là bị giữ chỉ vì có một khoản giữ trên tài khoản.

## 2. Các loại khoản giữ thường gặp

Tên gọi và cách hạch toán có thể khác nhau giữa các ngân hàng. Khi xử lý đóng tài khoản, cần phân loại theo căn cứ và bản chất nghiệp vụ, không chỉ dựa trên một cờ `HOLD` chung.

| Loại khoản giữ | Nguyên nhân | Điều kiện giải tỏa thường gặp | Rủi ro nếu đóng tài khoản quá sớm |
|---|---|---|---|
| Giữ tiền do ủy quyền thẻ | Giao dịch mua hàng, đặt cọc khách sạn, thuê xe, giao dịch ngoại tuyến hoặc giao dịch thẻ chưa được quyết toán cuối | Nhận bản ghi hoàn tất/giải phóng từ đơn vị chấp nhận thẻ, hủy hợp lệ hoặc hết thời hạn giữ theo quy tắc mạng thẻ/ngân hàng | Giao dịch được quyết toán sau khi tài khoản đã đóng, gây thiếu nguồn thu hoặc khoản phải thu không được xử lý |
| Giữ tiền cho lệnh chuyển đi | Lệnh chuyển tiền đã được chấp nhận và chiếm dụng số dư nhưng chưa xác định kết quả cuối | Xác nhận lệnh hoàn tất, bị từ chối/hủy, hoặc được đối soát và xử lý theo kết quả bên thanh toán | Giải phóng tiền khi lệnh thực tế đã thanh toán có thể làm khách hàng sử dụng cùng tiền hai lần |
| Tiền đến đang chờ clearing/xác minh | Séc, chuyển tiền đến, khoản thu hộ hoặc tiền từ nguồn chưa xác nhận | Hoàn tất clearing, xác định đúng người thụ hưởng/nguồn tiền hoặc hoàn trả theo quy tắc | Ghi nhận nhầm tiền chưa chắc chắn thành số dư có thể chi trả |
| Phong tỏa theo pháp luật/quyết định có thẩm quyền | Lệnh phong tỏa, kê biên, yêu cầu thi hành án hoặc quyết định hợp lệ khác | Có văn bản hủy, sửa đổi hoặc xác nhận giải tỏa của chủ thể có thẩm quyền | Vi phạm phạm vi phong tỏa hoặc chi trả tài sản đang bị hạn chế |
| Giữ tiền bảo đảm/ký quỹ | Bảo đảm nghĩa vụ tín dụng, bảo lãnh, hợp đồng hoặc nghĩa vụ thanh toán | Nghĩa vụ được hoàn tất, hết hiệu lực hoặc có chấp thuận giải chấp đúng thẩm quyền | Giải phóng tài sản bảo đảm khi nghĩa vụ vẫn còn hiệu lực |
| Giữ tiền do tranh chấp/khiếu nại | Tra soát giao dịch, chargeback, nghi ngờ gian lận hoặc tranh chấp quyền sở hữu | Kết quả xử lý tranh chấp, quyết định của đơn vị có thẩm quyền hoặc hết thời hạn theo quy tắc áp dụng | Chi trả cho khách hàng khi khoản tiền còn là đối tượng tranh chấp |
| Giữ tiền do khoản phải thu/phí | Phí đã đến hạn, nghĩa vụ thu nợ hoặc khoản phải thu được phép khấu trừ | Thu nợ/thu phí thành công, điều chỉnh nghĩa vụ hoặc xác nhận không còn phải thu | Chi trả thiếu nghĩa vụ hợp lệ hoặc thu trùng khi đã ghi nhận trước đó |
| Giữ tiền do giao dịch chờ hoàn tất khác | Giao dịch định kỳ, thanh toán hóa đơn, giao dịch ngoại tệ hoặc xử lý theo sản phẩm | Xác nhận kết quả cuối của giao dịch hoặc hủy/đảo hợp lệ | Phát sinh ghi nợ sau đóng, lệch sổ hoặc giao dịch không có tài khoản đối ứng |

### 2.1. Không phải mọi khoản giữ đều có cùng cách xử lý

Một khoản ủy quyền thẻ có thể hết hiệu lực theo quy tắc của mạng thẻ và ngân hàng phát hành; ngân hàng không được tự đặt một ngày giải tỏa chung cho mọi giao dịch. Một khoản phong tỏa theo quyết định có thẩm quyền chỉ được giải tỏa theo căn cứ có hiệu lực. Một khoản bảo đảm cần xác nhận nghĩa vụ đã hoàn tất và người có quyền giải chấp. Một khoản giữ cho lệnh chuyển đi cần tra cứu chặng thanh toán trước khi hoàn lại tiền.

Vì vậy, trạng thái “đang giữ” cần đi kèm mã loại giữ và nguồn căn cứ. Nếu không xác định được loại giữ, ngân hàng phải đưa vào ngoại lệ để làm rõ, không giải tỏa chỉ vì khách hàng yêu cầu đóng tài khoản.

## 3. Số dư sổ cái, số dư khả dụng và khoản giữ

Số dư sổ cái phản ánh tiền đã được ghi nhận vào tài khoản. Số dư khả dụng phản ánh số tiền khách hàng được phép sử dụng tại thời điểm tra cứu sau khi xét khoản giữ, phong tỏa, giao dịch đang xử lý và các điều kiện khác.

Ví dụ, tài khoản có số dư sổ cái 12.000.000 đồng. Ngân hàng đang giữ 3.000.000 đồng cho giao dịch thẻ và 2.000.000 đồng cho lệnh chuyển đi đang chờ kết quả. Không có hạn chế khác:

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái | 12.000.000 đồng |
| Giữ cho giao dịch thẻ | 3.000.000 đồng |
| Giữ cho lệnh chuyển đi | 2.000.000 đồng |
| Số dư khả dụng trước các phí/điều chỉnh khác | 7.000.000 đồng |

Nếu khách hàng yêu cầu đóng và ngân hàng xác định có thể chi trả phần không bị giữ, số tiền tối đa có thể xem xét chi trả ban đầu là 7.000.000 đồng, sau khi trừ các nghĩa vụ đến hạn hợp lệ và xác nhận các điều kiện khác. 5.000.000 đồng còn giữ không được chi trả hoặc giải phóng chỉ dựa trên yêu cầu đóng. Số dư sổ cái không tự giảm khi tạo khoản giữ nếu khoản giữ chỉ là kiểm soát khả dụng; cần kiểm tra mô hình ghi sổ của sản phẩm.

### 3.1. Giữ tiền không đồng nghĩa đã ghi Nợ

Với khoản giữ chỗ/ủy quyền, ngân hàng thường ghi nhận một trạng thái chiếm dụng tiền trong hồ sơ giao dịch hoặc sổ phụ quản lý giữ tiền. Nếu chưa có bút toán ghi Nợ vào tài khoản tiền gửi, số dư sổ cái vẫn giữ nguyên, trong khi số dư khả dụng giảm.

Khi giao dịch được quyết toán, khoản giữ có thể được chuyển thành ghi Nợ thực tế. Nếu giao dịch bị hủy hoặc hết hiệu lực hợp lệ, khoản giữ được giải tỏa và số dư khả dụng tăng trở lại. Không vừa trừ tiền do khoản giữ, vừa ghi Nợ thêm một lần khi tính số dư khả dụng sau khi giao dịch đã được ghi sổ.

### 3.2. Khi tiền được chuyển sang tài khoản trung gian hoặc tài khoản bảo đảm

Một số nghiệp vụ không chỉ giữ khả dụng mà đã chuyển tiền khỏi tài khoản thanh toán sang tài khoản ký quỹ, tài khoản bảo đảm hoặc tài khoản trung gian theo hợp đồng và bút toán. Khi đó, số dư tài khoản thanh toán có thể đã giảm; khoản tiền vẫn thuộc quan hệ tài sản của khách hàng hoặc đang bị ràng buộc ở tài khoản khác tùy thỏa thuận.

Khi đóng tài khoản thanh toán, phải tra cứu cả quan hệ tài khoản liên quan và điều khoản bảo đảm. Không được nhầm khoản tiền đã chuyển sang tài khoản ký quỹ với khoản giữ chỗ chưa ghi sổ. Việc hoàn trả/giải chấp phải tạo giao dịch và bút toán theo đúng tài khoản đang giữ tiền.

## 4. Trình tự xử lý yêu cầu đóng tài khoản

Ngân hàng cần tiếp nhận yêu cầu, xác minh người yêu cầu, lập danh mục nghĩa vụ và khoản giữ, xác định phần tiền được chi trả, xử lý giao dịch đang chờ, rồi mới hoàn tất trạng thái đóng theo điều kiện sản phẩm.

```mermaid
flowchart TD
    A[Nhận yêu cầu đóng tài khoản] --> B[Xác minh chủ tài khoản và thẩm quyền]
    B --> C[Tra cứu số dư và giao dịch đang xử lý]
    C --> D[Liệt kê từng khoản giữ và căn cứ]
    D --> E{Có khoản giữ/nghĩa vụ chưa hoàn tất?}
    E -- Không --> F[Tính số dư tất toán và chi trả]
    E -- Có --> G[Phân loại và xác định điều kiện xử lý]
    G --> H{Có thể giải tỏa hợp lệ ngay?}
    H -- Có --> I[Giải tỏa/ghi nhận kết quả có bằng chứng]
    I --> J[Đối chiếu số dư và nghĩa vụ còn lại]
    H -- Không --> K[Chuyển trạng thái chờ đóng hoặc đóng hạn chế theo chính sách]
    K --> L[Theo dõi giao dịch và khoản giữ đến khi đủ điều kiện]
    L --> J
    J --> M{Còn nghĩa vụ hoặc khoản giữ?}
    M -- Có --> K
    M -- Không --> F
    F --> N[Chi trả số dư còn được phép]
    N --> O[Đóng tài khoản và lưu hồ sơ]
```

### 4.1. Xác minh yêu cầu và quyền đóng

Ngân hàng xác định người yêu cầu là chủ tài khoản hoặc người đại diện có thẩm quyền. Với tài khoản đồng chủ, tài khoản doanh nghiệp, tài khoản giám hộ hoặc tài khoản có điều kiện, phải áp dụng đúng quy tắc chữ ký/đồng thuận. Người được ủy quyền giao dịch không mặc nhiên có quyền đóng tài khoản nếu văn bản ủy quyền không bao gồm quyền đó.

Yêu cầu đóng cần có mã tra cứu, ngày tiếp nhận, kênh, lý do, tài khoản nhận số dư còn lại và phương thức chi trả được chấp thuận. Thay đổi tài khoản nhận tiền trong quá trình xử lý phải được xác thực lại theo quy tắc.

### 4.2. Lập danh mục khoản giữ và nghĩa vụ

Tra cứu mọi khoản giữ đang gắn với tài khoản, kể cả khoản phát sinh ở hệ thống thẻ, thanh toán, tín dụng, ký quỹ, tra soát hoặc pháp chế. Mỗi khoản cần ghi rõ:

- Mã khoản giữ và mã giao dịch/hợp đồng nguồn.
- Loại khoản giữ và căn cứ nghiệp vụ/pháp lý.
- Số tiền, đồng tiền và phần tiền còn bị giữ.
- Ngày bắt đầu, thời hạn hoặc mốc cần rà soát tiếp theo.
- Đơn vị/chủ thể có quyền xác nhận giải tỏa.
- Điều kiện giải tỏa, điều kiện chuyển thành bút toán hoặc hoàn trả.
- Trạng thái hiện tại và bằng chứng gần nhất.

Đồng thời tra cứu phí chưa thu, lệnh chuyển tiền đang xử lý, giao dịch thẻ chưa quyết toán, khoản vay hoặc nghĩa vụ bù trừ có liên quan, séc/chứng từ đang chờ thu và khoản tiền đến chưa xác định. Chỉ khấu trừ nghĩa vụ khi hợp đồng, quy định và thẩm quyền cho phép.

### 4.3. Xác định phần tiền có thể chi trả

Ngân hàng lập bảng tính tất toán tại một thời điểm xác định. Cần phân biệt số dư sổ cái, các khoản giữ, nghĩa vụ được phép khấu trừ, phí đóng (nếu có), khoản tiền đang chờ ghi Có và số tiền được phép chi trả.

Ví dụ:

| Khoản mục | Số tiền |
|---|---:|
| Số dư sổ cái | 20.000.000 đồng |
| Giữ cho giao dịch thẻ chưa quyết toán | 2.500.000 đồng |
| Giữ theo quyết định phong tỏa | 4.000.000 đồng |
| Phí đến hạn được phép thu | 50.000 đồng |
| Số tiền có thể chi trả tạm tính | 13.450.000 đồng |
| Số tiền còn bị giữ | 6.500.000 đồng |

Số tiền 13.450.000 đồng chỉ là kết quả tạm tính theo giả định các khoản giữ và phí trên đã được xác nhận, không có giao dịch khác đang chờ và chính sách cho phép chi trả phần không bị hạn chế. Khoản 4.000.000 đồng bị phong tỏa không được giải phóng bởi yêu cầu đóng. Khoản giữ thẻ cần được xử lý theo kết quả quyết toán/giải phóng. Nếu quy định hoặc sản phẩm yêu cầu duy trì tài khoản đến khi mọi khoản giữ được xử lý, ngân hàng có thể giữ trạng thái chờ đóng và chưa chi trả phần tiền theo cơ chế sản phẩm.

### 4.4. Chọn trạng thái trong thời gian chờ

Tùy chính sách và căn cứ pháp lý, ngân hàng có thể sử dụng các trạng thái như:

| Trạng thái | Ý nghĩa nghiệp vụ | Kiểm soát cần áp dụng |
|---|---|---|
| `CLOSURE_REQUESTED` | Đã nhận yêu cầu, đang xác minh | Chưa đóng; kiểm tra quyền yêu cầu và danh mục nghĩa vụ |
| `PENDING_HOLD_RESOLUTION` | Còn khoản giữ chưa đủ điều kiện giải tỏa | Theo dõi từng khoản; không chi trả phần đang giữ |
| `PENDING_SETTLEMENT` | Còn giao dịch thanh toán/clearing chưa có kết quả cuối | Tra cứu theo mã tham chiếu; không tạo lệnh thay thế hoặc giải phóng tiền khi chưa rõ |
| `CLOSURE_RESTRICTED` | Đã ngừng một số giao dịch mới nhưng còn xử lý nghiệp vụ tồn đọng | Chỉ cho phép giao dịch điều chỉnh, hoàn trả hoặc xử lý theo chính sách |
| `PENDING_PAYOUT` | Đã đủ điều kiện xử lý khoản giữ/nghĩa vụ, chờ chi trả số dư còn lại | Xác minh tài khoản nhận, số tiền và phê duyệt chi trả |
| `CLOSED` | Đã hoàn tất đóng theo điều kiện | Không tiếp nhận giao dịch thông thường; xử lý tiền đến muộn theo quy tắc tài khoản đóng |

Không dùng `CLOSED` khi vẫn còn khoản giữ hoặc nghĩa vụ cần tài khoản hoạt động để xử lý, trừ khi sản phẩm có cơ chế đóng quan hệ thanh toán nhưng vẫn quản lý khoản tồn đọng riêng và quy định rõ trách nhiệm xử lý. Tên trạng thái thực tế có thể khác nhưng phải phản ánh đúng quyền và nghĩa vụ còn lại.

## 5. Cách xử lý theo từng loại khoản giữ

### 5.1. Khoản giữ do giao dịch thẻ

Giao dịch thẻ có thể tạo khoản ủy quyền trước khi đơn vị chấp nhận thẻ gửi giao dịch quyết toán cuối. Số tiền giữ ban đầu có thể khác số tiền quyết toán, ví dụ giao dịch đặt cọc hoặc giao dịch có điều chỉnh. Khi nhận bản ghi hoàn tất, ngân hàng phải đối chiếu mã tham chiếu và số tiền thực tế, chuyển khoản giữ thành ghi Nợ theo quy tắc, giải phóng phần chênh lệch nếu có.

Nếu đơn vị chấp nhận thẻ hủy hoặc gửi thông điệp giải phóng, ngân hàng giải tỏa khoản giữ sau khi xác minh đúng giao dịch. Nếu khoản giữ hết thời hạn theo quy tắc mạng thẻ/ngân hàng, xử lý theo chính sách và khả năng nhận bản ghi đến muộn. Không được giả định rằng đóng tài khoản sẽ tự hủy giao dịch thẻ đã được ủy quyền.

Ví dụ, khoản ủy quyền thẻ giữ 3.000.000 đồng, bản ghi quyết toán cuối là 2.700.000 đồng. Khi giao dịch được xác nhận, số tiền ghi Nợ thực tế là 2.700.000 đồng và 300.000 đồng còn lại được giải phóng. Nếu tài khoản đang chờ đóng, ngân hàng phải bảo đảm việc chuyển từ giữ chỗ sang ghi Nợ và giải phóng phần dư được phản ánh chính xác trước khi tính lại số tiền chi trả.

### 5.2. Lệnh chuyển tiền đang chờ kết quả

Nếu lệnh chuyển đi đã chiếm dụng tiền nhưng chưa có phản hồi cuối từ hệ thống thanh toán, ngân hàng phải tra cứu theo mã lệnh và mã tham chiếu bên ngoài. Trường hợp timeout không chứng minh lệnh chưa được thanh toán. Nếu lệnh đã hoàn tất, khoản giữ chuyển thành ghi Nợ; nếu lệnh bị từ chối/hủy hợp lệ, khoản giữ được giải phóng; nếu chưa rõ, tiếp tục để trạng thái chờ và đối soát.

Không tạo một lệnh chuyển tiền mới để thay thế khi lệnh cũ chưa rõ kết quả. Khi khách hàng yêu cầu đóng tài khoản, việc đóng không làm mất nghĩa vụ xử lý lệnh đã gửi. Cần giữ đủ hồ sơ để hoàn tất, trả lại hoặc tra soát giao dịch theo quy tắc thanh toán.

### 5.3. Khoản tiền đến đang chờ clearing

Khoản tiền đến chưa qua clearing hoặc chưa xác định đúng người thụ hưởng có thể đang ở tài khoản trung gian. Ngân hàng không được cộng khoản này vào số dư khả dụng hoặc dùng để chi trả khi đóng tài khoản cho đến khi xác định đúng chủ thể và hoàn tất điều kiện nhận tiền.

Nếu khoản tiền đến được xác nhận sau khi tài khoản đã chuyển sang trạng thái chờ đóng, ngân hàng xử lý theo quy tắc: ghi Có và đưa vào số tiền tất toán nếu tài khoản còn tiếp nhận giao dịch; hoặc chuyển vào quy trình xử lý tiền đến tài khoản đóng/hoàn trả theo quy định. Không tự mở lại tài khoản mà không có căn cứ.

### 5.4. Phong tỏa theo pháp luật hoặc quyết định có thẩm quyền

Khoản phong tỏa cần có căn cứ, phạm vi, số tiền, ngày hiệu lực và cơ quan/người có thẩm quyền. Yêu cầu đóng tài khoản của khách hàng không làm mất hiệu lực phong tỏa. Ngân hàng không được giải tỏa khoản tiền chỉ vì khách hàng muốn chuyển số dư sang ngân hàng khác.

Nếu quyết định chỉ phong tỏa một phần tiền hoặc một giao dịch cụ thể, phần còn lại được xử lý theo đúng phạm vi quyết định và các nghĩa vụ khác. Nếu quyết định yêu cầu phong tỏa toàn bộ tài khoản hoặc cấm giao dịch, phải tuân thủ đầy đủ. Khi có văn bản giải tỏa/sửa đổi, ngân hàng xác minh tính hợp lệ, cập nhật trạng thái và lưu bằng chứng trước khi thực hiện.

### 5.5. Tiền bảo đảm, ký quỹ hoặc tài sản bảo đảm

Khoản tiền bảo đảm có thể liên quan đến khoản vay, bảo lãnh, thư tín dụng, hợp đồng hoặc nghĩa vụ thanh toán. Ngân hàng phải tra cứu hợp đồng gốc, số nghĩa vụ còn lại, điều kiện giải chấp và người có thẩm quyền xác nhận. Việc khách hàng trả hết một khoản vay không tự động giải phóng mọi khoản ký quỹ nếu còn nghĩa vụ bảo lãnh hoặc nghĩa vụ khác được bảo đảm bằng cùng khoản tiền.

Nếu khoản tiền đã được chuyển sang tài khoản ký quỹ riêng, việc đóng tài khoản thanh toán không làm khoản ký quỹ tự động chuyển về. Cần xử lý theo hợp đồng và bút toán chuyển/hoàn trả riêng. Nếu khoản giữ chỉ làm giảm số dư khả dụng, phải xác định đúng số tiền còn giữ và không ghi Nợ giả tạo.

### 5.6. Tranh chấp, chargeback và khiếu nại

Khi có tranh chấp, ngân hàng cần xác định số tiền đang tranh chấp, bên có quyền yêu cầu giữ, thời hạn phản hồi và trạng thái hồ sơ. Không được dùng một khoản tranh chấp nhỏ làm lý do giữ toàn bộ số dư nếu căn cứ chỉ cho phép giữ một phần. Khi có quyết định xử lý, cập nhật khoản giữ theo số tiền và kết quả được xác nhận; nếu hoàn tiền hoặc thu hồi, tạo giao dịch/bút toán riêng.

## 6. Tác động lên bút toán và số dư khi giải tỏa

Giải tỏa khoản giữ thuần túy thường làm tăng số dư khả dụng nhưng không tạo bút toán ghi Có mới nếu số dư sổ cái chưa từng bị ghi Nợ. Nếu khoản tiền đã được chuyển sang tài khoản khác hoặc đã hạch toán vào tài khoản trung gian, giải phóng/hoàn trả có thể cần bút toán thực tế. Phải xác định mô hình ghi nhận của từng khoản.

| Sự kiện | Tác động lên số dư sổ cái | Tác động lên số dư khả dụng | Bằng chứng |
|---|---|---|---|
| Tạo khoản giữ chỗ 2.000.000 đồng chưa ghi Nợ | Không đổi | Giảm 2.000.000 đồng | Mã giữ, mã giao dịch nguồn, thời điểm và lý do |
| Giải tỏa khoản giữ chỗ | Không đổi | Tăng lại số tiền được giải tỏa | Thông điệp hủy/giải phóng hoặc bằng chứng hết hiệu lực theo quy tắc |
| Khoản giữ chuyển thành giao dịch ghi Nợ 1.800.000 đồng | Giảm 1.800.000 đồng khi ghi sổ | Giảm theo bút toán; giải phóng phần giữ dư | Bản ghi quyết toán và bút toán liên kết với khoản giữ |
| Ghi Nợ phí đóng tài khoản 20.000 đồng | Giảm 20.000 đồng | Giảm 20.000 đồng | Biểu phí, chấp thuận/căn cứ thu và mã giao dịch phí |
| Chuyển tiền số dư còn lại sang tài khoản khác | Giảm số tiền chuyển khỏi tài khoản đóng | Giảm tương ứng | Lệnh chi trả, mã giao dịch, bút toán Nợ/Có |
| Giải chấp khoản tiền đã chuyển vào tài khoản ký quỹ | Tùy bút toán chuyển trả | Tiền khả dụng tăng tại tài khoản nhận | Xác nhận giải chấp và giao dịch hoàn trả |

### 6.1. Ví dụ chuyển khoản giữ thành ghi Nợ và giải phóng phần dư

Tài khoản có số dư sổ cái 8.000.000 đồng, trong đó giữ 3.000.000 đồng cho giao dịch thẻ. Đơn vị chấp nhận thẻ quyết toán 2.700.000 đồng. Khi ngân hàng ghi nhận giao dịch:

1. Ghi Nợ tài khoản tiền gửi khách hàng 2.700.000 đồng và ghi Có tài khoản thanh toán/đối ứng theo sơ đồ kế toán.
2. Tất toán khoản giữ 3.000.000 đồng.
3. Giải phóng phần giữ dư 300.000 đồng.
4. Số dư sổ cái còn 5.300.000 đồng; nếu không có khoản giữ khác, số dư khả dụng sau xử lý là 5.300.000 đồng.

Không ghi Nợ thêm 3.000.000 đồng sau khi đã ghi Nợ 2.700.000 đồng. Cũng không vừa giải phóng 3.000.000 đồng vào khả dụng vừa giữ lại khoản giữ cũ.

### 6.2. Ví dụ khoản phong tỏa vẫn còn khi đóng

Tài khoản có số dư sổ cái 15.000.000 đồng, trong đó 5.000.000 đồng bị phong tỏa theo quyết định có hiệu lực và 10.000.000 đồng không bị hạn chế. Nếu căn cứ cho phép xử lý phần không bị phong tỏa và không có nghĩa vụ khác, ngân hàng có thể xem xét chi trả 10.000.000 đồng. Khoản 5.000.000 đồng vẫn phải được quản lý theo quyết định, kể cả khi quan hệ tài khoản thanh toán kết thúc theo cơ chế pháp lý/sản phẩm cho phép.

Nếu quy định yêu cầu duy trì tài khoản cho đến khi phong tỏa được gỡ, tài khoản phải ở trạng thái chờ đóng và phần tiền chưa được chi trả. Trong cả hai trường hợp, ngân hàng phải giữ được đường dẫn từ tài khoản gốc đến khoản tiền bị phong tỏa hoặc tài khoản quản lý thay thế, bảo đảm không mất dấu nghĩa vụ.

## 7. Chi trả số dư còn lại và đóng tài khoản

Sau khi xác định các khoản giữ và nghĩa vụ, ngân hàng tính số tiền còn được chi trả. Khách hàng có thể nhận tiền mặt, chuyển sang tài khoản khác hoặc dùng phương thức hợp lệ khác. Tài khoản nhận phải được xác minh đúng chủ thể và quyền nhận tiền; với tài khoản đồng chủ/doanh nghiệp, phải tuân thủ điều kiện chỉ thị và phê duyệt.

Trước khi chi trả, ngân hàng cần kiểm tra lại số dư và khoản giữ tại thời điểm thực hiện, vì giao dịch mới có thể phát sinh sau lần tính ban đầu. Nếu có phí đóng tài khoản, phải xác định căn cứ thu và thời điểm thu. Phí chưa được công bố hoặc không có căn cứ không được tự động khấu trừ.

Khi chi trả thành công, bút toán phải phản ánh giảm tiền gửi khách hàng và tài khoản đối ứng tương ứng. Sau đó ngân hàng xác nhận không còn giao dịch cần tài khoản để hoàn tất, không còn khoản giữ phải duy trì trên tài khoản và không còn nghĩa vụ chưa xử lý trong phạm vi quy định đóng. Tài khoản được chuyển sang `CLOSED` theo thời điểm hiệu lực.

### 7.1. Khoản giữ chưa thể giải tỏa khi khách hàng vẫn muốn đóng

Ngân hàng cần giải thích rõ khoản nào chưa thể giải tỏa, số tiền, lý do, căn cứ, đơn vị xử lý và mốc rà soát tiếp theo. Tùy sản phẩm và pháp luật, có thể:

- Giữ yêu cầu ở trạng thái chờ đóng đến khi khoản giữ được xử lý.
- Ngừng giao dịch mới nhưng duy trì tài khoản hạn chế để hoàn tất giao dịch cũ.
- Chi trả phần số dư không bị giữ nếu được phép, tiếp tục quản lý phần bị giữ theo cơ chế được phê duyệt.
- Chuyển khoản tiền bị ràng buộc sang tài khoản quản lý/ký quỹ khác chỉ khi hợp đồng, quyết định và quy định cho phép, có đầy đủ bút toán và tham chiếu.

Không tự chọn phương án chuyển tiền giữ sang tài khoản trung gian chỉ để đóng tài khoản nhanh hơn. Cách xử lý phải được quy định và phê duyệt; khách hàng cần được thông tin về phần tiền chưa thể nhận và cách tra cứu sau đó.

### 7.2. Giao dịch phát sinh sau khi yêu cầu đóng

Trong thời gian chờ, có thể xuất hiện giao dịch thẻ quyết toán muộn, khoản chuyển đến, phí đến hạn hoặc khoản hoàn trả. Ngân hàng phải quy định giao dịch nào bị từ chối, giao dịch nào được tiếp tục để hoàn tất nghĩa vụ cũ và giao dịch nào được ghi nhận vào quy trình tiền đến tài khoản đóng.

Không được để một tài khoản ở trạng thái chờ đóng nhưng vẫn nhận lệnh ghi Nợ thông thường không có kiểm soát. Cũng không được từ chối mọi giao dịch điều chỉnh/hoàn trả cần thiết để xử lý nghĩa vụ tồn đọng. Mỗi loại giao dịch phải có quy tắc theo trạng thái.

## 8. Ngoại lệ và cách xử lý

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Không rõ nguồn khoản giữ | Giải tỏa sai hoặc giữ tiền vô thời hạn | Tra cứu mã khoản giữ, hệ thống phát sinh và đơn vị sở hữu; chuyển ngoại lệ, không tự xóa |
| Khoản giữ không có ngày rà soát/điều kiện giải tỏa | Không theo dõi được thời hạn và trách nhiệm | Bổ sung căn cứ từ hồ sơ nguồn; thiết lập đơn vị phụ trách và mốc rà soát theo quy tắc |
| Giao dịch thẻ quyết toán sau khi tài khoản chuyển chờ đóng | Ghi Nợ không được xử lý hoặc ghi Nợ trùng | Đối chiếu mã ủy quyền/quyết toán; chuyển khoản giữ thành ghi Nợ đúng số tiền và giải phóng phần dư |
| Lệnh chuyển đi timeout | Gửi lệnh mới hoặc giải phóng tiền sai | Tra cứu mã lệnh và tham chiếu mạng thanh toán; giữ trạng thái chưa rõ đến khi xác định kết quả |
| Quyết định phong tỏa chưa có văn bản giải tỏa | Chi trả tài sản bị hạn chế | Duy trì phạm vi phong tỏa; chỉ thay đổi khi có căn cứ mới được xác minh |
| Khoản bảo đảm còn nghĩa vụ khác | Giải chấp sớm | Tra cứu toàn bộ hợp đồng/ cam kết được bảo đảm và xin xác nhận giải chấp đúng thẩm quyền |
| Số dư sổ cái và số dư khả dụng không khớp danh mục giữ | Chi trả thừa hoặc thiếu | Đối chiếu sổ phụ, sổ giữ, bút toán và thời điểm tính; lập bảng điều chỉnh có kiểm soát |
| Phí đóng bị thu hai lần | Khách hàng bị ghi Nợ trùng | Đối chiếu mã yêu cầu đóng và mã nghĩa vụ phí; hoàn phí thừa bằng giao dịch riêng |
| Có tiền đến sau khi tài khoản đã đóng | Tiền bị treo hoặc ghi nhầm | Áp dụng quy trình tiền đến tài khoản đóng, hoàn trả hoặc xử lý ngoại lệ; giữ mã tham chiếu |
| Khách hàng đổi tài khoản nhận số dư trong lúc chờ đóng | Chi trả sai người hoặc sai tài khoản | Xác thực lại yêu cầu và quyền nhận tiền; lưu phiên bản chỉ thị trước/sau |
| Một khoản giữ được giải tỏa nhưng trạng thái tổng vẫn giữ | Số dư khả dụng thấp sai | Đồng bộ kết quả, kiểm tra số tiền và ngày hiệu lực; không tạo bút toán ghi Có nếu chỉ là giải phóng giữ chỗ |
| Hai yêu cầu đóng cùng tài khoản được gửi lại | Tạo nhiều lần chi trả hoặc nhiều phí đóng | Nhận diện cùng yêu cầu bằng mã ổn định; trả trạng thái cũ, chỉ một lần tất toán |

## 9. Retry, idempotency và hai nghĩa vụ riêng biệt

Trong xử lý đóng tài khoản, retry có thể xảy ra ở yêu cầu đóng, lệnh chi trả số dư, lệnh thu phí đóng, yêu cầu giải tỏa hoặc thông điệp cập nhật trạng thái. Hệ thống phải phân biệt việc gửi lại cùng yêu cầu với yêu cầu mới có mục đích độc lập.

| Tình huống | Cùng yêu cầu gửi lại | Hai yêu cầu hợp lệ riêng biệt |
|---|---|---|
| Đóng tài khoản | Cùng mã yêu cầu đóng, cùng tài khoản và nội dung | Khách hàng gửi một yêu cầu đóng mới sau khi yêu cầu trước đã bị hủy hoặc xử lý xong theo quy tắc |
| Chi trả số dư | Cùng mã lệnh chi trả sau timeout | Hai khoản chi trả riêng có căn cứ và số tiền độc lập; phải tránh vượt số dư |
| Thu phí đóng | Cùng mã nghĩa vụ phí và cùng lần thu | Hai loại phí hoặc hai nghĩa vụ khác nhau nếu điều khoản cho phép |
| Giải tỏa khoản giữ | Cùng mã khoản giữ và cùng yêu cầu giải phóng | Hai khoản giữ khác nhau cần giải phóng độc lập, kể cả khi cùng số tiền |

Ví dụ, ngân hàng đã chuyển 5.000.000 đồng số dư còn lại sang tài khoản nhận do khách hàng chỉ định, nhưng phản hồi về kênh đóng tài khoản bị mất. Khi hệ thống gửi lại cùng mã lệnh chi trả, ngân hàng phải trả mã giao dịch cũ và không chuyển thêm 5.000.000 đồng. Nếu khách hàng có hai khoản giữ độc lập, mỗi khoản 1.000.000 đồng, và cả hai đều đủ điều kiện giải tỏa, ngân hàng phải xử lý cả hai khoản riêng biệt; không gộp hoặc bỏ qua một khoản chỉ vì số tiền giống nhau.

Mỗi khoản giữ và mỗi nghĩa vụ chi trả cần có định danh ổn định. Việc ghi nhận trạng thái giải tỏa, tạo giao dịch chi trả và cập nhật số dư phải nhất quán. Nếu kết quả chưa rõ, tra cứu sổ phụ, bút toán và tham chiếu thanh toán trước khi gửi lại. Không dùng thao tác đóng tài khoản để xóa hoặc bỏ qua lịch sử khoản giữ.

## 10. Tải cao, độ trễ và đối soát cuối ngày

Vào cuối tháng, sau các đợt chuyển lương hoặc trong chiến dịch đóng tài khoản hàng loạt, số yêu cầu đóng và khoản giữ cần xử lý có thể tăng cao. Ngân hàng phải theo dõi độ trễ của từng mốc và bảo đảm không chi trả nhầm tiền đang bị giữ.

### 10.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian tiếp nhận và xác minh yêu cầu đóng.
- Thời gian tra cứu danh mục khoản giữ từ các hệ thống thẻ, thanh toán, tín dụng và pháp lý.
- Thời gian xác minh điều kiện giải tỏa của từng khoản.
- Thời gian đối soát giao dịch chưa rõ và nhận kết quả từ đối tác.
- Thời gian tính số dư tất toán và phê duyệt chi trả.
- Thời gian ghi sổ chi trả, cập nhật trạng thái tài khoản và xác nhận đóng.

Mục tiêu p95/p99 và thời hạn tối đa phải được xác định theo loại khoản giữ, kênh và mức độ phụ thuộc đối tác. Phản hồi “đã nhận yêu cầu đóng” khác với “đã chấp nhận đóng”, “đã giải tỏa khoản giữ” và “đã chi trả số dư”. Nếu còn khoản giữ phụ thuộc đối tác, phải cung cấp mã tra cứu và mốc cập nhật tiếp theo.

### 10.2. Tính đúng của số dư khi nhiều xử lý đồng thời

- Tính số dư khả dụng từ số dư sổ cái và danh sách khoản giữ/giới hạn tại cùng một mốc dữ liệu nhất quán.
- Không cho phép lệnh chi trả và lệnh thanh toán cũ cùng sử dụng một khoản tiền đã bị chiếm dụng.
- Mỗi khoản giữ chỉ được giải tỏa một lần theo mã khoản giữ; thông điệp lặp không làm tăng khả dụng nhiều lần.
- Nếu giao dịch thẻ được quyết toán đồng thời với lệnh chi trả đóng tài khoản, phải xác định thứ tự xử lý và bảo đảm không chi trả phần tiền sẽ bị ghi Nợ theo giao dịch hợp lệ.
- Việc thu phí, ghi Nợ, giải phóng giữ chỗ và chi trả số dư phải cập nhật nhất quán; tổng Nợ/Có theo nhóm bút toán phải cân bằng.
- Tài khoản chỉ chuyển sang trạng thái đóng cuối cùng khi các điều kiện đóng đã được kiểm tra lại sau các giao dịch đồng thời.

### 10.3. Đối soát khoản giữ chưa rõ kết quả

Đối soát phải ghép nối hồ sơ tài khoản, sổ phụ, sổ giữ, giao dịch nguồn, bút toán và dữ liệu đối tác. Cần phát hiện:

- Khoản giữ còn trên hệ thống quản lý nhưng giao dịch nguồn đã bị hủy/hoàn tất.
- Giao dịch đã ghi Nợ nhưng khoản giữ vẫn còn, làm số dư khả dụng bị trừ hai lần.
- Khoản giữ đã được giải tỏa nhưng số dư khả dụng chưa cập nhật.
- Tài khoản đã chi trả/đóng trong khi khoản giữ hoặc giao dịch đang xử lý chưa được xử lý.
- Đối tác báo quyết toán nhưng sổ phụ chưa ghi Nợ hoặc ngược lại.
- Khoản phong tỏa hoặc bảo đảm bị giải tỏa không có căn cứ.
- Khoản tiền đến sau đóng chưa được đưa vào quy trình xử lý tài khoản đóng.

Mỗi ngoại lệ phải có mã khoản giữ, mã giao dịch nguồn, số tiền, loại giữ, thời điểm, hệ thống liên quan, người/đơn vị phụ trách và bằng chứng đóng. Không điều chỉnh số dư bằng một bút toán tổng hợp không có tham chiếu đến khoản giữ/giao dịch gốc. Nếu cần bút toán đảo hoặc điều chỉnh, phải lưu lý do, người duyệt và quan hệ với bút toán ban đầu.

## 11. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Khách hàng yêu cầu đóng tài khoản không có khoản giữ và nghĩa vụ chưa xử lý | Xác minh đúng người có quyền; tính số dư tất toán, chi trả và đóng theo quy tắc; lưu mã giao dịch và chứng từ |
| AC-02 | Tài khoản có số dư sổ cái 12.000.000 đồng, khoản giữ tổng 5.000.000 đồng | Số dư khả dụng phản ánh đúng 7.000.000 đồng trước nghĩa vụ khác; không chi trả phần đang giữ |
| AC-03 | Có khoản ủy quyền thẻ 3.000.000 đồng, quyết toán cuối 2.700.000 đồng | Ghi Nợ đúng 2.700.000 đồng, giải phóng 300.000 đồng; không ghi Nợ thêm toàn bộ khoản giữ |
| AC-04 | Khoản giữ thẻ được hủy hợp lệ trước quyết toán | Giải tỏa theo bằng chứng và quy tắc áp dụng; số dư sổ cái không đổi nếu chưa có bút toán ghi Nợ |
| AC-05 | Lệnh chuyển tiền đi timeout khi khách hàng yêu cầu đóng | Giữ trạng thái chưa rõ, tra cứu theo mã lệnh/tham chiếu; không giải phóng hoặc gửi lệnh thay thế trước khi xác định kết quả |
| AC-06 | Lệnh chuyển đi được xác nhận hoàn tất | Chuyển khoản giữ thành ghi Nợ đúng số tiền và phí; cập nhật số dư trước khi tính số tiền chi trả |
| AC-07 | Lệnh chuyển đi bị từ chối/hủy hợp lệ | Giải phóng khoản giữ đúng một lần; số dư khả dụng tăng đúng phần được giải phóng |
| AC-08 | Tài khoản có phong tỏa 4.000.000 đồng theo quyết định có hiệu lực | Không giải tỏa khoản phong tỏa do yêu cầu đóng; xử lý phần không bị hạn chế chỉ khi căn cứ cho phép |
| AC-09 | Khoản tiền bảo đảm còn nghĩa vụ theo hợp đồng | Không giải chấp trước khi có xác nhận hoàn tất nghĩa vụ và thẩm quyền giải chấp |
| AC-10 | Có khoản giữ do tranh chấp 1.000.000 đồng trên tài khoản 10.000.000 đồng | Chỉ giữ đúng phạm vi/số tiền có căn cứ; đánh giá phần còn lại theo các điều kiện đóng khác |
| AC-11 | Khoản giữ chỉ làm giảm số dư khả dụng, chưa có bút toán ghi Nợ | Giải tỏa làm tăng số dư khả dụng; không tạo bút toán ghi Có giả tạo |
| AC-12 | Khoản tiền đã chuyển sang tài khoản ký quỹ riêng | Tra cứu tài khoản ký quỹ và hợp đồng; xử lý giải chấp/hoàn trả bằng giao dịch và bút toán riêng |
| AC-13 | Có phí đóng tài khoản hợp lệ | Thu đúng một lần, đúng biểu phí và tài khoản; bút toán cân bằng và liên kết mã yêu cầu đóng |
| AC-14 | Khách hàng đổi tài khoản nhận số dư trong lúc chờ | Xác thực lại người yêu cầu và tài khoản nhận; lưu lịch sử chỉ thị và phê duyệt |
| AC-15 | Tiền đến sau khi tài khoản chuyển trạng thái đóng | Xử lý theo quy trình tiền đến tài khoản đóng; không ghi Có nhầm hoặc tự mở lại tài khoản |
| AC-16 | Gửi lại cùng mã lệnh chi trả sau khi giao dịch đã thành công | Trả mã giao dịch và kết quả cũ; không chuyển tiền lần hai |
| AC-17 | Có hai khoản giữ độc lập cùng số tiền và cùng đủ điều kiện giải tỏa | Giải tỏa từng khoản theo mã riêng; không gộp hoặc bỏ sót khoản nào |
| AC-18 | Một yêu cầu giải tỏa cùng mã được gửi lại nhiều lần | Chỉ giải tỏa một lần; không làm số dư khả dụng tăng lặp |
| AC-19 | Tài khoản có khoản giữ chưa rõ kết quả từ hệ thống đối tác | Chuyển trạng thái chờ đóng/tra soát; có mã tham chiếu, đơn vị phụ trách và mốc rà soát |
| AC-20 | Nhiều giao dịch thẻ/chi trả/giải tỏa xảy ra đồng thời | Số dư khả dụng và số tiền chi trả được tính trên dữ liệu nhất quán; không chi vượt số dư hoặc giải phóng nhầm |
| AC-21 | Đối soát phát hiện số dư khả dụng không khớp danh mục khoản giữ | Tạo ngoại lệ truy vết được; không đánh dấu đóng hoàn tất trước khi xác minh và xử lý |
| AC-22 | Tất cả khoản giữ và nghĩa vụ đã được giải quyết | Tính lại số dư cuối, chi trả phần còn lại, xác nhận không còn giao dịch cần tài khoản và chuyển `CLOSED` theo quy tắc |

### Checklist hồ sơ cần có khi đóng tài khoản còn khoản giữ

- Mã tài khoản, mã khách hàng, loại tài khoản và trạng thái hiện tại.
- Yêu cầu đóng, người yêu cầu, quyền đại diện/đồng ký và ngày tiếp nhận.
- Số dư sổ cái, số dư khả dụng và thời điểm chụp số dư.
- Danh sách từng khoản giữ: mã, loại, số tiền, đồng tiền, căn cứ, ngày tạo và điều kiện giải tỏa.
- Giao dịch/hợp đồng nguồn, mã tham chiếu đối tác và trạng thái cuối đã xác minh.
- Các khoản phí, khoản phải thu, lệnh chuyển tiền, giao dịch thẻ, clearing hoặc tranh chấp còn tồn.
- Quyết định phong tỏa/giải chấp hoặc xác nhận của đơn vị có thẩm quyền (nếu có).
- Bảng tính số dư được phép chi trả và tài khoản/phương thức nhận tiền đã xác thực.
- Mã giao dịch thu phí, giải tỏa, chi trả, đảo/hoàn trả và các bút toán Nợ/Có.
- Trạng thái đóng, thời điểm hiệu lực, ngoại lệ còn theo dõi và đơn vị chịu trách nhiệm.

Khi các bằng chứng này liên kết đầy đủ, ngân hàng có thể giải thích vì sao tài khoản chưa thể đóng ngay, phần tiền nào được chi trả, phần nào vẫn bị ràng buộc và điều kiện nào sẽ cho phép giải tỏa. Việc đóng tài khoản chỉ hoàn tất khi trạng thái, số dư, khoản giữ, giao dịch tồn đọng và bút toán liên quan nhất quán theo đúng căn cứ nghiệp vụ.
