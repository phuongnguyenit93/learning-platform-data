# Vai trò người lập, người kiểm soát và người quyết định

## 1. Mục tiêu nghiệp vụ

Trong ngân hàng, một giao dịch có thể làm giảm tiền gửi khách hàng, tăng dư nợ, sử dụng hạn mức tín dụng, giải phóng tiền ký quỹ hoặc tạo nghĩa vụ thanh toán của ngân hàng. Vì vậy, ngân hàng phải xác định ai được khởi tạo giao dịch, ai kiểm tra tính đúng đắn và ai có quyền quyết định cho phép giao dịch được thực hiện.

Ba vai trò thường gặp:

- **Người lập (Maker):** tạo chỉ thị/giao dịch, nhập dữ liệu và đính kèm hồ sơ.
- **Người kiểm soát (Checker/Controller):** kiểm tra hồ sơ, dữ liệu, điều kiện nghiệp vụ, số dư, hạn mức và kết quả kiểm tra của người lập.
- **Người quyết định (Approver/Authorizer):** chấp thuận hoặc từ chối giao dịch trong phạm vi thẩm quyền được giao.

Tùy loại sản phẩm và quy mô ngân hàng, checker và approver có thể là hai vai trò riêng hoặc được kết hợp trong một cấp kiểm soát. Điều kiện cốt lõi là giao dịch phải được quyết định bởi người có thẩm quyền phù hợp, có đủ bằng chứng và tuân thủ nguyên tắc phân tách nhiệm vụ theo chính sách áp dụng. Không mặc định mọi giao dịch đều cần đúng ba người; giao dịch rủi ro thấp có thể theo cơ chế một cấp, còn giao dịch lớn hoặc ngoại lệ có thể cần nhiều cấp.

Phân tích nghiệp vụ phải xác định được:

- Ai có quyền tạo giao dịch trên loại tài khoản/sản phẩm/kênh cụ thể?
- Ai được kiểm tra hồ sơ, điều kiện và số liệu?
- Ai có hạn mức phê duyệt bao nhiêu, theo đồng tiền, đơn vị, chi nhánh và loại giao dịch nào?
- Khi nào cần hai người phê duyệt hoặc cấp cao hơn?
- Người lập có được tự kiểm soát hoặc tự quyết định không?
- Việc thay đổi số tiền, người thụ hưởng, tài khoản, ngày giá trị hay điều kiện sau phê duyệt có làm mất hiệu lực phê duyệt không?
- Giao dịch tác động đến số dư sổ cái, số dư khả dụng, hạn mức và nghĩa vụ thanh toán ở thời điểm nào?
- Khi người duyệt từ chối, hết thời hạn, bị thay thế hoặc không phản hồi, giao dịch ở trạng thái nào?
- Làm sao phân biệt một yêu cầu được gửi lại với hai chỉ thị hợp lệ cùng làm giảm tiền trên một tài khoản?
- Khi hệ thống tải cao hoặc kết quả chưa rõ, ngân hàng bảo vệ số dư và đối soát ra sao?

Nội dung tập trung vào quyền phê duyệt giao dịch ngân hàng. Các ngưỡng tiền, số cấp duyệt và SLA trong ví dụ là giả định minh họa; ma trận thực tế phải theo chính sách, điều lệ phân quyền, hợp đồng, quy định pháp luật và khẩu vị rủi ro của ngân hàng.

## 2. Phân biệt bốn loại quyền thường bị nhầm lẫn

### 2.1. Quyền khởi tạo

Quyền khởi tạo cho phép nhân viên tạo chỉ thị trên một sản phẩm hoặc loại giao dịch. Quyền này không đồng nghĩa được quyền kiểm soát, phê duyệt hay ghi sổ.

Ví dụ giao dịch viên có thể lập lệnh chuyển tiền theo yêu cầu khách hàng, nhưng không được tự phê duyệt lệnh vượt hạn mức quầy.

### 2.2. Quyền kiểm soát

Quyền kiểm soát cho phép người kiểm tra xác nhận hồ sơ và điều kiện nghiệp vụ đáp ứng yêu cầu. Checker có thể trả lại hồ sơ để sửa, yêu cầu bổ sung chứng từ hoặc xác nhận kết quả kiểm tra.

Checker không mặc nhiên có quyền quyết định ngoại lệ, miễn phí, vượt hạn mức hoặc chấp nhận rủi ro tín dụng.

### 2.3. Quyền quyết định/phê duyệt

Quyền phê duyệt cho phép người có thẩm quyền chấp thuận hoặc từ chối một giao dịch trong phạm vi được giao. Quyền này thường bị giới hạn theo:

- Loại giao dịch/sản phẩm.
- Giá trị giao dịch và đồng tiền.
- Khách hàng, phân khúc hoặc mức rủi ro.
- Chi nhánh/đơn vị.
- Kênh giao dịch.
- Loại tài khoản hoặc nguồn vốn.
- Thời gian hiệu lực và trạng thái công tác.
- Điều kiện đặc biệt hoặc ngoại lệ.

Người có quyền phê duyệt khoản vay không mặc nhiên có quyền duyệt thanh toán quốc tế, điều chỉnh phí hoặc giải chấp tài sản.

### 2.4. Quyền thực thi/ghi sổ

Quyền thực thi là quyền cho phép giao dịch chuyển từ trạng thái đã duyệt sang xử lý tài chính, gửi lệnh thanh toán hoặc ghi bút toán. Tùy ngân hàng, việc thực thi có thể do quy trình tự động thực hiện sau khi phê duyệt hợp lệ; nhân viên phê duyệt không nhất thiết trực tiếp ghi sổ.

Không đồng nhất bốn sự kiện:

1. Nhân viên có quyền lập.
2. Người kiểm soát xác nhận hồ sơ hợp lệ.
3. Người có thẩm quyền quyết định chấp thuận.
4. Giao dịch được thực thi và bút toán có hiệu lực.

Một giao dịch được phê duyệt nhưng chưa thực thi có thể chưa làm thay đổi số dư sổ cái. Nếu ngân hàng giữ tiền trước khi thực thi, số dư khả dụng có thể đã giảm.

## 3. Phân tách nhiệm vụ và nguyên tắc kiểm soát

### 3.1. Maker không tự duyệt giao dịch do mình lập

Với giao dịch thuộc phạm vi bắt buộc kiểm soát độc lập, người lập không được tự kiểm tra hoặc tự phê duyệt chính giao dịch của mình. Nguyên tắc này giúp hạn chế nhập sai, cố ý sửa dữ liệu và tự hợp thức hóa giao dịch.

Nếu sản phẩm có quy trình một người cho giao dịch giá trị nhỏ, ngoại lệ đó phải được quy định rõ theo loại giao dịch, hạn mức và kiểm soát bù trừ. Không tự mở quyền tự duyệt chỉ vì chi nhánh thiếu nhân sự.

### 3.2. Checker không thay thế Approver

Checker xác nhận điều kiện và tính đúng của hồ sơ. Approver chịu trách nhiệm quyết định trong phạm vi thẩm quyền. Nếu cùng một người đảm nhiệm hai vai trò, chính sách phải cho phép rõ ràng và có kiểm soát phù hợp.

Ví dụ checker xác nhận chứng từ giải ngân đủ, tài khoản nhận đúng và điều kiện giải ngân đã hoàn tất. Approver có quyền quyết định giải ngân theo hạn mức tín dụng. Việc checker đã xác nhận không tự tạo quyền giải ngân.

### 3.3. Tách người nhập dữ liệu nhạy cảm

Các thay đổi nhạy cảm nên có người kiểm tra độc lập, ví dụ:

- Thêm/sửa người thụ hưởng.
- Thay tài khoản nhận tiền.
- Thay số tiền hoặc đồng tiền.
- Thay ngày giá trị.
- Thay điều kiện rút vốn.
- Thay tài khoản trả nợ.
- Thay tài sản bảo đảm.
- Thay mức phí hoặc miễn phí.
- Thay hạn mức giao dịch.

Người nhập thay đổi không tự xác nhận thay đổi nếu chính sách yêu cầu kiểm soát độc lập.

### 3.4. Không chia nhỏ để né thẩm quyền

Ngân hàng cần phát hiện các lệnh có dấu hiệu chia nhỏ nhằm tránh cấp duyệt cao hơn, ví dụ nhiều lệnh cùng khách hàng, cùng người thụ hưởng, cùng hợp đồng hoặc cùng mục đích trong khoảng thời gian gần nhau.

Không mặc định mọi lệnh gần nhau đều là chia nhỏ. Cần xét chỉ thị khách hàng, hợp đồng, lịch thanh toán, tính độc lập của giao dịch và quy định cộng gộp giá trị. Nếu chính sách quy định cộng gộp, phải nêu rõ phạm vi và cửa sổ thời gian.

### 3.5. Quyền hạn phải có phạm vi

Quyền của một nhân viên cần gắn với đơn vị, sản phẩm, loại tiền, loại giao dịch và thời hạn. Một phê duyệt có giá trị ủy quyền tại chi nhánh A không tự có hiệu lực ở chi nhánh B. Quyền duyệt VND không tự bao gồm ngoại tệ hoặc giao dịch xuyên biên giới.

## 4. Vai trò và trách nhiệm chi tiết

| Vai trò | Việc được thực hiện | Trách nhiệm chính | Không mặc nhiên được làm |
|---|---|---|---|
| Maker | Lập giao dịch, nhập dữ liệu, đính kèm chứng từ, gửi kiểm soát | Độ chính xác đầu vào và căn cứ yêu cầu | Tự duyệt giao dịch cần độc lập |
| Checker | Kiểm tra hồ sơ, số liệu, điều kiện, quyền và cảnh báo | Xác nhận kiểm tra đúng, phát hiện sai biệt | Vượt hạn mức hoặc tự miễn điều kiện |
| Approver | Chấp thuận/từ chối trong thẩm quyền | Quyết định rủi ro và điều kiện cho phép | Duyệt ngoài phạm vi ủy quyền |
| Senior/Committee Approver | Quyết định giao dịch lớn/ngoại lệ | Chấp thuận cấp cao theo quy chế | Bỏ qua điều kiện pháp lý bắt buộc |
| Executor/Operations | Thực thi lệnh đã duyệt, gửi thanh toán, ghi nhận kết quả | Thực thi đúng phiên bản đã duyệt | Sửa nội dung giao dịch đã duyệt |
| Compliance/Risk | Rà soát cấm vận, AML, rủi ro hoặc chính sách | Đưa ra kết quả chuyên môn/điều kiện kiểm soát | Tự thay quyết định tín dụng nếu không được giao |
| Người quản trị quyền | Cấp, sửa, thu hồi quyền theo quyết định | Đảm bảo quyền có căn cứ và thời hạn | Tự cấp quyền phê duyệt cho chính mình |
| Người đối soát | Đối chiếu giao dịch, bút toán, thanh toán | Phát hiện lệch và theo dõi xử lý | Sửa số dư trực tiếp không có bút toán |

Một nhân viên có thể giữ nhiều vai trò trong tổ chức, nhưng không được dùng vai trò tổng quát để vượt quy tắc phân tách trên từng giao dịch. Hệ thống phải biết vai trò nào được thực hiện ở bước nào.

## 5. Ma trận thẩm quyền phê duyệt

### 5.1. Các chiều xác định thẩm quyền

Ma trận thẩm quyền thường xét đồng thời:

- Giá trị giao dịch.
- Loại sản phẩm và loại giao dịch.
- Đồng tiền.
- Khách hàng cá nhân/doanh nghiệp và phân khúc.
- Chi nhánh, hội sở hoặc đơn vị kinh doanh.
- Kênh tiếp nhận.
- Mức rủi ro, cảnh báo hoặc ngoại lệ.
- Tài khoản nguồn và trạng thái tài khoản.
- Hạn mức còn khả dụng.
- Loại tài sản bảo đảm và tỷ lệ bảo đảm nếu liên quan.

Không chỉ kiểm tra số tiền. Một giao dịch 20 triệu VND có thể cần duyệt cấp cao nếu người thụ hưởng mới, giao dịch ngoại lệ hoặc có cảnh báo tuân thủ; một giao dịch 500 triệu theo lệnh định kỳ đã được ủy quyền có thể theo quy trình khác.

### 5.2. Ví dụ ma trận giả định

Ma trận sau chỉ minh họa một quy trình chuyển tiền nội địa tại một ngân hàng:

| Giá trị lệnh | Maker | Checker | Approver |
|---|---|---|---|
| Đến 20 triệu VND | Giao dịch viên | Kiểm soát viên | Trưởng nhóm/quy trình tự động theo chính sách |
| Trên 20 đến 200 triệu VND | Giao dịch viên | Kiểm soát viên | Trưởng bộ phận |
| Trên 200 triệu đến 1 tỷ VND | Giao dịch viên | Kiểm soát viên | Giám đốc chi nhánh |
| Trên 1 tỷ VND | Giao dịch viên | Kiểm soát viên | Cấp hội sở theo ủy quyền |
| Có cảnh báo/ngoại lệ | Theo vai trò được phân công | Kiểm soát tăng cường | Cấp rủi ro/tuân thủ và cấp có thẩm quyền |

Nếu chính sách yêu cầu hai approver cho giao dịch lớn, phải có hai quyết định riêng hoặc một quyết định của hội đồng theo quy chế. Không hiểu “checker + approver” là hai approver nếu quy định yêu cầu hai người quyết định độc lập.

### 5.3. Cộng gộp giá trị

Ma trận phải quy định cách tính giá trị:

- Giá trị từng lệnh.
- Tổng giá trị một batch.
- Tổng giá trị theo khách hàng/người thụ hưởng trong cửa sổ thời gian.
- Tổng giá trị theo hợp đồng hoặc mục đích.
- Tổng nghĩa vụ ngân hàng phát sinh từ giao dịch trả chậm.

Ví dụ batch gồm 30 lệnh, mỗi lệnh 15 triệu VND. Nếu thẩm quyền được tính theo tổng batch 450 triệu, không được áp ngưỡng 15 triệu cho từng dòng để tránh cấp duyệt cao.

### 5.4. Giao dịch ngoại tệ

Với giao dịch ngoại tệ, xác định ngưỡng theo đồng tiền hoặc giá trị quy đổi. Nếu quy đổi, ma trận phải chỉ rõ:

- Nguồn tỷ giá.
- Thời điểm tỷ giá.
- Loại tỷ giá dùng để xét thẩm quyền.
- Cách xử lý khi tỷ giá thay đổi giữa lập và duyệt.

Không dùng tỷ giá cập nhật sau phê duyệt để âm thầm làm giao dịch vượt ngưỡng đã được duyệt.

## 6. Thẩm quyền theo loại nghiệp vụ ngân hàng

### 6.1. Chuyển tiền

Thẩm quyền có thể phụ thuộc số tiền, tài khoản nguồn, người thụ hưởng mới/cũ, kênh, quốc gia, đồng tiền, phí và cảnh báo. Checker kiểm tra chỉ thị, tài khoản, số dư, hạn mức, thông tin người nhận và tính hợp lệ của lệnh. Approver quyết định các giao dịch vượt ngưỡng hoặc ngoại lệ.

### 6.2. Rút tiền mặt giá trị lớn

Kiểm tra danh tính, chữ ký/ủy quyền, số dư khả dụng, giới hạn tiền mặt, nguồn tiền và yêu cầu báo trước nếu có. Người quyết định có thể là quản lý quầy/chi nhánh theo ma trận tiền mặt. Phê duyệt rút tiền không đồng nghĩa quỹ đã giao tiền; phải có xác nhận giao nhận.

### 6.3. Mở và đóng tài khoản

Maker lập hồ sơ khách hàng và tài khoản. Checker kiểm tra hồ sơ định danh, người đại diện, thẩm quyền ký, mục đích và điều kiện sản phẩm. Approver xử lý trường hợp ngoại lệ hoặc tài khoản có rủi ro cao theo chính sách. Đóng tài khoản cần kiểm tra số dư, khoản giữ, giao dịch chờ, khoản vay/ủy quyền trích nợ và nghĩa vụ liên quan.

### 6.4. Tiền gửi có kỳ hạn

Giao dịch mở tiền gửi, tất toán trước hạn, tái tục, thay đổi người nhận hoặc thay đổi điều kiện lãi suất có thể có cấp duyệt khác nhau. Checker kiểm tra số tiền nguồn, kỳ hạn, lãi suất, chỉ thị tái tục và quyền chủ tài khoản. Approver duyệt mức lãi suất ngoại lệ hoặc tất toán trước hạn theo chính sách.

### 6.5. Giải ngân khoản vay

Maker lập đề nghị giải ngân theo hợp đồng/khế ước. Checker kiểm tra điều kiện giải ngân, hồ sơ, tài khoản nhận, dư nợ, hạn mức còn lại và tài sản bảo đảm. Approver quyết định giải ngân theo thẩm quyền tín dụng. Việc duyệt giải ngân không thay thế xác nhận điều kiện giải ngân đã hoàn tất.

### 6.6. Thu nợ và miễn/giảm

Thu nợ tự động theo lịch có thể không cần approver cho từng kỳ nếu đã được ủy quyền và thỏa thuận. Điều chỉnh phân bổ, miễn lãi/phí, xóa nợ hoặc hoàn tiền phải có căn cứ và cấp duyệt riêng. Người thu tiền không tự miễn phí để làm khớp số tiền khách nộp.

### 6.7. Hạn mức tín dụng

Phê duyệt hạn mức, tăng/giảm hạn mức, gia hạn, tái cấp hoặc giải phóng hạn mức phải theo thẩm quyền tín dụng. Checker đối chiếu dư nợ đã sử dụng, cam kết chưa giải ngân, tài sản bảo đảm và điều kiện hợp đồng. Approver quyết định thay đổi hạn mức.

### 6.8. Thanh toán quốc tế và tài trợ thương mại

Phát hành/sửa đổi L/C, bảo lãnh, nhờ thu, tài trợ nhập khẩu/xuất khẩu và thanh toán bộ chứng từ có thể phát sinh nghĩa vụ lớn hoặc rủi ro quốc gia/đối tác. Cần kiểm soát độc lập về chứng từ, hạn mức, ký quỹ, điều kiện thanh toán và cảnh báo tuân thủ.

### 6.9. Giao dịch ngoại hối

Maker lập lệnh và điều kiện tỷ giá. Checker xác minh hạn mức giao dịch, tỷ giá, đồng tiền, đối tác và ngày giá trị. Approver duyệt giao dịch vượt ngưỡng hoặc giá ngoài biên cho phép. Nếu tỷ giá thay đổi làm thay đổi số tiền VND/ngoại tệ, cần xác định có phải duyệt lại.

## 7. Hồ sơ giao dịch phải có trước khi trình duyệt

Hồ sơ phụ thuộc sản phẩm nhưng thường cần các nhóm thông tin:

### 7.1. Nhận diện giao dịch

- Mã giao dịch/mã yêu cầu.
- Loại nghiệp vụ và sản phẩm.
- Kênh/chi nhánh/đơn vị lập.
- Ngày giờ lập và ngày giá trị dự kiến.
- Khách hàng, CIF và tài khoản liên quan.
- Người thụ hưởng/đối tác.
- Đồng tiền và số tiền.
- Mục đích và nội dung giao dịch.

### 7.2. Căn cứ khách hàng

- Chỉ thị của khách hàng.
- Chữ ký, xác thực điện tử hoặc ủy quyền.
- Hồ sơ người đại diện/người được ủy quyền.
- Hợp đồng, khế ước, phụ lục hoặc chứng từ giao dịch.
- Điều kiện sản phẩm đã được khách chấp thuận.

### 7.3. Căn cứ tài chính

- Số dư sổ cái và số dư khả dụng.
- Khoản giữ/phong tỏa.
- Hạn mức được duyệt, đã sử dụng và còn khả dụng.
- Nghĩa vụ đã phát sinh nhưng chưa ghi sổ.
- Phí, thuế, tỷ giá và số tiền thực ghi Nợ/Có.
- Bút toán dự kiến hoặc tham chiếu hạch toán.

### 7.4. Kết quả kiểm tra

- Kết quả xác thực khách hàng.
- Kết quả kiểm tra chữ ký/ủy quyền.
- Kết quả kiểm tra hạn mức và số dư.
- Kết quả kiểm tra tuân thủ/cảnh báo.
- Sai biệt hồ sơ và cách xử lý.
- Điều kiện tiên quyết còn thiếu.
- Đề xuất của maker/checker.

### 7.5. Dấu vết quyết định

- Người lập và thời điểm.
- Người kiểm soát và kết quả.
- Người quyết định và căn cứ thẩm quyền.
- Cấp phê duyệt, hạn mức được áp dụng.
- Quyết định chấp thuận/từ chối/trả lại.
- Điều kiện kèm theo.
- Phiên bản dữ liệu đã được duyệt.
- Thời điểm hết hiệu lực phê duyệt.

## 8. Trách nhiệm người lập

Maker chịu trách nhiệm nhập đúng chỉ thị và hồ sơ gốc, không tự suy diễn nội dung còn thiếu. Trước khi gửi kiểm soát, maker cần:

- Chọn đúng khách hàng, tài khoản, sản phẩm và loại giao dịch.
- Nhập đúng số tiền, đồng tiền, người thụ hưởng và ngày giá trị.
- Gắn chỉ thị/chứng từ phù hợp.
- Chọn đúng mục đích và nguồn tiền.
- Kiểm tra cảnh báo đầu vào.
- Khai báo giao dịch liên quan nếu có.
- Xác nhận không tạo trùng yêu cầu đã gửi.
- Gửi hồ sơ với mã tham chiếu có thể tra cứu.

Nếu phát hiện sai sau khi gửi, maker phải yêu cầu trả lại/hủy theo trạng thái hiện tại. Không tự sửa dữ liệu đang chờ duyệt mà không tạo dấu vết và không thông báo cho checker/approver.

Maker không được dùng tài khoản người khác, mượn quyền hoặc nhờ approver đăng nhập để nhập thay. Quyền cá nhân phải gắn với người thực hiện thực tế.

## 9. Trách nhiệm người kiểm soát

Checker xác nhận giao dịch có đủ điều kiện để trình người quyết định. Việc kiểm tra nên bao gồm:

### 9.1. Đúng chỉ thị và đúng chủ thể

- Người yêu cầu có quyền giao dịch không?
- Chữ ký/ủy quyền có hiệu lực không?
- Người thụ hưởng có đúng chỉ thị không?
- Tài khoản nguồn/đích có đúng không?
- Có yêu cầu đồng ký hoặc phê duyệt của doanh nghiệp không?

### 9.2. Đúng số tiền và điều kiện

- Số tiền, đồng tiền, phí và tỷ giá có đúng không?
- Số tiền có vượt hạn mức giao dịch/kênh không?
- Giao dịch có thuộc batch hoặc hợp đồng cần cộng gộp không?
- Ngày giá trị và ngày đến hạn có hợp lệ không?
- Điều kiện sản phẩm đã được đáp ứng chưa?

### 9.3. Đủ số dư và hạn mức

- Số dư khả dụng có đủ cho số tiền và phí không?
- Có khoản giữ hoặc giao dịch chờ làm giảm khả dụng không?
- Hạn mức đã sử dụng có bao gồm cam kết chưa giải ngân không?
- Có giao dịch đồng thời làm thay đổi số dư/hạn mức sau lần kiểm tra không?

### 9.4. Rủi ro và ngoại lệ

- Có cảnh báo tuân thủ cần xử lý không?
- Người thụ hưởng mới có cần xác minh bổ sung không?
- Giao dịch có bất thường so với hồ sơ khách hàng không?
- Có dấu hiệu chia nhỏ để né cấp duyệt không?
- Có xung đột lợi ích hoặc người lập/duyệt có liên quan không?

Checker phải ghi kết quả theo từng điểm trọng yếu, không chỉ chọn “đã kiểm tra” mà không lưu căn cứ. Nếu hồ sơ thiếu, trả lại và nêu rõ nội dung cần bổ sung.

## 10. Trách nhiệm người quyết định

Approver quyết định trong phạm vi quyền hạn và trên đúng phiên bản giao dịch đã được kiểm soát. Trước khi chấp thuận, người quyết định cần xem:

- Số tiền, đồng tiền và mục đích.
- Khách hàng, tài khoản và người thụ hưởng.
- Kết quả kiểm soát và các sai biệt.
- Số dư/hạn mức và rủi ro còn lại.
- Cấp thẩm quyền được áp dụng.
- Điều kiện kèm theo và thời hạn hiệu lực.
- Các quyết định phê duyệt trước đó nếu cần nhiều cấp.

Approver có thể:

- Chấp thuận.
- Từ chối.
- Trả lại để bổ sung/sửa.
- Yêu cầu cấp cao hơn quyết định.
- Chấp thuận có điều kiện nếu chính sách cho phép.

Không dùng “đồng ý miệng” hoặc tin nhắn không được lưu làm căn cứ duy nhất cho giao dịch tài chính trọng yếu. Nếu phê duyệt khẩn qua kênh dự phòng, phải theo quy trình được ban hành, xác thực người duyệt và cập nhật đầy đủ dấu vết.

Approver chịu trách nhiệm về quyết định trong phạm vi được giao; không được phê duyệt vượt hạn mức hoặc bỏ qua điều kiện bắt buộc với lý do giao dịch gấp.

## 11. Điều kiện phê duyệt có hiệu lực

Một quyết định phê duyệt chỉ có thể được dùng để thực thi khi:

- Đúng người phê duyệt và đúng thẩm quyền.
- Quyền phê duyệt còn hiệu lực tại thời điểm quyết định.
- Giao dịch thuộc đúng loại, đơn vị, đồng tiền và ngưỡng.
- Người phê duyệt không vi phạm quy tắc tự duyệt/xung đột nhiệm vụ.
- Hồ sơ đã qua các bước kiểm soát bắt buộc.
- Phiên bản dữ liệu được duyệt không thay đổi ở trường trọng yếu.
- Các điều kiện kèm theo đã hoàn tất.
- Phê duyệt chưa hết hạn, chưa bị thu hồi hoặc thay thế.

Nếu approver được điều chuyển, nghỉ việc hoặc quyền bị thu hồi sau khi duyệt nhưng trước khi thực thi, ngân hàng cần áp dụng quy tắc về hiệu lực quyết định đã ban hành. Không mặc định mọi phê duyệt cũ đều mất hiệu lực hoặc đều tiếp tục hiệu lực; phải theo quy chế phân quyền và thời điểm thu hồi.

## 12. Thay đổi giao dịch sau phê duyệt

### 12.1. Trường dữ liệu trọng yếu

Các thay đổi sau thường cần kiểm tra/phê duyệt lại:

- Tài khoản nguồn.
- Tài khoản/người thụ hưởng.
- Số tiền.
- Đồng tiền.
- Ngày giá trị.
- Mục đích hoặc loại giao dịch.
- Phí/tỷ giá khi ảnh hưởng tổng số tiền.
- Điều kiện giải ngân/thanh toán.
- Hợp đồng hoặc tài sản bảo đảm liên quan.

### 12.2. Trường thông tin không trọng yếu

Một số trường mô tả hoặc ghi chú có thể được sửa mà không ảnh hưởng quyết định, nếu chính sách cho phép. Cần phân biệt rõ trường hiển thị và trường làm thay đổi nghĩa vụ tài chính/rủi ro.

### 12.3. Nguyên tắc tái phê duyệt

Nếu thay đổi làm thay đổi bản chất hoặc rủi ro của giao dịch:

- Hủy/thu hồi trạng thái duyệt của phiên bản cũ theo quy tắc.
- Tạo phiên bản mới.
- Chạy lại các kiểm tra bị ảnh hưởng.
- Trình đúng cấp thẩm quyền.
- Lưu liên kết giữa phiên bản cũ và mới.

Không cho phép sửa số tiền từ 100 triệu lên 500 triệu sau khi đã được duyệt ở ngưỡng 100 triệu mà vẫn giữ quyết định cũ.

## 13. Trạng thái giao dịch và trạng thái phê duyệt

| Trạng thái | Ý nghĩa | Ai được hành động tiếp |
|---|---|---|
| Draft | Maker đang lập, chưa gửi | Maker sửa/xóa theo quyền |
| Submitted | Đã gửi kiểm soát | Checker nhận xử lý |
| Returned to Maker | Bị trả lại để bổ sung | Maker sửa và gửi lại |
| Checking | Checker đang kiểm tra | Checker hoàn tất/trả lại |
| Pending Approval | Đủ điều kiện trình duyệt | Approver có thẩm quyền |
| Partially Approved | Đã có một cấp duyệt, còn cấp khác | Cấp duyệt tiếp theo |
| Approved | Đã đủ quyết định theo ma trận | Chờ điều kiện/thực thi |
| Conditionally Approved | Chấp thuận kèm điều kiện | Đơn vị hoàn tất điều kiện |
| Rejected | Bị từ chối | Kết thúc hoặc lập yêu cầu mới |
| Expired | Phê duyệt/yêu cầu hết hiệu lực | Lập lại/trình lại theo quy tắc |
| Revoked | Quyết định bị thu hồi hợp lệ | Dừng thực thi, xử lý trạng thái |
| Pending Execution | Đã duyệt, chờ ghi sổ/gửi lệnh | Bộ phận thực thi |
| Executing | Đang xử lý tài chính | Theo dõi kết quả |
| Executed | Đã thực thi theo kết quả cuối | Đối soát |
| Partially Executed | Một phần batch/giải ngân đã thực hiện | Xử lý phần còn lại |
| Unknown Outcome | Chưa xác định đã thực thi hay chưa | Tra cứu giao dịch gốc |
| Reversed/Returned | Đã đảo/trả lại | Đối soát và thông báo |
| Cancelled | Đã hủy hợp lệ | Kết thúc |

Không gộp trạng thái phê duyệt với trạng thái thực thi. “Approved” không đồng nghĩa “Executed”; “Submitted” không đồng nghĩa “Approved”.

## 14. Ví dụ: chuyển tiền cần ba vai trò

### 14.1. Dữ kiện giả định

Doanh nghiệp An Phú yêu cầu chuyển 350.000.000 VND từ tài khoản thanh toán sang nhà cung cấp. Ma trận giả định yêu cầu:

- Maker: giao dịch viên doanh nghiệp.
- Checker: kiểm soát viên.
- Approver: giám đốc chi nhánh.
- Giao dịch vượt 200 triệu cần cấp giám đốc chi nhánh.
- Tài khoản có số dư khả dụng 500 triệu VND.
- Phí chuyển tiền 11.000 VND.
- Không có khoản giữ hoặc giao dịch chờ khác.

### 14.2. Người lập

Maker nhập:

- Tài khoản nguồn của doanh nghiệp.
- Tài khoản và tên nhà cung cấp.
- Số tiền 350 triệu VND.
- Nội dung thanh toán hóa đơn.
- Ngày giá trị.
- Hóa đơn và chỉ thị thanh toán.

Sau khi gửi, giao dịch ở trạng thái Submitted. Chưa ghi Nợ chỉ vì maker đã bấm gửi.

### 14.3. Người kiểm soát

Checker kiểm tra:

- Người ký chỉ thị có quyền theo hồ sơ doanh nghiệp.
- Tài khoản thụ hưởng khớp hóa đơn/chỉ thị.
- Số tiền và đồng tiền đúng.
- Số dư khả dụng 500 triệu đủ cho 350 triệu và phí 11.000.
- Ngưỡng thẩm quyền yêu cầu giám đốc chi nhánh.
- Không có cảnh báo hoặc điều kiện cần xử lý thêm.

Checker xác nhận và chuyển sang Pending Approval. Nếu tài khoản thụ hưởng không khớp, checker trả lại thay vì tự sửa.

### 14.4. Người quyết định

Giám đốc chi nhánh xem đúng phiên bản 350 triệu, hồ sơ và kết quả kiểm soát. Nếu chấp thuận, giao dịch sang Approved/Pending Execution. Nếu từ chối, giao dịch kết thúc ở Rejected với lý do.

### 14.5. Bút toán khi thực thi

Nếu giao dịch được thực thi và phí thu cùng lúc:

~~~text
Nợ  Tiền gửi thanh toán doanh nghiệp      350.011.000
Có  Tiền thanh toán/clearing              350.000.000
Có  Thu nhập phí dịch vụ                        11.000
~~~

Số dư sổ cái giảm 350.011.000 VND. Phê duyệt tự nó không làm giảm số dư sổ cái. Nếu ngân hàng giữ 350.011.000 trước khi thực thi, số dư khả dụng giảm tại thời điểm giữ; khi ghi Nợ, khoản giữ được chuyển đổi để không trừ khả dụng hai lần.

## 15. Ví dụ: phê duyệt giải ngân khoản vay

### 15.1. Dữ kiện giả định

Khoản vay doanh nghiệp được phê duyệt hạn mức 5 tỷ VND. Đã giải ngân 2 tỷ, còn khả dụng 3 tỷ. Khách yêu cầu giải ngân thêm 1,5 tỷ theo khế ước đã ký. Điều kiện giải ngân yêu cầu hoàn tất đăng ký giao dịch bảo đảm và xác nhận vốn tự có.

### 15.2. Maker

Nhân viên tín dụng lập đề nghị giải ngân 1,5 tỷ, gắn hợp đồng, khế ước, chứng từ điều kiện giải ngân và tài khoản nhận tiền.

### 15.3. Checker

Checker xác minh:

- Hạn mức 5 tỷ còn hiệu lực.
- Dư nợ và cam kết chưa giải ngân.
- Sau giải ngân, tổng sử dụng không vượt hạn mức.
- Tài khoản nhận tiền đúng đối tượng.
- Điều kiện đăng ký bảo đảm và vốn tự có đã hoàn tất.
- Không có điều kiện dừng giải ngân hoặc cảnh báo mới.

Nếu đăng ký bảo đảm chưa hoàn tất, checker trả lại/giữ chờ; không xác nhận đủ điều kiện.

### 15.4. Approver

Người có thẩm quyền tín dụng quyết định trong phạm vi hạn mức và ủy quyền. Nếu quyết định phê duyệt khoản vay ban đầu đã bao gồm quyền giải ngân theo từng khế ước, quy trình có thể chỉ cần xác nhận điều kiện giải ngân theo ma trận. Nếu khoản giải ngân vượt điều kiện/giới hạn, cần trình cấp có thẩm quyền tương ứng.

### 15.5. Tác động hạn mức và dư nợ

Sau khi giải ngân 1,5 tỷ:

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Hạn mức được duyệt | 5.000.000.000 | 5.000.000.000 |
| Đã giải ngân/dư nợ giả định | 2.000.000.000 | 3.500.000.000 |
| Hạn mức chưa sử dụng | 3.000.000.000 | 1.500.000.000 |

Bút toán minh họa:

~~~text
Nợ  Cho vay khách hàng                    1.500.000.000
Có  Tiền gửi thanh toán/tài khoản nhận    1.500.000.000
~~~

Phê duyệt không làm tăng dư nợ. Dư nợ tăng khi giải ngân được ghi sổ. Nếu ngân hàng có cam kết giải ngân chưa sử dụng, hạn mức khả dụng có thể phải trừ cả cam kết theo chính sách tín dụng.

## 16. Ví dụ: miễn phí và xung đột thẩm quyền

Khách hàng yêu cầu miễn phí chuyển tiền 2 triệu VND. Giao dịch viên có quyền nhập đề xuất miễn phí nhưng không có quyền duyệt. Checker xác nhận điều kiện chương trình ưu đãi; trưởng bộ phận có quyền duyệt miễn phí đến 1 triệu, giám đốc chi nhánh có quyền duyệt trên 1 triệu.

Với đề nghị 2 triệu:

- Maker lập yêu cầu và nêu căn cứ ưu đãi/ngoại lệ.
- Checker xác nhận khách hàng có thuộc chương trình hay không.
- Trưởng bộ phận không được tự duyệt vượt ngưỡng 1 triệu.
- Giám đốc chi nhánh quyết định hoặc từ chối.
- Nếu miễn phí được duyệt, hệ thống ghi nhận phí phải thu bằng 0 hoặc bút toán điều chỉnh theo quy trình; không sửa biểu phí gốc.

Nếu giao dịch viên vừa lập vừa tự phê duyệt miễn phí, đó là vi phạm phân tách nhiệm vụ nếu chính sách yêu cầu độc lập.

## 17. Quyền phê duyệt và ủy quyền

### 17.1. Ủy quyền có thời hạn

Ủy quyền cần ghi:

- Người ủy quyền và người được ủy quyền.
- Vai trò/phạm vi được thực hiện.
- Loại giao dịch và hạn mức.
- Đơn vị, chi nhánh và đồng tiền.
- Ngày bắt đầu/kết thúc.
- Điều kiện không được ủy quyền tiếp.
- Trạng thái hiệu lực và quyết định thu hồi.

Không dùng chức danh thay cho quyền thực tế. Người có chức danh quản lý nhưng chưa được cấp quyền trên sản phẩm cụ thể không mặc nhiên có thể duyệt.

### 17.2. Ủy quyền thay thế khi vắng mặt

Nếu approver nghỉ phép hoặc vắng mặt:

- Chỉ định người thay thế theo quy trình.
- Kiểm tra hạn mức và phạm vi được ủy quyền.
- Xác định thời gian hiệu lực.
- Không để người lập tự nâng quyền.
- Ghi dấu vết người thay thế và căn cứ.

### 17.3. Thu hồi quyền

Khi nhân viên nghỉ việc, chuyển đơn vị hoặc bị đình chỉ quyền:

- Thu hồi quyền đúng thời điểm.
- Kiểm tra các giao dịch đang chờ duyệt.
- Chuyển hồ sơ sang người có thẩm quyền khác.
- Xác định quyết định đã ban hành có còn hiệu lực không theo quy chế.
- Lưu thời điểm thu hồi và giao dịch bị ảnh hưởng.

### 17.4. Phê duyệt tập thể

Một số khoản cấp tín dụng hoặc ngoại lệ cần hội đồng/ủy ban. Hồ sơ phải ghi:

- Thành phần và điều kiện hợp lệ của cuộc họp.
- Số người tham gia/biểu quyết.
- Nội dung và giới hạn được thông qua.
- Ý kiến bảo lưu nếu có.
- Biên bản và quyết định.
- Người được quyền triển khai quyết định.

Không thay quyết định tập thể bằng một approver cá nhân nếu quy chế yêu cầu biểu quyết.

## 18. Phê duyệt nhiều cấp và điều kiện kèm theo

### 18.1. Phê duyệt tuần tự

Ví dụ một giao dịch cần trưởng đơn vị, giám đốc chi nhánh và cấp hội sở. Mỗi cấp chỉ quyết định sau khi cấp trước hoàn tất. Nếu một cấp từ chối, hồ sơ dừng theo quy tắc; không tiếp tục xin chữ ký để hợp thức hóa.

### 18.2. Phê duyệt song song

Một số giao dịch cần đồng thời ý kiến tín dụng, rủi ro và tuân thủ. Các ý kiến này có thể là điều kiện bắt buộc trước quyết định cuối cùng. Không coi một ý kiến chuyên môn là phê duyệt tài chính nếu người đó không có thẩm quyền.

### 18.3. Phê duyệt có điều kiện

Điều kiện phải có:

- Nội dung cụ thể.
- Người chịu trách nhiệm hoàn tất.
- Bằng chứng xác nhận.
- Thời hạn.
- Người xác nhận điều kiện đã hoàn tất.
- Hậu quả nếu không hoàn tất.

Ví dụ phê duyệt giải ngân có điều kiện hoàn tất đăng ký bảo đảm. Giao dịch không được giải ngân chỉ vì approver đã chấp thuận về nguyên tắc.

### 18.4. Điều kiện hết hạn

Nếu điều kiện không hoàn tất trước hạn, phê duyệt có thể hết hiệu lực hoặc phải trình lại. Không tự kéo dài thời hạn điều kiện.

## 19. Từ chối, trả lại, hủy và thu hồi phê duyệt

| Hành động | Ai thường thực hiện | Ý nghĩa | Tác động |
|---|---|---|---|
| Trả lại (Return) | Checker/Approver theo quyền | Yêu cầu bổ sung hoặc sửa | Giao dịch chưa được thực thi |
| Từ chối (Reject) | Approver có thẩm quyền | Không chấp thuận giao dịch | Dừng luồng; giải phóng giữ nếu có và đủ điều kiện |
| Hủy (Cancel) | Maker/khách/đơn vị vận hành theo trạng thái | Hủy chỉ thị chưa hoàn tất | Không đảo bút toán đã ghi nếu đã thực thi |
| Thu hồi phê duyệt (Revoke) | Cấp có quyền theo quy chế | Thu hồi quyết định trước khi thực thi hoặc trong trường hợp được phép | Dừng thực thi và đánh giá lại |
| Đảo giao dịch (Reverse) | Quy trình tài chính có thẩm quyền | Đảo tác động bút toán đã ghi | Phát sinh bút toán đối ứng |
| Trả lại thanh toán (Return) | Theo luồng thanh toán | Tiền bị ngân hàng nhận/mạng trả lại | Ghi nhận return và hoàn tiền theo quy tắc |

Không dùng “hủy phê duyệt” để thay cho bút toán đảo. Nếu tiền đã ghi Nợ hoặc ghi Có, phải xử lý bằng nghiệp vụ tài chính riêng có liên kết với giao dịch gốc.

## 20. Thay đổi quyền và xung đột lợi ích

### 20.1. Quyền của nhân viên có liên quan khách hàng

Nhân viên có quan hệ lợi ích, quan hệ gia đình hoặc lợi ích tài chính với khách hàng/giao dịch có thể phải khai báo và không tham gia phê duyệt theo chính sách xung đột lợi ích.

### 20.2. Tự duyệt giao dịch của bản thân

Giao dịch liên quan tài khoản cá nhân, người thân hoặc lợi ích riêng của nhân viên cần cơ chế xử lý riêng. Không để nhân viên tự lập, tự kiểm tra và tự phê duyệt giao dịch có lợi ích trực tiếp.

### 20.3. Quyền quản trị không đồng nghĩa quyền kinh doanh

Quản trị viên hệ thống có thể quản lý cấu hình hoặc tài khoản người dùng nhưng không mặc nhiên có quyền phê duyệt nghiệp vụ. Việc cấp quyền phê duyệt phải dựa trên quyết định nhân sự/ủy quyền và được kiểm soát độc lập.

### 20.4. Quyền tạm thời

Quyền tạm thời phải tự hết hạn hoặc được thu hồi theo thời gian đã phê duyệt. Mọi giao dịch được duyệt bằng quyền tạm thời phải lưu căn cứ và thời điểm.

## 21. Tác động đến số dư, hạn mức và bút toán

### 21.1. Lập giao dịch

Thông thường, việc maker tạo bản nháp không làm thay đổi số dư sổ cái. Nếu sản phẩm yêu cầu đặt chỗ ngay khi khách xác nhận, số dư khả dụng có thể giảm do khoản giữ, nhưng phải có sự kiện giữ riêng.

### 21.2. Kiểm soát

Checker kiểm tra không tự làm giảm số dư. Tuy nhiên, nếu giao dịch đang trong luồng có reservation, khoản giữ có thể tiếp tục tồn tại và phải được tính vào số dư khả dụng.

### 21.3. Phê duyệt

Phê duyệt xác nhận ngân hàng cho phép giao dịch được chuyển sang bước thực thi trong phạm vi điều kiện. Không mặc định ghi Nợ/Ghi Có tại thời điểm approver nhấn chấp thuận.

### 21.4. Thực thi

Khi giao dịch được thực thi:

- Chuyển tiền: ghi Nợ tài khoản nguồn và ghi Có/clearing theo luồng.
- Giải ngân: tăng dư nợ và chuyển tiền cho khách/bên thụ hưởng.
- Thu nợ: giảm tiền gửi khách hàng và giảm gốc/lãi/phí theo phân bổ.
- Mở tiền gửi: giảm tiền gửi thanh toán và tăng tiền gửi có kỳ hạn.
- Tất toán tiền gửi: giảm tiền gửi có kỳ hạn và ghi Có tài khoản nhận.
- Miễn phí: ghi nhận điều chỉnh phí theo bút toán được duyệt.
- Thay đổi hạn mức: cập nhật hạn mức được duyệt và phần còn khả dụng; không tự tạo dòng tiền.

### 21.5. Khoản giữ và hạn mức

Nếu ngân hàng giữ tiền trước khi phê duyệt cuối:

- Số dư sổ cái có thể chưa đổi.
- Số dư khả dụng giảm theo khoản giữ.
- Approver cần xem số dư khả dụng sau giữ.
- Khi từ chối/hủy hợp lệ, giải phóng khoản giữ.
- Khi thực thi, chuyển khoản giữ sang bút toán ghi Nợ, tránh giảm khả dụng hai lần.

Với hạn mức tín dụng, cần phân biệt:

- Hạn mức được phê duyệt.
- Hạn mức đã sử dụng.
- Cam kết chưa giải ngân.
- Hạn mức còn khả dụng.
- Hạn mức bị phong tỏa/tạm dừng.

Phê duyệt một giao dịch có thể làm phát sinh cam kết hoặc giữ hạn mức trước khi giải ngân, tùy hợp đồng và chính sách.

## 22. Tình huống nhiều giao dịch đồng thời

### 22.1. Hai lệnh hợp lệ cùng trừ tiền

Tài khoản A có số dư khả dụng 30.000.000 VND. Khách xác nhận hai lệnh độc lập:

- Lệnh T-101: chuyển 18.000.000 VND cho nhà cung cấp X.
- Lệnh T-102: chuyển 15.000.000 VND cho nhà cung cấp Y.

Hai lệnh có mã riêng, chỉ thị riêng và xác thực riêng. Đây là hai giao dịch hợp lệ về mặt ý định nếu khách thực sự yêu cầu cả hai. Tuy nhiên, tổng tiền 33 triệu vượt số dư khả dụng 30 triệu. Ngân hàng phải áp dụng quy tắc xử lý đồng thời:

- Chỉ một lệnh có thể được chấp nhận nếu không có thấu chi và lệnh đó sử dụng 18 triệu hoặc 15 triệu.
- Lệnh còn lại phải bị từ chối/giữ chờ do không đủ số dư, tùy quy tắc.
- Không được để cả hai cùng đọc số dư cũ 30 triệu rồi cùng ghi Nợ thành số dư âm ngoài hạn mức.

Nếu tài khoản có hạn mức thấu chi còn khả dụng ít nhất 3 triệu và điều kiện sản phẩm cho phép, cả hai có thể được xử lý; phần thấu chi sử dụng phải được ghi nhận.

### 22.2. Một lệnh bị gửi lại

Khách gửi T-103 chuyển 10 triệu. Ngân hàng đã ghi Nợ nhưng phản hồi bị timeout. Ứng dụng gửi lại cùng mã T-103. Đây là retry, không phải giao dịch thứ hai:

- Tra cứu trạng thái T-103.
- Trả lại kết quả giao dịch gốc.
- Không tạo thêm yêu cầu thanh toán.
- Không ghi Nợ lần hai.
- Không yêu cầu phê duyệt lại như một giao dịch mới nếu quyết định gốc vẫn hợp lệ.

### 22.3. Hai mã khác nhau nhưng cùng một ý định

Nếu kênh tạo mã mới khi timeout, hai mã có thể vẫn thuộc cùng một ý định. Cần tra cứu tham chiếu kênh, chỉ thị khách hàng, nội dung xác thực, người thụ hưởng, thời điểm, số tiền và dòng tiền thực tế. Không kết luận hai giao dịch độc lập chỉ vì hai mã khác nhau.

### 22.4. Một người duyệt hai lệnh

Một approver có thể duyệt hai lệnh độc lập cùng tài khoản nếu cả hai nằm trong thẩm quyền. Việc duyệt hai lệnh không bỏ qua kiểm tra số dư tổng hợp và rủi ro đồng thời. Mỗi quyết định phải gắn với đúng mã và phiên bản lệnh.

## 23. Xử lý giao dịch chưa rõ kết quả phê duyệt/thực thi

### 23.1. Approver nhấn duyệt nhưng màn hình timeout

Không biết quyết định đã được lưu hay chưa. Cần tra cứu:

- Mã giao dịch.
- Phiên bản dữ liệu được trình duyệt.
- Mã quyết định và người duyệt.
- Thời điểm ghi nhận.
- Trạng thái sau phê duyệt.
- Sự kiện thực thi/bút toán nếu đã chạy.

Không nhấn duyệt lại bằng một mã mới khi chưa xác định quyết định đầu đã được ghi nhận.

### 23.2. Đã duyệt nhưng chưa rõ đã ghi Nợ

Tra cứu sổ cái, tài khoản nguồn, mã bút toán và trạng thái lệnh thanh toán. Nếu chưa ghi Nợ, giao dịch có thể vẫn ở Pending Execution. Nếu đã ghi Nợ nhưng thông báo chậm, gửi lại thông báo từ sự kiện gốc; không ghi Nợ lại.

### 23.3. Đã gửi clearing nhưng chưa có phản hồi

Giữ trạng thái Unknown Outcome. Tra cứu mã thanh toán gốc và ngân hàng nhận. Không tạo lệnh mới với mã khác để thử lại. Khi có kết quả:

- Ghi nhận đã ghi Có/settled.
- Hoặc ghi nhận return/reject và xử lý hoàn tiền.
- Hoặc tiếp tục chờ theo thời hạn của mạng thanh toán.

### 23.4. Người duyệt không phản hồi

Nếu hết thời hạn chờ:

- Đưa giao dịch về trạng thái expired/pending reassignment theo chính sách.
- Không tự động coi là đã duyệt.
- Chuyển sang người thay thế nếu có ủy quyền hợp lệ.
- Kiểm tra số dư/hạn mức và dữ liệu còn hiệu lực trước khi trình lại.

### 23.5. Phê duyệt đã hết hạn

Nếu giao dịch chưa thực thi và quyết định đã hết hiệu lực, yêu cầu trình lại hoặc xác nhận lại theo quy tắc. Không dùng quyết định cũ để thực thi chỉ vì trước đây đã có chữ ký.

## 24. Tải cao, độ trễ và tính đúng của số dư

Trong thời điểm trả lương, cuối ngày, ngày đáo hạn, mùa giải ngân hoặc giờ cao điểm thanh toán, nhiều giao dịch có thể cùng chờ phê duyệt và thực thi. Kiểm soát phải bảo đảm người duyệt không dựa vào dữ liệu số dư/hạn mức đã lỗi thời.

### 24.1. Độ trễ cần đo

Theo dõi riêng:

- Thời gian từ lập đến gửi kiểm soát.
- Thời gian checker xử lý.
- Thời gian chờ approver.
- Thời gian từ quyết định đến thực thi.
- Thời gian từ ghi sổ đến thông báo.
- Thời gian tra cứu giao dịch chưa rõ.
- Thời gian giải phóng khoản giữ sau từ chối/hủy.

Theo dõi p50, p95, p99, tỷ lệ hồ sơ gần hết hạn, tỷ lệ timeout, tỷ lệ phê duyệt lại và tuổi hàng đợi theo loại giao dịch/chi nhánh/kênh. SLA do ngân hàng xác định; ví dụ mục tiêu minh họa p95 kiểm soát lệnh chuyển tiền nội bộ đơn giản dưới 30 giây và p95 phản ánh kết quả phê duyệt lên kênh dưới 5 giây. Đây không phải chuẩn chung.

### 24.2. Số dư và hạn mức phải được kiểm tra lại khi thực thi

Checker và approver có thể xem số dư tại thời điểm duyệt, nhưng giao dịch khác có thể thay đổi số dư trước lúc thực thi. Trước khi ghi Nợ/giải ngân:

- Kiểm tra số dư khả dụng mới nhất.
- Kiểm tra khoản giữ và giao dịch chờ.
- Kiểm tra hạn mức còn khả dụng mới nhất.
- Kiểm tra trạng thái tài khoản và lệnh phong tỏa.
- Nếu điều kiện không còn đạt, dừng thực thi hoặc trình duyệt lại theo chính sách.

### 24.3. Cộng gộp phê duyệt đồng thời

Nếu nhiều lệnh cùng được approver chấp thuận, tổng số tiền phải được kiểm tra theo tài khoản và hạn mức. Không để mỗi lệnh kiểm tra riêng trên cùng số dư cũ rồi vượt tổng khả dụng.

### 24.4. Phê duyệt batch

Với batch lương hoặc chi trả nhà cung cấp:

- Kiểm tra tổng batch và từng dòng.
- Xác định phê duyệt theo tổng hay theo từng giao dịch.
- Xử lý dòng lỗi/được chấp nhận một phần.
- Không coi toàn batch thành công nếu chỉ một phần đã ghi Nợ.
- Lưu quyết định gắn với phiên bản batch và danh sách dòng cụ thể.

Nếu sửa một dòng sau phê duyệt, xác định có cần duyệt lại cả batch hay chỉ dòng thay đổi theo chính sách. Không dùng phê duyệt batch cũ cho nội dung mới chưa được xem.

### 24.5. Trạng thái chưa rõ kết quả

Mỗi giao dịch chờ phải có mã gốc, số tiền, tài khoản, người lập, checker, approver, thời điểm cuối, trạng thái bút toán, clearing và người phụ trách tra soát. Không tạo thêm giao dịch chỉ để giảm hàng chờ.

## 25. Đối soát cuối ngày

### 25.1. Đối soát phê duyệt

- Mã giao dịch và phiên bản được duyệt.
- Người lập, người kiểm soát, người quyết định.
- Vai trò và quyền có hiệu lực tại thời điểm thực hiện.
- Ngưỡng thẩm quyền và cách cộng gộp giá trị.
- Quyết định, thời điểm và điều kiện kèm theo.
- Hồ sơ bị trả lại, từ chối, hết hạn hoặc thu hồi.
- Giao dịch được duyệt nhưng chưa thực thi.

### 25.2. Đối soát số dư và hạn mức

- Số dư sổ cái trước/sau.
- Số dư khả dụng trước/sau.
- Khoản giữ và giải phóng.
- Hạn mức được duyệt/đã sử dụng/còn khả dụng.
- Cam kết chưa giải ngân.
- Số tiền ghi Nợ/Ghi Có và phí.
- Các bút toán đảo/hoàn.

### 25.3. Đối soát thực thi

- Mã lệnh thanh toán.
- Mã bút toán.
- Trạng thái clearing/settlement.
- Ngày giá trị.
- Giao dịch thành công, từ chối, partial hoặc unknown.
- Các giao dịch được duyệt nhưng chưa ghi sổ.
- Các giao dịch ghi sổ nhưng thông báo chưa gửi.

### 25.4. Đối soát retry và giao dịch độc lập

- Một mã yêu cầu có bao nhiêu lần gửi.
- Có bao nhiêu quyết định phê duyệt.
- Có bao nhiêu bút toán tài chính.
- Hai mã khác nhau có cùng tham chiếu/chỉ thị hay không.
- Hai lệnh cùng tài khoản có xác thực độc lập không.
- Tổng tiền ghi Nợ có vượt số dư/hạn mức tại thời điểm xử lý không.

### 25.5. Ngoại lệ cần đưa vào hàng đợi

- Maker tự phê duyệt giao dịch cần độc lập.
- Checker và approver trùng người trái chính sách.
- Người duyệt vượt ngưỡng/ngoài đơn vị.
- Quyền đã hết hạn hoặc bị thu hồi.
- Số tiền/đích nhận thay đổi sau phê duyệt.
- Giao dịch đã duyệt nhưng điều kiện tiên quyết chưa đạt.
- Phê duyệt đã hết hạn nhưng lệnh vẫn thực thi.
- Bút toán phát sinh hai lần cho một chỉ thị.
- Hai lệnh độc lập bị gộp.
- Giao dịch chưa rõ kết quả không có người phụ trách.
- Số dư/hạn mức không khớp sau giao dịch đồng thời.
- Batch chỉ thực thi một phần nhưng trạng thái hiển thị thành công toàn bộ.

Mỗi ngoại lệ cần có mã giao dịch, khách hàng, số tiền, đồng tiền, tài khoản, người liên quan, căn cứ quyền, bút toán, nguyên nhân và thời hạn xử lý. Không chỉnh trực tiếp số dư hoặc lịch sử phê duyệt để làm khớp báo cáo.

## 26. Mẫu bảng theo dõi phê duyệt giao dịch

| Trường | Nội dung |
|---|---|
| Transaction ID | Mã giao dịch |
| Request ID | Mã chỉ thị từ kênh/khách hàng |
| Transaction Version | Phiên bản nội dung được duyệt |
| Product/Transaction Type | Sản phẩm/loại nghiệp vụ |
| Customer/CIF | Khách hàng |
| Source/Destination Account | Tài khoản nguồn/đích |
| Beneficiary | Người thụ hưởng |
| Amount/Currency | Số tiền/đồng tiền |
| Value Date | Ngày giá trị |
| Channel/Branch | Kênh/chi nhánh |
| Maker/Created At | Người lập/thời điểm |
| Checker/Checked At | Người kiểm soát/thời điểm |
| Approver/Approved At | Người quyết định/thời điểm |
| Authority Rule | Quy tắc/hạn mức thẩm quyền |
| Approval Level | Cấp phê duyệt |
| Conditions | Điều kiện kèm theo |
| Balance Before | Số dư trước |
| Available Balance | Số dư khả dụng |
| Limit Used/Available | Hạn mức đã dùng/còn lại |
| Hold Amount | Khoản giữ |
| Decision | Chấp thuận/từ chối/trả lại |
| Execution Status | Trạng thái thực thi |
| Posting Reference | Mã bút toán |
| Clearing Reference | Tham chiếu thanh toán |
| Reversal/Return Reference | Mã đảo/trả lại |
| Audit Evidence | Chứng từ và dấu vết |

Mỗi quyết định phải liên kết đúng phiên bản giao dịch. Nếu có nhiều cấp duyệt, lưu từng cấp thành sự kiện riêng; không chỉ lưu tên người duyệt cuối cùng.

## 27. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra vai trò, quyền hạn, quyết định và tác động tài chính. Ma trận ngưỡng cụ thể do ngân hàng cấu hình theo chính sách được phê duyệt.

### 27.1. Vai trò và phân tách nhiệm vụ

1. **Maker:** Người lập được xác định theo tài khoản cá nhân và đơn vị.
2. **Checker:** Người kiểm soát có quyền trên đúng loại giao dịch.
3. **Approver:** Người quyết định có thẩm quyền đúng hạn mức và phạm vi.
4. **Executor:** Người/quy trình thực thi chỉ dùng giao dịch đã duyệt hợp lệ.
5. **Không tự duyệt:** Maker không tự duyệt giao dịch cần kiểm soát độc lập.
6. **Tách nhiệm vụ:** Checker/approver không trùng người trái chính sách.
7. **Quyền theo phạm vi:** Quyền gắn với sản phẩm, đơn vị, đồng tiền, loại giao dịch và thời hạn.
8. **Xung đột lợi ích:** Người có lợi ích liên quan được xử lý theo quy tắc độc lập.

### 27.2. Ma trận thẩm quyền và hồ sơ

9. **Ngưỡng tiền:** Cấp duyệt được xác định đúng theo số tiền/đồng tiền.
10. **Cộng gộp:** Batch hoặc giao dịch liên quan được cộng gộp theo quy tắc.
11. **Không chia nhỏ né quyền:** Phát hiện dấu hiệu chia nhỏ và chuyển cấp xử lý.
12. **Ủy quyền:** Người thay thế có văn bản/phạm vi/thời hạn hợp lệ.
13. **Thu hồi quyền:** Quyền hết hiệu lực không được dùng cho quyết định mới.
14. **Đúng hồ sơ:** Chỉ thị, hợp đồng, chứng từ và ủy quyền được liên kết.
15. **Đúng chủ thể:** Người ký/người yêu cầu có quyền thực hiện giao dịch.
16. **Đúng số liệu:** Số tiền, phí, tỷ giá, ngày giá trị và người thụ hưởng khớp hồ sơ.

### 27.3. Quyết định và phiên bản

17. **Đúng phiên bản:** Người duyệt xem đúng dữ liệu được thực thi.
18. **Thay đổi trọng yếu:** Sửa tài khoản/số tiền/đồng tiền/người nhận phải trình lại khi cần.
19. **Điều kiện kèm theo:** Chỉ thực thi khi điều kiện được xác nhận hoàn tất.
20. **Nhiều cấp:** Tất cả cấp bắt buộc đã quyết định.
21. **Song song:** Ý kiến rủi ro/tuân thủ bắt buộc có trước quyết định cuối.
22. **Từ chối:** Có lý do và trạng thái dừng phù hợp.
23. **Trả lại:** Có nội dung cần bổ sung và người chịu trách nhiệm.
24. **Hết hạn/thu hồi:** Phê duyệt hết hạn/thu hồi không được dùng để thực thi trái quy định.

### 27.4. Số dư, hạn mức và bút toán

25. **Lập:** Tạo bản nháp không tự ghi Nợ/Ghi Có.
26. **Kiểm soát:** Checker xác nhận không tự tạo hiệu ứng tài chính.
27. **Phê duyệt:** Approved không bị hiểu nhầm là Executed.
28. **Số dư:** Kiểm tra số dư khả dụng mới nhất trước thực thi.
29. **Hạn mức:** Kiểm tra đã sử dụng, cam kết và phần còn khả dụng.
30. **Khoản giữ:** Giữ tiền và ghi Nợ được chuyển đổi không trừ hai lần.
31. **Giải ngân:** Dư nợ tăng khi ghi sổ giải ngân, không chỉ khi duyệt.
32. **Đảo/hoàn:** Bút toán đảo liên kết giao dịch gốc và đúng số tiền.

### 27.5. Retry, tải cao và đối soát

33. **Retry cùng mã:** Trả trạng thái gốc, không tạo thêm quyết định hoặc bút toán.
34. **Hai lệnh độc lập:** Hai chỉ thị được xác thực riêng được xử lý riêng nếu đủ số dư/hạn mức.
35. **Đồng thời:** Nhiều lệnh không dùng cùng số dư cũ để vượt hạn mức.
36. **Timeout duyệt:** Tra cứu quyết định gốc trước khi gửi lại.
37. **Timeout thực thi:** Tra cứu mã thanh toán/bút toán trước khi tạo lệnh mới.
38. **Độ trễ:** Có p50, p95, p99 cho kiểm soát, phê duyệt, thực thi và tra cứu.
39. **Đối soát:** Quyết định, phiên bản, bút toán, số dư và hạn mức khớp.
40. **Dấu vết:** Lưu người lập, kiểm soát, quyết định, căn cứ quyền, thời điểm và lịch sử thay đổi.

## 28. Nguyên tắc vận hành xuyên suốt

Người lập tạo giao dịch và chịu trách nhiệm về chỉ thị/hồ sơ đầu vào. Người kiểm soát xác minh điều kiện, số liệu, số dư, hạn mức và cảnh báo. Người quyết định chấp thuận hoặc từ chối trong phạm vi thẩm quyền. Người thực thi chỉ thực hiện đúng phiên bản đã được duyệt và đủ điều kiện. Các vai trò có thể được tổ chức khác nhau theo sản phẩm, nhưng phân tách nhiệm vụ và giới hạn quyền phải rõ ràng.

Phê duyệt không tự động làm thay đổi số dư sổ cái. Giao dịch chỉ làm thay đổi số dư khi được ghi sổ; khoản giữ có thể làm giảm số dư khả dụng trước đó. Hạn mức được duyệt, hạn mức đã sử dụng, cam kết chưa giải ngân và phần còn khả dụng phải được theo dõi riêng. Mọi thay đổi trọng yếu sau phê duyệt phải được kiểm tra và trình lại theo chính sách.

Retry cùng một chỉ thị chỉ trả trạng thái gốc và không tạo hiệu ứng tài chính lần hai. Hai chỉ thị độc lập có xác thực riêng vẫn là hai giao dịch, nhưng mỗi giao dịch phải kiểm tra số dư/hạn mức mới nhất và không được dùng cùng một số dư cũ để vượt điều kiện. Khi timeout, ngân hàng tra cứu mã gốc, bút toán và clearing trước khi gửi lại. Đối soát cuối ngày phải nối được hồ sơ, người lập, người kiểm soát, người quyết định, phiên bản giao dịch, bút toán, số dư và hạn mức; mọi trạng thái chưa rõ cần có người phụ trách và thời hạn xử lý.
