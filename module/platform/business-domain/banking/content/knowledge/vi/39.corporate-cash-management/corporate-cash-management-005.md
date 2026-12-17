# Phân bổ tiền từ tài khoản trung tâm cho đơn vị thành viên

Quản lý ngân quỹ tập trung cho phép doanh nghiệp gom tiền về tài khoản trung tâm rồi phân bổ lại cho các đơn vị thành viên theo nhu cầu thanh toán, ngân sách và mức ưu tiên. Ngân hàng cung cấp tài khoản, dịch vụ chuyển tiền, hạn mức, lịch chuyển và thông tin số dư để doanh nghiệp điều phối nguồn tiền. Mỗi khoản phân bổ phải có đơn vị nhận, mục đích, số tiền, căn cứ ủy quyền, thời điểm và trạng thái riêng.

Cần phân biệt quyết định phân bổ với giao dịch chuyển tiền đã hoàn tất. Một đề nghị được duyệt có thể chỉ giữ chỗ ngân quỹ; tiền chỉ thực sự rời tài khoản trung tâm khi lệnh được ghi nợ theo quy tắc. Một lô phân bổ cho nhiều đơn vị có thể có một số lệnh thành công, một số lệnh chờ hoặc bị từ chối. Không đánh dấu cả lô hoàn tất nếu một đơn vị chưa nhận được tiền.

Bài này dùng mô hình tài khoản trung tâm phân phối tiền cho ba đơn vị A, B và C. Trọng tâm là quyền sử dụng nguồn tiền, số dư dự trữ, hạn mức từng đơn vị, thứ tự ưu tiên, bút toán, xử lý lệnh đồng thời và đối soát. Nếu các đơn vị là công ty con có tư cách pháp nhân riêng, cần thêm thỏa thuận điều chuyển vốn/cho vay nội bộ hoặc căn cứ thanh toán phù hợp; quan hệ cùng tập đoàn không tự tạo quyền sử dụng tiền của nhau.

## 1. Phân biệt tài khoản trung tâm, đơn vị thành viên và chủ thể pháp lý

Một nhóm doanh nghiệp có thể tổ chức ngân quỹ theo các mô hình khác nhau:

| Mô hình | Chủ tài khoản | Bản chất phân bổ |
|---|---|---|
| Một pháp nhân, nhiều đơn vị hạch toán phụ thuộc | Cùng một pháp nhân đứng tên các tài khoản. | Điều chuyển tiền giữa các tài khoản của cùng chủ thể; đơn vị nhận có thể chỉ là trung tâm chi phí/đơn vị kinh doanh. |
| Công ty mẹ và công ty con | Mỗi công ty là chủ tài khoản riêng. | Dòng tiền giữa các pháp nhân; cần căn cứ như khoản vay nội bộ, ứng vốn, thanh toán thay, phân phối vốn hoặc thỏa thuận quản lý ngân quỹ. |
| Tập đoàn dùng tài khoản trung tâm và tài khoản thành viên được ủy quyền | Chủ tài khoản trung tâm và chủ tài khoản thành viên có thể khác nhau. | Ngân hàng thực hiện lệnh theo ủy quyền và hồ sơ pháp lý đã được xác minh. |
| Cash pooling vật lý | Các tài khoản thực sự chuyển tiền về hoặc đi từ tài khoản chủ. | Có dòng tiền và bút toán chuyển giữa tài khoản. |
| Cash pooling danh nghĩa | Số dư được tổng hợp để tính lãi/định giá theo thỏa thuận, không nhất thiết chuyển tiền thực tế. | Không được coi là đã phân bổ tiền vào tài khoản thành viên nếu không có giao dịch ghi có. |

Trong bài này, “đơn vị thành viên” là đơn vị nhận tiền theo danh sách tài khoản và chỉ thị đã đăng ký. Đơn vị có thể cùng pháp nhân hoặc là pháp nhân riêng. Trước khi xử lý, ngân hàng phải xác minh chủ tài khoản trung tâm, chủ tài khoản nhận, phạm vi ủy quyền và căn cứ điều chuyển tiền.

Không dùng mã tập đoàn hoặc quan hệ công ty mẹ/con làm bằng chứng duy nhất để ghi nợ tài khoản trung tâm. Người đại diện của công ty mẹ không mặc nhiên có quyền sử dụng tiền gửi thuộc sở hữu công ty con.

## 2. Hồ sơ dịch vụ ngân quỹ tập trung

Hồ sơ cần cho phép ngân hàng xác định ai được lập lệnh, tài khoản nào được sử dụng, đơn vị nào được nhận và điều kiện phân bổ. Các dữ liệu trọng tâm:

| Nhóm thông tin | Nội dung cần quản lý |
|---|---|
| Khách hàng tổ chức | CIF, tên pháp lý, mã số doanh nghiệp, người đại diện và tình trạng định danh. |
| Cấu trúc tập đoàn | Công ty mẹ, công ty con, đơn vị phụ thuộc và quan hệ giữa các chủ thể. |
| Tài khoản trung tâm | Chủ tài khoản, số tài khoản, đồng tiền, trạng thái, số dư và hạn chế. |
| Tài khoản thành viên | Chủ tài khoản, đơn vị nhận, ngân hàng, đồng tiền và trạng thái nhận tiền. |
| Ủy quyền | Người lập, người duyệt, tài khoản được sử dụng, đơn vị được nhận và thời hạn. |
| Quy tắc phân bổ | Thứ tự ưu tiên, mục đích, hạn mức, số dư dự trữ và cách xử lý thiếu tiền. |
| Hạn mức | Hạn mức mỗi đơn vị, mỗi lệnh, mỗi ngày và tổng nhóm. |
| Lịch vận hành | Lịch sweep, giờ cut-off, ngày nghỉ và tần suất phân bổ. |
| Căn cứ pháp lý | Thỏa thuận quản lý ngân quỹ, hợp đồng vay nội bộ, ủy quyền hoặc chỉ thị thanh toán. |
| Phê duyệt | Ma trận người lập/người kiểm soát/người duyệt và ngưỡng phê duyệt. |

Khi thay đổi chủ tài khoản, người đại diện, người duyệt, tài khoản thành viên hoặc thứ tự ưu tiên, ngân hàng cần xác minh và áp dụng ngày hiệu lực. Không cập nhật một tài khoản nhận mới chỉ từ email hoặc tệp danh sách chưa được xác thực.

## 3. Quyền sử dụng tài khoản trung tâm

Tài khoản trung tâm có thể chứa tiền của một pháp nhân hoặc tiền được tập trung theo thỏa thuận từ nhiều pháp nhân. Quyền ra lệnh phân bổ phải được xác định theo chủ tài khoản và văn bản ủy quyền.

Cần xác định:
- Ai là chủ sở hữu số tiền trên tài khoản trung tâm.
- Ai được lập lệnh phân bổ.
- Ai được duyệt lệnh và có cần hai hay nhiều chữ ký không.
- Người lập có được phân bổ đến mọi đơn vị hay chỉ một danh sách cụ thể.
- Người duyệt có giới hạn theo số tiền, đơn vị nhận hoặc mục đích không.
- Tài khoản thành viên có được phép nhận tiền từ tài khoản trung tâm không.
- Có cho phép thanh toán thay hoặc cho vay nội bộ giữa các pháp nhân không.
- Ủy quyền có ngày hết hạn, điều kiện thu hồi hoặc giới hạn đồng tiền không.
- Tài khoản có bị phong tỏa, cầm cố, hạn chế hoặc có lệnh ưu tiên khác không.

Ví dụ công ty mẹ M đứng tên tài khoản trung tâm, công ty con A/B/C đứng tên các tài khoản nhận. Nếu ngân hàng chuyển tiền từ M sang A/B/C, hồ sơ phải có căn cứ để M thực hiện các khoản chuyển này và xác định bản chất giữa các pháp nhân. Ngân hàng kiểm tra quyền của M và tính hợp lệ của chỉ thị; ngân hàng không tự kết luận đây là vốn góp, khoản vay hay chi phí của doanh nghiệp nếu hồ sơ không xác định.

## 4. Phân biệt yêu cầu phân bổ, phê duyệt, giữ chỗ và chuyển tiền

Một lô phân bổ có thể đi qua các mốc:

1. Đơn vị thành viên gửi nhu cầu vốn hoặc bộ phận ngân quỹ lập kế hoạch.
2. Bộ phận ngân quỹ kiểm tra số dư, khoản giữ, nghĩa vụ sắp đến hạn và mức dự trữ.
3. Hệ thống đề xuất phân bổ theo thứ tự ưu tiên và hạn mức.
4. Người có thẩm quyền duyệt tổng lô hoặc từng đơn vị.
5. Ngân hàng tiếp nhận chỉ thị chuyển tiền.
6. Tiền được giữ chỗ hoặc ghi nợ theo quy tắc sản phẩm.
7. Từng lệnh thành viên được chuyển và ghi có.
8. Ngân hàng cập nhật kết quả từng lệnh và tổng lô.
9. Doanh nghiệp đối chiếu số dư, mục đích và xác nhận của đơn vị nhận.

Cần quản lý riêng:
- Nhu cầu vốn: số tiền đơn vị đề nghị.
- Số tiền được duyệt: mức được phép cấp.
- Số tiền giữ chỗ: phần ngân quỹ đã dành cho lệnh nhưng chưa ghi nợ.
- Số tiền đã chuyển: phần thực tế được ghi nợ và ghi có theo trạng thái giao dịch.
- Số tiền chưa phân bổ: phần còn lại chưa có đơn vị nhận hoặc chưa đủ điều kiện.
- Số tiền bị từ chối/hoàn: phần không hoàn tất hoặc đã quay về.

Phê duyệt lô 1 tỷ đồng không có nghĩa ngân hàng đã chuyển 1 tỷ đồng. Nếu một lệnh thành viên thất bại, chỉ lệnh đó bị ảnh hưởng; các lệnh thành công vẫn giữ trạng thái và bút toán riêng.

## 5. Xác định số dư có thể phân bổ

Không sử dụng toàn bộ số dư sổ làm nguồn phân bổ. Ngân hàng cần xác định số dư khả dụng và mức dự trữ tối thiểu theo thỏa thuận.

Công thức quản trị minh họa:

**Số dư khả dụng = Số dư sổ − Khoản phong tỏa − Khoản giữ − Nghĩa vụ đã cam kết chiếm dụng số dư.**

**Số tiền có thể phân bổ = max(0, Số dư khả dụng − Mức dự trữ tối thiểu).**

Mức dự trữ có thể là số tiền cố định, tỷ lệ trên dòng tiền dự kiến hoặc mức thay đổi theo ngày. Quy tắc phải được khách hàng chấp thuận và xác định rõ thời điểm tính.

Ví dụ:
- Số dư sổ tài khoản trung tâm: 1.250.000.000 đồng.
- Khoản giữ cho một lệnh thanh toán nhà cung cấp đang chờ: 50.000.000 đồng.
- Số dư khả dụng: 1.200.000.000 đồng.
- Mức dự trữ tối thiểu: 200.000.000 đồng.
- Số tiền tối đa có thể phân bổ: 1.000.000.000 đồng.

Nếu có thêm một khoản giữ 100 triệu trước khi lệnh phân bổ được ghi nợ, số tiền có thể phân bổ phải được tính lại còn 900 triệu. Không dùng kết quả kiểm tra số dư cũ để chấp nhận nhiều lệnh đồng thời.

## 6. Hạn mức của từng đơn vị và toàn nhóm

Hạn mức có thể áp dụng ở nhiều cấp:

| Cấp hạn mức | Ví dụ kiểm soát |
|---|---|
| Tài khoản trung tâm | Số tiền tối đa được phân bổ trong ngày và số dư dự trữ tối thiểu. |
| Toàn tập đoàn | Tổng tiền được điều chuyển cho tất cả đơn vị trong ngày. |
| Đơn vị thành viên | Hạn mức theo ngày, theo tháng hoặc theo ngân sách. |
| Mỗi lệnh | Số tiền tối đa của một giao dịch chuyển. |
| Mục đích | Hạn mức riêng cho lương, thuế, nhà cung cấp hoặc chi phí vận hành. |
| Người lập/người duyệt | Giới hạn giá trị lệnh theo vai trò. |
| Đồng tiền | Giới hạn theo từng đồng tiền hoặc rủi ro quy đổi. |

Một đơn vị có hạn mức ngày 500 triệu nhưng chỉ được duyệt 450 triệu trong lô hiện tại thì số được chuyển không vượt 450 triệu. Nếu đơn vị đã nhận 300 triệu trước đó trong ngày, hệ thống phải tính phần hạn mức còn lại trước khi chấp nhận thêm lệnh.

Không chia một lệnh 600 triệu thành hai lệnh 300 triệu để né ngưỡng phê duyệt 500 triệu. Tổng lệnh liên quan cùng mục đích, đơn vị, người yêu cầu và ngày phải được tính theo quy tắc cộng dồn.

## 7. Quy tắc ưu tiên khi nguồn tiền không đủ

Khi tổng nhu cầu vượt số tiền có thể phân bổ, doanh nghiệp cần một quy tắc ưu tiên được phê duyệt. Các tiêu chí thường gặp:
- Nghĩa vụ pháp lý hoặc thanh toán bắt buộc có ngày đến hạn.
- Lương và quyền lợi người lao động.
- Thuế, bảo hiểm và khoản phải nộp.
- Thanh toán nhà cung cấp trọng yếu.
- Chi phí duy trì hoạt động thiết yếu.
- Đơn vị có dòng tiền thiếu hụt và không có nguồn thay thế.
- Thời điểm cần tiền và chi phí nếu chậm thanh toán.

Thứ tự phải do doanh nghiệp thiết lập và được ngân hàng ghi nhận theo thẩm quyền. Ngân hàng không tự quyết định khoản chi nào quan trọng hơn chỉ từ nội dung chuyển tiền.

Nếu các đơn vị cùng cấp ưu tiên, quy tắc có thể phân bổ theo tỷ lệ, theo thời điểm gửi yêu cầu hoặc theo tỷ lệ ngân sách. Cách xử lý phải công bố trước; không thay đổi tùy tiện giữa một lô đang xử lý.

## 8. Ví dụ xuyên suốt: phân bổ 1 tỷ đồng từ tài khoản trung tâm

Tập đoàn T sử dụng tài khoản trung tâm bằng VND. Hồ sơ và ủy quyền cho phép phân bổ đến ba tài khoản thành viên A, B và C. Các đơn vị đã gửi yêu cầu và được duyệt hạn mức như sau:

| Đơn vị | Số dư đầu kỳ (triệu) | Nhu cầu đề nghị (triệu) | Hạn mức còn lại (triệu) | Ưu tiên |
|---|---:|---:|---:|---:|
| A – Chi lương | 100 | 450 | 500 | 1 |
| B – Nhà cung cấp | 80 | 350 | 400 | 2 |
| C – Nghĩa vụ thuế | 20 | 250 | 250 | 3 |
| **Tổng** | **200** | **1.050** | **1.150** | |

Tài khoản trung tâm có:
- Số dư sổ 1.250 triệu đồng.
- Khoản giữ 50 triệu đồng cho giao dịch khác đang chờ.
- Số dư khả dụng 1.200 triệu đồng.
- Mức dự trữ tối thiểu 200 triệu đồng.
- Số tiền có thể phân bổ 1.000 triệu đồng.

Tổng nhu cầu của A, B và C là 1.050 triệu đồng, vượt số có thể phân bổ 50 triệu đồng. Quy tắc ưu tiên đã được tập đoàn phê duyệt là A trước, B tiếp theo, C sau cùng. Do đó:
- A nhận đủ 450 triệu đồng.
- B nhận đủ 350 triệu đồng.
- C nhận 200 triệu đồng, còn thiếu 50 triệu đồng so với yêu cầu.
- Tổng chuyển là 1.000 triệu đồng.
- Tài khoản trung tâm giữ lại 200 triệu đồng khả dụng, ngoài khoản giữ 50 triệu đồng đã tồn tại.

Không ghi nhận C đã nhận đủ 250 triệu đồng. Phần 50 triệu chưa được cấp phải ở trạng thái chưa phân bổ/thiếu nguồn và chờ quyết định mới.

## 9. Bảng phân bổ và số dư sau giao dịch

| Tài khoản | Số dư trước (triệu) | Ghi nợ/ghi có (triệu) | Số dư sau (triệu) |
|---|---:|---:|---:|
| Trung tâm T | 1.250 | -1.000 | 250 |
| Thành viên A | 100 | +450 | 550 |
| Thành viên B | 80 | +350 | 430 |
| Thành viên C | 20 | +200 | 220 |
| **Tổng số dư** | **1.450** | **0** | **1.450** |

Tổng tiền gửi trong ví dụ không thay đổi vì đây là chuyển khoản nội bộ giữa các tài khoản trong cùng ngân hàng. Chỉ số dư từng tài khoản thay đổi. Nếu có phí chuyển tiền, khoản phí là giao dịch riêng và làm giảm thêm tài khoản chịu phí; không gộp phí vào số tiền phân bổ cho đơn vị nhận.

Sau giao dịch:
- Số dư sổ tài khoản trung tâm còn 250 triệu đồng.
- Khoản giữ đang chờ vẫn là 50 triệu đồng.
- Số dư khả dụng tài khoản trung tâm còn 200 triệu đồng.
- A, B, C lần lượt tăng 450, 350 và 200 triệu đồng.
- Còn thiếu 50 triệu đồng nhu cầu của C; không phát sinh dư nợ ngân hàng nếu ngân hàng không cấp tín dụng riêng.

## 10. Bút toán ngân hàng khi chuyển tiền nội bộ

Giả định cả bốn tài khoản đều mở tại cùng ngân hàng và ngân hàng ghi sổ thành công ba lệnh thành viên. Từ góc độ ngân hàng, tiền gửi khách hàng là khoản nợ phải trả. Ghi nợ tài khoản trung tâm làm giảm nghĩa vụ tiền gửi của ngân hàng với T; ghi có tài khoản thành viên làm tăng nghĩa vụ tiền gửi với A/B/C.

Bút toán tổng hợp minh họa:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản trung tâm T | Tiền gửi khách hàng T: 1.000.000.000 | |
| Ghi có tài khoản A | | Tiền gửi khách hàng A: 450.000.000 |
| Ghi có tài khoản B | | Tiền gửi khách hàng B: 350.000.000 |
| Ghi có tài khoản C | | Tiền gửi khách hàng C: 200.000.000 |
| **Tổng** | **1.000.000.000** | **1.000.000.000** |

Bút toán thực tế có thể được ghi theo từng lệnh thành viên thay vì một bút toán tổng. Mỗi lệnh phải có mã tham chiếu riêng và liên kết về lô phân bổ chung.

Nếu tài khoản trung tâm và tài khoản thành viên thuộc cùng một pháp nhân, doanh nghiệp có thể chỉ cần ghi nhận điều chuyển giữa các tài khoản tiền gửi hoặc đơn vị nội bộ. Nếu tài khoản thành viên thuộc pháp nhân khác, doanh nghiệp cần hạch toán khoản phải thu/phải trả nội bộ, khoản vay/ứng vốn hoặc bản chất giao dịch phù hợp theo thỏa thuận. Đây là sổ kế toán của doanh nghiệp; ngân hàng chỉ ghi nhận các khoản tiền gửi và giao dịch thanh toán theo hồ sơ được phép.

## 11. Bút toán và phí dịch vụ

Nếu ngân hàng thu phí chuyển tiền từ tài khoản trung tâm, cần xác định:
- Bên chịu phí là công ty mẹ hay đơn vị nhận.
- Phí tính theo từng lệnh, theo lô hay theo gói dịch vụ.
- Phí có thuế hay không.
- Thời điểm thu và biểu phí có hiệu lực.
- Retry cùng lệnh có phát sinh phí lần nữa không.
- Lệnh bị từ chối hoặc hoàn có được hoàn phí không.

Ví dụ ngân hàng thu phí 2.000 đồng cho mỗi lệnh thành công và tập đoàn chịu phí. Có ba lệnh thành công, tổng phí 6.000 đồng. Nếu thu phí từ tài khoản trung tâm, số dư sổ tài khoản trung tâm còn 249.994.000 đồng sau khi chuyển 1 tỷ và thu phí 6.000 đồng. Tổng số dư tiền gửi trong ngân hàng giảm 6.000 đồng do ngân hàng ghi nhận phí theo chính sách. Phí không được cộng vào số tiền ghi có của A/B/C.

Nếu lệnh C bị từ chối trước khi ghi sổ, không tính phí như lệnh thành công trừ khi biểu phí có quy định phí xử lý riêng và khách hàng đã chấp thuận.

## 12. Khác biệt giữa cùng pháp nhân và công ty con riêng pháp nhân

Đây là điểm quan trọng khi phân bổ tiền trong tập đoàn:

**Cùng một pháp nhân:** Tài khoản trung tâm và tài khoản thành viên cùng thuộc một công ty. Việc chuyển tiền thường là điều chuyển tiền giữa các tài khoản; phân bổ ngân sách nội bộ không làm phát sinh khoản vay giữa hai pháp nhân.

**Khác pháp nhân:** Tài khoản trung tâm thuộc công ty mẹ, tài khoản thành viên thuộc công ty con. Việc chuyển tiền có thể là:
- Khoản vay nội bộ.
- Ứng vốn hoặc tài trợ vốn lưu động.
- Thanh toán thay nghĩa vụ của công ty con.
- Phân phối lợi nhuận hoặc giao dịch vốn nếu đủ điều kiện.
- Điều chuyển theo hợp đồng quản lý ngân quỹ.

Mỗi bản chất có yêu cầu chứng từ, phê duyệt, thuế, lãi suất, kỳ hạn và hạch toán riêng. Không dùng chung một mã “phân bổ ngân quỹ” để che khuất bản chất pháp lý. Nếu là khoản vay nội bộ, cần có thỏa thuận về gốc, lãi, thời hạn và trả nợ; nếu là thanh toán thay, cần có chứng từ nghĩa vụ được thanh toán.

Ngân hàng cần kiểm tra chỉ thị và hồ sơ theo phạm vi dịch vụ, nhưng không tự soạn hoặc quyết định bản chất giao dịch giữa các công ty.

## 13. Cơ chế phân bổ một phần và phần chưa đáp ứng

Nếu tổng nhu cầu lớn hơn số tiền có thể phân bổ, ngân hàng phải áp dụng quy tắc đã được duyệt. Có thể:
- Phân bổ đầy đủ cho các đơn vị ưu tiên cao rồi phần còn lại cho đơn vị sau.
- Phân bổ theo tỷ lệ trong cùng cấp ưu tiên.
- Giữ lại toàn bộ lô nếu không đơn vị nào được phép nhận một phần.
- Chỉ chuyển các lệnh được duyệt độc lập; phần còn thiếu chờ lệnh mới.

Trong ví dụ, C đề nghị 250 triệu nhưng chỉ nhận 200 triệu. Hệ thống cần lưu:
- Nhu cầu của C: 250 triệu.
- Hạn mức của C: 250 triệu.
- Số được duyệt trong lô: tối đa 250 triệu.
- Số tiền có thể cấp sau khi ưu tiên A và B: 200 triệu.
- Số đã chuyển: 200 triệu.
- Số chưa đáp ứng: 50 triệu.
- Lý do: nguồn phân bổ còn lại không đủ theo thứ tự ưu tiên.

Không tự tăng hạn mức C hoặc rút bớt tiền đã được duyệt cho A/B sau khi các lệnh đã ghi sổ. Muốn phân bổ thêm 50 triệu cho C phải có nguồn mới, kiểm tra lại dự trữ, hạn mức và phê duyệt.

## 14. Lệnh chuyển thành viên và trạng thái từng đơn vị

Một lô phân bổ cần có mã lô chung và mã lệnh con cho từng đơn vị:

| Mã lô | Mã lệnh con | Đơn vị | Số tiền | Trạng thái ví dụ |
|---|---|---|---:|---|
| BATCH-001 | PAY-A-001 | A | 450.000.000 | Đã ghi có |
| BATCH-001 | PAY-B-001 | B | 350.000.000 | Đã ghi có |
| BATCH-001 | PAY-C-001 | C | 200.000.000 | Đã ghi có một phần so với nhu cầu |
| BATCH-001 | UNALLOC-C | C | 50.000.000 | Chưa phân bổ do thiếu nguồn |

Trạng thái lô có thể là:
- Mới tạo.
- Chờ phê duyệt.
- Đã duyệt.
- Đang giữ chỗ.
- Đang thực hiện.
- Hoàn tất một phần.
- Hoàn tất.
- Bị từ chối.
- Đang đối soát.
- Đã hủy.

Mỗi lệnh con có trạng thái riêng:
- Chờ gửi.
- Đang xử lý.
- Đã ghi nợ tài khoản trung tâm.
- Đã ghi có tài khoản thành viên.
- Bị từ chối.
- Chưa rõ kết quả.
- Đã hoàn/đảo.

Không đánh dấu BATCH-001 hoàn tất nếu một lệnh con còn đang chờ hoặc chưa rõ kết quả. Nếu A và B đã nhận tiền nhưng C bị từ chối, không đảo A/B chỉ để đưa trạng thái lô về thất bại; xử lý phần C theo trạng thái thực tế.

## 15. Sweep tự động và phân bổ theo yêu cầu

Có thể triển khai nhiều cách phân bổ:

| Cách thức | Mô tả | Kiểm soát |
|---|---|---|
| Phân bổ theo yêu cầu | Đơn vị gửi nhu cầu; ngân quỹ duyệt và chuyển. | Kiểm tra hồ sơ, hạn mức, ưu tiên và số dư trước mỗi lô. |
| Sweep theo lịch | Tự động chuyển tiền theo lịch cố định hoặc ngưỡng số dư. | Kiểm tra số dư dự trữ, tài khoản nhận và ngày hiệu lực quy tắc. |
| Sweep theo ngưỡng | Khi số dư tài khoản thành viên vượt/ngang ngưỡng, tiền được chuyển về trung tâm hoặc ngược lại. | Ngưỡng tối thiểu/tối đa, số tiền giữ lại và giới hạn từng ngày. |
| Phân bổ theo tỷ lệ | Chia số tiền theo tỷ lệ ngân sách hoặc nhu cầu được duyệt. | Tổng tỷ lệ bằng 100%, xử lý làm tròn và phần thiếu nguồn. |
| Phân bổ theo mức ưu tiên | Cấp lần lượt theo thứ tự nghĩa vụ. | Thứ tự được phê duyệt, không thay đổi giữa lô. |

Sweep tự động không có nghĩa ngân hàng được tự ý chuyển tiền bất kỳ lúc nào. Phải có ủy quyền hợp lệ, lịch, ngưỡng, tài khoản và quy tắc đã đăng ký. Khi ủy quyền hết hạn, tài khoản bị phong tỏa hoặc điều kiện dự trữ không đạt, sweep phải dừng hoặc chuyển trạng thái chờ xử lý theo thỏa thuận.

## 16. Phân biệt phân bổ tiền với cấp tín dụng

Nếu tài khoản trung tâm không đủ tiền để đáp ứng nhu cầu của các đơn vị, không được tự động ghi nợ vượt số dư hoặc cấp thấu chi chỉ vì tập đoàn đã phê duyệt ngân sách.

Cần phân biệt:
- Phân bổ tiền có sẵn: chuyển tiền thuộc quyền sử dụng hợp lệ từ tài khoản trung tâm.
- Sử dụng hạn mức thấu chi: phát sinh nghĩa vụ tín dụng của chủ tài khoản theo hợp đồng.
- Vay nội bộ: công ty mẹ cho công ty con vay theo thỏa thuận giữa hai pháp nhân.
- Tăng hạn mức: quyết định tín dụng mới hoặc sửa đổi hợp đồng có thẩm quyền.

Nếu ngân hàng cho phép thấu chi tài khoản trung tâm, khoản vượt số dư phải nằm trong hạn mức và điều kiện tín dụng riêng. Việc tập đoàn phê duyệt phân bổ 1,1 tỷ trong khi chỉ có 1 tỷ có thể phân bổ không tự tạo quyền rút 100 triệu còn thiếu.

## 17. Nhiều đồng tiền và quy đổi

Nếu tài khoản trung tâm và tài khoản thành viên khác đồng tiền, cần xác định:
- Đồng tiền nguồn.
- Đồng tiền tài khoản nhận.
- Tỷ giá, thời điểm chốt và thời hạn hiệu lực.
- Bên chịu phí chuyển đổi.
- Số tiền nguyên tệ và số tiền quy đổi.
- Quy tắc làm tròn từng lệnh.
- Rủi ro tỷ giá khi lô được thực hiện nhiều thời điểm.
- Cách xử lý khi tỷ giá thay đổi làm tổng tiền vượt nguồn hoặc hạn mức.

Mỗi lệnh con cần lưu số tiền gốc theo đồng tiền nguồn, số tiền nhận theo đồng tiền đích, tỷ giá và ngày giá trị. Không quy đổi tổng lô một lần rồi phân bổ số tiền đích tùy ý nếu tỷ giá hoặc phí của từng người nhận khác nhau.

Nếu nguồn tiền là VND nhưng một đơn vị nhận USD, lệnh có thể cần giao dịch ngoại hối riêng. Phải kiểm tra điều kiện mua/bán ngoại tệ, mục đích và chứng từ theo sản phẩm; không coi đó là chuyển khoản nội bộ đơn giản.

## 18. Kiểm soát thay đổi tài khoản nhận và danh sách đơn vị

Thay đổi tài khoản thành viên có thể làm tiền chuyển sai pháp nhân hoặc sai đơn vị. Cần xác minh:
- Chủ tài khoản mới có đúng pháp nhân/đơn vị không.
- Tài khoản có hoạt động và nhận được đồng tiền dự kiến không.
- Người đề nghị thay đổi có quyền không.
- Có cần người duyệt thứ hai hoặc xác nhận ngoài kênh không.
- Từ ngày nào danh sách mới có hiệu lực.
- Các lệnh đã lập có tiếp tục dùng thông tin cũ không.

Không sửa tài khoản nhận của lệnh đã phê duyệt hoặc đã gửi đi. Nếu lệnh chưa gửi, hủy phiên bản cũ và tạo lệnh mới có dấu vết; nếu đã ghi nợ, xử lý tra soát/thu hồi/hoàn theo trạng thái thực tế.

## 19. Giao dịch bị từ chối, hoàn tiền và phân bổ lại

Một lệnh thành viên có thể thất bại do tài khoản nhận đóng, bị hạn chế, sai thông tin, vượt hạn mức hoặc thiếu điều kiện. Cần xác định tiền đã bị ghi nợ tài khoản trung tâm hay chưa.

| Tình huống | Xử lý |
|---|---|
| Từ chối trước khi ghi nợ | Không thay đổi số dư trung tâm; giải phóng khoản giữ nếu có. |
| Đã ghi nợ nhưng chưa ghi có thành viên | Theo dõi tài khoản trung gian/chờ xử lý; không tạo lệnh mới trước khi tra cứu. |
| Bị ngân hàng nhận trả lại | Ghi nhận tiền hoàn thực tế; khôi phục nguồn theo số tiền và ngày giá trị. |
| Ghi có thành viên rồi đơn vị hoàn lại | Đây là giao dịch hoàn mới; liên kết lệnh gốc và xác định phân bổ lại theo chỉ thị. |
| Một lệnh con lỗi trong lô | Giữ nguyên kết quả các lệnh thành công; xử lý riêng lệnh lỗi. |
| Phân bổ sai đơn vị | Tạo điều chỉnh/thu hồi có căn cứ; không sửa đè lịch sử. |

Nếu lệnh C 200 triệu bị từ chối trước khi ghi nợ, 200 triệu đó quay lại phần nguồn có thể phân bổ, sau khi kiểm tra trạng thái giữ và hạn mức. Nếu đã ghi nợ nhưng kết quả chưa rõ, không đưa 200 triệu trở lại số dư khả dụng cho đến khi có kết quả tra soát.

## 20. Phân biệt retry cùng lô với hai lệnh phân bổ độc lập

Đây là kiểm soát trọng yếu khi ngân quỹ gửi lại lệnh do timeout hoặc mất phản hồi.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ độc lập |
|---|---|---|
| Mã lệnh gốc | Cùng mã lô/lệnh con hoặc khóa giao dịch gốc. | Hai mã yêu cầu riêng. |
| Ý định | Một lần phân bổ được gửi lại để tra cứu/tiếp tục. | Hai yêu cầu riêng, có phê duyệt và căn cứ riêng. |
| Nội dung | Cùng tài khoản trung tâm, đơn vị nhận, số tiền và đồng tiền. | Có thể cùng đơn vị và số tiền nhưng mỗi lệnh có chỉ thị riêng. |
| Số lần ghi nợ | Một lần cho lệnh gốc. | Mỗi lệnh ghi nợ một lần nếu đủ điều kiện. |
| Hạn mức | Chỉ chiếm dụng một lần. | Cộng dồn cả hai lệnh vào hạn mức. |
| Trạng thái | Trả kết quả của lệnh gốc. | Theo dõi riêng từng lệnh. |
| Đối soát | Mọi lần gửi lại liên kết mã gốc. | Hai dòng tiền và hai bộ bút toán riêng. |

Ví dụ lệnh PAY-A-001 chuyển 450 triệu cho A đã ghi nợ tài khoản trung tâm và ghi có tài khoản A nhưng phản hồi về hệ thống ngân quỹ bị mất. Khi cùng PAY-A-001 được gửi lại:
- Tra cứu mã lệnh gốc và bút toán.
- Nếu đã thành công, trả lại trạng thái thành công.
- Không ghi nợ trung tâm thêm 450 triệu.
- Không ghi có A thêm 450 triệu.
- Không chiếm dụng hạn mức của A lần thứ hai.

Nếu tập đoàn tạo PAY-A-002 riêng, cũng chuyển 100 triệu cho A, có chỉ thị và phê duyệt riêng, đây là giao dịch độc lập. Nếu số dư, dự trữ và hạn mức còn đủ, lệnh thứ hai có thể thành công và làm giảm thêm 100 triệu từ tài khoản trung tâm. Không loại bỏ lệnh hợp lệ thứ hai chỉ vì cùng đơn vị nhận.

Nếu cùng mã PAY-A-001 được gửi lại nhưng đổi số tiền hoặc tài khoản nhận, phải báo xung đột nội dung. Không ghi đè lệnh gốc; cần tạo yêu cầu mới và phê duyệt lại.

## 21. Hai lệnh độc lập cùng sử dụng tài khoản trung tâm

Ví dụ tài khoản trung tâm có số dư khả dụng 600 triệu đồng và mức dự trữ tối thiểu 100 triệu đồng, nên có thể phân bổ tối đa 500 triệu. Hai lệnh độc lập đã được phê duyệt:
- PAY-X-001 chuyển 200 triệu cho đơn vị X.
- PAY-Y-001 chuyển 150 triệu cho đơn vị Y.

Sau hai lệnh:
- Tổng ghi nợ: 350 triệu.
- Số dư khả dụng còn: 250 triệu.
- Mức dự trữ tối thiểu 100 triệu vẫn được giữ.
- Cả hai lệnh hợp lệ và có hai mã riêng.

Nếu lệnh thứ hai được gửi đồng thời với một lệnh khác 300 triệu, tổng nhu cầu có thể vượt 500 triệu. Ngân hàng phải kiểm tra lại số dư khả dụng và phần đã giữ sau khi chấp nhận lệnh trước; không để hai lệnh cùng dùng một số dư cũ và cùng được chấp nhận vượt mức.

## 22. Tải cao, độ trễ và tính đúng của số dư

Cuối ngày, ngày trả lương hoặc ngày thanh toán nhà cung cấp có thể tạo nhiều yêu cầu phân bổ đồng thời. Các chỉ tiêu cần theo dõi:
- Thời gian lấy số dư khả dụng và mức dự trữ.
- Thời gian kiểm tra hạn mức từng đơn vị và tổng nhóm.
- Thời gian phê duyệt lô và từng lệnh con.
- Thời gian ghi nợ tài khoản trung tâm và ghi có từng đơn vị.
- Thời gian đồng bộ trạng thái lệnh con về lô tổng.
- Tỷ lệ xử lý theo p95/p99.
- Số lệnh bị từ chối do thiếu số dư/hạn mức.
- Số giao dịch retry, trùng lệnh, lệch một phía và hoàn trả.
- Số lô hoàn tất một phần và thời gian tồn đọng.

Ngưỡng cụ thể phụ thuộc cam kết dịch vụ và tuyến xử lý. Ví dụ minh họa: 95% lệnh nội bộ đủ điều kiện có trạng thái cuối trong 3 giây; 99% lệnh con được phản ánh lên lô tổng trong 5 giây; các giao dịch ghi nợ một phía được đưa vào danh sách đối soát trong chu kỳ vận hành. Đây không phải chuẩn chung cho mọi ngân hàng.

Khi tải cao, phải bảo đảm:
- Số tiền phân bổ không vượt số dư khả dụng trừ dự trữ.
- Mỗi đơn vị không vượt hạn mức còn lại.
- Lệnh đang chờ chiếm dụng nguồn/hạn mức đúng một lần nếu chính sách quy định.
- Retry không tạo lần ghi nợ/ghi có thứ hai.
- Hai lệnh độc lập được tính cộng dồn.
- Không có hai lệnh cùng sử dụng một phần nguồn tiền.
- Một lệnh con thành công không bị đảo chỉ vì lệnh khác trong lô thất bại.
- Số dư tài khoản trung tâm và thành viên khớp với sổ cái.
- Không đánh dấu lô hoàn tất khi còn lệnh chưa rõ kết quả.

Không giảm yêu cầu chính xác số dư để đạt thời gian phản hồi. Nếu kiểm tra hoặc ghi sổ chưa hoàn tất, phải thể hiện trạng thái chờ và không cho phép sử dụng lại phần tiền đang bị giữ.

## 23. Đối soát cuối ngày

Đối soát phải nối được lệnh tổng, lệnh con, tài khoản trung tâm, tài khoản thành viên và bút toán.

Các nội dung cần kiểm tra:
- Số dư sổ, số dư khả dụng và khoản giữ của tài khoản trung tâm.
- Mức dự trữ tối thiểu tại thời điểm trước/sau phân bổ.
- Nhu cầu, số được duyệt, số giữ chỗ, số đã chuyển và số chưa đáp ứng của từng đơn vị.
- Hạn mức ngày của đơn vị và toàn nhóm.
- Mã lô và mã từng lệnh con.
- Trạng thái ghi nợ tài khoản trung tâm và ghi có tài khoản nhận.
- Số tiền, đồng tiền, phí, thuế và tỷ giá.
- Ngày hạch toán và ngày giá trị.
- Các lệnh retry, bị từ chối, hoàn, đảo và đang tra soát.
- Tổng số dư các tài khoản trước/sau lô.
- Phần phân bổ chưa thực hiện và người có quyền quyết định tiếp.

Trong ví dụ BATCH-001:
- Tổng chuyển thành công: 1.000 triệu đồng.
- A nhận: 450 triệu.
- B nhận: 350 triệu.
- C nhận: 200 triệu.
- Nhu cầu C còn thiếu: 50 triệu.
- Tài khoản trung tâm từ 1.250 triệu còn 250 triệu.
- Khoản giữ 50 triệu còn tồn tại.
- Số dư khả dụng trung tâm còn 200 triệu.

Nếu báo cáo lô ghi 1.050 triệu đã phân bổ nhưng tài khoản trung tâm chỉ giảm 1.000 triệu, phải xác định 50 triệu đang ở trạng thái đề nghị/chờ hay bị ghi nhận sai. Không được ép tổng lô thành 1.050 triệu chỉ vì đó là tổng nhu cầu.

## 24. Hồ sơ và dấu vết kiểm toán

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Cấu trúc khách hàng | Pháp nhân trung tâm, đơn vị thành viên, quan hệ và chủ tài khoản. |
| Tài khoản | Tài khoản nguồn/nhận, đồng tiền, trạng thái, số dư, khoản giữ và hạn chế. |
| Ủy quyền | Người lập/duyệt, phạm vi tài khoản, đơn vị nhận, thời hạn và quyền điều chuyển. |
| Căn cứ pháp lý | Thỏa thuận ngân quỹ, hợp đồng nội bộ, thanh toán thay hoặc tài liệu liên quan. |
| Quy tắc phân bổ | Mức dự trữ, thứ tự ưu tiên, hạn mức, tỷ lệ và cách xử lý thiếu tiền. |
| Lô phân bổ | Mã lô, tổng nhu cầu, tổng duyệt, số đã chuyển và phần chưa đáp ứng. |
| Lệnh con | Mã lệnh, đơn vị nhận, số tiền, đồng tiền, mục đích và trạng thái. |
| Phê duyệt | Người lập, người kiểm soát, người duyệt, thời điểm và phiên bản chỉ thị. |
| Bút toán | Tài khoản Nợ/Có, phí, thuế, tỷ giá, ngày hạch toán và ngày giá trị. |
| Ngoại lệ | Retry, timeout, thay đổi tài khoản, từ chối, hoàn, đảo và người xử lý. |
| Đối soát | Số dư trước/sau, tổng phân bổ, khoản giữ, phần chưa thực hiện và chênh lệch. |

Hồ sơ phải cho phép dựng lại vì sao một đơn vị được ưu tiên, số tiền nào đã được duyệt, tài khoản nào bị ghi nợ, tài khoản nào được ghi có, phần nào chưa thực hiện và ai phê duyệt ngoại lệ.

## 25. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Phân bổ đủ nguồn | Nguồn khả dụng sau dự trữ là 1 tỷ; tổng nhu cầu không vượt 1 tỷ. | Các đơn vị nhận đủ theo phê duyệt; số dư trung tâm còn đúng dự trữ. |
| Phân bổ thiếu nguồn | Nguồn có thể phân bổ 1 tỷ; nhu cầu A/B/C là 450/350/250 triệu. | A nhận 450, B 350, C 200; C còn thiếu 50; tổng chuyển 1 tỷ. |
| Số dư có khoản giữ | Số dư sổ 1.250 triệu, khoản giữ 50 triệu, dự trữ 200 triệu. | Số tiền có thể phân bổ là 1.000 triệu. |
| Khoản giữ tăng trước ghi sổ | Có thêm khoản giữ 100 triệu trước khi lệnh phân bổ được ghi nợ. | Số tiền có thể phân bổ tính lại còn 900 triệu; không dùng số dư cũ. |
| Đơn vị vượt hạn mức | C yêu cầu 300 triệu nhưng hạn mức còn 250 triệu. | Không chuyển vượt hạn mức; phần vượt phải có phê duyệt mới. |
| Cộng dồn hạn mức ngày | A đã nhận 300 triệu trong ngày, tiếp tục yêu cầu 250 triệu, hạn mức 500 triệu. | Chỉ chấp nhận tối đa phần hạn mức còn lại nếu các điều kiện khác đạt. |
| Hai pháp nhân khác nhau | Tài khoản trung tâm của công ty mẹ, tài khoản nhận của công ty con. | Có căn cứ điều chuyển/ủy quyền phù hợp; không dựa riêng vào quan hệ tập đoàn. |
| Cùng pháp nhân | Tài khoản trung tâm và thành viên cùng một chủ tài khoản pháp lý. | Điều chuyển nội bộ theo quyền đã đăng ký; không tự tạo khoản vay giữa pháp nhân. |
| Thiếu quyền người lập | Người lập không có quyền phân bổ đến đơn vị C. | Từ chối hoặc yêu cầu cấp quyền; không gửi lệnh. |
| Thiếu chữ ký duyệt | Lô vượt ngưỡng cần hai người duyệt nhưng mới có một. | Lô ở trạng thái chờ; không ghi nợ. |
| Tài khoản thành viên thay đổi | Đơn vị gửi tài khoản mới sát thời điểm chạy sweep. | Xác minh chủ tài khoản và quyền thay đổi; không sửa lệnh đã duyệt. |
| Sweep theo lịch | Đến giờ chạy sweep nhưng số dư khả dụng thấp hơn dự trữ. | Không chuyển phần làm số dư xuống dưới dự trữ; báo thiếu nguồn. |
| Sweep theo ngưỡng | Số dư đơn vị vượt ngưỡng tối đa đã đăng ký. | Chuyển đúng phần vượt theo ủy quyền; giữ số dư mục tiêu. |
| Cash pooling danh nghĩa | Chỉ tổng hợp số dư để tính lãi, không có lệnh chuyển thực. | Không ghi nhận tiền đã chuyển vào tài khoản thành viên. |
| Phí dịch vụ | Ba lệnh thành công, phí 2.000 đồng/lệnh. | Thu đúng 6.000 đồng theo biểu phí; không trừ vào tiền ghi có đơn vị. |
| Lệnh thành viên bị từ chối trước ghi nợ | Tài khoản nhận đóng, lệnh chưa ghi nợ nguồn. | Không giảm số dư trung tâm; giải phóng giữ nếu có. |
| Ghi nợ nguồn nhưng chưa ghi có đích | Lệnh đã ghi nợ nhưng phản hồi nhận chưa rõ. | Giữ trạng thái tra soát; không gửi lệnh mới hoặc hoàn nguồn khi chưa có kết quả. |
| Một lệnh con thất bại | A/B thành công, C bị từ chối. | A/B giữ kết quả; C xử lý riêng; lô ở trạng thái hoàn tất một phần. |
| Retry cùng mã lệnh | PAY-A-001 đã thành công nhưng phản hồi mất; cùng mã gửi lại. | Chỉ một lần ghi nợ và ghi có; trả trạng thái giao dịch gốc. |
| Hai lệnh độc lập cùng đơn vị | PAY-A-001 450 triệu và PAY-A-002 100 triệu, hai chỉ thị riêng. | Ghi nhận riêng nếu số dư, hạn mức và phê duyệt đủ; không coi lệnh sau là retry. |
| Cùng mã thay đổi số tiền | PAY-A-001 gửi lại với số tiền 500 triệu thay vì 450 triệu. | Báo xung đột; không ghi đè lệnh gốc. |
| Hai lệnh đồng thời vượt nguồn | Số tiền có thể phân bổ 500 triệu; hai lệnh độc lập 300 triệu mỗi lệnh. | Không chấp nhận cả hai theo cùng số dư cũ; lệnh sau kiểm tra lại nguồn và dự trữ. |
| Hai lệnh đồng thời đủ nguồn | Số tiền có thể phân bổ 500 triệu; hai lệnh 200 và 150 triệu. | Cả hai có thể thành công; phần còn lại 150 triệu. |
| Nhiều đồng tiền | Tài khoản trung tâm VND, đơn vị nhận USD. | Lưu tỷ giá, thời điểm, phí, số tiền nguyên tệ và kiểm tra hạn mức ngoại tệ. |
| Hoàn tiền một lệnh con | C đã nhận 200 triệu rồi hoàn lại theo giao dịch mới. | Liên kết lệnh gốc, ghi nhận tiền hoàn và phân bổ lại theo chỉ thị mới. |
| Phân bổ sai đơn vị | PAY-B-001 ghi có nhầm tài khoản C. | Tạo quy trình thu hồi/điều chỉnh có phê duyệt; không sửa đè lịch sử. |
| Giao dịch chưa rõ kết quả | Tài khoản trung tâm đã ghi nợ nhưng lô chưa cập nhật. | Tra cứu mã gốc và bút toán; không ghi nợ lần hai. |
| Tải cao nhiều đơn vị | Nhiều lệnh cùng sử dụng tài khoản trung tâm trong giờ cao điểm. | Không vượt số dư/dự trữ/hạn mức, không ghi trùng; p95/p99 trong ngưỡng. |
| Đối soát cuối ngày | BATCH-001 có ba lệnh thành công và 50 triệu C chưa đáp ứng. | Tổng chuyển khớp 1 tỷ; số dư trung tâm 250 triệu; khoản giữ 50 triệu; khả dụng 200 triệu; phần thiếu C được theo dõi riêng. |

Nghiệm thu chỉ đạt khi quyền sử dụng tài khoản trung tâm và căn cứ điều chuyển được xác minh; số tiền phân bổ không vượt số dư khả dụng sau dự trữ; từng đơn vị không vượt hạn mức; thứ tự ưu tiên được áp dụng đúng; mỗi lệnh con có trạng thái và bút toán riêng; retry không tạo lần ghi nợ thứ hai; hai lệnh độc lập được cộng dồn; và tổng số tiền, số dư, khoản giữ cùng phần chưa đáp ứng đối soát được đến kết quả cuối cùng.
