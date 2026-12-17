# Mã khách hàng, mã hóa đơn và nghĩa vụ cần thanh toán

Trong nghiệp vụ thu hộ và chi hộ, mã khách hàng, mã hóa đơn và mã nghĩa vụ thanh toán giúp ngân hàng xác định tiền đang được thu của ai, thu cho khoản nào, hoặc khoản chi đang được thực hiện để hoàn thành nghĩa vụ nào. Ba mã này có liên quan nhưng không thay thế cho nhau. Ghép nhầm mã khách hàng có thể khiến khoản thu được ghi nhận cho sai người; ghép nhầm mã hóa đơn có thể làm một hóa đơn bị đánh dấu đã thanh toán trong khi hóa đơn khác còn nợ; nhầm mã nghĩa vụ có thể dẫn đến thu trùng, chi trùng hoặc hoàn tiền sai.

Ngân hàng cần xác định được mối quan hệ giữa:

- **Khách hàng/người có nghĩa vụ:** cá nhân hoặc tổ chức phải trả tiền, hoặc chủ thể được định danh trong hồ sơ thu hộ.
- **Đơn vị thu hộ/đơn vị thụ hưởng:** doanh nghiệp, tổ chức hoặc nhà cung cấp có quyền nhận khoản thu.
- **Mã khách hàng:** định danh hồ sơ khách hàng trong hệ thống của đơn vị lập hóa đơn hoặc đơn vị cung cấp dịch vụ.
- **Mã hóa đơn:** định danh chứng từ yêu cầu thanh toán, thường gắn với một kỳ, dịch vụ hoặc lần lập hóa đơn.
- **Mã nghĩa vụ thanh toán:** định danh khoản tiền phải thu hoặc phải chi cụ thể, có số tiền, đồng tiền, hạn thanh toán và trạng thái riêng.
- **Mã giao dịch ngân hàng:** định danh lần thu/chi được ngân hàng tiếp nhận, ghi sổ và xử lý.

Một khách hàng có thể có nhiều hóa đơn; một hóa đơn có thể có nhiều dòng nghĩa vụ hoặc nhiều lần thanh toán; một nghĩa vụ có thể được thanh toán một phần qua nhiều giao dịch. Vì vậy, không thể chỉ dựa vào mã khách hàng hoặc mã hóa đơn để quyết định đã thu đủ hay được phép chi tiền.

## 1. Phân biệt ba loại mã

| Loại mã | Đối tượng được định danh | Ví dụ minh họa | Câu hỏi cần trả lời |
|---|---|---|---|
| Mã khách hàng | Hồ sơ khách hàng tại đơn vị cung cấp dịch vụ | KH-008812 | Ai là khách hàng/người có nghĩa vụ? |
| Mã hóa đơn | Chứng từ yêu cầu thanh toán | HD-2026-04-0091 | Khoản yêu cầu thanh toán nào đang được tham chiếu? |
| Mã nghĩa vụ | Khoản phải thu/phải chi cụ thể | NV-2026-04-0091-01 | Còn phải thu/chi bao nhiêu, hạn nào, trạng thái nào? |
| Mã giao dịch ngân hàng | Lần ngân hàng thực hiện thu/chi | TX-260415-00123 | Ngân hàng đã nhận, ghi nợ, ghi có hoặc hoàn khoản nào? |

### Mã khách hàng

Mã khách hàng thường do đơn vị thu hộ cấp để nhận diện hồ sơ dịch vụ, hợp đồng hoặc người sử dụng dịch vụ. Một khách hàng có thể có nhiều hợp đồng, địa điểm, tài khoản dịch vụ hoặc người được ủy quyền thanh toán.

Ví dụ, khách hàng KH-008812 có thể có hai địa điểm sử dụng dịch vụ, mỗi địa điểm phát sinh hóa đơn hằng tháng. Mã khách hàng giúp xác định đúng hồ sơ, nhưng không chỉ ra hóa đơn tháng nào hoặc số tiền còn phải trả của từng địa điểm.

Mã khách hàng không nhất thiết là số tài khoản ngân hàng, số định danh cá nhân hoặc mã số thuế. Không được tự chuyển đổi một loại mã sang loại khác nếu chưa có bảng ánh xạ được đơn vị có thẩm quyền xác nhận.

### Mã hóa đơn

Mã hóa đơn nhận diện chứng từ do đơn vị thu hộ lập hoặc phát hành. Mã có thể duy nhất trong phạm vi một đơn vị, một hệ thống hoặc một khoảng thời gian. Phải biết rõ phạm vi duy nhất và cách xử lý hóa đơn điều chỉnh, thay thế, hủy hoặc phát hành lại.

Một hóa đơn có thể chứa nhiều dòng dịch vụ, thuế, phí hoặc kỳ thanh toán. Nếu đơn vị thu hộ cho phép thanh toán theo từng dòng, ngân hàng cần nhận được mã dòng hoặc mã nghĩa vụ tương ứng; chỉ có mã hóa đơn tổng có thể không đủ để phân bổ chính xác.

### Mã nghĩa vụ thanh toán

Mã nghĩa vụ nhận diện khoản tiền phải thu hoặc phải chi có thể theo dõi độc lập. Nó trả lời các câu hỏi: khoản này thuộc khách hàng nào, hóa đơn nào, số tiền gốc bao nhiêu, đã thanh toán bao nhiêu, còn lại bao nhiêu, đến hạn khi nào và có bị hủy/điều chỉnh không.

Một hóa đơn 1.200.000 VND có thể có một nghĩa vụ duy nhất 1.200.000 VND. Một hóa đơn khác có thể có hai nghĩa vụ riêng: phí dịch vụ 800.000 VND và phí lắp đặt 400.000 VND. Nếu hợp đồng cho phép thanh toán tách, mỗi nghĩa vụ cần mã riêng để ngân hàng và đơn vị thu hộ phân bổ đúng.

### Mã giao dịch ngân hàng

Mỗi lần khách hàng thanh toán hoặc ngân hàng thực hiện chi hộ cần có mã giao dịch riêng. Mã này liên kết với mã khách hàng, hóa đơn, nghĩa vụ và bút toán. Khi một giao dịch bị gửi lại do timeout, ngân hàng phải tra cứu cùng mã giao dịch/tham chiếu gốc; không tạo thêm một lần ghi nợ chỉ vì khách hàng chưa thấy phản hồi.

## 2. Mối quan hệ giữa khách hàng, hóa đơn và nghĩa vụ

Quan hệ dữ liệu nghiệp vụ thường có dạng:

    Khách hàng
      └── Hợp đồng / tài khoản dịch vụ
           └── Hóa đơn
                ├── Nghĩa vụ 1
                │    ├── Lần thanh toán 1
                │    └── Lần thanh toán 2
                └── Nghĩa vụ 2
                     └── Lần thanh toán 1

Một khách hàng có thể có nhiều hợp đồng; một hợp đồng có nhiều hóa đơn; một hóa đơn có một hoặc nhiều nghĩa vụ; một nghĩa vụ có thể được thanh toán bằng nhiều giao dịch nếu cho phép trả một phần. Mỗi giao dịch thanh toán phải được phân bổ vào đúng nghĩa vụ.

### Ví dụ một khách hàng có nhiều hóa đơn

Khách hàng KH-008812 có hai hóa đơn:

| Mã hóa đơn | Kỳ | Nghĩa vụ | Số tiền phải trả |
|---|---|---|---:|
| HD-2026-04-0091 | Tháng 4 | NV-0091-01 | 1.200.000 VND |
| HD-2026-04-0117 | Tháng 4 | NV-0117-01 | 850.000 VND |

Nếu khách hàng nộp 1.200.000 VND và chỉ cung cấp mã khách hàng KH-008812, ngân hàng chưa đủ cơ sở để tự chọn hóa đơn nào được thanh toán. Nếu kênh có chức năng tra cứu danh sách hóa đơn, khách hàng phải chọn hóa đơn hoặc áp dụng quy tắc phân bổ đã được thỏa thuận. Không mặc định tiền được dùng cho hóa đơn cũ nhất nếu chưa có ủy quyền.

### Ví dụ một hóa đơn có nhiều nghĩa vụ

Hóa đơn HD-2026-05-0020 có:

| Mã nghĩa vụ | Nội dung | Số tiền |
|---|---|---:|
| NV-0020-01 | Phí dịch vụ tháng 5 | 700.000 VND |
| NV-0020-02 | Phí lắp đặt | 300.000 VND |
| **Tổng** | | **1.000.000 VND** |

Nếu khách hàng trả 700.000 VND và chỉ định thanh toán phí dịch vụ, nghĩa vụ NV-0020-01 được tất toán; NV-0020-02 còn 300.000 VND. Không đánh dấu toàn bộ hóa đơn đã thanh toán chỉ vì một giao dịch đã thành công.

## 3. Hồ sơ định danh và quy tắc ánh xạ mã

Ngân hàng thường nhận dữ liệu từ đơn vị thu hộ qua API, tệp thanh toán, cổng dịch vụ hoặc danh sách nghĩa vụ được đồng bộ. Mỗi trường cần có định nghĩa, chủ sở hữu dữ liệu, phạm vi duy nhất và cách xử lý khi thiếu hoặc không khớp.

| Trường | Nguồn dữ liệu | Quy tắc kiểm tra |
|---|---|---|
| Mã đơn vị thu hộ | Ngân hàng/đơn vị thu hộ | Xác định đúng đối tác và hợp đồng dịch vụ |
| Mã khách hàng | Đơn vị thu hộ | Đúng định dạng, thuộc phạm vi đối tác và còn hiệu lực |
| Tên khách hàng | Hồ sơ khách hàng/đơn vị thu hộ | Đối chiếu theo khả năng xác nhận; không dùng tên gần giống để tự ghép |
| Mã hợp đồng/dịch vụ | Đơn vị thu hộ | Xác định đúng sản phẩm, địa điểm hoặc dịch vụ |
| Mã hóa đơn | Đơn vị phát hành hóa đơn | Duy nhất trong phạm vi đã công bố; kiểm tra phiên bản/trạng thái |
| Mã nghĩa vụ | Đơn vị lập nghĩa vụ | Duy nhất cho khoản phải thu/chi cụ thể |
| Số tiền gốc | Hóa đơn/nghĩa vụ | Đồng tiền, độ chính xác và căn cứ tính |
| Số đã thanh toán | Sổ nghĩa vụ | Tổng các khoản thu đã được phân bổ hợp lệ |
| Số còn phải trả | Đơn vị thu hộ/sổ nghĩa vụ | Không âm nếu không có khoản trả thừa được quản lý riêng |
| Ngày đến hạn | Hóa đơn/nghĩa vụ | Áp dụng chính sách quá hạn và phí nếu có |
| Trạng thái | Đơn vị thu hộ và ngân hàng | Phân biệt còn nợ, trả một phần, đã trả, hủy, tranh chấp |
| Mã giao dịch ngân hàng | Ngân hàng | Liên kết lệnh, bút toán và tham chiếu thanh toán |

### Phạm vi duy nhất

Mã hóa đơn HD-001 có thể xuất hiện tại nhiều đơn vị thu hộ khác nhau. Vì vậy, mã hóa đơn không nhất thiết duy nhất trên toàn ngân hàng. Một khóa định danh nghiệp vụ có thể cần kết hợp mã đơn vị thu hộ, mã khách hàng, mã hóa đơn, mã nghĩa vụ và phiên bản.

Không tự nối các trường bằng cách ghép chuỗi tùy ý nếu chưa xác định phạm vi. Ví dụ, mã hóa đơn 001 của đơn vị A và mã hóa đơn 001 của đơn vị B là hai chứng từ khác nhau.

### Bảng ánh xạ khách hàng

Nếu khách hàng được định danh bằng mã riêng tại từng đối tác, ngân hàng cần quản lý quan hệ giữa mã đối tác và hồ sơ khách hàng ngân hàng. Bảng ánh xạ phải có:

- Mã đối tác và mã khách hàng phía đối tác.
- Mã khách hàng nội bộ ngân hàng nếu được phép liên kết.
- Trạng thái ánh xạ và thời điểm hiệu lực.
- Căn cứ xác nhận và nguồn cập nhật.
- Lịch sử thay đổi, người thực hiện và người phê duyệt nếu cần.

Không ghép tự động hai hồ sơ chỉ vì cùng tên hoặc số điện thoại. Khi mã khách hàng không tồn tại, bị khóa hoặc ánh xạ mâu thuẫn, khoản thu cần được đưa vào trạng thái chờ xác minh hoặc tài khoản chờ xử lý theo thỏa thuận; không tự ghi nhận vào khách hàng gần giống.

## 4. Tra cứu nghĩa vụ trước khi thu tiền

Trước khi khách hàng thanh toán, ngân hàng cần lấy được danh sách nghĩa vụ còn hiệu lực hoặc xác nhận nghĩa vụ cụ thể từ đơn vị thu hộ.

### Thông tin cần hiển thị

Với một khoản phải thu, thông tin tra cứu nên bao gồm:

- Tên đơn vị thu hộ và tên khách hàng.
- Mã khách hàng và mã hợp đồng/dịch vụ.
- Mã hóa đơn và mã nghĩa vụ.
- Kỳ phát sinh, ngày lập và ngày đến hạn.
- Số tiền gốc, số đã thanh toán và số còn phải trả.
- Đồng tiền và phí liên quan nếu có.
- Trạng thái hóa đơn/nghĩa vụ.
- Hạn thanh toán hoặc điều kiện hết hiệu lực.

Thông tin hiển thị phải đủ để khách hàng nhận biết khoản nợ trước khi xác nhận. Nếu có nhiều hóa đơn, phải cho phép chọn đúng hóa đơn/nghĩa vụ hoặc công bố rõ quy tắc thanh toán gộp.

### Kiểm tra trạng thái nghĩa vụ

| Trạng thái nghĩa vụ | Ý nghĩa | Có thể thu tiếp? |
|---|---|---|
| Mới lập/chưa đến hạn | Nghĩa vụ còn hiệu lực | Có, nếu điều khoản cho phép trả trước |
| Đến hạn/còn phải trả | Nghĩa vụ đang chờ thanh toán | Có trong phạm vi số còn phải trả |
| Đã thanh toán một phần | Còn số dư phải trả | Có thể thu phần còn lại hoặc một phần tiếp theo |
| Đã thanh toán đủ | Không còn số dư phải thu | Không thu thêm như khoản nợ; khoản tiền đến sau phải xử lý trả thừa/tra soát |
| Quá hạn | Đã qua ngày đến hạn | Thu theo số tiền và phí quá hạn hợp lệ |
| Tạm dừng/tranh chấp | Đang chờ xử lý | Chỉ thu nếu chính sách cho phép và khách hàng được thông báo |
| Đã hủy/điều chỉnh về 0 | Không còn nghĩa vụ | Không tiếp tục thu |
| Đã thay thế | Có hóa đơn/nghĩa vụ mới thay thế | Dùng mã mới; không thu theo bản cũ |

Không dựa vào trạng thái lưu cục bộ quá cũ nếu nghĩa vụ có thể vừa được thanh toán tại kênh khác. Cần xác định thời điểm đồng bộ và cơ chế khóa/giữ nghĩa vụ để hai kênh không cùng thu vượt số còn phải trả.

## 5. Phân bổ khoản thu vào đúng nghĩa vụ

Một khoản tiền vào tài khoản thu hộ chưa chắc đã được phân bổ đúng hóa đơn. Ngân hàng cần phân biệt:

- Tiền đã nhận từ khách hàng.
- Tiền đã được ghép với khách hàng.
- Tiền đã được phân bổ vào hóa đơn/nghĩa vụ.
- Tiền đã được chuyển trả cho đơn vị thu hộ.

Các mốc này có thể xảy ra ở thời điểm khác nhau.

### Quy tắc ưu tiên phân bổ

Thứ tự phân bổ cần được thống nhất với đơn vị thu hộ và thông báo cho khách hàng. Một thứ tự thường gặp:

1. Phân bổ theo mã nghĩa vụ cụ thể do khách hàng chọn và ngân hàng xác nhận.
2. Nếu khách hàng chỉ định mã hóa đơn, phân bổ theo nghĩa vụ còn phải trả thuộc hóa đơn đó theo quy tắc đã thỏa thuận.
3. Nếu chỉ có mã khách hàng, yêu cầu khách hàng chọn nghĩa vụ hoặc áp dụng quy tắc phân bổ đã được ủy quyền.
4. Nếu không xác định được nghĩa vụ, giữ khoản thu ở trạng thái chưa phân bổ/tài khoản chờ xử lý.

Không tự áp dụng quy tắc “hóa đơn cũ nhất trước” hoặc “phí trước, gốc sau” nếu hợp đồng thu hộ không quy định.

### Trả một phần

Giả sử nghĩa vụ NV-0091-01 là 1.200.000 VND. Khách hàng thanh toán 500.000 VND. Sau khi khoản thu được xác nhận và phân bổ:

| Chỉ tiêu | Trước thu | Phát sinh | Sau thu |
|---|---:|---:|---:|
| Số tiền nghĩa vụ | 1.200.000 | — | 1.200.000 |
| Đã thanh toán | 0 | +500.000 | 500.000 |
| Còn phải trả | 1.200.000 | -500.000 | 700.000 |

Nghĩa vụ chuyển sang trạng thái “đã thanh toán một phần”. Không đánh dấu hóa đơn đã thanh toán đủ.

### Thanh toán đủ

Nếu khách hàng tiếp tục trả 700.000 VND cho cùng nghĩa vụ, tổng đã thanh toán là 1.200.000 VND và số còn phải trả bằng 0. Nghĩa vụ được đánh dấu đã thanh toán đủ sau khi giao dịch có trạng thái thành công và được phân bổ hợp lệ.

### Thanh toán thừa

Nếu khách hàng trả 1.300.000 VND cho nghĩa vụ còn 1.200.000 VND, phần 100.000 VND vượt nghĩa vụ phải được xử lý theo chính sách:

- Giữ thành khoản trả thừa chưa phân bổ.
- Bù trừ vào nghĩa vụ khác nếu khách hàng đã ủy quyền và đơn vị thu hộ cho phép.
- Hoàn lại cho người trả sau khi xác minh.
- Giữ chờ tra soát nếu không xác định được người trả hoặc căn cứ hoàn.

Không tự động chuyển phần thừa sang hóa đơn khác chỉ vì cùng mã khách hàng.

### Thu thiếu do phí

Phải phân biệt số tiền khách hàng nhập, phí ngân hàng và số tiền thực được phân bổ vào nghĩa vụ. Nếu khách hàng cần trả 1.200.000 VND và phí 5.000 VND thu riêng, tổng ghi nợ tài khoản có thể là 1.205.000 VND nhưng nghĩa vụ chỉ được thanh toán 1.200.000 VND. Nếu phí bị khấu trừ từ số tiền chuyển, số thực phân bổ có thể thấp hơn nghĩa vụ; phải thông báo và xử lý phần còn thiếu theo hợp đồng.

## 6. Nghiệp vụ thu hộ và tác động đến sổ kế toán

Khi ngân hàng thu tiền thay cho đơn vị cung cấp dịch vụ, khoản tiền thu được có thể là khoản phải trả cho đơn vị thu hộ, không phải doanh thu của ngân hàng. Cách hạch toán phụ thuộc mô hình hợp đồng: ngân hàng chỉ làm đại lý thu hộ, ngân hàng quản lý tài khoản của đơn vị thụ hưởng, hay ngân hàng đồng thời cung cấp dịch vụ thanh toán.

### Thu hộ từ tài khoản thanh toán cùng ngân hàng

Giả sử khách hàng thanh toán 500.000 VND cho nghĩa vụ của đơn vị thu hộ. Ngân hàng ghi nợ tài khoản khách hàng và ghi nhận khoản phải trả đơn vị thu hộ:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng | Nợ | 500.000 VND |
| Phải trả đơn vị thu hộ/tiền thu hộ chờ quyết toán | Có | 500.000 VND |

Số dư tài khoản khách hàng giảm 500.000 VND. Nghĩa vụ khách hàng chỉ được cập nhật đã thanh toán theo thời điểm xác nhận mà hợp đồng thu hộ quy định. Nếu tiền đã ghi nợ nhưng thông điệp phân bổ chưa được xác nhận, khoản tiền có thể đang chờ đối soát.

### Thu hộ bằng tiền mặt

Nếu khách hàng nộp tiền mặt tại quầy:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền mặt tại quỹ | Nợ | 500.000 VND |
| Phải trả đơn vị thu hộ/tiền thu hộ chờ quyết toán | Có | 500.000 VND |

Phải có chứng từ thu, mã giao dịch, mã khách hàng, hóa đơn/nghĩa vụ được chọn và biên nhận. Việc in biên nhận không thay thế xác nhận phân bổ của đơn vị thu hộ nếu quy trình yêu cầu xác nhận riêng.

### Chuyển tiền thu hộ cho đơn vị thụ hưởng

Khi ngân hàng chuyển số tiền đã thu cho đơn vị thu hộ, bút toán minh họa:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả đơn vị thu hộ/tiền thu hộ chờ quyết toán | Nợ | 500.000 VND |
| Tiền gửi thanh toán của đơn vị thu hộ/tài khoản quyết toán | Có | 500.000 VND |

Nếu ngân hàng thu phí dịch vụ riêng, phí phải được hạch toán theo biểu phí và thỏa thuận, không tự khấu trừ khỏi khoản phải trả nếu chưa được cho phép.

### Phí thu hộ

Giả sử phí ngân hàng là 2.000 VND và được thu riêng từ khách hàng:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng | Nợ | 2.000 VND |
| Thu nhập phí dịch vụ | Có | 2.000 VND |

Nếu phí do đơn vị thu hộ chịu hoặc bị khấu trừ từ tiền chuyển trả, cần ghi nhận đúng khoản phải thu/phải trả theo hợp đồng. Không gộp phí ngân hàng vào số tiền thanh toán hóa đơn.

## 7. Nghiệp vụ chi hộ và tác động đến sổ kế toán

Chi hộ là việc ngân hàng thực hiện thanh toán theo chỉ thị của doanh nghiệp/tổ chức hoặc đơn vị có nghĩa vụ chi trả, ví dụ trả lương, hoàn tiền khách hàng, thanh toán nhà cung cấp hoặc chi trợ cấp. Ngân hàng cần xác định người trả, người nhận, căn cứ chi và danh sách nghĩa vụ được phê duyệt.

### Hồ sơ chi hộ

Mỗi khoản chi nên có:

- Mã đơn vị yêu cầu chi và mã khách hàng/tổ chức.
- Mã lô nếu nhiều khoản chi cùng đợt.
- Mã nghĩa vụ chi hoặc mã chứng từ.
- Người hưởng, tài khoản nhận và ngân hàng nhận.
- Số tiền, đồng tiền, phí và ngày chi.
- Căn cứ chi: bảng lương, hóa đơn, quyết định, yêu cầu hoàn tiền hoặc hồ sơ khác.
- Người lập, người ký và người duyệt.
- Trạng thái từng dòng và mã tham chiếu thanh toán.

### Chi hộ từ tài khoản doanh nghiệp đã có tiền

Giả sử doanh nghiệp yêu cầu chi 2.000.000 VND cho một người hưởng, phí 3.000 VND thu riêng. Khi ngân hàng ghi nợ tài khoản doanh nghiệp và tạo khoản phải trả thanh toán:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của doanh nghiệp | Nợ | 2.000.000 VND |
| Phải trả thanh toán/clearing | Có | 2.000.000 VND |
| Tiền gửi thanh toán của doanh nghiệp | Nợ | 3.000 VND |
| Thu nhập phí dịch vụ | Có | 3.000 VND |

Khi thanh toán được quyết toán, ngân hàng tất toán tài khoản phải trả/clearing với tài khoản thanh toán liên ngân hàng phù hợp. Không ghi nợ doanh nghiệp lần hai khi nhận xác nhận quyết toán.

### Chi hộ từ tài khoản tiền đã nộp trước

Nếu doanh nghiệp nộp trước 100 triệu đồng vào tài khoản chuyên dùng để chi hộ, số dư này là nguồn tiền dành cho các lệnh chi. Mỗi lệnh phải làm giảm số dư khả dụng của nguồn tiền theo số tiền và phí cần thiết. Khi lệnh được chấp nhận, ngân hàng ghi nhận khoản phải trả/clearing hoặc giảm số dư tài khoản theo thỏa thuận.

Không cho phép tổng lệnh đã giữ chỗ/ghi nợ vượt số dư nguồn tiền và hạn mức đã phê duyệt. Nếu một dòng chi thất bại, khoản tiền tương ứng được giải phóng hoặc hoàn lại theo trạng thái thực tế; không tự động chuyển sang người hưởng khác.

### Chi hộ theo lô

Với bảng trả lương 200 người, lô có tổng số dòng và tổng số tiền; mỗi người nhận là một nghĩa vụ chi riêng. Nếu 198 dòng thành công, một dòng sai tài khoản và một dòng chưa rõ kết quả, ngân hàng phải báo cáo đúng ba nhóm. Không đánh dấu cả lô thành công hoặc ghi nợ lại toàn bộ lô.

## 8. Ghép khoản thu/chi với nghĩa vụ

Ghép đúng nghĩa vụ là bước quyết định việc một khoản tiền được ghi nhận đã thanh toán hay vẫn còn chờ.

### Quy tắc ghép

Ngân hàng và đơn vị thu hộ/chi hộ cần thống nhất:

- Trường bắt buộc để tìm nghĩa vụ.
- Phạm vi duy nhất của mã khách hàng, mã hóa đơn và mã nghĩa vụ.
- Cách xử lý mã bị thiếu, sai định dạng hoặc không tồn tại.
- Cách xử lý hóa đơn đã hủy/thay thế.
- Cách phân bổ khoản thu một phần hoặc khoản thu nhiều nghĩa vụ.
- Cách xử lý trả thừa, trả thiếu, hoàn tiền và bù trừ.
- Thời điểm nghĩa vụ được đánh dấu đã thanh toán.
- Cơ chế gửi xác nhận và đối soát khi hệ thống đối tác gián đoạn.

### Mức độ chắc chắn khi ghép

| Kết quả ghép | Ví dụ | Xử lý |
|---|---|---|
| Khớp chính xác | Đúng đối tác, mã khách hàng, mã hóa đơn, mã nghĩa vụ và đồng tiền | Có thể tiếp tục nếu trạng thái và số tiền hợp lệ |
| Khớp hóa đơn, thiếu mã nghĩa vụ | Hóa đơn có nhiều dòng phải thu | Yêu cầu chọn dòng hoặc áp dụng quy tắc phân bổ đã thỏa thuận |
| Chỉ khớp khách hàng | Khách hàng có nhiều hóa đơn còn nợ | Không tự chọn hóa đơn; yêu cầu khách hàng chọn hoặc giữ chờ |
| Mã không tồn tại | Mã khách hàng/hóa đơn sai | Từ chối hoặc đưa vào tra soát; không ghi nhận đã thanh toán |
| Mã đã hủy/thay thế | Hóa đơn cũ không còn hiệu lực | Chặn phân bổ vào bản cũ; tra cứu hóa đơn thay thế |
| Nhiều kết quả trùng | Cùng mã xuất hiện ở nhiều hồ sơ trong phạm vi tra cứu | Dừng tự động ghép và yêu cầu xác minh |

Không sử dụng tên khách hàng gần giống, số điện thoại hoặc địa chỉ để tự chọn một nghĩa vụ khi mã định danh chính thức không khớp. Có thể dùng thông tin bổ sung để xác minh, nhưng kết quả phải có căn cứ và lưu vết.

### Thời điểm ghi nhận đã thanh toán

Tùy hợp đồng, nghĩa vụ có thể được đánh dấu đã thanh toán khi:

- Ngân hàng đã ghi nợ/nhận tiền và cam kết chịu trách nhiệm chuyển cho đơn vị thu hộ.
- Đơn vị thu hộ đã nhận thông điệp và xác nhận phân bổ.
- Tiền đã quyết toán vào tài khoản đơn vị thu hộ.

Phải thống nhất mốc này trong hợp đồng. Nếu khách hàng đã bị ghi nợ nhưng đơn vị thu hộ chưa nhận thông điệp, trạng thái nên thể hiện “đã nhận tiền/chờ phân bổ” hoặc trạng thái tương đương, không tự báo còn nợ như chưa thanh toán nếu hợp đồng quy định ngân hàng đã nhận tiền là mốc hoàn thành nghĩa vụ của khách hàng.

## 9. Ngoại lệ về hóa đơn và nghĩa vụ

### Hóa đơn đã thanh toán đủ

Nếu khách hàng gửi thêm tiền vào hóa đơn đã thanh toán đủ, không ghi nhận thành khoản thanh toán mới cho cùng nghĩa vụ. Phần tiền đến sau phải được phân loại trả thừa, khoản chưa phân bổ hoặc giao dịch trùng cần tra soát. Cần kiểm tra xem có phải khách hàng đang thanh toán một nghĩa vụ khác nhưng nhập sai mã hay không.

### Hóa đơn điều chỉnh hoặc thay thế

Đơn vị thu hộ có thể phát hành hóa đơn điều chỉnh tăng/giảm hoặc hóa đơn thay thế. Hồ sơ phải lưu mã hóa đơn gốc, mã hóa đơn mới, lý do và số tiền điều chỉnh. Nếu hóa đơn gốc đã có khoản thanh toán, cần xác định khoản đó được chuyển sang nghĩa vụ mới, hoàn lại hay bù trừ.

Không xóa hóa đơn cũ và tạo hóa đơn mới như thể khoản thu trước đó chưa tồn tại. Phải có bút toán/điều chỉnh phân bổ liên kết với mã giao dịch gốc.

### Nghĩa vụ bị hủy sau khi đã thu

Nếu đơn vị thu hộ hủy nghĩa vụ sau khi ngân hàng đã nhận tiền, cần có yêu cầu hoàn/bù trừ hợp lệ. Ngân hàng không tự trả tiền cho một tài khoản khác chỉ vì nghĩa vụ đã bị hủy. Phải xác minh người trả, tài khoản hoàn, số tiền và quyền phê duyệt.

### Trả một phần nhiều lần

Một nghĩa vụ 1.000.000 VND có thể được thanh toán 300.000 VND, 200.000 VND và 500.000 VND qua ba giao dịch riêng nếu hợp đồng cho phép. Mỗi giao dịch có mã ngân hàng riêng, cùng mã nghĩa vụ, và số dư còn lại lần lượt là 700.000, 500.000 và 0 VND. Retry của giao dịch 300.000 VND không được làm số đã thanh toán tăng lên 600.000 VND.

### Trả thừa và bù trừ

Nếu khách hàng có hai nghĩa vụ, một nghĩa vụ đã trả thừa 100.000 VND và nghĩa vụ khác còn nợ 80.000 VND, ngân hàng chỉ được bù trừ 80.000 VND nếu có thỏa thuận/ủy quyền và quy tắc của đơn vị thu hộ. Phần còn lại 20.000 VND phải được giữ thành khoản trả thừa hoặc hoàn theo quy trình.

Không tự bù trừ giữa hai khách hàng khác nhau, kể cả cùng người đại diện hoặc cùng doanh nghiệp mẹ, nếu chưa có căn cứ pháp lý và ủy quyền.

### Người trả khác chủ thể có nghĩa vụ

Một người thân hoặc bên thứ ba có thể thanh toán hóa đơn thay khách hàng. Cần phân biệt người trả tiền với khách hàng đứng tên nghĩa vụ. Việc bên thứ ba thanh toán không tự động chuyển quyền sở hữu hợp đồng hoặc thay đổi khách hàng. Hồ sơ phải lưu cả người trả và chủ thể có nghĩa vụ.

### Sai mã khách hàng nhưng đúng số tiền

Nếu khách hàng nhập sai mã nhưng số tiền trùng với hóa đơn, không được tự phân bổ dựa vào số tiền. Cần yêu cầu tra cứu lại mã, xác minh chứng từ và xử lý khoản tiền ở trạng thái chưa phân bổ nếu đã nhận.

## 10. Phân biệt retry với hai khoản thu/chi hợp lệ

Một giao dịch thu/chi có thể được gửi lại khi kênh không nhận được phản hồi. Ngân hàng cần phân biệt lần gửi lại cùng giao dịch với hai nghĩa vụ hợp lệ trên cùng tài khoản.

| Tình huống | Dấu hiệu nhận diện | Kết quả đúng |
|---|---|---|
| Cùng giao dịch thu gửi lại do timeout | Cùng mã giao dịch/tham chiếu, cùng mã khách hàng, hóa đơn, nghĩa vụ, số tiền và nội dung | Trả trạng thái giao dịch gốc; không ghi nợ tài khoản lần hai hoặc tăng số đã thu lần hai |
| Cùng mã giao dịch nhưng đổi hóa đơn/nghĩa vụ | Nội dung mới khác bản đã tiếp nhận | Báo xung đột; không ghi đè phân bổ gốc |
| Hai hóa đơn hợp lệ của cùng khách hàng | Mã hóa đơn/nghĩa vụ khác nhau, mỗi khoản có số tiền và hạn riêng | Có thể thu cả hai; phân bổ riêng |
| Hai nghĩa vụ cùng số tiền cho cùng khách hàng | Mã nghĩa vụ khác nhau và có căn cứ độc lập | Xử lý hai khoản riêng nếu còn phải trả và đủ điều kiện |
| Một nghĩa vụ được trả nhiều phần | Mã nghĩa vụ giống nhau nhưng mã giao dịch khác, tổng phân bổ không vượt số còn phải trả | Ghi nhận từng phần; cập nhật số dư còn lại |
| Cùng một khoản chi bị gửi lại | Cùng mã lệnh chi/dòng lô, cùng người hưởng và số tiền | Trả trạng thái gốc; không ghi nợ nguồn hoặc trả tiền lần hai |
| Hai khoản chi độc lập cho cùng người hưởng | Hai mã nghĩa vụ/chứng từ riêng, phê duyệt riêng | Có thể chi cả hai nếu đủ số dư/hạn mức |

Ví dụ, khách hàng KH-008812 có hai hóa đơn:

- HD-2026-04-0091, nghĩa vụ NV-0091-01: 1.200.000 VND.
- HD-2026-04-0117, nghĩa vụ NV-0117-01: 850.000 VND.

Khách hàng thanh toán hai hóa đơn bằng hai giao dịch riêng, tổng 2.050.000 VND. Đây là hai khoản thu hợp lệ dù cùng mã khách hàng. Nếu giao dịch đầu tiên bị timeout và khách hàng gửi lại cùng mã giao dịch, ngân hàng trả trạng thái của khoản 1.200.000 VND đã tiếp nhận, không ghi nợ thêm. Không được gộp hai hóa đơn thành một nghĩa vụ 2.050.000 VND nếu đơn vị thu hộ yêu cầu đối soát từng hóa đơn.

### Hai khoản chi cùng người nhận

Doanh nghiệp có hai hóa đơn nhà cung cấp cùng người hưởng, mỗi hóa đơn 15.000.000 VND. Hai lệnh chi có mã nghĩa vụ và mã lệnh riêng, đã được phê duyệt riêng. Ngân hàng có thể chi tổng 30.000.000 VND nếu đủ số dư và hạn mức. Nếu lệnh thứ nhất bị timeout sau khi ghi nợ, retry cùng mã không được tạo lần chi thứ hai; lệnh thứ hai vẫn được xử lý như nghĩa vụ độc lập.

## 11. Bút toán khi phân bổ, hoàn và điều chỉnh

### Khoản thu đã nhận nhưng chưa xác định nghĩa vụ

Nếu ngân hàng nhận tiền nhưng mã hóa đơn/mã nghĩa vụ không hợp lệ, có thể ghi nhận khoản tiền vào tài khoản chờ xử lý theo sơ đồ kế toán:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng/tiền mặt | Nợ | 500.000 VND |
| Tiền thu hộ chưa phân bổ/tài khoản chờ xử lý | Có | 500.000 VND |

Khoản tiền này chưa được xác nhận phân bổ cho một nghĩa vụ cụ thể. Khi xác minh được hóa đơn/nghĩa vụ, ngân hàng chuyển số dư từ tài khoản chờ sang khoản phải trả đơn vị thu hộ theo quy trình. Không ghi nhận doanh thu của ngân hàng từ khoản tiền chưa xác định.

### Hoàn khoản thu thừa

Giả sử khoản thu thừa 100.000 VND được xác minh và duyệt hoàn cho đúng người trả. Bút toán minh họa khi hoàn từ khoản chờ:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền thu hộ chưa phân bổ/khoản phải trả hoàn khách | Nợ | 100.000 VND |
| Tiền gửi thanh toán của khách hàng/tài khoản thanh toán | Có | 100.000 VND |

Nếu tiền đã được chuyển cho đơn vị thu hộ, việc hoàn có thể cần đơn vị thu hộ cấp nguồn hoàn hoặc xác nhận bù trừ. Không ghi Có tài khoản khách hàng khi chưa có nguồn tiền/căn cứ hoàn theo hợp đồng.

### Chi hộ bị trả lại

Nếu ngân hàng đã ghi nợ tài khoản doanh nghiệp và gửi lệnh chi nhưng ngân hàng hưởng trả lại:

- Ghi nhận tiền hoàn về clearing/tài khoản thanh toán.
- Ghi Có lại tài khoản nguồn hoặc tài khoản tiền chi hộ theo thỏa thuận.
- Cập nhật nghĩa vụ chi về trạng thái chưa hoàn thành/được phép lập lại.
- Xử lý phí và lý do trả lại theo biểu phí.

Nếu khoản chi được tài trợ từ số dư nộp trước, tiền trả lại phải được cộng về đúng nguồn tiền chi hộ, không tự phân bổ sang dòng khác.

## 12. Đối soát giữa ngân hàng và đơn vị thu hộ/chi hộ

Đối soát phải thực hiện được từ mã khách hàng đến hóa đơn, nghĩa vụ, giao dịch ngân hàng và bút toán. Chỉ đối chiếu tổng tiền theo ngày có thể che khuất một hóa đơn bị thiếu và một hóa đơn khác bị ghi thừa, vì vậy cần đối chiếu theo từng mã nghĩa vụ.

### Dữ liệu đối soát thu hộ

| Trường | Ngân hàng | Đơn vị thu hộ | Điều kiện khớp |
|---|---|---|---|
| Mã khách hàng | Mã đã nhận từ kênh/đối tác | Mã hồ sơ khách hàng | Cùng phạm vi đối tác |
| Mã hóa đơn | Mã khách hàng chọn hoặc đối tác trả về | Mã chứng từ phát hành | Cùng phiên bản hóa đơn |
| Mã nghĩa vụ | Mã khoản phải thu | Mã công nợ chi tiết | Cùng nghĩa vụ |
| Mã giao dịch | Mã giao dịch ngân hàng | Mã tham chiếu thu hộ | Có ánh xạ một-một hoặc một-nhiều theo quy tắc |
| Số tiền | Số tiền nhận/ghi nợ | Số tiền được phân bổ | Khớp theo đồng tiền và phí |
| Ngày | Ngày ghi nợ/nhận tiền/ngày giá trị | Ngày ghi nhận thu | Áp dụng quy tắc thời điểm đã thỏa thuận |
| Trạng thái | Đã nhận, chờ phân bổ, thành công, hoàn | Đã nhận, đã phân bổ, còn nợ | Trạng thái nhất quán theo mốc xác nhận |

### Đối soát chi hộ

Với mỗi dòng chi, đối chiếu:

- Mã đơn vị yêu cầu chi và mã lô.
- Mã nghĩa vụ/chứng từ và mã dòng.
- Người hưởng, tài khoản nhận và ngân hàng.
- Số tiền, đồng tiền, phí và ngày thực hiện.
- Mã lệnh ngân hàng và mã tham chiếu thanh toán.
- Trạng thái phê duyệt, ghi nợ, gửi, quyết toán, trả lại.
- Số tiền đã chi, còn phải chi hoặc cần hoàn.

### Phương trình kiểm soát nghĩa vụ thu

Với một nghĩa vụ không có điều chỉnh khác:

Số còn phải thu cuối kỳ = Số phải thu đầu kỳ + Phát sinh tăng - Điều chỉnh giảm - Số đã phân bổ thanh toán hợp lệ.

Khoản tiền nhận nhưng chưa ghép được nghĩa vụ không được trừ vào số còn phải thu của một hóa đơn chỉ vì cùng khách hàng. Khoản trả thừa cần được theo dõi riêng.

Ví dụ, nghĩa vụ đầu kỳ 1.200.000 VND, điều chỉnh giảm 100.000 VND, đã phân bổ thanh toán 500.000 VND. Số còn phải thu là 600.000 VND. Nếu khách hàng đã nộp thêm 50.000 VND nhưng khoản đó chưa xác định được nghĩa vụ, số còn phải thu của hóa đơn vẫn là 600.000 VND; 50.000 VND được theo dõi ở khoản chưa phân bổ.

### Đối soát tiền thu hộ

Tổng tiền ngân hàng đã nhận cho đơn vị thu hộ phải được giải thích bởi:

- Số dư phải trả đầu kỳ.
- Tiền thu hộ mới đã nhận và đủ điều kiện ghi nhận.
- Điều chỉnh/hoàn trả được duyệt.
- Phí ngân hàng được thu hoặc khấu trừ theo thỏa thuận.
- Số tiền đã chuyển trả đơn vị thu hộ.
- Số dư phải trả cuối kỳ.

Không gộp tiền thu hộ chưa phân bổ với tiền đã phân bổ nếu hợp đồng yêu cầu báo cáo riêng. Không dùng doanh thu phí ngân hàng để bù thiếu tiền phải trả đơn vị thu hộ.

## 13. Xử lý giao dịch chưa rõ kết quả

Giao dịch thu/chi có thể timeout sau khi tài khoản nguồn đã bị ghi nợ hoặc tiền đã được chuyển nhưng ngân hàng chưa nhận phản hồi phân bổ. Không được kết luận thất bại chỉ vì màn hình chưa cập nhật.

### Thu hộ chưa rõ kết quả

1. Giữ nguyên mã giao dịch ngân hàng, mã khách hàng, hóa đơn và nghĩa vụ đã gửi.
2. Kiểm tra tài khoản nguồn, bút toán ghi nợ, tài khoản thu hộ/chờ xử lý.
3. Tra cứu trạng thái tại cổng thu hộ/đơn vị cung cấp dịch vụ bằng mã tham chiếu gốc.
4. Nếu đã nhận và phân bổ, trả kết quả gốc; không thu thêm.
5. Nếu ngân hàng đã nhận tiền nhưng đối tác chưa xác nhận, giữ trạng thái chờ phân bổ và đối soát theo lô.
6. Nếu chưa ghi nợ và đối tác xác nhận không tiếp nhận, kết thúc yêu cầu; lần thanh toán mới phải được xác thực và cấp mã phù hợp.
7. Nếu đã ghi nợ nhưng giao dịch thất bại và tiền phải hoàn, chỉ ghi Có lại khi có căn cứ hoàn/đảo theo trạng thái thực tế.
8. Nếu mã hóa đơn không hợp lệ, giữ khoản tiền ở tài khoản chờ xử lý và yêu cầu xác minh; không tự gán sang hóa đơn khác.

### Chi hộ chưa rõ kết quả

1. Giữ mã lệnh chi, mã nghĩa vụ, mã dòng lô và mã tham chiếu thanh toán.
2. Kiểm tra tài khoản nguồn, khoản giữ chỗ, bút toán ghi nợ và clearing.
3. Tra cứu trạng thái tại hệ thống thanh toán/ngân hàng hưởng.
4. Nếu thành công, đánh dấu nghĩa vụ chi hoàn tất; không gửi lại.
5. Nếu đang xử lý, tiếp tục tra soát; không tạo lệnh chi thay thế.
6. Nếu thất bại trước ghi nợ, giải phóng giữ chỗ và giữ nghĩa vụ chi còn mở.
7. Nếu đã ghi nợ và tiền đã quay về, ghi Có lại nguồn tiền chi hộ theo số tiền thực nhận.
8. Nếu chưa rõ, giao chủ sở hữu xử lý và theo dõi tuổi tồn; không trả tiền lần hai.

### Đối soát cuối ngày

| Lớp | Chỉ tiêu |
|---|---|
| Hồ sơ khách hàng | Mã khách hàng, mã đối tác, hợp đồng/dịch vụ và trạng thái ánh xạ |
| Hóa đơn/nghĩa vụ | Mã hóa đơn, phiên bản, mã nghĩa vụ, số tiền gốc, đã trả, còn lại, điều chỉnh |
| Giao dịch ngân hàng | Mã giao dịch, số tiền, đồng tiền, tài khoản nguồn, trạng thái |
| Sổ chi tiết | Phân bổ thu/chi theo từng nghĩa vụ và các khoản chưa phân bổ |
| Sổ cái | Tiền gửi, tiền mặt, phải trả thu hộ, clearing, phí và hoàn trả |
| Đơn vị thu hộ/chi hộ | Mã xác nhận, số tiền nhận/phân bổ/chi và trạng thái |
| Tra soát | Giao dịch chưa rõ, trả thừa, sai mã, trả lại, chủ sở hữu và hạn xử lý |

Mỗi chênh lệch cần có mã khách hàng, hóa đơn, nghĩa vụ, giao dịch ngân hàng, số tiền, đồng tiền, trạng thái, nguyên nhân, người xử lý và thời hạn. Không sửa trực tiếp số dư công nợ hoặc sổ cái để làm khớp tổng báo cáo.

## 14. Tải cao và xử lý đồng thời

Ngày đến hạn hóa đơn, ngày trả lương hoặc đợt thu phí định kỳ có thể tạo ra số lượng giao dịch lớn. Nhiều khách hàng có thể thanh toán cùng một hóa đơn ở các kênh khác nhau; nhiều lệnh chi có thể cùng trừ một tài khoản doanh nghiệp.

Các yêu cầu nghiệp vụ:

- Mỗi khách hàng, hóa đơn, nghĩa vụ và giao dịch có định danh theo đúng phạm vi.
- Cùng một giao dịch được gửi lại không tạo thêm lần ghi nợ, phân bổ, phí hoặc lần chi.
- Hai nghĩa vụ riêng của cùng khách hàng vẫn được thu/chi độc lập nếu còn hiệu lực.
- Nhiều khoản thu đồng thời cho một nghĩa vụ không được làm số đã thanh toán vượt số còn phải trả nếu sản phẩm không cho phép trả thừa.
- Nếu cho phép trả một phần, từng lần thu phải được phân bổ và cập nhật số còn lại nhất quán.
- Nhiều lệnh chi đồng thời trên một tài khoản phải tính tổng số tiền đã ghi nợ/giữ chỗ và hạn mức.
- Hóa đơn bị điều chỉnh/hủy phải được đồng bộ trước khi nhận thêm khoản thu hoặc tạo lệnh chi.
- Khoản chưa phân bổ và giao dịch chưa rõ phải có danh sách, chủ sở hữu và thời hạn xử lý.

### Ví dụ hai giao dịch đồng thời cho một khách hàng

Khách hàng có hai nghĩa vụ:

- NV-A: 700.000 VND cho hóa đơn điện.
- NV-B: 900.000 VND cho hóa đơn nước.

Hai giao dịch độc lập 700.000 VND và 900.000 VND cùng được gửi gần như đồng thời. Ngân hàng phải phân bổ riêng cho từng nghĩa vụ. Nếu giao dịch NV-A bị retry cùng mã, không tăng số đã thu của NV-A thêm 700.000 VND. Giao dịch NV-B vẫn được xử lý bình thường vì đó là nghĩa vụ riêng.

### Độ trễ và SLA

SLA cần tách:

1. Thời gian tra cứu khách hàng/hóa đơn/nghĩa vụ.
2. Thời gian xác nhận số còn phải thu và trạng thái hóa đơn.
3. Thời gian tiếp nhận tiền và ghi nợ tài khoản nguồn.
4. Thời gian phân bổ khoản thu vào nghĩa vụ.
5. Thời gian tạo và phê duyệt lệnh chi.
6. Thời gian gửi và nhận kết quả thanh toán.
7. Thời gian cập nhật công nợ và đối soát với đối tác.
8. Thời gian xử lý khoản chưa phân bổ/giao dịch chưa rõ.

Theo dõi p95/p99, thông lượng theo đối tác/kênh, tỷ lệ lỗi, số khoản chưa phân bổ và tuổi tồn. Mục tiêu cụ thể phải theo hợp đồng dịch vụ. Không đánh giá đạt chỉ vì màn hình báo thành công nhanh nếu nghĩa vụ bị ghép sai, số đã thu vượt công nợ hoặc khoản chi bị gửi trùng.

## 15. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra định danh khách hàng, hóa đơn, nghĩa vụ, phân bổ khoản thu/chi, số dư, bút toán và đối soát. Phạm vi duy nhất của mã, quy tắc trả một phần, trả thừa, phí và thời điểm xác nhận phải được xác định trong hợp đồng thu hộ/chi hộ.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| CD-01 | Tra cứu bằng mã khách hàng có nhiều hóa đơn còn nợ | Hiển thị danh sách hóa đơn/nghĩa vụ; không tự chọn một hóa đơn nếu chưa có quy tắc |
| CD-02 | Cùng mã hóa đơn xuất hiện ở hai đơn vị thu hộ | Phân biệt theo mã đối tác/phạm vi duy nhất; không ghép nhầm |
| CD-03 | Một khách hàng có hai hợp đồng/dịch vụ | Tra cứu và phân bổ đúng theo hợp đồng/mã nghĩa vụ |
| CD-04 | Hóa đơn có hai nghĩa vụ riêng 700.000 và 300.000 VND | Thanh toán một nghĩa vụ không làm hóa đơn còn nghĩa vụ kia tự chuyển sang đã trả |
| CD-05 | Mã khách hàng không tồn tại | Không tự ghép theo tên/số điện thoại; từ chối hoặc đưa vào xác minh |
| CD-06 | Mã hóa đơn đã bị hủy/thay thế | Không phân bổ vào bản cũ; tra cứu phiên bản thay thế |
| CD-07 | Nghĩa vụ 1.200.000 VND nhận khoản thu 500.000 VND | Đã thanh toán 500.000; còn phải trả 700.000; trạng thái trả một phần |
| CD-08 | Nghĩa vụ còn 700.000 VND nhận đúng 700.000 VND | Số còn phải trả bằng 0; đánh dấu đã thanh toán đủ theo mốc xác nhận |
| CD-09 | Nghĩa vụ còn 1.200.000 VND nhận 1.300.000 VND | 1.200.000 được phân bổ; 100.000 theo dõi trả thừa/chưa phân bổ theo chính sách |
| CD-10 | Khách hàng chỉ cung cấp mã khách hàng và trả tiền trong khi có nhiều hóa đơn | Yêu cầu chọn hóa đơn hoặc áp dụng quy tắc phân bổ đã được ủy quyền |
| CD-11 | Khoản thu có số tiền trùng hóa đơn nhưng mã khách hàng sai | Không tự phân bổ theo số tiền; đưa vào xác minh/chờ xử lý |
| CD-12 | Một nghĩa vụ đã thanh toán đủ nhận thêm khoản thu | Không tăng số đã thanh toán của nghĩa vụ; phân loại trả thừa hoặc giao dịch cần tra soát |
| CD-13 | Cùng một hóa đơn được thanh toán nhiều đợt | Tổng các khoản phân bổ không vượt nghĩa vụ, trừ phần trả thừa được theo dõi riêng |
| CD-14 | Người trả khác chủ thể khách hàng đứng tên hóa đơn | Lưu riêng người trả và người có nghĩa vụ; không tự đổi chủ hợp đồng |
| CD-15 | Khách hàng thanh toán 1.200.000 VND, phí 5.000 VND thu riêng | Ghi nợ nguồn 1.205.000; phân bổ nghĩa vụ 1.200.000; phí hạch toán riêng |
| CD-16 | Phí bị khấu trừ từ khoản thu chuyển cho đơn vị thu hộ | Số thực phân bổ được xác định theo hợp đồng; thể hiện phần nghĩa vụ còn thiếu nếu có |
| CD-17 | Khoản thu đã nhận nhưng mã nghĩa vụ không hợp lệ | Ghi nhận ở tài khoản chờ/chưa phân bổ; không ghi giảm công nợ tùy tiện |
| CD-18 | Xác minh được khoản chờ thuộc nghĩa vụ hợp lệ | Chuyển phân bổ theo mã nghĩa vụ; lưu mã giao dịch gốc và lịch sử |
| CD-19 | Đơn vị thu hộ điều chỉnh giảm nghĩa vụ sau khi đã thu một phần | Tính lại số còn phải thu; xử lý phần thừa theo quy tắc điều chỉnh/hoàn |
| CD-20 | Nghĩa vụ bị hủy sau khi ngân hàng đã nhận tiền | Chỉ hoàn/bù trừ theo yêu cầu hợp lệ và xác minh người nhận hoàn |
| CD-21 | Hai nghĩa vụ riêng cùng khách hàng, mỗi khoản 700.000 và 900.000 VND | Thu và phân bổ riêng; tổng 1.600.000 nếu đủ điều kiện |
| CD-22 | Cùng mã giao dịch thu được gửi lại sau timeout với cùng nội dung | Trả trạng thái gốc; không ghi nợ hoặc phân bổ thêm lần hai |
| CD-23 | Cùng mã giao dịch nhưng thay mã hóa đơn hoặc mã nghĩa vụ | Báo xung đột; không ghi đè phân bổ gốc |
| CD-24 | Hai giao dịch có mã riêng cùng thanh toán hai hóa đơn của một khách hàng | Xử lý độc lập; không loại trùng theo mã khách hàng |
| CD-25 | Một nghĩa vụ được trả ba lần 300.000, 200.000 và 500.000 VND | Cập nhật số còn lại lần lượt 700.000, 500.000 và 0 |
| CD-26 | Chi hộ hai hóa đơn 15 triệu VND cho cùng người hưởng với hai mã riêng | Có thể chi tổng 30 triệu nếu đủ số dư, hạn mức và phê duyệt |
| CD-27 | Một lệnh chi bị timeout sau khi ghi nợ, được gửi lại cùng mã | Trả trạng thái gốc; không ghi nợ nguồn hoặc chi tiền lần hai |
| CD-28 | Lô chi có 200 dòng, 198 thành công, một sai tài khoản, một chưa rõ | Báo cáo đúng từng nhóm; không đánh dấu cả lô thành công |
| CD-29 | Tổng tiền lô khác tổng các dòng | Từ chối/chờ xác minh theo quy tắc; không tự sửa tổng |
| CD-30 | Hai lệnh chi độc lập cùng trừ tài khoản nguồn | Tính tổng giữ chỗ/ghi nợ và hạn mức; không dùng chung số dư cũ |
| CD-31 | Lệnh chi bị ngân hàng hưởng trả lại và tiền đã quay về | Ghi Có lại nguồn theo số tiền thực nhận; liên kết với lệnh gốc |
| CD-32 | Đối soát nghĩa vụ đầu kỳ 1.200.000, điều chỉnh giảm 100.000, đã phân bổ 500.000 | Số còn phải thu 600.000 VND; khoản chưa phân bổ được theo dõi riêng |
| CD-33 | Đối soát ngân hàng và đơn vị thu hộ theo mã khách hàng/hóa đơn/nghĩa vụ | Xác định được từng khoản khớp, thiếu, thừa và chưa rõ |
| CD-34 | Tải cao với nhiều giao dịch trên cùng nghĩa vụ | Không phân bổ vượt số còn phải trả ngoài chính sách; p95/p99 đạt SLA |
| CD-35 | Giao dịch thu/chi chưa rõ kết quả cuối ngày | Có mã giao dịch, mã nghĩa vụ, số tiền, trạng thái, chủ sở hữu và hạn xử lý |
| CD-36 | Hoàn khoản thu thừa 100.000 VND đã xác minh | Có căn cứ, phê duyệt và bút toán giảm khoản phải hoàn/tăng tiền gửi người trả |

### Những lỗi nghiệp vụ cần tránh

- Dùng mã khách hàng thay cho mã hóa đơn hoặc mã nghĩa vụ.
- Coi mã hóa đơn là duy nhất toàn ngân hàng khi phạm vi thực tế chỉ duy nhất trong một đối tác.
- Gộp nhiều hóa đơn của một khách hàng thành một nghĩa vụ không có căn cứ.
- Đánh dấu toàn bộ hóa đơn đã trả khi khách hàng mới trả một phần.
- Tự phân bổ khoản thu vào hóa đơn cũ nhất khi chưa có thỏa thuận.
- Coi tiền đã nhận là tiền đã được phân bổ và quyết toán cho đơn vị thu hộ.
- Tự chuyển khoản trả thừa sang nghĩa vụ khác hoặc khách hàng khác.
- Coi một khoản chi theo lô thành công chỉ vì tệp đã được tiếp nhận.
- Gửi lại cùng giao dịch sau timeout làm ghi nợ/chi tiền hai lần.
- Loại bỏ hai nghĩa vụ hợp lệ vì cùng khách hàng, cùng người hưởng hoặc cùng số tiền.
- Hoàn tiền khi chưa xác minh người trả, tiền đã quay về hoặc quyền phê duyệt.
- Đánh giá tải cao chỉ bằng tốc độ mà không kiểm tra số dư, công nợ, phân bổ và clearing.

Một khoản thu/chi chỉ được đối soát đầy đủ khi ngân hàng nối được mã khách hàng với hóa đơn, mã nghĩa vụ, mã giao dịch và bút toán tương ứng. Số tiền đã nhận/đã chi, số còn phải thu/phải chi, khoản chưa phân bổ, phí và tiền hoàn phải được giải thích riêng. Nhờ đó, ngân hàng tránh ghi nhận nhầm công nợ, thu trùng một nghĩa vụ hoặc bỏ sót các nghĩa vụ độc lập hợp lệ của cùng một khách hàng.
