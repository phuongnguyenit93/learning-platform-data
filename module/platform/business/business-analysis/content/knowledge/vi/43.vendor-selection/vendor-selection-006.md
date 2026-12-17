# Lập RFQ với cùng đơn vị tính, số lượng, kỳ giá và giả định chi phí

## 1. Mục tiêu: so sánh cùng một gói mua sắm

RFQ (*Request for Quotation*, yêu cầu báo giá) giúp bên mua nhận được những con số có thể đặt cạnh nhau. Hai báo giá đều ghi “100 tài khoản CRM” chưa chắc đã cùng phạm vi: một bên tính theo tháng, một bên tính theo năm; một bên gồm di chuyển dữ liệu và hỗ trợ, bên còn lại thu riêng. Chọn con số nhỏ hơn khi chưa chuẩn hóa có thể dẫn đến chọn một gói thiếu việc phải làm.

Sau bài này, bạn có thể:

- Chuyển phạm vi nghiệp vụ thành các dòng chi phí có đơn vị, số lượng và kỳ tính rõ ràng.
- Lập mẫu RFQ dùng chung cho nhiều nhà cung cấp.
- Tách giá chào, khoản đã gồm, khoản loại trừ và khoản còn chưa rõ.
- Tính tổng chi phí ba năm mà không bỏ sót hoặc tính trùng.
- Ghi nhận điều kiện đủ tư cách độc lập với kết quả tính giá.

Trong công việc Business Analysis, BA bảo đảm báo giá bao phủ đúng yêu cầu và tiêu chí nghiệm thu. Bộ phận mua hàng quản lý việc phát hành RFQ, tiếp nhận chào giá và hợp đồng. Hội đồng chốt lựa chọn. Bài học này hướng dẫn chuẩn bị hồ sơ giả lập, không phải thực hiện liên hệ mua sắm.

## 2. RFQ đứng ở đâu trong hồ sơ lựa chọn?

| Hồ sơ | Câu hỏi chính | Đầu ra liên quan đến giá |
|---|---|---|
| RFI, yêu cầu cung cấp thông tin | Nhà cung cấp có năng lực gì, phụ thuộc vào điều gì? | Làm rõ mô hình cấp phép, giới hạn và các yếu tố có thể phát sinh phí. |
| RFP, yêu cầu đề xuất | Nhà cung cấp đáp ứng yêu cầu bằng cách nào? | Xác định hạng mục sẵn có, cấu hình, tùy chỉnh hoặc chưa đáp ứng. |
| RFQ, yêu cầu báo giá | Cùng phạm vi đó có giá bao nhiêu và theo điều kiện nào? | Bảng giá đủ đơn vị, số lượng, thời hạn, giả định và khoản loại trừ. |

RFQ không thay bằng chứng đáp ứng yêu cầu. Một báo giá rẻ không làm cho một chức năng “sẽ có” trở thành chức năng đã được chứng minh. Ngược lại, một demo tốt cũng không cho biết phí di chuyển hoặc phí rời hệ thống đã nằm trong giá hay chưa.

Ba hồ sơ phải liên kết bằng cùng mã yêu cầu và cùng phiên bản phạm vi. Ví dụ, nếu RFP yêu cầu xuất cả lịch sử gộp khách hàng khi kết thúc hợp đồng, RFQ phải bao phủ công việc đó, không chỉ ghi chung “xuất danh sách khách hàng”.

## 3. Khóa cơ sở so sánh trước khi hỏi giá

Một cơ sở báo giá tốt trả lời được sáu câu hỏi.

| Câu hỏi | Nội dung cần khóa | Sai lệch nếu không khóa |
|---|---|---|
| Mua cho ai? | Tổng số tài khoản, loại tài khoản, phạm vi chi nhánh | Nhầm 100 tài khoản toàn doanh nghiệp thành 100 tài khoản mỗi chi nhánh. |
| Mua chức năng gì? | Phiên bản sản phẩm và các yêu cầu bắt buộc | Một bên báo gói thấp hơn, thiếu quyền truy cập hoặc chức năng cần mua thêm. |
| Mua theo đơn vị nào? | Tài khoản-tháng, gói-năm, lần di chuyển, lần xuất dữ liệu | Cộng các giá đơn vị khác nhau như thể chúng tương đương. |
| Mua trong bao lâu? | Thời hạn dịch vụ và số kỳ phải trả | Nhầm giá một năm thành giá cả ba năm. |
| Giá bao gồm gì? | Triển khai, di chuyển, hỗ trợ, bàn giao, thuế | Giá thấp ban đầu nhưng thiếu các khoản bắt buộc. |
| Giá dựa trên giả định nào? | Quy mô dữ liệu, tăng trưởng, giới hạn sử dụng, điều chỉnh giá | Giá chỉ đúng ở quy mô hoặc điều kiện khác với nhu cầu. |

### Đơn vị tiền tệ khác đơn vị tính phí

Cần phân biệt hai loại đơn vị:

- **Đơn vị tiền tệ:** đồng Việt Nam, triệu đồng; có hay chưa có thuế.
- **Đơn vị tính phí:** một tài khoản trong một tháng, một gói hỗ trợ trong một năm, một lần di chuyển dữ liệu.

Trong bài thực hành, mọi giá trị chi phí đều là **triệu đồng, chưa thuế**. Số 36 ở cột “Mỗi năm” là 36 triệu đồng cho một năm, không phải 36 triệu đồng cho một tài khoản hay cho cả ba năm.

### Kỳ giá khác kỳ thanh toán

Giá có thể được xác định theo năm nhưng thanh toán đầu năm hoặc chia theo quý. Tổng chi phí và lịch thanh toán là hai thông tin khác nhau.

Ví dụ, 36 triệu đồng/năm trong ba năm tạo ra 108 triệu đồng chi phí định kỳ nếu giá không thay đổi. Việc thanh toán theo quý không làm tổng đó thành một con số khác, trừ khi có điều kiện phí hoặc chiết khấu riêng. Bài giả lập này không áp dụng chiết khấu.

Cũng phải tách **thời hạn dịch vụ** với **hiệu lực báo giá**. Báo giá cho 36 tháng dịch vụ có thể chỉ còn hiệu lực đến một ngày cụ thể. Nhà cung cấp phải ghi cả hai; không tự suy hiệu lực từ độ dài hợp đồng.

## 4. Chuyển yêu cầu thành bảng RFQ dùng chung

### 4.1. Mô tả gói mua sắm ở đầu RFQ

Một đoạn phạm vi ngắn cần đủ để người báo giá không tự chọn một cơ sở khác:

> Báo giá CRM cho tổng cộng 100 tài khoản tại hai chi nhánh Bắc và Nam trong 36 tháng, với quy mô ban đầu 50.000 hồ sơ. Phạm vi gồm triển khai cần thiết để đáp ứng M1–M3, một lần di chuyển dữ liệu, hỗ trợ trong thời hạn dịch vụ và xuất, bàn giao đầy đủ dữ liệu khi kết thúc. Vui lòng ghi rõ phiên bản sản phẩm, khoản đã bao gồm, khoản loại trừ, phụ thuộc và giới hạn.

Nếu loại tài khoản hoặc mô hình tính phí chưa rõ, RFQ cần yêu cầu nhà cung cấp nêu cách ánh xạ 100 người dùng sang gói chào. Không tự coi “100 người dùng đồng thời” và “100 tài khoản định danh” là cùng một sản phẩm.

Trong tình huống CRM, M1–M3 là ba nhóm yêu cầu bắt buộc:

| Mã | Kết quả cần được bao phủ trong giá |
|---|---|
| M1 | Nhân viên xem, tìm kiếm và xuất dữ liệu đúng chi nhánh; quản lý vùng xem được cả hai chi nhánh. |
| M2 | Gộp hồ sơ theo thẩm quyền, tách vai trò đề nghị và duyệt, giữ tương tác và nhật ký, kể cả lần từ chối. |
| M3 | Xuất và nhập thử được dữ liệu khi kết thúc hợp đồng, giữ khóa cũ, tương tác, lịch sử gộp và phê duyệt. |

Mỗi bên phải nêu việc đáp ứng từng mã là sẵn có, cấu hình, tùy chỉnh hay chưa đáp ứng. Nếu có công việc cấu hình hoặc tùy chỉnh bắt buộc, phải chỉ ra dòng phí tương ứng hoặc xác nhận đã nằm trong gói.

### 4.2. Thiết kế dòng giá sao cho không trùng

Mẫu dưới đây là khung yêu cầu trả lời, không phải bảng phân bổ chi phí đã biết của A, B, C.

| Mã phí | Hạng mục | Đơn vị tham chiếu | Số lượng/kỳ | Quy tắc phản hồi |
|---|---|---|---|---|
| P01 | Quyền sử dụng CRM cho toàn bộ người dùng | Tài khoản-tháng | 100 × 36 = 3.600 | Ghi đơn giá, gói sản phẩm và giới hạn. Nếu bán theo gói, ghi giá gói và quy mô được bao phủ. |
| P02 | Thiết lập, cấu hình và công việc bắt buộc để đạt M1–M3 | Gói triển khai | 1 | Tách việc có phí; nếu đã gồm trong dòng khác, dẫn chiếu dòng đó. |
| P03 | Di chuyển dữ liệu ban đầu | Lần di chuyển | 1 | Bao phủ 50.000 hồ sơ; ghi dữ liệu kèm theo, trách nhiệm chuẩn bị và cách nghiệm thu. |
| P04 | Hỗ trợ trong ba năm | Gói-năm | 3 | Nêu mức hỗ trợ, giới hạn, thời gian phục vụ và vị trí đã tính phí. |
| P05 | Xuất, bàn giao dữ liệu khi kết thúc | Lần bàn giao | 1 | Bao phủ M3; phân biệt phí xuất, phí hỗ trợ và điều kiện thực hiện. |
| P06 | Các khoản bắt buộc khác | Đơn vị cụ thể | Theo giải trình | Không chỉ ghi “theo thực tế”; nêu công thức, mức phí và yếu tố làm phát sinh. |

Nếu nhà cung cấp báo một gói năm đã gồm quyền sử dụng và hỗ trợ, không cộng thêm P04 một lần nữa. Có thể chấp nhận bảng giá gốc theo gói, nhưng bảng quy đổi phải cho thấy gói đó bao phủ đủ 100 tài khoản và 36 tháng.

Các hạng mục tùy chọn phải để riêng, không tự cộng vào phương án cơ sở hoặc dùng chúng để bù cho một yêu cầu bắt buộc đang thiếu.

### 4.3. Quy định cách ghi giá trị

Không để một ô trống mang nhiều nghĩa. Dùng những cách ghi rõ ràng:

| Cách ghi | Ý nghĩa khi tổng hợp |
|---|---|
| 0, xác nhận không thu phí | Đưa giá trị 0 vào phép tính trong phạm vi đã xác nhận. |
| Đã gồm trong P01 | Không cộng thêm; phải kiểm tra phạm vi P01 thực sự bao phủ hạng mục. |
| Không áp dụng, kèm lý do | Kiểm tra lý do phù hợp với yêu cầu trước khi loại khỏi tổng. |
| Chưa báo giá | Chưa đủ dữ liệu để coi tổng là đầy đủ. |
| Loại trừ khỏi chào giá | Nếu là việc bắt buộc, cần làm rõ hoặc đánh dấu báo giá chưa cùng phạm vi. |

Một khoản rời hệ thống bằng 0 vẫn có thể hợp lệ. Tuy nhiên, “không có dòng phí” không đồng nghĩa “phí bằng 0”. Phải yêu cầu xác nhận.

## 5. Ghi giả định và ngoại lệ thành thông tin kiểm tra được

Các giả định không nên nằm rải rác trong thư trao đổi. Đặt chúng vào một bảng chung của RFQ.

| Chủ đề | Cơ sở dùng trong bài giả lập | Điều phải làm rõ trong báo giá |
|---|---|---|
| Người dùng | Tổng cộng 100 người dùng, không phải mỗi chi nhánh 100 | Loại giấy phép, giới hạn, tài khoản quản trị có nằm trong số lượng không. |
| Dữ liệu | 50.000 hồ sơ ban đầu | Định nghĩa hồ sơ, dữ liệu liên quan và giới hạn lưu trữ. |
| Thời gian | 36 tháng, tương đương ba năm | Ngày bắt đầu dịch vụ, các kỳ tính phí và điều kiện gia hạn. |
| Phí ban đầu | Tính một lần | Bao gồm những công việc nào, có còn việc bắt buộc thu riêng không. |
| Phí mỗi năm | Áp dụng cho từng năm trong cả ba năm theo bảng giả lập | Đơn giá có cố định không; nếu không, công thức thay đổi là gì. |
| Rời hệ thống | Tính một lần khi kết thúc trong mô hình chi phí | Định dạng, nội dung bàn giao, thời hạn và trách nhiệm nhập thử. |
| Thuế | Tổng so sánh chưa thuế | Thuế ghi riêng; chưa thuế không có nghĩa là không phát sinh thuế. |
| Chiết khấu | Không chiết khấu | Không tự áp ưu đãi thanh toán hoặc quy đổi giá trị hiện tại. |

Không có dữ kiện tăng trưởng người dùng, tăng dữ liệu hay phí vượt ngưỡng thì không tự thêm chúng vào kết quả của bài. Trong mua sắm thực tế, có thể yêu cầu báo giá bổ sung cho một kịch bản tăng trưởng, nhưng phải đặt tên và tách khỏi phương án cơ sở.

### Một cam kết cần cả chi phí lẫn cách đo

Ví dụ điều kiện giả lập cho M3:

> Bàn giao đầy đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất.

RFQ cần hỏi phí nào bao phủ cam kết này. RFP và tiêu chí nghiệm thu cần mô tả dữ liệu đủ là gì và cách kiểm tra. Bằng chứng đo gồm thời điểm xác nhận yêu cầu, thời điểm bàn giao và biên bản nhập thử do chủ dữ liệu xác nhận.

Không tự thay “kể từ khi xác nhận” bằng “kể từ khi gửi yêu cầu”. Nếu muốn tránh khoảng chờ xác nhận chưa được kiểm soát, nêu đó là điểm cần làm rõ. Cũng không coi việc tải xuống được một tệp là đã đáp ứng M3 nếu chưa kiểm tra khóa cũ và các lịch sử phải bàn giao.

## 6. Chuẩn hóa báo giá mà không sửa ý nghĩa báo giá

Quy trình tổng hợp có thể thực hiện theo sáu bước:

1. **Lưu giá chào gốc:** giữ số tiền, đơn vị, phiên bản và ghi chú của nhà cung cấp.
2. **Kiểm tra phạm vi:** đánh dấu thiếu tài khoản, thời gian, dữ liệu hoặc yêu cầu M1–M3.
3. **Quy đổi đơn vị:** đưa về cùng đồng tiền, quy mô và thời hạn.
4. **Gộp đúng loại phí:** phí một lần, phí định kỳ và phí rời hệ thống.
5. **Ghi ngoại lệ:** không tự điền 0 cho khoản chưa rõ, không tự định giá công việc thiếu.
6. **Xác nhận qua làm rõ:** cập nhật bảng so sánh khi có câu trả lời chính thức, giữ dấu vết thay đổi.

### Ví dụ quy đổi kỳ giá

Giả sử một dòng giá được xác nhận là 30.000 đồng/tài khoản/tháng cho đúng 100 tài khoản:

```text
30.000 × 100 = 3.000.000 đồng/tháng cho toàn bộ người dùng
3.000.000 × 12 = 36.000.000 đồng/năm
3.000.000 × 36 = 108.000.000 đồng cho 36 tháng
```

Dòng này tương đương 108 triệu đồng chi phí định kỳ ba năm. Nó chưa tự bao gồm phí ban đầu hoặc phí rời hệ thống. Nếu báo giá đã ghi 36 triệu đồng/năm cho toàn bộ 100 tài khoản, không nhân thêm 100 một lần nữa.

Nếu giá năm sau thay đổi, phải tính riêng từng năm. Nếu một hạng mục được thu ở đầu kỳ và cũng xuất hiện trong gói năm, phải kiểm tra trùng phí trước khi cộng.

### Công thức tổng chi phí theo phạm vi bài

Khi phí năm không đổi và các nhóm phí không trùng nhau:

```text
Chi phí 3 năm, chưa thuế
= Phí ban đầu + 3 × Phí mỗi năm + Phí rời hệ thống
```

Trong một RFQ thực tế có thêm khoản bắt buộc đã xác định, cộng khoản đó đúng số kỳ của nó. Nếu còn khoản bắt buộc chưa có giá, ghi tổng hiện tại là “tạm tính, chưa đủ phạm vi”, không trình bày như tổng đầy đủ.

## 7. Mẫu RFQ ngắn có thể sử dụng

> **RFQ-CRM-[phiên bản] — Yêu cầu báo giá CRM cho hai chi nhánh**
>
> **Cơ sở chung:** tổng cộng 100 tài khoản, hai chi nhánh Bắc và Nam, 50.000 hồ sơ ban đầu, thời hạn 36 tháng. Bao gồm một lần di chuyển dữ liệu, hỗ trợ và xuất, bàn giao toàn bộ dữ liệu khi kết thúc.
>
> **Phạm vi bắt buộc:** trả lời theo M1, M2, M3; ghi rõ phiên bản, sẵn có/cấu hình/tùy chỉnh/chưa đáp ứng, phụ thuộc và dòng phí liên quan.
>
> **Bảng giá:** cung cấp phí một lần, phí định kỳ từng năm, phí rời hệ thống và khoản bắt buộc khác. Mỗi dòng ghi đơn vị tiền tệ, đơn vị tính phí, số lượng, số kỳ, đơn giá, thành tiền và khoản đã gồm.
>
> **Điều kiện:** tách thuế; nêu hiệu lực báo giá, điều kiện thanh toán, điều chỉnh giá, giới hạn sử dụng, khoản loại trừ và trách nhiệm bên mua. Không để trống các hạng mục bắt buộc.
>
> **Phương án cơ sở:** dùng cùng phạm vi 100 tài khoản trong ba năm. Đặt tùy chọn hoặc đề xuất khác ở phần riêng, không thay thế giá phương án cơ sở.
>
> **Làm rõ:** gửi câu hỏi theo mã RFQ và mã yêu cầu. Bộ phận mua hàng phát hành cùng một phiên bản giải đáp về phạm vi chung cho cả ba bên.
>
> **Thông tin hồ sơ:** điền ngày phát hành, hạn phản hồi và đầu mối mua hàng trước khi phát hành.

Mẫu này chỉ là hồ sơ học tập. Không tự đặt ngày hoặc tuyên bố đã gửi cho nhà cung cấp khi chưa có dữ kiện đó.

### Nhật ký làm rõ

| Mã câu hỏi | Nội dung | Kết luận cần ghi | Ảnh hưởng cần kiểm tra |
|---|---|---|---|
| Q01 | 100 tài khoản là tổng hai chi nhánh hay từng chi nhánh? | Tổng hai chi nhánh. | Số lượng P01, giới hạn giấy phép. |
| Q02 | Phí hỗ trợ đã nằm trong phí năm chưa? | Chờ từng bên xác nhận và dẫn dòng phí. | Có tính trùng hoặc bỏ sót P04 không. |
| Q03 | Phí rời hệ thống bao phủ dữ liệu nào? | Đối chiếu đúng M3, yêu cầu câu trả lời rõ. | Có báo giá bổ sung cho lịch sử gộp, phê duyệt không. |
| Q04 | Giá cho năm hai, năm ba có đổi không? | Chờ xác nhận điều kiện giá. | Có thể dùng cùng một phí năm cho cả ba năm không. |

Bản giải đáp phạm vi chung phải được phát hành cùng phiên bản cho cả ba bên. Câu trả lời riêng về giá của một bên vẫn được giữ trong hồ sơ của bên đó; không phát tán báo giá riêng như một phần giải đáp chung. Khi phạm vi thay đổi, lưu phiên bản mới và yêu cầu các bên cập nhật giá trên cùng cơ sở.

## 8. Thực hành: hoàn thiện RFQ cho ba hồ sơ CRM

### 8.1. Đề bài

Một doanh nghiệp tư nhân mua CRM cho hai chi nhánh với tổng cộng 100 người dùng và 50.000 hồ sơ. BA chuẩn bị yêu cầu và bằng chứng; mua hàng quản lý chào giá, hợp đồng; hội đồng quyết định. Đây là đợt mua sắm độc lập với bài Fit-Gap so sánh hai phương án CRM ở chương 25.

Ba bên cùng được yêu cầu đáp ứng M1–M3 như mô tả ở phần 4. Mỗi bên phải báo giá 36 tháng, gồm di chuyển dữ liệu, hỗ trợ và bàn giao khi kết thúc.

Dữ liệu chi phí giả lập dưới đây đã được cung cấp theo **triệu đồng, chưa thuế, không chiết khấu**. Phí mỗi năm được áp dụng cho từng năm trong ba năm.

| Bên | Phí ban đầu | Phí mỗi năm | Phí rời hệ thống | Trạng thái yêu cầu bắt buộc |
|---|---:|---:|---:|---|
| A | 90 | 36 | 12 | Đạt cả M1–M3. |
| B | 45 | 42 | 0 | M2 mới có cam kết; tại lần demo đang xét chỉ đưa slide mô tả M2. |
| C | 60 | 40 | 0 | Đạt cả M1–M3. |

Chỉ bên đã đạt cả M1–M3 mới được đưa vào nhóm xếp hạng lựa chọn. Các số liệu ở đây là phí gộp; chưa có cơ sở tách phí ban đầu thành từng khoản triển khai và di chuyển.

### 8.2. Yêu cầu thực hiện

1. Viết phần phạm vi và bảng giả định chung của RFQ. Chỉ rõ 100 là tổng hai chi nhánh và kỳ dịch vụ là 36 tháng.
2. Tạo bảng yêu cầu báo giá có đơn vị, số lượng, số kỳ, thuế, hiệu lực và khoản loại trừ.
3. Viết ba câu hỏi làm rõ để tránh thiếu hoặc trùng chi phí. Ít nhất một câu liên quan đến hỗ trợ hoặc bàn giao M3.
4. Tính phí định kỳ ba năm và tổng chi phí của A, B, C. Không tự phân bổ các phí gộp thành khoản nhỏ.
5. Lập hai cột riêng: “Tổng chi phí theo dữ liệu” và “Đủ điều kiện xếp hạng”. Giải thích vì sao không thể chọn chỉ theo giá thấp nhất trong cả ba bên.
6. Đánh dấu các thông tin RFQ chưa được đề bài cung cấp, chẳng hạn hiệu lực báo giá và thuế cụ thể, thay vì tự điền dữ kiện.

Đầu ra của bài này là dự thảo RFQ, nhật ký làm rõ và bảng chi phí chuẩn hóa. Không cần tính điểm kỹ thuật hay thay trọng số lựa chọn trong bài lập RFQ.

## 9. Tự đối chiếu

### 9.1. Phép tính đúng

| Bên | Phí ban đầu | Phí định kỳ ba năm | Phí rời hệ thống | Tổng ba năm, chưa thuế | Đủ điều kiện xếp hạng hiện tại? |
|---|---:|---:|---:|---:|---|
| A | 90 | 3 × 36 = 108 | 12 | **210** | Có. |
| B | 45 | 3 × 42 = 126 | 0 | **171** | Không; M2 chưa được chứng minh đạt. |
| C | 60 | 3 × 40 = 120 | 0 | **180** | Có. |

Các tổng trên là kết quả đúng của mô hình chi phí giả lập. Trong hồ sơ mua sắm thực tế, vẫn cần các xác nhận về phạm vi và điều kiện trước khi coi giá chào là đầy đủ, có hiệu lực.

B có tổng thấp nhất trong ba hồ sơ nhưng không đủ điều kiện xếp hạng tại vòng hiện tại. Slide và cam kết M2 không thay thế kết quả demo. Có thể giữ B trong bảng đối soát giá để không mất dữ kiện, nhưng phải tách khỏi nhóm đủ điều kiện.

Trong nhóm hợp lệ A và C, C có tổng chi phí thấp hơn A 30 triệu đồng. Đây là **kết luận về chi phí**, chưa phải phép chấm điểm tổng hợp. Nếu tiến hành lựa chọn, hội đồng phải áp dụng đúng tiêu chí và trọng số đã công bố, không đổi trọng số để hợp thức hóa bên mong muốn.

### 9.2. Những điểm một RFQ đạt phải thể hiện

- 100 tài khoản cho toàn doanh nghiệp, không nhân đôi theo chi nhánh.
- Phí năm nhân ba; phí ban đầu và phí rời hệ thống mỗi khoản chỉ tính một lần.
- Phí 0 được ghi rõ, không đánh đồng với phí chưa báo.
- Hỗ trợ, di chuyển và bàn giao được chỉ ra là đã gồm hoặc được báo giá riêng, không bỏ sót và không cộng hai lần.
- Báo giá gắn với phiên bản và phạm vi M1–M3; khoản tùy chỉnh bắt buộc không nằm ngoài tổng mà không có cảnh báo.
- Tổng chưa thuế được ghi đúng nhãn; hiệu lực, thanh toán và khoản loại trừ chưa biết được đánh dấu cần bổ sung.
- B bị loại khỏi nhóm xếp hạng hiện tại vì thiếu bằng chứng bắt buộc, không vì một đánh giá chủ quan về giá.
- Không dùng chi phí hoặc hồ sơ của bài Fit-Gap để lấp chỗ trống cho ba hồ sơ này.

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Cộng phí ban đầu với phí năm rồi gọi là tổng hợp đồng | Bỏ hai năm chi phí định kỳ | Viết công thức và số kỳ trên từng dòng. |
| Nhân giá gói năm cho toàn bộ người dùng thêm 100 lần | Phóng đại chi phí | Ghi rõ đơn vị gói-năm hay tài khoản-năm trước khi nhân. |
| Một bên gồm hỗ trợ, bên khác chưa báo mà vẫn so tổng | So hai phạm vi khác nhau | Làm rõ giá hỗ trợ; đánh dấu tổng chưa đầy đủ nếu còn thiếu. |
| Tự thêm thuế suất hoặc chiết khấu | Thay giả định đề bài, tạo tổng không có căn cứ | Giữ tổng chưa thuế, không chiết khấu; yêu cầu bổ sung thuế riêng. |
| Xem xuất dữ liệu là hạng mục miễn phí mặc định | Bỏ chi phí và rủi ro rời hệ thống | Đưa M3 vào bảng giá và điều kiện bàn giao. |
| Cho hồ sơ chưa đạt yêu cầu bắt buộc tham gia xếp hạng vì rẻ | Giá che khuất thiếu hụt chức năng | Tách kiểm tra điều kiện khỏi tổng hợp giá và chấm điểm. |
| Sửa cơ sở giá sau khi chỉ một bên nhận được giải thích | Các bên không còn chào cùng phạm vi | Phát cùng phiên bản làm rõ, lưu dấu vết và cập nhật lại báo giá. |

## 11. Checklist trước khi chuyển cho mua hàng

- [ ] Phạm vi, phiên bản sản phẩm và M1–M3 được dẫn chiếu nhất quán.
- [ ] Đồng tiền, đơn vị tính phí, số lượng và số kỳ đều rõ.
- [ ] Phương án cơ sở là 100 tài khoản, 50.000 hồ sơ, 36 tháng.
- [ ] Triển khai, di chuyển, hỗ trợ và rời hệ thống đều có vị trí trong giá.
- [ ] Không có ô trống bị hiểu thành 0; khoản đã gồm có dẫn chiếu.
- [ ] Thuế, hiệu lực, thanh toán và điều chỉnh giá được yêu cầu tách rõ.
- [ ] Giả định, ngoại lệ và khoản chưa rõ được ghi thành danh sách.
- [ ] Bảng quy đổi giữ được dấu vết từ giá chào gốc đến tổng ba năm.
- [ ] Nhóm đủ điều kiện được xác định trước khi xếp hạng.
- [ ] Cùng phiên bản RFQ và giải đáp phạm vi chung được dùng cho mọi bên.

**Điểm cốt lõi:** RFQ tốt không chỉ hỏi “giá bao nhiêu”, mà buộc mọi bên trả lời giá cho cùng một phạm vi, cùng số lượng và cùng thời hạn. BA tạo sự nhất quán đó bằng yêu cầu có mã, giả định rõ và bảng chi phí truy ngược được.

