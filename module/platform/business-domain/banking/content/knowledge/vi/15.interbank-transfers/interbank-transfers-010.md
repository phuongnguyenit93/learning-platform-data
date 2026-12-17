# Từ chối, trả về và hoàn tiền cho người gửi

Trong chuyển tiền liên ngân hàng, một lệnh có thể không đến được ngân hàng nhận, bị ngân hàng nhận từ chối, được quyết toán rồi mới bị trả lại, hoặc đã được ghi Có cho người thụ hưởng nhưng sau đó phát sinh một khoản hoàn tiền. Các trường hợp này không có cùng ý nghĩa và không được xử lý bằng một trạng thái “thất bại” chung.

Ngân hàng gửi phải xác định tiền của người chuyển đang ở đâu, nghĩa vụ thanh toán liên ngân hàng đã phát sinh hay đã hoàn tất, ngân hàng nhận đã ghi Có cho người thụ hưởng chưa và khoản tiền quay về có tham chiếu đúng giao dịch gốc không. Từ đó mới quyết định giải phóng giữ chỗ, hoàn lại tài khoản nguồn, ghi nhận khoản phải thu/phải trả hay tiếp tục tra soát.

Bài này phân biệt ba kết quả chính: **từ chối trước khi quyết toán**, **trả lại sau khi ngân hàng nhận đã tiếp nhận hoặc quyết toán**, và **hoàn tiền cho người gửi**. Trọng tâm là trạng thái tiền, bút toán hai ngân hàng, phí, mã tham chiếu, retry và đối soát. Quy tắc cụ thể phụ thuộc hệ thống thanh toán, thỏa thuận giữa các ngân hàng và điều khoản dịch vụ; ví dụ dưới đây mô tả nguyên tắc nghiệp vụ chung.

## 1. Phân biệt từ chối, trả lại và hoàn tiền

| Thuật ngữ | Thời điểm thường xảy ra | Ý nghĩa | Tác động chính |
|---|---|---|---|
| Từ chối (reject) | Trước khi lệnh được chấp nhận hoặc trước khi quyết toán theo quy tắc của tuyến thanh toán. | Lệnh không được xử lý tiếp vì thiếu điều kiện, sai dữ liệu hoặc vi phạm quy tắc. | Không phát sinh khoản thanh toán cuối cùng cho ngân hàng nhận; giải phóng giữ chỗ hoặc hoàn khoản ghi Nợ nếu đã ghi. |
| Trả lại (return) | Sau khi lệnh đã được ngân hàng nhận hoặc hệ thống thanh toán tiếp nhận; có thể sau quyết toán. | Ngân hàng nhận hoặc thành viên thanh toán gửi một giao dịch trả lại, tham chiếu khoản chuyển ban đầu. | Phát sinh dòng tiền trả về riêng; ngân hàng gửi chỉ hoàn khách hàng khi nhận và đối soát được tiền trả. |
| Hoàn tiền cho người gửi (refund/credit back) | Tại ngân hàng gửi, sau khi có căn cứ trả tiền cho khách hàng. | Ghi Có lại tài khoản nguồn hoặc trả tiền theo phương thức được chấp thuận. | Nghĩa vụ tiền gửi của ngân hàng gửi tăng; phải liên kết với lệnh gốc và khoản tiền trả về. |
| Hủy lệnh (cancel) | Trước khi lệnh không thể thu hồi theo tuyến thanh toán. | Ngân hàng hoặc khách hàng yêu cầu dừng lệnh khi lệnh còn ở trạng thái có thể hủy. | Chỉ hoàn tất khi có xác nhận hủy; gửi yêu cầu hủy không đồng nghĩa tiền đã quay về. |
| Thu hồi lệnh (recall) | Sau khi lệnh đã gửi hoặc đã quyết toán, theo cơ chế của tuyến thanh toán. | Yêu cầu ngân hàng nhận phối hợp trả tiền. | Không bảo đảm thu hồi được; cần chờ chấp thuận và kết quả thanh toán trả lại. |
| Hoàn tiền thương mại | Sau khi người thụ hưởng đã nhận tiền và đồng ý hoàn trả, hoặc theo một nghĩa vụ hoàn tiền riêng. | Người thụ hưởng/ngân hàng của họ tạo một giao dịch thanh toán mới để trả tiền. | Là giao dịch mới, không tự động đảo giao dịch gốc và có thể có mã, phí, thời gian riêng. |

Một lệnh bị từ chối trước quyết toán khác với một khoản tiền đã được chuyển thành công rồi mới trả lại. Khi từ chối, ngân hàng có thể chỉ cần giải phóng giữ chỗ hoặc hủy nghĩa vụ thanh toán chưa hoàn tất. Khi trả lại sau quyết toán, phải có dòng tiền trả về và bút toán tương ứng; không thể chỉ sửa trạng thái giao dịch gốc thành “thất bại” rồi tự tăng số dư khách hàng.

### 1.1. Không đồng nhất yêu cầu hủy với kết quả hủy

Khách hàng có thể yêu cầu hủy lệnh, ngân hàng gửi có thể phát thông điệp hủy/thu hồi, nhưng ngân hàng nhận có thể đã ghi Có hoặc không thể dừng lệnh. Chỉ khi nhận được xác nhận theo quy tắc tuyến thanh toán mới được cập nhật trạng thái hủy tương ứng.

Nếu chưa có kết quả, lệnh phải ở trạng thái chờ hủy/tra soát. Không giải phóng khoản tiền đang có rủi ro đã thanh toán chỉ vì đã gửi yêu cầu hủy.

### 1.2. Không đồng nhất trả lại với hoàn tiền

Ngân hàng nhận có thể phát lệnh trả lại nhưng tiền chưa về đến ngân hàng gửi. Ngân hàng gửi chỉ ghi Có lại tài khoản khách hàng khi đã nhận được tiền hoặc có cơ chế ghi Có tạm thời được phê duyệt. Việc gửi thông báo “đã trả lại” không thay thế bằng chứng dòng tiền đã về.

## 2. Các bên tham gia và hồ sơ giao dịch

Một giao dịch chuyển tiền liên ngân hàng có thể đi qua người chuyển, ngân hàng gửi, hệ thống thanh toán/trung gian, ngân hàng nhận và người thụ hưởng.

| Chủ thể | Trách nhiệm nghiệp vụ | Bằng chứng cần lưu |
|---|---|---|
| Người chuyển | Tạo và xác nhận chỉ thị chuyển tiền; cung cấp thông tin người thụ hưởng. | Mã yêu cầu, nội dung xác nhận, tài khoản nguồn, số tiền và thời điểm. |
| Ngân hàng gửi | Kiểm tra quyền, số dư, hạn mức; ghi Nợ; gửi lệnh; tiếp nhận phản hồi và hoàn tiền nếu đủ căn cứ. | Mã giao dịch nội bộ, bút toán, mã tham chiếu liên ngân hàng, trạng thái và phí. |
| Hệ thống thanh toán/trung gian | Tiếp nhận, kiểm tra, định tuyến, bù trừ hoặc quyết toán theo quy tắc tuyến. | Mã thông điệp, trạng thái, thời điểm, kết quả quyết toán và mã đối chiếu. |
| Ngân hàng nhận | Kiểm tra tài khoản thụ hưởng, ghi Có hoặc từ chối/trả lại theo quy tắc. | Mã giao dịch nhận, lý do từ chối/trả lại, bút toán và tham chiếu lệnh gốc. |
| Người thụ hưởng | Nhận tiền hoặc phối hợp xử lý nếu cần hoàn trả thương mại. | Thông báo nhận tiền, chứng từ và chỉ thị hoàn tiền nếu có. |

### 2.1. Hồ sơ lệnh gốc

Hồ sơ lệnh gốc cần lưu tối thiểu:

- Mã lệnh nội bộ của ngân hàng gửi.
- Mã tham chiếu duy nhất trên tuyến thanh toán.
- Tài khoản nguồn và thông tin người chuyển.
- Ngân hàng nhận, tài khoản thụ hưởng và thông tin người nhận.
- Số tiền, đồng tiền, nội dung chuyển tiền.
- Phí và bên chịu phí.
- Thời điểm lập, duyệt, chấp nhận, ghi Nợ và gửi đi.
- Trạng thái quyết toán và phản hồi của hệ thống thanh toán.
- Bút toán giữ chỗ, ghi Nợ, hoàn trả hoặc điều chỉnh.

### 2.2. Hồ sơ từ chối/trả lại

Thông điệp từ chối hoặc trả lại cần được liên kết với lệnh gốc và có:

- Mã tham chiếu lệnh gốc.
- Mã tham chiếu của thông điệp trả lại.
- Ngân hàng gửi thông điệp và ngân hàng nhận thông điệp.
- Mã lý do và diễn giải.
- Số tiền trả lại, đồng tiền và phí bị khấu trừ nếu có.
- Ngày giá trị và thời điểm phát sinh.
- Trạng thái tiền đã quyết toán hay còn chờ.
- Bằng chứng xác nhận từ tuyến thanh toán.

Không ghép lệnh trả lại chỉ bằng số tiền, tài khoản hoặc thời gian gần nhau. Một khách hàng có thể gửi nhiều lệnh cùng số tiền đến cùng người thụ hưởng trong một ngày.

## 3. Vòng đời giao dịch liên ngân hàng

Một luồng cơ bản có thể gồm các trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> Created: Khách hàng lập lệnh
    Created --> Validating: Kiểm tra quyền và số dư
    Validating --> Rejected: Không đủ điều kiện trước gửi
    Validating --> Reserved: Giữ chỗ nguồn
    Reserved --> Debited: Ghi Nợ nguồn
    Debited --> Sent: Gửi tuyến thanh toán
    Sent --> Rejected: Bị từ chối trước quyết toán
    Sent --> Pending: Chưa rõ kết quả
    Sent --> Settled: Đã quyết toán
    Pending --> Settled: Có xác nhận quyết toán
    Pending --> Rejected: Có xác nhận từ chối
    Settled --> Credited: Ngân hàng nhận ghi Có
    Settled --> ReturnPending: Phát sinh trả lại
    Credited --> ReturnPending: Yêu cầu trả lại hợp lệ
    ReturnPending --> Returned: Tiền trả về đã quyết toán
    Returned --> Refunded: Ngân hàng gửi hoàn tiền khách hàng
    Rejected --> Refunded: Hoàn khoản đã ghi Nợ nếu có
    Refunded --> [*]
    Credited --> [*]
~~~

Sơ đồ khái quát có thể khác theo tuyến thanh toán. Một số hệ thống xác nhận quyết toán và ghi Có gần như đồng thời; một số tuyến có trạng thái tiếp nhận, bù trừ, quyết toán và ghi Có tách biệt. Ngân hàng cần dùng đúng trạng thái do tuyến thanh toán cung cấp.

| Trạng thái | Ý nghĩa | Xử lý số dư khách hàng |
|---|---|---|
| Đã tạo | Lệnh được nhập nhưng chưa được chấp nhận. | Chưa ghi Nợ; có thể chưa giữ chỗ. |
| Đang kiểm tra | Kiểm tra quyền, số dư, người thụ hưởng và điều kiện tuyến. | Chưa có nghĩa vụ thanh toán cuối cùng. |
| Đã giữ chỗ | Tiền được dành cho lệnh. | Số dư khả dụng giảm; số dư sổ cái có thể chưa đổi. |
| Đã ghi Nợ | Tài khoản nguồn giảm theo bút toán. | Số dư sổ cái nguồn giảm. |
| Đã gửi | Lệnh đã được gửi đến hệ thống thanh toán/trung gian. | Chưa đủ để kết luận đã quyết toán. |
| Đang chờ kết quả | Chưa có xác nhận cuối hoặc phản hồi không rõ. | Giữ nguyên khoản tiền liên quan; không tự giải phóng hay hoàn tiền. |
| Bị từ chối | Tuyến hoặc ngân hàng nhận từ chối trước khi hoàn tất theo quy tắc. | Giải phóng giữ chỗ hoặc hoàn khoản ghi Nợ theo trạng thái. |
| Đã quyết toán | Nghĩa vụ liên ngân hàng đã được quyết toán. | Không tự ghi Có lại khách hàng nếu chưa có giao dịch trả lại. |
| Đã Ghi Có người thụ hưởng | Ngân hàng nhận ghi Có tài khoản đích. | Giao dịch gốc hoàn tất theo quy tắc; tiền thuộc quyền của người nhận theo trạng thái tài khoản. |
| Đang trả lại | Có yêu cầu hoặc thông điệp trả lại, tiền chưa về ngân hàng gửi. | Chưa hoàn khách hàng trừ cơ chế tạm ứng được phê duyệt. |
| Đã trả lại | Khoản tiền trả đã về và được đối soát. | Ngân hàng gửi có căn cứ hoàn tiền cho người chuyển. |
| Đã hoàn tiền | Ngân hàng gửi đã Ghi Có lại khách hàng hoặc trả bằng phương thức hợp lệ. | Số dư khách hàng tăng theo số tiền hoàn thực tế. |

Không được coi trạng thái “đã gửi” hoặc “đã tiếp nhận” là “đã quyết toán”. Cũng không được coi thông điệp trả lại đã phát ra là tiền đã về.

## 4. Từ chối trước quyết toán

Từ chối có thể xuất phát từ kiểm tra của ngân hàng gửi, hệ thống thanh toán hoặc ngân hàng nhận trước khi giao dịch hoàn tất.

### 4.1. Các nguyên nhân thường gặp

| Nhóm nguyên nhân | Ví dụ | Bên có thể phát hiện |
|---|---|---|
| Dữ liệu người thụ hưởng | Sai số tài khoản, thông tin định tuyến không hợp lệ, thiếu trường bắt buộc. | Ngân hàng gửi, trung gian hoặc ngân hàng nhận. |
| Tài khoản nhận | Không tồn tại, đã đóng, không nhận loại tiền hoặc không được phép nhận. | Ngân hàng nhận. |
| Hạn chế tài khoản nhận | Cấm Ghi Có hoặc trạng thái tài khoản không cho phép tiếp nhận. | Ngân hàng nhận. |
| Điều kiện thanh toán | Ngoài giờ cắt, tuyến không hoạt động, loại giao dịch không được hỗ trợ. | Ngân hàng gửi hoặc trung gian. |
| Kiểm soát tuân thủ/rủi ro | Lệnh cần xác minh, thông tin không đáp ứng yêu cầu hoặc bị chặn theo quy tắc. | Ngân hàng gửi, trung gian hoặc ngân hàng nhận. |
| Điều kiện tài khoản nguồn | Không đủ số dư, vượt hạn mức, thiếu chữ ký hoặc quyền giao dịch. | Ngân hàng gửi. |
| Lỗi kỹ thuật có kết quả xác định | Thông điệp sai cấu trúc, định dạng không hợp lệ hoặc tuyến trả mã từ chối cuối. | Trung gian hoặc ngân hàng nhận. |

Mã lý do phải phản ánh nguyên nhân thực tế. Không dùng một mã chung “lỗi ngân hàng nhận” cho mọi trường hợp nếu tuyến thanh toán cung cấp lý do cụ thể.

### 4.2. Từ chối trước khi ghi Nợ

Nếu lệnh bị từ chối ngay trong bước kiểm tra nội bộ:

- Không ghi Nợ tài khoản nguồn.
- Không gửi lệnh ra tuyến thanh toán.
- Không thu phí chuyển tiền thành công nếu điều kiện tính phí chưa phát sinh.
- Nếu đã giữ chỗ, giải phóng đúng khoản giữ chỗ.
- Trả mã lý do và thông báo cho khách hàng.

### 4.3. Từ chối sau khi ghi Nợ nhưng trước quyết toán

Nếu ngân hàng đã ghi Nợ nguồn nhưng tuyến thanh toán từ chối trước quyết toán, ngân hàng phải ghi nhận kết quả từ chối và hoàn lại số tiền đã ghi Nợ theo quy trình.

Ví dụ, A chuyển 10.000.000 đồng. Ngân hàng gửi ghi Nợ A và gửi lệnh. Trung gian từ chối vì thông tin định tuyến không hợp lệ, trước khi nghĩa vụ thanh toán được quyết toán. Ngân hàng gửi ghi Có lại A bằng bút toán hoàn liên kết với lệnh gốc.

Không chỉ đổi trạng thái lệnh thành “rejected” mà bỏ qua bút toán hoàn. Nếu khoản ghi Nợ ban đầu chưa được hạch toán chính thức mà chỉ giữ chỗ, chỉ cần giải phóng giữ chỗ, không tạo thêm bút toán Ghi Có.

### 4.4. Từ chối do ngân hàng nhận

Ngân hàng nhận có thể từ chối do tài khoản không tồn tại, đóng, bị cấm Ghi Có hoặc không đáp ứng điều kiện nhận. Cần xác định từ chối xảy ra trước hay sau quyết toán:

- Nếu từ chối trước quyết toán, xử lý như lệnh không hoàn tất theo quy tắc tuyến.
- Nếu tiền đã quyết toán sang ngân hàng nhận, việc trả tiền có thể phải đi theo quy trình return riêng.
- Nếu ngân hàng nhận đã Ghi Có rồi mới phát sinh yêu cầu hoàn trả, không coi đó là từ chối ban đầu.

Mốc quyết toán và trạng thái ghi Có phải được lưu riêng để xác định đúng loại nghiệp vụ.

## 5. Trả lại sau khi đã tiếp nhận hoặc quyết toán

Trả lại là một giao dịch trả tiền có tham chiếu lệnh gốc. Tùy tuyến, ngân hàng nhận có thể trả lại toàn bộ hoặc một phần tiền theo mã lý do được hỗ trợ.

### 5.1. Nguyên nhân trả lại

| Nguyên nhân | Ví dụ | Nội dung cần xác minh |
|---|---|---|
| Tài khoản thụ hưởng không hợp lệ | Tài khoản đóng hoặc không tồn tại nhưng lệnh đã đi qua bước tiếp nhận. | Kết quả tra cứu tài khoản và mã trả lại. |
| Không thể Ghi Có | Tài khoản bị cấm nhận tiền hoặc không nhận loại tiền. | Phạm vi hạn chế và thời điểm hiệu lực. |
| Sai thông tin người nhận | Tên hoặc thông tin định danh không khớp theo quy tắc. | Mức độ sai lệch và quy tắc của ngân hàng nhận. |
| Giao dịch trùng | Ngân hàng nhận xác định đã có một giao dịch gốc khác hoặc lệnh bị xử lý trùng. | Mã tham chiếu của cả hai lệnh; tránh trả nhầm một giao dịch hợp lệ. |
| Yêu cầu trả lại hợp lệ | Người thụ hưởng/ngân hàng nhận xác định cần trả tiền theo căn cứ được phép. | Chấp thuận, căn cứ và trạng thái tiền. |
| Lỗi xử lý sau Ghi Có | Tiền đã vào tài khoản nhưng phát hiện ghi Có nhầm hoặc sai người nhận. | Cơ chế thu hồi, quyền ghi Nợ và sự chấp thuận theo quy định. |

### 5.2. Trả lại toàn bộ và trả lại một phần

Nếu tuyến cho phép trả một phần, phải lưu số tiền gốc, số tiền đã trả, số tiền còn lại và lý do. Không tự chia nhỏ khoản trả nếu tuyến không hỗ trợ hoặc không có căn cứ.

Ví dụ, lệnh gốc 10 triệu đồng, ngân hàng nhận trả lại 6 triệu đồng. Ngân hàng gửi chỉ được hoàn 6 triệu đồng sau khi nhận và đối soát khoản trả. 4 triệu đồng còn lại phải được giải thích: đã được ghi Có, còn tranh chấp hay có một giao dịch trả khác đang chờ.

Tổng các khoản trả lại hợp lệ không được vượt số tiền có thể trả theo giao dịch gốc, sau khi xét các khoản phí được phép khấu trừ.

### 5.3. Phí bị khấu trừ khi trả lại

Ngân hàng nhận hoặc ngân hàng trung gian có thể khấu trừ phí theo thỏa thuận tuyến. Ngân hàng gửi cần phân biệt:

- Số tiền gốc của lệnh.
- Số tiền thực tế được trả về.
- Phí bị khấu trừ tại ngân hàng nhận/trung gian.
- Phí chuyển tiền ban đầu.
- Phí trả lại/tra soát nếu có căn cứ.

Không tự coi phần chênh lệch giữa lệnh gốc và tiền về là mất tiền hoặc tự động thu thêm từ khách hàng. Phải có mã phí, căn cứ và bên chịu phí.

## 6. Hoàn tiền cho người gửi tại ngân hàng gửi

Ngân hàng gửi hoàn tiền cho người chuyển sau khi xác định được căn cứ và số tiền có thể hoàn. Nguồn hoàn thường là khoản tiền trả về đã nhận, hoặc khoản ghi Nợ được hoàn lại do lệnh bị từ chối trước quyết toán.

### 6.1. Điều kiện hoàn tiền

Trước khi Ghi Có lại tài khoản nguồn, ngân hàng cần xác minh:

- Lệnh gốc đã bị từ chối hoặc có khoản trả lại hợp lệ.
- Tiền đã được giải phóng từ khoản giữ chỗ hoặc đã thực sự quay về.
- Số tiền hoàn và đồng tiền khớp với khoản phải trả người chuyển.
- Không có lần hoàn trước đó cho cùng phần tiền.
- Phí được giữ lại/hoàn lại theo điều khoản.
- Tài khoản nhận hoàn còn hoạt động và được phép Ghi Có.
- Không có phong tỏa hoặc quyết định khác ảnh hưởng khoản hoàn.

Nếu khách hàng đã đóng tài khoản nguồn, ngân hàng không tự chuyển tiền sang một tài khoản khác chỉ vì cùng tên khách hàng. Cần áp dụng quy trình trả khoản phải trả, xác minh người nhận và chỉ thị hợp lệ.

### 6.2. Hoàn tiền về đúng tài khoản nguồn

Thông thường, khoản hoàn được ghi Có vào tài khoản đã bị ghi Nợ ban đầu. Điều này giúp đối chiếu dòng tiền và tránh chuyển nhầm cho người khác. Nếu tài khoản nguồn không còn nhận được tiền, ngân hàng xử lý theo quy trình khoản phải trả/chờ chi và xác minh phương thức nhận thay thế.

### 6.3. Hoàn toàn bộ và hoàn một phần

| Loại hoàn | Cách tính |
|---|---|
| Hoàn toàn bộ | Hoàn toàn bộ số tiền đã ghi Nợ/đã được trả lại, trừ khoản phí được phép giữ lại theo điều khoản. |
| Hoàn một phần | Hoàn số tiền thực tế được trả lại; phần còn lại giữ trạng thái đã thanh toán hoặc chờ tra soát. |
| Hoàn phí | Chỉ hoàn phí khi điều khoản hoặc quyết định xử lý yêu cầu. |
| Hoàn tiền tạm thời | Chỉ thực hiện nếu chính sách rủi ro/phê duyệt cho phép, phải đánh dấu tạm thời và có cơ chế thu hồi nếu kết quả cuối khác. |

### 6.4. Hoàn tiền không phải là xóa giao dịch gốc

Lệnh chuyển tiền gốc vẫn phải tồn tại trong lịch sử với trạng thái từ chối, trả lại hoặc đã hoàn tất kèm thông tin liên quan. Khoản hoàn là một bút toán/giao dịch mới liên kết với lệnh gốc. Không xóa lệnh gốc hoặc sửa số tiền chuyển ban đầu để làm như giao dịch chưa từng xảy ra.

## 7. Bút toán tại ngân hàng gửi

Tên tài khoản kế toán thực tế phụ thuộc sơ đồ tài khoản của ngân hàng. Các ví dụ dưới đây chỉ minh họa quan hệ Nợ/Có.

### 7.1. Ghi Nợ khách hàng và phát sinh nghĩa vụ thanh toán

A chuyển 10.000.000 đồng sang ngân hàng B. Ngân hàng A ghi Nợ tài khoản khách hàng và ghi nhận khoản phải trả thanh toán:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng A | 10.000.000 |  |
| Khoản phải trả thanh toán liên ngân hàng |  | 10.000.000 |

Khi quyết toán qua tài khoản thanh toán liên ngân hàng:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả thanh toán liên ngân hàng | 10.000.000 |  |
| Tiền tại tài khoản thanh toán/nostro |  | 10.000.000 |

### 7.2. Từ chối trước quyết toán sau khi đã ghi Nợ

Nếu lệnh bị từ chối và tiền chưa rời khỏi tài khoản thanh toán liên ngân hàng, ngân hàng A đảo/hoàn nghĩa vụ:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả thanh toán liên ngân hàng | 10.000.000 |  |
| Nghĩa vụ tiền gửi khách hàng A |  | 10.000.000 |

Nếu lệnh chỉ giữ chỗ mà chưa ghi Nợ, giải phóng giữ chỗ và không tạo bút toán hoàn tiền.

### 7.3. Đã quyết toán rồi nhận tiền trả lại

Sau khi lệnh gốc đã quyết toán, ngân hàng A nhận tiền trả lại từ tuyến thanh toán. Khi nhận tiền:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Tiền tại tài khoản thanh toán/nostro | 10.000.000 |  |
| Khoản phải trả hoàn tiền cho khách hàng A |  | 10.000.000 |

Khi Ghi Có lại tài khoản khách hàng:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả hoàn tiền cho khách hàng A | 10.000.000 |  |
| Nghĩa vụ tiền gửi khách hàng A |  | 10.000.000 |

Nếu tiền trả về ít hơn lệnh gốc do phí hợp lệ bị khấu trừ, khoản phải trả khách hàng phải phản ánh đúng số tiền thực nhận và cách phân bổ phí theo hợp đồng. Không tự bù phần thiếu vào tài khoản khách hàng nếu chưa có căn cứ.

### 7.4. Tiền trả về nhưng tài khoản nguồn đã đóng

Nếu tài khoản nguồn đã đóng, tiền trả lại có thể được ghi nhận vào khoản phải trả khách hàng/chờ chi. Không Ghi Có vào tài khoản đóng và không chuyển sang tài khoản khác nếu chưa xác minh quyền nhận và có chỉ thị hợp lệ.

### 7.5. Hoàn tiền tạm thời

Nếu ngân hàng quyết định ghi Có tạm thời cho khách hàng trước khi nhận tiền trả về, phải ghi nhận rõ khoản phải thu hoặc nghĩa vụ hoàn trả nếu kết quả cuối không thuận lợi. Việc ghi Có tạm thời cần có cấp phê duyệt, điều kiện thu hồi và trạng thái phân biệt với hoàn tiền cuối cùng. Không trình bày khoản tạm ứng như khoản trả lại đã được đối tác quyết toán.

## 8. Bút toán tại ngân hàng nhận

Ngân hàng nhận cũng phải phân biệt từ chối trước Ghi Có và trả lại sau khi đã ghi Có.

### 8.1. Từ chối trước khi Ghi Có

Nếu tài khoản thụ hưởng không hợp lệ và tiền chưa được ghi Có, ngân hàng nhận không ghi tăng nghĩa vụ tiền gửi người thụ hưởng. Tiền được xử lý theo trạng thái quyết toán và quy tắc tuyến; nếu đã nhận tiền vào tài khoản thanh toán nhưng phải trả lại, ghi nhận khoản phải trả trả lại theo quy trình.

### 8.2. Đã Ghi Có rồi phát sinh trả lại

Nếu ngân hàng nhận đã Ghi Có người thụ hưởng và sau đó có căn cứ trả lại, ngân hàng cần xác định quyền ghi Nợ hoặc cơ chế thu hồi. Không tự ghi Nợ tài khoản người thụ hưởng nếu không có quyền theo hợp đồng, quy định hoặc sự chấp thuận cần thiết.

Nếu tiền đã được người thụ hưởng sử dụng, ngân hàng có thể phải yêu cầu hoàn trả, xử lý khoản phải thu hoặc phối hợp với ngân hàng gửi theo cơ chế trả lại. Quy tắc tuyến có thể giới hạn thời gian và loại giao dịch được phép trả lại.

### 8.3. Tài khoản nhận bị phong tỏa

Nếu khoản tiền đã Ghi Có nhưng bị phong tỏa, ngân hàng nhận phải giữ nguyên dấu vết Ghi Có và trạng thái hạn chế. Việc trả lại không được dùng để né phong tỏa hoặc quyết định có thẩm quyền. Phải xác định có căn cứ trả lại và phạm vi hạn chế trước khi tạo lệnh trả.

## 9. Phí của lệnh gốc, phí trả lại và phí hoàn tiền

Phí cần được xác định theo từng sự kiện, không gom thành một khoản duy nhất.

| Khoản phí | Thời điểm có thể phát sinh | Điều cần kiểm tra |
|---|---|---|
| Phí chuyển tiền ban đầu | Khi ngân hàng tiếp nhận hoặc thực hiện lệnh theo biểu phí. | Sự kiện tính phí, phiên bản biểu phí và bên chịu phí. |
| Phí xử lý lệnh bị từ chối | Nếu biểu phí có khoản riêng và điều kiện đã xảy ra. | Lệnh đã đến bước nào; có thực sự cung cấp dịch vụ tính phí không. |
| Phí ngân hàng trung gian | Theo thỏa thuận tuyến và phương thức phân bổ phí. | Số tiền khấu trừ, bên chịu phí và bằng chứng từ đối tác. |
| Phí trả lại | Nếu tuyến/biểu phí quy định và có sự kiện trả lại. | Có được thu từ người chuyển hay phải do ngân hàng chịu. |
| Phí tra soát/thu hồi | Khi khách hàng yêu cầu dịch vụ tra soát hoặc thu hồi có thu phí. | Điều khoản, yêu cầu khách hàng và kết quả dịch vụ. |
| Phí hoàn tiền | Chỉ khi sản phẩm/biểu phí quy định. | Không mặc định thu thêm chỉ vì phải hoàn giao dịch lỗi. |

Ví dụ, A chuyển 10 triệu đồng và bị ngân hàng nhận từ chối trước quyết toán. Nếu biểu phí chỉ thu phí khi chuyển thành công, ngân hàng phải hoàn cả phí đã thu hoặc không thu phí. Nếu biểu phí quy định phí xử lý lệnh độc lập, có thể thu khoản đó khi điều kiện phát sinh. Cần thông báo rõ số tiền chuyển được hoàn và phí nào được giữ lại.

Nếu lệnh gốc bị gửi lại cùng mã do timeout, không thu phí hai lần. Nếu khách hàng thực sự tạo hai lệnh riêng, phí có thể phát sinh riêng cho từng lệnh theo biểu phí.

## 10. Phân biệt retry lệnh gốc với hai lệnh hợp lệ

Đây là điểm bắt buộc để tránh ghi Nợ hai lần hoặc hoàn tiền nhầm.

**Retry cùng một lệnh** là việc khách hàng bấm lại, ứng dụng tự gửi lại sau timeout hoặc thông điệp được truyền lại trên tuyến. Các lần truyền phải cùng định danh lệnh gốc và cùng nội dung đã xác nhận. Ngân hàng chỉ có một giao dịch kinh tế: một lần ghi Nợ, một nghĩa vụ thanh toán, một khoản trả lại tối đa theo quy tắc và một lần hoàn tiền cho cùng phần tiền.

**Hai lệnh hợp lệ** là hai chỉ thị độc lập có hai mã lệnh và hai bằng chứng xác nhận riêng. Cùng tài khoản nguồn, cùng người thụ hưởng, cùng số tiền và thời gian gần nhau không đủ để kết luận là retry.

| Tình huống | Cách nhận diện | Xử lý |
|---|---|---|
| Cùng mã lệnh được gửi lại sau timeout | Cùng định danh, nội dung và xác nhận gốc. | Trả trạng thái lệnh hiện hữu; không ghi Nợ, gửi thanh toán, thu phí hoặc hoàn tiền lần hai. |
| Cùng mã nhưng đổi số tiền/người nhận | Khóa định danh trùng nhưng nội dung trọng yếu khác. | Từ chối xung đột; yêu cầu lệnh mới nếu khách hàng muốn thay đổi. |
| Hai mã lệnh khác nhau, hai lần xác nhận | Hai chỉ thị độc lập. | Xử lý và đối soát riêng; mỗi lệnh có thể có kết quả từ chối/trả lại riêng. |
| Một lệnh gốc có hai thông điệp trả lại | Hai thông điệp cùng tham chiếu một phần tiền hoặc có cùng mã trả lại. | Chỉ ghi nhận khoản trả hợp lệ một lần; thông điệp trùng phải được nhận diện. |
| Một lệnh gốc có hai lần trả một phần | Hai mã trả lại riêng, tổng tiền trả chưa vượt số tiền có thể trả. | Ghi nhận từng phần, cộng dồn theo giao dịch gốc và kiểm tra tổng. |
| Hai lệnh độc lập cùng bị trả lại | Mỗi return tham chiếu một lệnh gốc khác nhau. | Hoàn từng lệnh theo số tiền thực nhận; không gộp chỉ vì cùng số tiền. |

### 10.1. Ví dụ một lệnh bị gửi lại

A chuyển 10 triệu đồng cho B. Ngân hàng A đã ghi Nợ A và gửi lệnh, nhưng phản hồi từ tuyến thanh toán bị timeout. Ứng dụng gửi lại cùng mã lệnh.

Ngân hàng A phải tra cứu lệnh gốc:

- Nếu lệnh đã quyết toán và B đã được Ghi Có, trả trạng thái thành công.
- Nếu lệnh bị từ chối, trả trạng thái từ chối và hoàn tiền theo bút toán gốc.
- Nếu lệnh đang chờ, giữ trạng thái chờ và tiếp tục tra soát.
- Nếu lệnh đã được trả lại, cập nhật khoản trả và hoàn theo số tiền thực nhận.

Không tạo một lệnh chuyển mới hoặc một khoản hoàn mới chỉ vì khách hàng gửi lại.

### 10.2. Ví dụ hai lệnh hợp lệ cùng số tiền

A xác nhận hai lệnh độc lập, mỗi lệnh 10 triệu đồng, đến cùng người thụ hưởng B. Hai lệnh có hai mã riêng và hai lần xác nhận. Ngân hàng ghi Nợ tổng 20 triệu đồng nếu đủ số dư/hạn mức.

Nếu lệnh thứ nhất được B nhận và lệnh thứ hai bị từ chối, chỉ lệnh thứ hai được hoàn. Không hoàn cả 20 triệu đồng. Nếu cả hai bị trả lại, phải có hai giao dịch trả hoặc bằng chứng trả riêng cho từng lệnh.

### 10.3. Chống trả lại/hoàn tiền trùng

Mỗi khoản trả lại phải có mã định danh riêng và tham chiếu lệnh gốc. Ngân hàng phải kiểm tra:

- Mã return đã được ghi nhận chưa.
- Return tham chiếu lệnh gốc nào.
- Số tiền trả lại có vượt số dư có thể trả của lệnh gốc không.
- Return toàn bộ hay một phần.
- Khoản tiền đã được dùng để hoàn khách hàng chưa.
- Có thông điệp điều chỉnh/hủy return sau đó không.

Không chỉ kiểm tra mã lệnh gốc; một lệnh có thể có nhiều khoản trả một phần hợp lệ. Cần chống trùng theo mã return và kiểm soát tổng số tiền đã trả.

## 11. Xử lý giao dịch chưa rõ kết quả

Khi mất phản hồi, ngân hàng không biết lệnh đã bị từ chối, đã quyết toán hay đang được ngân hàng nhận xử lý. Đây là trạng thái cần tra soát, không phải kết luận thất bại.

| Tình huống | Việc phải làm | Không được làm |
|---|---|---|
| Đã ghi Nợ, chưa có phản hồi tuyến | Tra cứu theo mã tham chiếu; giữ khoản tiền và trạng thái chờ. | Gửi lệnh mới bằng mã khác hoặc hoàn tiền chỉ từ timeout. |
| Trung gian báo đã tiếp nhận nhưng chưa quyết toán | Theo dõi trạng thái đến kết quả cuối. | Coi tiếp nhận là quyết toán. |
| Đã quyết toán nhưng chưa có xác nhận Ghi Có đích | Tra cứu ngân hàng nhận và trạng thái người thụ hưởng. | Tự ghi Có lại người gửi như lệnh bị từ chối. |
| Ngân hàng nhận nói đã trả lại nhưng tiền chưa về | Theo dõi giao dịch return và dòng tiền thanh toán trả. | Hoàn khách hàng dựa trên thông báo chưa có bằng chứng tiền về, trừ cơ chế tạm ứng được duyệt. |
| Tiền trả về nhưng thiếu mã tham chiếu | Đưa vào khoản tiền chưa xác định, tra soát theo dữ liệu liên quan. | Ghép vào lệnh gần nhất chỉ vì số tiền trùng. |
| Có hai khoản trả về giống nhau | Kiểm tra mã return, lệnh gốc và tổng tiền. | Ghi Có khách hàng hai lần. |

### 11.1. Thông tin cần giữ trong trạng thái chờ

Hồ sơ tra soát phải lưu:

- Mã lệnh gốc và mã tham chiếu liên ngân hàng.
- Mã thông điệp gửi, phản hồi và thông điệp trả lại.
- Số tiền, đồng tiền, phí và ngày giá trị.
- Trạng thái ghi Nợ nguồn và quyết toán.
- Trạng thái Ghi Có của ngân hàng nhận nếu có.
- Thời điểm gửi/nhận từng thông điệp.
- Lần tra cứu, kết quả và đơn vị chịu trách nhiệm.
- Số tiền đã trả về, đã hoàn khách hàng và còn chờ.

### 11.2. Quy tắc thời hạn tra soát

Mỗi tuyến thanh toán có thời hạn tra soát, thời hạn gửi return và quy tắc xử lý riêng. Ngân hàng phải áp dụng đúng thỏa thuận tuyến; không tự đặt một thời hạn chung cho mọi kênh. Khi vượt SLA, hồ sơ cần được chuyển cấp xử lý và thông báo khách hàng về tình trạng, số tiền đang chờ và thời gian cập nhật tiếp theo.

## 12. Tài khoản nguồn không còn nhận được tiền hoàn

Tài khoản nguồn có thể đã đóng, bị phong tỏa hoặc bị hạn chế Ghi Có khi khoản trả lại về đến ngân hàng gửi.

| Trạng thái tài khoản nguồn | Cách xử lý khoản hoàn |
|---|---|
| Hoạt động bình thường | Ghi Có lại tài khoản nguồn theo số tiền được hoàn. |
| Đã đóng | Ghi nhận khoản phải trả/chờ chi; xác minh người có quyền nhận và phương thức trả thay thế. |
| Bị khóa Ghi Có | Không Ghi Có trái phạm vi; theo dõi khoản phải trả và xử lý theo quyết định. |
| Bị phong tỏa một phần/toàn bộ | Xác định khoản hoàn có thuộc phạm vi phong tỏa hay không; không tự chuyển sang tài khoản khác. |
| Chủ tài khoản thay đổi tư cách hoặc có tranh chấp | Xác minh người có quyền nhận tiền; không trả cho người yêu cầu đầu tiên nếu thiếu căn cứ. |

Việc khoản hoàn quay về không làm mất hiệu lực của hạn chế tại tài khoản nguồn. Ngân hàng phải tuân thủ đúng phạm vi quyết định và quy trình trả khoản phải trả.

## 13. Xử lý hoàn tiền thương mại sau khi người thụ hưởng đã nhận tiền

Không phải mọi khoản tiền quay lại đều là return của ngân hàng nhận. Nếu người thụ hưởng đã nhận tiền hợp lệ rồi đồng ý hoàn trả do hủy đơn hàng, trả hàng hoặc thỏa thuận thương mại, đây thường là một giao dịch thanh toán mới.

| Tiêu chí | Return theo tuyến thanh toán | Hoàn tiền thương mại |
|---|---|---|
| Chủ thể khởi tạo | Ngân hàng nhận hoặc thành viên thanh toán theo quy tắc tuyến. | Người thụ hưởng hoặc ngân hàng của họ theo chỉ thị mới. |
| Liên kết giao dịch | Tham chiếu lệnh gốc và mã lý do return. | Có thể tham chiếu lệnh gốc để giải thích nhưng là giao dịch mới. |
| Cơ sở | Quy tắc thanh toán, lỗi hoặc lý do return được chấp nhận. | Thỏa thuận thương mại, chính sách hoàn tiền hoặc nghĩa vụ riêng. |
| Phí | Theo quy tắc return và thỏa thuận tuyến. | Theo phí của giao dịch mới hoặc chính sách miễn phí. |
| Tác động | Ghi nhận dòng tiền trả lại và hoàn khách hàng theo số thực nhận. | Ghi nhận một lệnh chuyển mới vào tài khoản người gửi. |

Nếu người thụ hưởng đã sử dụng tiền, ngân hàng gửi không thể tự động ghi Nợ tài khoản của họ chỉ vì người chuyển yêu cầu hoàn. Cần có cơ chế thu hồi hợp lệ, sự chấp thuận hoặc căn cứ pháp lý.

## 14. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều lệnh có thể cùng bị từ chối, trả lại hoặc timeout. Batch nhận return có thể chạy đồng thời với batch hoàn tiền khách hàng. Ngân hàng phải bảo đảm một khoản trả không được dùng để hoàn nhiều lần và một lệnh gốc có thể được đối chiếu đến trạng thái cuối.

### 14.1. Một giao dịch kinh tế có một kết quả hoàn tiền cho từng phần

Nếu lệnh gốc 10 triệu đồng bị trả lại toàn bộ, tổng số tiền hoàn khách hàng không vượt số tiền phải hoàn theo quy tắc sau khi xét phí hợp lệ. Nếu có hai return một phần 4 triệu và 6 triệu, ngân hàng có thể hoàn hai phần khi từng khoản đã nhận và đối soát, nhưng tổng hoàn không vượt 10 triệu đồng trừ khi có khoản bồi hoàn riêng được phê duyệt.

### 14.2. Không chạy lại batch tạo bút toán trùng

Nếu batch nhận return bị chạy lại sau timeout, cùng mã return phải được nhận diện là đã xử lý hoặc đang xử lý. Nếu batch hoàn tiền khách hàng chạy lại, phải kiểm tra khoản phải trả đã được tất toán chưa. Không dùng việc batch không trả phản hồi làm lý do ghi Có lại lần nữa.

### 14.3. Kiểm soát thứ tự ghi nhận

Ngân hàng cần xác định rõ các mốc:

- Nhận thông điệp return.
- Xác thực mã return và lệnh gốc.
- Nhận tiền thanh toán trả về.
- Đối soát số tiền thực nhận.
- Ghi nhận khoản phải trả cho người gửi.
- Ghi Có tài khoản khách hàng.
- Thông báo hoàn tiền.

Nếu thông điệp return đến trước tiền thanh toán, hồ sơ ở trạng thái chờ tiền. Nếu tiền đến trước thông điệp, khoản tiền phải được đưa vào trạng thái chưa xác định cho đến khi ghép đúng lệnh. Không hoàn khách hàng chỉ vì một trong hai thành phần đã đến.

### 14.4. SLA và chỉ tiêu vận hành

Cần xác định SLA cho:

- Nhận và xác thực phản hồi từ chối.
- Nhận thông điệp return.
- Nhận tiền trả về từ tuyến thanh toán.
- Ghép return với lệnh gốc.
- Hoàn tiền cho khách hàng sau khi đủ điều kiện.
- Tra soát giao dịch chưa rõ kết quả.
- Thông báo trạng thái cho khách hàng.

Theo dõi độ trễ P95/P99, tỷ lệ return được ghép tự động, tỷ lệ hoàn khách hàng đúng SLA, tuổi khoản tiền chờ, số tiền chưa xác định và tỷ lệ return/hoàn trùng. SLA của thông điệp return không đồng nghĩa SLA tiền đã về hoặc SLA khách hàng đã được hoàn.

### 14.5. Đối soát giao dịch chưa rõ kết quả

Đối chiếu sổ phụ khách hàng, sổ cái, tài khoản thanh toán liên ngân hàng/nostro, báo cáo trung gian và thông điệp return. Nếu chưa rõ tiền đã về hay chưa, giữ khoản chờ và phân công xử lý. Khi có kết quả muộn, cập nhật đúng lệnh gốc và chỉ ghi bút toán còn thiếu.

## 15. Đối soát từ lệnh gốc đến hoàn tiền

Đối soát phải chứng minh được toàn bộ chuỗi: lệnh gốc → ghi Nợ → gửi và quyết toán → từ chối/trả lại → tiền về → hoàn khách hàng.

| Nguồn dữ liệu | Trường cần đối chiếu | Mục tiêu |
|---|---|---|
| Lệnh gốc tại ngân hàng gửi | Mã lệnh, tài khoản nguồn, ngân hàng nhận, người thụ hưởng, số tiền và đồng tiền. | Xác định chỉ thị khách hàng. |
| Sổ phụ nguồn | Ghi Nợ, giữ chỗ, bút toán hoàn, số dư trước/sau. | Xác nhận tiền đã trừ và hoàn bao nhiêu. |
| Thông điệp thanh toán | Mã tham chiếu, thời điểm gửi, trạng thái tiếp nhận/quyết toán. | Xác định lệnh đã đi đến giai đoạn nào. |
| Báo cáo quyết toán | Số tiền, đồng tiền, ngày giá trị, tài khoản thanh toán. | Xác nhận dòng tiền đã quyết toán. |
| Thông điệp reject/return | Mã lý do, mã lệnh gốc, số tiền trả và mã return. | Phân biệt từ chối và trả lại. |
| Sao kê ngân hàng nhận/trung gian | Dòng tiền trả về, phí khấu trừ và tham chiếu. | Xác nhận số tiền thực tế đã quay về. |
| Sổ cái/tài khoản chờ | Khoản phải trả, khoản chờ, bút toán hoàn và điều chỉnh. | Bảo đảm tiền không bị mất hoặc ghi trùng. |
| Hồ sơ hoàn tiền khách hàng | Tài khoản nhận, số tiền, phí, ngày Ghi Có và thông báo. | Chứng minh khách hàng đã nhận đúng khoản hoàn. |

### 15.1. Ghép giao dịch theo mã tham chiếu

Ưu tiên ghép bằng mã lệnh gốc, mã tham chiếu liên ngân hàng và mã return. Sau đó đối chiếu tài khoản nguồn, ngân hàng nhận, tài khoản thụ hưởng, đồng tiền, số tiền và ngày giá trị.

Không ghép chỉ bằng số tiền hoặc thời gian. Nếu hai lệnh độc lập cùng 10 triệu đồng đến cùng ngân hàng nhận, một khoản return 10 triệu đồng phải xác định rõ thuộc lệnh nào.

### 15.2. Các sai lệch thường gặp

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Lệnh bị từ chối nhưng tài khoản nguồn chưa được hoàn | Có reject cuối nhưng vẫn còn ghi Nợ. | Kiểm tra giữ chỗ/ghi Nợ và lập bút toán hoàn theo trạng thái. |
| Lệnh đã quyết toán nhưng bị xử lý như reject | Không có return nhưng ngân hàng tự ghi Có lại người gửi. | Xác định dòng tiền đã đi đâu; xử lý khoản phải thu/điều chỉnh có căn cứ. |
| Có thông điệp return nhưng chưa có tiền về | Return được nhận nhưng sao kê thanh toán chưa có dòng tiền. | Giữ trạng thái chờ tiền; không hoàn cuối cùng nếu không có cơ chế tạm ứng. |
| Tiền về nhưng thiếu mã tham chiếu | Khoản tiền vào nostro không ghép được với lệnh gốc. | Đưa vào khoản chưa xác định, tra soát ngân hàng đối tác. |
| Return bị ghi nhận hai lần | Cùng mã return tạo hai khoản phải trả. | Chặn bản trùng, hoàn/điều chỉnh khoản ghi nhận sai. |
| Hai lệnh hợp lệ bị gộp thành một | Hai mã lệnh nhưng chỉ một return/hoàn. | Đối chiếu riêng từng lệnh và số tiền tương ứng. |
| Phí bị trừ sai | Tiền về ít hơn nhưng không có mã phí hoặc điều khoản. | Tra soát phí với ngân hàng trung gian/nhận; không tự quy kết cho khách hàng. |
| Hoàn khách hàng trước khi đủ căn cứ | Có Ghi Có khách hàng nhưng chưa nhận tiền return và không có phê duyệt tạm ứng. | Rà soát khoản phải thu và thẩm quyền; điều chỉnh theo chính sách. |
| Hoàn đúng tiền nhưng sai tài khoản | Tài khoản nguồn đóng hoặc bị hạn chế Ghi Có. | Xử lý khoản phải trả và xác minh người có quyền nhận. |

Mọi điều chỉnh phải có mã lệnh gốc, mã return, số tiền, đồng tiền, phí, ngày giá trị, lý do, người phê duyệt và bút toán liên kết. Không xóa giao dịch ban đầu để làm số dư cuối ngày khớp.

## 16. Thông báo khách hàng và xử lý khiếu nại

Thông báo cần phân biệt rõ lệnh bị từ chối, đang chờ trả lại, tiền đã về và đã hoàn khách hàng.

| Trạng thái thực tế | Thông tin nên cung cấp |
|---|---|
| Từ chối trước quyết toán | Lệnh không được thực hiện, lý do, số tiền đã giải phóng/hoàn và phí có phát sinh hay không. |
| Đã quyết toán, đang chờ return | Lệnh gốc đã được gửi/đã quyết toán; yêu cầu trả lại đang xử lý; tiền chưa được hoàn nếu chưa đủ điều kiện. |
| Đã nhận tiền return | Số tiền thực nhận, phí khấu trừ hợp lệ và thời gian dự kiến ghi Có khách hàng. |
| Đã hoàn tiền | Số tiền, tài khoản nhận, ngày Ghi Có, mã tham chiếu và phí được hoàn/giữ. |
| Chưa rõ kết quả | Mã tra soát, số tiền đang chờ và thời điểm cập nhật tiếp theo. |

Nếu khách hàng khiếu nại rằng người nhận chưa nhận được tiền, ngân hàng phải xác định người nhận chưa được Ghi Có, đã được Ghi Có nhưng tiền bị hạn chế, lệnh đang chờ hay đã trả lại. Không sử dụng từ “hoàn tiền” khi ngân hàng mới gửi yêu cầu thu hồi.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng phân biệt đúng từ chối, trả lại và hoàn tiền. Mã lý do, thời hạn và phí cụ thể phải theo quy tắc tuyến thanh toán và biểu phí của ngân hàng.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Lệnh bị từ chối tại ngân hàng gửi trước khi ghi Nợ. | Không phát sinh bút toán ghi Nợ; không gửi lệnh ra tuyến; không thu phí thành công; trả lý do rõ. |
| AC-02 | Lệnh đã giữ chỗ nhưng bị từ chối trước khi quyết toán. | Giải phóng đúng khoản giữ chỗ; số dư khả dụng nguồn được phục hồi một lần. |
| AC-03 | Lệnh đã ghi Nợ nhưng bị trung gian từ chối trước quyết toán. | Ghi Có lại nguồn theo bút toán liên kết; không để lệnh ở trạng thái thành công. |
| AC-04 | Ngân hàng nhận từ chối do tài khoản thụ hưởng không tồn tại trước quyết toán. | Lưu mã lý do; xử lý từ chối/hoàn nguồn theo quy tắc; không tạo khoản phải trả return nếu chưa có dòng tiền trả sau quyết toán. |
| AC-05 | Lệnh đã quyết toán, ngân hàng nhận gửi return toàn bộ. | Ghi nhận return theo mã tham chiếu gốc; chỉ hoàn khách hàng khi tiền về hoặc cơ chế tạm ứng được phê duyệt. |
| AC-06 | Lệnh đã quyết toán, ngân hàng nhận trả lại một phần. | Ghi nhận số tiền thực trả; phần còn lại giữ trạng thái đã thanh toán/chờ tra soát; tổng hoàn không vượt số tiền có thể trả. |
| AC-07 | Có thông điệp return nhưng tiền chưa về ngân hàng gửi. | Trạng thái chờ tiền; chưa hoàn cuối cùng cho khách hàng nếu không có phê duyệt tạm ứng. |
| AC-08 | Tiền return về nhưng thiếu mã tham chiếu. | Đưa vào khoản chưa xác định; tra soát, không ghép theo số tiền/thời gian đơn thuần. |
| AC-09 | Tiền return đã về, tài khoản nguồn còn hoạt động. | Ghi Có đúng tài khoản nguồn theo số tiền thực nhận và phí hợp lệ; liên kết với lệnh gốc. |
| AC-10 | Tiền return về nhưng tài khoản nguồn đã đóng. | Theo dõi khoản phải trả/chờ chi; xác minh người nhận và chỉ thị thay thế; không ghi Có vào tài khoản đóng. |
| AC-11 | Tài khoản nguồn bị phong tỏa khi tiền return về. | Áp dụng đúng phạm vi phong tỏa; không chuyển tiền sang tài khoản khác để né hạn chế. |
| AC-12 | Phí chuyển tiền ban đầu và phí return có quy tắc khác nhau. | Tính từng khoản theo biểu phí/thỏa thuận; thông báo số tiền gốc, phí giữ lại và phí hoàn. |
| AC-13 | Lệnh gốc bị gửi lại cùng mã sau timeout. | Chỉ một giao dịch kinh tế; không ghi Nợ, gửi thanh toán, thu phí hoặc hoàn tiền lần hai. |
| AC-14 | Hai lệnh hợp lệ riêng cùng số tiền và cùng người thụ hưởng. | Hai lệnh có hai mã và xác nhận riêng; xử lý reject/return/hoàn riêng cho từng lệnh. |
| AC-15 | Một lệnh gốc có thông điệp return bị gửi lại. | Nhận diện mã return trùng; chỉ ghi nhận tiền trả và khoản phải trả một lần. |
| AC-16 | Một lệnh gốc có hai khoản return một phần hợp lệ. | Cộng dồn đúng từng khoản; kiểm soát tổng tiền trả không vượt phạm vi được phép. |
| AC-17 | Hoàn tiền thương mại sau khi người thụ hưởng đã nhận tiền. | Xử lý như giao dịch mới; không tự đảo lệnh gốc hoặc ghi Nợ người nhận khi thiếu căn cứ. |
| AC-18 | Khách hàng yêu cầu thu hồi lệnh đã quyết toán. | Gửi yêu cầu recall theo tuyến; không thông báo đã hủy/hoàn trước khi có kết quả. |
| AC-19 | Batch nhận return hoặc batch hoàn tiền bị chạy lại. | Chống xử lý trùng theo mã return và phần tiền đã hoàn; không Ghi Có khách hàng hai lần. |
| AC-20 | Đối soát cuối ngày giữa lệnh gốc, quyết toán, return và hoàn tiền. | Mỗi lệnh có trạng thái cuối hoặc lý do chờ; sổ phụ, sổ cái, tài khoản thanh toán và thông điệp khớp. |
| AC-21 | Tải cao với nhiều lệnh reject/return đồng thời. | Không ghép nhầm lệnh; P95/P99 đạt SLA; khoản tiền chờ có tuổi và người xử lý; không hoàn trùng. |
| AC-22 | Timeout sau khi gửi return hoặc hoàn tiền. | Tra cứu mã thông điệp/lệnh gốc; lần gửi lại trả trạng thái gốc; không tạo khoản trả/hoàn mới. |
| AC-23 | Người gửi khiếu nại khoản tiền chưa quay về. | Tra cứu được trạng thái quyết toán, mã return, tiền thực nhận và trạng thái hoàn; thông báo đúng giai đoạn. |

Một ca nghiệm thu cần lưu mã lệnh gốc, mã tham chiếu liên ngân hàng, mã return, tài khoản nguồn, ngân hàng nhận, số tiền gốc, số tiền trả, phí, ngày giá trị, trạng thái quyết toán, bút toán hoàn và chứng từ Ghi Có khách hàng. Với retry, phải chứng minh nhiều lần truyền cùng trỏ về một giao dịch gốc. Với hai lệnh độc lập, phải có hai mã và hai bằng chứng xác nhận riêng.

## 18. Checklist từ chối, trả lại và hoàn tiền

- Lệnh bị từ chối trước quyết toán hay đã quyết toán rồi mới bị trả lại?
- Tài khoản nguồn đã bị ghi Nợ hay mới chỉ giữ chỗ?
- Ngân hàng nhận đã Ghi Có người thụ hưởng chưa?
- Có mã return và tham chiếu lệnh gốc hợp lệ không?
- Tiền trả lại đã thực sự về ngân hàng gửi hay mới có thông điệp?
- Return là toàn bộ hay một phần; tổng các phần đã trả là bao nhiêu?
- Có phí trung gian, phí trả lại hoặc phí chuyển tiền được phép giữ lại không?
- Tài khoản nguồn còn hoạt động và được phép Ghi Có không?
- Có phong tỏa hoặc tranh chấp ảnh hưởng khoản hoàn không?
- Một lệnh gửi lại có bị ghi Nợ/hoàn tiền/thu phí hai lần không?
- Hai lệnh độc lập có được xử lý và đối soát riêng không?
- Batch return/hoàn tiền có chống trùng theo mã thông điệp không?
- Bút toán tại ngân hàng gửi và ngân hàng nhận có phản ánh đúng dòng tiền không?
- Khách hàng được thông báo đúng trạng thái và số tiền thực tế chưa?

Một khoản chuyển chỉ được xem là đã hoàn tiền khi ngân hàng xác định đúng lệnh gốc, có căn cứ từ chối hoặc trả lại, đối soát được số tiền quay về và đã ghi Có khách hàng hoặc hoàn bằng phương thức hợp lệ. Nếu mới có yêu cầu hủy, thông điệp return hoặc trạng thái timeout, khoản tiền vẫn phải được theo dõi riêng cho đến khi có kết quả cuối. Cách xử lý này giúp tránh hoàn tiền trùng, tránh ghi nhận thất bại khi tiền đã quyết toán và bảo đảm số dư khách hàng khớp với dòng tiền thực tế.

