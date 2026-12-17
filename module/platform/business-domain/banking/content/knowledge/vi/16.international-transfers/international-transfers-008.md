# Sửa chỉ dẫn khi lệnh đã được gửi ra bên ngoài

Khi lệnh chuyển tiền quốc tế đã được ngân hàng gửi ra mạng thanh toán hoặc chuyển đến ngân hàng trung gian, ngân hàng gửi không còn toàn quyền sửa nội dung như lúc lệnh còn ở trạng thái nháp. Thông tin đã được truyền cho một tổ chức khác và có thể đã được dùng để kiểm tra tuân thủ, định tuyến, quyết toán hoặc ghi có người thụ hưởng. Vì vậy, yêu cầu sửa sau khi gửi phải được xử lý như một nghiệp vụ riêng, có liên kết với lệnh gốc và phụ thuộc trạng thái thực tế của khoản thanh toán.

“Sửa chỉ dẫn” có thể là sửa lỗi thông tin không làm thay đổi nghĩa vụ thanh toán, đề nghị ngân hàng tiếp theo cập nhật một trường, yêu cầu hủy/thu hồi lệnh, hoặc xử lý hoàn trả rồi phát hành lệnh mới. Các cách này không tương đương. Một yêu cầu amendment chỉ là đề nghị thay đổi; nó không chứng minh ngân hàng trung gian hoặc ngân hàng thụ hưởng đã chấp nhận thay đổi. Nếu tiền đã được ghi có cho người thụ hưởng, ngân hàng gửi không được tự ý ghi nợ lại tài khoản người nhận hoặc coi khoản tiền đã chuyển là tự động quay về.

## 1. Phân biệt sửa trước gửi, sửa sau gửi, hủy và thu hồi

| Nghiệp vụ | Thời điểm | Bản chất và kết quả |
|---|---|---|
| Sửa lệnh nội bộ trước khi gửi | Lệnh còn nháp/chờ duyệt hoặc chưa phát ra ngoài. | Ngân hàng có thể cập nhật nội dung theo quyền; nếu sửa trường quan trọng, cần phê duyệt lại và kiểm tra lại số dư/hạn mức. |
| Sửa chữa (repair) | Lệnh bị giữ hoặc trả về do thiếu/sai dữ liệu, chưa hoàn tất xử lý theo tuyến. | Bổ sung/sửa thông tin để lệnh có thể tiếp tục; phải xác định lệnh đang ở ngân hàng nào và trường nào được phép sửa. |
| Yêu cầu sửa chỉ dẫn (amendment request) | Lệnh đã gửi đến ngân hàng trung gian hoặc ngân hàng nhận. | Ngân hàng gửi đề nghị các bên tiếp theo cập nhật một hoặc nhiều trường; chỉ có hiệu lực khi được chấp nhận và xử lý thành công. |
| Yêu cầu hủy/thu hồi (cancellation/recall) | Lệnh đã gửi nhưng người chuyển muốn dừng hoặc lấy lại tiền. | Đề nghị dừng xử lý hoặc thu hồi; khả năng thành công phụ thuộc trạng thái và sự đồng ý của ngân hàng nhận/người thụ hưởng khi cần. |
| Hoàn trả (return) | Khoản thanh toán bị ngân hàng nhận hoặc bên xử lý trả lại. | Tiền được chuyển ngược theo luồng hoàn trả; số tiền hoàn có thể khác do phí/tỷ giá và phải đối chiếu với lệnh gốc. |
| Phát hành lệnh mới | Lệnh gốc đã bị hủy/từ chối/hoàn tất xử lý theo cách cho phép và khách hàng xác nhận ý định mới. | Tạo giao dịch mới với mã riêng; không ghi đè lệnh cũ hoặc làm mất lịch sử. |

Không dùng thao tác sửa lệnh nội bộ để thay đổi một chỉ dẫn đã gửi ra ngoài mà không có phản hồi từ ngân hàng tiếp theo. Không xem amendment là recall; cũng không xem recall là bằng chứng tiền đã được hoàn. Trạng thái của lệnh gốc và trạng thái yêu cầu sửa/thu hồi phải được theo dõi riêng nhưng liên kết với nhau.

## 2. Xác định trạng thái lệnh trước khi tiếp nhận yêu cầu sửa

Khả năng sửa phụ thuộc lệnh đang ở đâu trong chuỗi xử lý. Một trạng thái hiển thị ở ứng dụng có thể chậm hơn trạng thái thực tế của ngân hàng trung gian, vì vậy phải tra cứu trên nguồn dữ liệu có thẩm quyền.

| Trạng thái lệnh gốc | Ý nghĩa | Khả năng xử lý sửa chỉ dẫn |
|---|---|---|
| Đã tiếp nhận, chưa phê duyệt | Ngân hàng gửi mới nhận yêu cầu, chưa cho phép phát hành. | Có thể sửa nội bộ theo quyền; kiểm tra lại nội dung và phê duyệt. |
| Đã phê duyệt, chưa gửi | Lệnh đã được duyệt nhưng chưa phát ra ngoài. | Có thể sửa nếu quy trình cho phép; trường quan trọng phải được phê duyệt lại. |
| Đã ghi nợ, chưa gửi | Tài khoản khách hàng đã bị ghi nợ nhưng thông điệp chưa phát đi. | Có thể sửa hoặc hủy theo chính sách; phải xử lý số tiền/phí giữ và bút toán phù hợp. |
| Đã gửi ngân hàng trung gian | Thông điệp đã rời ngân hàng gửi. | Cần gửi yêu cầu sửa đến bên đang xử lý; chưa được coi là đã sửa. |
| Đang bù trừ/quyết toán | Lệnh đang được xử lý trong hệ thống thanh toán. | Có thể không còn sửa trực tiếp được; thường cần yêu cầu hủy/thu hồi hoặc chờ kết quả. |
| Đã quyết toán, chưa xác nhận ghi có | Nghĩa vụ liên ngân hàng có thể đã hoàn tất nhưng ngân hàng nhận chưa xác nhận ghi có. | Có thể gửi yêu cầu sửa/thu hồi nhưng không bảo đảm dừng được khoản thanh toán. |
| Đã ghi có người thụ hưởng | Ngân hàng nhận xác nhận tiền đã vào tài khoản người nhận. | Không thể đơn phương sửa chỉ dẫn gốc; thường cần người nhận/ngân hàng nhận đồng ý thu hồi hoặc hoàn trả. |
| Bị từ chối/chờ sửa | Một ngân hàng đã từ chối hoặc yêu cầu bổ sung. | Có thể sửa trong phạm vi lý do từ chối và quy tắc của bên đang giữ lệnh. |
| Đã trả lại/đã hoàn tất thu hồi | Tiền đã được trả về hoặc lệnh đã được thu hồi theo kết quả cuối. | Có thể lập lệnh mới sau khi đối chiếu tiền hoàn và khách hàng xác nhận. |
| Chưa rõ kết quả | Chưa có xác nhận cuối về trạng thái lệnh hoặc tiền. | Tra soát trước; không sửa thành lệnh mới hoặc ghi nợ lần nữa chỉ vì timeout. |

Trước khi sửa, cần xác định tối thiểu: mã lệnh nội bộ, tham chiếu ngân hàng gửi, UETR/End-to-End ID nếu có, ngân hàng đang giữ lệnh, trạng thái quyết toán, trạng thái ghi có, số tiền/đồng tiền và mọi yêu cầu amendment/recall đã gửi trước đó.

## 3. Phân loại trường thông tin được yêu cầu sửa

Không phải mọi trường đều có thể thay đổi sau khi gửi. Một số trường chỉ làm rõ thông tin, trong khi trường khác có thể làm thay đổi người nhận, nghĩa vụ thanh toán, tuyến thanh toán hoặc kiểm soát tuân thủ.

| Nhóm trường | Ví dụ | Mức ảnh hưởng và hướng xử lý |
|---|---|---|
| Diễn giải/nội dung thanh toán | Số hóa đơn, mã hợp đồng, mô tả mục đích. | Có thể là sửa thông tin tham chiếu, nhưng vẫn có thể ảnh hưởng kiểm tra tuân thủ hoặc đối chiếu người nhận; phải gửi đề nghị và chờ xác nhận. |
| Thông tin người chuyển | Tên, địa chỉ, thông tin định danh. | Có thể ảnh hưởng yêu cầu AML/KYC và quy định công bố thông tin; cần chứng từ và rà soát tuân thủ. |
| Thông tin người thụ hưởng | Tên, địa chỉ, số tài khoản/IBAN. | Có ảnh hưởng trực tiếp đến định danh người nhận và định tuyến; thay đổi tên nhỏ khác với thay đổi tài khoản hoặc thay người nhận. |
| Ngân hàng thụ hưởng | BIC, tên ngân hàng, chi nhánh. | Có thể làm thay đổi tuyến thanh toán; cần kiểm tra lại thông tin định tuyến và sàng lọc. |
| Ngân hàng trung gian/tài khoản đại lý | Intermediary BIC, correspondent account. | Ảnh hưởng đường đi tiền và quyết toán; chỉ thay đổi theo xác nhận của ngân hàng gửi/đối tác có thẩm quyền. |
| Số tiền/đồng tiền | Amount, instructed currency, settlement currency. | Thay đổi nghĩa vụ tài chính; cần xác nhận khách hàng, kiểm tra số dư/hạn mức, tỷ giá, phí và phê duyệt mới. |
| Ngày giá trị | Value date, ngày yêu cầu thanh toán. | Ảnh hưởng ngày quyết toán, lãi, phí và hiệu lực lệnh; phải kiểm tra lịch và khả năng xử lý của từng bên. |
| Chỉ thị phí | OUR/SHA/BEN hoặc điều khoản phân bổ phí. | Có thể thay đổi số tiền người nhận thực nhận và số tiền khách hàng chịu; cần kiểm tra phí đã thu/đã khấu trừ. |
| Mục đích/mã phân loại | Purpose code, loại giao dịch, mã báo cáo ngoại hối. | Có thể làm thay đổi yêu cầu chứng từ, báo cáo hoặc sàng lọc; phải rà soát tuân thủ trước khi gửi. |
| Tham chiếu ngân hàng | Sender's reference, End-to-End ID, UETR. | Không tự ý thay mã nhận diện lệnh gốc; nếu cần mã mới phải giữ liên kết với tham chiếu cũ theo quy tắc mạng. |

Ngân hàng phải phân biệt sửa lỗi đánh máy không làm thay đổi chủ thể với thay đổi làm chuyển tiền sang người khác. Ví dụ, sửa một ký tự trong địa chỉ người thụ hưởng có thể được xem xét khác với thay số tài khoản hoặc thay tên người nhận. Tuy nhiên, ngân hàng nhận có quyền yêu cầu hồ sơ bổ sung hoặc từ chối nếu thông tin sửa làm thay đổi kết quả kiểm tra của họ.

## 4. Các thay đổi thường không thể xử lý như amendment đơn giản

Một số yêu cầu có bản chất là giao dịch mới hoặc yêu cầu thu hồi, không phải sửa một trường:

- Đổi người thụ hưởng sang một cá nhân/tổ chức khác.
- Đổi số tài khoản/IBAN sang tài khoản khác, nhất là khi tài khoản cũ đã được ghi có.
- Tăng/giảm số tiền hoặc đổi đồng tiền thanh toán.
- Đổi ngân hàng thụ hưởng hoặc thay đổi tuyến thanh toán sau khi tiền đã quyết toán.
- Yêu cầu chuyển tiền sang mục đích khác làm thay đổi bản chất giao dịch hoặc hồ sơ ngoại hối.
- Yêu cầu đổi người chịu phí sau khi phí trung gian đã phát sinh hoặc đã bị khấu trừ.

Với các thay đổi này, ngân hàng cần đánh giá liệu có thể gửi amendment theo quy tắc của phương thức hay phải yêu cầu recall/return rồi lập lệnh mới. Nếu khoản tiền đã ghi có, việc đổi người nhận thường cần thu hồi/hoàn trả theo cơ chế được chấp nhận; không thể tự sửa số tài khoản trên bản ghi nội bộ rồi coi tiền đã chuyển sang người nhận mới.

## 5. Điều kiện tiếp nhận và phê duyệt yêu cầu sửa

Yêu cầu sửa sau khi gửi cần có căn cứ xác định khách hàng thực sự muốn thay đổi lệnh đã lập và có quyền yêu cầu. Hồ sơ tối thiểu gồm:

- Mã lệnh gốc, tham chiếu ngân hàng gửi và UETR/End-to-End ID nếu có.
- Nội dung trường hiện tại và nội dung đề nghị sửa, trình bày theo dạng trước/sau.
- Lý do sửa và chứng từ chứng minh, chẳng hạn hóa đơn, hợp đồng, xác nhận người thụ hưởng hoặc văn bản ngân hàng nhận.
- Xác nhận của chủ tài khoản/người đại diện có thẩm quyền; với khách hàng tổ chức phải tuân thủ quy tắc đồng ký.
- Trạng thái ghi nợ, giữ chỗ, quyết toán, ghi có và mọi yêu cầu sửa/thu hồi trước đó.
- Đánh giá tác động đến số tiền, đồng tiền, tỷ giá, phí, hạn mức và ngày giá trị.
- Kết quả rà soát AML/sanctions/fraud nếu nội dung sửa ảnh hưởng dữ liệu sàng lọc.

Không tiếp nhận yêu cầu sửa chỉ dựa trên cuộc gọi không xác thực hoặc email không đáp ứng quy trình xác minh của ngân hàng. Nếu khách hàng báo nhập sai người nhận, cần xác nhận chính xác thông tin thay thế và đánh giá khẩn cấp theo trạng thái lệnh; không hứa chắc chắn lấy lại tiền.

## 6. Quy trình xử lý amendment sau khi gửi

Quy trình nghiệp vụ điển hình:

1. **Tiếp nhận yêu cầu:** tạo mã yêu cầu sửa riêng, liên kết với mã lệnh gốc; ghi nhận người yêu cầu, thời điểm và lý do.
2. **Xác minh khách hàng:** kiểm tra chủ tài khoản, người đại diện, quyền yêu cầu và phương thức xác thực.
3. **Tra cứu lệnh gốc:** xác định ngân hàng đang xử lý, trạng thái ghi nợ/quyết toán/ghi có và các yêu cầu đang mở.
4. **Phân loại trường sửa:** xác định sửa thông tin, sửa định tuyến, thay đổi nghĩa vụ tài chính hay yêu cầu thu hồi.
5. **Đánh giá khả năng xử lý:** kiểm tra quy tắc mạng thanh toán, ngân hàng trung gian/nhận và trạng thái không thể hủy.
6. **Đánh giá tác động tài chính:** xác định chênh lệch tiền, phí, tỷ giá, số dư, hạn mức và ngày giá trị.
7. **Rà soát tuân thủ và phê duyệt:** sàng lọc lại nội dung thay đổi, kiểm tra chứng từ và phê duyệt đúng cấp.
8. **Gửi yêu cầu ra ngoài:** gửi thông điệp amendment/repair/cancellation phù hợp theo kênh và chuẩn đang dùng; lưu bản gửi và mã tham chiếu.
9. **Theo dõi phản hồi:** ghi nhận chấp nhận, từ chối, yêu cầu bổ sung hoặc chưa rõ kết quả; không cập nhật lệnh gốc thành nội dung mới trước khi có hiệu lực.
10. **Cập nhật và thông báo:** chỉ áp dụng thay đổi đã được xác nhận; cập nhật trạng thái, phí, số dư hoặc bút toán nếu có; thông báo khách hàng kết quả thực tế.
11. **Đối soát:** đối chiếu lệnh gốc, yêu cầu sửa, phản hồi từng ngân hàng, bút toán và kết quả cuối.

```mermaid
flowchart TD
    A[Nhận yêu cầu sửa] --> B[Xác minh khách hàng và mã lệnh gốc]
    B --> C[Tra cứu trạng thái tại các ngân hàng]
    C --> D{Lệnh đã ghi có người thụ hưởng?}
    D -->|Có| E[Đánh giá recall/return và sự đồng ý cần thiết]
    D -->|Chưa| F[Phân loại trường cần sửa]
    F --> G{Có thể amendment theo quy tắc?}
    G -->|Không| H[Đề xuất recall/cancel hoặc xử lý lệnh mới]
    G -->|Có| I[Rà soát tài chính, tuân thủ và phê duyệt]
    I --> J[Gửi yêu cầu amendment]
    J --> K{Ngân hàng tiếp theo chấp nhận?}
    K -->|Không| L[Giữ nội dung gốc, xử lý từ chối/tra soát]
    K -->|Chưa rõ| M[Theo dõi và đối soát trạng thái]
    K -->|Có| N[Cập nhật phiên bản chỉ dẫn đã được xác nhận]
    E --> O[Theo dõi thu hồi/hoàn trả]
    H --> O
    N --> P[Đối soát bút toán và thông báo]
    O --> P
```

## 7. Theo dõi phản hồi từ ngân hàng trung gian và ngân hàng thụ hưởng

Yêu cầu amendment có thể đi qua nhiều ngân hàng. Ngân hàng gửi cần biết yêu cầu đã đến đâu và bên nào có quyền xác nhận.

| Phản hồi | Ý nghĩa | Hành động |
|---|---|---|
| Đã gửi yêu cầu sửa | Ngân hàng gửi đã phát thông điệp amendment. | Chỉ xác nhận “đã gửi yêu cầu”, chưa nói lệnh đã được sửa. |
| Đã nhận yêu cầu | Ngân hàng tiếp theo xác nhận đã nhận thông điệp. | Theo dõi kết quả; nhận thông điệp không đồng nghĩa chấp thuận. |
| Chấp nhận sửa | Bên có thẩm quyền chấp nhận thay đổi trong phạm vi phản hồi. | Cập nhật trường được chấp nhận và xác nhận các bên liên quan đã áp dụng. |
| Chấp nhận một phần | Chỉ một số trường hoặc một phần yêu cầu được chấp thuận. | Cập nhật đúng phần được chấp nhận; phần còn lại giữ nguyên và thông báo rõ. |
| Từ chối sửa | Ngân hàng tiếp theo không thể/không đồng ý thay đổi. | Giữ nguyên nội dung gốc; xem xét recall, return hoặc phương án khác. |
| Yêu cầu bổ sung chứng từ | Cần xác minh thông tin hoặc mục đích. | Bổ sung qua kênh an toàn; không tự thay đổi trường khi chưa được chấp nhận. |
| Không có phản hồi | Chưa biết yêu cầu được xử lý hay chưa. | Tra soát theo tham chiếu; không gửi lặp thành nhiều yêu cầu độc lập. |

Nếu có nhiều ngân hàng trung gian, một ngân hàng có thể chấp nhận sửa nhưng ngân hàng tiếp theo chưa cập nhật. Chỉ thông báo kết quả theo phạm vi đã được xác nhận. Cần lưu thời điểm, ngân hàng phản hồi, trường được chấp nhận và tham chiếu của từng chặng.

## 8. Tác động khi sửa số tiền, đồng tiền, phí hoặc ngày giá trị

Những thay đổi này có thể làm thay đổi nghĩa vụ tài chính và cần được tính lại trước khi gửi yêu cầu.

### 8.1. Tăng hoặc giảm số tiền

Nếu khách hàng yêu cầu tăng số tiền, ngân hàng phải kiểm tra phần tăng thêm, số dư khả dụng, hạn mức, phí và tỷ giá. Không tự ghi nợ thêm chỉ vì đã gửi yêu cầu amendment. Chỉ ghi nợ bổ sung khi thay đổi được chấp nhận và có căn cứ theo điều khoản dịch vụ, hoặc khi ngân hàng phát hành một lệnh mới được khách hàng phê duyệt.

Nếu giảm số tiền, cần xác định phần tiền chênh lệch đang ở trạng thái giữ, đã ghi nợ hay đã quyết toán. Nếu chỉ đang giữ, có thể giảm khoản giữ sau khi yêu cầu được chấp nhận. Nếu đã ghi nợ, việc ghi có lại phần chênh lệch cần bút toán hoàn/điều chỉnh phù hợp; không tự tăng số dư khả dụng trước khi có căn cứ.

### 8.2. Đổi đồng tiền

Đổi đồng tiền có thể làm phát sinh giao dịch ngoại hối mới hoặc thay đổi nghĩa vụ thanh toán. Cần xác định đồng tiền tài khoản nguồn, đồng tiền chỉ thị, đồng tiền quyết toán và đồng tiền người thụ hưởng. Nếu ngân hàng đã khóa tỷ giá hoặc đã thực hiện mua/bán ngoại tệ, thay đổi có thể cần hủy giao dịch ngoại hối cũ và lập giao dịch mới theo tỷ giá có hiệu lực. Phải công bố chênh lệch tỷ giá, phí và điều kiện hủy.

### 8.3. Đổi chỉ thị phí

Thay đổi OUR/SHA/BEN sau khi gửi có thể không được chấp nhận hoặc không thể đảo ngược phí đã khấu trừ. Ngân hàng cần xác định phí đã thu riêng, phí đã bị trung gian khấu trừ và phí ngân hàng nhận có thể thu. Nếu ngân hàng cam kết bù phần thiếu, khoản bù là nghĩa vụ riêng và phải có phê duyệt/bút toán riêng.

### 8.4. Đổi ngày giá trị

Ngày giá trị mới phải phù hợp lịch thanh toán, giờ chốt và khả năng xử lý của các ngân hàng. Sửa ngày có thể làm thay đổi lãi, phí chậm, kỳ báo cáo hoặc điều kiện tỷ giá. Không tự áp dụng ngày giá trị mới trên sổ khách hàng trước khi xác định yêu cầu được chấp nhận và giao dịch thực tế có hiệu lực.

## 9. Tác động đến số dư, phí và bút toán

Yêu cầu amendment tự thân thường không tạo bút toán tiền. Bút toán phát sinh khi có thay đổi được thực hiện và được xác nhận, hoặc khi cần thu/hoàn một khoản tiền theo điều khoản.

| Sự kiện | Tác động tài khoản khách hàng | Kiểm soát kế toán |
|---|---|---|
| Gửi yêu cầu sửa nội dung diễn giải | Không tự thay đổi số dư. | Lưu phí yêu cầu sửa nếu biểu phí quy định và điều kiện thu đã phát sinh. |
| Sửa tên/địa chỉ người nhận được chấp nhận | Thường không đổi số tiền chuyển. | Cập nhật phiên bản chỉ dẫn, không ghi nợ/ghi có lại. |
| Tăng số tiền được chấp nhận | Có thể cần ghi nợ bổ sung hoặc giao dịch mới theo cơ chế đã thỏa thuận. | Kiểm tra đủ số dư/hạn mức; liên kết khoản ghi nợ tăng thêm với lệnh gốc/amendment. |
| Giảm số tiền được chấp nhận | Có thể hoàn phần chênh lệch hoặc giải phóng giữ chỗ. | Chỉ ghi có/giải phóng sau khi có kết quả và xác định phần tiền chưa quyết toán. |
| Đổi chỉ thị phí | Có thể phát sinh thu thêm, hoàn phí hoặc bù phí. | Đối chiếu từng phí đã thu/khấu trừ; không thu trùng. |
| Recall thành công trước khi ghi nợ | Giải phóng khoản giữ nếu có. | Không tạo bút toán hoàn nếu chưa ghi nợ. |
| Recall/return sau khi đã ghi nợ | Ghi có lại khi tiền hoàn về hoặc có căn cứ hoàn trả. | Bút toán hoàn tham chiếu lệnh gốc; số tiền thực nhận có thể trừ phí/tỷ giá. |
| Amendment bị từ chối | Nội dung gốc tiếp tục được xử lý hoặc chờ chỉ thị tiếp theo. | Không ghi nhận thay đổi tài chính dự kiến; xử lý phí yêu cầu theo biểu phí. |

Ví dụ, khách hàng bị ghi nợ 10.000 USD và yêu cầu tăng lệnh lên 12.000 USD sau khi đã gửi. Ngân hàng không được tự ghi nợ thêm 2.000 USD ngay khi gửi amendment. Phải chờ xác nhận thay đổi, kiểm tra điều kiện và thực hiện thu phần tăng theo cơ chế được chấp thuận. Nếu ngân hàng trung gian từ chối, lệnh gốc vẫn là 10.000 USD hoặc được xử lý recall theo yêu cầu; không được để số tiền trên sổ khách hàng thành 12.000 USD trong khi lệnh thực tế vẫn là 10.000 USD.

## 10. Rà soát tuân thủ và rủi ro khi sửa chỉ dẫn

Thay đổi thông tin sau khi gửi có thể làm thay đổi kết quả sàng lọc hoặc che giấu bản chất giao dịch. Do đó, các trường sửa cần được rà soát lại theo chính sách tuân thủ và pháp luật áp dụng.

- Sửa tên người thụ hưởng, người chuyển, địa chỉ hoặc thông tin định danh có thể làm thay đổi kết quả sanctions/PEP/adverse media screening.
- Sửa mục đích thanh toán, nội dung hóa đơn hoặc mã phân loại có thể làm thay đổi hồ sơ chứng minh giao dịch và yêu cầu báo cáo ngoại hối.
- Đổi ngân hàng, quốc gia, đồng tiền hoặc tuyến trung gian có thể làm thay đổi rủi ro quốc gia và yêu cầu kiểm tra.
- Tăng số tiền hoặc đổi người nhận có thể làm thay đổi hạn mức, cấp phê duyệt và cảnh báo gian lận.
- Yêu cầu sửa bất thường ngay sau khi lệnh bị cảnh báo cần được rà soát để phát hiện hành vi né tránh kiểm soát.

Không được sửa dữ liệu để loại bỏ cảnh báo mà không có căn cứ. Nếu nội dung mới làm phát sinh cảnh báo, giữ lệnh ở trạng thái kiểm tra và chuyển đúng bộ phận có thẩm quyền. Không tiết lộ cho khách hàng thông tin nhạy cảm về quy tắc phát hiện gian lận hoặc sàng lọc bị hạn chế công bố.

## 11. Phân biệt amendment, recall và return trong tình huống thực tế

| Tình huống | Nghiệp vụ phù hợp cần xem xét | Lý do |
|---|---|---|
| Sai số hóa đơn trong phần diễn giải, tiền và người nhận đúng | Amendment thông tin nếu ngân hàng tiếp theo chấp nhận. | Có thể sửa tham chiếu mà không đổi nghĩa vụ tiền, nhưng vẫn cần cập nhật chứng từ. |
| Sai một phần địa chỉ người nhận, tài khoản đúng | Đề nghị amendment/repair theo yêu cầu ngân hàng nhận. | Ngân hàng nhận có thể cần dữ liệu đúng để hoàn tất kiểm tra. |
| Sai số tài khoản người nhận, lệnh chưa ghi có | Yêu cầu recall/cancel khẩn cấp hoặc amendment nếu quy tắc và bên xử lý cho phép; sau đó phát hành lệnh mới. | Thay tài khoản có thể đổi người nhận và không được tự ý định tuyến sang tài khoản khác. |
| Tiền đã ghi có nhầm người nhận | Recall/thu hồi với sự phối hợp của ngân hàng nhận và người nhận theo quy định. | Ngân hàng gửi không thể đơn phương lấy tiền khỏi tài khoản người nhận. |
| Sai số tiền nhưng lệnh chưa quyết toán | Amendment nếu được chấp nhận hoặc recall rồi lập lệnh mới. | Cần điều chỉnh nghĩa vụ và kiểm tra số dư/hạn mức. |
| Sai số tiền và đã ghi có | Thu hồi/hoàn trả phần sai hoặc thỏa thuận thanh toán bổ sung theo quy trình. | Không thể sửa bút toán lịch sử để biến số tiền đã nhận thành số tiền khác. |
| Ngân hàng trung gian từ chối do thiếu thông tin | Repair/amendment theo lý do từ chối. | Bổ sung dữ liệu để tiếp tục xử lý lệnh gốc nếu vẫn còn hiệu lực. |
| Người chuyển muốn dừng giao dịch đã gửi | Recall/cancellation request. | Ý định là dừng/thu hồi khoản thanh toán, không phải sửa trường dữ liệu. |

Nếu lệnh đã ghi có, việc thu hồi có thể phụ thuộc luật địa phương, điều khoản ngân hàng và sự đồng ý của người nhận. Nếu người nhận không đồng ý hoặc tiền không còn trong tài khoản, ngân hàng phải thông báo kết quả và xử lý tranh chấp/tra soát theo quy trình; không hứa chắc chắn thu hồi được.

## 12. Chuẩn thông điệp và tham chiếu

Các ngân hàng có thể dùng nhiều chuẩn và kênh để gửi yêu cầu sửa, hủy, tra soát hoặc thông báo trạng thái. Ví dụ trong một số luồng SWIFT truyền thống, ngân hàng có thể sử dụng thông điệp yêu cầu hủy/sửa hoặc trao đổi tự do theo quy tắc dịch vụ; trong ISO 20022 có các thông điệp riêng cho yêu cầu hủy, phản hồi trạng thái và hoàn trả. Tên và cách dùng chính xác phụ thuộc loại thanh toán, phiên bản chuẩn, mạng và thỏa thuận của các bên.

Ví dụ các nhóm thông điệp thường gặp trong hệ sinh thái ISO 20022 gồm:

| Nhóm/thông điệp ví dụ | Mục đích tổng quát | Lưu ý |
|---|---|---|
| pacs.008 | Thông tin chuyển tiền tín dụng của khách hàng giữa các tổ chức tài chính. | Là thông điệp lệnh gốc trong một số luồng; không phải thông điệp amendment chung cho mọi hệ thống. |
| pacs.002 | Báo cáo trạng thái xử lý thanh toán. | Phản ánh trạng thái; không tự nó chứng minh người thụ hưởng đã được ghi có cuối cùng nếu trạng thái chưa đạt mốc đó. |
| camt.056 | Yêu cầu hủy/thu hồi thanh toán trong các luồng hỗ trợ. | Là yêu cầu, không phải bằng chứng yêu cầu đã thành công. |
| camt.029 | Thông tin kết quả xử lý yêu cầu hoặc điều tra trong các luồng tương ứng. | Cần đọc mã/kết quả cụ thể và tham chiếu yêu cầu gốc. |
| pacs.004 | Thông điệp hoàn trả thanh toán trong các luồng phù hợp. | Hoàn trả là luồng riêng, có số tiền/ngày giá trị và tham chiếu cần đối chiếu. |

Không giả định một thông điệp amendment duy nhất áp dụng cho mọi hành lang thanh toán. Ngân hàng phải xác định đúng quy tắc mạng, định dạng thông điệp và kênh trao đổi với từng ngân hàng trung gian/nhận. Nếu hệ thống dùng MT hoặc ISO 20022, cần lưu nguyên thông điệp, mã tham chiếu và ánh xạ trường để tra soát.

Mỗi yêu cầu sửa nên có:

- Mã yêu cầu sửa nội bộ duy nhất.
- Tham chiếu lệnh gốc và UETR/End-to-End ID nếu có.
- Ngân hàng nhận yêu cầu và ngân hàng đang xử lý.
- Phiên bản nội dung trước và sau sửa.
- Trường thay đổi, lý do, chứng từ và người phê duyệt.
- Thời điểm gửi, phản hồi từng chặng và trạng thái cuối.

Không thay thế tham chiếu gốc bằng mã mới làm mất liên kết lịch sử. Nếu chuẩn hoặc ngân hàng đối tác yêu cầu tham chiếu mới cho yêu cầu sửa, phải lưu cả mã mới và mã gốc.

## 13. Tải cao, độ trễ và xử lý yêu cầu gửi lại

Trong giờ cao điểm, một yêu cầu sửa có thể bị gửi lại do timeout trong khi ngân hàng trung gian đã nhận và đang xử lý. Ngân hàng phải phân biệt một yêu cầu amendment được gửi lại với hai yêu cầu sửa độc lập. Mỗi yêu cầu sửa phải có mã riêng và liên kết với lệnh gốc.

Các yêu cầu nghiệp vụ:

- Gửi lại cùng mã yêu cầu sửa phải trả trạng thái/kết quả hiện có; không tạo thêm yêu cầu amendment, recall hoặc thu phí lần nữa.
- Hai yêu cầu sửa độc lập phải được đánh giá theo phiên bản lệnh hiện tại; nếu yêu cầu sau làm thay đổi cùng trường, phải xác định thứ tự và yêu cầu phê duyệt lại.
- Không cho hai amendment cạnh tranh cùng được chấp nhận nếu nội dung mâu thuẫn, ví dụ hai số tài khoản người nhận khác nhau.
- Mục tiêu độ trễ p95/p99 cần được quy định cho tiếp nhận, xác minh, gửi yêu cầu ra ngoài, nhận phản hồi và cập nhật trạng thái.
- Phản hồi “đã gửi” không được hiển thị thành “đã sửa thành công”; phải chờ xác nhận chấp nhận theo quy tắc.
- Khi chưa có phản hồi cuối, giữ trạng thái chờ và tiếp tục tra soát theo tham chiếu gốc; không tạo lệnh thanh toán mới để thử lại.
- Nếu lệnh gốc đã ghi có trong lúc yêu cầu amendment đang xử lý, chuyển đánh giá sang recall/return hoặc quy trình phù hợp; không áp dụng nội dung sửa lên khoản đã ghi có như thể nó có hiệu lực hồi tố.
- Nếu thay đổi làm tăng số tiền, phải giữ/kiểm tra phần tăng thêm theo quy tắc để tránh nhiều yêu cầu đồng thời cùng sử dụng một phần số dư.

Ví dụ, lệnh gốc 10.000 USD đã gửi. Khách hàng yêu cầu tăng lên 12.000 USD bằng mã sửa `AMD-01`; kênh timeout và gửi lại cùng mã. Ngân hàng chỉ có một yêu cầu `AMD-01`. Nếu khách hàng sau đó gửi yêu cầu khác `AMD-02` giảm xuống 9.000 USD trước khi `AMD-01` có kết quả, ngân hàng phải xử lý xung đột phiên bản, xác minh ý định mới và không để cả hai yêu cầu được áp dụng chồng lấn.

## 14. Giao dịch chưa rõ kết quả và đối soát

Khi yêu cầu sửa đã gửi nhưng chưa có phản hồi, trạng thái lệnh gốc có thể vẫn đang tiếp tục. Ngân hàng cần đối chiếu hai luồng riêng: luồng thanh toán gốc và luồng yêu cầu amendment/recall.

Thông tin cần đối chiếu:

1. Mã lệnh gốc, mã yêu cầu sửa, tham chiếu ngân hàng gửi và UETR/End-to-End ID nếu có.
2. Nội dung lệnh gốc và phiên bản sửa đề nghị; trường nào được thay đổi.
3. Thời điểm yêu cầu sửa được gửi và ngân hàng nào xác nhận đã nhận.
4. Trạng thái lệnh gốc tại ngân hàng trung gian, hệ thống thanh toán và ngân hàng thụ hưởng.
5. Số tiền/đồng tiền đã ghi nợ, đã quyết toán, đã ghi có hoặc đã hoàn trả.
6. Phí đã thu, phí trung gian đã khấu trừ, tỷ giá và khoản chênh lệch.
7. Phê duyệt, chứng từ và kết quả sàng lọc của nội dung mới.
8. Bút toán bổ sung, hoàn/đảo hoặc giải phóng giữ nếu có.

| Kết quả | Cách xử lý |
|---|---|
| Yêu cầu sửa chưa được gửi | Có thể hoàn tất kiểm tra và gửi theo mã yêu cầu hiện có. |
| Đã gửi nhưng chưa có phản hồi | Giữ trạng thái chờ; tra soát theo mã yêu cầu và lệnh gốc; không gửi bản sao với mã mới. |
| Ngân hàng tiếp theo chấp nhận | Cập nhật đúng trường được chấp nhận; xác minh các bên sau đã áp dụng khi cần. |
| Ngân hàng tiếp theo từ chối | Giữ nội dung gốc; thông báo lý do có thể công bố; xem xét recall/return hoặc phương án khác. |
| Chấp nhận một phần | Cập nhật phần được chấp nhận; phần còn lại giữ nguyên và tiếp tục xử lý theo kết quả. |
| Lệnh gốc đã ghi có trước khi amendment được chấp nhận | Không áp dụng sửa hồi tố lên giao dịch đã hoàn tất; đánh giá recall/return hoặc giao dịch mới. |
| Recall được chấp nhận nhưng tiền chưa về | Theo dõi hoàn trả và không ghi có khách hàng trước khi có căn cứ tiền đã thu hồi/được xác nhận. |
| Tiền hoàn về với số tiền thấp hơn | Đối chiếu phí/tỷ giá và ghi có số thực nhận; xử lý phần chênh lệch theo trách nhiệm. |

Đối soát cuối ngày phải phát hiện: lệnh gốc bị ghi nợ nhiều lần; amendment đã chấp nhận nhưng dữ liệu lệnh không cập nhật; amendment bị từ chối nhưng nội dung mới vẫn được dùng; hai yêu cầu sửa mâu thuẫn cùng được áp dụng; phí sửa thu trùng; lệnh đã ghi có nhưng bị hiển thị như đang sửa; và khoản hoàn chưa được ghi có hoặc ghi có vượt số tiền thực nhận.

## 15. Ngoại lệ thường gặp

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Khách hàng báo sai số tài khoản sau khi lệnh đã gửi | Trạng thái lệnh, ngân hàng đang giữ, đã quyết toán/ghi có chưa. | Yêu cầu recall/repair theo khả năng; không tự sửa người nhận trong hồ sơ nội bộ. |
| Sai tên người nhận nhưng số tài khoản đúng | Mức độ sai khác, quy định ngân hàng nhận và chứng từ. | Chỉ cập nhật khi ngân hàng nhận chấp nhận; rà soát lại sàng lọc. |
| Thay đổi người thụ hưởng | Chủ thể mới, lý do và trạng thái tiền. | Đánh giá recall/return rồi phát hành lệnh mới; không coi là sửa mô tả đơn giản. |
| Tăng số tiền sau gửi | Phần tăng, số dư, hạn mức, tỷ giá, phí và phê duyệt. | Chỉ ghi nợ bổ sung khi thay đổi được chấp nhận và có căn cứ; không tự thu ngay khi gửi đề nghị. |
| Giảm số tiền sau ghi nợ | Số tiền đã quyết toán và phần còn giữ/chưa chuyển. | Hoàn/giải phóng phần chênh lệch theo trạng thái; không điều chỉnh sổ trước khi có căn cứ. |
| Đổi đồng tiền | Giao dịch ngoại hối đã thực hiện chưa, tỷ giá và phí. | Hủy/điều chỉnh giao dịch FX theo quy trình; công bố chênh lệch và phê duyệt mới. |
| Đổi OUR/SHA/BEN | Phí đã thu/khấu trừ ở từng ngân hàng. | Xác định phần phí có thể thay đổi; không cam kết hoàn phí đã phát sinh nếu không có căn cứ. |
| Sửa ngày giá trị sau quyết toán | Lịch thanh toán, ngày hiệu lực và tác động lãi/phí. | Chỉ sửa khi bên liên quan chấp nhận; điều chỉnh sổ và lãi có dấu vết. |
| Amendment bị từ chối | Lý do, ngân hàng từ chối và trạng thái lệnh gốc. | Giữ nội dung gốc; thông báo đúng trạng thái và phương án tiếp theo. |
| Không nhận phản hồi amendment | Tham chiếu yêu cầu, ngân hàng tiếp theo và trạng thái lệnh gốc. | Tra soát; không coi im lặng là chấp nhận hoặc từ chối. |
| Lệnh đã ghi có người nhận | Xác nhận ghi có và khả năng thu hồi. | Chỉ xử lý thu hồi/hoàn trả theo cơ chế được chấp nhận; không đơn phương ghi nợ lại. |
| Khách hàng gửi lại yêu cầu sửa | Mã yêu cầu và nội dung trước/sau. | Cùng mã chỉ một yêu cầu; trả trạng thái cũ, không gửi trùng. |
| Hai yêu cầu sửa độc lập nhưng mâu thuẫn | Phiên bản, thứ tự, quyền xác nhận và trạng thái mỗi yêu cầu. | Chỉ áp dụng nội dung có hiệu lực cuối cùng được phê duyệt/chấp nhận; không chồng lấn. |
| Nội dung mới phát sinh cảnh báo tuân thủ | Kết quả sàng lọc trước/sau, chứng từ và lý do thay đổi. | Giữ lệnh để rà soát; không bỏ qua cảnh báo để hoàn tất sửa. |

## 16. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Sửa nội dung hóa đơn khi lệnh đã gửi

Khách hàng chuyển 8.000 USD cho nhà cung cấp. Lệnh đã được Bank A gửi qua ngân hàng trung gian; người nhận và số tài khoản đúng nhưng nội dung hóa đơn bị thiếu một chữ số. Khách hàng yêu cầu bổ sung số hóa đơn.

Bank A tạo mã yêu cầu sửa riêng, xác minh khách hàng và chứng từ hóa đơn, tra cứu trạng thái lệnh gốc rồi gửi yêu cầu amendment theo kênh được hỗ trợ. Khi ngân hàng tiếp theo xác nhận chấp nhận, Bank A cập nhật phiên bản diễn giải và thông báo. Số tiền chuyển, số dư khách hàng và bút toán ghi nợ không thay đổi. Nếu yêu cầu mới chỉ được gửi mà chưa có phản hồi, trạng thái phải là “đã gửi yêu cầu sửa/đang chờ”, không phải “đã sửa”.

### Ví dụ B: Sai số tài khoản người thụ hưởng

Khách hàng chuyển 5.000 USD nhưng phát hiện số tài khoản người nhận bị nhập sai sau khi lệnh đã gửi. Bank A kiểm tra thấy lệnh đã được ngân hàng trung gian nhận nhưng chưa có xác nhận ghi có cuối.

Bank A cần yêu cầu dừng/thu hồi khẩn cấp theo quy tắc của tuyến thanh toán và tra soát ngân hàng đang xử lý. Nếu ngân hàng tiếp theo chấp nhận sửa số tài khoản trước khi ghi có, việc cập nhật chỉ được thực hiện sau xác nhận và kiểm tra lại người nhận. Nếu không thể sửa hoặc lệnh đã ghi có, phải xử lý recall/return; không tự đổi số tài khoản trên bản ghi nội bộ và không phát hành lệnh mới khi lệnh cũ chưa rõ kết quả.

### Ví dụ C: Tăng số tiền sau khi gửi

Khách hàng đã bị ghi nợ 10.000 USD và muốn tăng lệnh lên 12.000 USD. Ngân hàng tiếp nhận yêu cầu, xác minh khách hàng, kiểm tra số dư/hạn mức cho phần tăng 2.000 USD, tỷ giá và phí. Bank A gửi amendment nhưng chưa được ngân hàng trung gian chấp nhận.

Trong thời gian chờ, lệnh gốc vẫn là 10.000 USD. Bank A không ghi nợ thêm 2.000 USD chỉ vì yêu cầu đã gửi. Nếu amendment được chấp nhận, ngân hàng thực hiện thu phần tăng theo cơ chế đã phê duyệt và cập nhật số tiền cuối. Nếu bị từ chối, lệnh gốc tiếp tục theo trạng thái của nó hoặc được recall theo yêu cầu; phần tăng không phát sinh bút toán.

### Ví dụ D: Tiền đã ghi có, khách hàng muốn đổi người nhận

Khách hàng chuyển 3.000 USD và ngân hàng nhận đã ghi có cho người thụ hưởng. Sau đó khách hàng báo chọn nhầm người nhận và yêu cầu thay tên/tài khoản.

Đây không còn là sửa chỉ dẫn đơn giản. Ngân hàng gửi phải phối hợp ngân hàng nhận để yêu cầu thu hồi/hoàn trả; việc hoàn tiền có thể cần sự đồng ý của người nhận hoặc phụ thuộc pháp luật và điều khoản. Chỉ khi tiền thực sự được hoàn về hoặc có xác nhận đủ căn cứ mới ghi có lại tài khoản khách hàng. Lệnh mới đến người nhận đúng được lập riêng sau khi khách hàng xác nhận và kiểm tra số dư/hạn mức.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận xử lý yêu cầu sửa sau khi lệnh đã gửi ra ngoài. Thời hạn phản hồi, phí amendment/recall, chuẩn thông điệp và khả năng sửa từng trường phải lấy từ quy tắc mạng thanh toán và thỏa thuận với ngân hàng đối tác có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Lệnh còn nháp/chưa gửi và khách hàng yêu cầu sửa. | Cập nhật nội bộ theo quyền; trường quan trọng được phê duyệt lại trước gửi. |
| AC-02 | Lệnh đã gửi ra ngân hàng trung gian và khách hàng yêu cầu sửa. | Tạo yêu cầu amendment riêng liên kết lệnh gốc; không ghi đè nội dung gốc trước khi có chấp nhận. |
| AC-03 | Yêu cầu sửa trường diễn giải/nội dung hóa đơn. | Xác minh chứng từ, gửi đúng kênh và chỉ xác nhận sửa thành công sau phản hồi chấp nhận. |
| AC-04 | Yêu cầu sửa tên/địa chỉ người thụ hưởng. | Đánh giá mức thay đổi, rà soát tuân thủ và chỉ cập nhật theo xác nhận của bên xử lý. |
| AC-05 | Yêu cầu đổi số tài khoản hoặc người thụ hưởng. | Không tự sửa hồ sơ; đánh giá amendment/recall/return theo trạng thái và yêu cầu xác nhận phù hợp. |
| AC-06 | Lệnh đã ghi có người thụ hưởng trước khi nhận yêu cầu sửa. | Không áp dụng sửa hồi tố; xử lý recall/return theo cơ chế được chấp nhận. |
| AC-07 | Yêu cầu tăng số tiền. | Kiểm tra số dư/hạn mức/phí/FX và phê duyệt; không ghi nợ phần tăng trước khi có căn cứ chấp nhận/thực hiện. |
| AC-08 | Yêu cầu giảm số tiền sau khi đã ghi nợ. | Xác định phần chưa quyết toán/đã quyết toán; chỉ hoàn hoặc giải phóng phần chênh lệch theo kết quả. |
| AC-09 | Yêu cầu đổi đồng tiền thanh toán. | Kiểm tra giao dịch ngoại hối, tỷ giá, phí và phê duyệt; hạch toán điều chỉnh theo quy trình. |
| AC-10 | Yêu cầu đổi chỉ thị phí OUR/SHA/BEN. | Đối chiếu phí đã thu/đã khấu trừ; không thu hoặc hoàn trùng; thông báo phần có thể thay đổi. |
| AC-11 | Yêu cầu đổi ngày giá trị. | Kiểm tra lịch thanh toán và sự chấp nhận của các bên; cập nhật ngày hiệu lực và lãi/phí liên quan đúng quy tắc. |
| AC-12 | Nội dung sửa làm thay đổi kết quả sàng lọc tuân thủ. | Chạy rà soát theo chính sách; giữ lệnh nếu cần kiểm tra bổ sung; không bỏ qua cảnh báo. |
| AC-13 | Ngân hàng trung gian chấp nhận amendment. | Lưu phản hồi, cập nhật đúng trường được chấp nhận và giữ nguyên các trường không đổi. |
| AC-14 | Ngân hàng trung gian từ chối amendment. | Giữ nội dung gốc; cập nhật trạng thái từ chối và đưa ra phương án recall/return hoặc xử lý tiếp. |
| AC-15 | Chấp nhận một phần yêu cầu sửa. | Chỉ áp dụng phần được chấp nhận; phần còn lại giữ nguyên và có trạng thái riêng. |
| AC-16 | Gửi lại cùng mã yêu cầu amendment sau timeout. | Trả trạng thái yêu cầu gốc; không gửi trùng hoặc thu phí hai lần. |
| AC-17 | Hai yêu cầu sửa độc lập mâu thuẫn cùng đến. | Kiểm tra phiên bản/thứ tự/phê duyệt; không để hai nội dung khác nhau cùng có hiệu lực. |
| AC-18 | Recall được chấp nhận nhưng tiền chưa hoàn về. | Chưa ghi có lại cho khách hàng; theo dõi khoản hoàn và phí/tỷ giá cho đến khi có căn cứ. |
| AC-19 | Tải cao với nhiều yêu cầu sửa và phản hồi chậm. | Độ trễ p95/p99 đạt mục tiêu; trạng thái lệnh gốc và yêu cầu sửa nhất quán, không tạo tác động tài chính trùng. |
| AC-20 | Đối soát cuối ngày amendment/recall/return. | Liên kết được lệnh gốc, yêu cầu sửa, phản hồi từng ngân hàng, bút toán, phí, FX và kết quả cuối; sai lệch có mã tra soát. |

Một yêu cầu sửa chỉ được coi là hoàn tất khi xác định được trạng thái lệnh gốc, đúng người có thẩm quyền yêu cầu, trường thay đổi có căn cứ, ngân hàng tiếp theo đã chấp nhận và mọi tác động đến số dư, phí, tỷ giá, ngày giá trị được xử lý đúng. Nếu không thể sửa, phải chuyển sang recall/return hoặc lệnh mới theo kết quả thực tế. Lịch sử lệnh gốc và từng phiên bản sửa phải được giữ để tra soát; không xóa hoặc ghi đè dữ liệu đã gửi ra ngoài.
