# Giao dịch được thực hiện trực tiếp và giao dịch cần phê duyệt

Trong ngân hàng, không phải mọi giao dịch đều cần một người khác phê duyệt trước khi thực hiện. Một số giao dịch được xử lý trực tiếp sau khi khách hàng hoặc người dùng có thẩm quyền xác nhận, hệ thống kiểm tra tài khoản, số dư, hạn mức và các điều kiện kiểm soát. Những giao dịch khác phải chờ một hoặc nhiều cấp phê duyệt theo hợp đồng, ma trận ủy quyền, loại sản phẩm, số tiền hoặc mức rủi ro.

**Thực hiện trực tiếp** là luồng giao dịch được xử lý tự động sau khi các điều kiện bắt buộc đã đạt, không phải chờ một bước phê duyệt thủ công bổ sung. Điều đó không có nghĩa ngân hàng bỏ qua xác thực khách hàng, kiểm tra số dư, hạn mức, trạng thái tài khoản, kiểm soát gian lận hoặc tuân thủ. **Giao dịch cần phê duyệt** là giao dịch phải có quyết định của một hoặc nhiều chủ thể được ủy quyền trước khi chuyển sang bước thực hiện. Phê duyệt chỉ xác nhận giao dịch được phép tiếp tục theo phạm vi đã duyệt; nó không đồng nghĩa tiền đã được ghi Nợ, người thụ hưởng đã nhận tiền hoặc giao dịch đã quyết toán.

Phân tích nghiệp vụ phải tách rõ bốn việc: **khách hàng/đơn vị chấp thuận giao dịch**, **ngân hàng kiểm tra điều kiện**, **người có thẩm quyền phê duyệt nếu cần**, và **hệ thống thực hiện/ghi sổ giao dịch**. Khi một lệnh đang chờ phê duyệt, ngân hàng phải xác định số dư có bị giữ chỗ hay không, thời hạn chờ, người có quyền xử lý và cách giải phóng khoản giữ nếu lệnh bị từ chối/hết hạn. Khi tải cao hoặc kết quả chưa rõ, phải tra cứu lệnh gốc và phân biệt retry cùng một lệnh với hai lệnh hợp lệ độc lập.

## 1. Phân biệt thực hiện trực tiếp và phê duyệt bổ sung

| Tiêu chí | Thực hiện trực tiếp | Giao dịch cần phê duyệt |
|---|---|---|
| Điều kiện áp dụng | Giao dịch nằm trong phạm vi được phép tự động xử lý và vượt qua các kiểm tra bắt buộc | Giao dịch chạm ngưỡng/điều kiện cần quyết định của người có thẩm quyền |
| Chủ thể chấp thuận | Khách hàng/người dùng có quyền xác nhận; có thể là một người theo ủy quyền | Khách hàng/người tạo lệnh và một hoặc nhiều approver theo ma trận |
| Bước thủ công bổ sung | Không có bước phê duyệt thủ công riêng sau xác thực và kiểm soát tự động | Có bước chờ approver, quorum hoặc cấp kiểm soát |
| Trạng thái trước thực hiện | Có thể đi từ tiếp nhận/kiểm tra sang executing nếu mọi điều kiện đạt | Pending approval/partially approved trước khi approved/ready |
| Số dư | Kiểm tra tại thời điểm thực hiện; có thể giữ chỗ tùy sản phẩm | Có thể giữ chỗ từ lúc gửi, khi đủ phê duyệt hoặc chỉ kiểm tra trước thực hiện |
| Hạn mức | Kiểm tra theo quyền tự động, hạn mức giao dịch/ngày và hạn mức sản phẩm | Kiểm tra hạn mức và cấp phê duyệt; có thể cần nhiều cấp theo số tiền/rủi ro |
| Nếu bị từ chối | Từ chối tự động theo mã lý do; không tạo bút toán thanh toán | Ghi nhận người/quyết định từ chối; giải phóng khoản giữ nếu có |
| Bằng chứng | Consent/authentication, kết quả rule, limit check và transaction reference | Các bằng chứng trên cộng approval record, approver, vai trò, thời điểm và version lệnh |

### 1.1. Thực hiện trực tiếp không có nghĩa là bỏ xác thực

Khách hàng cá nhân có thể xác nhận chuyển tiền bằng mật khẩu, sinh trắc học, OTP hoặc phương thức xác thực mạnh theo yêu cầu của kênh. Sau khi xác thực thành công, hệ thống kiểm tra số dư, hạn mức, tài khoản nhận, cảnh báo rủi ro và các điều kiện sản phẩm. Nếu giao dịch nằm trong phạm vi được phép xử lý tự động, hệ thống có thể thực hiện ngay mà không chờ nhân viên ngân hàng duyệt thủ công.

Tương tự, một nhân viên ngân hàng có thể được ủy quyền thực hiện trực tiếp một nghiệp vụ trong hạn mức của mình. Quyền này vẫn phải được kiểm soát theo vai trò, phạm vi tài khoản, loại giao dịch và hạn mức; không phải quyền truy cập hệ thống là đủ để tự ý ghi sổ.

### 1.2. Phê duyệt bổ sung không thay thế xác thực và kiểm soát

Một lệnh được approver duyệt vẫn phải qua kiểm tra cuối về trạng thái tài khoản, số dư khả dụng, hạn mức còn lại, ngày hiệu lực, người thụ hưởng và các chặn tuân thủ. Nếu điều kiện thay đổi trong thời gian chờ, lệnh có thể không được thực hiện dù đã đủ phê duyệt. Ví dụ tài khoản nguồn bị phong tỏa sau khi lệnh được duyệt; ngân hàng phải xử lý theo thời điểm hiệu lực và loại phong tỏa.

### 1.3. Phê duyệt của khách hàng khác phê duyệt nội bộ

Trong giao dịch cá nhân, thao tác xác nhận của khách hàng có thể là sự chấp thuận thanh toán theo phương thức xác thực của kênh. Trong doanh nghiệp, maker có thể tạo lệnh nhưng chưa có quyền tự cho phép ngân hàng thực hiện; một hoặc nhiều checker phải phê duyệt theo ủy quyền. Phê duyệt nội bộ của ngân hàng (ví dụ cấp quản lý duyệt giải ngân vượt hạn mức) lại là một lớp kiểm soát khác. Hồ sơ phải chỉ rõ loại chấp thuận nào đang được nói đến.

## 2. Những yếu tố quyết định luồng xử lý

Không thể quyết định giao dịch cần phê duyệt chỉ dựa vào số tiền. Ngân hàng cần xét đồng thời sản phẩm, loại giao dịch, kênh, tư cách người yêu cầu, quyền được cấp, số tiền, đồng tiền, tài khoản, người thụ hưởng, trạng thái rủi ro và điều khoản hợp đồng.

| Yếu tố | Điều kiện có thể cho phép xử lý trực tiếp | Điều kiện có thể yêu cầu phê duyệt/kiểm tra tăng cường |
|---|---|---|
| Loại giao dịch | Thanh toán/chuyển khoản tiêu chuẩn trong phạm vi dịch vụ | Giải ngân, tất toán trước hạn, miễn phí, điều chỉnh dư nợ hoặc giao dịch ngoại lệ |
| Số tiền | Trong hạn mức tự động của khách hàng/kênh | Vượt ngưỡng giao dịch hoặc cần nhiều cấp theo ma trận |
| Tài khoản nguồn | Hoạt động, đủ số dư và không bị hạn chế | Phong tỏa, tranh chấp, tài khoản đặc biệt hoặc quyền trích nợ chưa rõ |
| Người dùng | Đã xác minh và có quyền phù hợp | Quyền mới cấp, quyền sắp hết hạn, thay đổi người đại diện hoặc giao dịch ngoài phạm vi |
| Người thụ hưởng | Đã lưu và xác minh theo chính sách | Người thụ hưởng mới, thay đổi thông tin nhận tiền hoặc cảnh báo rủi ro |
| Kênh | Kênh có cơ chế xác thực và kiểm soát phù hợp | Kênh thủ công, yêu cầu tại quầy hoặc kênh có mức rủi ro cao hơn |
| Đồng tiền | Giao dịch nội tệ trong hạn mức | Ngoại tệ, cần mua/bán ngoại tệ hoặc vượt hạn mức FX |
| Tần suất | Trong ngưỡng tần suất bình thường | Nhiều lệnh liên tiếp, dấu hiệu chia nhỏ giao dịch hoặc bất thường |
| Thời điểm | Trong giờ/ngày xử lý theo sản phẩm | Ngoài giờ, ngày nghỉ, cutoff hoặc ngày giá trị đặc biệt |
| Rủi ro | Không có cảnh báo cần xử lý | Fraud alert, sanctions/AML alert, thiết bị mới hoặc hành vi bất thường |
| Hồ sơ | Hồ sơ và điều kiện hợp đồng còn hiệu lực | Thiếu chứng từ, thay đổi điều khoản, hết hạn ủy quyền hoặc cần ngoại lệ |

### 2.1. Quy tắc theo sản phẩm và hợp đồng

Một sản phẩm có thể cho phép khách hàng tự động gửi tiền gửi có kỳ hạn trong giới hạn số tiền và kỳ hạn được công bố. Nhưng tất toán trước hạn, rút một phần hoặc thay đổi người nhận tiền có thể cần xác minh/kiểm soát riêng. Với khoản vay, giải ngân theo lịch đã phê duyệt có thể được xử lý tự động khi điều kiện trước giải ngân đạt; giải ngân vượt số tiền, thay đổi mục đích hoặc miễn điều kiện có thể cần phê duyệt bổ sung.

### 2.2. Quy tắc theo khách hàng và quyền ủy quyền

Khách hàng cá nhân thường giao dịch trong quyền của chính chủ tài khoản hoặc người được ủy quyền hợp lệ. Khách hàng doanh nghiệp có thể thiết lập maker-checker, nhóm approver, hạn mức theo người và hạn mức theo tài khoản. Một người có quyền tạo lệnh không mặc nhiên có quyền phê duyệt hoặc giải phóng lệnh.

### 2.3. Quy tắc theo số tiền và mức rủi ro

Ngưỡng số tiền có thể khác nhau theo kênh, sản phẩm, loại khách hàng, đồng tiền và thời điểm. Ngân hàng có thể áp dụng một cấp phê duyệt cho giao dịch trung bình, hai cấp cho giao dịch lớn và cấp cao hơn cho giao dịch ngoại lệ. Ngưỡng phải có phiên bản, ngày hiệu lực và người phê duyệt chính sách. Không dùng một ngưỡng chung cho mọi loại giao dịch nếu chính sách sản phẩm không quy định.

### 2.4. Quy tắc tổng hợp và chống chia nhỏ

Nếu chính sách xét tổng giao dịch trong ngày, hệ thống phải cộng lũy kế theo đúng phạm vi: khách hàng, CIF, tài khoản, người thụ hưởng, loại giao dịch hoặc nhóm liên quan. Không để một lệnh 300 triệu bị tách thành sáu lệnh 50 triệu để né ngưỡng phê duyệt nếu chính sách có quy tắc cộng gộp. Ngược lại, không gộp hai khoản thanh toán độc lập hợp lệ chỉ vì cùng số tiền hoặc cùng người thụ hưởng.

## 3. Phân loại phê duyệt theo cấp và nguyên tắc phân quyền

Ma trận phê duyệt phải thể hiện ai được tạo, ai được kiểm tra, ai được phê duyệt, ai được phát hành/giải phóng và ai được xử lý ngoại lệ. Mỗi vai trò có phạm vi và hạn mức riêng.

| Vai trò | Quyền nghiệp vụ điển hình | Điều cần kiểm soát |
|---|---|---|
| Maker/Initiator | Tạo và gửi lệnh | Đúng khách hàng/tài khoản, nội dung lệnh và phạm vi tạo |
| Checker | Kiểm tra dữ liệu và chứng từ | Không tự sửa nội dung sau khi đã kiểm tra mà không tạo version mới |
| Approver | Chấp thuận lệnh trong hạn mức/ủy quyền | Đúng vai trò, hạn mức, tài khoản và điều kiện self-approval |
| Second approver | Phê duyệt độc lập thứ hai | Khác người maker/approver trước nếu dual control yêu cầu |
| Releaser | Cho lệnh chuyển sang thực hiện sau khi đủ điều kiện | Không được bỏ qua phê duyệt hoặc kiểm tra cuối |
| Operations officer | Xử lý ngoại lệ vận hành | Có quyền theo quy trình, không tự thay đổi nghĩa vụ tài chính |
| Credit officer/committee | Phê duyệt tín dụng/giải ngân ngoại lệ | Đúng thẩm quyền, facility, điều kiện giải ngân và tài sản bảo đảm |
| Compliance officer | Quyết định/giải quyết cảnh báo thuộc phạm vi tuân thủ | Theo quy trình AML/sanctions và quyền pháp lý; không dùng thay phê duyệt thương mại |

### 3.1. Maker-checker

Maker tạo lệnh và checker/approver kiểm tra độc lập. Nếu chính sách cấm self-approval, maker không được tự phê duyệt lệnh của mình kể cả khi người đó có nhiều vai trò. Hệ thống cần kiểm tra danh tính thực, không chỉ username hiển thị; một người dùng nhiều thiết bị vẫn là cùng một người.

### 3.2. Hai cấp phê duyệt

Giao dịch có thể cần hai approver độc lập hoặc một người ở mỗi nhóm chức năng. Ví dụ một lệnh thanh toán lớn cần approver thuộc Tài chính và approver thuộc Ban điều hành. Điều kiện quorum phải mô tả rõ: hai người bất kỳ, một người mỗi nhóm, hay một người có hạn mức cao hơn cộng một người kiểm soát.

### 3.3. Phê duyệt tuần tự và song song

Phê duyệt tuần tự yêu cầu cấp trước hoàn tất trước khi chuyển cấp sau. Phê duyệt song song cho phép nhiều người xem xét đồng thời nhưng chỉ đủ quorum khi các phê duyệt hợp lệ được ghi nhận. Cần xác định trường hợp một approver từ chối, hết quyền hoặc quá hạn; không tự coi im lặng là đồng ý.

### 3.4. Phê duyệt theo hạn mức người duyệt

Hạn mức có thể gắn với từng người, nhóm, chi nhánh, sản phẩm và loại tiền. Một người có quyền duyệt tối đa 100 triệu không được duyệt lệnh 150 triệu chỉ vì lệnh đó đã được một checker khác kiểm tra. Nếu nhiều người cùng ký, tổng thẩm quyền phải đáp ứng ma trận; không cộng hạn mức cá nhân theo cách chính sách không cho phép.

### 3.5. Ngoại lệ và quyền override

Override là quyền đặc biệt để xử lý ngoại lệ, ví dụ giải phóng lệnh bị giữ do lỗi dữ liệu đã được xác minh. Phải có phạm vi, lý do, người phê duyệt, thời hạn và audit trail. Không dùng override để bỏ qua cảnh báo sanctions, phong tỏa pháp lý, kiểm tra bắt buộc hoặc điều kiện hợp đồng mà người dùng không có quyền miễn trừ.

## 4. Quy trình giao dịch thực hiện trực tiếp

Một giao dịch trực tiếp thường đi qua các bước: tiếp nhận yêu cầu, xác thực người dùng, kiểm tra quyền và trạng thái tài khoản, kiểm tra số dư/hạn mức, kiểm tra rủi ro, thực hiện và ghi nhận kết quả. Tùy sản phẩm, các bước có thể diễn ra tự động trong thời gian ngắn.

```mermaid
flowchart TD
    A[Khách hàng/người dùng gửi lệnh] --> B[Xác thực và kiểm tra quyền]
    B --> C{Tài khoản và lệnh hợp lệ?}
    C -- Không --> X[Từ chối có mã lý do]
    C -- Có --> D[Kiểm tra số dư, hạn mức, phí]
    D --> E{Đủ điều kiện?}
    E -- Không --> X
    E -- Có --> F[Kiểm tra rủi ro/tuân thủ]
    F --> G{Có cảnh báo cần xử lý?}
    G -- Có --> H[Hold/Review hoặc phê duyệt theo chính sách]
    G -- Không --> I[Thực hiện giao dịch]
    I --> J[Ghi sổ và cập nhật số dư]
    J --> K[Trả kết quả và biên nhận]
```

### 4.1. Xác thực người dùng và quyền giao dịch

Kiểm tra người dùng đã đăng nhập/xác thực đúng phương thức và có quyền thực hiện loại giao dịch đó. Với tài khoản đồng sở hữu hoặc tài khoản doanh nghiệp, phải kiểm tra quyền ký và phạm vi ủy quyền. Xác thực thành công không có nghĩa là mọi lệnh đều được phép; quyền giao dịch còn phụ thuộc loại sản phẩm và hạn mức.

### 4.2. Kiểm tra tài khoản và điều kiện giao dịch

Kiểm tra tài khoản nguồn đang hoạt động, đồng tiền, trạng thái phong tỏa, số dư bị giữ, quyền trích nợ, ngày hiệu lực và hạn chế giao dịch. Với tài khoản nhận, kiểm tra thông tin người thụ hưởng và điều kiện định tuyến. Nếu dữ liệu không hợp lệ, từ chối trước khi ghi Nợ.

### 4.3. Kiểm tra số dư và hạn mức

Tính số tiền cần ghi Nợ gồm tiền chuyển và phí nếu phí thu cùng tài khoản. Kiểm tra số dư khả dụng sau khi tính các khoản giữ và giao dịch đã chấp nhận trước đó. Kiểm tra hạn mức từng giao dịch, hạn mức ngày, hạn mức kênh và hạn mức sản phẩm. Không chỉ kiểm tra số dư sổ cái.

### 4.4. Kiểm tra rủi ro và tuân thủ

Kiểm tra cảnh báo gian lận, người thụ hưởng, quốc gia, loại hàng hóa/dịch vụ nếu có, giới hạn giao dịch và quy tắc AML/sanctions. Nếu có cảnh báo cần rà soát, giao dịch được đưa vào hold/review theo chính sách. Không cho phép luồng trực tiếp bỏ qua cảnh báo bắt buộc chỉ vì số tiền nằm dưới ngưỡng phê duyệt.

### 4.5. Thực hiện và trả kết quả

Khi mọi điều kiện đạt, hệ thống gửi lệnh thực hiện, ghi sổ theo cơ chế của sản phẩm và trả mã giao dịch. Cần phân biệt phản hồi tiếp nhận lệnh với xác nhận settlement cuối. Nếu giao dịch nội bộ được ghi sổ đồng bộ, có thể trả thành công sau khi bút toán được ghi nhận. Nếu liên ngân hàng, có thể cần trạng thái đang xử lý/đối soát.

## 5. Quy trình giao dịch cần phê duyệt

Giao dịch cần phê duyệt có thêm bước kiểm tra và quyết định theo ma trận. Lệnh phải giữ nguyên nội dung đã được gửi; mỗi approver phải biết mình đang duyệt phiên bản nào, số tiền nào và người thụ hưởng nào.

```mermaid
flowchart TD
    A[Maker tạo lệnh] --> B[Kiểm tra sơ bộ]
    B --> C[Submit: Pending approval]
    C --> D[Giữ chỗ nếu chính sách yêu cầu]
    D --> E[Approver 1 kiểm tra]
    E --> F{Chấp thuận?}
    F -- Từ chối --> R[Rejected / giải phóng giữ chỗ]
    F -- Chấp thuận --> G{Đã đủ quorum?}
    G -- Chưa --> H[Chờ approver tiếp theo]
    H --> E
    G -- Đủ --> I[Approved / Ready]
    I --> J[Kiểm tra lại quyền, số dư, hạn mức và rủi ro]
    J --> K{Đủ điều kiện thực hiện?}
    K -- Không --> L[Hold / Reject / Expire theo chính sách]
    K -- Có --> M[Executing]
    M --> N{Kết quả rõ?}
    N -- Chưa --> O[UNKNOWN / đối soát]
    N -- Có --> P[Settled hoặc Failed]
```

### 5.1. Tạo lệnh và snapshot dữ liệu

Khi maker gửi lệnh, hệ thống lưu instruction ID, phiên bản, tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền, phí, ngày giá trị, mục đích và chứng từ liên quan. Nếu có khoản giữ chỗ, phải lưu amount và reservation ID. Các trường trọng yếu không được thay đổi âm thầm sau khi approver đã xem.

### 5.2. Kiểm tra thẩm quyền approver

Tại thời điểm phê duyệt, kiểm tra vai trò, hạn mức, phạm vi tài khoản, loại giao dịch, trạng thái ủy quyền và điều kiện độc lập maker-checker. Lưu danh tính approver, thời điểm, phương thức xác thực, version lệnh và kết quả quyết định.

### 5.3. Chấp thuận một phần

Nếu cần hai phê duyệt và mới có một, lệnh ở `Partially approved`. Không chuyển sang executing cho đến khi đủ quorum. Nếu một approver từ chối, hệ thống xử lý theo quy tắc: kết thúc lệnh hoặc trả về maker sửa thành version mới; không xóa approval history.

### 5.4. Kiểm tra lại trước thực hiện

Trong thời gian chờ, số dư, hạn mức, tỷ giá, trạng thái tài khoản, người thụ hưởng hoặc chính sách có thể thay đổi. Trước khi thực hiện, hệ thống kiểm tra lại những điều kiện được quy định phải còn đúng. Nếu thiếu số dư và không có reservation, lệnh có thể được duyệt nhưng không thực hiện được. Nếu reservation còn hiệu lực, xác minh khoản giữ đúng với version đã duyệt.

### 5.5. Phê duyệt không phải settlement

`Approved` có nghĩa đủ người có thẩm quyền đã chấp thuận. `Executing` có nghĩa hệ thống đang thực hiện. `Settled` có nghĩa giao dịch đã hoàn tất theo xác nhận phù hợp. Nếu hệ thống thanh toán trả timeout, chuyển `UNKNOWN` và tra cứu giao dịch gốc; không kết luận thất bại và không gửi lệnh mới ngay.

## 6. Quy tắc chọn luồng theo loại giao dịch ngân hàng

Ví dụ dưới đây minh họa cách thiết kế chính sách. Ngưỡng và cấp phê duyệt thực tế phải lấy từ biểu quyền, hợp đồng và quy định của ngân hàng.

| Loại giao dịch | Có thể thực hiện trực tiếp khi | Có thể cần phê duyệt khi |
|---|---|---|
| Chuyển khoản nội bộ | Người dùng có quyền, tài khoản hoạt động, đủ số dư/hạn mức và không có cảnh báo | Vượt ngưỡng, tài khoản doanh nghiệp yêu cầu maker-checker, người thụ hưởng mới hoặc ngoại lệ |
| Chuyển khoản liên ngân hàng | Trong hạn mức kênh, thông tin nhận hợp lệ, kiểm tra rủi ro đạt | Giá trị lớn, lệnh doanh nghiệp nhiều cấp, giao dịch bất thường hoặc yêu cầu xác minh |
| Rút tiền mặt tại quầy/ATM | Đúng chủ thể, phương thức xác thực và hạn mức tiền mặt | Vượt ngưỡng quầy, tài khoản đặc biệt hoặc yêu cầu ngoại lệ |
| Nộp tiền mặt | Tiền được kiểm đếm, xác định khách hàng/tài khoản và qua kiểm soát tiền mặt | Số tiền lớn, tiền nghi giả, nguồn tiền cần rà soát hoặc giao dịch đặc biệt |
| Mở tiền gửi có kỳ hạn | Sản phẩm cho phép tự mở, số tiền/kỳ hạn trong giới hạn và tài khoản đủ tiền | Vượt ngưỡng, lãi suất đặc biệt, ngoại lệ điều khoản hoặc giao dịch theo thỏa thuận riêng |
| Tất toán tiền gửi trước hạn | Khách hàng có quyền tất toán và điều khoản sản phẩm cho phép | Tất toán một phần, lãi suất ngoại lệ, tài khoản đồng sở hữu hoặc cần xác minh thêm |
| Giải ngân khoản vay | Điều kiện trước giải ngân đã đạt và nằm trong lịch/hạn mức đã phê duyệt | Thay đổi số tiền, mục đích, tài khoản nhận, tài sản bảo đảm hoặc điều kiện tín dụng |
| Thu nợ tự động | Có ủy quyền trích nợ và waterfall đã cấu hình | Thu nợ chéo, trích tài khoản khác, miễn phí/lãi hoặc xử lý ngoại lệ |
| Điều chỉnh lãi/phí | Điều chỉnh theo biểu phí/công thức tự động đã phê duyệt | Miễn/giảm, hoàn phí, lãi suất ưu đãi ngoài chính sách |
| Ngoại hối | Trong hạn mức, tỷ giá và điều kiện sản phẩm | Vượt hạn mức FX, tỷ giá đặc biệt, giao dịch kỳ hạn hoặc ngoại lệ |
| Phát hành L/C/bảo lãnh | Hạn mức và điều kiện tín dụng đã được phê duyệt; chỉ phát hành theo quy trình cho phép | Phê duyệt tín dụng, tăng exposure, thay đổi điều kiện hoặc waiver |
| Giao dịch kế toán nội bộ | Bút toán theo quy tắc tự động đã được phê duyệt | Bút toán điều chỉnh thủ công, write-off hoặc sửa sai số dư |

### 6.1. Chuyển khoản nội bộ

Một khách hàng chuyển 20.000.000 đồng giữa hai tài khoản cùng ngân hàng. Nếu người dùng có quyền, tài khoản nguồn đủ tiền và giao dịch nằm trong hạn mức tự động, hệ thống có thể ghi Nợ tài khoản nguồn và ghi Có tài khoản đích trực tiếp. Với doanh nghiệp, cùng loại chuyển khoản có thể cần maker-checker theo ma trận dù số tiền không lớn.

### 6.2. Chuyển khoản liên ngân hàng

Ngân hàng kiểm tra thông tin người thụ hưởng, số tiền, phí, hạn mức và định tuyến. Nếu lệnh được thực hiện trực tiếp, ngân hàng vẫn cần ghi nhận nghĩa vụ clearing và theo dõi settlement. Phản hồi đã gửi sang hệ thống thanh toán không đồng nghĩa người thụ hưởng đã nhận tiền cuối cùng.

### 6.3. Tiền gửi có kỳ hạn

Khách hàng có thể mở khoản tiền gửi theo mức lãi suất và kỳ hạn niêm yết. Nếu yêu cầu áp dụng lãi suất ưu đãi ngoài biểu hoặc tất toán trước hạn một phần theo ngoại lệ, có thể cần phê duyệt theo thẩm quyền. Khi mở tiền gửi, số dư tài khoản thanh toán giảm và nghĩa vụ tiền gửi có kỳ hạn tăng; không nhầm thao tác mở hợp đồng với việc chỉ tạo bản nháp.

### 6.4. Giải ngân khoản vay

Giải ngân theo lịch đã được phê duyệt có thể được xử lý trực tiếp sau khi xác nhận điều kiện trước giải ngân: hợp đồng hiệu lực, tài sản bảo đảm, chứng từ, tài khoản nhận, hạn mức còn lại và điều kiện tuân thủ. Nếu thay đổi người thụ hưởng, số tiền hoặc mục đích, phải xem xét phê duyệt lại. Giải ngân tạo dư nợ cho vay và tăng tiền gửi/tiền thanh toán cho bên nhận theo bút toán.

### 6.5. Thu nợ tự động

Nếu khách hàng đã ủy quyền trích nợ, hệ thống có thể tự động thu theo ngày đến hạn và waterfall đã được phê duyệt. Nếu số dư không đủ, phân bổ số tiền nhận theo chính sách và giữ số thiếu từng thành phần. Không cần nhân viên duyệt mỗi lần thu nợ tiêu chuẩn; nhưng miễn/giảm lãi, thay đổi waterfall hoặc trích từ tài khoản khác cần quyền riêng.

## 7. Hạn mức và ma trận phê duyệt

Hạn mức không chỉ là một con số. Cần xác định hạn mức theo từng giao dịch, tổng trong ngày, tài khoản, khách hàng, người dùng, kênh, sản phẩm, đồng tiền và nhóm đối tác.

### 7.1. Các loại hạn mức

| Loại hạn mức | Nội dung | Ví dụ kiểm tra |
|---|---|---|
| Per-transaction limit | Giá trị tối đa của một lệnh | Một lệnh chuyển không vượt 100 triệu |
| Daily limit | Tổng giá trị trong ngày | Tổng chuyển đi trong ngày không vượt 500 triệu |
| Channel limit | Hạn mức riêng cho mobile/web/quầy/ATM | Mobile thấp hơn hạn mức tại quầy |
| User limit | Hạn mức theo người dùng | Maker chỉ được tạo lệnh đến 200 triệu |
| Approver authority | Số tiền tối đa approver được duyệt | Approver A duyệt đến 100 triệu |
| Account/facility limit | Hạn mức tài khoản/thấu chi/tín dụng | Tài khoản được chi trong hạn mức đã cấp |
| Currency/FX limit | Hạn mức theo đồng tiền hoặc giao dịch ngoại hối | Giới hạn mua USD/ngày |
| Beneficiary/country limit | Hạn mức theo người thụ hưởng/quốc gia | Giới hạn giao dịch đến một nhóm thị trường |
| Aggregate/group limit | Hạn mức cộng gộp theo khách hàng/nhóm liên quan | Tổng nhiều tài khoản không vượt exposure được duyệt |

### 7.2. Ma trận ngưỡng minh họa

Giả sử một doanh nghiệp có chính sách minh họa sau:

| Giá trị lệnh | Yêu cầu phê duyệt |
|---|---|
| Đến 50 triệu VND | Một approver sau maker |
| Trên 50 đến 500 triệu VND | Hai approver độc lập |
| Trên 500 triệu VND | Hai approver, trong đó có một người thuộc cấp quản lý cao |
| Người thụ hưởng mới hoặc thay đổi tài khoản nhận | Thêm bước xác minh/kiểm tra độc lập theo chính sách |
| Có cảnh báo tuân thủ bắt buộc | Hold/review theo quy trình; không được bỏ qua bằng chữ ký thương mại |

Đây chỉ là ví dụ để minh họa cách áp dụng. Ma trận thực tế phải xác định cả ngưỡng theo loại tiền, tổng lũy kế, tài khoản, nhóm quyền và ngày hiệu lực.

### 7.3. Hạn mức người tạo và người duyệt khác nhau

Maker có thể được phép tạo lệnh đến 1 tỷ đồng nhưng chỉ được tự duyệt (nếu được phép) đến 20 triệu đồng. Approver A có hạn mức 100 triệu; approver B có hạn mức 500 triệu. Lệnh 300 triệu có thể cần B hoặc tổ hợp phê duyệt theo ma trận. Không dùng hạn mức maker để suy ra quyền approver.

### 7.4. Hạn mức ngày phải tính giao dịch đã dùng và đang giữ

Nếu chính sách tính cả lệnh pending đã giữ chỗ vào hạn mức ngày, tổng lũy kế phải trừ phần giữ hợp lệ. Khi lệnh bị hủy/hết hạn, phần hạn mức được giải phóng. Khi lệnh settlement, chuyển từ reserved sang consumed; không vừa tính reservation vừa tính settled thành hai lần sử dụng.

### 7.5. Ngăn chia nhỏ giao dịch

Nếu một nghĩa vụ 300 triệu được chia thành sáu lệnh 50 triệu cho cùng nhà cung cấp, hệ thống có thể cần phát hiện theo khách hàng, người thụ hưởng, thời gian, hóa đơn hoặc mục đích để áp dụng kiểm soát cộng gộp. Không tự động coi mọi lệnh nhỏ liên tiếp là gian lận; cần quy tắc phát hiện, ngưỡng cảnh báo và bước rà soát phù hợp.

## 8. Số dư khả dụng, giữ chỗ và kiểm tra tại thời điểm thực hiện

Một lệnh cần phê duyệt có thể chờ trong vài phút hoặc vài ngày. Trong thời gian đó, số dư tài khoản và hạn mức có thể thay đổi. Ngân hàng cần quyết định khi nào giữ chỗ, giữ bao nhiêu, giữ đến khi nào và khi nào giải phóng.

### 8.1. Phân biệt số dư sổ cái và số dư khả dụng

Một công thức minh họa:

\[
Available\ Balance = Ledger\ Balance - Active\ Holds - Restricted\ Amount + Available\ Overdraft
\]

Các thành phần chính xác phụ thuộc sản phẩm và chính sách. Khoản giữ có thể gồm lệnh chờ, giao dịch thẻ đã cấp phép, tiền bị phong tỏa hoặc khoản đảm bảo khác. Hạn mức thấu chi chỉ được cộng nếu còn hiệu lực và khách hàng có quyền sử dụng.

### 8.2. Giữ chỗ khi gửi lệnh

Nếu ngân hàng giữ chỗ ngay khi maker gửi lệnh, số dư khả dụng giảm trước khi tiền thực sự bị ghi Nợ. Lệnh bị từ chối/hủy/hết hạn phải giải phóng đúng khoản giữ. Khi thực hiện, chuyển reservation thành debit; không ghi giảm khả dụng hai lần.

### 8.3. Không giữ chỗ khi pending

Nếu không giữ chỗ, tài khoản có thể tiếp tục dùng tiền cho giao dịch khác. Khi lệnh đủ phê duyệt, phải kiểm tra lại số dư và hạn mức. Nếu thiếu tiền, lệnh có thể bị từ chối hoặc giữ chờ bổ sung theo hợp đồng. Không lấy số dư tại thời điểm maker tạo lệnh làm căn cứ thực hiện sau đó.

### 8.4. Ví dụ hai lệnh cùng tài khoản

Tài khoản có số dư sổ cái 120.000.000 đồng, không có thấu chi, không có khoản giữ trước đó. Doanh nghiệp gửi hai lệnh độc lập: `TRF-A` 70.000.000 đồng và `TRF-B` 60.000.000 đồng.

| Chính sách | Kết quả cần bảo đảm |
|---|---|
| Giữ chỗ khi submit | Lệnh đầu có thể giữ 70 triệu; lệnh sau không thể giữ đủ 60 triệu vì chỉ còn 50 triệu khả dụng. Hệ thống áp dụng thứ tự/ưu tiên hoặc từ chối theo chính sách |
| Không giữ chỗ khi submit | Cả hai có thể pending; tại bước thực hiện phải kiểm tra lũy kế. Không được thanh toán cả 130 triệu từ nguồn chỉ có 120 triệu |
| Một lệnh bị hủy trước thực hiện | Giải phóng đúng khoản giữ của lệnh đó; lệnh còn lại được đánh giá lại theo trạng thái mới |

Hai lệnh là hai ý định độc lập. Không gộp chúng thành một lệnh 130 triệu và cũng không cho cả hai cùng dùng số dư cũ 120 triệu.

### 8.5. Phí và số tiền cần giữ

Nếu lệnh chuyển 70.000.000 đồng và phí 10.000 đồng được thu từ tài khoản nguồn, khoản giữ có thể là 70.010.000 đồng. Nếu phí được thu riêng sau khi thanh toán, chính sách phải mô tả thời điểm kiểm tra và ghi Nợ phí. Không để số tiền thực ghi Nợ vượt số đã kiểm tra mà không có kiểm tra bổ sung.

## 9. Thay đổi nội dung lệnh và hiệu lực phê duyệt

Approver chỉ phê duyệt nội dung cụ thể mà họ đã xem. Nếu trường trọng yếu thay đổi, phê duyệt cũ không tự động áp dụng cho lệnh mới.

| Trường thay đổi | Tác động | Yêu cầu nghiệp vụ |
|---|---|---|
| Tài khoản nguồn | Thay đổi số dư, quyền trích nợ và hạn mức | Kiểm tra lại quyền, số dư và phê duyệt |
| Người thụ hưởng/tài khoản nhận | Thay đổi nơi nhận tiền, rủi ro gian lận | Hủy hiệu lực phê duyệt cũ và phê duyệt lại |
| Số tiền | Có thể đổi cấp phê duyệt và hạn mức | Tính lại ngưỡng, quorum và số tiền giữ |
| Đồng tiền | Thay đổi rủi ro FX và số tiền quy đổi | Kiểm tra tỷ giá, hạn mức FX và phê duyệt |
| Ngày giá trị | Ảnh hưởng cutoff, số dư và hạn mức ngày | Kiểm tra hiệu lực lệnh và phê duyệt theo version |
| Phí/người chịu phí | Thay đổi tổng số tiền ghi Nợ | Cập nhật số tiền cần giữ và phê duyệt nếu vượt ngưỡng |
| Mục đích/tham chiếu | Có thể ảnh hưởng AML, chứng từ và nghĩa vụ | Rà soát lại nếu thay đổi làm đổi bản chất giao dịch |

Mỗi version cần lưu nội dung, thời điểm, người sửa, lý do và các approval record liên quan. Khi thay đổi trọng yếu, version cũ được đánh dấu superseded/cancelled theo chính sách; version mới phải có đủ phê duyệt trước khi thực hiện.

## 10. Trạng thái giao dịch và quyết định phê duyệt

Trạng thái giao dịch phải phản ánh đúng vị trí của lệnh trong vòng đời. Không gộp `Approved`, `Executing` và `Settled` thành một trạng thái “thành công”.

| Trạng thái | Ý nghĩa | Hệ quả nghiệp vụ |
|---|---|---|
| Draft | Chưa gửi | Chưa vào hàng đợi phê duyệt; chưa ghi Nợ |
| Submitted | Đã gửi để xử lý | Bắt đầu kiểm tra tự động hoặc chờ phê duyệt |
| Validating | Đang kiểm tra điều kiện | Chưa được coi là đã thực hiện |
| Pending approval | Chờ approver | Chưa đủ quyền để thực hiện |
| Partially approved | Có một phần chữ ký | Chờ đủ quorum; không được executing nếu chưa đủ |
| Approved/Ready | Đủ phê duyệt | Chờ kiểm tra cuối/thực hiện |
| On hold/Suspended | Tạm giữ do rủi ro/ngoại lệ | Cần quyết định gỡ hold hoặc xử lý cuối |
| Rejected | Bị từ chối | Không tiếp tục thực hiện; lưu lý do và người quyết định |
| Cancelled | Đã hủy hợp lệ | Giải phóng khoản giữ nếu có và chưa phát sinh settlement |
| Expired | Hết hiệu lực theo deadline | Đóng lệnh và giải phóng khoản giữ theo quy tắc |
| Executing | Đang gửi/ghi nhận giao dịch | Cần theo dõi payment reference và phản hồi |
| Unknown | Chưa rõ kết quả cuối | Tra cứu lệnh gốc; không retry bằng ID mới |
| Settled | Hoàn tất thanh toán theo xác nhận | Cập nhật số dư và bút toán cuối |
| Returned/Reversed | Bị trả lại/đảo sau khi đã xử lý | Ghi nhận giao dịch hoàn/đảo có tham chiếu, không xóa lịch sử |

### 10.1. Từ chối

Người phê duyệt từ chối phải chọn lý do phù hợp hoặc nhập lý do theo chính sách. Lệnh bị từ chối không được gửi sang thanh toán. Nếu đã giữ chỗ, giải phóng khoản giữ sau khi xác nhận chưa có lệnh đang executing. Nếu có nhiều approver, cần quy định một lần từ chối có kết thúc toàn bộ lệnh hay chuyển về maker sửa.

### 10.2. Hủy

Quyền hủy phụ thuộc trạng thái và ủy quyền. Maker có thể được phép hủy trước khi có approver xử lý; sau khi có phê duyệt, có thể cần approver hoặc quyền quản trị. Khi lệnh đã chuyển sang clearing, thao tác hủy trên giao diện không đảm bảo hủy thành công; phải tra cứu kết quả thanh toán.

### 10.3. Hết hạn

Lệnh chờ phê duyệt có thể có deadline. Hết deadline, chuyển `Expired` và giải phóng reservation nếu chưa phát sinh nghĩa vụ không thể hủy. Lệnh đã approved nhưng chờ ngày thực hiện có thể có execution expiry riêng. Không dùng cùng một deadline cho mọi giai đoạn nếu sản phẩm có quy tắc khác.

### 10.4. Tạm giữ

`On hold` khác `Rejected` hoặc `Cancelled`. Lệnh có thể bị tạm giữ do cảnh báo rủi ro, xác minh bổ sung hoặc yêu cầu pháp lý. Phải lưu lý do, người/đơn vị quyết định, phạm vi, thời điểm bắt đầu và điều kiện gỡ hold. Không tự động giải phóng tiền hoặc tiếp tục thanh toán khi hold chưa được giải quyết.

## 11. Tác động đến số dư và bút toán

Phê duyệt tự nó thường không làm thay đổi số dư sổ cái. Tác động tài chính xảy ra khi tạo reservation, ghi Nợ/Có, thanh toán, hoàn tiền hoặc đảo bút toán theo sản phẩm.

### 11.1. Chuyển khoản nội bộ thực hiện trực tiếp

Khách hàng chuyển 35.000.000 đồng từ tài khoản A sang tài khoản B cùng ngân hàng. Bỏ qua phí để minh họa:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng A | 35.000.000 |  |
| Tiền gửi khách hàng B |  | 35.000.000 |
| **Tổng** | **35.000.000** | **35.000.000** |

Tài khoản A giảm 35 triệu, tài khoản B tăng 35 triệu. Nếu là một lệnh direct, bút toán được ghi sau khi xác thực, kiểm tra quyền và số dư đạt. Nếu cần phê duyệt, không ghi bút toán này khi lệnh chỉ ở pending; chỉ ghi khi lệnh được thực hiện.

### 11.2. Chuyển khoản liên ngân hàng

Khi ngân hàng ghi Nợ khách hàng và ghi nhận nghĩa vụ thanh toán qua clearing:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 50.000.000 |  |
| Phải trả clearing/chuyển tiền đi |  | 50.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

Khi quyết toán liên ngân hàng, bút toán clearing/Nostro được ghi theo sơ đồ kế toán. Nếu lệnh bị trả lại sau đó, ngân hàng ghi nhận giao dịch hoàn/đảo có tham chiếu; không xóa bút toán ban đầu.

### 11.3. Giữ chỗ trước phê duyệt

Reservation có thể được quản lý ở subledger/số dư khả dụng mà không ghi bút toán sổ cái. Với tài khoản có ledger 120 triệu và giữ chỗ 70 triệu, ledger vẫn 120 triệu nhưng available giảm còn 50 triệu (bỏ qua khoản giữ khác). Nếu lệnh bị từ chối, available tăng lại 70 triệu. Nếu lệnh thực hiện, reservation được chuyển thành debit đúng một lần.

### 11.4. Rút tiền mặt

Khi rút 10.000.000 đồng tại quầy/ATM:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 10.000.000 |  |
| Tiền mặt/quỹ/tiền ATM |  | 10.000.000 |
| **Tổng** | **10.000.000** | **10.000.000** |

Nếu giao dịch nằm trong hạn mức tự động và xác thực hợp lệ, có thể thực hiện trực tiếp. Nếu vượt hạn mức rút tiền hoặc cần kiểm tra đặc biệt, yêu cầu phê duyệt theo chính sách. Không ghi Nợ trước khi giao tiền/ATM xác nhận thực hiện thành công, trừ cơ chế giữ chỗ đã được quy định.

### 11.5. Giải ngân khoản vay

Ngân hàng giải ngân 200.000.000 đồng vào tài khoản khách hàng sau khi đủ điều kiện:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Cho vay khách hàng - dư nợ gốc | 200.000.000 |  |
| Tiền gửi thanh toán khách hàng |  | 200.000.000 |
| **Tổng** | **200.000.000** | **200.000.000** |

Giải ngân theo lịch đã được duyệt có thể tự động sau khi kiểm tra điều kiện; giải ngân ngoại lệ cần phê duyệt tín dụng. Dư nợ tăng 200 triệu chỉ khi giải ngân được ghi nhận; phê duyệt giải ngân chưa làm tăng dư nợ.

### 11.6. Mở tiền gửi có kỳ hạn

Khách hàng chuyển 100.000.000 đồng từ tài khoản thanh toán sang tiền gửi có kỳ hạn:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 100.000.000 |  |
| Tiền gửi có kỳ hạn khách hàng |  | 100.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Nếu khách hàng tự mở sản phẩm tiêu chuẩn trong hạn mức, hệ thống có thể xử lý trực tiếp. Nếu áp dụng lãi suất đặc biệt hoặc điều khoản ngoại lệ, cần phê duyệt trước khi ghi nhận hợp đồng và chuyển tiền.

### 11.7. Phí giao dịch

Phí có thể được ghi nhận cùng lúc với giao dịch hoặc riêng theo biểu phí. Cần phân biệt số tiền chuyển cho beneficiary với tổng số tiền ghi Nợ khách hàng. Phê duyệt phải xét tổng tiền ghi Nợ nếu chính sách hạn mức dựa trên tổng đó.

## 12. Quyền phê duyệt và ngoại lệ theo từng nghiệp vụ

| Nghiệp vụ | Trường hợp tự động | Trường hợp cần phê duyệt/ngoại lệ |
|---|---|---|
| Chuyển khoản | Trong hạn mức, tài khoản/beneficiary hợp lệ, không cảnh báo | Vượt ngưỡng, người thụ hưởng mới, lệnh doanh nghiệp nhiều cấp |
| Rút tiền | Trong hạn mức và xác thực đúng | Vượt hạn mức, giao dịch tại quầy đặc biệt hoặc tài khoản hạn chế |
| Nộp tiền | Kiểm đếm và xác minh đạt | Tiền nghi giả, số tiền lớn cần rà soát nguồn hoặc giao dịch bất thường |
| Mở tiền gửi | Lãi suất/kỳ hạn tiêu chuẩn | Lãi suất thương lượng, điều khoản đặc biệt hoặc ngoại lệ sản phẩm |
| Tất toán tiền gửi | Theo điều khoản, chủ thể đủ quyền | Tất toán trước hạn ngoại lệ, rút một phần hoặc thay đổi quyền sở hữu |
| Thu nợ | Ủy quyền trích nợ và waterfall hợp lệ | Thu chéo tài khoản, miễn/giảm lãi/phí, thay đổi thứ tự phân bổ |
| Giải ngân | Điều kiện trước giải ngân đạt | Thay đổi mục đích/số tiền/tài khoản nhận, miễn điều kiện hoặc vượt facility |
| Điều chỉnh khoản vay | Tính lãi/phí tự động theo hợp đồng | Cơ cấu, xóa nợ, giảm lãi, điều chỉnh dư nợ thủ công |
| Ngoại hối | Trong hạn mức và tỷ giá được công bố | Tỷ giá đặc biệt, giao dịch kỳ hạn, vượt hạn mức FX |
| L/C/bảo lãnh | Xử lý trong hạn mức đã phê duyệt và đủ hồ sơ | Phát hành mới/tăng exposure, xác nhận, sửa đổi hoặc waiver ngoại lệ |
| Bút toán điều chỉnh | Bút toán tự động theo sự kiện chuẩn | Điều chỉnh thủ công, hoàn phí, sửa sai số dư, write-off |

### 12.1. Tự động phê duyệt theo chính sách không phải tự ý bỏ phê duyệt

Ngân hàng có thể cấu hình một rule engine tự động xác nhận giao dịch nằm trong hạn mức. Kết quả tự động phải lưu rule ID, phiên bản, dữ liệu đầu vào và quyết định. Nếu giao dịch vượt điều kiện, chuyển sang queue phù hợp; không cho người vận hành thay đổi kết quả mà không có quyền override.

### 12.2. Cảnh báo rủi ro không phải ngưỡng phê duyệt thương mại

Một giao dịch có thể nằm dưới ngưỡng số tiền nhưng vẫn phải hold vì cảnh báo gian lận/sanctions. Approver thương mại không được quyền xóa cảnh báo thuộc tuân thủ nếu không có thẩm quyền. Ngược lại, việc không có cảnh báo rủi ro không loại bỏ yêu cầu maker-checker của doanh nghiệp.

### 12.3. Điều kiện giải ngân

Quyết định tín dụng có thể đã được duyệt nhưng mỗi lần giải ngân vẫn phải kiểm tra điều kiện: hợp đồng, tài sản bảo đảm, chứng từ mục đích, bảo hiểm, hạn mức còn lại, tỷ lệ giải ngân và tài khoản nhận. Nếu điều kiện chưa đạt, lệnh giữ ở trạng thái chờ/hold hoặc bị từ chối; không giải ngân chỉ dựa vào quyết định cấp hạn mức tổng.

## 13. Thay đổi quyền, người phê duyệt và nội dung giao dịch

Quyền phê duyệt có thể thay đổi trong khi lệnh đang chờ. Ngân hàng phải lưu quyền tại thời điểm người dùng thực hiện hành động và áp dụng quy tắc chuyển tiếp đã công bố.

### 13.1. Người phê duyệt bị khóa hoặc nghỉ việc

Nếu approver bị khóa trước khi ký, không cho phép phê duyệt bằng quyền đã bị thu hồi; chuyển lệnh cho người thay thế hợp lệ hoặc để hết hạn. Nếu approver đã ký trước khi quyền bị thu hồi, đánh giá hiệu lực theo chính sách và lý do thu hồi. Trường hợp nghi ngờ compromise có thể cần tạm dừng và rà soát lệnh liên quan.

### 13.2. Thay người phê duyệt

Người thay thế phải có ủy quyền, vai trò, hạn mức và phạm vi tài khoản hợp lệ. Lịch sử phải ghi người phê duyệt thực tế, không thay tên người cũ. Không tự giảm quorum vì thiếu người.

### 13.3. Thay đổi ma trận phê duyệt

Ma trận mới có ngày hiệu lực. Với lệnh đã tạo nhưng chưa đủ phê duyệt, chính sách phải nêu dùng ma trận tại thời điểm tạo hay tại thời điểm phê duyệt/thực hiện. Không áp dụng lẫn lộn khiến một lệnh dùng một phần quyền cũ và một phần quyền mới mà không có quy tắc.

### 13.4. Nội dung lệnh bị sửa

Thay đổi số tiền, tài khoản nguồn, người thụ hưởng, đồng tiền hoặc ngày giá trị có thể làm thay đổi rủi ro và hạn mức. Phải tạo version mới, tính lại số tiền giữ chỗ và yêu cầu phê duyệt lại nếu chính sách quy định. Approval cũ tham chiếu version cũ không được tự động áp dụng cho version mới.

## 14. Retry, idempotency và hai giao dịch độc lập

Ngân hàng phải phân biệt lệnh bị gửi lại do timeout với hai lệnh độc lập cùng trừ tiền trên một tài khoản. Đây là yêu cầu quan trọng trong cả luồng trực tiếp và luồng cần phê duyệt.

| Tình huống | Dấu hiệu | Cách xử lý | Tác động tài chính |
|---|---|---|---|
| Retry cùng lệnh | Cùng instruction ID/idempotency key và payload | Tra cứu trạng thái lệnh gốc, trả kết quả hiện có | Một lần giữ chỗ/ghi Nợ/ghi sổ |
| Hai lệnh độc lập | Hai ID và hai chỉ thị riêng | Kiểm tra và xử lý từng lệnh | Có thể ghi Nợ hai lần nếu cả hai hợp lệ và đủ số dư/hạn mức |
| Cùng ID nhưng payload khác | ID cũ nhưng số tiền/beneficiary thay đổi | Từ chối xung đột, yêu cầu version/lệnh mới | Không ghi đè giao dịch gốc |
| Một lệnh có nhiều approval | Một instruction ID, nhiều approval ID | Gắn nhiều approval vào cùng version lệnh | Không tạo nhiều payment |
| Một payment phân bổ nhiều nghĩa vụ | Một payment ID, nhiều allocation lines | Phân bổ từng thành phần | Một lần ghi Nợ, nhiều dòng phân bổ |
| Lệnh mới thay thế lệnh cũ đã hủy | ID mới có tham chiếu `replaces` | Kiểm tra lệnh cũ đã hủy cuối và không settlement | Lệnh mới là giao dịch riêng |

### 14.1. Ví dụ retry cùng lệnh chuyển tiền

Khách hàng gửi lệnh `TRF-1001` chuyển 25.000.000 đồng. Ngân hàng đã tiếp nhận và thực hiện nhưng ứng dụng timeout trước khi hiển thị kết quả. Khách hàng bấm gửi lại cùng `TRF-1001`.

Hệ thống phải tra cứu lệnh gốc và trả trạng thái đã thực hiện/đang đối soát. Không tạo payment mới, không giữ chỗ lần hai và không ghi Nợ thêm 25.000.000 đồng. Nếu lệnh gốc đang `UNKNOWN`, giữ trạng thái đó và tra cứu cùng reference.

### 14.2. Ví dụ hai lệnh độc lập cùng trừ một tài khoản

Doanh nghiệp tạo `TRF-1001` chuyển 25.000.000 đồng cho nhà cung cấp A và `TRF-1002` chuyển 25.000.000 đồng cho nhà cung cấp B. Hai lệnh có chỉ thị riêng, người thụ hưởng khác nhau và đủ phê duyệt. Tài khoản có đủ số dư/hạn mức. Ngân hàng thực hiện cả hai và ghi Nợ tổng 50.000.000 đồng. Đây là hai giao dịch hợp lệ, không phải retry.

### 14.3. Hai lệnh cùng người thụ hưởng và cùng số tiền

Hai lệnh giống số tiền và người thụ hưởng vẫn có thể là hai nghĩa vụ độc lập, ví dụ thanh toán hai hóa đơn. Hệ thống có thể cảnh báo giao dịch tương tự và yêu cầu xác nhận nếu chính sách quy định. Không tự gộp hoặc từ chối chỉ dựa vào sự giống nhau; cần đối chiếu ID, chỉ thị, hóa đơn/tham chiếu và phê duyệt.

### 14.4. Hai lệnh độc lập đồng thời

Nếu hai lệnh riêng cùng được gửi từ tài khoản có số dư khả dụng 60.000.000 đồng, mỗi lệnh 40.000.000 đồng, tổng nhu cầu là 80.000.000 đồng. Cơ chế giữ chỗ hoặc kiểm tra lũy kế phải bảo đảm không chấp nhận thực hiện cả hai vượt số dư nếu không có thấu chi. Một lệnh có thể được chấp nhận và lệnh còn lại bị từ chối/chờ; hai lệnh vẫn là hai chỉ thị riêng.

## 15. Giao dịch chưa rõ kết quả và đối soát

Kết quả có thể chưa rõ khi kênh thanh toán timeout, hệ thống sổ cái chậm, phản hồi clearing bị mất hoặc trạng thái phê duyệt được cập nhật không đồng bộ. Trạng thái `UNKNOWN` không đồng nghĩa thất bại và cũng không đồng nghĩa thành công.

### 15.1. Những gì cần tra cứu

- Instruction ID và payment reference gốc.
- Idempotency key, payload, số tiền, đồng tiền và người thụ hưởng.
- Trạng thái xác thực và các approval record.
- Reservation ID và số tiền đang giữ.
- Dòng ghi Nợ/Có trong tài khoản nguồn và sổ cái.
- Clearing/Nostro/đối tác và xác nhận settlement.
- Return, reversal, refund hoặc thông báo từ chối cuối cùng.
- Thời điểm, người xử lý và tuổi ngoại lệ.

### 15.2. Quy tắc xử lý UNKNOWN

1. Giữ nguyên instruction ID/payment reference gốc.
2. Không tạo lệnh mới bằng mã khác chỉ vì chưa nhận được phản hồi.
3. Tra cứu transaction journal, reservation ledger, tài khoản nguồn, clearing và sổ cái.
4. Nếu tiền đã ghi Nợ và settlement thành công, cập nhật trạng thái gốc thành `Settled`.
5. Nếu chưa ghi Nợ và lệnh bị từ chối cuối cùng, cập nhật `Failed/Rejected` và giải phóng giữ chỗ nếu có.
6. Nếu đã ghi Nợ nhưng thanh toán bị trả lại, ghi nhận return/refund có tham chiếu và cập nhật số dư theo bút toán.
7. Nếu chưa đủ bằng chứng, giữ `UNKNOWN`, giao người phụ trách và thời hạn cập nhật tiếp theo.

### 15.3. Phê duyệt đủ nhưng kết quả thanh toán chưa rõ

Lệnh có thể đã `Approved` và `Executing`, nhưng hệ thống chưa biết clearing đã chấp nhận hay chưa. Không yêu cầu approver duyệt lại chỉ để giải quyết timeout nếu nội dung lệnh không thay đổi. Không gửi payment mới. Cần tra cứu trạng thái thực hiện; nếu lệnh chưa được gửi đi và có bằng chứng cuối, mới quyết định có thể tiếp tục gửi theo cùng instruction hay tạo lệnh thay thế.

### 15.4. Đối soát khoản giữ

Reservation phải có một trong các kết quả: chuyển thành debit, giải phóng do hủy/từ chối/hết hạn, hoặc tiếp tục giữ trong trạng thái hợp lệ. Không để khoản giữ vừa được chuyển thành debit vừa còn treo; không giải phóng hai lần; không giải phóng khi payment còn `UNKNOWN` nếu có nguy cơ tiền đã đi.

## 16. Đối soát cuối ngày theo trạng thái phê duyệt và thanh toán

Đối soát cần nối hồ sơ quyền, ma trận phê duyệt, lệnh giao dịch, reservation, tài khoản khách hàng, payment/clearing và sổ cái.

| Nguồn dữ liệu | Nội dung đối chiếu |
|---|---|
| User/mandate register | Người dùng, vai trò, hạn mức, ủy quyền và ngày hiệu lực |
| Approval matrix | Số cấp, quorum, maker-checker, nhóm quyền và ngưỡng phê duyệt |
| Instruction register | ID, version, số tiền, đồng tiền, tài khoản nguồn/nhận, trạng thái và deadline |
| Approval log | Approval ID, approver, role, timestamp, version và kết quả xác thực |
| Rule decision log | Rule ID/version, đầu vào, quyết định direct/approval/hold/reject và lý do |
| Reservation ledger | Reservation ID, amount, trạng thái, thời điểm tạo/chuyển/giải phóng |
| Account ledger | Số dư sổ cái, số dư khả dụng, debit/credit và ngày giá trị |
| Payment/clearing | Payment reference, gửi lệnh, ACK/NAK, settlement, return và UNKNOWN |
| General ledger | Bút toán Nợ/Có, phí, clearing, tài khoản chờ và bút toán đảo |
| Customer notification | Thông báo nhận lệnh, chờ duyệt, từ chối, thành công và nội dung đã gửi |

### 16.1. Kiểm tra lệnh direct

Với giao dịch direct, kiểm tra rule decision cho thấy lệnh nằm trong phạm vi tự động; xác thực và quyền hợp lệ; số dư/hạn mức đạt; không có hold bắt buộc; payment reference và bút toán chỉ xuất hiện một lần. Nếu direct bị từ chối, không có bút toán thanh toán hoặc reservation còn treo ngoài chính sách.

### 16.2. Kiểm tra lệnh cần phê duyệt

Với giao dịch approval, kiểm tra đủ quorum, mỗi approver đúng vai trò/hạn mức tại thời điểm ký, tất cả approval gắn đúng version và không có self-approval bị cấm. Nếu lệnh chưa đủ quorum, không được có payment/settlement. Nếu đã approved nhưng chưa thực hiện, phải có lý do chờ và deadline.

### 16.3. Đối chiếu số dư và hạn mức

Đối chiếu số dư đầu ngày, tổng ghi Nợ/Có đã settled, reservation còn hiệu lực, khoản phong tỏa và số dư cuối ngày. Hạn mức ngày phải phân biệt reserved và consumed; một giao dịch không được tính hai lần. Với hai lệnh độc lập, cả hai được ghi nhận riêng và tổng số tiền không vượt số dư/hạn mức được phép.

### 16.4. Danh sách ngoại lệ cuối ngày

Lập danh sách lệnh pending quá SLA, partially approved, approver bị khóa, lệnh hết hạn chưa giải phóng reservation, lệnh approved nhưng chưa executing, lệnh `UNKNOWN`, payment đã ghi Nợ nhưng thiếu settlement, settlement có nhưng thiếu bút toán, payment retry bị nghi trùng và hai lệnh độc lập có nguy cơ vượt số dư. Mỗi ngoại lệ cần instruction ID, account ID, amount, version, trạng thái, người phụ trách và tuổi ngoại lệ.

## 17. Tải cao, độ trễ và tính đúng số dư

Trong thời điểm cao điểm, nhiều lệnh có thể được gửi và phê duyệt đồng thời trên cùng một tài khoản hoặc hạn mức. Hệ thống phải giữ đúng thứ tự kiểm tra, số dư khả dụng, reservation, quorum và kết quả thanh toán. Tối ưu tốc độ không được làm mất kiểm soát hoặc ghi nhận trùng giao dịch.

### 17.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian xác thực người dùng và kiểm tra quyền.
- Thời gian đánh giá rule direct/approval/hold/reject.
- Thời gian kiểm tra số dư, hạn mức và reservation.
- Thời gian hiển thị lệnh trong hàng đợi approver.
- Thời gian phê duyệt và cập nhật quorum.
- Thời gian kiểm tra cuối trước executing.
- Thời gian gửi payment và nhận ACK/NAK/settlement.
- Thời gian cập nhật sổ khoản, số dư khả dụng và biên nhận.
- Thời gian tra cứu `UNKNOWN` và hoàn tất đối soát cuối ngày.

Chỉ tiêu p95/p99 phải được xác định theo loại giao dịch, kênh, số cấp phê duyệt và khối lượng. Cần tách SLA xử lý tự động khỏi deadline phê duyệt của con người. Một giao dịch direct có thể cần phản hồi nhanh; một giao dịch chờ hai cấp phê duyệt có thể có SLA dài hơn nhưng vẫn phải có deadline và cảnh báo gần hết hạn.

### 17.2. Tính đúng khi nhiều lệnh đồng thời

- Kiểm tra số dư khả dụng theo số liệu mới nhất hoặc reservation đã khóa hợp lệ.
- Hai lệnh độc lập không được cùng đọc một số dư cũ rồi ghi Nợ vượt số dư.
- Reservation phải được tạo/chuyển/giải phóng đúng một lần.
- Phí phải được tính vào số tiền cần kiểm tra nếu thu từ tài khoản nguồn.
- Hạn mức ngày và hạn mức giao dịch phải tính lũy kế theo đúng phạm vi.
- Approval quorum phải được cập nhật nhất quán; không đếm một approver hai lần qua nhiều thiết bị.
- Approval phải gắn đúng instruction version.
- Retry cùng idempotency key chỉ có một tác động tài chính.
- Hai instruction ID độc lập phải được xử lý riêng, không gộp theo amount/beneficiary giống nhau.
- Lệnh `UNKNOWN` không được coi là thất bại hoặc gửi lại bằng mã mới trước khi tra cứu.
- Bút toán debit/credit phải cân bằng và tham chiếu đúng payment/instruction.

### 17.3. Đối soát khi phản hồi chậm

Nếu lệnh đã gửi nhưng không nhận phản hồi, tra cứu cùng payment reference ở transaction journal, clearing và tài khoản nguồn. Nếu đã ghi Nợ, không ghi Nợ lần hai. Nếu chưa ghi Nợ nhưng kết quả phía đối tác chưa rõ, giữ `UNKNOWN` và tiếp tục tra soát. Nếu lệnh bị từ chối cuối cùng, cập nhật trạng thái và giải phóng reservation đúng một lần.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Khách hàng cá nhân xác thực hợp lệ, chuyển khoản trong hạn mức tự động, đủ số dư và không cảnh báo | Lệnh đi theo luồng direct, không chờ phê duyệt thủ công; ghi sổ sau khi thực hiện thành công |
| AC-02 | Khách hàng xác thực thành công nhưng tài khoản nguồn bị phong tỏa | Không thực hiện direct; trả trạng thái/lý do theo loại phong tỏa và chính sách |
| AC-03 | Giao dịch direct vượt hạn mức một lần | Từ chối hoặc chuyển sang luồng phê duyệt nếu sản phẩm cho phép; không tự bỏ qua hạn mức |
| AC-04 | Giao dịch direct nằm dưới ngưỡng tiền nhưng có cảnh báo tuân thủ bắt buộc | Hold/review theo quy trình; không tự động thanh toán |
| AC-05 | Maker tạo lệnh doanh nghiệp cần hai approver | Trạng thái pending approval; chưa ghi Nợ/settlement trước khi đủ quorum và thực hiện |
| AC-06 | Lệnh cần hai approver nhưng mới có một người ký | Partially approved; không chuyển executing |
| AC-07 | Maker tự phê duyệt lệnh trong khi self-approval bị cấm | Từ chối approval; không đạt quorum |
| AC-08 | Approver không đủ hạn mức cá nhân | Không cho phê duyệt; chuyển approver/cấp phù hợp theo ma trận |
| AC-09 | Lệnh trên ngưỡng cần approver cấp cao | Yêu cầu đúng nhóm/cấp; không chấp nhận hai chữ ký cấp thấp nếu ma trận không cho phép |
| AC-10 | Hai approver ký cùng lúc | Mỗi approval ID ghi một lần; quorum được cập nhật nhất quán |
| AC-11 | Một approver từ chối | Lệnh chuyển rejected hoặc trạng thái xử lý theo chính sách; lưu lý do và người từ chối |
| AC-12 | Lệnh pending quá thời hạn phê duyệt | Chuyển expired; giải phóng reservation nếu chưa có nghĩa vụ thanh toán |
| AC-13 | Lệnh pending có giữ chỗ 70 triệu trên ledger 120 triệu | Ledger giữ 120 triệu; available giảm còn 50 triệu, bỏ qua các khoản giữ khác |
| AC-14 | Lệnh pending bị hủy khi đang giữ chỗ | Giải phóng reservation đúng một lần; không tạo debit thanh toán |
| AC-15 | Lệnh approved nhưng không giữ chỗ, số dư đã giảm trước khi thực hiện | Kiểm tra lại số dư; không thực hiện nếu thiếu tiền/hạn mức |
| AC-16 | Lệnh giữ chỗ được thực hiện | Chuyển reservation thành debit; không giảm available hai lần |
| AC-17 | Hai lệnh độc lập 70 và 60 triệu cùng tài khoản available 120 triệu, có giữ chỗ khi submit | Không giữ chỗ vượt 120 triệu; áp dụng ưu tiên/từ chối theo chính sách |
| AC-18 | Hai lệnh độc lập 70 và 60 triệu không giữ chỗ, cùng đến bước thực hiện | Kiểm tra lũy kế; không thanh toán tổng 130 triệu từ nguồn 120 triệu nếu không có overdraft |
| AC-19 | Một lệnh 70 triệu, phí 10.000 đồng thu cùng tài khoản | Kiểm tra/giữ chỗ tổng 70.010.000 đồng |
| AC-20 | Chuyển khoản nội bộ 35 triệu thành công | Ghi Nợ tài khoản nguồn 35 triệu và Có tài khoản đích 35 triệu; bút toán cân bằng |
| AC-21 | Chuyển liên ngân hàng 50 triệu được ghi Nợ và chuyển clearing | Ghi Nợ tiền gửi khách hàng và Có clearing payable; settlement theo xác nhận đối tác |
| AC-22 | Rút tiền ATM trong hạn mức và xác thực hợp lệ | Thực hiện direct theo chính sách; chỉ ghi Nợ khi ATM xác nhận chi tiền hoặc theo cơ chế đã quy định |
| AC-23 | Mở tiền gửi kỳ hạn theo lãi suất niêm yết, đủ số dư và quyền | Thực hiện direct; giảm tiền gửi thanh toán và tăng tiền gửi có kỳ hạn |
| AC-24 | Khách hàng yêu cầu lãi suất tiền gửi ngoại lệ | Chuyển cấp phê duyệt đúng thẩm quyền trước khi xác nhận hợp đồng/ghi sổ |
| AC-25 | Giải ngân theo lịch đã duyệt, mọi điều kiện trước giải ngân đạt | Thực hiện theo quyền tự động được cấp; dư nợ chỉ tăng khi giải ngân ghi nhận |
| AC-26 | Giải ngân thay đổi người thụ hưởng hoặc mục đích so với phê duyệt | Yêu cầu kiểm tra/phê duyệt lại; không dùng phê duyệt cũ cho nội dung mới |
| AC-27 | Thu nợ tự động có ủy quyền và waterfall hợp lệ | Phân bổ theo chính sách; gốc/lãi/phí giảm đúng thành phần |
| AC-28 | Thu nợ cần trích từ tài khoản khác chưa có ủy quyền | Không tự trích; yêu cầu căn cứ/quyền hợp lệ |
| AC-29 | Một lệnh được gửi lại cùng instruction ID/idempotency key và payload | Trả trạng thái lệnh gốc; chỉ một reservation/debit/payment |
| AC-30 | Hai lệnh độc lập ID riêng, mỗi lệnh 25 triệu, đủ số dư và phê duyệt | Ghi nhận hai payment; tổng ghi Nợ 50 triệu |
| AC-31 | Hai lệnh có cùng amount và beneficiary nhưng reference khác, hai chỉ thị riêng | Không tự gộp; xử lý riêng sau kiểm tra trùng theo chính sách |
| AC-32 | Cùng idempotency key nhưng payload đổi amount/beneficiary | Báo xung đột; không ghi đè lệnh gốc hoặc tạo tác động tài chính mới bằng key cũ |
| AC-33 | Nội dung lệnh thay đổi sau một approval | Tạo version mới; phê duyệt cũ không tự áp dụng cho version mới nếu trường trọng yếu đổi |
| AC-34 | Ma trận quyền thay đổi trong khi lệnh pending | Áp dụng phiên bản quyền theo quy tắc hiệu lực đã cấu hình; lưu version ma trận |
| AC-35 | Approver bị thu hồi quyền trước khi ký | Không cho tạo approval mới; chuyển người thay thế hợp lệ hoặc giữ chờ |
| AC-36 | Approver bị khóa sau khi đã ký | Đánh giá theo thời điểm ký và lý do khóa; có thể hold/rà soát nếu nghi compromise |
| AC-37 | Lệnh approved nhưng chưa settlement | Trạng thái vẫn approved/ready hoặc executing; không hiển thị settled |
| AC-38 | Payment timeout sau khi gửi sang clearing | Chuyển UNKNOWN, tra cứu cùng reference; không gửi payment mới bằng mã khác |
| AC-39 | Tài khoản đã ghi Nợ nhưng giao diện chưa nhận ACK | Đối soát clearing/sổ cái và cập nhật lệnh gốc; không ghi Nợ lần hai |
| AC-40 | Payment bị trả lại sau settlement/ghi nhận ban đầu | Ghi return/reversal có tham chiếu; khôi phục số dư theo bút toán hợp lệ, không xóa lịch sử |
| AC-41 | Lệnh bị từ chối trước thực hiện khi có reservation | Giải phóng khoản giữ và không có debit/settlement |
| AC-42 | Hạn mức ngày có reservation và settled | Chuyển reserved sang consumed; không tính cùng giao dịch hai lần |
| AC-43 | Nhiều giao dịch direct đồng thời trên cùng tài khoản | Kiểm tra số dư lũy kế; không cho vượt số dư/hạn mức |
| AC-44 | Tải cao có nhiều approval cùng version | Quorum, approval ID và trạng thái lệnh nhất quán; p95/p99 theo SLA đã cấu hình |
| AC-45 | Đối soát cuối ngày có lệnh pending/UNKNOWN | Báo ID, amount, approver còn thiếu, reservation, payment reference, tuổi ngoại lệ và người phụ trách |
| AC-46 | Đóng kỳ đối soát | Lệnh direct/approval, số dư, reservation, hạn mức, payment và bút toán khớp; không có debit/approval trùng |

### Checklist dữ liệu cần có để quyết định luồng direct hay approval

- Mã khách hàng/CIF, loại khách hàng, sản phẩm và trạng thái quan hệ.
- Tài khoản nguồn/nhận, đồng tiền, số dư sổ cái, số dư khả dụng và các khoản giữ.
- Loại giao dịch, số tiền, phí, ngày giá trị, mục đích và người thụ hưởng.
- Kênh giao dịch, phương thức xác thực và kết quả kiểm tra danh tính.
- User ID, vai trò, hạn mức, phạm vi tài khoản và ủy quyền có hiệu lực.
- Ma trận maker-checker, số cấp, quorum, self-approval rule và cấp ngoại lệ.
- Rule ID/version quyết định direct, approval, hold hoặc reject.
- Hạn mức từng giao dịch, hạn mức ngày, hạn mức kênh, FX và hạn mức tổng hợp.
- Instruction ID, version, idempotency key, thời điểm tạo/gửi và deadline.
- Approval ID, approver, role tại thời điểm ký, version, timestamp và kết quả.
- Reservation ID, số tiền giữ, trạng thái chuyển đổi/giải phóng và ngày giờ.
- Payment reference, clearing/ACK/NAK, settlement, `UNKNOWN`, return/refund.
- Bút toán Nợ/Có, phí, tài khoản clearing, ngày hạch toán và ngày giá trị.
- Cảnh báo rủi ro/tuân thủ, hold reason, quyết định xử lý và người có thẩm quyền.
- Người xử lý ngoại lệ, tuổi ngoại lệ, SLA/p95/p99 và kết quả đối soát cuối ngày.

Khi các dữ liệu này được liên kết, ngân hàng có thể giải thích vì sao một giao dịch được xử lý trực tiếp hoặc phải chờ phê duyệt, ai đã chấp thuận nội dung nào, số dư/hạn mức đã bị giữ hay sử dụng bao nhiêu và giao dịch đã thực sự settlement hay chưa. Một retry cùng instruction/payment ID chỉ có một tác động tài chính; hai lệnh độc lập được kiểm tra và ghi nhận riêng theo số dư, hạn mức và quyền phê duyệt.
