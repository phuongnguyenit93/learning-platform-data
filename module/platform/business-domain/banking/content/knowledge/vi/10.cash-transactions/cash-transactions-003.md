# Cơ cấu mệnh giá và số tiền kiểm đếm thực tế

Trong giao dịch tiền mặt tại quầy, số tiền khách hàng khai báo, số tiền nhân viên kiểm đếm được, số tiền khách hàng xác nhận giao dịch và số tiền được ghi có/ghi nợ trên tài khoản phải được phân biệt rõ. Cơ cấu mệnh giá cho biết số tờ theo từng mệnh giá tạo thành tổng tiền; kết quả kiểm đếm là căn cứ xác định lượng tiền mặt ngân hàng thực tế nhận hoặc giao.

Ngân hàng chỉ được ghi nhận giao dịch theo số tiền đã được kiểm đếm, đối chiếu và xác nhận theo quy trình. Nếu số tiền thực tế khác số tiền khai báo, phải xử lý chênh lệch với khách hàng trước khi hoàn tất. Không tự ghi có theo số khách hàng khai báo khi tiền nhận thiếu, cũng không tự tăng số tiền giao dịch khi kiểm đếm thừa.

Việc kiểm đếm tiền mặt đồng thời ảnh hưởng đến tiền vật chất tại quầy, tài khoản khách hàng, tài khoản tiền mặt của ngân hàng, hạn mức giao dịch và trách nhiệm của giao dịch viên. Một phiếu thu hoặc phiếu chi có tổng tiền đúng nhưng cơ cấu mệnh giá sai vẫn có thể dẫn đến thiếu/thừa quỹ, tranh chấp với khách hàng hoặc sai lệch đối soát.

## 1. Các số tiền cần phân biệt

Một giao dịch tiền mặt có thể có nhiều giá trị tiền khác nhau trong quá trình xử lý. Không nên dùng một trường “số tiền” cho tất cả các mốc.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Số tiền khách hàng khai báo | Số tiền khách hàng nói sẽ nộp hoặc muốn rút | Khách hàng khai nộp 10.000.000 đồng |
| Số tiền theo cơ cấu mệnh giá | Tổng giá trị tính từ số tờ từng mệnh giá | 10 tờ 500.000 + 20 tờ 200.000 + 10 tờ 100.000 = 10.000.000 đồng |
| Số tiền kiểm đếm thực tế | Tổng giá trị tiền hợp lệ sau khi đếm và phân loại | Máy đếm xác định 9.800.000 đồng |
| Số tiền khách hàng xác nhận | Số tiền hai bên thống nhất để thực hiện giao dịch sau khi xử lý chênh lệch | Khách hàng đồng ý nộp 9.800.000 đồng |
| Số tiền giao dịch được duyệt | Số tiền được chấp thuận theo quyền, hạn mức và kiểm soát | Phiếu thu được duyệt với số tiền 9.800.000 đồng |
| Số tiền ghi sổ | Số tiền thực tế được ghi Nợ/Có vào tài khoản khách hàng và sổ cái | Tài khoản được ghi Có 9.800.000 đồng |
| Số tiền quỹ tăng/giảm | Giá trị tiền mặt vật chất tăng/giảm tại quầy hoặc quỹ | Quỹ giao dịch tăng 9.800.000 đồng |

Các giá trị trên phải liên kết với cùng mã giao dịch và có thời điểm rõ ràng. Nếu khách hàng chưa xác nhận số tiền kiểm đếm được, giao dịch chưa đủ điều kiện hoàn tất và không được coi là khoản tiền gửi đã ghi có.

### Công thức tính tổng theo mệnh giá

Với một loại tiền tệ, tổng giá trị kiểm đếm được tính:

\[
\text{Tổng tiền} = \sum_{i=1}^{n}(\text{Mệnh giá}_i \times \text{Số tờ}_i)
\]

Ví dụ:

| Mệnh giá | Số tờ | Thành tiền |
|---:|---:|---:|
| 500.000 đồng | 10 | 5.000.000 đồng |
| 200.000 đồng | 20 | 4.000.000 đồng |
| 100.000 đồng | 10 | 1.000.000 đồng |
| **Tổng** | **40** | **10.000.000 đồng** |

Mỗi loại tiền tệ phải được tính riêng. Không cộng trực tiếp tiền VND với USD hoặc ngoại tệ khác thành một tổng nếu chưa có nghiệp vụ quy đổi, tỷ giá, phí và bút toán tương ứng. Với ngoại tệ, cần lưu cả số tiền nguyên tệ, loại tiền và số tiền quy đổi nếu nghiệp vụ yêu cầu.

### Thông tin cần lưu cho cơ cấu mệnh giá

Tùy giao dịch và kênh, hồ sơ kiểm đếm cần ghi nhận:

- Mã giao dịch, tài khoản liên quan, khách hàng/người nộp hoặc người nhận.
- Loại tiền tệ và từng mệnh giá.
- Số tờ theo từng mệnh giá, tổng giá trị và tổng số tờ.
- Số tiền khách hàng khai báo và số tiền kiểm đếm thực tế.
- Số tiền được khách hàng xác nhận sau khi xử lý chênh lệch.
- Số tờ không đạt tiêu chuẩn lưu thông, nghi giả hoặc cần xử lý riêng.
- Phương thức kiểm đếm: máy đếm, máy kiểm tra, đếm thủ công hoặc kiểm tra chéo.
- Người kiểm đếm, người kiểm tra lại, thời điểm và kết quả xác nhận.
- Lý do điều chỉnh, hủy hoặc chuyển xử lý ngoại lệ.

Không gộp tờ nghi giả, tiền không đủ tiêu chuẩn hoặc tờ bị loại khỏi giao dịch vào tổng tiền hợp lệ. Cần ghi nhận riêng theo quy định và quy trình xử lý tiền mặt của ngân hàng.

## 2. Quy trình kiểm đếm tiền mặt khi khách hàng nộp tiền

### Bước 1: Tiếp nhận yêu cầu và tiền khách hàng giao

Nhân viên xác định tài khoản nhận, loại tiền, người nộp, số tiền khách hàng khai báo và mục đích giao dịch. Nếu người nộp không phải chủ tài khoản, áp dụng yêu cầu nhận diện người nộp và kiểm soát giao dịch theo chính sách.

Tiền phải được tiếp nhận và kiểm đếm theo quy trình tại quầy, có phân định rõ thời điểm ngân hàng nhận trách nhiệm bảo quản. Trước khi kiểm đếm xong và xác nhận số tiền, không được hiển thị cho khách hàng rằng tài khoản đã được ghi có.

### Bước 2: Phân loại và kiểm đếm

Nhân viên tách tiền theo loại tiền và mệnh giá, loại bỏ vật lạ, tờ dính hoặc tờ không thể đưa qua máy đếm theo quy trình. Tiền được đếm bằng thiết bị phù hợp; trường hợp cần thiết phải đếm lại thủ công hoặc kiểm tra chéo. Máy đếm có thể xác định số tờ và giá trị nhưng không thay thế bước đánh giá tình trạng, tính hợp lệ hoặc xử lý tờ nghi giả.

Kết quả kiểm đếm phải thể hiện số tờ từng mệnh giá và tổng tiền. Nếu tiền có nhiều bó hoặc nhiều loại mệnh giá, nhân viên cần bảo đảm tổng cộng các bó khớp với tổng trên phiếu kiểm đếm.

### Bước 3: So sánh với số tiền khai báo

Sau kiểm đếm, so sánh tổng tiền thực tế với số tiền khách hàng khai báo:

- Nếu bằng nhau và không có tờ bị loại, chuyển sang bước xác nhận giao dịch.
- Nếu thiếu, thông báo số tiền thực tế và mức chênh lệch; khách hàng quyết định bổ sung phần thiếu, điều chỉnh số tiền nộp hoặc nhận lại tiền/hủy giao dịch theo quy trình.
- Nếu thừa, thông báo phần thừa; khách hàng xác nhận số tiền nộp thực tế hoặc nhận lại phần thừa. Không tự tăng số tiền ghi có.
- Nếu có tờ nghi giả hoặc không đủ tiêu chuẩn, tách riêng và xử lý theo quy định; số tiền được nhận phải được tính lại sau khi loại phần không được chấp nhận.

### Bước 4: Xác nhận số tiền cuối cùng

Khách hàng phải được biết số tiền kiểm đếm thực tế, chênh lệch và số tiền cuối cùng sẽ được ghi có. Việc xác nhận có thể bằng chữ ký trên chứng từ, xác nhận điện tử hoặc hình thức được ngân hàng chấp nhận.

Nếu khách hàng không đồng ý số tiền kiểm đếm, phải dừng giao dịch để kiểm đếm lại trước mặt khách hàng hoặc người kiểm soát theo quy trình. Không ghi có theo một con số đang tranh chấp. Nếu không giải quyết được, lập biên bản, bảo toàn chứng từ và xử lý tiền theo hướng dẫn của ngân hàng.

### Bước 5: Phê duyệt và ghi sổ

Khi số tiền đã được thống nhất, kiểm tra tài khoản nhận, thông tin khách hàng, hạn chế tài khoản, yêu cầu phê duyệt và hạn mức giao dịch. Sau khi đạt điều kiện, lập phiếu thu và ghi có đúng số tiền được xác nhận.

Việc ghi Có tài khoản khách hàng phải đi cùng ghi nhận tăng tiền mặt tại quỹ hoặc tài khoản tiền mặt tương ứng. Nếu giao dịch chưa được duyệt hoặc chưa ghi sổ, không được phát hành chứng từ thể hiện tiền đã vào tài khoản như một giao dịch hoàn tất.

### Ví dụ: khai báo 10 triệu đồng nhưng kiểm đếm được 9,8 triệu đồng

Khách hàng khai nộp 10.000.000 đồng. Sau kiểm đếm, tổng tiền hợp lệ là 9.800.000 đồng; chênh lệch thiếu 200.000 đồng.

Ngân hàng thông báo kết quả. Khách hàng có thể:

1. Bổ sung 200.000 đồng và kiểm đếm lại phần bổ sung; nếu tổng tiền hợp lệ đủ 10.000.000 đồng thì ghi Có 10.000.000 đồng.
2. Đồng ý điều chỉnh số tiền nộp xuống 9.800.000 đồng; ngân hàng ghi Có đúng 9.800.000 đồng.
3. Không đồng ý và yêu cầu nhận lại tiền/hủy; thực hiện hoàn trả theo quy trình và không ghi Có tài khoản.

Không được ghi Có 10.000.000 đồng rồi để quỹ thiếu 200.000 đồng. Cũng không được tự ghi Có 9.800.000 đồng khi khách hàng chưa xác nhận số tiền điều chỉnh.

## 3. Quy trình kiểm đếm và giao tiền khi khách hàng rút tiền

### Bước 1: Xác minh người rút và quyền giao dịch

Kiểm tra chủ tài khoản hoặc người được ủy quyền, giấy tờ định danh, mẫu chữ ký/phương thức xác thực và phạm vi quyền. Xác định tài khoản nguồn, loại tiền, số tiền yêu cầu, hạn mức rút tại quầy và cấp phê duyệt nếu có.

Kiểm tra số dư khả dụng sau khi trừ khoản giữ, phong tỏa và các lệnh đang chờ. Nếu tài khoản có thấu chi, chỉ tính phần hạn mức còn sử dụng khi sản phẩm và giao dịch cho phép. Không dựa vào số dư sổ cái đơn thuần để quyết định có thể chi tiền.

### Bước 2: Kiểm tra tiền mặt có thể xuất

Kiểm tra tồn quỹ của giao dịch viên và khả năng đáp ứng cơ cấu mệnh giá. Tiền phải thuộc đúng loại tiền, đủ số lượng, đạt tiêu chuẩn xuất quỹ và nằm trong giới hạn giao dịch viên được phép chi.

Nếu không đủ mệnh giá theo yêu cầu, có thể đề xuất cơ cấu khác nhưng tổng giá trị phải bằng số tiền khách hàng yêu cầu. Không tự giảm số tiền rút hoặc thay bằng loại tiền khác khi chưa có sự đồng ý.

### Bước 3: Lập cơ cấu mệnh giá và kiểm đếm

Nhân viên lập bảng số tờ từng mệnh giá, tính tổng tiền và kiểm đếm tiền xuất. Tiền phải được đếm bằng máy hoặc phương thức kiểm soát phù hợp, kiểm tra lại khi cần. Với giao dịch giá trị lớn hoặc theo ngưỡng kiểm soát, áp dụng kiểm đếm kép và phê duyệt theo chính sách.

Ví dụ khách hàng yêu cầu rút 12.300.000 đồng:

| Mệnh giá | Số tờ | Thành tiền |
|---:|---:|---:|
| 500.000 đồng | 20 | 10.000.000 đồng |
| 200.000 đồng | 10 | 2.000.000 đồng |
| 100.000 đồng | 3 | 300.000 đồng |
| **Tổng** | **33** | **12.300.000 đồng** |

Tổng tiền theo cơ cấu phải khớp số tiền rút được phê duyệt. Nếu khách hàng muốn mệnh giá khác, nhân viên điều chỉnh cơ cấu và kiểm đếm lại nhưng không thay đổi tổng số tiền.

### Bước 4: Phê duyệt và ghi nhận giao dịch

Kiểm tra lại số tiền, tài khoản, người nhận, cơ cấu mệnh giá, chữ ký và các hạn mức. Nếu yêu cầu duyệt kép, người duyệt phải xác nhận số tiền và điều kiện giao dịch trước khi thực hiện bước ghi sổ/chi tiền theo quy trình.

Thời điểm ghi nợ và thời điểm giao tiền phải theo quy tắc của ngân hàng. Quy trình phải bảo đảm không ghi nợ khi giao dịch bị từ chối trước khi chi, và không giao tiền hai lần khi cùng một lệnh được gửi lại.

### Bước 5: Giao tiền và xác nhận khách hàng

Nhân viên giao đủ tiền theo cơ cấu đã xác nhận, cho khách hàng kiểm đếm hoặc xác nhận đã nhận theo quy trình. Nếu khách hàng phát hiện thiếu hoặc thừa ngay tại quầy, dừng kết thúc giao dịch và kiểm đếm lại trước khi khách hàng rời quầy. Lập biên bản nếu có tranh chấp.

Nếu khách hàng từ chối nhận tiền trước khi hoàn tất, xử lý hủy giao dịch và hoàn lại tiền vào quỹ theo quy trình. Nếu giao dịch đã ghi nợ nhưng tiền chưa giao hoặc giao thiếu, cần xác định trạng thái thực tế và thực hiện bút toán điều chỉnh có phê duyệt; không sửa trực tiếp số dư.

## 4. Xử lý chênh lệch giữa khai báo và kiểm đếm

### Thiếu tiền

Thiếu tiền xảy ra khi tổng tiền hợp lệ kiểm đếm được nhỏ hơn số tiền khách hàng khai báo hoặc số tiền ghi trên chứng từ. Nhân viên cần:

- Kiểm đếm lại toàn bộ hoặc phần có chênh lệch trước mặt khách hàng.
- Kiểm tra số tờ theo mệnh giá, bó tiền và tổng cộng.
- Kiểm tra tờ bị dính, gấp, lẫn mệnh giá hoặc bị máy đếm loại.
- Thông báo chênh lệch và xin xác nhận số tiền cuối cùng.
- Chỉ ghi Có theo số tiền khách hàng đồng ý nộp và ngân hàng chấp nhận.

Nếu khách hàng đã ký chứng từ với số tiền khai báo nhưng kết quả thực tế thấp hơn, không tự sửa số tiền trên chứng từ đã ký. Lập chứng từ điều chỉnh hoặc xác nhận mới theo quy trình, lưu liên kết với giao dịch ban đầu.

### Thừa tiền

Thừa tiền xảy ra khi tổng tiền kiểm đếm được lớn hơn số tiền khách hàng khai báo. Không tự ghi Có toàn bộ số tiền đếm được. Khách hàng cần xác nhận nộp phần thừa hoặc nhận lại phần đó. Nếu nhận lại, nhân viên phải đếm và giao lại phần tiền thừa, ghi nhận việc hoàn trả và bảo đảm số tiền còn lại khớp cơ cấu giao dịch.

### Mệnh giá không khớp nhưng tổng tiền đúng

Khách hàng khai cơ cấu 10 tờ 500.000 đồng, nhưng thực tế là 8 tờ 500.000 đồng và 5 tờ 200.000 đồng. Cả hai cơ cấu đều có thể tạo tổng 5.000.000 đồng. Nếu tổng tiền và loại tiền đúng, giao dịch có thể tiếp tục sau khi cập nhật cơ cấu thực tế và khách hàng xác nhận; không nhất thiết từ chối chỉ vì số lượng từng mệnh giá khác khai báo.

Tuy nhiên, nếu sản phẩm hoặc nghiệp vụ yêu cầu cơ cấu cụ thể, chẳng hạn giao dịch đổi tiền, bó tiền chuẩn hoặc cấp tiền cho ATM, phải tuân thủ điều kiện cơ cấu. Không được coi tổng tiền đúng là đủ khi yêu cầu nghiệp vụ còn có tiêu chí về số tờ, chất lượng hoặc mệnh giá.

### Tiền nghi giả, hư hỏng hoặc không đủ tiêu chuẩn

Tờ tiền nghi giả, bị biến dạng, rách, mất góc hoặc không đủ tiêu chuẩn lưu thông phải được tách khỏi tiền hợp lệ và xử lý theo quy định pháp luật cùng quy trình của ngân hàng. Nhân viên không được tự ý trả lại, tiêu hủy, giữ ngoài sổ theo dõi hoặc đưa vào quỹ lưu thông khi quy định yêu cầu xử lý riêng.

Khi phát hiện tờ nghi giả, phải ghi nhận đúng tình huống, người giao tiền, thời điểm, kết quả kiểm tra và hướng xử lý theo thẩm quyền. Việc có được hoàn trả hay phải chuyển cơ quan có thẩm quyền phụ thuộc quy định áp dụng; không tự đưa ra cam kết với khách hàng khi chưa có căn cứ.

Số tiền ghi Có cho khách hàng chỉ gồm phần tiền được ngân hàng chấp nhận theo quy định. Nếu việc xử lý tờ tiền làm thay đổi tổng tiền nhận, phải thông báo và xác nhận lại số tiền giao dịch.

## 5. Cơ cấu mệnh giá và quản lý tồn quỹ

### Tồn quỹ theo mệnh giá

Quỹ tiền mặt không chỉ được theo dõi theo tổng giá trị mà còn cần quản lý số lượng tờ theo mệnh giá, loại tiền và tình trạng. Một quầy có đủ tổng tiền nhưng thiếu mệnh giá khách hàng cần vẫn có thể không đáp ứng được giao dịch rút tiền hoặc yêu cầu đổi tiền.

| Thuộc tính tồn quỹ | Ý nghĩa |
|---|---|
| Loại tiền | VND hoặc từng loại ngoại tệ |
| Mệnh giá | Giá trị in trên mỗi tờ tiền |
| Số tờ thực tế | Số lượng tờ đang giữ tại quầy/két |
| Giá trị tồn | Mệnh giá nhân số tờ |
| Tình trạng | Đủ tiêu chuẩn, cần kiểm tra, không đủ tiêu chuẩn hoặc chờ xử lý |
| Vị trí | Quỹ chính, quỹ giao dịch viên, két hoặc vị trí được quản lý |
| Trạng thái | Khả dụng, đã dành cho giao dịch, đang bàn giao hoặc đang kiểm kê |

Tổng giá trị tồn theo mệnh giá phải khớp với tổng tiền mặt thực tế và sổ theo dõi quỹ. Tiền đã dành cho một lệnh rút nhưng chưa giao cần được theo dõi để không phân bổ cùng một bó tiền cho hai giao dịch.

### Điều chuyển tiền giữa quỹ chính và quỹ giao dịch viên

Khi giao dịch viên thiếu mệnh giá, có thể yêu cầu tiếp quỹ từ quỹ chính theo quy trình. Điều chuyển nội bộ phải có phiếu giao nhận, số tờ từng mệnh giá, tổng giá trị, người giao, người nhận và xác nhận kiểm đếm hai bên.

Ví dụ điều chuyển 20.000.000 đồng gồm 20 tờ 500.000 đồng và 50 tờ 200.000 đồng. Cả hai bên phải xác nhận tổng số tờ và tổng tiền trước khi ghi nhận chuyển quỹ. Nếu số tiền bên giao và bên nhận kiểm đếm khác nhau, lập biên bản chênh lệch và xử lý trước khi hoàn tất bàn giao.

### Kiểm soát tiền cuối ca

Cuối ca, giao dịch viên kiểm đếm tiền thực tế theo mệnh giá và đối chiếu:

- Số dư quỹ đầu ca.
- Tổng tiền thu từ giao dịch nộp.
- Tổng tiền chi cho giao dịch rút.
- Tiền tiếp quỹ và hoàn trả quỹ.
- Tiền đang giữ hoặc chờ xử lý.
- Tiền bị loại, nghi giả hoặc chờ giám định.
- Số dư quỹ theo sổ và số tiền mặt thực tế.

Chênh lệch phải được xác định theo từng giao dịch, từng mệnh giá và từng người xử lý. Không dùng tiền cá nhân để bù thiếu hoặc lấy tiền thừa của giao dịch khác để cân quỹ.

## 6. Bút toán và tác động đến số dư

### Nộp tiền mặt vào tài khoản

Khi khách hàng nộp 10.000.000 đồng và giao dịch được ghi sổ thành công, bút toán tổng quát:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền mặt tại quỹ/giao dịch viên | 10.000.000 | |
| Tiền gửi phải trả khách hàng | | 10.000.000 |

Số dư tiền gửi khách hàng tăng 10.000.000 đồng; tiền mặt vật chất tại quỹ tăng tương ứng. Nếu tài khoản bị phong tỏa hoặc có hạn chế, số dư sổ cái có thể tăng nhưng số dư khả dụng không nhất thiết tăng cùng mức.

### Rút tiền mặt từ tài khoản

Khi khách hàng rút 12.300.000 đồng và tiền được giao đầy đủ, bút toán tổng quát:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng | 12.300.000 | |
| Tiền mặt tại quỹ/giao dịch viên | | 12.300.000 |

Số dư tiền gửi khách hàng giảm 12.300.000 đồng; tiền mặt tại quỹ giảm tương ứng. Nếu tài khoản có hạn mức thấu chi, phải kiểm tra phần sử dụng thấu chi theo điều kiện sản phẩm trước khi cho phép rút.

### Điều chuyển tiền nội bộ giữa các quỹ

Điều chuyển tiền giữa quỹ chính và quỹ giao dịch viên không làm thay đổi số dư khách hàng. Bút toán nội bộ tổng quát có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền mặt tại quỹ giao dịch viên nhận | Số tiền chuyển | |
| Tiền mặt tại quỹ chính giao | | Số tiền chuyển |

Tổng tiền mặt toàn ngân hàng không đổi; chỉ thay đổi vị trí/quỹ chịu trách nhiệm. Cách hạch toán chi tiết tùy hệ thống tài khoản và quy trình kế toán của ngân hàng.

### Chênh lệch quỹ

Nếu kiểm kê cuối ca phát hiện thiếu hoặc thừa tiền, không được ghi trực tiếp vào tài khoản khách hàng để cân quỹ. Cần lập biên bản, xác định giao dịch liên quan, kiểm tra chứng từ, máy đếm, camera hoặc nhật ký theo quyền được phép và chuyển cấp có thẩm quyền.

Khoản chênh lệch được theo dõi qua tài khoản chờ xử lý/tài khoản chênh lệch theo quy định kế toán của ngân hàng. Khi xác định nguyên nhân và trách nhiệm, thực hiện bút toán xử lý đúng đối tượng, có phê duyệt và tham chiếu vụ việc. Không tự kết luận nhân viên phải bù tiền hoặc khách hàng phải chịu thiếu tiền khi chưa điều tra.

### Giao dịch nộp tiền có số tiền kiểm đếm khác khai báo

Nếu khách hàng khai nộp 10.000.000 đồng nhưng xác nhận chỉ nộp 9.800.000 đồng, bút toán ghi nhận theo số tiền 9.800.000 đồng. Phần thiếu 200.000 đồng không tạo bút toán. Nếu khách hàng không đồng ý và nhận lại toàn bộ tiền, không ghi Có tiền gửi; quỹ phải phản ánh đúng số tiền đã hoàn lại và không giữ tiền ngoài sổ.

Nếu khách hàng khai nộp 10.000.000 đồng nhưng kiểm đếm thừa 200.000 đồng, chỉ ghi Có 10.000.000 đồng khi khách hàng xác nhận nộp đúng số đó và 200.000 đồng được trả lại. Nếu khách hàng xác nhận nộp toàn bộ 10.200.000 đồng, chứng từ và bút toán phải ghi nhận đúng 10.200.000 đồng.

## 7. Quyền phê duyệt và kiểm soát giao dịch tiền mặt

Quyền thực hiện giao dịch tiền mặt phụ thuộc loại giao dịch, số tiền, loại tiền, trạng thái tài khoản, người thực hiện và quy định quỹ. Một giao dịch có thể cần nhân viên tiếp nhận, giao dịch viên kiểm đếm, kiểm soát viên phê duyệt và thủ quỹ giao nhận.

| Vai trò | Trách nhiệm nghiệp vụ |
|---|---|
| Nhân viên tiếp nhận | Xác định yêu cầu, người giao/nhận và thông tin tài khoản |
| Giao dịch viên | Kiểm đếm, lập chứng từ, nhập cơ cấu mệnh giá và xử lý tiền theo quyền |
| Kiểm soát viên | Kiểm tra hồ sơ, số tiền, hạn mức và phê duyệt giao dịch thuộc ngưỡng |
| Thủ quỹ/quản lý quỹ | Bàn giao tiền, tiếp quỹ, nhận quỹ và xác nhận tồn quỹ |
| Người xử lý tra soát | Điều tra chênh lệch, giao dịch chưa rõ kết quả và sai lệch quỹ |

Ngưỡng phê duyệt cần được cấu hình theo chính sách của ngân hàng; không tự đặt một mức tiền chung cho mọi loại giao dịch. Với giao dịch có dấu hiệu bất thường, chênh lệch kiểm đếm, tờ nghi giả hoặc vượt quyền giao dịch viên, phải chuyển đúng cấp.

Trước khi ghi sổ hoặc giao tiền, cần kiểm tra:

- Danh tính và quyền của người nộp/rút.
- Tài khoản và loại tiền chính xác.
- Số dư khả dụng, hạn mức và khoản phong tỏa/giữ.
- Số tiền theo cơ cấu mệnh giá và tổng tiền thực tế.
- Ngưỡng phê duyệt, người duyệt và quy tắc kiểm đếm kép.
- Trạng thái của mã giao dịch để tránh xử lý lặp.

## 8. Phân biệt gửi lại một giao dịch và hai giao dịch tiền mặt hợp lệ

Trong giao dịch tiền mặt, phải phân biệt việc gửi lại cùng yêu cầu do lỗi phản hồi với hai lần nộp/rút tiền thực tế và có chỉ thị riêng. Cùng tài khoản, cùng số tiền và cùng thời điểm gần nhau chưa đủ để kết luận giao dịch trùng.

### Gửi lại cùng một yêu cầu nộp tiền

Khách hàng đã giao một bó tiền 10.000.000 đồng. Giao dịch viên kiểm đếm, lập phiếu thu và hệ thống đã ghi Có tài khoản nhưng màn hình quầy bị timeout trước khi hiển thị kết quả. Nhân viên không được tạo phiếu thu mới hoặc ghi Có thêm lần nữa. Phải tra cứu mã giao dịch gốc, kiểm tra trạng thái ghi sổ và đối chiếu số tiền vật chất đang có tại quầy.

Nếu giao dịch đã ghi sổ, in hoặc cấp lại chứng từ theo quy trình từ mã gốc. Nếu chưa ghi sổ nhưng tiền vẫn đang được ngân hàng giữ, tiếp tục xử lý chính giao dịch đó hoặc hủy và hoàn tiền theo quy định. Không yêu cầu khách hàng giao lại cùng bó tiền chỉ vì màn hình chưa trả kết quả.

### Hai lần nộp tiền riêng biệt

Khách hàng có thể chủ động nộp 10.000.000 đồng buổi sáng và 10.000.000 đồng buổi chiều bằng hai lần giao tiền riêng, có hai chỉ thị và hai lần kiểm đếm. Nếu cả hai giao dịch đều hợp lệ, tài khoản được ghi Có tổng cộng 20.000.000 đồng. Đây là hai khoản nộp riêng, không phải ghi Có trùng.

### Gửi lại cùng một yêu cầu rút tiền

Khách hàng yêu cầu rút 5.000.000 đồng. Tiền đã được giao và khách hàng đã nhận, nhưng màn hình quầy mất kết nối trước khi hiện thông báo hoàn tất. Nếu nhân viên gửi lại cùng yêu cầu và hệ thống tạo thêm một lần chi tiền, khách hàng có thể nhận 10.000.000 đồng trong khi chỉ có một chỉ thị. Cần tra cứu mã gốc, kiểm tra bút toán ghi Nợ, phiếu chi, số tiền xuất khỏi quỹ và xác nhận giao tiền trước khi thao tác tiếp.

### Hai lần rút tiền hợp lệ

Khách hàng chủ động yêu cầu rút 5.000.000 đồng hai lần riêng biệt, xác nhận từng lần và đáp ứng số dư/hạn mức. Hai giao dịch có hai mã riêng, hai lần xuất tiền và hai lần ghi Nợ là hợp lệ. Không gộp hai giao dịch chỉ vì cùng số tiền, cùng người nhận và cùng tài khoản.

| Dấu hiệu | Gửi lại cùng một yêu cầu | Hai giao dịch riêng |
|---|---|---|
| Chỉ thị của khách hàng | Một yêu cầu bị gửi lại do timeout/mất phản hồi | Hai yêu cầu được xác nhận riêng |
| Mã giao dịch | Cùng mã gốc | Hai mã độc lập |
| Tiền vật chất | Một lần nhận hoặc một lần giao tiền | Hai lần nhận hoặc giao tiền riêng |
| Ghi sổ | Tối đa một lần ghi Có/ghi Nợ | Mỗi giao dịch một lần nếu hợp lệ |
| Đối soát | Tra cứu lệnh gốc và chứng từ tiền mặt | Đối chiếu từng mã với từng lần kiểm đếm/giao nhận |

Nếu hai mã giao dịch khác nhau nhưng chỉ có một lần tiền mặt thực sự được giao/nhận, cần điều tra trước khi kết luận. Nếu cùng một mã nhưng có hai lần tiền mặt thực tế, phải kiểm tra lỗi tạo lệnh hoặc chứng từ; không tự ghi sổ hai lần.

## 9. Giao dịch chưa rõ kết quả và đối soát cuối ngày

### Giao dịch tiền mặt chưa rõ kết quả

Giao dịch có thể ở trạng thái chưa rõ khi tiền đã được giao cho nhân viên nhưng hệ thống chưa xác nhận ghi sổ, hoặc giao dịch rút đã ghi Nợ nhưng chưa xác định khách hàng đã nhận đủ tiền hay chưa. Đây là tình huống phải tra soát, không được tự giả định thành công hoặc thất bại.

Thông tin cần đối chiếu:

- Mã giao dịch, mã yêu cầu, số tài khoản và khách hàng.
- Số tiền khai báo, số tiền kiểm đếm và số tiền khách hàng xác nhận.
- Cơ cấu mệnh giá, số tờ và loại tiền.
- Phiếu thu/phiếu chi, biên nhận, chữ ký và xác nhận của khách hàng.
- Thời điểm nhận tiền/giao tiền, thời điểm ghi sổ và trạng thái phê duyệt.
- Nhật ký máy đếm, thiết bị kiểm tiền và giao nhận quỹ theo quyền được phép.
- Bút toán tiền gửi và tài khoản tiền mặt; tồn quỹ thực tế của giao dịch viên.

Nếu là nộp tiền, xác định tiền đang ở quỹ, đang chờ xử lý hay đã ghi Có. Nếu là rút tiền, xác định tiền đã xuất khỏi quỹ, đã giao khách hàng hay còn trong quầy. Chỉ hoàn tất, hủy hoặc điều chỉnh sau khi có căn cứ.

### Đối soát cuối ngày

Đối soát tiền mặt phải kết nối ba nguồn: chứng từ giao dịch, sổ cái/tài khoản khách hàng và tiền vật chất theo mệnh giá. Các trường hợp cần phát hiện:

- Tổng mệnh giá trên phiếu kiểm đếm không bằng số tiền ghi Có/ghi Nợ.
- Số tiền khách hàng xác nhận khác số tiền được ghi sổ.
- Phiếu thu đã ghi Có nhưng tiền mặt không tăng tương ứng trong quỹ.
- Tiền đã nhận nhưng giao dịch chưa ghi Có hoặc đang nằm ngoài trạng thái chờ được quản lý.
- Phiếu chi đã ghi Nợ nhưng tiền chưa giao hoặc giao không đủ.
- Tiền đã giao nhưng không có bút toán ghi Nợ tương ứng.
- Một mã giao dịch có nhiều lần ghi sổ hoặc nhiều lần xuất/nhận tiền.
- Hai giao dịch hợp lệ bị gộp nhầm hoặc một giao dịch bị tách thành hai phiếu.
- Tồn quỹ theo mệnh giá khác với kiểm đếm thực tế.
- Tiền nghi giả, tiền hư hỏng hoặc tiền chờ xử lý bị trộn vào tồn quỹ khả dụng.

Mỗi sai lệch cần có mã vụ việc, mã giao dịch, tài khoản, số tiền, loại tiền, cơ cấu mệnh giá, người thực hiện, người kiểm soát, nguyên nhân, người xử lý và kết quả. Bút toán điều chỉnh phải tham chiếu giao dịch gốc, có phê duyệt và không sửa trực tiếp số dư tổng.

### Khi tải giao dịch tăng cao

Ngân hàng cần xác định mục tiêu thời gian phục vụ tại quầy theo loại giao dịch và độ phức tạp kiểm đếm. Theo dõi thời gian p95/p99 cho tiếp nhận, đếm, kiểm tra, phê duyệt và ghi sổ; tỷ lệ đếm lại, tỷ lệ chênh lệch, số giao dịch chờ xác nhận, timeout và sai lệch quỹ.

Trong giờ cao điểm:

- Không bỏ bước kiểm đếm hoặc xác nhận với khách hàng để rút ngắn thời gian.
- Tổng tiền theo mệnh giá phải khớp số tiền giao dịch trước khi ghi sổ.
- Tiền đã dành cho một lệnh rút không được dùng cho lệnh khác.
- Một yêu cầu gửi lại không được tạo thêm phiếu thu/phiếu chi hoặc bút toán.
- Hai giao dịch tiền mặt riêng biệt phải được ghi nhận độc lập.
- Khi timeout, nhân viên tra cứu mã giao dịch gốc và kiểm tra tiền vật chất trước khi tiếp tục.
- Số dư khách hàng, tiền mặt tại quầy và sổ quỹ phải nhất quán sau mỗi giao dịch hoàn tất.
- Giao dịch chưa rõ kết quả phải được giữ trong danh sách tra soát, có người phụ trách và thời hạn xử lý.

Tốc độ phục vụ phải được đánh giá cùng độ chính xác kiểm đếm, tỷ lệ chênh lệch quỹ và khả năng truy vết. Không đạt yêu cầu nếu quầy xử lý nhanh nhưng phải điều chỉnh số dư hoặc tồn quỹ thường xuyên do thiếu kiểm soát.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra kết quả kiểm đếm, xác nhận khách hàng, bút toán và tiền vật chất. Ngưỡng phê duyệt, tiêu chuẩn tiền không đủ điều kiện lưu thông và cách xử lý tiền nghi giả phải theo quy định hiện hành cùng chính sách ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CASH-01 | Nhập cơ cấu 10 tờ 500.000, 20 tờ 200.000 và 10 tờ 100.000 đồng | Tổng được tính đúng 10.000.000 đồng, tổng số tờ là 40 |
| CASH-02 | Tổng theo mệnh giá không khớp số tiền khai báo | Hiển thị chênh lệch; chưa ghi sổ trước khi khách hàng xác nhận số tiền cuối |
| CASH-03 | Khách hàng khai nộp 10 triệu, kiểm đếm được 9,8 triệu | Chỉ ghi Có 9,8 triệu nếu khách hàng đồng ý; không tự ghi Có 10 triệu |
| CASH-04 | Khách hàng bổ sung phần thiếu | Kiểm đếm phần bổ sung và ghi Có đúng tổng tiền hợp lệ đã xác nhận |
| CASH-05 | Khách hàng không đồng ý kết quả kiểm đếm | Dừng giao dịch, kiểm đếm lại/lập biên bản; không ghi Có số tiền đang tranh chấp |
| CASH-06 | Kiểm đếm thừa so với khai báo | Thông báo và xin xác nhận; phần thừa được trả lại hoặc ghi nhận thêm theo lựa chọn hợp lệ |
| CASH-07 | Tổng tiền đúng nhưng cơ cấu mệnh giá khác khai báo | Cập nhật cơ cấu thực tế; tiếp tục nếu nghiệp vụ không yêu cầu cơ cấu cố định và khách hàng xác nhận |
| CASH-08 | Có tờ nghi giả hoặc không đủ tiêu chuẩn | Tách riêng, xử lý theo quy định; không cộng vào tiền hợp lệ để ghi Có |
| CASH-09 | Nộp tiền mặt 10 triệu đồng được ghi sổ | Tài khoản khách hàng tăng 10 triệu; quỹ tiền mặt tăng tương ứng; bút toán cân đối |
| CASH-10 | Rút tiền 12,3 triệu đồng theo cơ cấu đã xác nhận | Ghi Nợ đúng 12,3 triệu; quỹ giảm đúng 12,3 triệu và cơ cấu giao khớp |
| CASH-11 | Không đủ mệnh giá theo yêu cầu rút | Đề xuất cơ cấu khác có cùng tổng tiền; chỉ thực hiện sau khi khách hàng đồng ý |
| CASH-12 | Số dư sổ cái đủ nhưng số dư khả dụng không đủ | Từ chối hoặc xử lý theo hạn mức được phép; không chi dựa riêng vào số dư sổ cái |
| CASH-13 | Giao dịch vượt ngưỡng phê duyệt của giao dịch viên | Chuyển đúng cấp duyệt trước bước ghi sổ/chi tiền theo quy trình |
| CASH-14 | Điều chuyển tiền giữa quỹ chính và quỹ giao dịch viên | Tổng tiền toàn hệ thống không đổi; số tờ, số tiền và hai bên giao nhận khớp |
| CASH-15 | Cuối ca, tổng quỹ theo mệnh giá khác sổ quỹ | Tạo vụ việc chênh lệch, kiểm đếm lại và xử lý có phê duyệt |
| CASH-16 | Một phiếu thu đã ghi Có nhưng màn hình timeout, nhân viên gửi lại cùng mã | Tra cứu lệnh gốc; không tạo phiếu thu hoặc ghi Có lần hai |
| CASH-17 | Hai lần nộp tiền riêng, cùng số tiền vào cùng tài khoản | Hai mã giao dịch và hai lần kiểm đếm; ghi Có hai lần nếu đều hợp lệ |
| CASH-18 | Một phiếu chi đã ghi Nợ và tiền đã giao, màn hình timeout | Tra cứu mã gốc; không giao tiền lần hai |
| CASH-19 | Hai lần rút riêng có hai chỉ thị và hai lần giao tiền | Hai lần ghi Nợ và hai lần xuất quỹ riêng nếu đủ điều kiện |
| CASH-20 | Tiền đã nhận nhưng chưa ghi Có do giao dịch chưa rõ kết quả | Theo dõi tiền trong trạng thái chờ; không để tiền ngoài quỹ hoặc ghi Có khi chưa đủ căn cứ |
| CASH-21 | Giao dịch rút đã ghi Nợ nhưng chưa xác định khách hàng đã nhận tiền | Chuyển tra soát; đối chiếu phiếu chi, xác nhận giao nhận và quỹ trước điều chỉnh |
| CASH-22 | Đối soát phát hiện tổng mệnh giá không khớp bút toán | Truy được mã giao dịch và lập điều chỉnh có tham chiếu, phê duyệt |
| CASH-23 | Tải cao gây timeout trong khi tiền đã được nhận/giao | Giữ mã giao dịch, kiểm tra tiền vật chất và trạng thái ghi sổ; không xử lý lặp |
| CASH-24 | Tiền khác loại tiền tệ được nộp cùng lúc | Tách theo từng loại tiền; chỉ quy đổi khi có tỷ giá và giao dịch quy đổi hợp lệ |

Một ca nghiệm thu phải kiểm tra đồng thời số tiền khai báo, cơ cấu mệnh giá, tổng tiền kiểm đếm, số tiền khách hàng xác nhận, số tiền ghi sổ, bút toán, số dư tài khoản và tồn quỹ vật chất. Với giao dịch có chênh lệch hoặc chưa rõ kết quả, phải kiểm tra cả chứng từ, mã tham chiếu và người chịu trách nhiệm xử lý.

## 11. Những lỗi nghiệp vụ cần tránh

- Ghi Có theo số tiền khách hàng khai báo khi tiền thực tế nhận được ít hơn.
- Tự tăng số tiền ghi Có khi kiểm đếm thừa mà chưa có xác nhận của khách hàng.
- Chỉ lưu tổng tiền mà không lưu số tờ theo mệnh giá khi nghiệp vụ cần quản lý cơ cấu.
- Cộng nhiều loại tiền tệ trực tiếp mà không tách loại tiền và quy đổi.
- Coi kết quả máy đếm là đủ mà không xử lý tờ nghi giả, tờ hư hỏng hoặc tờ bị loại.
- Ghi sổ trước khi chênh lệch được khách hàng xác nhận và giao dịch được phê duyệt.
- Chi tiền theo cơ cấu khác mà khách hàng chưa đồng ý.
- Giao tiền hoặc ghi Nợ lần hai khi cùng một yêu cầu được gửi lại do timeout.
- Gộp hai lần nộp/rút riêng biệt thành một giao dịch chỉ vì cùng số tiền và tài khoản.
- Điều chuyển quỹ không có kiểm đếm, chứng từ và xác nhận hai bên.
- Dùng tiền cá nhân hoặc tiền của giao dịch khác để bù chênh lệch quỹ.
- Sửa số dư khách hàng để cân tồn quỹ mà không truy nguyên bút toán.
- Đóng giao dịch chưa rõ kết quả khi chưa xác định tiền đang ở quỹ hay đã giao khách hàng.

Giao dịch tiền mặt đạt yêu cầu khi số tiền theo mệnh giá khớp với tiền kiểm đếm, khách hàng xác nhận đúng số tiền cuối cùng, chứng từ và bút toán phản ánh đúng số tiền đã nhận/giao, đồng thời tồn quỹ vật chất khớp với sổ quỹ. Mọi chênh lệch phải có nguyên nhân, bằng chứng, người chịu trách nhiệm và kết quả xử lý có thể đối soát.
