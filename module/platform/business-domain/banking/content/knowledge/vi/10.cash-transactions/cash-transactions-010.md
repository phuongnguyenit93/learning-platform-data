# Tình huống khách hàng nhận tiền nhưng giao dịch báo chưa hoàn tất

Tại quầy giao dịch, có tình huống khách hàng đã nhận tiền mặt từ giao dịch viên nhưng màn hình hoặc biên nhận điện tử vẫn hiển thị `PENDING`, `PROCESSING` hoặc “chưa hoàn tất”. Tình huống này tạo ra rủi ro đặc biệt: tiền mặt có thể đã rời két/quỹ giao dịch trong khi hệ thống chưa xác nhận bút toán; hoặc giao dịch đã được ghi sổ nhưng phản hồi về quầy bị mất, khiến giao dịch viên có thể chi tiền lần thứ hai nếu thao tác lại.

Ngân hàng phải phân biệt **việc giao tiền thực tế**, **trạng thái lệnh/giao dịch**, **bút toán ghi sổ** và **số dư quỹ của giao dịch viên**. Khách hàng cầm tiền là một sự kiện vật lý cần được xác minh; trạng thái “chưa hoàn tất” là thông tin xử lý trên hệ thống; hai dữ kiện này phải được đối chiếu trước khi quyết định chi tiếp, ghi sổ bổ sung, đảo giao dịch hoặc yêu cầu khách hàng hoàn trả.

Bài học này tập trung vào trường hợp ngân hàng chi tiền mặt tại quầy cho khách hàng, thường gặp ở giao dịch rút tiền hoặc chi trả tiền mặt. Các bước và tên trạng thái có thể khác nhau theo hệ thống ngân hàng, nhưng nguyên tắc nghiệp vụ là phải bảo toàn tiền, không chi trùng, không ghi sổ trùng và giữ được bằng chứng từ quầy đến sổ cái.

## 1. Bốn sự kiện phải được phân biệt

| Sự kiện | Câu hỏi cần trả lời | Bằng chứng chính |
|---|---|---|
| Lệnh rút/chi tiền | Khách hàng đã yêu cầu rút hoặc nhận bao nhiêu tiền, từ tài khoản nào, bằng quyền gì? | Mã lệnh, chứng từ, tài khoản, số tiền, chữ ký/xác thực, người lập và người duyệt |
| Giao tiền thực tế | Tiền mặt đã được giao cho khách hàng chưa, giao bao nhiêu, vào thời điểm nào? | Xác nhận giao nhận, chứng từ quầy, camera theo quy trình, nhật ký giao dịch viên, kiểm đếm và đối chiếu quỹ |
| Giao dịch và bút toán | Hệ thống đã ghi nhận khoản rút tiền chưa, trạng thái nào đã hoàn tất? | Mã giao dịch, trạng thái xử lý, sổ phụ khách hàng, bút toán Nợ/Có, nhật ký hệ thống |
| Số dư quỹ | Tiền mặt tại quầy đã giảm bao nhiêu và có khớp với sổ quỹ không? | Số dư đầu ca, phiếu chi, nhật ký quỹ, kiểm đếm tiền mặt, số dư cuối ca |

Một giao dịch chỉ được coi là hoàn tất khi các điều kiện nghiệp vụ tương ứng đã đạt. Nếu tiền đã được giao nhưng bút toán chưa được xác nhận, ngân hàng phải xử lý sai lệch giữa tiền mặt thực tế và sổ sách. Nếu bút toán đã ghi sổ nhưng trạng thái trên màn hình chưa cập nhật, phải tra cứu mã giao dịch và trả lại kết quả hiện có; không thực hiện chi tiền lần nữa.

## 2. Vòng đời một giao dịch chi tiền mặt tại quầy

Một giao dịch rút tiền thường trải qua các bước: tiếp nhận yêu cầu, xác thực khách hàng, kiểm tra tài khoản và hạn mức, phê duyệt nếu cần, chuẩn bị và kiểm đếm tiền, xác nhận giao tiền, ghi sổ và phát hành chứng từ. Ngân hàng phải quy định rõ điểm nào được phép giao tiền và điểm nào là điểm ghi nhận hoàn tất.

```mermaid
flowchart TD
    A[Khách hàng yêu cầu rút tiền] --> B[Tiếp nhận chứng từ và xác thực]
    B --> C[Kiểm tra tài khoản, số dư, hạn mức và quyền]
    C --> D{Đủ điều kiện?}
    D -- Không --> E[Từ chối / yêu cầu bổ sung]
    D -- Có --> F[Phê duyệt theo thẩm quyền]
    F --> G[Kiểm đếm và chuẩn bị tiền mặt]
    G --> H[Thực hiện giao tiền tại quầy]
    H --> I[Xác nhận giao nhận và ghi nhận chi quỹ]
    I --> J[Hoàn tất bút toán Nợ tiền gửi / Có tiền mặt]
    J --> K[Đối chiếu trạng thái, chứng từ và quỹ]
```

Trình tự thực tế có thể ghi sổ trước hoặc sau khi giao tiền tùy quy trình quầy. Nếu ngân hàng ghi Nợ tài khoản khách hàng trước khi giao tiền, giao dịch viên chỉ được giao tiền khi đã có xác nhận đủ điều kiện theo quy trình. Nếu giao tiền trước rồi ghi sổ, ngân hàng phải có cơ chế kiểm soát để không để tiền rời quỹ mà giao dịch không được ghi nhận. Dù trình tự nào được chọn, điểm giao tiền và điểm ghi sổ phải được liên kết bằng cùng mã giao dịch.

### 2.1. Trước khi giao tiền

Giao dịch viên phải kiểm tra:

- Đúng khách hàng, đúng tài khoản và đúng người có quyền rút tiền.
- Chứng từ/lệnh rút có đủ thông tin, chữ ký hoặc xác thực theo yêu cầu.
- Tài khoản ở trạng thái cho phép ghi Nợ; không bị phong tỏa hoặc hạn chế loại giao dịch này.
- Số dư khả dụng đủ cho số tiền rút và phí phải thu; số dư tối thiểu và khoản giữ khác đã được tính.
- Hạn mức rút tiền theo giao dịch/ngày/kênh và hạn mức của giao dịch viên còn đủ.
- Giao dịch có cần người kiểm soát hoặc cấp phê duyệt thứ hai hay không.
- Tiền mặt có sẵn, đúng đồng tiền, mệnh giá và điều kiện kiểm đếm.

Nếu một điều kiện không đạt, giao dịch không được chuyển sang bước giao tiền. Không dùng xác nhận miệng hoặc trạng thái hiển thị tạm thời để thay thế phê duyệt bắt buộc.

### 2.2. Khi giao tiền

Giao dịch viên kiểm đếm theo quy trình, xác nhận số tiền và đồng tiền, giao cho đúng khách hàng hoặc người được ủy quyền. Nếu khách hàng yêu cầu kiểm đếm lại, thiếu/thừa tiền hoặc từ chối nhận, phải ghi nhận sự kiện thực tế trước khi kết thúc giao dịch.

Chứng từ cần thể hiện số tiền được yêu cầu, số tiền thực giao, thời điểm, quầy, giao dịch viên và xác nhận giao nhận theo chính sách. Nếu giao tiền theo nhiều bó hoặc nhiều đợt, phải ghi rõ tổng số tiền đã giao và số tiền còn lại; không đánh dấu giao đủ khi mới giao một phần.

### 2.3. Sau khi giao tiền

Giao dịch viên phải kiểm tra trạng thái ghi sổ và số dư quỹ. Nếu hệ thống phản hồi chậm, cần tra cứu bằng mã giao dịch/lệnh hiện tại. Không bấm tạo giao dịch mới hoặc lập lại phiếu chi với mã khác chỉ vì màn hình chưa đổi trạng thái.

Nếu tiền đã rời quỹ nhưng hệ thống chưa ghi sổ, giao dịch được đưa vào trạng thái ngoại lệ cần xử lý ngay. Nếu hệ thống đã ghi sổ nhưng quầy chưa nhận được phản hồi, phải xác nhận bút toán và chỉ phát hành lại biên nhận khi cần; không giao thêm tiền.

## 3. Trạng thái giao dịch và ý nghĩa nghiệp vụ

Các mã dưới đây là ví dụ. Ngân hàng cần định nghĩa chính xác mã trạng thái nội bộ và quyền giao dịch tương ứng.

| Trạng thái | Ý nghĩa | Có được giao tiền không? |
|---|---|---|
| `RECEIVED` / `CREATED` | Đã nhận yêu cầu rút tiền | Chưa, còn phải kiểm tra điều kiện |
| `VALIDATED` | Đã kiểm tra dữ liệu và điều kiện ban đầu | Chưa mặc nhiên được giao tiền |
| `PENDING_APPROVAL` | Chờ cấp có thẩm quyền phê duyệt | Không, trừ khi quy trình sản phẩm quy định rõ bước cho phép |
| `APPROVED` | Đã được phê duyệt | Có thể chuyển bước giao tiền nếu các điều kiện khác vẫn còn hiệu lực |
| `CASH_PREPARED` | Tiền đã được kiểm đếm/chuẩn bị | Chưa chứng minh đã giao cho khách hàng |
| `CASH_DISPENSED` / `CASH_DELIVERED` | Đã ghi nhận tiền được giao thực tế | Phải đối chiếu số tiền giao, chứng từ và quỹ |
| `POSTING_PENDING` | Đang chờ ghi sổ hoặc chờ xác nhận ghi sổ | Không giao thêm tiền; tra cứu cùng giao dịch |
| `POSTED` | Bút toán đã ghi sổ | Không giao thêm tiền cho cùng lệnh; hoàn tất đối chiếu và chứng từ |
| `COMPLETED` | Giao dịch đạt điều kiện hoàn tất của ngân hàng | Kết thúc giao dịch theo quy tắc |
| `UNKNOWN` / `PENDING_RECONCILIATION` | Chưa xác định được kết quả do timeout/lỗi phản hồi | Dừng chi tiếp; xác minh tiền đã giao và trạng thái ghi sổ |
| `REJECTED` / `CANCELLED` | Bị từ chối hoặc hủy hợp lệ | Không giao tiền; nếu đã giao thì phải xử lý ngoại lệ, không chỉ đổi trạng thái |

`CASH_DELIVERED` và `POSTED` là hai sự kiện khác nhau. Nếu hệ thống cho phép trạng thái giao tiền được ghi nhận trước bút toán, phải có bước theo dõi để bảo đảm bút toán được hoàn tất hoặc xử lý sai lệch. Nếu hệ thống ghi sổ trước khi giao tiền, phải có cơ chế đảo/hoàn trả khi khách hàng không nhận tiền hoặc tiền chưa được giao.

## 4. Khách hàng đã nhận tiền nhưng giao dịch báo chưa hoàn tất

Khi khách hàng xác nhận đã nhận tiền mà hệ thống vẫn báo chưa hoàn tất, ngân hàng không được kết luận ngay là giao dịch thất bại. Cần xác minh độc lập hai vế: **tiền mặt đã ra khỏi quỹ chưa** và **tài khoản khách hàng đã bị ghi Nợ chưa**.

| Tiền mặt thực tế | Bút toán/sổ phụ | Nhận định | Hướng xử lý |
|---|---|---|---|
| Đã giao đủ | Đã ghi Nợ đúng một lần | Giao dịch có thể đã hoàn tất, màn hình/kênh chưa cập nhật | Tra cứu mã giao dịch, đồng bộ trạng thái và cấp lại biên nhận nếu cần; không giao tiền lần nữa |
| Đã giao đủ | Chưa ghi Nợ | Sai lệch giữa tiền mặt thực tế và sổ sách | Tạo ngoại lệ khẩn, bảo toàn chứng từ và nhật ký quỹ, xác minh giao dịch; ghi nhận/điều chỉnh theo quy trình có kiểm soát |
| Chưa giao | Đã ghi Nợ | Tiền đã bị trừ nhưng khách hàng chưa nhận tiền | Xác minh quỹ và sự kiện giao tiền; nếu chưa chi, thực hiện hủy/đảo hoặc hoàn trả theo quy tắc, không yêu cầu khách hàng hoàn tiền |
| Chưa giao | Chưa ghi Nợ | Giao dịch chưa thực hiện | Tiếp tục xử lý hoặc hủy theo yêu cầu và trạng thái; không ghi nhận đã chi |
| Chỉ giao một phần | Ghi Nợ toàn bộ | Số tiền thực giao và số tiền ghi sổ không khớp | Dừng giao dịch, xác minh phần đã giao; điều chỉnh/hoàn trả phần chưa giao theo phê duyệt |
| Đã giao nhiều hơn số tiền được duyệt | Ghi Nợ theo số tiền được duyệt hoặc chưa ghi Nợ | Có sai lệch chi quỹ và có thể có sai phạm quyền giao dịch | Báo cáo quản lý quỹ, bảo toàn bằng chứng, xác minh nguyên nhân và xử lý thu hồi/điều chỉnh theo quy định |

Không dựa riêng vào lời xác nhận của khách hàng hoặc trạng thái trên một màn hình. Cần kết hợp chứng từ, nhật ký giao dịch viên, xác nhận giao nhận, camera theo chính sách, sổ quỹ, sổ phụ khách hàng và bút toán. Việc xem camera hoặc dữ liệu giám sát phải tuân thủ phân quyền và quy định bảo vệ dữ liệu.

### 4.1. Tình huống tiền đã giao nhưng bút toán chưa ghi

Giả sử khách hàng rút 5.000.000 đồng. Giao dịch viên đã kiểm đếm và giao đủ tiền. Sau khi khách hàng rời quầy, màn hình báo `PROCESSING` do kết nối tới hệ thống ghi sổ bị gián đoạn. Sổ quỹ ghi nhận đã chi 5.000.000 đồng, nhưng sổ phụ tài khoản khách hàng chưa có dòng ghi Nợ.

Đây là ngoại lệ cần xử lý ngay vì tiền mặt đã rời quỹ nhưng nghĩa vụ tiền gửi của ngân hàng chưa được giảm trên sổ khách hàng. Giao dịch viên không tạo lệnh rút mới để “thử lại”. Đơn vị vận hành tra cứu mã giao dịch gốc, xác định yêu cầu có được ghi nhận ở core banking hay chưa và đối chiếu nhật ký quỹ. Nếu xác nhận giao dịch đã được chấp nhận và tiền đã giao, bộ phận có thẩm quyền xử lý ghi sổ bổ sung hoặc hoàn tất giao dịch gốc theo quy trình; mọi thao tác phải tham chiếu cùng mã giao dịch và có phê duyệt phù hợp.

### 4.2. Tình huống bút toán đã ghi nhưng màn hình chưa cập nhật

Khách hàng rút 5.000.000 đồng, đã nhận đủ tiền. Core banking đã ghi Nợ tài khoản khách hàng và ghi Có tiền mặt tại quỹ, nhưng ứng dụng quầy không nhận được phản hồi cuối nên vẫn hiển thị `PENDING`.

Ngân hàng phải tra cứu sổ phụ và mã giao dịch. Nếu bút toán tồn tại, cân bằng và đúng số tiền, giao dịch không được thực hiện lần hai. Hệ thống quầy cập nhật trạng thái từ dữ liệu giao dịch gốc; khách hàng có thể nhận biên nhận sau khi xác minh. Không ghi Nợ bổ sung chỉ để làm trạng thái màn hình chuyển sang hoàn tất.

### 4.3. Tình huống chưa giao tiền nhưng đã ghi Nợ

Nếu bút toán đã ghi Nợ nhưng giao dịch viên chưa giao tiền do khách hàng đổi ý, thiếu tiền mặt hoặc lỗi thiết bị, ngân hàng phải ghi nhận rõ “đã ghi sổ, chưa giao tiền”. Sau khi xác minh tiền vẫn nằm trong quỹ và khách hàng chưa nhận, thực hiện hủy/đảo hoặc hoàn trả theo quy trình. Không sửa chứng từ thành đã giao và không yêu cầu khách hàng ký xác nhận nhận tiền khi thực tế chưa nhận.

## 5. Tác động lên số dư khách hàng và quỹ tiền mặt

Với giao dịch rút tiền mặt từ tài khoản thanh toán, bút toán thông thường khi hoàn tất là ghi Nợ tài khoản tiền gửi khách hàng và ghi Có tiền mặt tại quỹ. Tài khoản tiền gửi là khoản nợ phải trả của ngân hàng; ghi Nợ làm giảm số dư tiền gửi của khách hàng. Tiền mặt tại quỹ là tài sản; ghi Có làm giảm tài sản tiền mặt.

| Sự kiện | Số dư tiền gửi khách hàng | Số dư tiền mặt tại quỹ | Ý nghĩa |
|---|---:|---:|---|
| Nhận lệnh rút tiền | Chưa đổi | Chưa đổi | Chỉ mới có yêu cầu |
| Giữ chỗ số tiền rút (nếu áp dụng) | Sổ cái chưa đổi | Chưa đổi | Số dư khả dụng giảm, chưa có tiền rời quỹ |
| Giao tiền mặt thực tế | Cần ghi nhận giao dịch theo quy trình | Tiền thực tế tại quầy giảm | Có sự kiện vật lý, phải có chứng từ và dấu vết |
| Ghi Nợ/Có bút toán hoàn tất | Giảm theo số tiền rút và phí nếu thu | Giảm theo số tiền chi | Sổ phụ và sổ quỹ phải phản ánh cùng giao dịch |
| Đảo/hoàn trả khi chưa giao tiền | Tăng lại theo bút toán đảo/hoàn trả | Không giảm nếu tiền chưa rời quỹ | Phải liên kết giao dịch gốc và lý do |

### 5.1. Ví dụ bút toán rút tiền

Khách hàng rút 5.000.000 đồng bằng VND, không thu phí. Khi giao dịch được ghi sổ:

| Tài khoản | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---:|---:|---|
| Tiền gửi khách hàng | 5.000.000 |  | Giảm nghĩa vụ tiền gửi của ngân hàng đối với khách hàng |
| Tiền mặt tại quỹ |  | 5.000.000 | Giảm tài sản tiền mặt của ngân hàng |
| **Tổng** | **5.000.000** | **5.000.000** | **Tổng Nợ bằng tổng Có** |

Nếu có phí rút tiền 10.000 đồng được thu cùng lúc, tổng ghi Nợ tài khoản khách hàng có thể là 5.010.000 đồng; ghi Có tiền mặt 5.000.000 đồng và ghi Có tài khoản thu nhập phí 10.000 đồng theo sơ đồ kế toán. Phải phân biệt tiền mặt giao cho khách hàng với tổng số tiền bị ghi Nợ tài khoản.

### 5.2. Số dư quỹ giao dịch viên

Số dư quỹ phải phản ánh tiền mặt thực tế do giao dịch viên quản lý. Nếu đầu ca có 100.000.000 đồng và đã giao 5.000.000 đồng, tiền mặt thực tế còn 95.000.000 đồng trước các nghiệp vụ khác. Nếu hệ thống quỹ chưa ghi nhận phiếu chi, sổ quỹ có thể vẫn thể hiện 100.000.000 đồng; chênh lệch 5.000.000 đồng cần được ghi nhận và xử lý theo quy trình kiểm soát.

Không được tự điều chỉnh số dư quỹ bằng một phiếu thu/chi giả để khớp với hệ thống. Cần xác định giao dịch nào đã làm tiền rời quỹ, thời điểm và người thực hiện; sau đó lập chứng từ điều chỉnh hoặc ghi nhận bổ sung đúng loại nghiệp vụ và được phê duyệt.

## 6. Phân biệt retry cùng giao dịch với hai lần rút tiền hợp lệ

Đây là kiểm soát quan trọng nhất khi hệ thống phản hồi chậm. Một yêu cầu rút tiền bị gửi lại do timeout có thể là cùng một giao dịch ban đầu. Hai lệnh rút tiền riêng biệt do khách hàng chủ động tạo có thể có cùng tài khoản, cùng số tiền và cùng người nhận nhưng vẫn là hai giao dịch hợp lệ.

| Tiêu chí | Gửi lại cùng lệnh rút | Hai lệnh rút độc lập |
|---|---|---|
| Mã lệnh/khóa idempotency | Giữ nguyên mã yêu cầu ban đầu | Hai mã lệnh/khóa khác nhau |
| Ý định khách hàng | Một lần yêu cầu; kênh hoặc giao dịch viên tra cứu/gửi lại do chưa có phản hồi | Khách hàng chủ động yêu cầu rút hai lần riêng biệt |
| Nội dung | Phải khớp nội dung đã lưu cho cùng khóa | Có thể giống hệt nhau nhưng được xác nhận độc lập |
| Xử lý | Tra cứu trạng thái cũ; không tạo thêm phiếu chi, khoản giữ hoặc bút toán | Kiểm tra số dư, hạn mức và quyền riêng cho từng lệnh |
| Tác động | Tối đa một lần giao tiền và một lần ghi Nợ cho cùng lệnh | Có thể giao tiền và ghi Nợ hai lần nếu cả hai lệnh đều hợp lệ |

### 6.1. Ví dụ gửi lại cùng lệnh

Khách hàng yêu cầu rút 5.000.000 đồng, mã lệnh `CASH-1001`. Giao dịch viên đã giao tiền nhưng màn hình bị timeout. Hệ thống hoặc người dùng thao tác tra cứu lại `CASH-1001`. Ngân hàng phải trả trạng thái hiện có của giao dịch, kiểm tra tiền đã giao và bút toán đã ghi hay chưa. Không tạo phiếu chi mới hoặc giao thêm 5.000.000 đồng.

Nếu cùng mã lệnh được gửi lại nhưng số tiền thay đổi thành 7.000.000 đồng hoặc tài khoản khác, hệ thống phải phát hiện xung đột nội dung. Muốn rút thêm, khách hàng phải tạo lệnh mới và thực hiện đầy đủ kiểm tra/phê duyệt.

### 6.2. Ví dụ hai lệnh rút riêng biệt

Khách hàng có số dư khả dụng 15.000.000 đồng và chủ động lập hai lệnh riêng `CASH-2001` và `CASH-2002`, mỗi lệnh rút 5.000.000 đồng. Hai lệnh được xác thực và nằm trong hạn mức. Ngân hàng có thể thực hiện cả hai; tổng số tiền giao là 10.000.000 đồng và tổng ghi Nợ là 10.000.000 đồng nếu không có phí.

Ngân hàng không được gộp hai lệnh thành một chỉ vì cùng khách hàng và số tiền. Cũng không được coi lệnh thứ hai là retry nếu khách hàng đã xác nhận một yêu cầu độc lập với mã mới. Nếu cả hai lệnh được tạo gần như đồng thời, kiểm tra số dư và hạn mức phải tính đến khoản đã giữ hoặc đã ghi Nợ từ lệnh đầu.

### 6.3. Quy tắc định danh và lưu kết quả

- Mỗi lệnh rút cần có mã ổn định; retry phải giữ nguyên mã.
- Khóa idempotency phải được lưu cùng nội dung chuẩn hóa, tài khoản, số tiền và loại tiền để phát hiện cùng khóa nhưng khác nội dung.
- Việc tạo giao dịch, ghi nhận giao tiền, cập nhật quỹ và bút toán phải liên kết được bằng mã giao dịch.
- Kết quả xử lý phải được lưu đủ lâu để tra cứu sau timeout, khiếu nại hoặc đối soát cuối ca.
- Khi xử lý lại thông điệp hoặc yêu cầu, hệ thống trả kết quả cũ nếu cùng định danh; không tạo thêm tác động tài chính.

## 7. Phê duyệt, hạn mức và kiểm soát giao tiền

Giao dịch viên chỉ được giao tiền trong phạm vi quyền được cấp. Số dư đủ không thay thế xác thực khách hàng hoặc phê duyệt bắt buộc. Một số giao dịch giá trị lớn, giao dịch bất thường hoặc giao dịch của khách hàng tổ chức có thể cần kiểm soát viên/phê duyệt cấp cao hơn.

| Kiểm soát | Câu hỏi nghiệp vụ | Bằng chứng |
|---|---|---|
| Xác thực khách hàng | Đúng chủ tài khoản/người được ủy quyền chưa? | Giấy tờ, xác thực, chữ ký hoặc dữ liệu theo quy định |
| Quyền rút tiền | Người yêu cầu có quyền định đoạt tài khoản không? | Hồ sơ tài khoản, ủy quyền, quyền đại diện |
| Hạn mức khách hàng | Số tiền có vượt hạn mức giao dịch/ngày/kênh không? | Hạn mức hiệu lực tại thời điểm tiếp nhận |
| Hạn mức giao dịch viên | Giao dịch viên có quyền xử lý số tiền này không? | Cấu hình quyền và hạn mức nhân viên |
| Phê duyệt cấp hai | Có cần kiểm soát viên hoặc người duyệt khác không? | Quyết định duyệt, người duyệt và thời điểm |
| Kiểm soát quỹ | Quầy có đủ tiền và giao dịch viên có hạn mức tồn quỹ phù hợp không? | Số dư quỹ, biên bản giao nhận quỹ và nhật ký |

Nếu giao dịch cần hai người phê duyệt, một người không được tự xác nhận cả hai vai trò khi quy tắc phân tách nhiệm vụ cấm. Nếu nội dung lệnh thay đổi sau khi duyệt, quyết định duyệt cũ không mặc nhiên áp dụng. Khi khách hàng chưa nhận tiền, quyền phê duyệt và trạng thái giao dịch cần được kiểm tra lại trước khi tiếp tục chi.

## 8. Xử lý sai lệch giữa tiền mặt, sổ quỹ và sổ phụ

Khi có khác biệt, ngân hàng cần xác định sai lệch thuộc một trong các nhóm: giao tiền thực tế nhưng chưa ghi sổ; đã ghi sổ nhưng chưa giao tiền; số tiền giao khác số tiền ghi sổ; ghi nhận quỹ thiếu/thừa; hoặc trạng thái kênh chưa đồng bộ.

| Sai lệch | Cách xác minh | Hướng xử lý |
|---|---|---|
| Tiền đã giao, tài khoản chưa ghi Nợ | Chứng từ rút, xác nhận giao nhận, nhật ký quầy, camera theo quy trình, sổ quỹ và trạng thái core banking | Mở ngoại lệ; nếu xác minh giao dịch hợp lệ, xử lý ghi sổ bổ sung theo thẩm quyền và tham chiếu mã gốc |
| Tài khoản đã ghi Nợ, tiền chưa giao | Kiểm đếm quỹ, chứng từ chuẩn bị tiền, nhật ký giao dịch viên và xác nhận khách hàng | Hủy/đảo/hoàn trả theo quy trình; bảo đảm tiền vẫn nằm trong quỹ và không tạo phiếu chi giả |
| Tiền giao thấp hơn số tiền ghi Nợ | Đối chiếu số tiền thực giao, chứng từ, camera theo quy định và bút toán | Hoàn trả phần chưa giao bằng bút toán phù hợp; lưu xác nhận và lý do |
| Tiền giao cao hơn số tiền được duyệt | Kiểm đếm, chứng từ, người phê duyệt, nhật ký quỹ | Báo cáo sai lệch quỹ, bảo toàn bằng chứng; xử lý thu hồi/điều chỉnh theo quy trình và thẩm quyền |
| Sổ quỹ khác tiền mặt kiểm đếm | Kiểm kê quỹ, phiếu thu/chi, giao nhận giữa giao dịch viên và thủ quỹ | Lập biên bản chênh lệch, xác định giao dịch liên quan; không tự tạo chứng từ bù |
| Bút toán đã ghi nhưng màn hình vẫn pending | Tra cứu mã giao dịch, sổ phụ và nhật ký cập nhật trạng thái | Đồng bộ trạng thái từ giao dịch gốc; không ghi sổ hoặc giao tiền lần nữa |
| Phiếu chi đã lập nhưng giao dịch bị từ chối | Kiểm tra tiền có thực sự rời quỹ hay vẫn còn tại quầy | Nếu chưa giao, hủy phiếu theo kiểm soát; nếu đã giao, không chỉ đổi trạng thái mà phải tra soát và xử lý sai lệch |

### 8.1. Nguyên tắc điều chỉnh

Không xóa giao dịch gốc hoặc sửa lịch sử để làm cho sổ quỹ khớp. Nếu đã ghi sổ sai, sử dụng bút toán đảo/điều chỉnh có tham chiếu giao dịch gốc, lý do, người lập và người duyệt. Nếu tiền đã rời quỹ nhưng chưa ghi sổ, ghi nhận bổ sung phải có bằng chứng giao tiền và xác nhận rằng giao dịch gốc chưa có bút toán tương ứng.

Nếu khách hàng nhận thừa tiền, ngân hàng phải xử lý theo quy trình sai lệch tiền mặt và căn cứ pháp lý/hợp đồng, không tự động trừ tiền từ tài khoản khác hoặc tạo số dư âm. Nếu khách hàng nhận thiếu, phải xác minh số tiền thực giao và giải quyết phần chênh lệch bằng nghiệp vụ được phê duyệt.

## 9. Đối soát cuối ca và cuối ngày

Đối soát giao dịch tiền mặt cần ghép nối ba nhóm bằng chứng: giao nhận tiền thực tế, sổ quỹ và sổ phụ/bút toán khách hàng. Với giao dịch đang ở trạng thái chưa hoàn tất, cần theo dõi riêng để tránh bỏ sót khi bàn giao ca hoặc chốt ngày.

| Nguồn đối chiếu | Nội dung cần khớp |
|---|---|
| Chứng từ/lệnh rút | Mã lệnh, tài khoản, số tiền yêu cầu, người lập, người duyệt và chữ ký/xác thực |
| Biên nhận giao tiền | Số tiền thực giao, đồng tiền, thời điểm, quầy, giao dịch viên và xác nhận khách hàng |
| Nhật ký quầy | Mã giao dịch, trạng thái từng bước, thao tác gửi lại, lỗi và người xử lý |
| Sổ quỹ giao dịch viên | Số dư đầu ca, các khoản thu/chi, phiếu chi và số dư cuối ca |
| Sổ phụ tài khoản khách hàng | Dòng ghi Nợ, số tiền, phí, ngày hạch toán và trạng thái |
| Sổ cái | Bút toán đối ứng tiền mặt, tiền gửi, phí và các tài khoản liên quan |
| Hệ thống kiểm soát/giám sát | Phê duyệt, hạn mức, nhật ký truy cập và bằng chứng xử lý ngoại lệ |

Cuối ca, mỗi giao dịch có tiền đã giao phải có kết quả ghi sổ hoặc hồ sơ ngoại lệ đang được một đơn vị chịu trách nhiệm. Giao dịch viên và kiểm soát viên cần xác nhận các khoản chưa rõ đã được bàn giao, không để trạng thái pending không có người theo dõi. Cuối ngày, đối chiếu tổng tiền mặt thực tế với số dư quỹ hệ thống và tổng bút toán tiền gửi/tiền mặt.

Các trường hợp cần đưa vào danh sách ngoại lệ:

- Có biên nhận giao tiền nhưng không có dòng ghi Nợ tài khoản.
- Có dòng ghi Nợ nhưng thiếu xác nhận khách hàng nhận tiền.
- Số tiền trên biên nhận khác số tiền trên sổ phụ hoặc phiếu chi.
- Giao dịch viên đã gửi lại lệnh nhưng có nhiều mã giao dịch/bút toán.
- Giao dịch đã hoàn tất trên core banking nhưng quầy vẫn giữ trạng thái pending.
- Giao dịch bị hủy nhưng tiền đã rời quỹ.
- Giao dịch đã ghi Nợ nhưng tiền vẫn nằm trong quỹ.
- Tổng tiền mặt thực tế không khớp sổ quỹ sau khi tính các giao dịch chưa hoàn tất.

Mỗi ngoại lệ phải có mã giao dịch, số tiền, quầy/giao dịch viên, trạng thái tiền mặt, trạng thái ghi sổ, nguyên nhân tạm thời, người/đơn vị phụ trách, thời hạn và bằng chứng đóng. Không chốt ngoại lệ chỉ dựa trên việc màn hình đã đổi trạng thái; phải xác nhận tiền và bút toán khớp.

## 10. Tải cao, độ trễ và tính đúng của tiền mặt

Trong giờ cao điểm, cuối tháng hoặc khi hệ thống core banking chậm, giao dịch viên có thể gặp nhiều giao dịch ở trạng thái pending. Áp lực phục vụ không được làm giảm kiểm soát giao tiền. Ngân hàng phải có quy tắc xử lý khi phản hồi chậm và bảo đảm mỗi lệnh chỉ tạo một lần chi tiền.

### 10.1. Đo độ trễ theo mốc

Theo dõi riêng:

- Thời gian tiếp nhận và xác thực yêu cầu rút.
- Thời gian kiểm tra số dư/hạn mức và phê duyệt.
- Thời gian chuẩn bị, kiểm đếm và xác nhận giao tiền.
- Thời gian ghi sổ và nhận phản hồi từ core banking.
- Thời gian cập nhật trạng thái tại màn hình quầy và phát hành biên nhận.
- Thời gian tra soát giao dịch pending và đóng ngoại lệ.

Chỉ tiêu p95/p99 và thời hạn tối đa cần được xác định theo kênh/quầy và loại giao dịch. Phản hồi “đã tiếp nhận” hoặc “đã chuẩn bị tiền” không được hiển thị như “đã giao tiền/đã ghi sổ”. Nếu hệ thống xử lý bất đồng bộ, quầy phải có mã tra cứu ổn định và trạng thái cho biết có được phép tiếp tục bước giao tiền hay không.

### 10.2. Tính đúng của số dư và quỹ khi nhiều giao dịch đồng thời

- Kiểm tra số dư khả dụng và chiếm dụng tiền phải tính đến các lệnh rút đang chờ trên cùng tài khoản.
- Không cho hai giao dịch viên cùng xử lý một lệnh như hai yêu cầu độc lập nếu dùng chung mã lệnh.
- Hai lệnh rút độc lập phải được kiểm tra riêng nhưng trên số dư khả dụng đã cập nhật; không sử dụng cùng một số dư cũ.
- Mỗi lần giao tiền phải có chứng từ và cập nhật số dư quỹ tương ứng; không để tiền mặt thực tế giảm mà sổ quỹ không có dấu vết.
- Nếu giao tiền trước khi ghi sổ, phải có cơ chế theo dõi ngoại lệ và thời hạn hoàn tất; không để giao dịch pending không người chịu trách nhiệm.
- Nếu ghi sổ trước khi giao tiền, phải có quy trình đảo/hoàn trả khi khách hàng không nhận tiền.
- Hạn mức giao dịch viên, hạn mức khách hàng và phê duyệt cấp hai phải được kiểm tra tại thời điểm thực hiện.

### 10.3. Xử lý timeout và kết quả chưa rõ

Khi timeout xảy ra, giao dịch viên dừng thao tác chi thêm và tra cứu mã lệnh hiện tại. Cần xác định tiền đã được giao chưa, bút toán đã được ghi chưa và quỹ đã được cập nhật chưa. Nếu cả ba chưa rõ, mở ngoại lệ và yêu cầu kiểm soát viên hỗ trợ; không tạo mã lệnh mới.

Nếu tiền đã giao, ưu tiên xác minh chứng từ và quỹ, sau đó tra cứu bút toán. Nếu bút toán đã có, đồng bộ trạng thái; nếu chưa có, xử lý ghi sổ bổ sung/ngoại lệ theo thẩm quyền. Nếu tiền chưa giao nhưng bút toán đã có, xử lý đảo/hoàn trả. Mọi thao tác retry cùng lệnh phải dùng lại định danh ban đầu.

## 11. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Khách hàng yêu cầu rút tiền, hồ sơ và số dư hợp lệ | Có mã lệnh; kiểm tra đúng tài khoản, quyền, hạn mức và số dư khả dụng trước khi giao tiền |
| AC-02 | Lệnh cần phê duyệt cấp hai nhưng chưa được duyệt | Không cho giao tiền; trạng thái chờ phê duyệt và người duyệt được lưu |
| AC-03 | Giao dịch viên đã chuẩn bị tiền nhưng khách hàng chưa nhận | Chưa ghi nhận là đã giao; tiền vẫn thuộc quỹ; xử lý hủy/tiếp tục theo quy tắc |
| AC-04 | Khách hàng nhận đủ tiền và bút toán ghi sổ thành công | Sổ phụ ghi Nợ đúng số tiền; sổ quỹ giảm đúng số tiền; giao dịch hoàn tất và có biên nhận |
| AC-05 | Khách hàng nhận tiền nhưng màn hình quầy timeout, bút toán đã ghi | Tra cứu cùng mã giao dịch trả kết quả đã ghi sổ; không giao thêm tiền hoặc ghi Nợ lần hai |
| AC-06 | Khách hàng nhận tiền nhưng bút toán chưa ghi | Tạo ngoại lệ; xác minh giao tiền và quỹ; ghi sổ bổ sung theo thẩm quyền với mã giao dịch gốc |
| AC-07 | Bút toán đã ghi Nợ nhưng khách hàng chưa nhận tiền | Xác minh tiền vẫn trong quỹ; thực hiện hủy/đảo/hoàn trả theo quy trình; không ghi nhận đã giao |
| AC-08 | Khách hàng chỉ nhận một phần tiền | Lưu số tiền thực giao; điều chỉnh phần chưa giao theo phê duyệt; số dư và quỹ phản ánh đúng phần thực tế |
| AC-09 | Giao tiền nhiều hơn số tiền được duyệt | Phát sinh ngoại lệ sai lệch quỹ; bảo toàn bằng chứng và xử lý thu hồi/điều chỉnh theo thẩm quyền |
| AC-10 | Phí rút tiền được thu cùng giao dịch | Tổng ghi Nợ khách hàng bằng tiền giao cộng phí; bút toán Nợ/Có cân bằng; biên nhận tách rõ tiền và phí |
| AC-11 | Cùng mã lệnh rút được gửi lại sau timeout | Trả trạng thái giao dịch gốc; tối đa một lần giao tiền và một lần ghi Nợ |
| AC-12 | Cùng mã idempotency nhưng thay số tiền/tài khoản | Phát hiện xung đột; không sửa lệnh gốc hoặc giao tiền theo nội dung mới |
| AC-13 | Khách hàng chủ động tạo hai lệnh rút độc lập cùng số tiền | Hai lệnh có mã riêng; kiểm tra số dư/hạn mức riêng; có thể giao hai lần nếu cả hai hợp lệ |
| AC-14 | Hai lệnh đồng thời cùng tài khoản có tổng tiền vượt số dư khả dụng | Không chấp nhận cả hai dựa trên cùng số dư cũ nếu không có hạn mức hợp lệ |
| AC-15 | Sổ quỹ giảm tiền nhưng sổ phụ chưa có bút toán | Tạo ngoại lệ liên kết mã lệnh, giao dịch viên, chứng từ và số tiền; không tự tạo phiếu chi lần hai |
| AC-16 | Sổ phụ ghi Nợ nhưng sổ quỹ chưa giảm và khách hàng chưa nhận | Điều tra trạng thái giao tiền; xử lý đảo/hoàn trả hoặc hoàn tất chi theo bằng chứng, không tự sửa số quỹ |
| AC-17 | Biên nhận và bút toán khác số tiền | Không đóng giao dịch; xác minh số tiền thực giao, phí và bút toán; điều chỉnh có tham chiếu |
| AC-18 | Giao dịch viên đạt hạn mức nhưng khách hàng vượt hạn mức rút | Từ chối/chuyển phê duyệt theo quy tắc khách hàng; không giao tiền chỉ vì quỹ đủ |
| AC-19 | Tài khoản bị phong tỏa/hạn chế ghi Nợ | Không giao tiền trong phạm vi bị cấm; lưu căn cứ và lý do từ chối |
| AC-20 | Đối soát cuối ca phát hiện giao dịch pending có tiền đã giao | Có người/đơn vị chịu trách nhiệm; hồ sơ ngoại lệ và bằng chứng bàn giao; không để mất dấu khi chốt ca |
| AC-21 | Đối soát phát hiện bút toán đã ghi nhưng màn hình quầy vẫn pending | Cập nhật trạng thái từ giao dịch gốc sau khi xác minh; không ghi Nợ hoặc chi tiền lần nữa |
| AC-22 | Nhiều giao dịch tiền mặt được xử lý đồng thời trong giờ cao điểm | Số dư quỹ, sổ phụ và trạng thái giao dịch nhất quán; không có giao tiền trùng do retry hoặc chi vượt số dư/hạn mức |

### Checklist dữ liệu cần có để tra soát

- Mã lệnh rút, mã giao dịch nội bộ và khóa idempotency.
- CIF, tài khoản nguồn, số dư sổ cái, số dư khả dụng và hạn mức tại thời điểm xử lý.
- Số tiền yêu cầu, số tiền thực giao, đồng tiền, phí và mệnh giá nếu cần tra soát.
- Chứng từ rút, xác thực khách hàng, người lập, người duyệt và thời điểm phê duyệt.
- Quầy, giao dịch viên, kiểm soát viên, mã ca và nhật ký thao tác.
- Xác nhận giao nhận tiền, phiếu chi và bằng chứng theo quy trình giám sát.
- Số dư quỹ đầu ca, các khoản thu/chi và số dư quỹ sau giao dịch.
- Trạng thái giao dịch, thời điểm gửi/nhận phản hồi và lịch sử retry.
- Sổ phụ khách hàng, bút toán Nợ/Có, tài khoản đối ứng và phí.
- Biên bản sai lệch, mã ngoại lệ, đơn vị phụ trách và bằng chứng đóng.

Khi các bằng chứng này liên kết được bằng cùng mã lệnh/giao dịch, ngân hàng có thể xác định khách hàng đã nhận tiền hay chưa, tài khoản đã bị ghi Nợ hay chưa, tiền mặt đã rời quỹ bao nhiêu và trạng thái nào còn phải xử lý. Giao dịch chỉ được kết thúc khi tiền thực tế, số dư khách hàng, sổ quỹ và bút toán đã khớp; việc gửi lại cùng lệnh không được tạo thêm lần chi tiền.
