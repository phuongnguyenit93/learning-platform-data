# Số tiền bị phong tỏa, giữ chỗ và chờ giải tỏa

Trong nghiệp vụ ngân hàng, một khoản tiền có thể vẫn thuộc số dư sổ cái của khách hàng nhưng khách hàng không được sử dụng, hoặc đã được chuyển sang một tài khoản kế toán khác để bảo đảm một nghĩa vụ. Các trạng thái này thường được gọi là phong tỏa, giữ chỗ và chờ giải tỏa. Chúng có liên quan nhưng khác nhau về căn cứ, quyền kiểm soát, tác động lên số dư và điều kiện kết thúc.

Ngân hàng phải xác định rõ **ai yêu cầu hạn chế, căn cứ nào cho phép hạn chế, khoản tiền nào bị ảnh hưởng, số tiền còn bị ràng buộc, giao dịch nào được phép và bằng chứng nào xác nhận giải tỏa**. Một cờ “đang giữ” không đủ để giải thích vì sao khách hàng không sử dụng được tiền. Mỗi khoản phải có mã riêng, loại khoản giữ, nguồn phát sinh, số tiền, ngày hiệu lực, điều kiện giải tỏa và lịch sử xử lý.

Phân biệt đúng ba trạng thái giúp ngân hàng tính chính xác số dư khả dụng, không ghi Nợ/ghi Có sai, không giải phóng tiền khi nghĩa vụ vẫn tồn tại và không giữ tiền quá phạm vi được phép. Khi giao dịch có kết quả chưa rõ hoặc hệ thống tải cao, việc gửi lại yêu cầu cũng phải được nhận diện để tránh giải tỏa hai lần hoặc tạo thêm tác động tài chính.

## 1. Phân biệt phong tỏa, giữ chỗ và chờ giải tỏa

| Khái niệm | Bản chất nghiệp vụ | Căn cứ thường gặp | Tác động điển hình |
|---|---|---|---|
| **Phong tỏa (block/freeze)** | Hạn chế quyền sử dụng tiền theo quyết định, nghĩa vụ hoặc chính sách có căn cứ; có thể áp dụng một phần hoặc toàn bộ | Quyết định của cơ quan có thẩm quyền, yêu cầu pháp lý, tranh chấp, kiểm soát rủi ro hoặc điều kiện hợp đồng | Giảm số tiền được phép sử dụng; số dư sổ cái thường không đổi nếu chỉ là hạn chế trên tài khoản |
| **Giữ chỗ (hold/reservation)** | Tạm chiếm dụng một khoản tiền để bảo đảm hoặc chờ hoàn tất một giao dịch cụ thể | Ủy quyền thẻ, lệnh chuyển đi đang xử lý, đặt cọc, giao dịch chờ quyết toán hoặc nghĩa vụ theo sản phẩm | Số dư khả dụng giảm; số dư sổ cái thường chưa đổi nếu khoản giữ chưa chuyển thành bút toán |
| **Chờ giải tỏa (pending release)** | Yêu cầu giải phóng đã được khởi tạo nhưng chưa hoàn tất xác nhận và cập nhật quyền sử dụng tiền | Đã nhận lệnh hủy, thông điệp giải phóng, kết quả xử lý nghĩa vụ hoặc quyết định giải tỏa | Tiền vẫn phải được coi là chưa khả dụng cho đến khi giải tỏa được xác nhận và cập nhật thành công |

### 1.1. Phong tỏa là hạn chế quyền sử dụng theo căn cứ

Phong tỏa có thể phát sinh từ quyết định pháp lý, yêu cầu của cơ quan có thẩm quyền, tranh chấp hoặc điều kiện bảo đảm. Ngân hàng phải lưu căn cứ, phạm vi và thời hạn; không được tự ý thay đổi số tiền hoặc giải tỏa khi chưa có cơ sở.

Phong tỏa có thể bao phủ toàn bộ tài khoản hoặc một khoản tiền xác định. Nếu quyết định chỉ hạn chế 20.000.000 đồng, ngân hàng phải theo dõi đúng 20.000.000 đồng và đánh giá phần tiền còn lại theo các điều kiện khác. Không tự suy rộng thành phong tỏa toàn bộ tài khoản. Ngược lại, nếu quyết định yêu cầu chặn toàn bộ giao dịch ghi Nợ, ngân hàng phải áp dụng đúng phạm vi đó.

### 1.2. Giữ chỗ là chiếm dụng tạm thời cho một nghiệp vụ

Giữ chỗ thường gắn với một giao dịch hoặc nghĩa vụ có thể được xác định, ví dụ giao dịch thẻ đã được ủy quyền nhưng chưa quyết toán. Khoản giữ làm giảm số tiền khách hàng có thể sử dụng để tránh dùng cùng tiền cho giao dịch khác. Khi giao dịch được quyết toán, khoản giữ được chuyển thành ghi Nợ thực tế theo số tiền cuối; nếu giao dịch bị hủy hoặc được giải phóng hợp lệ, khoản giữ được trả lại vào số dư khả dụng.

Giữ chỗ không tự động chứng minh ngân hàng đã nhận được tiền hoặc đã chuyển tiền cho bên thụ hưởng. Nó là trạng thái kiểm soát số tiền trong khi chờ một bước nghiệp vụ tiếp theo.

### 1.3. Chờ giải tỏa là trạng thái chuyển tiếp

Chờ giải tỏa không phải một căn cứ độc lập để giữ tiền vô thời hạn. Đây là trạng thái của một khoản phong tỏa/giữ chỗ sau khi có yêu cầu hoặc điều kiện giải phóng nhưng kết quả chưa hoàn tất. Ví dụ, ngân hàng đã gửi thông điệp hủy ủy quyền thẻ nhưng chưa nhận xác nhận cuối; hoặc đã nhận văn bản giải tỏa nhưng cần xác minh tính hợp lệ và cập nhật ở các hệ thống liên quan.

Trong thời gian chờ, số tiền vẫn bị hạn chế theo trạng thái hiện tại. Chỉ khi ngân hàng xác nhận đúng khoản giữ, đúng thẩm quyền và hoàn tất cập nhật mới được tăng số dư khả dụng. Không được tăng khả dụng ngay khi mới phát lệnh giải tỏa nếu giao dịch thanh toán vẫn có thể hoàn tất hoặc quyết định pháp lý chưa có hiệu lực.

## 2. Những loại khoản phong tỏa và giữ chỗ thường gặp

| Loại | Nguồn phát sinh | Số tiền bị hạn chế | Điều kiện giải tỏa |
|---|---|---|---|
| Phong tỏa theo quyết định có thẩm quyền | Quyết định phong tỏa, kê biên, thi hành án hoặc yêu cầu pháp lý hợp lệ | Theo đúng số tiền/tài khoản/phạm vi trong quyết định | Văn bản giải tỏa, sửa đổi hoặc căn cứ hết hiệu lực được xác minh |
| Phong tỏa do tranh chấp | Khiếu nại, tranh chấp quyền sở hữu, chargeback hoặc tra soát | Phần tiền đang tranh chấp hoặc phạm vi được phép giữ | Kết quả xử lý tranh chấp, quyết định hoặc xác nhận của đơn vị có thẩm quyền |
| Giữ chỗ thẻ | Ủy quyền mua hàng, đặt cọc, thuê xe, khách sạn, giao dịch ngoại tuyến | Số tiền ủy quyền; có thể khác số tiền quyết toán cuối | Bản ghi quyết toán, thông điệp hủy/giải phóng hoặc hết thời hạn theo quy tắc áp dụng |
| Giữ chỗ chuyển tiền | Lệnh chuyển đi đã được chấp nhận và chiếm dụng tiền nhưng chưa có kết quả cuối | Tiền chuyển và có thể cả phí dự kiến | Xác nhận thanh toán, từ chối/hủy hợp lệ hoặc kết quả tra soát |
| Giữ tiền cho séc/clearing | Chứng từ hoặc khoản chuyển đến chưa hoàn tất bù trừ | Khoản tiền đang chờ xác nhận | Clearing hoàn tất, xác minh người thụ hưởng hoặc hoàn trả |
| Giữ tiền bảo đảm/ký quỹ | Hợp đồng tín dụng, bảo lãnh, thư tín dụng hoặc cam kết | Số tiền theo nghĩa vụ bảo đảm | Nghĩa vụ kết thúc và có xác nhận giải chấp đúng thẩm quyền |
| Giữ tiền đặt cọc theo sản phẩm | Hợp đồng dịch vụ hoặc cam kết giao dịch | Số tiền đặt cọc theo thỏa thuận | Đạt điều kiện hoàn cọc, khấu trừ hợp lệ hoặc hết nghĩa vụ |
| Giữ do nghi ngờ gian lận | Kiểm soát rủi ro và quy trình xác minh | Số tiền/phạm vi được phép hạn chế | Kết quả xác minh và quyết định của đơn vị có thẩm quyền |

Một khoản tiền có thể chịu nhiều loại hạn chế cùng lúc. Ví dụ, 5.000.000 đồng đã bị giữ cho giao dịch thẻ và sau đó tài khoản có quyết định phong tỏa một phần. Ngân hàng phải theo dõi từng căn cứ và tránh cộng trừ trùng cùng một số tiền khi tính số dư khả dụng. Nếu hai căn cứ cùng áp dụng lên một khoản tiền, số tiền bị hạn chế thực tế không được tính hai lần.

## 3. Tác động lên số dư sổ cái và số dư khả dụng

Số dư sổ cái thể hiện các khoản đã được ghi nhận bằng bút toán. Số dư khả dụng phản ánh số tiền khách hàng được phép sử dụng sau khi tính đến khoản giữ, phong tỏa, giao dịch đang xử lý, số dư tối thiểu và các giới hạn khác.

Một cách biểu diễn khái quát là:

\[
\text{Số dư khả dụng} = \text{Số dư sổ cái} + \text{Khoản ghi Có đang được phép tính} - \text{Khoản giữ/phong tỏa} - \text{Nghĩa vụ ghi Nợ đang chiếm dụng} - \text{Số dư tối thiểu không được sử dụng}
\]

Các thành phần được cộng/trừ phải theo đúng định nghĩa sản phẩm. Không được trừ một khoản hai lần nếu khoản đó đã chuyển thành bút toán ghi Nợ hoặc đã được phản ánh trong một khoản chiếm dụng khác.

### 3.1. Ví dụ giữ chỗ chưa ghi Nợ

Tài khoản có số dư sổ cái 10.000.000 đồng. Ngân hàng giữ chỗ 2.000.000 đồng cho giao dịch thẻ và 1.000.000 đồng cho lệnh chuyển tiền đang chờ. Không có khoản hạn chế nào khác.

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái | 10.000.000 đồng |
| Giữ chỗ giao dịch thẻ | 2.000.000 đồng |
| Giữ chỗ lệnh chuyển tiền | 1.000.000 đồng |
| Số dư khả dụng | 7.000.000 đồng |

Trong ví dụ này, hai khoản giữ làm giảm số dư khả dụng nhưng không tạo bút toán ghi Nợ vào tài khoản tiền gửi. Số dư sổ cái vẫn là 10.000.000 đồng. Nếu giao dịch thẻ quyết toán 1.800.000 đồng, ngân hàng ghi Nợ đúng 1.800.000 đồng và giải phóng 200.000 đồng còn dư của khoản giữ. Nếu lệnh chuyển tiền bị từ chối hợp lệ, khoản giữ 1.000.000 đồng được giải phóng; số dư khả dụng tăng tương ứng sau khi cập nhật.

### 3.2. Ví dụ phong tỏa một phần số dư

Tài khoản có số dư sổ cái 25.000.000 đồng. Có quyết định phong tỏa 8.000.000 đồng và không có khoản giữ khác. Nếu quyết định chỉ giới hạn 8.000.000 đồng, phần tiền còn lại có thể được xem xét sử dụng theo các điều kiện tài khoản khác:

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái | 25.000.000 đồng |
| Phần bị phong tỏa | 8.000.000 đồng |
| Phần chưa bị phong tỏa trước các giới hạn khác | 17.000.000 đồng |

Số dư sổ cái vẫn là 25.000.000 đồng nếu phong tỏa chỉ là hạn chế quyền sử dụng. Nếu quyết định yêu cầu phong tỏa toàn bộ tài khoản, số dư khả dụng có thể bằng 0 dù số dư sổ cái vẫn là 25.000.000 đồng. Phạm vi quyết định là yếu tố quyết định, không phải chỉ tên trạng thái.

### 3.3. Khoản giữ chuyển thành bút toán

Khi giao dịch được hoàn tất, khoản giữ không được tiếp tục trừ vào số dư khả dụng sau khi khoản tiền đã bị ghi Nợ. Ví dụ, tài khoản có số dư 10.000.000 đồng và giữ 2.000.000 đồng. Giao dịch cuối cùng ghi Nợ 1.800.000 đồng. Sau khi ghi sổ và giải phóng phần dư:

- Số dư sổ cái mới: 10.000.000 - 1.800.000 = 8.200.000 đồng.
- Khoản giữ còn lại: 0 đồng.
- Số dư khả dụng mới (nếu không có hạn chế khác): 8.200.000 đồng.

Không tính số dư khả dụng bằng 10.000.000 - 1.800.000 - 2.000.000, vì như vậy đã trừ khoản giữ thêm lần nữa sau khi khoản giữ được tất toán.

## 4. Hồ sơ của một khoản giữ/phong tỏa

Để tra soát và giải tỏa đúng, mỗi khoản cần một hồ sơ độc lập, liên kết được với tài khoản và sự kiện nguồn.

| Trường dữ liệu | Ý nghĩa |
|---|---|
| Mã khoản giữ | Định danh duy nhất của khoản phong tỏa/giữ chỗ trong phạm vi nghiệp vụ |
| Mã khách hàng và tài khoản | Xác định chủ thể và tài khoản chịu ảnh hưởng |
| Loại khoản giữ | Phong tỏa pháp lý, giữ chỗ thẻ, giữ chuyển tiền, ký quỹ, tranh chấp hoặc loại khác |
| Mã giao dịch/hợp đồng nguồn | Truy vết về giao dịch, ủy quyền, hợp đồng, quyết định hoặc vụ việc |
| Số tiền và đồng tiền | Số tiền ban đầu, số tiền còn lại, số tiền đã chuyển thành ghi Nợ/đã giải phóng |
| Phạm vi | Toàn tài khoản, một phần số dư, một giao dịch, một sản phẩm hoặc một nghĩa vụ |
| Căn cứ | Văn bản, hợp đồng, thông điệp thanh toán hoặc quy tắc sản phẩm |
| Chủ thể yêu cầu/phê duyệt | Người/cơ quan có quyền tạo, sửa, duy trì hoặc giải tỏa |
| Thời điểm | Ngày tạo, ngày hiệu lực, ngày hết hạn, ngày rà soát và thời điểm cập nhật |
| Điều kiện giải tỏa | Sự kiện hoặc bằng chứng cần có trước khi tiền được sử dụng |
| Trạng thái | Đang giữ, chờ giải tỏa, đã giải tỏa, đã chuyển thành ghi Nợ, hết hiệu lực hoặc đang tranh chấp |
| Lịch sử thay đổi | Giá trị trước/sau, người thao tác, người duyệt, lý do và dấu thời gian |

Số tiền còn bị giữ phải được cập nhật sau mỗi sự kiện. Ví dụ, khoản giữ ban đầu 3.000.000 đồng, quyết toán 2.500.000 đồng và giải phóng 500.000 đồng; hồ sơ phải thể hiện phần đã ghi Nợ 2.500.000 đồng, phần đã giải phóng 500.000 đồng và số còn giữ bằng 0. Không chỉ cập nhật trạng thái tổng thành “đã xử lý” mà bỏ mất cách phân bổ.

## 5. Vòng đời của khoản phong tỏa và giữ chỗ

Một vòng đời điển hình gồm tạo khoản giữ, xác nhận căn cứ, cập nhật số dư khả dụng, theo dõi nghĩa vụ, nhận sự kiện giải quyết và hoàn tất giải tỏa hoặc chuyển thành bút toán. Các loại khoản giữ có thể khác nhau về thứ tự hoặc số bước.

```mermaid
flowchart TD
    A[Phát sinh căn cứ hạn chế] --> B[Tạo hồ sơ khoản giữ/phong tỏa]
    B --> C[Kiểm tra thẩm quyền, phạm vi và số tiền]
    C --> D{Căn cứ hợp lệ?}
    D -- Không --> E[Từ chối / yêu cầu bổ sung]
    D -- Có --> F[Áp dụng hạn chế lên số dư khả dụng]
    F --> G[Theo dõi giao dịch hoặc nghĩa vụ nguồn]
    G --> H{Kết quả nghiệp vụ?}
    H -- Giao dịch hoàn tất --> I[Chuyển phần tương ứng thành ghi Nợ]
    H -- Hủy / từ chối hợp lệ --> J[Khởi tạo yêu cầu giải tỏa]
    H -- Căn cứ pháp lý hết hiệu lực --> J
    H -- Chưa rõ --> K[Chờ kết quả / đối soát]
    K --> G
    I --> L[Giải phóng phần giữ còn dư]
    J --> M[Xác minh điều kiện và phê duyệt giải tỏa]
    M --> N[Cập nhật khả dụng và trạng thái]
    L --> O[Đối chiếu số dư và đóng hồ sơ khoản giữ]
    N --> O
```

### 5.1. Tạo khoản giữ

Khi phát sinh yêu cầu giữ, ngân hàng phải xác định đúng tài khoản, số tiền, đồng tiền, căn cứ và người có thẩm quyền. Với giữ chỗ giao dịch, phải liên kết mã lệnh hoặc mã ủy quyền. Với phong tỏa pháp lý, phải lưu văn bản và phạm vi áp dụng. Nếu số dư khả dụng không đủ, cách xử lý phải theo loại nghiệp vụ: từ chối, giữ một phần nếu được phép hoặc chuyển xử lý ngoại lệ.

Không tạo khoản giữ lớn hơn nghĩa vụ được phép hoặc vượt số dư khả dụng nếu không có hạn mức/thỏa thuận phù hợp. Không dùng một khoản giữ chung không rõ nguồn cho nhiều nghĩa vụ độc lập nếu việc đó làm mất khả năng giải thích và giải tỏa từng nghĩa vụ.

### 5.2. Theo dõi và thay đổi số tiền

Khoản giữ có thể được điều chỉnh khi số tiền giao dịch thay đổi, nhận quyết toán một phần, có thêm căn cứ phong tỏa hoặc một phần nghĩa vụ được hoàn tất. Mỗi lần điều chỉnh phải lưu số tiền trước/sau, lý do, nguồn dữ liệu và người có quyền phê duyệt.

Nếu một khoản giữ giảm từ 5.000.000 đồng xuống 3.000.000 đồng, số tiền giải phóng là 2.000.000 đồng. Không được chỉ cập nhật số tiền còn giữ mà bỏ qua sự kiện giải phóng; nếu không, việc đối soát số dư khả dụng sẽ thiếu bằng chứng.

### 5.3. Chuyển thành ghi Nợ

Khi giao dịch được quyết toán, phần tiền tương ứng chuyển thành bút toán ghi Nợ theo số tiền thực tế. Khoản giữ được tất toán hoặc giảm còn phần chưa quyết toán. Phí có thể được ghi Nợ riêng theo biểu phí. Bút toán phải liên kết mã giao dịch nguồn và mã khoản giữ.

### 5.4. Giải tỏa và xác nhận hoàn tất

Giải tỏa cần căn cứ xác nhận: hủy giao dịch, hết hiệu lực theo quy tắc, hoàn tất nghĩa vụ, văn bản giải tỏa hoặc phê duyệt đúng thẩm quyền. Yêu cầu giải tỏa và kết quả giải tỏa phải được lưu riêng. Trạng thái `RELEASE_REQUESTED` không đồng nghĩa `RELEASED`.

Sau khi cập nhật, ngân hàng phải kiểm tra số dư khả dụng tăng đúng số tiền được giải tỏa, khoản giữ không còn bị trừ và không có khoản hạn chế khác đang áp dụng. Nếu cập nhật thất bại ở một hệ thống liên quan, hồ sơ phải ở trạng thái ngoại lệ/chờ đồng bộ; không thông báo tiền đã khả dụng cho đến khi xác nhận được kết quả.

## 6. Bút toán và cách hạch toán

Không phải mọi khoản phong tỏa/giữ chỗ đều tạo bút toán. Cần phân biệt hạn chế số dư ở lớp quản lý khả dụng với việc chuyển tiền hoặc ghi nhận nghĩa vụ vào tài khoản kế toán khác.

| Sự kiện | Tác động số dư sổ cái khách hàng | Tác động số dư khả dụng | Bút toán |
|---|---|---|---|
| Tạo giữ chỗ thẻ 2.000.000 đồng, chưa quyết toán | Không đổi | Giảm 2.000.000 đồng | Thường không có bút toán ghi Nợ tiền gửi; có bản ghi giữ chỗ/ngoại bảng theo chính sách |
| Giải phóng giữ chỗ 2.000.000 đồng | Không đổi | Tăng 2.000.000 đồng | Không ghi Có tiền gửi lần nữa nếu chưa từng ghi Nợ |
| Quyết toán thẻ 1.800.000 đồng từ khoản giữ 2.000.000 đồng | Giảm 1.800.000 đồng | Giảm theo ghi Nợ và giải phóng 200.000 đồng | Có bút toán Nợ tiền gửi và Có tài khoản thanh toán/đối ứng theo sơ đồ kế toán |
| Phong tỏa pháp lý 5.000.000 đồng trên tài khoản | Không đổi nếu chỉ hạn chế quyền sử dụng | Giảm 5.000.000 đồng | Thường không có bút toán tiền gửi; lưu hồ sơ hạn chế và căn cứ |
| Chuyển 5.000.000 đồng sang tài khoản ký quỹ riêng | Giảm 5.000.000 đồng ở tài khoản thanh toán | Giảm tương ứng ở tài khoản thanh toán; tài khoản ký quỹ có số dư riêng | Có bút toán chuyển tiền giữa các tài khoản theo hợp đồng |
| Thu phí xử lý/duy trì nếu được phép | Giảm theo số phí đã ghi Nợ | Giảm tương ứng | Bút toán thu phí riêng, liên kết căn cứ |

### 6.1. Ví dụ ghi Nợ khi giao dịch thẻ quyết toán

Khách hàng có số dư sổ cái 6.000.000 đồng và khoản giữ chỗ thẻ 2.000.000 đồng. Đơn vị chấp nhận thẻ gửi quyết toán cuối 1.800.000 đồng. Giả sử ngân hàng ghi sổ theo cách ghi Nợ tiền gửi khách hàng và ghi Có tài khoản thanh toán thẻ:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền gửi khách hàng | 1.800.000 |  |
| Tài khoản thanh toán thẻ/đối ứng |  | 1.800.000 |
| **Tổng** | **1.800.000** | **1.800.000** |

Sau ghi sổ, số dư sổ cái là 4.200.000 đồng. Khoản giữ 2.000.000 đồng được tất toán; phần 200.000 đồng không bị quyết toán được giải phóng. Nếu không có hạn chế khác, số dư khả dụng là 4.200.000 đồng. Không ghi Nợ 2.000.000 đồng chỉ vì đó là số tiền đã giữ ban đầu.

### 6.2. Ví dụ phong tỏa không tạo bút toán

Tài khoản có số dư sổ cái 10.000.000 đồng. Cơ quan có thẩm quyền yêu cầu phong tỏa 4.000.000 đồng. Nếu quyết định chỉ hạn chế quyền sử dụng khoản tiền này, số dư sổ cái vẫn là 10.000.000 đồng và số dư khả dụng tối đa còn 6.000.000 đồng trước các khoản giữ/giới hạn khác. Ngân hàng không ghi Nợ 4.000.000 đồng rồi ghi Có vào tài khoản trung gian nếu chưa có nghiệp vụ chuyển tiền tương ứng.

Nếu quyết định yêu cầu chuyển tiền vào tài khoản phong tỏa riêng hoặc quy định sản phẩm yêu cầu hạch toán tách biệt, phải có bút toán chuyển tiền phù hợp và liên kết với căn cứ pháp lý. Khi đó cần phân biệt số dư tài khoản thanh toán với số dư ở tài khoản phong tỏa/ký quỹ.

## 7. Điều kiện và thẩm quyền giải tỏa

Ngân hàng phải xác định ai có quyền giải tỏa và bằng chứng nào đủ để thực hiện. Người tạo khoản giữ không nhất thiết là người có quyền giải tỏa; người nhận yêu cầu của khách hàng cũng không nhất thiết được phê duyệt giải phóng.

| Loại khoản | Người/căn cứ xác nhận | Bằng chứng trước khi giải tỏa |
|---|---|---|
| Phong tỏa theo quyết định | Cơ quan/người có thẩm quyền theo quyết định | Văn bản giải tỏa, sửa đổi hoặc xác nhận hiệu lực được kiểm tra |
| Giữ chỗ thẻ | Hệ thống thẻ, đơn vị chấp nhận thẻ hoặc quy tắc hết hạn được áp dụng | Thông điệp hủy/giải phóng, bản ghi quyết toán hoặc kết quả tra cứu theo mã ủy quyền |
| Giữ lệnh chuyển tiền | Hệ thống thanh toán/đơn vị xử lý và ngân hàng | Kết quả thanh toán cuối, từ chối/hủy hợp lệ hoặc xác nhận tra soát |
| Giữ ký quỹ/bảo đảm | Đơn vị quản lý hợp đồng và cấp có quyền giải chấp | Xác nhận nghĩa vụ hoàn tất, điều kiện giải chấp và phê duyệt |
| Giữ do tranh chấp | Đơn vị giải quyết khiếu nại/chargeback hoặc quyết định có thẩm quyền | Kết quả xử lý tranh chấp và số tiền cuối cùng được giải phóng/thu hồi |
| Giữ do nghi ngờ gian lận | Đơn vị kiểm soát rủi ro/tuân thủ theo phân quyền | Kết quả xác minh, quyết định gỡ hạn chế và dấu vết phê duyệt |

Nếu văn bản giải tỏa chỉ áp dụng một phần, ngân hàng phải giảm đúng số tiền và giữ phần còn lại. Nếu căn cứ có thời hạn, cần xác định cách xử lý khi hết hạn và có cần gia hạn/đánh giá lại hay không. Không tự động gia hạn một khoản giữ nếu không có căn cứ; cũng không tự động giải phóng một khoản phong tỏa pháp lý chỉ vì ngày hệ thống đến hạn khi quy định yêu cầu văn bản xác nhận.

## 8. Trạng thái chờ giải tỏa và xử lý kết quả chưa rõ

Các trạng thái nên thể hiện rõ bước đang diễn ra:

| Trạng thái | Ý nghĩa | Quyền sử dụng tiền |
|---|---|---|
| `HOLD_ACTIVE` / `BLOCK_ACTIVE` | Khoản giữ/phong tỏa đang có hiệu lực | Phần tiền bị ràng buộc chưa khả dụng |
| `RELEASE_REQUESTED` | Đã yêu cầu giải tỏa | Vẫn giữ nguyên hạn chế |
| `RELEASE_PENDING_CONFIRMATION` | Đang chờ xác nhận từ hệ thống/đối tác/cơ quan liên quan | Vẫn chưa khả dụng |
| `RELEASE_APPROVED` | Đã đủ căn cứ và được phê duyệt, chờ cập nhật cuối | Chưa nên sử dụng cho đến khi cập nhật khả dụng thành công |
| `RELEASED` | Đã giải tỏa và cập nhật thành công | Số tiền được giải tỏa trở lại khả dụng nếu không có hạn chế khác |
| `PARTIALLY_RELEASED` | Một phần đã giải tỏa, phần còn lại tiếp tục bị giữ | Chỉ phần được xác nhận giải tỏa mới khả dụng |
| `CONVERTED_TO_POSTING` | Khoản giữ đã chuyển thành giao dịch ghi sổ | Số tiền đã ghi Nợ không còn là khoản giữ |
| `EXPIRED_PENDING_REVIEW` | Đã đến mốc hết hạn nhưng cần rà soát theo quy tắc | Tiếp tục hạn chế cho đến khi xử lý theo căn cứ |
| `DISPUTED` | Có tranh chấp về căn cứ hoặc số tiền | Không giải tỏa cho đến khi có kết quả được phép |

Timeout khi gửi yêu cầu giải tỏa chỉ cho biết chưa nhận được phản hồi; không chứng minh giải tỏa thất bại. Ngân hàng phải tra cứu mã khoản giữ, mã yêu cầu giải tỏa và trạng thái cập nhật. Nếu giải tỏa đã thành công nhưng phản hồi bị mất, gửi lại cùng yêu cầu phải trả trạng thái cũ và không làm tăng số dư khả dụng lần hai.

Nếu một khoản giữ được giải tỏa một phần, yêu cầu tiếp theo phải xác định số tiền còn lại. Không gửi yêu cầu giải tỏa toàn bộ lần nữa chỉ vì kênh chưa nhận được kết quả một phần. Nếu có hai khoản giữ độc lập trên cùng tài khoản, mỗi khoản phải được xử lý theo mã riêng; không gộp hai khoản chỉ vì số tiền bằng nhau.

## 9. Giao dịch gửi lại và hai nghĩa vụ độc lập

Định danh yêu cầu là căn cứ để phân biệt retry với giao dịch mới. Không dùng riêng số tiền, tài khoản hoặc thời điểm gần nhau để kết luận hai yêu cầu là một.

| Dấu hiệu | Retry cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Mã khoản giữ/yêu cầu | Cùng mã hoặc khóa idempotency | Hai mã khác nhau |
| Căn cứ | Cùng giao dịch/ủy quyền/quyết định | Hai giao dịch hoặc nghĩa vụ riêng biệt |
| Xử lý | Trả trạng thái hiện có; không tạo thêm khoản giữ hoặc giải tỏa lần hai | Xử lý từng khoản theo căn cứ, số tiền và quyền phê duyệt riêng |
| Tác động số dư | Một lần chiếm dụng hoặc giải phóng cho cùng phần tiền | Có thể có hai phần tiền độc lập bị giữ/giải phóng |

Ví dụ, giao dịch thẻ có mã ủy quyền `AUTH-501` giữ 1.500.000 đồng. Kênh gửi lại cùng thông điệp tạo giữ do timeout. Ngân hàng phải trả trạng thái của `AUTH-501`, không giữ thêm 1.500.000 đồng. Nếu khách hàng có thêm giao dịch thẻ độc lập `AUTH-502` cũng 1.500.000 đồng, đây là khoản giữ riêng; cả hai khoản cùng làm giảm số dư khả dụng nếu đều hợp lệ.

Tương tự, một lệnh giải tỏa cùng mã được gửi lại nhiều lần chỉ giải phóng một lần. Hai văn bản giải tỏa cho hai khoản phong tỏa độc lập có thể cùng số tiền nhưng phải được xử lý riêng. Hồ sơ phải liên kết từng sự kiện giải tỏa với đúng căn cứ và khoản giữ nguồn.

## 10. Tải cao, tính đúng số dư và đối soát

Khi có nhiều giao dịch thẻ, chuyển tiền, yêu cầu phong tỏa hoặc giải tỏa cùng lúc, ngân hàng phải bảo đảm số dư khả dụng phản ánh đúng mọi khoản đang chiếm dụng. Việc tăng tốc xử lý không được làm một khoản tiền được sử dụng đồng thời cho hai giao dịch hoặc được giải phóng trước khi nghĩa vụ kết thúc.

### 10.1. Độ trễ theo từng mốc

Theo dõi riêng:

- Thời gian tiếp nhận yêu cầu tạo/sửa/giải tỏa khoản giữ.
- Thời gian xác minh căn cứ và phê duyệt.
- Thời gian áp dụng hạn chế lên số dư khả dụng.
- Thời gian nhận quyết toán hoặc kết quả từ đối tác.
- Thời gian chuyển khoản giữ thành ghi Nợ hoặc giải phóng khả dụng.
- Thời gian đồng bộ trạng thái giữa sổ phụ, hệ thống giữ tiền và kênh khách hàng.
- Thời gian đối soát và đóng ngoại lệ.

Mục tiêu p95/p99 và thời hạn tối đa phải được xác định theo loại khoản giữ và kênh phụ thuộc. Phản hồi “đã nhận yêu cầu giải tỏa” khác với “đã phê duyệt giải tỏa” và “tiền đã khả dụng”. Kênh phải hiển thị trạng thái phù hợp và có mã tra cứu.

### 10.2. Tính đúng số dư khi có giao dịch đồng thời

- Việc kiểm tra số dư khả dụng và tạo khoản giữ phải tính đến các khoản giữ/giao dịch đang xử lý khác trên cùng tài khoản.
- Hai yêu cầu độc lập không được cùng sử dụng một phần số dư cũ nếu tổng nghĩa vụ vượt số dư khả dụng/hạn mức.
- Một yêu cầu retry cùng mã không được tạo thêm khoản giữ, ghi Nợ hoặc giải phóng tiền lần hai.
- Khi khoản giữ chuyển thành ghi Nợ, phải tất toán khoản giữ tương ứng trong cùng quy trình nghiệp vụ để không trừ hai lần.
- Khi giải tỏa một phần, số dư khả dụng chỉ tăng đúng phần đã được xác nhận; phần còn lại vẫn bị hạn chế.
- Khi có phong tỏa toàn tài khoản, giao dịch ghi Nợ phải tuân thủ phạm vi cấm; các khoản ghi Có đến phải được xử lý theo quyết định và quy định áp dụng.
- Mỗi bút toán tài chính phát sinh phải cân bằng và liên kết với khoản giữ/giao dịch nguồn.

### 10.3. Đối soát khoản giữ và giải tỏa

Đối soát phải so khớp hồ sơ khoản giữ, sổ phụ tài khoản, giao dịch nguồn, bút toán, hệ thống thẻ/thanh toán và căn cứ pháp lý/hợp đồng. Cần phát hiện:

- Khoản giữ còn hiệu lực nhưng giao dịch nguồn đã quyết toán/hủy.
- Giao dịch đã ghi Nợ nhưng khoản giữ chưa tất toán.
- Khoản giữ đã giải tỏa nhưng số dư khả dụng chưa tăng.
- Số dư khả dụng tăng nhưng hồ sơ khoản giữ vẫn đang hoạt động.
- Một mã khoản giữ bị tạo nhiều lần do retry.
- Hai khoản giữ độc lập bị gộp nhầm hoặc một khoản bị bỏ sót.
- Phong tỏa bị thay đổi số tiền/phạm vi mà không có căn cứ.
- Khoản giữ hết thời hạn nhưng chưa được rà soát theo quy tắc.
- Đối tác có kết quả khác với trạng thái ghi nhận nội bộ.

Mỗi ngoại lệ phải có mã khoản giữ, mã giao dịch nguồn, số tiền, loại khoản, trạng thái ở từng hệ thống, người/đơn vị phụ trách, thời hạn và bằng chứng xử lý. Không dùng bút toán tổng hợp để làm khớp số dư khi chưa xác định được nguyên nhân. Nếu cần điều chỉnh hoặc đảo, phải có tham chiếu tới bút toán gốc, lý do và phê duyệt.

## 11. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Tạo khoản giữ chỗ 2.000.000 đồng trên tài khoản có số dư sổ cái 10.000.000 đồng | Số dư sổ cái giữ 10.000.000 đồng; số dư khả dụng giảm còn 8.000.000 đồng nếu không có hạn chế khác |
| AC-02 | Tạo phong tỏa một phần 4.000.000 đồng trên tài khoản 12.000.000 đồng | Phần bị hạn chế đúng 4.000.000 đồng; phần còn lại được đánh giá theo các điều kiện khác; không phong tỏa toàn bộ ngoài căn cứ |
| AC-03 | Tạo phong tỏa toàn tài khoản theo quyết định hợp lệ | Chặn đúng các giao dịch trong phạm vi quyết định; số dư sổ cái không tự giảm nếu chỉ là hạn chế quyền sử dụng |
| AC-04 | Tạo khoản giữ khi số dư khả dụng không đủ | Xử lý theo quy tắc loại giao dịch: từ chối/giữ một phần nếu được phép; không vượt số dư/hạn mức trái quy định |
| AC-05 | Giao dịch thẻ giữ 2.000.000 đồng, quyết toán cuối 1.800.000 đồng | Ghi Nợ 1.800.000 đồng; giải phóng 200.000 đồng; khoản giữ được tất toán; không trừ hai lần |
| AC-06 | Giao dịch thẻ bị hủy và có thông điệp giải phóng hợp lệ | Khoản giữ được giải tỏa; số dư sổ cái không đổi nếu chưa có bút toán ghi Nợ; khả dụng tăng đúng số tiền |
| AC-07 | Lệnh chuyển tiền đang giữ tiền nhưng timeout | Trạng thái giữ tiếp tục; tra cứu mã lệnh/tham chiếu; không gửi lệnh mới hoặc giải phóng trước khi rõ kết quả |
| AC-08 | Lệnh chuyển tiền bị từ chối cuối cùng | Giải tỏa khoản giữ đúng một lần; không ghi Nợ tiền chuyển nếu chưa thực hiện |
| AC-09 | Lệnh chuyển tiền đã hoàn tất | Chuyển khoản giữ thành bút toán ghi Nợ đúng số tiền; tất toán khoản giữ và cập nhật khả dụng |
| AC-10 | Có quyết định giải tỏa một phần khoản phong tỏa 10.000.000 đồng, giải tỏa 3.000.000 đồng | Chỉ 3.000.000 đồng trở lại khả dụng; 7.000.000 đồng còn lại tiếp tục bị hạn chế |
| AC-11 | Yêu cầu giải tỏa đã gửi nhưng chưa có xác nhận cuối | Trạng thái `RELEASE_PENDING_CONFIRMATION`; tiền vẫn chưa khả dụng |
| AC-12 | Giải tỏa được xác nhận và cập nhật thành công | Trạng thái `RELEASED`; số dư khả dụng tăng đúng số tiền được giải tỏa |
| AC-13 | Gửi lại cùng mã yêu cầu giải tỏa sau khi lần đầu thành công | Trả trạng thái cũ; không tăng số dư khả dụng lần hai |
| AC-14 | Hai khoản giữ độc lập cùng số tiền trên cùng tài khoản | Có hai mã khoản giữ và hai căn cứ; xử lý/giải tỏa riêng từng khoản |
| AC-15 | Phong tỏa pháp lý chưa có văn bản giải tỏa | Không giải tỏa chỉ vì khách hàng yêu cầu hoặc ngày hệ thống đến hạn nếu căn cứ yêu cầu văn bản |
| AC-16 | Khoản tiền ký quỹ đã chuyển sang tài khoản riêng | Không coi là giữ chỗ chưa ghi sổ; giải chấp phải theo hợp đồng và bút toán chuyển trả riêng |
| AC-17 | Một phần khoản giữ đã chuyển thành ghi Nợ | Cập nhật số tiền còn giữ, số đã ghi Nợ và số đã giải phóng; tổng phân bổ khớp khoản ban đầu |
| AC-18 | Hai giao dịch đồng thời cùng chiếm dụng số dư khả dụng gần hết | Không cho phép cả hai sử dụng cùng số dư cũ nếu tổng vượt số dư/hạn mức |
| AC-19 | Số dư khả dụng lệch với danh mục khoản giữ | Tạo ngoại lệ truy vết được; không tự điều chỉnh hoặc đóng hồ sơ khi chưa xác minh |
| AC-20 | Đối tác xác nhận giải phóng nhưng hệ thống nội bộ chưa cập nhật | Giữ trạng thái chờ đồng bộ; không hiển thị tiền khả dụng cho đến khi xác nhận cập nhật thành công |
| AC-21 | Khoản giữ đã hết thời hạn theo quy tắc nhưng có khả năng nhận quyết toán đến muộn | Xử lý theo chính sách thời hạn và rủi ro; lưu quyết định, không tự giải tỏa trái quy tắc |
| AC-22 | Bút toán điều chỉnh/đảo phát sinh liên quan khoản giữ | Có tham chiếu khoản giữ/giao dịch/bút toán gốc, lý do và người phê duyệt; tổng Nợ/Có cân bằng |

### Checklist dữ liệu cần có để tra soát

- Mã khách hàng, tài khoản, loại tài khoản và trạng thái tài khoản.
- Mã khoản giữ/phong tỏa và loại hạn chế.
- Căn cứ, nguồn yêu cầu, người/cơ quan yêu cầu và người phê duyệt.
- Số tiền ban đầu, số tiền còn giữ, số tiền đã ghi Nợ và số tiền đã giải phóng.
- Mã giao dịch, mã ủy quyền, mã tham chiếu đối tác hoặc mã hợp đồng nguồn.
- Ngày tạo, ngày hiệu lực, ngày hết hạn, ngày rà soát và thời điểm giải tỏa.
- Số dư sổ cái, số dư khả dụng và các khoản chiếm dụng khác tại thời điểm xử lý.
- Trạng thái yêu cầu giải tỏa, bằng chứng xác nhận và lịch sử retry.
- Bút toán Nợ/Có, tài khoản đối ứng, bút toán đảo/điều chỉnh nếu có.
- Kết quả đối soát, ngoại lệ, đơn vị phụ trách và bằng chứng đóng.

Khi các thông tin này được liên kết đầy đủ, ngân hàng có thể xác định khoản tiền đang bị hạn chế vì căn cứ nào, số dư nào thực sự có thể sử dụng, khi nào được giải tỏa và liệu khoản giữ đã chuyển thành ghi Nợ hay chưa. Mỗi thay đổi phải được phản ánh đúng vào hồ sơ và số dư, để khách hàng không bị giữ tiền quá mức hoặc sử dụng tiền trước khi nghĩa vụ được hoàn tất.
