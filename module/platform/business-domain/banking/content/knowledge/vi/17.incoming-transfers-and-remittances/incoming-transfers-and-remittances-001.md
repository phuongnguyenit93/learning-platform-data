# Tiếp nhận thông tin khoản tiền gửi đến ngân hàng

Khi ngân hàng nhận được thông tin một khoản tiền chuyển đến cho khách hàng, bộ phận tiếp nhận phải xác định khoản tiền đến từ đâu, dành cho ai, theo lệnh nào, đã được quyết toán hay mới chỉ có thông báo và có đủ điều kiện ghi Có vào tài khoản người hưởng hay không. Thông tin chuyển tiền có thể đến trước tiền thực tế; tiền có thể đã đến tài khoản thanh toán của ngân hàng nhưng chưa xác định được người hưởng; hoặc đã xác định được người hưởng nhưng tài khoản đang bị hạn chế.

Vì vậy, **nhận thông tin khoản tiền gửi đến không đồng nghĩa với ghi Có tài khoản khách hàng**. Ngân hàng phải phân biệt thông điệp/thông báo, tiền thực nhận ở hệ thống thanh toán, kết quả xác minh người hưởng, bút toán ghi sổ và số dư khả dụng. Chỉ khi đáp ứng điều kiện của phương thức thanh toán và tài khoản nhận, ngân hàng mới ghi nhận khoản tiền vào đúng tài khoản hoặc xử lý vào tài khoản chờ phù hợp.

Trong bài này, “khoản tiền gửi đến” là khoản chuyển tiền đến ngân hàng để ghi Có cho một khách hàng, bao gồm chuyển tiền nội địa và khoản kiều hối/chuyển tiền quốc tế. Quy tắc chi tiết phụ thuộc kênh thanh toán, thỏa thuận ngân hàng đại lý, loại tiền và sản phẩm tài khoản. Ngân hàng cần giữ liên kết giữa hồ sơ thông điệp, chứng từ thanh toán, tài khoản thanh toán/clearing, tài khoản chờ, tài khoản người hưởng và bút toán.

## 1. Phân biệt thông tin đến, tiền đến và ghi Có người hưởng

Một khoản chuyển tiền có thể đi qua nhiều mốc. Mỗi mốc có ý nghĩa riêng và không được dùng thay cho mốc khác.

| Mốc | Ý nghĩa | Bằng chứng cần có | Có thể sử dụng tiền không? |
|---|---|---|---|
| Nhận thông tin trước (pre-advice/remittance advice) | Ngân hàng nhận được dữ liệu dự kiến về khoản tiền sắp đến | Thông báo, mã tham chiếu, dữ liệu người gửi/người hưởng, số tiền dự kiến | Chưa, nếu chưa có tiền hoặc nghĩa vụ thanh toán cuối cùng |
| Nhận thông điệp thanh toán | Hệ thống nhận được lệnh/thông điệp từ ngân hàng gửi hoặc hệ thống thanh toán | Mã thông điệp, mã giao dịch, mã tham chiếu, thời điểm và trạng thái | Chưa mặc nhiên; thông điệp có thể mới được tiếp nhận hoặc đang xử lý |
| Nhận tiền/quyết toán | Ngân hàng nhận đã có tiền hoặc quyền nhận tiền được xác nhận qua tài khoản thanh toán/clearing/đại lý | Báo Có tài khoản thanh toán, sao kê clearing/Nostro, kết quả quyết toán hoặc xác nhận có giá trị theo tuyến | Chỉ được ghi nhận theo quy tắc thanh toán; có thể vẫn cần xác minh người hưởng và kiểm soát |
| Ghép đúng người hưởng | Dữ liệu khoản tiền được đối chiếu với tài khoản/khách hàng cụ thể | Tài khoản, tên, ngân hàng, đồng tiền, mã khách hàng và kết quả đối chiếu | Chưa nếu còn thiếu thông tin hoặc có cảnh báo cần xử lý |
| Ghi Có tài khoản khách hàng | Ngân hàng ghi nhận nghĩa vụ tiền gửi đối với người hưởng | Bút toán, sổ phụ, mã giao dịch và ngày giá trị | Tùy trạng thái tài khoản và hạn chế; số dư khả dụng có thể khác số dư sổ cái |
| Tiền khả dụng | Khoản tiền được phép sử dụng theo điều kiện tài khoản và quy định áp dụng | Số dư khả dụng sau khi tính khoản giữ, phong tỏa, ngày giá trị và giới hạn | Có, trong phạm vi được phép |

### 1.1. Thông báo trước không phải bằng chứng đã nhận tiền

Ngân hàng gửi hoặc đơn vị chuyển tiền có thể gửi thông báo trước để ngân hàng nhận chuẩn bị dữ liệu người hưởng. Thông báo này giúp tra cứu, dự báo và ghép nối khi tiền đến; nó không tự tạo ra tiền hoặc nghĩa vụ phải ghi Có ngay.

Ví dụ, khách hàng nhận được tin nhắn rằng người thân đã gửi 500 USD từ nước ngoài. Ngân hàng có thể đã nhận thông tin chuyển tiền nhưng chưa nhận quyết toán từ ngân hàng đại lý. Không được ghi Có 500 USD vào tài khoản khách hàng chỉ dựa trên tin nhắn hoặc bản thông báo trước.

### 1.2. Tiền đã đến nhưng chưa xác định được người hưởng

Ngân hàng có thể nhận được khoản quyết toán nhưng thông tin người hưởng bị thiếu, sai hoặc không khớp. Khi đó, tiền được quản lý theo quy trình khoản tiền chưa phân bổ/tài khoản chờ thích hợp, có hồ sơ và mã tham chiếu riêng. Không tự chọn tài khoản có tên gần giống để ghi Có.

### 1.3. Đã ghi Có chưa chắc đã khả dụng

Một khoản tiền có thể được ghi Có vào số dư sổ cái nhưng còn bị hạn chế do phong tỏa, giữ chỗ, kiểm tra tuân thủ hoặc điều kiện sản phẩm. Ngược lại, một số khoản chỉ được ghi Có sau khi hoàn tất kiểm tra. Ngân hàng phải phân biệt trạng thái ghi sổ với quyền sử dụng tiền; không thông báo “đã nhận và sử dụng được” nếu chỉ mới ghi nhận tiền đang chờ.

## 2. Các bên và hồ sơ của khoản tiền gửi đến

Một khoản chuyển đến có thể liên quan đến người gửi, ngân hàng gửi, ngân hàng trung gian/đại lý, hệ thống thanh toán, ngân hàng nhận và người hưởng. Trong kiều hối, đơn vị chuyển tiền hoặc đối tác chi trả có thể tham gia thêm.

| Chủ thể | Vai trò | Thông tin cần đối chiếu |
|---|---|---|
| Người gửi (Ordering Customer/Remitter) | Khởi tạo khoản chuyển | Tên, thông tin tài khoản/định danh nếu được cung cấp, quốc gia, thông tin nguồn tiền và nội dung chuyển |
| Ngân hàng gửi (Ordering Institution) | Nhận lệnh từ người gửi và gửi thanh toán | Tên/mã ngân hàng, mã tham chiếu, ngày gửi, đồng tiền và số tiền |
| Ngân hàng trung gian/đại lý | Chuyển tiếp hoặc quyết toán tiền giữa các ngân hàng | Mã định danh, chặng xử lý, phí, đồng tiền và số tiền chuyển tiếp |
| Hệ thống thanh toán | Tiếp nhận, định tuyến, bù trừ hoặc quyết toán | Mã giao dịch, mã tham chiếu, trạng thái, ngày giá trị và dữ liệu quyết toán |
| Ngân hàng nhận (Beneficiary Bank) | Nhận tiền và xử lý ghi Có người hưởng | Tài khoản thanh toán/clearing nhận tiền, dữ liệu người hưởng và kết quả ghi sổ |
| Người hưởng (Beneficiary) | Chủ thể dự kiến nhận tiền | Tên, số tài khoản, ngân hàng, đồng tiền và thông tin định danh cần thiết |
| Đơn vị chuyển/chi trả kiều hối | Tiếp nhận yêu cầu từ người gửi hoặc chi trả qua mạng lưới | Mã giao dịch kiều hối, thông tin người nhận, địa điểm/kênh chi trả và trạng thái |

### 2.1. Hồ sơ thông điệp và mã tham chiếu

Ngân hàng cần lưu các mã nhận diện do từng bên cung cấp. Tùy tuyến thanh toán có thể có mã giao dịch nội bộ, mã tham chiếu ngân hàng gửi, mã tham chiếu hệ thống thanh toán, mã thông điệp, mã giao dịch end-to-end hoặc mã theo dõi quốc tế như UETR khi phương thức hỗ trợ. Không phải giao dịch nào cũng có đầy đủ các loại mã này.

Mã tham chiếu phải được liên kết với hồ sơ giao dịch và các bút toán liên quan. Khi tra soát, số tiền và ngày giao dịch chỉ là thuộc tính hỗ trợ; không đủ để xác định duy nhất một khoản tiền đến vì nhiều khách hàng có thể nhận cùng số tiền trong cùng ngày.

### 2.2. Các trường thông tin cần tiếp nhận

| Nhóm | Trường dữ liệu thường cần có | Mục đích |
|---|---|---|
| Định danh giao dịch | Mã thông điệp, mã giao dịch, mã tham chiếu, mã end-to-end/UETR nếu có | Nhận diện, chống trùng và tra cứu từng chặng |
| Người gửi | Tên, tài khoản/định danh, địa chỉ/quốc gia nếu được cung cấp | Xác định nguồn gửi và phục vụ kiểm tra cần thiết |
| Ngân hàng gửi | Tên, mã ngân hàng, quốc gia, tài khoản thanh toán liên quan | Xác định tuyến và đối tác gửi |
| Người hưởng | Tên, số tài khoản/IBAN nếu áp dụng, ngân hàng nhận, mã chi nhánh nếu cần | Ghép khoản tiền với đúng khách hàng/tài khoản |
| Giá trị | Số tiền, đồng tiền, số tiền gốc và số tiền sau khấu trừ nếu có | Xác định khoản tiền được quyết toán và số tiền dự kiến ghi Có |
| Phí | Chỉ thị phân bổ phí, phí đã biết, khoản khấu trừ và đơn vị thu | Giải thích chênh lệch giữa tiền gửi và tiền thực nhận |
| Thời gian | Ngày gửi, ngày nhận thông điệp, ngày quyết toán, ngày giá trị và múi giờ nếu cần | Xác định thời hạn, lãi và thứ tự xử lý |
| Nội dung | Mục đích chuyển, mã hóa đơn/hợp đồng hoặc thông tin bổ sung | Hỗ trợ ghép nối và kiểm tra mục đích khi cần |
| Kiểm soát | Trạng thái xác thực, sàng lọc, tra soát, giữ/phong tỏa và phê duyệt | Xác định có được ghi Có/cho khả dụng hay không |

## 3. Quy trình tiếp nhận khoản tiền gửi đến

Ngân hàng tiếp nhận thông điệp, kiểm tra cấu trúc và mã tham chiếu, xác định tiền đã được quyết toán hay chưa, đối chiếu người hưởng, thực hiện kiểm soát cần thiết rồi ghi Có hoặc đưa vào xử lý chờ. Nếu thông tin không đủ hoặc có xung đột, khoản tiền phải được quản lý trong trạng thái chờ xác minh.

```mermaid
flowchart TD
    A[Nhận thông điệp/thông báo khoản tiền đến] --> B[Ghi nhận mã tham chiếu và dữ liệu nguồn]
    B --> C[Kiểm tra tính hợp lệ và nhận diện bản gửi lặp]
    C --> D{Thông điệp hợp lệ?}
    D -- Không --> E[Đưa vào xử lý lỗi/tra soát]
    D -- Có --> F[Kiểm tra tiền đã quyết toán/chưa]
    F --> G{Đã có tiền hoặc xác nhận quyết toán?}
    G -- Chưa --> H[Theo dõi thông báo trước/trạng thái chờ]
    G -- Có --> I[Đối chiếu người gửi, người hưởng và tài khoản]
    I --> J[Kiểm tra hạn chế, cảnh báo và yêu cầu tuân thủ]
    J --> K{Đủ điều kiện ghi Có?}
    K -- Không --> L[Quản lý tài khoản chờ/tra soát/hoàn trả theo căn cứ]
    K -- Có --> M[Tính phí, tỷ giá và số tiền ghi Có]
    M --> N[Ghi Có tài khoản người hưởng]
    N --> O[Cập nhật số dư, ngày giá trị và trạng thái]
    O --> P[Đối soát và thông báo khách hàng]
```

### 3.1. Tiếp nhận và ghi nhận thông điệp

Khi nhận thông điệp, ngân hàng ghi lại nguồn gửi, thời điểm, mã thông điệp, mã tham chiếu và nội dung gốc. Cần phân biệt thông điệp mới với bản gửi lại cùng giao dịch. Không thay đổi nội dung nguồn trước khi lưu; nếu dữ liệu được chuẩn hóa để xử lý, phải giữ được khả năng truy ngược về thông điệp ban đầu.

### 3.2. Kiểm tra thông điệp và trạng thái quyết toán

Kiểm tra các trường bắt buộc theo phương thức, định dạng tài khoản, đồng tiền, số tiền, ngân hàng gửi/nhận và trạng thái. Sau đó đối chiếu với sao kê tài khoản thanh toán, báo cáo clearing hoặc dữ liệu quyết toán. Thông điệp “đã gửi” hay “đã nhận” chưa chắc có nghĩa tiền đã đến ngân hàng nhận.

Nếu thông điệp đến trước tiền, ngân hàng lưu hồ sơ ở trạng thái chờ tiền và tiếp tục theo dõi. Nếu tiền đã đến nhưng thiếu thông điệp, cần ghép với dữ liệu thanh toán bằng tham chiếu và thông tin phù hợp; không tự ghi Có khi chưa đủ căn cứ nhận diện.

### 3.3. Đối chiếu người hưởng

Đối chiếu số tài khoản/IBAN, ngân hàng nhận, đồng tiền và tên người hưởng theo quy tắc của sản phẩm. Số tài khoản hoặc mã định danh tài khoản thường là yếu tố ghép chính; tên là yếu tố kiểm tra bổ sung. Nếu tên viết tắt, khác thứ tự hoặc có dấu khác biệt, cần áp dụng quy tắc so khớp được ngân hàng phê duyệt. Không tự sửa tên hoặc chọn tài khoản chỉ vì tên gần giống.

Nếu không xác định được người hưởng, khoản tiền chuyển sang trạng thái chờ xử lý với mã ngoại lệ. Đơn vị phụ trách liên hệ ngân hàng gửi/đối tác để yêu cầu bổ sung thông tin hoặc hướng dẫn hoàn trả theo quy tắc. Mọi thay đổi người hưởng phải có căn cứ và phê duyệt; không được thay tài khoản nhận theo yêu cầu không xác thực.

### 3.4. Kiểm tra điều kiện tài khoản và kiểm soát

Kiểm tra tài khoản nhận có tồn tại, đúng đồng tiền/sản phẩm, đang hoạt động và được phép nhận khoản tiền đó hay không. Tài khoản bị hạn chế ghi Nợ vẫn có thể được phép ghi Có tùy phạm vi hạn chế; không được mặc nhiên chặn mọi khoản tiền đến nếu quyết định chỉ hạn chế rút/chuyển ra. Ngược lại, nếu có quyết định cấm ghi Có hoặc yêu cầu xử lý riêng, phải tuân thủ đúng phạm vi.

Đối với khoản chuyển có dấu hiệu bất thường, thiếu thông tin người gửi hoặc có cảnh báo theo quy trình kiểm soát, ngân hàng chuyển sang bước xác minh/tuân thủ theo phân quyền. Việc nhận tiền ở tài khoản thanh toán của ngân hàng không đồng nghĩa được bỏ qua các kiểm tra bắt buộc trước khi ghi Có hoặc cho phép sử dụng.

### 3.5. Tính số tiền ghi Có và hoàn tất

Ngân hàng xác định số tiền thực nhận sau phí/khấu trừ và tỷ giá (nếu có), kiểm tra cách thu phí theo điều khoản, sau đó tạo bút toán ghi Có đúng tài khoản. Trạng thái giao dịch, ngày giá trị và số dư phải được cập nhật nhất quán. Nếu tiền được ghi Có nhưng còn hạn chế sử dụng, trạng thái khả dụng phải thể hiện rõ.

## 4. Quy tắc ghép khoản tiền với đúng người hưởng

Ghép sai người hưởng có thể làm tiền vào nhầm tài khoản, tiết lộ thông tin hoặc phát sinh nghĩa vụ thu hồi. Ngân hàng cần xác định quy tắc ghép theo phương thức thanh toán và dữ liệu được cung cấp.

| Trường hợp | Cách xử lý |
|---|---|
| Số tài khoản hợp lệ, tên khớp theo quy tắc | Có thể tiếp tục xử lý sau khi các kiểm tra khác đạt |
| Số tài khoản hợp lệ, tên khác biệt nhỏ do định dạng | Áp dụng quy tắc so khớp tên được phê duyệt; nếu chưa đủ chắc chắn thì chuyển kiểm tra thủ công |
| Số tài khoản không tồn tại | Không ghi Có; tra soát ngân hàng gửi và xử lý từ chối/hoàn trả |
| Tên đúng nhưng số tài khoản sai | Không tự tìm tài khoản theo tên; yêu cầu bổ sung/xác minh qua kênh hợp lệ |
| Thiếu số tài khoản nhưng có mã nhận tiền/kiều hối | Dùng mã nhận tiền và quy trình xác thực riêng của đối tác; xác minh đúng người nhận trước khi chi trả |
| Tài khoản nhận không còn hoạt động | Xử lý theo quy tắc tài khoản đóng/ngừng hoạt động; có thể cần hoàn trả hoặc tài khoản chờ |
| Một khách hàng có nhiều tài khoản | Chỉ ghi Có tài khoản được chỉ định hợp lệ; không tự chọn tài khoản mặc định nếu chỉ thị không cho phép |
| Người hưởng là tài khoản đồng sở hữu/doanh nghiệp | Kiểm tra đúng chủ thể, loại tài khoản và quyền nhận theo hồ sơ |

### 4.1. Tên người hưởng không khớp hoàn toàn

Khác biệt tên có thể do viết tắt, thứ tự họ tên, dấu tiếng Việt, tên giao dịch hoặc tên pháp lý. Ngân hàng cần phân biệt khác biệt định dạng với khác biệt chủ thể. Nếu quy tắc cho phép chuẩn hóa, hồ sơ phải lưu tên nhận được, tên chuẩn hóa, kết quả đối chiếu và tiêu chí đã áp dụng.

Nếu khác biệt làm phát sinh nghi ngờ người hưởng không đúng, phải chuyển tra soát. Không dựa vào tên gần giống hoặc số tiền để tự động ghi Có. Đối với khoản kiều hối nhận tiền mặt, việc xác minh giấy tờ và mã nhận tiền theo quy trình chi trả là điều kiện bắt buộc trước khi giao tiền.

### 4.2. Tài khoản đóng, không hoạt động hoặc bị hạn chế

Nếu tài khoản đã đóng, ngân hàng không ghi Có vào tài khoản đó như thể tài khoản còn hoạt động. Khoản tiền có thể được chuyển vào tài khoản chờ/tiền chưa phân bổ hoặc trả lại ngân hàng gửi theo quy tắc. Cần thông báo và lưu mã tra soát.

Nếu tài khoản ngủ/không hoạt động, ngân hàng áp dụng quy tắc tái kích hoạt hoặc kiểm tra bổ sung trước khi ghi Có/cho phép sử dụng. Nếu tài khoản bị phong tỏa một phần, xác định phạm vi phong tỏa và phần tiền có thể ghi Có/khả dụng. Không dùng trạng thái chung “blocked” để kết luận mọi khoản ghi Có đều bị cấm.

## 5. Kiểm tra nguồn gửi, mục đích và yêu cầu tuân thủ

Ngân hàng cần thực hiện các kiểm tra theo quy định và chính sách áp dụng cho phương thức, khách hàng, quốc gia, đồng tiền và loại giao dịch. Nội dung có thể gồm sàng lọc danh sách cấm/hạn chế, kiểm tra thông tin người gửi/người hưởng, mục đích chuyển, nguồn tiền và cảnh báo giao dịch bất thường.

| Nội dung kiểm tra | Câu hỏi nghiệp vụ | Kết quả xử lý có thể có |
|---|---|---|
| Thông tin người gửi | Có đủ thông tin theo phương thức và ngưỡng áp dụng không? | Chấp nhận, yêu cầu bổ sung hoặc chuyển kiểm tra |
| Người hưởng | Có khớp khách hàng/tài khoản nhận và hồ sơ hiện có không? | Ghi Có, chờ xác minh hoặc từ chối/hoàn trả |
| Ngân hàng/tuyến gửi | Có nằm trong tuyến hỗ trợ và đáp ứng điều kiện nhận không? | Tiếp tục, chuyển tra soát hoặc từ chối theo quy tắc |
| Mục đích chuyển | Nội dung có đủ rõ và phù hợp với thông tin yêu cầu không? | Ghi nhận, yêu cầu bổ sung hoặc kiểm tra chuyên trách |
| Sàng lọc | Có cảnh báo cần xử lý theo quy trình tuân thủ không? | Chuyển bộ phận có thẩm quyền; không tự gỡ cảnh báo |
| Tần suất/giá trị | Có dấu hiệu bất thường theo hồ sơ khách hàng và quy tắc giám sát không? | Theo dõi, yêu cầu xác minh hoặc xử lý theo quy định |
| Nguồn tiền | Có thông tin/bằng chứng cần thiết theo sản phẩm hoặc quy định không? | Chấp nhận, giữ trạng thái chờ hoặc từ chối/hoàn trả theo căn cứ |

Không được tự ý tiết lộ cho khách hàng hoặc bên gửi chi tiết cảnh báo nội bộ bị hạn chế cung cấp. Thông tin yêu cầu bổ sung phải phù hợp quy trình và thẩm quyền. Nếu có lệnh phong tỏa hoặc yêu cầu của cơ quan có thẩm quyền, ngân hàng tuân thủ đúng phạm vi và ghi nhận hồ sơ xử lý.

### 5.1. Kiểm tra không đồng nghĩa tự động giữ toàn bộ tiền

Khi khoản tiền cần xác minh, ngân hàng phải áp dụng trạng thái và phạm vi hạn chế theo căn cứ. Có trường hợp tiền chưa được ghi Có và nằm ở tài khoản chờ; có trường hợp đã ghi Có nhưng chưa khả dụng; có trường hợp chỉ một phần bị hạn chế. Không tự động phong tỏa toàn bộ tài khoản người hưởng chỉ vì một khoản tiền đến cần kiểm tra nếu căn cứ không cho phép.

### 5.2. Thời gian xử lý và hồ sơ bổ sung

Nếu cần bổ sung thông tin, hồ sơ phải ghi rõ nội dung còn thiếu, bên được yêu cầu, ngày gửi yêu cầu, thời hạn phản hồi và trạng thái. Khi nhận tài liệu, phải liên kết với mã giao dịch gốc và người kiểm tra. Nếu hết thời hạn mà không có phản hồi, xử lý theo quy tắc của tuyến thanh toán và chính sách lưu giữ/hoàn trả; không để khoản tiền ở trạng thái chờ không có chủ sở hữu xử lý.

## 6. Phí, tỷ giá và số tiền người hưởng nhận

Số tiền trên thông điệp có thể khác số tiền ngân hàng nhận và số tiền thực ghi Có do phí trung gian, phí ngân hàng nhận, chuyển đổi ngoại tệ hoặc khoản khấu trừ hợp lệ. Ngân hàng phải phân biệt số tiền gốc, số tiền quyết toán, phí từng bên và số tiền ròng ghi Có.

| Thành phần | Ý nghĩa |
|---|---|
| Số tiền trên lệnh | Số tiền người gửi yêu cầu chuyển; cần biết là gộp hay ròng |
| Số tiền quyết toán đến | Số tiền ngân hàng nhận được qua hệ thống thanh toán/tài khoản đại lý |
| Phí ngân hàng trung gian | Khoản bị khấu trừ hoặc thu riêng ở chặng trung gian |
| Phí ngân hàng nhận | Phí nhận tiền theo biểu phí/tài khoản người hưởng nếu được phép |
| Tỷ giá nhận | Tỷ giá ngân hàng nhận dùng để quy đổi sang đồng tiền tài khoản người hưởng |
| Số tiền ghi Có | Số tiền được ghi vào tài khoản người hưởng sau các khoản khấu trừ/quy đổi |
| Số dư khả dụng | Số tiền người hưởng được phép sử dụng sau khi tính hạn chế và khoản giữ |

### 6.1. Ví dụ cùng đồng tiền

Ngân hàng nhận được 1.000 USD. Phí ngân hàng trung gian đã bị khấu trừ trước đó 10 USD nên số tiền quyết toán thực đến chỉ còn 990 USD. Ngân hàng nhận thu phí 5 USD từ tiền đến theo điều khoản. Nếu không có khoản khấu trừ khác, số tiền ghi Có người hưởng là 985 USD.

Hồ sơ phải thể hiện 1.000 USD là số tiền gốc theo thông tin lệnh, 10 USD là phí trung gian, 990 USD là số tiền thực nhận tại ngân hàng nhận, 5 USD là phí ngân hàng nhận và 985 USD là số tiền ghi Có. Không ghi nhận 15 USD là thu nhập phí của ngân hàng nhận nếu 10 USD thuộc ngân hàng trung gian.

### 6.2. Quy đổi ngoại tệ

Nếu tiền đến bằng USD nhưng tài khoản người hưởng bằng VND, ngân hàng xác định tỷ giá áp dụng, thời điểm quy đổi, quy tắc làm tròn và phí chuyển đổi theo sản phẩm. Ví dụ, số tiền thực nhận là 985 USD, tỷ giá giao dịch áp dụng là 25.000 VND/USD, số tiền trước các khoản phí/khấu trừ bằng VND là 24.625.000 đồng. Nếu còn phí VND được thu riêng, phải thể hiện riêng và không trừ hai lần.

Nếu tỷ giá được khóa khi khách hàng/người hưởng chấp thuận, dùng đúng tỷ giá đó. Nếu tỷ giá được xác định khi ngân hàng nhận xử lý, phải lưu tỷ giá và thời điểm thực tế. Không dùng tỷ giá tham chiếu để thay thế tỷ giá giao dịch đã áp dụng.

### 6.3. Ngày giá trị và khả dụng

Ngày ngân hàng nhận thông điệp, ngày quyết toán, ngày giá trị và ngày ghi Có có thể khác nhau. Lãi, hạn mức hoặc khả năng sử dụng tiền phụ thuộc điều khoản sản phẩm và quy tắc thanh toán. Ngân hàng phải lưu các mốc thời gian và không mặc nhiên cho khách hàng sử dụng tiền từ ngày nhận thông báo nếu tiền chưa được quyết toán.

## 7. Ghi Có, tài khoản chờ và bút toán

Khi ngân hàng nhận tiền qua tài khoản thanh toán/clearing và xác định được người hưởng, bút toán thường ghi Nợ tài khoản tiền thanh toán/clearing phải thu hoặc tài sản tương ứng, ghi Có tiền gửi khách hàng. Nếu chưa xác định được người hưởng, ngân hàng có thể ghi Có tài khoản phải trả/khoản tiền chưa phân bổ thay vì ghi Có một khách hàng cụ thể.

Sơ đồ tài khoản cụ thể phụ thuộc mô hình quyết toán và quy định kế toán của ngân hàng. Các bút toán dưới đây là minh họa nguyên tắc.

### 7.1. Tiền đến và ghép đúng tài khoản người hưởng

Ngân hàng nhận 100.000.000 đồng qua hệ thống thanh toán và ghi Có tài khoản người hưởng đủ 100.000.000 đồng, không thu phí:

| Tài khoản | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---:|---:|---|
| Tiền thanh toán liên ngân hàng/clearing phải thu | 100.000.000 |  | Ghi nhận tiền/quyền nhận tiền đã quyết toán |
| Tiền gửi khách hàng người hưởng |  | 100.000.000 | Tăng nghĩa vụ tiền gửi của ngân hàng đối với khách hàng |
| **Tổng** | **100.000.000** | **100.000.000** | **Tổng Nợ bằng tổng Có** |

Sau ghi sổ, số dư sổ cái tiền gửi tăng 100.000.000 đồng. Số dư khả dụng có thể thấp hơn nếu tài khoản có khoản giữ, phong tỏa hoặc điều kiện khác.

### 7.2. Tiền đến nhưng chưa xác định được người hưởng

Ngân hàng nhận 100.000.000 đồng nhưng thông tin tài khoản người hưởng không hợp lệ. Nếu mô hình kế toán yêu cầu ghi nhận tiền nhận được và nghĩa vụ phải trả chưa xác định, bút toán minh họa:

| Tài khoản | Nợ (VND) | Có (VND) | Ý nghĩa |
|---|---:|---:|---|
| Tiền thanh toán liên ngân hàng/clearing | 100.000.000 |  | Tiền đã nhận/quyết toán |
| Phải trả tiền chuyển đến chưa phân bổ |  | 100.000.000 | Nghĩa vụ đang chờ xác định người hưởng hoặc hoàn trả |
| **Tổng** | **100.000.000** | **100.000.000** | **Tổng Nợ bằng tổng Có** |

Khi xác định đúng người hưởng và đủ điều kiện ghi Có, bút toán chuyển từ khoản chưa phân bổ sang tiền gửi khách hàng:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Phải trả tiền chuyển đến chưa phân bổ | 100.000.000 |  |
| Tiền gửi khách hàng người hưởng |  | 100.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Không ghi Nợ tài khoản clearing lần thứ hai khi chuyển khoản từ chờ sang tài khoản khách hàng; tiền đã được ghi nhận ở bước nhận quyết toán.

### 7.3. Ghi Có sau khi khấu trừ phí nhận tiền

Ngân hàng nhận 100.000.000 đồng và thu phí 20.000 đồng từ tiền đến theo điều khoản:

| Tài khoản | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền thanh toán liên ngân hàng/clearing | 100.000.000 |  |
| Tiền gửi khách hàng người hưởng |  | 99.980.000 |
| Thu nhập phí dịch vụ |  | 20.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Nếu phí được thu riêng sau khi ghi Có đủ 100.000.000 đồng, phải ghi nhận hai giao dịch: ghi Có tiền gửi 100.000.000 đồng và ghi Nợ tiền gửi 20.000 đồng/Có thu nhập phí 20.000 đồng theo cơ chế được chấp thuận. Không vừa khấu trừ 20.000 đồng từ tiền đến vừa ghi Nợ phí riêng.

### 7.4. Ghi Có ngoại tệ vào tài khoản VND

Nếu ngân hàng nhận 1.000 USD và quy đổi sang VND theo tỷ giá 25.000 VND/USD, số tiền trước phí là 25.000.000 đồng. Bút toán minh họa cần ghi nhận tài sản ngoại tệ/tiền thanh toán USD và nghĩa vụ tiền gửi VND theo sơ đồ kế toán, đồng thời ghi nhận chênh lệch quy đổi nếu có. Không ghi nhận 1.000 USD và 25.000.000 VND như hai khoản Có độc lập cho cùng một giao dịch.

### 7.5. Tiền đã ghi Có nhưng bị hạn chế

Nếu quy tắc cho phép ghi Có nhưng hạn chế sử dụng, số dư sổ cái tăng theo bút toán; số dư khả dụng không tăng tương ứng phần bị giữ/phong tỏa. Nếu khoản tiền chưa đủ điều kiện ghi Có, quản lý ở tài khoản chờ theo mô hình kế toán. Hai cách xử lý khác nhau và phải được xác định theo căn cứ cụ thể.

## 8. Kiều hối và khoản tiền nhận qua đối tác chi trả

Kiều hối có thể được nhận vào tài khoản ngân hàng hoặc chi trả tiền mặt qua mạng lưới đối tác. Với nhận vào tài khoản, quy trình ghép người hưởng và ghi Có tương tự khoản chuyển quốc tế nhưng có thể có mã giao dịch riêng của đơn vị chuyển tiền. Với chi trả tiền mặt, ngân hàng phải xác thực người nhận, mã giao dịch, giấy tờ và trạng thái khoản tiền trước khi giao tiền.

| Nội dung | Nhận vào tài khoản | Nhận tiền mặt |
|---|---|---|
| Định danh người hưởng | Tài khoản, tên, ngân hàng và thông tin khách hàng | Mã nhận tiền, giấy tờ định danh, thông tin người gửi và người nhận |
| Bằng chứng tiền đến | Quyết toán vào tài khoản thanh toán/đại lý hoặc xác nhận hợp lệ của đối tác | Xác nhận khoản tiền đã được cấp cho điểm chi trả và có thể chi theo quy tắc |
| Sự kiện hoàn tất | Ghi Có tài khoản người hưởng | Giao tiền mặt và xác nhận nhận tiền |
| Bút toán | Nợ tài khoản thanh toán/clearing, Có tiền gửi khách hàng hoặc khoản chờ | Nợ tài khoản thanh toán/đại lý phải thu, Có tiền mặt tại quỹ theo sơ đồ kế toán |
| Ngoại lệ | Sai tài khoản, sai tên, tài khoản đóng, thiếu thông tin | Sai mã, giấy tờ không khớp, đã chi trả trước đó, người nhận không đủ điều kiện |

### 8.1. Xác minh người nhận tiền mặt

Ngân hàng/đại lý chi trả phải kiểm tra mã giao dịch, trạng thái chưa chi trả, giấy tờ định danh và các điều kiện của chương trình. Mã nhận tiền đơn lẻ không đủ nếu quy trình yêu cầu xác minh danh tính. Nếu người đến nhận không đúng người hưởng và không có ủy quyền hợp lệ, không giao tiền.

Sau khi giao tiền, phải ghi nhận mã giao dịch đã chi trả, số tiền/đồng tiền, thời điểm, điểm chi trả, nhân viên và xác nhận nhận tiền. Retry hoặc truy vấn lại cùng mã sau khi đã chi trả phải trả trạng thái đã chi, không chi lần nữa.

### 8.2. Người hưởng yêu cầu thay đổi tài khoản hoặc người nhận

Thay đổi người hưởng hoặc tài khoản nhận là thay đổi quan trọng. Ngân hàng không tự chuyển khoản tiền sang tài khoản khác chỉ dựa trên cuộc gọi hoặc email không xác thực. Cần yêu cầu ngân hàng gửi/đối tác điều chỉnh lệnh theo quy trình và lưu căn cứ, người phê duyệt, trạng thái lệnh gốc và lệnh thay thế nếu được phép.

## 9. Ngoại lệ và cách xử lý

| Ngoại lệ | Rủi ro | Hướng xử lý |
|---|---|---|
| Có thông báo nhưng chưa có tiền/quyết toán | Ghi Có tiền chưa thực nhận | Giữ trạng thái thông báo trước; theo dõi mã tham chiếu và không ghi Có khách hàng |
| Tiền đã đến nhưng thiếu thông tin người hưởng | Ghi Có nhầm tài khoản hoặc treo không kiểm soát | Ghi nhận khoản chưa phân bổ theo quy trình; yêu cầu bổ sung/tra soát và có đơn vị phụ trách |
| Số tài khoản không tồn tại | Tiền không thể ghi Có đúng người | Từ chối/hoàn trả theo tuyến, lưu lý do và mã tham chiếu |
| Tên người hưởng không khớp | Rủi ro chuyển nhầm người | Áp dụng quy tắc so khớp; chuyển xác minh khi không đủ chắc chắn |
| Tài khoản người hưởng đã đóng | Ghi Có vào tài khoản không còn hoạt động | Không ghi Có như tài khoản đang hoạt động; xử lý tài khoản chờ/hoàn trả theo quy tắc |
| Tài khoản bị phong tỏa/hạn chế | Ghi Có hoặc giải phóng tiền sai phạm vi | Kiểm tra căn cứ và phạm vi; phân biệt quyền ghi Có với quyền sử dụng/ghi Nợ |
| Thông điệp đến lặp | Ghi Có hai lần | Nhận diện cùng giao dịch theo mã và nội dung; trả trạng thái cũ, không ghi Có lại |
| Hai khoản chuyển độc lập cùng số tiền/người gửi | Gộp nhầm hai khoản hợp lệ | Dựa trên mã tham chiếu/giao dịch riêng; xử lý và ghi Có từng khoản |
| Số tiền thực nhận khác số tiền thông điệp | Không giải thích được phí hoặc thiếu tiền | Đối chiếu từng chặng, phí, tỷ giá và chứng từ quyết toán |
| Đồng tiền đến khác đồng tiền tài khoản | Quy đổi sai hoặc ghi sai đơn vị tiền | Xác định đồng tiền thanh toán, tỷ giá, thời điểm và quy tắc làm tròn trước khi ghi Có |
| Tiền đến nhưng có cảnh báo tuân thủ | Ghi Có/cho sử dụng khi chưa đủ điều kiện | Chuyển đơn vị có thẩm quyền; áp dụng trạng thái hạn chế theo căn cứ |
| Đã ghi Có nhưng thông báo phản hồi bị mất | Ghi Có lần hai khi retry | Tra cứu bút toán/mã giao dịch; trả kết quả cũ và đồng bộ trạng thái |
| Đã nhận tiền nhưng bút toán chưa ghi | Tiền thanh toán không khớp nghĩa vụ khách hàng/chờ | Đối chiếu tài khoản clearing và hồ sơ; ghi nhận khoản chờ hoặc ghi Có theo thẩm quyền |
| Hoàn trả sau khi ghi Có | Ghi Nợ lại sai hoặc không có căn cứ | Xử lý theo quy trình thu hồi/hoàn trả, thỏa thuận và quy định; không tự trừ tài khoản không đủ quyền |

### 9.1. Khoản tiền chưa phân bổ

Khoản tiền chưa phân bổ phải có mã hồ sơ, số tiền, đồng tiền, ngày nhận, mã tham chiếu, lý do chưa ghi Có, đơn vị xử lý và thời hạn rà soát. Cần theo dõi tuổi khoản tiền chờ và trạng thái yêu cầu bổ sung. Không để khoản tiền treo trong tài khoản tổng hợp mà không có danh sách chi tiết từng giao dịch.

Khi xác định được người hưởng, chuyển khoản từ tài khoản chờ sang tài khoản tiền gửi bằng bút toán có tham chiếu. Nếu phải hoàn trả, tạo giao dịch hoàn trả riêng theo quy tắc và giữ liên kết với khoản tiền nhận ban đầu.

### 9.2. Hoàn trả và thu hồi tiền đã ghi Có

Nếu khoản tiền đã ghi Có nhầm, ngân hàng phải xác định căn cứ thu hồi, tình trạng sử dụng tiền, quyền ghi Nợ và quy định liên quan. Không tự động ghi Nợ tài khoản khách hàng chỉ vì ngân hàng gửi yêu cầu thu hồi; phải xác minh lệnh, căn cứ và quyền thực hiện. Nếu cần khách hàng chấp thuận hoặc có quyết định có thẩm quyền, phải hoàn tất trước khi thu hồi.

Nếu ngân hàng nhận phải trả lại khoản tiền chưa ghi Có, sử dụng tài khoản chờ/clearing và giao dịch hoàn trả liên kết mã gốc. Nếu tiền đã ghi Có và được khách hàng sử dụng, việc thu hồi có thể cần quy trình khiếu nại/đòi hoàn trả riêng; không coi như xóa dòng ghi Có ban đầu.

## 10. Retry cùng khoản tiền đến và hai khoản chuyển độc lập

Một thông điệp có thể được gửi lại do timeout, lỗi kết nối hoặc cơ chế truyền lại của hệ thống. Ngân hàng phải nhận diện đây là cùng một khoản chuyển hay một khoản mới. Không dùng riêng người gửi, số tiền và ngày nhận để kết luận hai thông điệp là một.

| Tiêu chí | Retry cùng khoản tiền | Hai khoản chuyển độc lập |
|---|---|---|
| Mã tham chiếu | Cùng mã giao dịch/tham chiếu/end-to-end/UETR theo tuyến | Mỗi khoản có mã tham chiếu riêng |
| Nội dung | Khớp người gửi, người hưởng, số tiền, đồng tiền và thông tin nguồn | Có thể giống nhau nhưng có hai lệnh/tham chiếu riêng |
| Xử lý | Tra cứu hồ sơ hiện có; ghi nhận lần nhận lại thông điệp nhưng không tạo nghĩa vụ ghi Có mới | Tạo hồ sơ riêng và xử lý từng khoản theo điều kiện |
| Bút toán | Tối đa một lần ghi nhận tiền đến và một lần ghi Có cho cùng khoản | Có thể có hai lần ghi nhận tiền và hai lần ghi Có độc lập |
| Đối soát | Liên kết mọi bản gửi lại với giao dịch gốc | Đối chiếu từng mã tham chiếu và dòng tiền riêng |

### 10.1. Ví dụ thông điệp gửi lại

Ngân hàng nhận thông điệp khoản tiền 30.000.000 đồng, mã tham chiếu `IN-1001`. Tiền đã được quyết toán và ngân hàng đã ghi Có tài khoản người hưởng. Do hệ thống gửi không nhận được xác nhận, thông điệp `IN-1001` được gửi lại.

Ngân hàng nhận phải nhận diện cùng mã tham chiếu và cùng nội dung, trả trạng thái đã xử lý và liên kết lần gửi lại với hồ sơ cũ. Không ghi Có thêm 30.000.000 đồng và không tạo thêm một khoản phí nhận tiền cho cùng giao dịch. Nếu cùng mã tham chiếu nhưng số tiền hoặc người hưởng khác, phải đưa vào ngoại lệ xung đột dữ liệu, không tự coi là bản gửi lại hợp lệ.

### 10.2. Ví dụ hai khoản chuyển độc lập cùng số tiền

Một khách hàng nhận hai khoản chuyển độc lập, mỗi khoản 30.000.000 đồng, từ cùng một người gửi trong cùng ngày. Hai lệnh có mã tham chiếu `IN-2001` và `IN-2002`, có hai dòng quyết toán riêng. Ngân hàng phải tạo hai hồ sơ, đối chiếu và ghi Có tổng cộng 60.000.000 đồng nếu cả hai đều hợp lệ.

Không gộp hai khoản thành một chỉ vì người gửi, người hưởng và số tiền giống nhau. Ngược lại, nếu cùng một khoản có nhiều bản thông điệp do retry, chỉ ghi nhận một lần. Mã tham chiếu riêng và bằng chứng quyết toán là căn cứ chính để phân biệt.

### 10.3. Phát hiện trùng khi thiếu mã tham chiếu

Nếu phương thức không cung cấp mã tham chiếu ổn định, ngân hàng có thể sử dụng tổ hợp dữ liệu để phát hiện khả năng trùng: ngân hàng gửi, tài khoản nguồn, tài khoản hưởng, số tiền, đồng tiền, ngày giá trị và nội dung. Đây chỉ là dấu hiệu để kiểm tra, không phải căn cứ tự động gộp hai khoản độc lập. Khi nghi ngờ trùng, phải tra soát nguồn gửi hoặc hệ thống thanh toán trước khi quyết định ghi Có.

## 11. Đối soát khoản tiền đến

Đối soát phải nối được thông tin chuyển tiền với dòng tiền thực tế và bút toán ghi Có người hưởng. Với chuyển nội địa, nguồn có thể gồm thông điệp thanh toán, báo cáo clearing và sổ phụ tài khoản thanh toán. Với chuyển quốc tế, cần thêm sao kê tài khoản Nostro/đại lý, thông điệp giữa các ngân hàng và dữ liệu phí/tỷ giá.

| Nguồn đối chiếu | Nội dung cần khớp |
|---|---|
| Thông điệp đến | Mã tham chiếu, người gửi, người hưởng, số tiền, đồng tiền, ngân hàng gửi và ngày giá trị |
| Báo cáo quyết toán/clearing | Số tiền thực nhận, ngày quyết toán, mã thành viên và trạng thái |
| Tài khoản Nostro/đại lý | Dòng tiền thực nhận, đồng tiền, phí bị trừ và mã tham chiếu |
| Hồ sơ người hưởng | Tài khoản, tên, trạng thái, đồng tiền và hạn chế hiện tại |
| Hồ sơ khoản chờ | Mã khoản chưa phân bổ, lý do, số tiền, tuổi khoản và đơn vị xử lý |
| Sổ phụ người hưởng | Dòng ghi Có, phí, ngày hạch toán, ngày giá trị và số dư sau giao dịch |
| Sổ cái | Tài khoản thanh toán/clearing, tiền gửi khách hàng, khoản phải trả chưa phân bổ, phí và chênh lệch tỷ giá |
| Hồ sơ tra soát/hoàn trả | Yêu cầu bổ sung, phản hồi đối tác, kết quả cuối và bút toán hoàn trả |

### 11.1. Các điểm đối soát bắt buộc

- Mỗi khoản tiền quyết toán phải được ghép với một hồ sơ thông điệp hoặc hồ sơ khoản chờ có mã riêng.
- Tổng tiền nhận trên tài khoản thanh toán phải đối chiếu với tổng ghi Có người hưởng, khoản chưa phân bổ, phí được khấu trừ và các khoản điều chỉnh hợp lệ.
- Mỗi khoản ghi Có người hưởng phải có căn cứ về tiền đến hoặc nghĩa vụ thanh toán hợp lệ theo phương thức.
- Khoản tiền đã chuyển từ tài khoản chờ sang tiền gửi không được tiếp tục tồn tại như nghĩa vụ chưa phân bổ.
- Phí ngân hàng trung gian, phí ngân hàng nhận và chênh lệch tỷ giá phải có nguồn xác định; không gộp vào một khoản không giải thích được.
- Khoản hoàn trả phải liên kết với giao dịch nhận ban đầu và thể hiện số tiền thực trả.
- Các bản thông điệp gửi lại không tạo thêm dòng tiền hoặc bút toán.
- Hai khoản chuyển độc lập có hai mã tham chiếu phải được đối chiếu riêng, kể cả khi số tiền giống nhau.

### 11.2. Giao dịch chưa rõ kết quả

Nếu thông điệp báo đã gửi nhưng tài khoản thanh toán chưa có dòng tiền, tiếp tục theo dõi trạng thái và tra cứu mã tham chiếu. Nếu tài khoản thanh toán có tiền nhưng không có thông điệp phù hợp, ghi nhận vào quy trình khoản tiền chưa phân bổ và yêu cầu dữ liệu bổ sung. Nếu thông điệp và tiền đều có nhưng bút toán ghi Có chưa xuất hiện, xác định giao dịch đang chờ ở bước nào và đơn vị chịu trách nhiệm.

Không tự ghi Có dựa trên một nguồn dữ liệu đơn lẻ khi trạng thái quyết toán còn mâu thuẫn. Cũng không trả lại tiền chỉ vì chưa ghép được người hưởng nếu quy tắc yêu cầu chờ bổ sung thông tin hoặc có thể xác minh qua đối tác. Quyết định tiếp tục giữ ở tài khoản chờ, ghi Có, từ chối hay hoàn trả phải có căn cứ và thời hạn xử lý.

## 12. Tải cao, độ trễ và tính đúng của số dư

Cuối ngày, sau giờ cắt lệnh, kỳ trả lương hoặc các đợt kiều hối, số lượng thông điệp và khoản tiền đến có thể tăng mạnh. Ngân hàng phải xử lý nhanh nhưng không được ghi Có trùng, ghi sai người hưởng hoặc làm sai số dư vì thông điệp đến lặp hay kết quả thanh toán chưa rõ.

### 12.1. Độ trễ theo mốc nghiệp vụ

Theo dõi riêng:

- Thời gian nhận và lưu thông điệp.
- Thời gian xác thực cấu trúc, kiểm tra mã tham chiếu và phát hiện bản gửi lặp.
- Thời gian đối chiếu trạng thái quyết toán với tài khoản thanh toán/clearing/Nostro.
- Thời gian ghép người hưởng và kiểm tra trạng thái tài khoản.
- Thời gian xử lý cảnh báo/tuân thủ hoặc yêu cầu bổ sung.
- Thời gian tính phí, tỷ giá và ghi Có tài khoản khách hàng.
- Thời gian cập nhật số dư khả dụng, thông báo và đối soát ngoại lệ.

Mục tiêu p95/p99 và thời hạn tối đa cần được xác định theo kênh, loại tiền, tuyến thanh toán và mức phụ thuộc đối tác. Phản hồi “đã nhận thông điệp” khác “đã nhận quyết toán”; “đã nhận quyết toán” khác “đã ghi Có người hưởng”; “đã ghi Có” khác “đã khả dụng”. Nếu xử lý bất đồng bộ, khách hàng và đơn vị vận hành cần mã tra cứu ổn định cùng trạng thái hiện tại.

### 12.2. Tính đúng của số dư và chống ghi Có trùng

- Mỗi khoản chuyển đến chỉ được ghi Có một lần cho cùng mã giao dịch/tham chiếu.
- Bản gửi lại cùng mã phải được liên kết với hồ sơ cũ; không tạo thêm khoản phải trả hoặc bút toán ghi Có.
- Hai khoản độc lập phải được ghi nhận riêng, kể cả khi cùng người gửi, người hưởng, số tiền và ngày nhận.
- Chỉ ghi Có khi có căn cứ tiền đã đến/quyền nhận tiền hợp lệ và người hưởng được xác định đúng.
- Nếu tiền đã vào tài khoản chờ, chuyển sang tài khoản khách hàng phải giảm khoản chờ tương ứng; không ghi nhận tiền lần hai ở tài khoản clearing.
- Nếu ghi Có nhưng còn hạn chế, số dư sổ cái và số dư khả dụng phải phản ánh đúng phạm vi hạn chế.
- Phí và tỷ giá phải được áp dụng đúng một lần, đúng đồng tiền và phiên bản điều khoản.
- Giao dịch hoàn trả/điều chỉnh phải tham chiếu giao dịch gốc và không xóa lịch sử.
- Xử lý đồng thời nhiều khoản tiền đến cùng tài khoản phải cập nhật số dư và hạn mức nhất quán.

### 12.3. Đối soát liên tục và cuối ngày

Không chờ đến cuối ngày mới xử lý các khoản tiền có trạng thái chưa rõ hoặc giá trị lớn. Đối soát trong ngày cần phát hiện khoản tiền đã quyết toán nhưng chưa ghi Có, khoản đã ghi Có nhưng chưa có bằng chứng quyết toán, khoản chờ quá hạn và bản gửi lặp.

Cuối ngày cần so sánh tổng tiền theo thông điệp, tổng tiền thực nhận qua clearing/Nostro, tổng ghi Có người hưởng, tổng khoản chưa phân bổ, tổng phí/khấu trừ và tổng hoàn trả. Danh sách ngoại lệ phải có mã giao dịch, số tiền, đồng tiền, trạng thái từng nguồn, tuổi ngoại lệ, đơn vị phụ trách và mốc xử lý tiếp theo. Không đóng đối soát chỉ vì tổng tiền bằng nhau nếu các giao dịch thành phần chưa được ghép đúng.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Nhận thông báo trước về khoản tiền đến nhưng chưa có quyết toán | Lưu thông tin và mã tham chiếu ở trạng thái chờ; không ghi Có tài khoản khách hàng |
| AC-02 | Nhận thông điệp thanh toán hợp lệ và tiền đã quyết toán | Có hồ sơ thông điệp, bằng chứng quyết toán và trạng thái để tiếp tục ghép người hưởng |
| AC-03 | Thông điệp báo đã gửi nhưng chưa có tiền ở tài khoản thanh toán | Không ghi Có; theo dõi/tra soát theo mã tham chiếu |
| AC-04 | Tiền đã đến nhưng thiếu thông tin người hưởng | Ghi nhận vào khoản tiền chưa phân bổ theo quy trình; có mã hồ sơ, số tiền, tuổi khoản và đơn vị phụ trách |
| AC-05 | Số tài khoản người hưởng hợp lệ và thông tin khớp | Ghi Có đúng tài khoản sau khi các kiểm tra khác đạt; bút toán và sổ phụ liên kết mã giao dịch |
| AC-06 | Tên người hưởng khác biệt nhỏ do định dạng | Áp dụng quy tắc so khớp đã phê duyệt; lưu dữ liệu gốc/chuẩn hóa; chuyển kiểm tra nếu chưa đủ chắc chắn |
| AC-07 | Tên người hưởng đúng nhưng số tài khoản không tồn tại | Không tự tìm tài khoản theo tên; chuyển tra soát/từ chối/hoàn trả theo quy tắc |
| AC-08 | Tài khoản người hưởng đã đóng | Không ghi Có như tài khoản đang hoạt động; xử lý tài khoản chờ hoặc hoàn trả có tham chiếu |
| AC-09 | Tài khoản nhận bị hạn chế ghi Nợ nhưng vẫn được phép ghi Có | Áp dụng đúng phạm vi; ghi Có nếu đủ điều kiện nhưng số dư khả dụng phản ánh hạn chế |
| AC-10 | Tài khoản bị quyết định cấm ghi Có hoặc yêu cầu xử lý riêng | Không ghi Có trái phạm vi; chuyển xử lý theo căn cứ và thẩm quyền |
| AC-11 | Khoản tiền đến bằng USD, tài khoản người hưởng bằng VND | Lưu số tiền/đồng tiền gốc, tỷ giá, thời điểm, quy tắc làm tròn và số tiền VND ghi Có |
| AC-12 | Có phí trung gian và phí ngân hàng nhận | Phân biệt đơn vị thu, số tiền từng phí và số tiền thực ghi Có; không ghi nhận sai phí trung gian là thu nhập ngân hàng nhận |
| AC-13 | Khoản tiền đến có cảnh báo cần kiểm tra tuân thủ | Chuyển đúng đơn vị có thẩm quyền; không tự gỡ cảnh báo hoặc cho sử dụng tiền trái quy trình |
| AC-14 | Khoản tiền được ghi Có nhưng đang bị hạn chế sử dụng | Số dư sổ cái tăng đúng; số dư khả dụng phản ánh khoản phong tỏa/giữ và trạng thái được thông báo đúng |
| AC-15 | Tiền đến chưa xác định người hưởng được ghi nhận vào tài khoản chờ | Bút toán Nợ clearing/Có khoản phải trả chưa phân bổ cân bằng; hồ sơ có mã tham chiếu |
| AC-16 | Khoản chờ được ghép đúng người hưởng | Ghi Nợ khoản phải trả chưa phân bổ/Có tiền gửi khách hàng; không ghi Nợ clearing lần hai |
| AC-17 | Khoản chờ được hoàn trả cho ngân hàng gửi | Giao dịch hoàn trả có tham chiếu gốc, số tiền/đồng tiền và bút toán đối ứng; khoản chờ được tất toán |
| AC-18 | Thông điệp cùng mã tham chiếu được gửi lại sau khi đã ghi Có | Trả trạng thái giao dịch cũ; không tạo bút toán ghi Có hoặc phí nhận tiền lần hai |
| AC-19 | Cùng mã tham chiếu nhưng số tiền/người hưởng khác | Phát hiện xung đột; đưa vào ngoại lệ, không tự coi là retry hợp lệ |
| AC-20 | Hai khoản chuyển độc lập cùng số tiền, người gửi và người hưởng | Xử lý theo hai mã tham chiếu riêng; nếu hợp lệ thì ghi Có hai lần và đối soát riêng |
| AC-21 | Không có mã tham chiếu ổn định và phát hiện khả năng trùng | Dùng thuộc tính hỗ trợ để cảnh báo/tra soát; không tự động gộp hai khoản độc lập |
| AC-22 | Kiều hối nhận tiền mặt qua đối tác | Xác minh mã giao dịch, giấy tờ và trạng thái chưa chi; ghi nhận giao tiền và quỹ đúng một lần |
| AC-23 | Khách hàng yêu cầu thay đổi tài khoản/người hưởng sau khi lệnh đã gửi | Chỉ thay đổi theo quy trình và xác nhận của ngân hàng gửi/đối tác; lưu chỉ thị và phê duyệt |
| AC-24 | Tiền đến và ghi Có đã thành công nhưng phản hồi bị timeout | Retry cùng mã trả kết quả cũ; không ghi Có lần hai |
| AC-25 | Tài khoản clearing có tiền nhưng thiếu thông điệp tương ứng | Đưa vào khoản chờ/ngoại lệ, tra soát và có người phụ trách; không tự ghi Có khách hàng |
| AC-26 | Thông điệp có nhưng bút toán ghi Có chưa xuất hiện sau thời hạn | Tạo ngoại lệ theo mã giao dịch; xác minh trạng thái và xử lý đúng một lần |
| AC-27 | Nhiều khoản tiền đến cùng lúc vào một tài khoản | Số dư sổ cái/khả dụng được cập nhật nhất quán; không bỏ sót hoặc ghi Có trùng |
| AC-28 | Tải cao với nhiều bản gửi lại cùng mã | Mỗi khoản chỉ có một lần ghi nhận tiền và một lần ghi Có; p95/p99 đạt mục tiêu theo tuyến |
| AC-29 | Đối soát cuối ngày có khoản chưa phân bổ | Có danh sách từng khoản, số tiền, mã tham chiếu, tuổi khoản và đơn vị xử lý; tổng tiền khớp tài khoản chờ |
| AC-30 | Đối soát cuối ngày có chênh lệch phí/tỷ giá | Phân loại theo ngân hàng thu, đồng tiền, tỷ giá và ngày giá trị; không bù trừ tổng hợp không có tham chiếu |

### Checklist dữ liệu cần có để tra soát khoản tiền đến

- Mã thông điệp, mã giao dịch, mã tham chiếu hệ thống thanh toán và mã end-to-end/UETR nếu có.
- Người gửi, ngân hàng gửi, ngân hàng trung gian/đại lý và thông tin người hưởng.
- Số tài khoản/IBAN, ngân hàng nhận, đồng tiền và trạng thái tài khoản người hưởng.
- Số tiền gốc, số tiền quyết toán thực nhận, phí từng chặng, tỷ giá và số tiền ghi Có.
- Ngày gửi, ngày nhận thông điệp, ngày quyết toán, ngày giá trị và ngày hạch toán.
- Bằng chứng quyết toán qua clearing/Nostro/tài khoản đại lý.
- Kết quả đối chiếu người hưởng, trạng thái tuân thủ, phong tỏa/giữ và phê duyệt.
- Mã khoản chờ nếu chưa phân bổ, lý do, tuổi khoản và đơn vị phụ trách.
- Bút toán Nợ/Có, tài khoản clearing, tài khoản chờ, tiền gửi khách hàng và phí.
- Lịch sử retry, từ chối, hoàn trả, điều chỉnh và kết quả đối soát.

Khi các dữ liệu này được liên kết đầy đủ, ngân hàng có thể xác định khoản tiền đã được thông báo hay đã thực sự quyết toán, người hưởng có được ghép đúng không, số tiền nào được ghi Có và số tiền nào được phép sử dụng. Một thông điệp gửi lại không tạo thêm lần ghi Có; hai khoản chuyển độc lập vẫn được xử lý riêng. Mọi khoản tiền chưa rõ kết quả phải có mã tham chiếu, trạng thái, người phụ trách và kết quả đối soát trước khi đóng hồ sơ.
