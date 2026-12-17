# Hủy cấp phép và giải tỏa khoản giữ tiền

Trong giao dịch thẻ, ngân hàng phát hành có thể nhận yêu cầu cấp phép từ đơn vị chấp nhận thẻ trước khi giao dịch được quyết toán. Nếu cấp phép được chấp thuận, ngân hàng thường đặt một khoản giữ trên tài khoản hoặc hạn mức thẻ để dành khả năng thanh toán cho giao dịch đó. Khoản giữ làm giảm số dư khả dụng hoặc hạn mức khả dụng, nhưng **chưa đồng nghĩa với việc tài khoản đã bị ghi Nợ hoặc chủ thẻ đã phát sinh dư nợ cuối cùng**.

Khi người bán hủy giao dịch, gửi thông điệp đảo cấp phép, chỉ quyết toán một phần hoặc giao dịch hết thời hạn giữ, ngân hàng cần xử lý khoản giữ đúng theo trạng thái và dữ liệu đối chiếu. Hủy cấp phép (authorization reversal) là thông điệp/yêu cầu nghiệp vụ nhằm thông báo rằng toàn bộ hoặc một phần số tiền đã cấp phép sẽ không được sử dụng. Giải tỏa khoản giữ (hold release) là kết quả cập nhật số tiền còn bị dành riêng trên tài khoản/hạn mức. Hai khái niệm liên quan nhưng không phải lúc nào cũng xảy ra đồng thời: ngân hàng có thể nhận thông điệp đảo nhưng cần xác minh/đối chiếu trước khi giải tỏa; hoặc khoản giữ tự hết hạn theo chính sách dù không nhận được thông điệp đảo.

Ngân hàng phải phân biệt yêu cầu cấp phép, khoản giữ, thông điệp hủy/đảo, dữ liệu quyết toán (clearing/presentment) và bút toán ghi sổ cuối cùng. Không ghi Nợ tài khoản chỉ vì đã cấp phép; không giải tỏa khoản giữ chỉ vì khách hàng nói đã hủy tại cửa hàng; và không tạo một giao dịch tài chính mới khi người bán hoặc hệ thống gửi lại cùng thông điệp hủy.

## 1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa nghiệp vụ | Tác động chính |
|---|---|---|
| Cấp phép (authorization) | Ngân hàng phát hành kiểm tra điều kiện và trả lời chấp thuận/từ chối yêu cầu thanh toán thẻ | Nếu chấp thuận, có thể tạo khoản giữ trên số dư/hạn mức khả dụng |
| Mã cấp phép (authorization code) | Mã tham chiếu cho lần cấp phép được chấp thuận | Dùng liên kết thông điệp đảo và dữ liệu quyết toán với lần cấp phép gốc |
| Khoản giữ (authorization hold/reservation) | Phần tiền/hạn mức được dành riêng cho giao dịch đã cấp phép | Giảm số dư khả dụng hoặc hạn mức khả dụng; thường chưa làm đổi số dư sổ cái/dư nợ đã ghi sổ |
| Hủy giao dịch tại điểm bán (void/cancel) | Người bán hủy thao tác bán hàng theo quy trình của đơn vị chấp nhận thẻ | Có thể dẫn đến thông điệp đảo cấp phép; bản thân thao tác tại quầy chưa chứng minh ngân hàng đã nhận và xử lý thông điệp |
| Đảo cấp phép (authorization reversal) | Thông điệp từ bên chấp nhận thẻ/đơn vị thanh toán yêu cầu hủy toàn bộ hoặc giảm một phần khoản cấp phép | Có thể giải tỏa toàn bộ hoặc phần khoản giữ tương ứng sau khi xác minh và xử lý |
| Giải tỏa khoản giữ (hold release) | Giảm hoặc xóa số tiền đang được dành riêng | Tăng lại số dư khả dụng/hạn mức khả dụng; không phải bút toán hoàn tiền nếu chưa có ghi Nợ |
| Quyết toán/ghi nhận giao dịch (clearing/presentment) | Dữ liệu giao dịch cuối cùng được gửi để yêu cầu thanh toán | Tạo căn cứ ghi sổ khoản mua hàng/chi tiêu và tất toán khoản giữ tương ứng |
| Hoàn tiền (refund) | Người bán hoàn lại tiền cho giao dịch đã được ghi sổ | Tạo giao dịch hoàn riêng, làm tăng lại tiền gửi hoặc giảm dư nợ thẻ theo quy tắc |
| Tranh chấp/chargeback | Chủ thẻ/ngân hàng yêu cầu xử lý giao dịch đã ghi sổ theo quy trình tranh chấp | Có thể tạo khoản điều chỉnh/hoàn tạm thời hoặc cuối cùng; không phải hủy cấp phép |

### 1.1. Cấp phép không phải ghi sổ

Ví dụ chủ thẻ ghi nợ thanh toán 2.000.000 đồng tại cửa hàng. Ngân hàng chấp thuận cấp phép và giữ 2.000.000 đồng. Nếu số dư sổ cái trước giao dịch là 10.000.000 đồng, số dư sổ cái có thể vẫn là 10.000.000 đồng trong khi số dư khả dụng giảm còn 8.000.000 đồng. Khi dữ liệu quyết toán hợp lệ đến, ngân hàng mới ghi Nợ tài khoản tiền gửi theo số tiền quyết toán và xử lý khoản giữ.

Với thẻ tín dụng, cấp phép thường làm giảm hạn mức khả dụng, trong khi dư nợ đã ghi sổ chưa tăng cho đến khi giao dịch được ghi nhận theo quy trình. Không mô tả khoản giữ là “đã trừ tiền” nếu hệ thống mới chỉ dành riêng hạn mức.

### 1.2. Hủy giao dịch tại người bán không đồng nghĩa đã giải tỏa

Người bán có thể nhấn hủy trên máy POS hoặc hệ thống bán hàng. Thao tác đó cần được chuyển thành thông điệp đảo cấp phép phù hợp và được gửi đến đúng ngân hàng/đối tác. Nếu thông điệp chưa được gửi, bị lỗi hoặc chưa được ghép với lần cấp phép gốc, khoản giữ có thể vẫn còn hiệu lực.

Chủ thẻ cần được thông tin rằng thời điểm giải tỏa phụ thuộc việc ngân hàng nhận được dữ liệu hủy hợp lệ hoặc đến hạn giải tỏa theo chính sách. Ngân hàng không nên cam kết khoản giữ biến mất ngay tại thời điểm cửa hàng bấm hủy nếu chưa có xác nhận xử lý.

### 1.3. Hủy cấp phép khác hoàn tiền và chargeback

Nếu giao dịch chưa được ghi sổ, hủy cấp phép chủ yếu xử lý khoản giữ. Nếu giao dịch đã được ghi sổ, người bán cần gửi giao dịch hoàn tiền hoặc xử lý theo cơ chế điều chỉnh phù hợp. Chủ thẻ khiếu nại giao dịch đã ghi sổ là một quy trình tranh chấp riêng. Không dùng thông điệp đảo cấp phép để xóa một bút toán đã quyết toán.

## 2. Vòng đời cấp phép và khoản giữ

Vòng đời có thể khác nhau giữa giao dịch trực tuyến, giao dịch không tiếp xúc, giao dịch thương mại điện tử, giao dịch ngoại tuyến và các loại thẻ. Mô hình dưới đây mô tả các mốc nghiệp vụ phổ biến.

```mermaid
flowchart TD
    A[Người bán gửi yêu cầu cấp phép] --> B[Ngân hàng phát hành kiểm tra thẻ, tài khoản, hạn mức và rủi ro]
    B --> C{Kết quả cấp phép}
    C -- Từ chối --> D[Trả kết quả từ chối, không tạo khoản giữ được chấp thuận]
    C -- Chấp thuận --> E[Tạo khoản giữ gắn với mã cấp phép]
    E --> F{Diễn biến tiếp theo}
    F -- Người bán hoàn tất giao dịch --> G[Nhận dữ liệu clearing/presentment]
    F -- Người bán hủy toàn bộ --> H[Nhận reversal toàn phần]
    F -- Người bán giảm số tiền --> I[Nhận reversal một phần hoặc dữ liệu hoàn tất thấp hơn]
    F -- Không có thông điệp --> J[Theo dõi đến thời hạn giữ/đối soát]
    G --> K[Đối chiếu và ghi sổ số tiền quyết toán]
    K --> L[Giải tỏa phần giữ còn dư/tất toán khoản giữ]
    H --> M[Đối chiếu reversal với khoản cấp phép]
    M --> N[Giải tỏa khoản giữ theo số tiền hợp lệ]
    I --> O[Đối chiếu phần sử dụng và phần không sử dụng]
    O --> P[Giữ phần đã dùng, giải tỏa phần còn lại]
    J --> Q{Đã có clearing hoặc reversal hợp lệ?}
    Q -- Có --> K
    Q -- Chưa --> R[Áp dụng quy tắc hết hạn và xử lý late presentment]
```

### 2.1. Dữ liệu cấp phép cần lưu

Hồ sơ cấp phép cần có tối thiểu các dữ liệu nghiệp vụ sau, tùy phương thức và dữ liệu đối tác cung cấp:

- Mã giao dịch nội bộ và mã tham chiếu của lần cấp phép.
- Mã cấp phép, mã thiết bị/đơn vị chấp nhận thẻ và thông tin điểm bán.
- Số tiền, đồng tiền, thời điểm, loại giao dịch và kênh (POS, thương mại điện tử, ATM, giao dịch không tiếp xúc...).
- Tài khoản thẻ/khách hàng liên quan và loại thẻ (ghi nợ, tín dụng, trả trước).
- Kết quả cấp phép, mã phản hồi và lý do từ chối nếu có.
- Số tiền được cấp phép, số tiền đang giữ, phần đã sử dụng và phần đã giải tỏa.
- Tham chiếu đến thông điệp đảo, dữ liệu clearing/presentment, hoàn tiền hoặc tra soát liên quan.
- Ngày giờ hiệu lực, ngày giá trị, trạng thái và lịch sử thay đổi.

Các mã như STAN, RRN, ARN, mã thiết bị hoặc mã tham chiếu mạng thẻ có thể hỗ trợ ghép nối nếu phương thức cung cấp. Không phải giao dịch nào cũng có đầy đủ mọi mã. Ngân hàng phải giữ các định danh nhận được và có quy tắc ghép phù hợp với từng mạng/kênh.

### 2.2. Hồ sơ khoản giữ

Khoản giữ cần được quản lý riêng với giao dịch cấp phép để có thể theo dõi nhiều lần cấp phép trên cùng thẻ và nhiều điều chỉnh của cùng một giao dịch. Hồ sơ nên có:

- Mã khoản giữ và mã cấp phép gốc.
- Số tiền giữ ban đầu, số tiền đã giải tỏa, số tiền đã chuyển thành ghi sổ và số còn giữ.
- Tài khoản/hạn mức chịu ảnh hưởng.
- Thời điểm tạo, thời hạn dự kiến, thời điểm gia hạn nếu có và căn cứ gia hạn.
- Trạng thái khoản giữ: đang hiệu lực, giải tỏa một phần, đã giải tỏa, đã tất toán hoặc hết hạn.
- Lý do và tham chiếu của từng lần điều chỉnh/giải tỏa.

Một khoản giữ đã được tất toán không được mở lại chỉ vì thông điệp cũ được gửi lại. Nếu có giao dịch mới, phải có mã cấp phép/lệnh mới và căn cứ chấp thuận riêng.

## 3. Khi nào cần hủy cấp phép và giải tỏa khoản giữ?

Các tình huống thường gặp gồm người bán hủy bán hàng, khách hàng hủy đặt chỗ, giao dịch bị từ chối ở bước hoàn tất, người bán chỉ sử dụng một phần số tiền đã cấp phép hoặc giao dịch không tiếp tục sau thời gian chờ. Mỗi tình huống cần xác định khoản tiền nào chưa được sử dụng và trạng thái quyết toán.

| Tình huống | Dữ liệu cần có | Xử lý khoản giữ |
|---|---|---|
| Người bán hủy toàn bộ trước khi quyết toán | Thông điệp reversal khớp mã cấp phép và số tiền | Giải tỏa toàn bộ phần còn giữ sau khi reversal hợp lệ được xử lý |
| Người bán hủy một phần | Reversal một phần hoặc chỉ thị giảm số tiền có tham chiếu gốc | Giải tỏa phần không còn được sử dụng; giữ phần còn hiệu lực |
| Giao dịch hoàn tất với số tiền thấp hơn cấp phép | Dữ liệu clearing hợp lệ và số tiền cuối | Ghi sổ số tiền cuối; giải tỏa phần chênh lệch chưa sử dụng |
| Giao dịch hoàn tất đúng số tiền cấp phép | Dữ liệu clearing khớp | Ghi sổ và tất toán khoản giữ; không giữ thêm toàn bộ khoản cũ |
| Giao dịch bị từ chối sau một bước cấp phép trước đó | Mã giao dịch và trạng thái từng lần cấp phép | Đảo/giải tỏa khoản giữ tương ứng; không ảnh hưởng các khoản giữ khác trên thẻ |
| Người bán gửi reversal nhưng thông điệp lỗi/không khớp | Tham chiếu gốc, mã lỗi và nội dung reversal | Chưa giải tỏa tự động theo thông điệp lỗi; đưa vào tra soát hoặc chờ quy tắc hết hạn |
| Không nhận được clearing hoặc reversal trong thời hạn | Hồ sơ cấp phép và chính sách thời hạn giữ | Theo dõi hết hạn; giải tỏa theo chính sách khi đủ điều kiện, vẫn lưu khả năng xử lý presentment đến muộn |
| Giao dịch đặt cọc/thuê xe/khách sạn kết thúc | Xác nhận hoàn tất, số tiền thực tế và reversal phần dư | Giải tỏa phần đặt cọc không sử dụng; ghi sổ phần được quyết toán |
| Giao dịch ATM bị hủy hoặc không nhả tiền | Kết quả thiết bị, nhật ký ATM và đối soát tiền mặt | Xác minh tiền có thực sự được xuất hay không trước khi giải tỏa/hoàn tiền |

### 3.1. Hủy toàn bộ

Nếu người bán xác nhận hủy giao dịch trước khi gửi dữ liệu quyết toán, họ có thể gửi reversal toàn phần tham chiếu đến lần cấp phép. Khi ngân hàng xác minh đúng giao dịch, đúng số tiền và đúng trạng thái, khoản giữ được giải tỏa toàn bộ phần còn hiệu lực.

Ví dụ khoản cấp phép 3.000.000 đồng, chưa có clearing. Reversal hợp lệ 3.000.000 đồng làm số tiền giữ còn lại về 0. Với thẻ ghi nợ, số dư khả dụng tăng lại 3.000.000 đồng; số dư sổ cái không có bút toán hoàn tiền nếu trước đó chưa ghi Nợ. Với thẻ tín dụng, hạn mức khả dụng tăng lại tương ứng; dư nợ đã ghi sổ không thay đổi.

### 3.2. Hủy một phần

Nếu khoản cấp phép là 3.000.000 đồng nhưng người bán xác nhận chỉ tiếp tục giao dịch 2.200.000 đồng, phần 800.000 đồng còn lại có thể được giải tỏa bằng reversal một phần hoặc theo dữ liệu hoàn tất và quy tắc của mạng thẻ.

Ngân hàng cần xác định phần đã sử dụng và phần còn giữ. Không giải tỏa 3.000.000 đồng rồi tiếp tục ghi sổ 2.200.000 đồng như hai khoản độc lập nếu giao dịch thực tế là một giao dịch đã được cấp phép và giảm số tiền. Cũng không giữ toàn bộ 3.000.000 đồng sau khi đã xác nhận 800.000 đồng không còn cần thiết.

### 3.3. Người bán không gửi reversal

Nếu giao dịch không tiếp tục nhưng người bán không gửi reversal, khoản giữ có thể tồn tại đến thời hạn tự hết hiệu lực theo chính sách sản phẩm/mạng thẻ. Ngân hàng cần có quy tắc theo loại giao dịch, kênh và rủi ro; không áp dụng một thời hạn duy nhất cho mọi loại thẻ và mọi quốc gia.

Hết thời hạn giữ không xóa hồ sơ cấp phép và không chứng minh giao dịch không thể được present sau đó. Nếu clearing hợp lệ đến muộn, ngân hàng phải xử lý theo quy tắc mạng thẻ, thỏa thuận và chính sách sản phẩm, đồng thời giải thích cho khách hàng nếu số dư khả dụng đã được giải tỏa trước đó.

### 3.4. Giao dịch có nhiều lần cấp phép

Một giao dịch tại khách sạn, thuê xe hoặc dịch vụ có thể có cấp phép ban đầu và cấp phép bổ sung khi giá trị tăng. Mỗi lần cấp phép cần được nhận diện riêng hoặc liên kết trong cùng hồ sơ theo quy tắc. Reversal của một lần cấp phép không được giải tỏa khoản giữ của lần khác.

Nếu người bán gửi cấp phép bổ sung (incremental authorization), ngân hàng kiểm tra hạn mức và tạo phần giữ bổ sung theo chính sách. Khi giao dịch kết thúc, dữ liệu clearing và các reversal phải được phân bổ đúng giữa các lần cấp phép; tránh giữ trùng tổng số tiền hoặc giải tỏa vượt phần chưa sử dụng.

## 4. Quy tắc ghép reversal với khoản cấp phép gốc

Thông điệp hủy/đảo phải được liên kết với đúng lần cấp phép. Nếu ghép nhầm, ngân hàng có thể giải tỏa tiền của giao dịch khác hoặc giữ tiền không cần thiết.

| Tiêu chí | Quy tắc kiểm tra |
|---|---|
| Mã cấp phép/tham chiếu gốc | Khớp lần cấp phép được chấp thuận |
| Đơn vị chấp nhận thẻ | Khớp merchant/đơn vị xử lý theo dữ liệu phương thức |
| Thẻ/tài khoản | Khớp thẻ được dùng; dùng định danh/token phù hợp, không dựa vào số tiền đơn lẻ |
| Số tiền và đồng tiền | Không vượt số tiền được cấp phép còn hiệu lực; xử lý khác biệt theo quy tắc mạng thẻ |
| Loại reversal | Xác định đảo toàn phần hay một phần |
| Thời điểm | Nằm trong cửa sổ xử lý hoặc được chấp nhận theo quy tắc áp dụng |
| Trạng thái gốc | Kiểm tra đã clearing, đã reversal, đã hết hạn hay đang có yêu cầu khác |
| Bản gửi lại | Nhận diện cùng thông điệp/reversal để không giải tỏa hai lần |

### 4.1. Số tiền reversal không được vượt phần còn hiệu lực

Giả sử khoản cấp phép 5.000.000 đồng, đã có reversal hợp lệ 1.000.000 đồng và đã được ghi sổ/clearing 3.000.000 đồng. Phần còn giữ tối đa theo mô hình đơn giản là 1.000.000 đồng. Một reversal mới 2.000.000 đồng không thể được áp dụng toàn bộ cho phần giữ còn lại; phải kiểm tra phần đã sử dụng, trạng thái clearing và quy tắc của mạng thẻ. Phần vượt phải được đưa vào ngoại lệ, không làm số dư khả dụng tăng sai.

### 4.2. Reversal đến sau clearing

Nếu giao dịch đã được ghi sổ, thông điệp reversal của cấp phép không được dùng để đảo bút toán clearing. Nếu người bán muốn trả tiền, phải gửi refund/credit transaction theo phương thức. Nếu thông điệp reversal đến sau khi khoản giữ đã được tất toán, ngân hàng xác định nó là thông điệp không còn tác động số dư hoặc xử lý theo quy tắc đối tác; không tạo thêm khoản giải tỏa.

### 4.3. Reversal trùng lặp

Người bán hoặc bên xử lý có thể truyền lại cùng thông điệp do không nhận phản hồi. Nếu mã tham chiếu, nội dung và số tiền giống với reversal đã xử lý, ngân hàng trả kết quả cũ và không tăng số dư khả dụng lần nữa. Nếu cùng mã nhưng số tiền hoặc loại reversal khác, phải ghi nhận xung đột và tra soát.

## 5. Tác động đến số dư khả dụng và hạn mức thẻ

Khoản giữ tác động khác nhau tùy loại thẻ. Với thẻ ghi nợ/trả trước, khoản giữ thường làm giảm số dư khả dụng gắn với tài khoản nguồn. Với thẻ tín dụng, khoản giữ làm giảm hạn mức khả dụng; dư nợ chỉ thay đổi khi giao dịch được ghi sổ. Ngân hàng phải hiển thị đúng loại số dư bị ảnh hưởng.

### 5.1. Thẻ ghi nợ

Ví dụ tài khoản có số dư sổ cái 10.000.000 đồng và số dư khả dụng 10.000.000 đồng. Giao dịch thẻ được cấp phép 2.000.000 đồng:

| Thành phần | Trước cấp phép | Sau cấp phép |
|---|---:|---:|
| Số dư sổ cái | 10.000.000 | 10.000.000 |
| Khoản giữ thẻ | 0 | 2.000.000 |
| Số dư khả dụng | 10.000.000 | 8.000.000 |

Nếu reversal toàn phần được xử lý trước clearing, khoản giữ về 0 và số dư khả dụng tăng lại 2.000.000 đồng. Số dư sổ cái vẫn là 10.000.000 đồng vì chưa có giao dịch mua hàng được ghi Nợ.

### 5.2. Thẻ tín dụng

Ví dụ hạn mức thẻ 50.000.000 đồng, dư nợ đã ghi sổ 12.000.000 đồng, các khoản giữ khác bằng 3.000.000 đồng. Hạn mức khả dụng trước giao dịch là 35.000.000 đồng. Một giao dịch mới được cấp phép 5.000.000 đồng:

| Thành phần | Trước cấp phép | Sau cấp phép |
|---|---:|---:|
| Hạn mức thẻ | 50.000.000 | 50.000.000 |
| Dư nợ đã ghi sổ | 12.000.000 | 12.000.000 |
| Các khoản giữ khác | 3.000.000 | 3.000.000 |
| Khoản giữ giao dịch mới | 0 | 5.000.000 |
| Hạn mức khả dụng | 35.000.000 | 30.000.000 |

Nếu giao dịch bị hủy và reversal hợp lệ 5.000.000 đồng được xử lý, hạn mức khả dụng tăng lại 5.000.000 đồng; dư nợ đã ghi sổ không thay đổi. Nếu giao dịch đã được ghi sổ, việc hoàn tiền sẽ giảm dư nợ theo quy trình refund, không phải chỉ giải tỏa khoản giữ.

### 5.3. Giải tỏa một phần sau khi quyết toán

Thẻ ghi nợ có số dư sổ cái 8.000.000 đồng. Khoản cấp phép 3.000.000 đồng làm số dư khả dụng còn 5.000.000 đồng. Clearing đến với số tiền 2.200.000 đồng. Ngân hàng ghi Nợ 2.200.000 đồng và giải tỏa 800.000 đồng còn lại:

| Thành phần | Trước clearing | Sau clearing |
|---|---:|---:|
| Số dư sổ cái | 8.000.000 | 5.800.000 |
| Khoản giữ của giao dịch | 3.000.000 | 0 |
| Số dư khả dụng (giả định không có khoản giữ khác) | 5.000.000 | 5.800.000 |

Số dư khả dụng sau giao dịch tăng 800.000 đồng so với mức ngay sau cấp phép vì phần giữ chưa sử dụng được giải tỏa; số dư sổ cái giảm đúng số tiền clearing 2.200.000 đồng.

### 5.4. Không giải tỏa vượt số tiền giữ

Số tiền giải tỏa phải bị giới hạn bởi số tiền còn đang giữ của đúng giao dịch. Không để hai tiến trình đồng thời xử lý cùng reversal làm số dư khả dụng tăng gấp đôi. Nếu giao dịch có nhiều lần cấp phép, phải phân bổ số tiền clearing/reversal theo từng mã cấp phép và phần còn lại.

### 5.5. Phong tỏa tài khoản và khoản giữ thẻ

Khoản giữ thẻ và phong tỏa tài khoản là hai loại hạn chế khác nhau. Reversal của một giao dịch thẻ chỉ giải tỏa phần giữ liên quan; không tự gỡ phong tỏa pháp lý hoặc hạn chế khác trên tài khoản. Số dư khả dụng cuối cùng phải tính cả các khoản giữ khác và quyết định hạn chế đang còn hiệu lực.

## 6. Bút toán và cách ghi nhận kế toán

Thông thường, cấp phép chỉ tạo khoản giữ/memo reservation và không ghi sổ giao dịch mua hàng. Khi clearing hợp lệ đến, ngân hàng ghi nhận giao dịch tài chính. Reversal trước clearing chủ yếu điều chỉnh khoản giữ; refund sau clearing tạo bút toán hoàn riêng.

Các ví dụ sau minh họa nguyên tắc. Sơ đồ tài khoản thực tế phụ thuộc ngân hàng phát hành, loại thẻ, tài khoản thanh toán với mạng thẻ và quy tắc kế toán áp dụng.

### 6.1. Cấp phép thẻ ghi nợ

Chủ thẻ ghi nợ có số dư 10.000.000 đồng, được cấp phép 2.000.000 đồng. Ngân hàng ghi nhận khoản giữ ở sổ theo dõi/memo:

| Sổ theo dõi | Giá trị |
|---|---:|
| Khoản giữ được tạo | 2.000.000 |
| Số dư sổ cái tiền gửi | Không đổi |
| Số dư khả dụng | Giảm 2.000.000 |

Không ghi bút toán Nợ tiền gửi/Có clearing chỉ vì cấp phép thành công nếu mô hình sản phẩm quy định ghi sổ tại clearing.

### 6.2. Reversal trước clearing

Người bán hủy toàn bộ giao dịch 2.000.000 đồng và reversal hợp lệ được xử lý. Ngân hàng giảm khoản giữ từ 2.000.000 về 0. Không có bút toán hoàn tiền vào tiền gửi nếu chưa ghi Nợ trước đó; chỉ có thay đổi số dư khả dụng và nhật ký khoản giữ.

### 6.3. Clearing thẻ ghi nợ

Giao dịch 2.000.000 đồng được quyết toán. Bút toán minh họa tại ngân hàng phát hành:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng/chủ thẻ | 2.000.000 |  |
| Phải trả thanh toán thẻ/clearing |  | 2.000.000 |
| **Tổng** | **2.000.000** | **2.000.000** |

Khoản giữ 2.000.000 đồng được tất toán/đối chiếu với bút toán clearing. Không vừa giữ nguyên khoản giữ vừa giảm thêm số dư khả dụng sau khi đã ghi Nợ, vì sẽ làm khách hàng bị trừ hai lần.

### 6.4. Clearing thẻ tín dụng

Khi giao dịch mua hàng 2.000.000 đồng được ghi sổ trên thẻ tín dụng, ngân hàng phát hành ghi nhận khoản phải thu chủ thẻ và nghĩa vụ thanh toán mạng thẻ theo sơ đồ tài khoản. Bút toán minh họa:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải thu chủ thẻ/thẻ tín dụng | 2.000.000 |  |
| Phải trả thanh toán thẻ/clearing |  | 2.000.000 |
| **Tổng** | **2.000.000** | **2.000.000** |

Khoản giữ cấp phép được tất toán khi giao dịch được ghi sổ; dư nợ đã ghi sổ tăng 2.000.000 đồng. Hạn mức khả dụng được tính lại theo dư nợ và các khoản giữ còn hiệu lực khác.

### 6.5. Refund sau khi giao dịch đã ghi sổ

Nếu người bán hoàn 500.000 đồng sau khi giao dịch 2.000.000 đồng đã ghi sổ, đây là giao dịch refund riêng. Với thẻ tín dụng, bút toán minh họa là Nợ khoản phải trả clearing/hoàn tiền 500.000 đồng, Có phải thu chủ thẻ 500.000 đồng; dư nợ giảm theo số tiền hoàn được ghi sổ. Với thẻ ghi nợ, ngân hàng ghi Có tiền gửi khách hàng khi nhận và xác nhận khoản hoàn theo quy trình. Không xử lý refund như reversal của khoản giữ đã tất toán.

## 7. Thời hạn giữ và giải tỏa tự động

Thời hạn giữ phụ thuộc loại giao dịch, mạng thẻ, kênh, quốc gia, rủi ro và điều khoản sản phẩm. Ví dụ giao dịch mua hàng thông thường, giao dịch ATM, khách sạn, thuê xe, trạm nhiên liệu hoặc giao dịch ngoại tuyến có thể có quy tắc thời hạn khác nhau. Ngân hàng cần cấu hình theo quy tắc được áp dụng và công bố phù hợp; không lấy một số ngày cố định áp dụng cho mọi giao dịch.

### 7.1. Hết hạn khoản giữ

Khi không có clearing hoặc reversal trong thời hạn quy định, ngân hàng có thể tự giải tỏa khoản giữ để trả lại số dư/hạn mức khả dụng. Hồ sơ vẫn phải giữ thông tin cấp phép, số tiền, ngày hết hạn và lý do giải tỏa. Hết hạn giữ không phải là xóa giao dịch gốc và không bảo đảm không có presentment đến muộn.

### 7.2. Clearing đến sau khi đã giải tỏa

Nếu clearing hợp lệ đến sau khi khoản giữ đã hết hạn, ngân hàng xử lý theo quy tắc mạng thẻ và thỏa thuận sản phẩm. Có thể phát sinh ghi Nợ tài khoản ghi nợ hoặc tăng dư nợ thẻ tín dụng dù khoản giữ trước đó đã được giải tỏa. Nếu số dư khả dụng không đủ, áp dụng quy tắc xử lý giao dịch thẻ, hạn mức, thấu chi hoặc số dư âm được phép; không tự ý bỏ qua clearing hợp lệ và cũng không tạo ghi Nợ vượt quyền.

Chủ thẻ cần được giải thích rằng việc giải tỏa khoản giữ trước hạn không đồng nghĩa ngân hàng xác nhận người bán không còn quyền gửi giao dịch quyết toán. Ngân hàng cần theo dõi tỷ lệ presentment đến muộn và xử lý khiếu nại theo chứng từ.

### 7.3. Gia hạn khoản giữ

Gia hạn chỉ được thực hiện khi có căn cứ từ giao dịch, mạng thẻ, loại hình dịch vụ và chính sách sản phẩm. Hồ sơ phải lưu thời điểm, số tiền, lý do, nguồn yêu cầu và thời hạn mới. Không gia hạn tự động vô hạn hoặc giữ tiền chỉ vì người bán chưa gửi chứng từ mà không có căn cứ.

### 7.4. Giao dịch đặt cọc và số tiền hoàn tất khác dự kiến

Khách sạn/thuê xe có thể cấp phép một khoản đặt cọc lớn hơn số tiền cuối cùng. Khi khách trả phòng/trả xe, người bán gửi số tiền hoàn tất và reversal phần dư. Ngân hàng cần kiểm tra liên kết giữa cấp phép ban đầu, các lần cấp phép bổ sung, số tiền clearing và reversal. Nếu số tiền cuối lớn hơn cấp phép, xử lý theo quy tắc incremental authorization/late presentment và hạn mức; không giải tỏa toàn bộ khoản giữ rồi ghi nhận như thể không có giao dịch.

## 8. Trường hợp đặc thù theo kênh và loại giao dịch

### 8.1. POS tại cửa hàng

Khi nhân viên hủy giao dịch trên POS, thiết bị hoặc hệ thống chấp nhận thẻ cần gửi thông điệp hủy/đảo theo quy trình. Nếu khách hàng thấy giao dịch “đang chờ”, ngân hàng kiểm tra mã cấp phép và trạng thái reversal. Nếu giao dịch đã được quyết toán, cửa hàng cần thực hiện refund thay vì chỉ gửi reversal.

### 8.2. Thương mại điện tử

Giao dịch trực tuyến có thể được cấp phép khi đặt hàng và chỉ quyết toán khi giao hàng. Nếu đơn hàng bị hủy trước khi giao, người bán cần gửi reversal hoặc xử lý theo cơ chế của đơn vị thanh toán. Với đơn giao nhiều đợt, số tiền quyết toán có thể thấp hơn khoản cấp phép; phần dư phải được giải tỏa theo dữ liệu và quy tắc.

### 8.3. ATM không nhả tiền hoặc giao dịch rút tiền bị gián đoạn

Nếu ATM đã gửi yêu cầu cấp phép nhưng không nhả tiền, cần đối chiếu nhật ký thiết bị, số tiền thực tế xuất quỹ, trạng thái reversal và bút toán. Không giải tỏa chỉ dựa trên phản ánh nếu dữ liệu thiết bị cho thấy tiền đã được xuất; cũng không giữ tiền vô thời hạn khi có bằng chứng ATM không chi tiền. Nếu đã ghi Nợ, xử lý điều chỉnh/hoàn theo kết quả đối soát ATM chứ không coi đơn thuần là hủy cấp phép.

### 8.4. Giao dịch ngoại tuyến

Một số giao dịch ngoại tuyến hoặc giao dịch được chấp nhận theo cơ chế rủi ro có thể không có khoản giữ trực tuyến tại thời điểm mua. Khi dữ liệu clearing đến, ngân hàng xử lý theo quy tắc mạng thẻ và sản phẩm. Không giả định luôn có một authorization hold để reversal giải tỏa.

### 8.5. Giao dịch ngoại tệ

Khoản giữ có thể được quy đổi tạm thời sang đồng tiền tài khoản theo tỷ giá/biên độ của thời điểm cấp phép. Số tiền clearing có thể khác do tỷ giá tại thời điểm quyết toán. Ngân hàng phải phân biệt chênh lệch tỷ giá với phần giữ chưa sử dụng và phí. Khi giải tỏa, chỉ giải tỏa đúng khoản giữ đã quy đổi; khi ghi sổ, dùng tỷ giá và ngày giá trị theo quy tắc. Không coi toàn bộ chênh lệch giữa hai đồng tiền là lỗi reversal.

## 9. Ngoại lệ và cách xử lý

| Ngoại lệ | Rủi ro | Hướng xử lý |
|---|---|---|
| Người bán báo đã hủy nhưng ngân hàng chưa nhận reversal | Khoản giữ còn hiệu lực dù khách hàng nghĩ đã hủy | Tra cứu bên chấp nhận thẻ; cung cấp mã tham chiếu; theo dõi đến khi nhận reversal hoặc hết hạn theo chính sách |
| Reversal thiếu mã tham chiếu gốc | Giải tỏa nhầm khoản giữ | Đưa vào ngoại lệ, ghép theo dữ liệu hỗ trợ và yêu cầu đối tác xác minh |
| Reversal có số tiền lớn hơn phần còn giữ | Tăng số dư khả dụng vượt nghĩa vụ | Chỉ xử lý phần hợp lệ; phần vượt tra soát, không ghi nhận giải tỏa âm |
| Reversal bị gửi lặp | Giải tỏa hai lần | Nhận diện cùng thông điệp/mã tham chiếu; trả kết quả cũ và không thay đổi số dư lần hai |
| Cùng mã reversal nhưng số tiền khác | Ghi đè sai kết quả cũ | Phát hiện xung đột nội dung, giữ hồ sơ và tra soát đối tác |
| Clearing đến trước reversal | Giải tỏa nhầm giao dịch đã ghi sổ | Xử lý clearing, tất toán khoản giữ và coi reversal sau đó theo quy tắc; không tạo refund giả |
| Reversal đến sau clearing | Đảo sai bút toán mua hàng | Không dùng reversal để xóa clearing; yêu cầu refund/điều chỉnh theo phương thức |
| Clearing đến sau khi hold hết hạn | Khách hàng thấy tiền khả dụng rồi bị ghi Nợ sau đó | Xử lý presentment theo quy tắc; giải thích mốc hết hạn giữ và mốc quyết toán |
| Giao dịch có nhiều lần cấp phép | Giải tỏa khoản giữ của lần cấp phép khác | Phân bổ theo mã cấp phép và số tiền còn hiệu lực từng lần |
| Số tiền cuối thấp hơn số tiền cấp phép | Giữ thừa tiền của chủ thẻ | Ghi sổ số tiền clearing và giải tỏa phần chênh lệch chưa dùng |
| Số tiền cuối cao hơn số tiền cấp phép | Thiếu hạn mức hoặc ghi Nợ vượt khả năng | Kiểm tra incremental authorization, quy tắc mạng và chính sách hạn mức; xử lý ngoại lệ có căn cứ |
| ATM không nhả tiền nhưng đã cấp phép | Chủ thẻ bị giảm khả dụng | Đối chiếu nhật ký ATM, số tiền thực xuất và trạng thái reversal/điều chỉnh |
| ATM đã nhả tiền nhưng chủ thẻ báo không nhận | Hoàn tiền sai dù tiền đã xuất | Kiểm tra nhật ký thiết bị, camera/chứng từ theo quy trình và đối soát quỹ trước quyết định |
| Tài khoản bị phong tỏa ngoài khoản giữ thẻ | Giải tỏa nhầm hạn chế khác | Chỉ giải tỏa đúng khoản giữ cấp phép; giữ nguyên phong tỏa có căn cứ |
| Khoản giữ tự hết hạn nhưng clearing vẫn có thể đến | Khách hàng hiểu nhầm giao dịch đã bị hủy | Lưu lịch sử hết hạn và xử lý presentment đến muộn theo quy tắc |

### 9.1. Khách hàng khiếu nại khoản giữ chưa giải tỏa

Khi tiếp nhận khiếu nại, ngân hàng cần xác định giao dịch đang ở trạng thái cấp phép, đã có reversal, đã clearing hay đã hết hạn giữ. Cần kiểm tra số tiền giữ còn lại, mã cấp phép, người bán, thời điểm, đồng tiền và các lần điều chỉnh. Nếu chưa nhận reversal, ngân hàng có thể hướng dẫn khách hàng liên hệ người bán hoặc ngân hàng tra soát theo quy trình; không khẳng định người bán đã hủy thành công chỉ dựa trên hóa đơn hủy tại cửa hàng.

Nếu ngân hàng nhận reversal hợp lệ nhưng khoản giữ chưa được giải tỏa theo thời hạn nội bộ, cần tạo ngoại lệ vận hành và xử lý khoản giữ đúng một lần. Nếu khoản giữ đã hết hạn nhưng khách hàng vẫn thấy số dư khả dụng thấp, kiểm tra các khoản giữ khác trên thẻ/tài khoản trước khi kết luận.

### 9.2. Người bán gửi reversal nhưng vẫn gửi clearing

Nếu cùng một giao dịch có reversal toàn phần và clearing toàn phần, ngân hàng phải kiểm tra thứ tự, mã tham chiếu, nội dung và quy tắc mạng thẻ. Không tự động ghi sổ hoặc từ chối chỉ dựa trên một thông điệp đơn lẻ nếu dữ liệu mâu thuẫn. Mở ngoại lệ để xác định thông điệp nào hợp lệ và nghĩa vụ cuối cùng; giữ hồ sơ đầy đủ để tra soát.

### 9.3. Hết hạn giữ nhưng clearing đến muộn

Ngân hàng cần phân biệt khoản giữ đã hết hạn với giao dịch đã bị hủy. Nếu clearing hợp lệ được gửi trong phạm vi cho phép, xử lý theo quy tắc thanh toán; đồng thời kiểm tra số dư/hạn mức tại thời điểm ghi sổ và quy định về giao dịch không còn hold. Nếu clearing không hợp lệ hoặc vượt thời hạn/điều kiện, xử lý theo cơ chế từ chối/tra soát phù hợp. Không tự tạo khoản giữ mới hồi tố để che lấp giao dịch đã đến.

## 10. Retry và phân biệt một giao dịch gửi lại với hai giao dịch độc lập

Thông điệp cấp phép, reversal và clearing có thể được truyền lại khi bên gửi không nhận phản hồi. Ngân hàng phải nhận diện đúng thông điệp đã xử lý và không tạo tác động số dư lần hai. Đồng thời, hai giao dịch mua hàng hợp lệ có thể có cùng số tiền, cùng cửa hàng và cùng thẻ; không được tự động gộp chúng chỉ vì dữ liệu giống nhau.

| Tình huống | Dấu hiệu định danh | Xử lý |
|---|---|---|
| Retry cùng reversal | Cùng mã tham chiếu, mã cấp phép gốc, loại reversal và nội dung | Trả kết quả xử lý cũ; không giải tỏa thêm |
| Retry cùng authorization | Cùng khóa/tham chiếu của yêu cầu cấp phép theo phương thức | Trả kết quả cũ; không tạo thêm khoản giữ |
| Hai giao dịch mua độc lập | Hai lần xác nhận thanh toán và hai mã cấp phép/tham chiếu riêng | Tạo hai khoản giữ/giao dịch riêng nếu cả hai được chấp thuận |
| Reversal cho một trong hai giao dịch | Tham chiếu đúng một mã cấp phép | Chỉ giải tỏa khoản giữ của giao dịch được chỉ định |
| Retry clearing/presentment | Cùng mã giao dịch/tham chiếu của dữ liệu quyết toán | Không ghi Nợ/ghi sổ lần hai |
| Hai giao dịch clearing độc lập | Hai mã giao dịch và bằng chứng mua hàng riêng | Ghi sổ từng giao dịch theo quy tắc |

### 10.1. Ví dụ reversal bị gửi lại

Chủ thẻ có giao dịch cấp phép `AUTH-1001` trị giá 1.500.000 đồng. Người bán hủy toàn bộ và gửi reversal `REV-1001`. Ngân hàng đã xử lý reversal, giải tỏa 1.500.000 đồng. Do không nhận phản hồi, người bán gửi lại cùng `REV-1001`.

Ngân hàng tra cứu giao dịch gốc và reversal đã xử lý, trả kết quả cũ. Không tăng số dư khả dụng thêm 1.500.000 đồng lần thứ hai; không tạo khoản giải tỏa mới.

### 10.2. Ví dụ hai giao dịch hợp lệ cùng số tiền

Chủ thẻ mua hai đơn hàng riêng tại cùng cửa hàng, mỗi đơn 1.500.000 đồng. Hai lần thanh toán có hai mã cấp phép và hai xác nhận riêng. Nếu cả hai được chấp thuận, tổng khoản giữ có thể là 3.000.000 đồng. Nếu người bán hủy đơn thứ nhất, reversal chỉ tham chiếu mã cấp phép thứ nhất và giải tỏa 1.500.000 đồng; khoản giữ của đơn thứ hai vẫn còn.

Không gộp hai giao dịch thành một vì số tiền, cửa hàng và thời điểm gần nhau. Ngược lại, không coi thông điệp reversal gửi lại của đơn thứ nhất là giao dịch hủy thứ hai.

### 10.3. Cùng mã tham chiếu nhưng nội dung thay đổi

Nếu cùng mã reversal được gửi lại nhưng số tiền, đồng tiền hoặc mã cấp phép gốc khác, hệ thống phải phát hiện xung đột. Không sửa dữ liệu reversal đã xử lý và không áp dụng cho khoản giữ khác. Chuyển đối tác tra soát để xác nhận mã đúng.

## 11. Đối soát khoản giữ, reversal và clearing

Đối soát cần chứng minh số tiền được cấp phép đã được sử dụng, giải tỏa hoặc còn giữ bao nhiêu. Mỗi khoản cấp phép cần có quan hệ với reversal, clearing và các lần điều chỉnh. Tổng số tiền giải tỏa không được vượt số tiền giữ hợp lệ còn lại.

| Nguồn dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Hồ sơ authorization | Mã cấp phép, thẻ/tài khoản, merchant, số tiền, đồng tiền, thời điểm và kết quả |
| Hồ sơ hold | Số tiền giữ ban đầu, phần đã dùng, đã giải tỏa, còn giữ và ngày hết hạn |
| Thông điệp reversal | Mã reversal, mã cấp phép gốc, số tiền, loại toàn phần/một phần và phản hồi |
| Dữ liệu clearing/presentment | Mã giao dịch, số tiền cuối, đồng tiền, ngày giá trị và mã tham chiếu |
| Sổ phụ thẻ ghi nợ | Số dư sổ cái, số dư khả dụng, dòng ghi Nợ và các khoản giữ còn lại |
| Sổ thẻ tín dụng | Hạn mức, dư nợ đã ghi sổ, hạn mức khả dụng và khoản giữ |
| Sổ cái/clearing | Bút toán Nợ/Có, tài khoản thanh toán thẻ và khoản phải thu/phải trả |
| Hồ sơ refund/chargeback | Mã giao dịch gốc, số tiền hoàn/tranh chấp, trạng thái và quyết định |
| Nhật ký xử lý | Retry, thông điệp trùng, thời điểm nhận/gửi, mã lỗi và đơn vị xử lý |

### 11.1. Đối chiếu số tiền theo giao dịch

Với một lần cấp phép, có thể kiểm tra quan hệ tổng quát:

\[
\text{Số tiền cấp phép} = \text{Số tiền clearing được phân bổ} + \text{Số tiền reversal hợp lệ} + \text{Số tiền còn giữ/đang chờ xử lý}
\]

Đây là quan hệ kiểm soát đơn giản; với nhiều lần cấp phép, điều chỉnh, giao dịch ngoại tệ hoặc clearing phân kỳ, phải phân bổ theo mã và quy tắc cụ thể. Không cộng trực tiếp số tiền khác đồng tiền; cần lưu tỷ giá và thời điểm quy đổi.

### 11.2. Đối chiếu số dư khả dụng

Với thẻ ghi nợ, số dư khả dụng cần khớp số dư sổ cái sau khi trừ các khoản giữ còn hiệu lực và hạn chế khác. Với thẻ tín dụng, hạn mức khả dụng cần khớp hạn mức được cấp trừ dư nợ đã ghi sổ và các khoản giữ/cam kết còn hiệu lực, cộng các khoản thanh toán/điều chỉnh đã được ghi nhận theo quy tắc.

Khi clearing được ghi sổ, khoản giữ tương ứng phải được tất toán hoặc điều chỉnh để không làm giảm khả dụng hai lần. Khi reversal được xử lý, chỉ tăng khả dụng bằng phần giữ được giải tỏa. Khi refund được ghi sổ, cập nhật dư nợ/số dư theo giao dịch hoàn riêng.

### 11.3. Sai lệch cần phát hiện

- Authorization được chấp thuận nhưng không có hồ sơ khoản giữ hoặc khoản giữ sai số tiền.
- Reversal đã nhận nhưng khoản giữ vẫn còn quá thời hạn xử lý.
- Reversal bị xử lý hai lần làm số dư khả dụng tăng trùng.
- Reversal gắn nhầm mã cấp phép hoặc sai thẻ/tài khoản.
- Reversal toàn phần và clearing cùng được xử lý mà không giải quyết xung đột.
- Clearing đã ghi sổ nhưng khoản giữ chưa được tất toán.
- Clearing thấp hơn số tiền cấp phép nhưng phần giữ chênh lệch không được giải tỏa.
- Clearing đến muộn sau khi hold hết hạn nhưng bị từ chối/ghi sổ không theo đúng quy tắc.
- Một reversal giải tỏa khoản giữ của hai giao dịch độc lập.
- Nhiều lần cấp phép của cùng giao dịch bị gộp sai hoặc phân bổ clearing trùng.
- Số dư khả dụng/hạn mức khả dụng không khớp sổ khoản giữ.
- Giao dịch refund bị xử lý như reversal hoặc ngược lại.
- Giao dịch đã ghi Nợ bị “giải tỏa” thay vì hoàn tiền/điều chỉnh bằng bút toán.

### 11.4. Giao dịch chưa rõ kết quả

Nếu người bán nói đã hủy nhưng ngân hàng chưa nhận reversal, hoặc reversal đã nhận nhưng chưa rõ đã được áp dụng vào khoản giữ, tạo ngoại lệ theo mã cấp phép. Tra cứu thông điệp gốc, phản hồi của bên chấp nhận thẻ, trạng thái khoản giữ và dữ liệu clearing. Không tự tạo reversal mới với mã khác để thử lại nếu chưa xác định thông điệp cũ.

Nếu authorization đã hết hạn nhưng clearing chưa rõ, đối chiếu mạng thẻ và dữ liệu presentment. Không coi việc khoản giữ biến mất khỏi số dư khả dụng là bằng chứng giao dịch không còn nghĩa vụ thanh toán.

## 12. Tải cao, độ trễ và tính đúng số dư

Trong giờ cao điểm, nhiều giao dịch thẻ có thể được cấp phép, đảo, quyết toán hoặc gửi lại gần như đồng thời. Ngân hàng cần xử lý nhanh nhưng phải bảo đảm số dư khả dụng/hạn mức không tăng hoặc giảm sai do thông điệp lặp, clearing đến muộn hoặc nhiều giao dịch cùng sử dụng một hạn mức.

### 12.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian nhận và phản hồi yêu cầu cấp phép.
- Thời gian tạo khoản giữ và cập nhật số dư khả dụng/hạn mức.
- Thời gian nhận, xác thực và ghép thông điệp reversal.
- Thời gian áp dụng reversal và cập nhật số tiền còn giữ.
- Thời gian nhận clearing/presentment và ghi sổ giao dịch.
- Thời gian tất toán khoản giữ sau clearing.
- Thời gian giải tỏa tự động khi hết hạn và thời gian xử lý late presentment.
- Thời gian đối soát các khoản giữ bất thường và khiếu nại của chủ thẻ.

Mục tiêu p95/p99 và thời hạn tối đa cần được xác định theo kênh, mạng thẻ, loại giao dịch và mức phụ thuộc đối tác. Phản hồi “đã nhận reversal” khác “đã giải tỏa”; “đã giải tỏa hold” khác “đã hoàn tiền”; “đã hết hạn hold” khác “giao dịch chắc chắn không thể clearing”.

### 12.2. Tính đúng số dư khi xử lý đồng thời

- Mỗi khoản cấp phép có một số tiền giữ còn hiệu lực được tính nhất quán.
- Cùng reversal gửi lại không giải tỏa thêm lần nữa.
- Reversal chỉ tác động khoản giữ đúng mã cấp phép gốc.
- Clearing và reversal phải được phân bổ để không vừa ghi sổ toàn bộ vừa giữ nguyên toàn bộ khoản cấp phép.
- Giải tỏa một phần không được vượt số tiền giữ còn lại.
- Nhiều lần cấp phép của một giao dịch phải có phân bổ riêng; reversal một lần không giải tỏa lần khác.
- Hai giao dịch độc lập phải chiếm dụng hạn mức riêng; không gộp chỉ vì cùng cửa hàng và số tiền.
- Với thẻ ghi nợ, số dư khả dụng phải tính tất cả khoản giữ còn hiệu lực và các hạn chế khác.
- Với thẻ tín dụng, hạn mức khả dụng phải tính dư nợ đã ghi sổ và các khoản giữ còn hiệu lực.
- Khi clearing ghi sổ, khoản giữ tương ứng được tất toán để tránh trừ khả dụng hai lần.
- Khi giao dịch `UNKNOWN`, không tự giải tỏa hoặc ghi sổ lại trước khi tra cứu.

### 12.3. Đối soát trong ngày và cuối ngày

Đối soát trong ngày cần phát hiện reversal chưa áp dụng, khoản giữ quá hạn, clearing chưa tất toán hold và thông điệp lặp. Cuối ngày, tổng hợp số authorization chấp thuận, số tiền giữ mới, reversal toàn phần/một phần, clearing đã ghi sổ, hold đã tất toán, hold còn hiệu lực, hold hết hạn và giao dịch chưa rõ.

Danh sách ngoại lệ cần có mã cấp phép, mã reversal, mã clearing, số tiền, đồng tiền, thời điểm, tài khoản/hạn mức bị ảnh hưởng, số tiền giữ còn lại, tuổi ngoại lệ và đơn vị phụ trách. Không chốt đối soát chỉ bằng tổng số tiền; phải ghép được từng thông điệp với từng khoản giữ và bút toán.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Cấp phép thẻ ghi nợ 2.000.000 đồng trên tài khoản có số dư 10.000.000 đồng | Tạo hold 2.000.000; số dư sổ cái không đổi; số dư khả dụng còn 8.000.000 |
| AC-02 | Cấp phép thẻ tín dụng 5.000.000 đồng | Hạn mức khả dụng giảm 5.000.000; dư nợ đã ghi sổ không đổi |
| AC-03 | Người bán hủy toàn bộ trước clearing và reversal khớp được nhận | Giải tỏa toàn bộ phần hold còn hiệu lực; không tạo bút toán refund nếu chưa ghi sổ |
| AC-04 | Người bán hủy một phần 800.000 trên hold 3.000.000 đồng | Chỉ giải tỏa 800.000; phần còn lại tiếp tục giữ nếu vẫn có hiệu lực |
| AC-05 | Clearing đến với số tiền 2.200.000 trên hold 3.000.000 đồng | Ghi sổ 2.200.000; giải tỏa 800.000 còn dư; không giữ/trừ hai lần |
| AC-06 | Clearing khớp toàn bộ số tiền cấp phép | Ghi sổ đúng số tiền và tất toán hold tương ứng |
| AC-07 | Reversal toàn phần được gửi lại cùng mã sau khi đã xử lý | Trả kết quả cũ; không tăng số dư khả dụng/hạn mức lần hai |
| AC-08 | Cùng mã reversal nhưng số tiền khác | Phát hiện xung đột; không ghi đè reversal đã xử lý; chuyển tra soát |
| AC-09 | Reversal tham chiếu sai mã cấp phép | Không giải tỏa hold; tạo ngoại lệ và xác minh đối tác |
| AC-10 | Reversal có số tiền lớn hơn phần hold còn hiệu lực | Chỉ xử lý phần hợp lệ theo quy tắc; phần vượt được đưa vào ngoại lệ |
| AC-11 | Hai giao dịch độc lập cùng cửa hàng, cùng số tiền và cùng thẻ | Có hai mã cấp phép/hold riêng; không tự gộp |
| AC-12 | Reversal của giao dịch thứ nhất trong hai giao dịch độc lập | Chỉ giải tỏa hold giao dịch thứ nhất; hold giao dịch thứ hai không thay đổi |
| AC-13 | Một giao dịch có cấp phép ban đầu và cấp phép bổ sung | Lưu liên kết các lần cấp phép; clearing/reversal được phân bổ đúng từng phần |
| AC-14 | Reversal của một lần cấp phép bổ sung | Không giải tỏa nhầm khoản giữ của lần cấp phép ban đầu hoặc giao dịch khác |
| AC-15 | Giao dịch đã clearing rồi nhận reversal | Không dùng reversal để xóa bút toán clearing; xử lý refund/điều chỉnh theo quy tắc |
| AC-16 | Giao dịch đã clearing và người bán hoàn 500.000 đồng | Tạo refund riêng 500.000; cập nhật tiền gửi/dư nợ theo loại thẻ khi refund được ghi sổ |
| AC-17 | Hold hết hạn theo chính sách nhưng clearing đến muộn hợp lệ | Xử lý presentment theo quy tắc mạng thẻ; lưu lịch sử hold hết hạn và giải thích tác động số dư |
| AC-18 | Hold hết hạn nhưng clearing chưa đến và không có reversal | Giải tỏa theo chính sách; giữ hồ sơ gốc để xử lý presentment đến muộn nếu có |
| AC-19 | Người bán báo hủy tại POS nhưng ngân hàng chưa nhận reversal | Không báo đã giải tỏa; tra cứu thông điệp và cung cấp trạng thái hold thực tế |
| AC-20 | Reversal nhận được nhưng chưa ghép được với hold | Đưa vào ngoại lệ; không giải tỏa khoản giữ gần giống chỉ dựa vào số tiền |
| AC-21 | ATM không nhả tiền sau khi cấp phép | Đối chiếu nhật ký thiết bị và tiền thực xuất; giải tỏa/điều chỉnh theo bằng chứng |
| AC-22 | ATM đã nhả tiền nhưng chủ thẻ khiếu nại không nhận | Không giải tỏa/hoàn tự động; xác minh thiết bị, quỹ và chứng từ theo quy trình |
| AC-23 | Giao dịch ngoại tệ có chênh lệch giữa hold và clearing | Phân biệt chênh lệch tỷ giá với phần hold dư; dùng tỷ giá/thời điểm theo quy tắc |
| AC-24 | Tài khoản bị phong tỏa độc lập với hold thẻ | Reversal chỉ giải tỏa hold giao dịch; không gỡ phong tỏa khác |
| AC-25 | Clearing được ghi sổ trong khi hold còn hiệu lực | Tất toán/điều chỉnh hold tương ứng; số dư khả dụng không bị giảm hai lần |
| AC-26 | Hai reversal đến đồng thời cho cùng một hold | Chỉ một lần giải tỏa trong giới hạn số tiền còn giữ; phản hồi nhất quán |
| AC-27 | Hai giao dịch độc lập đồng thời sử dụng hạn mức thẻ tín dụng | Tính hạn mức khả dụng nhất quán; không cấp vượt do cùng đọc hạn mức cũ |
| AC-28 | Hold của thẻ ghi nợ được giải tỏa một phần | Số dư khả dụng tăng đúng phần giải tỏa; số dư sổ cái không đổi nếu chưa clearing |
| AC-29 | Hold của thẻ tín dụng được giải tỏa toàn phần | Hạn mức khả dụng tăng đúng phần giải tỏa; dư nợ không thay đổi nếu chưa ghi sổ |
| AC-30 | Giao dịch có clearing thấp hơn hold | Số tiền ghi sổ khớp clearing; phần dư được giải tỏa đúng một lần |
| AC-31 | Giao dịch có clearing cao hơn hold | Xử lý phần vượt theo quy tắc mạng thẻ/hạn mức; không tự tạo hold hoặc ghi Nợ vượt quyền |
| AC-32 | Nhiều thông điệp reversal/cấp phép được truyền lại khi tải cao | Mỗi thông điệp chỉ có một tác động; p95/p99 đạt mục tiêu theo kênh/mạng |
| AC-33 | Đối soát phát hiện hold đã tất toán nhưng vẫn nằm trong tổng hold khả dụng | Tạo ngoại lệ và đồng bộ lại sổ hold; không trừ khả dụng lần nữa |
| AC-34 | Đối soát phát hiện reversal đã xử lý nhưng trạng thái kênh vẫn pending | Cập nhật trạng thái giao dịch gốc và phản hồi khách hàng; không tạo reversal mới |
| AC-35 | Cuối ngày còn hold `UNKNOWN` hoặc reversal chưa ghép | Có mã cấp phép/reversal, số tiền, tài khoản/hạn mức, tuổi ngoại lệ và người phụ trách |
| AC-36 | Đóng ngoại lệ reversal/hold | Có bằng chứng đối tác, số tiền giải tỏa, số dư/hạn mức sau xử lý và kết quả đối soát |

### Checklist dữ liệu cần có để tra soát khoản giữ thẻ

- Mã giao dịch nội bộ, mã cấp phép, mã tham chiếu và mã mạng thẻ nếu có.
- Thẻ/tài khoản liên quan, loại thẻ, merchant, terminal/kênh và đồng tiền.
- Số tiền cấp phép, số tiền giữ ban đầu, số tiền đã sử dụng, đã giải tỏa và còn giữ.
- Thời điểm cấp phép, thời hạn giữ, thời điểm hết hạn và căn cứ gia hạn.
- Mã reversal, mã cấp phép gốc, số tiền, loại toàn phần/một phần và phản hồi xử lý.
- Mã clearing/presentment, số tiền quyết toán, ngày giá trị và trạng thái ghi sổ.
- Số dư sổ cái/khả dụng đối với thẻ ghi nợ; hạn mức/dư nợ/khả dụng đối với thẻ tín dụng.
- Các khoản giữ khác, phong tỏa và hạn chế độc lập trên tài khoản/thẻ.
- Bút toán Nợ/Có, tài khoản clearing/thanh toán thẻ và giao dịch refund nếu có.
- Lịch sử retry, thông điệp trùng, tra soát người bán/ngân hàng nhận và kết quả đối soát.
- Người xử lý, thời điểm giải tỏa, lý do và bằng chứng đóng ngoại lệ.

Khi các dữ liệu này liên kết đầy đủ, ngân hàng có thể giải thích khoản nào chỉ đang được cấp phép, khoản nào đã ghi sổ, phần nào đã được người bán hủy và phần nào còn bị giữ. Hủy cấp phép giải quyết khoản giữ trước quyết toán; refund xử lý tiền sau khi đã ghi sổ. Retry cùng thông điệp chỉ trả kết quả cũ, còn hai giao dịch thẻ độc lập vẫn có khoản giữ và tác động số dư riêng.
