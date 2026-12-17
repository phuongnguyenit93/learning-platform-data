# Thu tiền qua đại lý, ngân hàng, cổng thanh toán và trích nợ

> **Trọng tâm:** Một khoản tiền được khởi tạo, bị trừ khỏi tài khoản, được doanh nghiệp bảo hiểm chấp nhận và được phân bổ vào kỳ phí là những sự kiện khác nhau. Phân tích đúng phải nối được các sự kiện này với đúng nghĩa vụ phí, nhưng không tự suy ra rằng hợp đồng hoặc mọi quyền lợi đã có hiệu lực.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng, người nộp tiền và chủ tài khoản trích nợ.
2. Mô tả luồng thu tiền riêng cho đại lý, ngân hàng, cổng thanh toán và trích nợ tự động.
3. Xác định bằng chứng nào đủ để ghi nhận khoản thu, bằng chứng nào chỉ đủ để mở tra soát.
4. Tách trạng thái giao dịch tiền, phân bổ nghĩa vụ phí và hiệu lực bảo hiểm.
5. Xử lý kết quả đến chậm, giao dịch trùng, thiếu hoặc thừa phí, thu nhầm hợp đồng và hoàn tiền mà không làm mất dấu vết.
6. Thiết kế các quy tắc đối soát và tiêu chí nghiệm thu có thể kiểm chứng bằng số tiền, thời điểm và mã tham chiếu.
7. Bàn giao đúng dữ kiện cho bộ phận hợp đồng hoặc bồi thường, không dùng kết quả thanh toán thay cho quyết định bảo hiểm.

Bài học thuộc nghiệp vụ thu phí bảo hiểm. Nội dung đi sâu vào khác biệt giữa các kênh thu, bằng chứng thu tiền, phân bổ phí và các tình huống giao nhau với quản lý hợp đồng. Không trình bày lại kỹ thuật BA cơ bản và không hướng dẫn triển khai một cổng thanh toán thực tế.

**Quy ước học tập:** Doanh nghiệp bảo hiểm An Hòa, ngân hàng, đại lý, hợp đồng, mã giao dịch và số liệu trong các tình huống đều là giả lập. Mọi quy tắc có mã `AH-` chỉ là giả định cho bài tập, không phải quy định của một doanh nghiệp thật hay quy định pháp luật. Các sản phẩm thực tế có thể khác nhau về kênh được phép, thời điểm ghi nhận phí, gia hạn đóng phí, duy trì và khôi phục hiệu lực.

## 1. Bản đồ nghiệp vụ: ai trả, ai thu, trả cho nghĩa vụ nào?

### 1.1. Năm vai trò dễ bị nhập làm một

| Vai trò | Ý nghĩa trong thu phí | Không tự suy ra |
|---|---|---|
| Bên mua bảo hiểm | Chủ thể tham gia giao kết theo hợp đồng và có nghĩa vụ đóng phí theo thỏa thuận | Luôn là người có tài khoản bị trích tiền |
| Người được bảo hiểm | Người có tính mạng, sức khỏe hoặc đối tượng liên quan được bảo hiểm theo sản phẩm | Luôn là người trả phí hoặc người nhận mọi khoản tiền |
| Người thụ hưởng | Chủ thể được nhận quyền lợi trong trường hợp và theo điều kiện đã xác định | Có quyền sửa ủy quyền ngân hàng hoặc nhận mọi khoản hoàn phí |
| Người nộp tiền | Cá nhân hoặc tổ chức thực hiện một giao dịch trả tiền cụ thể | Trở thành bên mua hoặc được xem thông tin hợp đồng đầy đủ |
| Chủ tài khoản/chủ phương tiện thanh toán | Chủ thể có quyền cho phép sử dụng tài khoản hoặc phương tiện thanh toán theo điều kiện liên quan | Đã ủy quyền cho mọi lần trích nợ chỉ vì từng trả phí một lần |

Ví dụ: chị Lan là bên mua, con chị là người được bảo hiểm, anh Minh là người thụ hưởng trong quyền lợi tử vong giả định. Mẹ chị Lan dùng tài khoản của mình để đóng kỳ phí đầu tiên. Giao dịch này không tự thay đổi ba vai trò bảo hiểm và không tự tạo ủy quyền thu định kỳ từ tài khoản người mẹ.

Quyền truy cập phải đi theo vai trò và mục đích. Người trả thay có thể cần nhận kết quả thanh toán của giao dịch do mình thực hiện, nhưng không mặc nhiên được xem hồ sơ sức khỏe, thông tin thụ hưởng hoặc lịch sử yêu cầu quyền lợi.

### 1.2. Phân biệt tám đối tượng nghiệp vụ

| Đối tượng | Câu hỏi nó trả lời | Ví dụ giả lập |
|---|---|---|
| Nghĩa vụ phí | Khoản nào đang phải thanh toán, theo phiên bản nào? | `OB-601`, kỳ phí 06/2027, 6.000.000 đồng |
| Yêu cầu thanh toán | Người dùng đang định trả khoản nào qua kênh nào? | `PI-061`, trả `OB-601` qua cổng |
| Lần thực hiện thanh toán | Một lần gửi lệnh cụ thể đã có kết quả chưa? | `AT-061-02`, lần thử thứ hai |
| Giao dịch bên thu hộ | Đối tác ghi nhận sự dịch chuyển tiền nào? | `BANK-9241`, 6.000.000 đồng |
| Khoản thu được chấp nhận | Doanh nghiệp đã có đủ bằng chứng để ghi nhận khoản tiền nào? | `RC-441` gắn với `BANK-9241` |
| Bút toán phân bổ | Khoản thu được dùng cho nghĩa vụ nào, bao nhiêu? | 6.000.000 đồng của `RC-441` vào `OB-601` |
| Ủy quyền trích nợ | Chủ tài khoản cho phép thu theo phạm vi nào? | `MAND-42`, chỉ hợp đồng `AH-601` |
| Quyết định hiệu lực | Hợp đồng/quyền lợi có hiệu lực vào thời điểm nào? | Kết quả của nghiệp vụ quản lý hợp đồng |

Một yêu cầu thanh toán có thể có nhiều lần thử. Một lần thử có thể nhận nhiều thông báo của cùng một giao dịch. Vì vậy, đếm thông báo không phải là đếm tiền. Đồng thời, một nghĩa vụ phí có thể nhận nhiều khoản thu nếu sản phẩm cho phép đóng từng phần; không được gộp chúng chỉ vì có cùng số tiền.

### 1.3. Không trộn mục đích thu

Phí cho hồ sơ yêu cầu bảo hiểm ban đầu, phí định kỳ, phí đóng thêm và hoàn trả một khoản tạm ứng có thể đi qua cùng kênh nhưng phục vụ các nghĩa vụ khác nhau. Một khoản thu cho hồ sơ đang thẩm định chưa đồng nghĩa với hợp đồng đã phát hành. Tiền hoàn trả tạm ứng cũng không được tự gán thành kỳ phí mới chỉ vì cùng số hợp đồng.

BA cần có một danh mục mục đích thu được chủ nghiệp vụ xác nhận: mã mục đích, loại hồ sơ/hợp đồng áp dụng, đơn vị chịu trách nhiệm phân bổ, điều kiện tiếp nhận và hướng xử lý khi mục đích không rõ. Không tự dùng trường ghi chú tự do làm toàn bộ cơ chế nhận diện nghĩa vụ.

## 2. Bốn kênh thu: cùng tiền đến, khác điểm kiểm soát

### 2.1. Căn cứ thực tế và giới hạn áp dụng

Trang kênh đóng phí của AIA Việt Nam trình bày các phương thức trực tuyến, ngân hàng, tự động và thu phí tận nơi; đồng thời nhắc khách hàng giữ chứng từ để đối chiếu. Dịch vụ tự động trên trang này được mô tả cho phí định kỳ. Đây là ví dụ về phạm vi kênh do một doanh nghiệp công bố, không phải danh mục chung cho toàn thị trường. [AIA Việt Nam: Các kênh đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

Không được mặc định đại lý nào cũng còn thu tiền mặt. Prudential công bố thay đổi sang giao dịch không tiền mặt tại trung tâm chăm sóc khách hàng, văn phòng tổng đại lý và đội ngũ tư vấn viên từ 02/04/2026. Sự khác biệt này cho thấy cấu hình kênh phải có phạm vi doanh nghiệp và ngày hiệu lực. [Prudential: Thông báo triển khai giao dịch đóng phí không tiền mặt](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-va-chinh-sach/thong-tin-moi/thong-bao-trien-khai-giao-dich-dong-phi-bao-hiem-khong-tien-mat-tren-toan-quoc/).

Các thiết kế dưới đây là mô hình học tập đề xuất. Khi áp dụng thật phải kiểm tra quy trình, hợp đồng thu hộ, điều khoản sản phẩm và quy định đang áp dụng, không biến một trang hướng dẫn khách hàng thành toàn bộ đặc tả vận hành.

### 2.2. Thu qua đại lý hoặc người được ủy quyền thu

Điểm đầu tiên không phải số tiền, mà là **quyền được thu**. Cần xác định người thu, đơn vị, loại kênh, thời hạn ủy quyền, mục đích thu và phương thức được phép tại ngày giao dịch.

Một luồng giả lập khi doanh nghiệp cho phép đại lý thu tiền mặt:

1. Xác minh tư cách thu và số hợp đồng/hồ sơ cần trả.
2. Truy vấn nghĩa vụ, hiển thị đúng bên mua ở mức được phép và mục đích thu.
3. Nhận tiền theo phương thức được chấp thuận, cấp chứng từ hợp lệ theo quy trình.
4. Ghi nhận thời điểm nhận tiền của khách, người thu và mã chứng từ.
5. Đại lý nộp/chuyển tiền về theo quy định; ghi thêm thời điểm tiền về và mã lô nộp.
6. Đối soát chứng từ, tiền thực nhận, phân bổ phí và xác nhận cho khách hàng.

Hai trục thời gian phải được giữ riêng: **khách giao tiền cho người có quyền thu** và **doanh nghiệp nhận tiền nộp về**. Quy tắc ghi nhận ngày đóng phí phải được xác nhận theo kênh; không tự lấy ngày nhập hệ thống hoặc ngày đại lý nộp về làm ngày duy nhất.

Nếu không được phép thu tiền mặt, đại lý chỉ có thể hỗ trợ khách sử dụng kênh được cho phép. Không thiết kế đường vòng bằng cách nhận tiền vào tài khoản cá nhân của đại lý rồi chuyển gộp về doanh nghiệp. Khi phát hiện chứng từ không xác minh được, mở tra soát và bảo toàn bằng chứng; không tự xóa nghĩa vụ phí, cũng không vội kết luận khách chưa từng giao tiền.

### 2.3. Thu qua ngân hàng

Cần tách ít nhất hai hình thức:

- **Thanh toán hóa đơn có kết nối dữ liệu:** người trả nhập mã tham chiếu, ngân hàng truy vấn thông tin được phép hiển thị và gửi kết quả giao dịch theo thỏa thuận.
- **Chuyển khoản thông thường:** dòng tiền đến có thể chỉ mang nội dung chuyển khoản tự do; việc nhận diện nghĩa vụ thường cần đối chiếu thêm.

Với chuyển khoản, kiểm tra đúng tài khoản nhận chính thức, tiền tệ, số tiền, mã tham chiếu và mục đích. Mã chuyển khoản, sao kê hoặc dữ liệu thu hộ phải có nguồn xác minh và liên kết được với khoản thu. Ảnh chụp thông báo trừ tiền chỉ đủ để hỗ trợ tra soát nếu chưa có bằng chứng mà doanh nghiệp chấp nhận theo quy trình.

Không đồng nhất các mốc: khách lập lệnh, ngân hàng ghi nợ, ngân hàng bên nhận ghi có, doanh nghiệp nhận dữ liệu, nghiệp vụ chấp nhận và hệ thống phân bổ. Nếu ngày đáo hạn rơi gần ngày nghỉ hoặc giờ cắt lô, quy tắc xử lý phải nêu rõ múi giờ và lịch làm việc áp dụng; không tự coi tất cả các kênh đều xử lý tức thời.

### 2.4. Thu qua cổng thanh toán

Cổng có thể cung cấp nhiều phương tiện bên dưới như thẻ hoặc QR. Cần giữ cả **kênh khởi tạo** lẫn **phương tiện thanh toán**, tránh thống kê một giao dịch thành hai khoản thu.

Luồng nghiệp vụ đề xuất:

1. Tạo yêu cầu gắn với nghĩa vụ và số tiền dự kiến.
2. Chuyển khách đến phương thức thanh toán được phép.
3. Nhận thông báo kết quả từ nguồn đã thỏa thuận; nếu chưa rõ, truy vấn hoặc tra soát.
4. Kiểm tra mã giao dịch, bên nhận, số tiền, tiền tệ, trạng thái và tính trùng.
5. Chấp nhận khoản thu, phân bổ và thông báo kết quả phù hợp.

Trang trình duyệt hiện “thành công”, “đã đóng cửa sổ” hoặc “hết phiên” không tự là bằng chứng cuối cùng cho mọi trường hợp. Cần đặc tả nguồn kết quả có thẩm quyền và cách xử lý khi kết quả trình duyệt khác với thông tin đối tác. Người dùng quay lại trang nhiều lần không được sinh thêm khoản thu.

Kết quả có thể đến sau khi khách rời màn hình. Trạng thái “chưa xác định” phải có hướng tra soát, không được tự chuyển thành thất bại rồi khuyến khích trả lại ngay nếu chưa biết tiền có bị thu hay không.

### 2.5. Trích nợ tự động

Trích nợ là chuỗi nghiệp vụ gồm đăng ký/ủy quyền, xác nhận có hiệu lực, lập lịch, thực hiện từng lần, nhận kết quả, phân bổ và xử lý lỗi. Đăng ký thành công không bảo đảm mọi kỳ đều được thu thành công.

Ủy quyền cần xác định: chủ tài khoản, tham chiếu tài khoản đã được bảo vệ, hợp đồng được thu, loại nghĩa vụ, phạm vi số tiền theo thỏa thuận, thời gian áp dụng, cách thay đổi hoặc hủy và nguồn bằng chứng chấp nhận. Không lưu thông tin xác thực nhạy cảm vào hồ sơ nghiệp vụ chỉ để “thuận tiện tra cứu”.

Mỗi lần trích phải được nhận diện riêng. Thiếu tiền, tài khoản bị hạn chế, ủy quyền hết hiệu lực hoặc kết quả chưa rõ đều cần phân loại. **Chỉ thử lại theo chính sách và điều kiện ủy quyền đã được phê duyệt.** Không tự thiết kế thử vô hạn hoặc tăng số tiền thu để bù một kỳ khác.

Trang thanh toán phí của Prudential phân biệt thanh toán chủ động với đăng ký tự động và mô tả dịch vụ ủy nhiệm thu. Trang cũng cảnh báo không chuyển tiền vào tài khoản cá nhân/tư vấn viên. Đây là căn cứ để BA hỏi rõ phạm vi kênh và chủ tài khoản thay vì mặc định một cách thu cho mọi trường hợp. [Prudential: Kênh thanh toán phí bảo hiểm](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/).

**Điểm giao nhau quan trọng:** khi một lần trích đang chờ kết quả mà khách đóng thủ công, phải liên kết cả hai với cùng nghĩa vụ. Dừng tạo lần trích mới nếu quy tắc cho phép, nhưng không giả định có thể thu hồi một lệnh đã gửi. Nếu cả hai cùng thành công, ghi nhận hai giao dịch tiền thật, chỉ tất toán nghĩa vụ một lần rồi xử lý tiền dư.

### 2.6. Ma trận so sánh phục vụ phân tích

| Khía cạnh | Đại lý được quyền thu | Ngân hàng | Cổng thanh toán | Trích nợ tự động |
|---|---|---|---|---|
| Điểm kích hoạt | Khách giao tiền/thanh toán với người thu | Khách ra lệnh hoặc thanh toán hóa đơn | Khách xác nhận một yêu cầu | Lịch thu dựa trên ủy quyền |
| Tham chiếu trọng yếu | Người thu, chứng từ, hợp đồng/hồ sơ | Mã giao dịch, tài khoản nhận, nội dung/mã hóa đơn | Mã yêu cầu, mã giao dịch đối tác | Mã ủy quyền, kỳ phí, lần trích |
| Rủi ro nổi bật | Vượt quyền thu, chứng từ sai, nộp chậm | Sai nội dung, thiếu phí do phí chuyển khoản | Kết quả chậm, lặp hoặc không đồng nhất | Ủy quyền không hợp lệ, thiếu tiền, trùng với trả thủ công |
| Bằng chứng cần thẩm định | Tư cách thu và chứng từ theo quy trình | Dữ liệu nhận tiền/thu hộ được chấp nhận | Kết quả đối tác đã xác minh theo thỏa thuận | Ủy quyền và kết quả từng lần trích |
| Việc không được suy diễn | Có thẻ đại lý thì được thu mọi loại tiền | Khách bị trừ là hợp đồng đã đủ phí | Trang quay về thành công là đã phân bổ | Có đăng ký là kỳ phí đã thanh toán |

## 3. Quy trình đầu cuối và các quyết định phải tách

### 3.1. Luồng nghiệp vụ tham chiếu

```mermaid
flowchart TD
    A[Nhận yêu cầu đóng phí hoặc lịch trích] --> B[Kiểm tra kênh và phạm vi ủy quyền]
    B --> C{Đủ điều kiện tiếp nhận?}
    C -- Không --> D[Từ chối hoặc yêu cầu làm rõ; chưa tạo khoản thu]
    C -- Có --> E[Nhận diện nghĩa vụ và số tiền]
    E --> F[Thực hiện thu theo kênh]
    F --> G[Thu thập kết quả và bằng chứng]
    G --> H{Kết quả đã xác định?}
    H -- Chưa --> I[Tra soát; ngăn thu lại thiếu kiểm soát]
    I --> G
    H -- Rồi --> J[Kiểm tra trùng và phân loại kết quả]
    J --> K{Khoản thu được chấp nhận?}
    K -- Không --> L[Ghi thất bại hoặc ngoại lệ có lý do]
    K -- Có --> M[Phân bổ; giữ chờ hoặc xử lý tiền dư]
    M --> N[Đối soát và chuyển dữ kiện sang quản lý hợp đồng]
    N --> O[Thông báo đúng trạng thái và lưu dấu vết]
```

Quy trình này không có nút “thanh toán xong thì duyệt bồi thường”. Nghiệp vụ hợp đồng dùng kết quả thu phí cùng các điều kiện khác để quyết định hiệu lực; nghiệp vụ bồi thường dùng phiên bản và dữ kiện đúng thời điểm sự kiện bảo hiểm.

### 3.2. Bốn câu hỏi của một khoản thu

1. **Tiền có thật sự được thu không?** Dựa trên bằng chứng và quy tắc kênh.
2. **Tiền thuộc về tham chiếu nào?** Dựa trên hợp đồng/hồ sơ, người trả, mục đích và kết quả tra soát nếu cần.
3. **Tiền được sử dụng cho nghĩa vụ nào?** Dựa trên điều kiện phân bổ và thứ tự được phê duyệt.
4. **Điều đó thay đổi hiệu lực ra sao?** Do nghiệp vụ hợp đồng quyết định theo phiên bản, sản phẩm và thời điểm.

Ví dụ, khoản chuyển tiền 6.000.000 đồng đã vào tài khoản thu nhưng thiếu mã hợp đồng có thể được ghi nhận là khoản thu chờ xác định. Chưa thể tất toán một kỳ phí bất kỳ dù hệ thống tìm thấy một hợp đồng đang nợ đúng số đó.

### 3.3. Ba trạng thái độc lập

| Trục trạng thái đề xuất | Giá trị minh họa | Mục đích |
|---|---|---|
| Giao dịch tiền | Mới tạo; đang xử lý; chưa xác định; được chấp nhận; thất bại cuối; đã đảo | Mô tả kết quả của từng giao dịch thực tế |
| Phân bổ khoản thu | Chưa phân bổ; phân bổ một phần; phân bổ đủ; giữ chờ; đang hoàn; đã hoàn | Mô tả việc sử dụng khoản thu |
| Nghĩa vụ phí | Chưa đến hạn; còn thiếu; đã đủ; đang tranh chấp/tra soát | Mô tả số tiền còn phải thanh toán |

Hiệu lực hợp đồng là trục riêng, không bị thay thế bởi ba bảng trạng thái trên. “Được chấp nhận nhưng giữ chờ” là trạng thái có nghĩa khi đã có tiền nhưng chưa đủ căn cứ phân bổ. “Kỳ phí đã đủ nhưng một lần thử thất bại” cũng có thể đúng nếu một giao dịch khác đã thanh toán đủ.

Cần mô tả chuyển trạng thái hợp lệ. Một thông báo “đang xử lý” đến muộn không được làm giao dịch đã được chấp nhận quay lại trạng thái chờ. Một khoản đã chấp nhận sau đó bị đảo phải có sự kiện đảo và bút toán bù trừ, không được sửa lịch sử như thể tiền chưa từng đến.

### 3.4. Ba loại thời điểm

- **Thời điểm sự kiện kênh:** khách giao tiền hoặc đối tác xác nhận giao dịch theo bằng chứng tương ứng.
- **Thời điểm ghi nhận nghiệp vụ:** thời điểm đóng phí được xác định theo quy tắc có hiệu lực của kênh/sản phẩm.
- **Thời điểm hệ thống xử lý:** thời điểm nhận dữ liệu, nhập liệu, phân bổ hoặc gửi thông báo.

Lưu cả thời điểm gốc, múi giờ/độ lệch khi cần và thời điểm xử lý. Không thay ngày gốc bằng ngày chạy lại lô. Nếu được điều chỉnh ngày ghi nhận, phải có căn cứ, người phê duyệt, giá trị cũ/mới và lý do. Đây không phải quyền cho BA tự chọn ngày có lợi cho một bên.

## 4. Bộ quy tắc nghiệp vụ cần chốt với chủ quy trình

Các mã sau là khung đề xuất để làm rõ, chưa phải quy định vận hành thật.

| Mã | Quy tắc cần đặc tả | Câu hỏi phải có câu trả lời |
|---|---|---|
| THU-01 | Chấp nhận kênh theo phạm vi | Ai được thu, thu mục đích gì, từ ngày nào? |
| THU-02 | Nhận diện nghĩa vụ | Dùng số hợp đồng hay số hồ sơ, kỳ nào, phiên bản nào? |
| THU-03 | Số tiền và tiền tệ | Có cho thiếu/thừa hoặc trả từng phần không; có mức làm tròn nào? |
| THU-04 | Ngày ghi nhận phí | Dựa trên sự kiện nào của từng kênh; xử lý ngày nghỉ ra sao? |
| THU-05 | Chống ghi nhận lặp | Phạm vi duy nhất của mã giao dịch gồm đối tác và thành phần nào? |
| THU-06 | Kết quả chưa rõ | Ai tra soát, trong thời hạn nội bộ nào, nhắc khách ra sao? |
| THU-07 | Phân bổ | Tự động khi nào; trường hợp nào cần xác nhận/phê duyệt? |
| THU-08 | Phí dịch vụ | Do ai chịu; hạch toán tách hay làm giảm tiền thu thực tế? |
| THU-09 | Trích nợ | Điều kiện ủy quyền, lập lịch, hủy và thử lại là gì? |
| THU-10 | Thu trùng nghĩa vụ | Ngăn thử mới thế nào; tiền đã thu thêm được giữ/hoàn ra sao? |
| THU-11 | Hoàn/đảo tiền | Ai phê duyệt, trả đúng chủ thể nào, liên kết giao dịch gốc nào? |
| THU-12 | Chuyển dữ kiện hợp đồng | Dữ kiện nào làm phát sinh đánh giá hiệu lực hoặc khôi phục? |

### 4.1. Thiếu và thừa phí

Nếu nghĩa vụ là 6.000.000 đồng nhưng doanh nghiệp chỉ nhận 5.980.000 đồng, phải phân biệt: khách trả thiếu, ngân hàng trừ phí vào số tiền chuyển, hoặc dữ liệu đang thiếu một phần. Không tự làm tròn 20.000 đồng thành đã đủ. Nếu doanh nghiệp có chính sách dung sai, phải ghi rõ sản phẩm, loại phí, ngưỡng, thẩm quyền và hiệu lực của chính sách đó.

Khi nhận 6.200.000 đồng, chỉ 6.000.000 đồng được phân bổ nếu không có nghĩa vụ khác được chỉ định và cho phép. 200.000 đồng còn lại cần trạng thái riêng. Không tự chuyển thành phí đóng thêm, kỳ tiếp theo hoặc khoản trả tạm ứng.

### 4.2. Phân bổ không phải là đoán nghĩa vụ

Điều kiện tự động phân bổ nên bao gồm tham chiếu xác định, mục đích hợp lệ, kỳ phí đang mở, tiền tệ phù hợp và không có xung đột chưa giải quyết. Nếu nhiều hợp đồng có cùng số phí, không sử dụng số tiền như khóa nhận diện duy nhất.

Một khoản tiền gộp cho nhiều hợp đồng chỉ được xử lý nếu kênh và quy trình cho phép, có chỉ dẫn phân bổ rõ và tổng phân bổ không vượt tiền được chấp nhận. Nếu kênh quy định mỗi giao dịch chỉ cho một tham chiếu, phải xử lý theo quy trình ngoại lệ, không mặc định phân bổ gộp được phép vì phần mềm có khả năng làm vậy.

### 4.3. Trùng thông báo khác trùng thanh toán

- **Trùng thông báo:** cùng đối tác, cùng mã giao dịch, cùng bản chất khoản tiền được gửi lại. Tiếp nhận có kiểm soát nhưng không tạo thêm khoản thu hoặc phân bổ.
- **Trùng thanh toán:** hai mã giao dịch độc lập đều xác nhận thu tiền cho cùng nghĩa vụ. Ghi cả hai khoản tiền thật; không được loại bỏ khoản thứ hai như dữ liệu rác.
- **Xung đột bằng chứng:** cùng khóa giao dịch nhưng số tiền hoặc tham chiếu khác nhau. Không tự chọn bản đến cuối; đưa vào ngoại lệ, giữ dấu vết và xác minh nguồn.

Khóa chống lặp phải theo phạm vi duy nhất mà đối tác bảo đảm. Không mặc định mã giao dịch của ngân hàng A luôn khác mã của ngân hàng B. Mã hợp đồng + số tiền + ngày không đủ phân biệt hai giao dịch tiền thật có cùng giá trị.

### 4.4. Ủy quyền, lần trích và hủy

Hủy ủy quyền chỉ chặn các lần trích thuộc phạm vi có thể chặn theo thỏa thuận. Một lệnh đã được gửi trước thời điểm hủy có thể còn phải theo dõi đến khi có kết quả. Hủy ủy quyền không đồng nghĩa với hủy hợp đồng, miễn nghĩa vụ phí hoặc tự hoàn tiền đã thu.

Khi thay đổi mức phí do điều chỉnh hợp đồng, cần kiểm tra ủy quyền hiện tại có bao phủ mức tiền và nghĩa vụ mới hay không. Không tự coi “đã đồng ý đóng phí trước đây” là đồng ý với mọi mức phí tương lai.

### 4.5. Hoàn tiền và đảo giao dịch

Hoàn tiền là một nghiệp vụ mới liên kết khoản thu gốc; đảo giao dịch là kết quả làm thay đổi hiệu lực của giao dịch tiền theo cơ chế kênh. Cả hai đều cần mã tham chiếu, trạng thái, bằng chứng và xử lý tác động phân bổ.

Người trả tiền, bên mua và người thụ hưởng có thể khác nhau. Chủ thể nhận hoàn phải được xác định theo điều khoản và quy trình đã được phê duyệt, không mặc nhiên dùng người thụ hưởng. Điều khoản thanh toán trực tuyến của AIA cũng cho thấy khách hàng sử dụng dịch vụ có thể không trùng bên mua và việc hoàn trả chịu điều kiện liên quan. Không suy rộng điều khoản này sang doanh nghiệp khác. [AIA Việt Nam: Điều khoản dịch vụ thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).

## 5. Dữ liệu tối thiểu và bằng chứng đối soát

### 5.1. Hồ sơ cần nối được qua các bên

| Nhóm dữ liệu | Trường cần phân tích | Kiểm soát chính |
|---|---|---|
| Tham chiếu bảo hiểm | Hợp đồng/hồ sơ, bên mua, sản phẩm, kỳ phí, mã nghĩa vụ, phiên bản áp dụng | Không dùng tên khách hàng làm khóa duy nhất |
| Yêu cầu trả tiền | Mã yêu cầu, mục đích, số tiền yêu cầu, tiền tệ, kênh, thời điểm hết hiệu lực yêu cầu | Hết phiên không tự xóa giao dịch đã phát sinh |
| Giao dịch tiền | Đối tác, mã giao dịch, mã lần thử, số tiền được xác nhận, trạng thái, các thời điểm | Nhận diện lặp và xung đột |
| Người nộp/chủ tài khoản | Mã khách hàng hoặc thông tin tối thiểu cần thiết, quan hệ được khai báo, tham chiếu tài khoản đã che | Không suy quyền truy cập hợp đồng từ hành vi trả tiền |
| Đại lý thu | Mã người thu, phạm vi ủy quyền, chứng từ, lô nộp tiền | Xác minh quyền tại ngày thu |
| Trích nợ | Mã ủy quyền, phạm vi, thời hạn, thời điểm hủy, mã kỳ/lần trích | Tách ủy quyền khỏi kết quả thu |
| Phân bổ | Mã khoản thu, mã nghĩa vụ, số tiền, thời điểm, người/quy tắc thực hiện | Không vượt tiền khả dụng hoặc số còn phải trả |
| Ngoại lệ/hoàn | Mã vụ việc, lý do, bằng chứng, người xử lý/phê duyệt, giao dịch hoàn/đảo gốc | Theo dõi đến trạng thái đóng có căn cứ |

Không thu thập toàn bộ hồ sơ sức khỏe hoặc thông tin người thụ hưởng để đối soát phí nếu không cần. Nhân viên đối soát chỉ nên thấy các dữ liệu đủ cho mục đích được phân quyền. Nhật ký và thông báo không chứa mật khẩu, mã xác thực một lần hoặc dữ liệu thẻ đầy đủ.

### 5.2. Đối soát theo hai chiều và ba lớp

**Hai chiều:** mỗi khoản thu nội bộ phải nối được đến bằng chứng kênh; mỗi dòng tiền hoặc giao dịch thu hộ cần được giải thích bằng khoản thu, khoản giữ chờ, khoản hoàn/đảo hoặc ngoại lệ. Chỉ kiểm tra một chiều sẽ bỏ sót tiền đã đến nhưng hệ thống chưa ghi nhận.

**Ba lớp:**

1. **Giao dịch:** mã, trạng thái, số tiền và tiền tệ có khớp không?
2. **Nghĩa vụ:** tổng phân bổ có đúng hợp đồng, mục đích và kỳ không?
3. **Lô/quyết toán:** tổng tiền theo báo cáo đối tác, phí dịch vụ, khoản điều chỉnh và dòng tiền về có nối được không?

Không yêu cầu tổng số tiền thanh toán của khách luôn bằng đúng tiền ròng đối tác chuyển về nếu thỏa thuận có phí dịch vụ được trừ khi quyết toán. Phải tách tiền khách trả, phí dịch vụ, điều chỉnh và tiền ròng. Ngược lại, cũng không dùng khoản phí dịch vụ hợp lệ làm lý do giảm nghĩa vụ của khách hoặc phân bổ thiếu nếu quy tắc quy định doanh nghiệp chịu phí.

Ví dụ giả lập: 10 giao dịch hợp lệ tổng cộng 60.000.000 đồng; đối tác thu phí dịch vụ 60.000 đồng theo thỏa thuận doanh nghiệp chịu; không có khoản đảo. Tiền ròng về là 59.940.000 đồng. Nếu bằng chứng và thỏa thuận phù hợp, tổng khoản thu để phân bổ vẫn là 60.000.000 đồng; 60.000 đồng là phí dịch vụ riêng, không phải 10 khách cùng thiếu phí.

### 5.3. Các bất biến số tiền

Trong một tiền tệ và phạm vi sổ theo dõi xác định:

- Tổng phân bổ còn hiệu lực của một khoản thu không vượt số tiền khả dụng của khoản đó.
- Số đã dùng để hoàn và số đang khóa cho yêu cầu hoàn không được đồng thời phân bổ tiếp.
- Tổng phân bổ còn hiệu lực cho một nghĩa vụ không vượt số cần thanh toán, trừ khi có cơ chế được phê duyệt và biểu diễn riêng tiền dư.
- Điều chỉnh phải có bút toán tương ứng, không sửa ngầm số tiền gốc để làm cho báo cáo khớp.

Với một khoản thu không có đảo, một cách kiểm tra trong mô hình học tập là:

```text
Tiền được chấp nhận
= Phân bổ còn hiệu lực
+ Tiền chưa phân bổ có thể sử dụng
+ Tiền đang khóa để hoàn
+ Tiền đã hoàn
```

Công thức này là kiểm tra bảo toàn tiền cho mô hình đã nêu, không thay thế hệ thống kế toán hoặc chuẩn hạch toán. Nếu có đảo, bù trừ hoặc nhiều tiền tệ, phải bổ sung cấu phần tương ứng trước khi sử dụng.

## 6. Ví dụ hoàn chỉnh: khách trả thủ công khi trích nợ còn chờ

### 6.1. Dữ kiện và quy tắc giả lập

Doanh nghiệp An Hòa có các nghĩa vụ sau, cùng tiền tệ VND. Tất cả thời điểm trong tình huống theo UTC+07:00.

| Hợp đồng | Bên mua / người được bảo hiểm | Nghĩa vụ đến hạn 15/06/2027 | Ủy quyền |
|---|---|---|---|
| `AH-601` | Chị Lan / bé An | `OB-601`: 6.000.000 đồng | `MAND-601`, hợp lệ, chỉ thu phí định kỳ của `AH-601` |
| `AH-602` | Anh Huy / anh Huy | `OB-602`: 4.000.000 đồng | Không có |
| `AH-603` | Chị Vy / chị Vy | `OB-603`: 3.000.000 đồng | Không có |

Quy tắc dùng riêng cho tình huống:

- **AH-01:** Các kênh đang được phép gồm ngân hàng, cổng và trích nợ; đại lý chỉ hỗ trợ hướng dẫn, không thu tiền mặt.
- **AH-02:** Với ngân hàng và trích nợ, bằng chứng đối tác xác nhận thu thành công được chấp nhận qua quy trình đối soát. Với cổng, dùng kết quả đã xác minh của đối tác, không dùng trang trình duyệt làm bằng chứng cuối.
- **AH-03:** Chỉ tự động phân bổ khi mã nghĩa vụ, mục đích và tiền tệ khớp; cho phép phân bổ thiếu nhưng nghĩa vụ chỉ đủ khi tổng đạt số phải trả. Không tự dùng tiền thừa cho kỳ sau.
- **AH-04:** Khi kỳ phí đã đủ, không tạo lần trích mới. Lệnh đã gửi phải theo dõi kết quả; nếu thu thêm thì giữ chờ xử lý, không phân bổ lần hai.
- **AH-05:** Khoản dư được hoàn sau khi xác minh, được chủ thể có quyền yêu cầu và được duyệt theo quy trình; bài này giả định kết quả phê duyệt đã có ở thời điểm nêu bên dưới.
- **AH-06:** Không có phí dịch vụ trừ vào tiền khách trả và không có dung sai làm tròn.

### 6.2. Chuỗi sự kiện

| Thời điểm | Sự kiện / bằng chứng |
|---|---|
| 15/06, 08:00 | Gửi lần trích `DD-601-A`, 6.000.000 đồng cho `OB-601`; kết quả đang chờ |
| 15/06, 09:00 | Chị Lan chuyển khoản `BN-771`, 6.000.000 đồng, đúng `OB-601`; có bằng chứng hợp lệ được chấp nhận |
| 15/06, 09:05 | Anh Huy thanh toán cổng `GW-881`, 4.000.000 đồng cho `OB-602`; nhận kết quả hợp lệ |
| 15/06, 09:06 | Cổng gửi lại cùng `GW-881`, cùng nội dung, lần thứ hai |
| 15/06, 09:15 | Chị Vy chuyển khoản `BN-772`, 2.980.000 đồng cho `OB-603`; có bằng chứng hợp lệ |
| 15/06, 10:00 | Ngân hàng trả kết quả `DD-601-A` đã thu thành công 6.000.000 đồng |
| 15/06, 10:10 | Đối tác gửi lại `DD-601-A`, cùng số tiền và tham chiếu |
| 15/06, 11:00 | Chị Vy bổ sung `BN-773`, 20.000 đồng cho `OB-603`; được chấp nhận |
| 16/06, 09:00 | Có phê duyệt hoàn khoản dư của `DD-601-A`, 6.000.000 đồng; yêu cầu hoàn đã được khóa tiền |
| 17/06, 14:00 | Giao dịch hoàn `RF-601-A`, 6.000.000 đồng, có bằng chứng hoàn thành |

### 6.3. Kết quả xử lý đúng

**Sau 09:00:** `BN-771` được ghi thành một khoản thu 6.000.000 đồng và phân bổ đủ `OB-601`. Lần trích `DD-601-A` vẫn đang chờ; chặn tạo lần trích mới theo AH-04, theo dõi lệnh đã gửi. Không tự ghi `DD-601-A` thất bại chỉ vì nghĩa vụ đã đủ.

**Sau 09:06:** `GW-881` chỉ tạo một khoản thu 4.000.000 đồng và một lần phân bổ vào `OB-602`. Thông báo thứ hai được nhận diện là lặp; có thể lưu lần tiếp nhận để tra cứu nhưng số tiền thu không tăng.

**Sau 09:15:** `BN-772` được phân bổ 2.980.000 đồng. `OB-603` còn thiếu 20.000 đồng. Không áp dụng hiệu lực hay gia hạn bằng suy đoán; chuyển trạng thái số dư phí đúng sang nghiệp vụ hợp đồng khi cần.

**Sau 10:00:** `DD-601-A` là giao dịch tiền thật thứ hai cho `OB-601`. Ghi nhận 6.000.000 đồng nhưng giữ chờ, không tăng tổng phân bổ của nghĩa vụ lên 12.000.000 đồng. Thông báo lúc 10:10 không sinh khoản thu nữa.

**Sau 11:00:** phân bổ `BN-773` 20.000 đồng. `OB-603` có tổng 3.000.000 đồng và không còn thiếu. Không sửa `BN-772` thành 3.000.000 đồng vì làm vậy sẽ mất dấu khoản bổ sung.

**Ngày 16/06:** khoản dư đang khóa để hoàn, không còn được dùng cho phân bổ khác. Trạng thái yêu cầu hoàn và giao dịch hoàn cần được theo dõi riêng.

**Ngày 17/06:** xác nhận `RF-601-A` hoàn thành, cập nhật tiền đã hoàn 6.000.000 đồng. Không hoàn từ `BN-771` theo tiện tay vì quyết định hoàn đang liên kết `DD-601-A`.

### 6.4. Kiểm tra số liệu

| Khoản mục | Giá trị |
|---|---:|
| Tiền thu thật: `BN-771` | 6.000.000 |
| Tiền thu thật: `GW-881` | 4.000.000 |
| Tiền thu thật: `BN-772` | 2.980.000 |
| Tiền thu thật: `DD-601-A` | 6.000.000 |
| Tiền thu thật: `BN-773` | 20.000 |
| **Tổng khoản thu được chấp nhận** | **19.000.000** |
| Phân bổ `OB-601` + `OB-602` + `OB-603` | 13.000.000 |
| Tiền dư trước khi khóa hoàn | 6.000.000 |
| Tiền đã hoàn sau 17/06 | 6.000.000 |

Trước yêu cầu hoàn: `19.000.000 = 13.000.000 + 6.000.000`. Khi khóa hoàn: `19.000.000 = 13.000.000 + 0 + 6.000.000 + 0`. Sau hoàn: `19.000.000 = 13.000.000 + 0 + 0 + 6.000.000`. Hai thông báo lặp không tham gia tổng tiền. Không cộng ba phương trình này lại với nhau vì chúng là ba ảnh chụp thời điểm của cùng tình huống.

### 6.5. Vì sao chọn cách xử lý này?

- **Không loại `DD-601-A` như dữ liệu trùng:** đó là tiền thu thật, khác `BN-771`. Loại bỏ sẽ làm thiếu 6.000.000 đồng trong đối soát và che mất nghĩa vụ hoàn.
- **Không phân bổ dư sang kỳ sau:** bài chưa có chỉ định hợp lệ và quy tắc cho phép. Giữ chờ bảo toàn ý nghĩa khoản tiền cho đến khi có quyết định.
- **Không tuyên bố hợp đồng chắc chắn có hiệu lực:** tình huống mới đủ dữ kiện thanh toán. Còn phải kiểm tra điều kiện hợp đồng, thời điểm ghi nhận phí và các quyết định liên quan.

### 6.6. Mẫu bàn giao đã điền

```text
Hồ sơ ngoại lệ: EX-601-20270615
Hợp đồng / nghĩa vụ: AH-601 / OB-601, phí định kỳ 6.000.000 VND
Bên mua: chị Lan; người được bảo hiểm: bé An
Kênh liên quan: ngân hàng chủ động và trích nợ tự động
Khoản đã phân bổ: BN-771, 6.000.000 VND, đủ OB-601
Khoản thu dư: DD-601-A, 6.000.000 VND, không phân bổ
Nguyên nhân: khách trả thủ công khi lệnh trích đã gửi còn chờ kết quả
Chống lặp: thông báo lặp DD-601-A lúc 10:10 không tạo thêm tiền thu
Quyết định: hoàn toàn bộ khoản dư theo phê duyệt 16/06/2027 09:00
Khóa sử dụng khoản dư: 6.000.000 VND trong lúc chờ hoàn
Kết quả hoàn: RF-601-A hoàn thành 17/06/2027 14:00
Số dư chưa phân bổ sau hoàn: 0 VND
Bàn giao hợp đồng: kỳ phí đủ; hiệu lực do nghiệp vụ hợp đồng xác định riêng
Bằng chứng: kết quả đối tác, tham chiếu khoản thu, phân bổ và phê duyệt hoàn
```

## 7. Khi thu phí giao nhau với hiệu lực và bồi thường

### 7.1. Không áp dụng phiên bản hiện tại cho mọi sự kiện quá khứ

Khi xảy ra sự kiện bảo hiểm, cần xác định phiên bản hợp đồng/quyền lợi có hiệu lực tại thời điểm sự kiện theo điều khoản và quyết định hợp lệ. Ngày nhập khoản thu hoặc ngày nhận hồ sơ bồi thường không tự thay thế ngày xảy ra sự kiện.

Gói dữ kiện chuyển từ thu phí có thể gồm: nghĩa vụ liên quan, kỳ phí, số tiền đã phân bổ, ngày ghi nhận phí có căn cứ, khoản đang tra soát hoặc bị đảo, quyết định điều chỉnh và bằng chứng. Bộ phận hợp đồng/bồi thường dùng các dữ kiện đó cùng lịch sử phiên bản để xác định phạm vi bảo hiểm, khấu trừ, giới hạn và số còn được chi trả.

Một khoản thu muộn không tự làm sự kiện trước đó được bảo hiểm hồi tố. Một giao dịch bị đảo cũng không cho phép hệ thống thu phí tự xóa lịch sử các quyết định bồi thường; cần chuyển ngoại lệ cho đúng chủ quy trình để đánh giá tác động.

### 7.2. Ví dụ độc lập về phiên bản và hạn mức chung

Ví dụ này độc lập với các hợp đồng `AH-601` đến `AH-603`, chỉ minh họa ranh giới nghiệp vụ. Sản phẩm sức khỏe giả lập `SK-A` quy định:

- Bên mua là chị Mai, người được bảo hiểm là anh Nam, người thụ hưởng theo chỉ định là chị Mai; hồ sơ thanh toán quyền lợi vẫn phải kiểm tra đúng quy tắc sản phẩm.
- Phiên bản `V1` có hiệu lực 01/01–30/06/2027, quyền lợi nội trú có giới hạn năm 50.000.000 đồng; khấu trừ 1.000.000 đồng cho mỗi đợt điều trị.
- Phiên bản `V2` có hiệu lực từ 01/07/2027, giới hạn năm thay đổi; không áp dụng hồi tố cho sự kiện trước ngày này. Bài không dùng số giới hạn của V2 để tính sự kiện V1.
- Sự kiện xảy ra 20/06/2027; đã xác minh thuộc phạm vi bảo hiểm và đáp ứng điều kiện hiệu lực V1. Chi phí đủ điều kiện trước khấu trừ của đợt này là 12.000.000 đồng.
- Trong giới hạn năm của V1, trước khi xem xét đợt này đã chi trả 35.000.000 đồng và đã dành chỗ hợp lệ 8.000.000 đồng cho hồ sơ khác. Mô hình giả lập trừ cả số đã chi và số đang dành chỗ khỏi phần còn khả dụng.

Tính cho riêng tình huống:

```text
Chi phí sau khấu trừ = 12.000.000 - 1.000.000 = 11.000.000 đồng
Hạn mức còn khả dụng = 50.000.000 - 35.000.000 - 8.000.000 = 7.000.000 đồng
Số tối đa có thể dành chỗ/chi trả theo các giả định = min(11.000.000, 7.000.000)
                                                  = 7.000.000 đồng
```

Đây chưa phải quyền chi tiền nếu còn bước phê duyệt. Hệ thống phải kiểm soát đồng thời nhiều hồ sơ sử dụng cùng hạn mức: kiểm tra và dành chỗ trong cùng một quyết định có kiểm soát, không để hai nhân viên cùng đọc 7.000.000 đồng rồi mỗi người dùng hết số đó.

Nếu khách nộp lại chứng từ của cùng đợt điều trị, cần kiểm tra đó là **hồ sơ bổ sung**, **bản gửi lặp** hay **chi phí mới hợp lệ**. Hồ sơ bổ sung liên kết hồ sơ gốc và chỉ đánh giá phần chênh lệch đủ căn cứ; không tạo lại toàn bộ quyền lợi. Khi hủy dành chỗ, chỉ giải phóng phần chưa chi thực sự thuộc hồ sơ đó. Cách dành chỗ, khấu trừ và dùng hạn mức có thể khác theo từng sản phẩm, không sao chép nguyên công thức này sang sản phẩm khác.

## 8. Ngoại lệ và hướng xử lý có trách nhiệm

| Ngoại lệ | Việc nên làm | Việc không được làm |
|---|---|---|
| Người trả gửi ảnh báo trừ tiền, chưa có đối soát | Mở tra soát với mã, số tiền, thời điểm; thông báo đang xác minh | Kết luận đã đủ phí chỉ từ ảnh |
| Chuyển khoản đúng tài khoản nhưng thiếu tham chiếu | Ghi khoản chờ xác định, xác minh bổ sung có kiểm soát | Chọn ngẫu nhiên hợp đồng có cùng số phí |
| Nhầm hợp đồng nhưng tiền đã đến | Giữ dấu vết gốc, xác minh yêu cầu điều chỉnh và quyền yêu cầu | Sửa mã hợp đồng trong giao dịch gốc mà không để lịch sử |
| Đại lý không có quyền thu nhận tiền | Bảo toàn chứng từ, chuyển đầu mối tra soát/kiểm soát theo quy trình | Dạy khách chuyển tiếp vào tài khoản cá nhân khác |
| Kênh trả thất bại nhưng khách bị ghi nợ | Phân loại kết quả chưa thống nhất, xác minh trạng thái cuối | Cho phép thu lại không cảnh báo rủi ro trả hai lần |
| Cổng gửi kết quả sau khi yêu cầu hết phiên | Đối chiếu giao dịch thực tế và xử lý theo quy tắc | Bỏ tiền đã thu vì màn hình đã hết hạn |
| Giao dịch đã thành công rồi bị đảo | Ghi sự kiện/bút toán bù trừ; đánh giá lại phân bổ và chuyển tác động | Xóa khoản thu gốc hoặc tự kết luận mọi quyền lợi chấm dứt |
| Trích nợ thiếu số dư | Ghi kết quả lần trích, thông báo và thử lại trong phạm vi cho phép | Đánh dấu ủy quyền sai hoặc hợp đồng mất hiệu lực ngay |
| Khách hủy trích nợ khi lệnh đang chạy | Chặn phần có thể chặn, tiếp tục theo dõi lệnh đã gửi | Cam kết chắc chắn không còn giao dịch phát sinh |
| Tiền thừa nhưng thiếu yêu cầu sử dụng | Giữ chờ và xin quyết định đúng quyền | Tự mua thêm quyền lợi cho khách |
| Hoàn tiền đang chờ, nhân viên muốn phân bổ lại | Kiểm tra khóa tiền, giải quyết yêu cầu hoàn trước | Vừa hoàn vừa phân bổ cùng một khoản |
| Hai hồ sơ cùng dùng hạn mức quyền lợi | Dùng cơ chế kiểm tra/dành chỗ theo sản phẩm | Coi mỗi hồ sơ có toàn bộ hạn mức độc lập |

## 9. Tiêu chí nghiệm thu cho bộ quy tắc thu phí

Các tiêu chí sau dùng cho mô hình giả lập đã nêu, có thể chuyển thành ca kiểm thử nghiệp vụ. Không phải toàn bộ bộ kiểm thử cho một hệ thống thật.

### 9.1. Kết quả đúng và chống ghi nhận lặp

- **Cho trước** `OB-602` còn thiếu 4.000.000 đồng; **khi** nhận `GW-881` thành công hợp lệ hai lần cùng nội dung; **thì** có một khoản thu 4.000.000 đồng, tổng phân bổ 4.000.000 đồng và lưu được dấu tiếp nhận lặp.
- **Cho trước** `OB-601` đã được phân bổ đủ bằng `BN-771`; **khi** `DD-601-A` thu thành công độc lập; **thì** có thêm khoản thu thật 6.000.000 đồng, không tăng phân bổ vào nghĩa vụ đã đủ và mở xử lý khoản dư.
- **Cho trước** một giao dịch đã được chấp nhận; **khi** thông báo trạng thái cũ “đang xử lý” đến muộn; **thì** không hạ trạng thái khoản thu và không phát sinh yêu cầu trả lại.

### 9.2. Thiếu phí, tiền chưa rõ và quyền hạn

- **Cho trước** nghĩa vụ 3.000.000 đồng và không có dung sai; **khi** nhận 2.980.000 đồng hợp lệ; **thì** còn thiếu 20.000 đồng, không đánh dấu nghĩa vụ đủ.
- **Cho trước** khoản thu thiếu mã tham chiếu; **khi** tìm thấy hai hợp đồng có cùng số phí; **thì** giữ chờ xác định thay vì tự chọn một hợp đồng.
- **Cho trước** đại lý không có quyền thu tiền mặt theo cấu hình tại ngày giao dịch; **khi** người dùng chọn thu tiền mặt; **thì** không cho hoàn tất như một khoản thu hợp lệ qua đại lý và chỉ dẫn kênh được phép.

### 9.3. Trích nợ, hoàn và bàn giao

- **Cho trước** ủy quyền hết hiệu lực trước kỳ thu mới; **khi** lập lịch; **thì** không tạo lệnh mới theo ủy quyền đó, có lý do có thể tra cứu.
- **Cho trước** ủy quyền đã hủy nhưng có lệnh gửi trước khi hủy còn chờ; **khi** nhận kết quả; **thì** vẫn xử lý giao dịch theo quy trình, không bỏ kết quả.
- **Cho trước** 6.000.000 đồng đã khóa cho hoàn; **khi** có yêu cầu dùng khoản đó cho kỳ sau; **thì** ngăn phân bổ trùng và yêu cầu xử lý xung đột theo thẩm quyền.
- **Cho trước** kỳ phí được thanh toán đủ; **khi** gửi dữ kiện sang hợp đồng; **thì** bao gồm ngày ghi nhận có căn cứ và tham chiếu bằng chứng, không gửi kết luận “đủ điều kiện bồi thường” từ hệ thống thu phí.

## Lỗi thường gặp và cách sửa

Bảng này chỉ ra lỗi thiết kế hoặc quyết định nghiệp vụ, không chỉ liệt kê sự cố của đối tác. Mỗi cách sửa cần được chuyển thành quy tắc và ca nghiệm thu có bằng chứng.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy đại lý có thẻ còn hạn thì cho thu tiền mặt mọi sản phẩm | Nhầm tư cách đại lý với phạm vi được quyền thu; có thể ghi nhận qua kênh doanh nghiệp không còn cho phép | Kiểm tra đồng thời người thu, phương thức, mục đích và ngày áp dụng. Sai: chỉ kiểm tra thẻ. Đúng: đối chiếu cấu hình kênh có hiệu lực tại ngày thu; không hợp lệ thì hướng dẫn kênh chính thức và mở tra soát nếu tiền đã giao. |
| Lấy ngày nhập lô làm ngày đóng phí của mọi giao dịch | Gộp thời điểm khách giao tiền, đối tác xác nhận và hệ thống xử lý; có thể làm sai đánh giá đúng hạn | Lưu ba mốc riêng và quy tắc chọn ngày ghi nhận theo kênh. Khi chạy lại lô, giữ nguyên thời điểm gốc; điều chỉnh ngày nghiệp vụ phải có căn cứ và phê duyệt. |
| Đóng nghĩa vụ khi trang cổng hiện thành công dù chưa có kết quả có thẩm quyền | Dùng trải nghiệm trình duyệt thay bằng chứng thu; có thể tất toán phí khi tiền chưa được xác nhận | Chỉ cập nhật đủ phí sau khi kết quả nguồn được chấp nhận và phân bổ hợp lệ. Nếu trình duyệt và đối tác khác nhau, tạo ngoại lệ chưa xác định và tra soát, không thúc khách trả lại ngay. |
| Chặn mọi khoản thu thứ hai có cùng hợp đồng và số tiền | Khóa chống lặp quá rộng; hai dòng tiền thật bị gộp thành một và khoản phải xử lý dư biến mất | Nhận diện theo phạm vi định danh đối tác bảo đảm. Trong ví dụ, giữ cả BN-771 và DD-601-A; chỉ bỏ tác động tiền của thông báo gửi lại cùng giao dịch, rồi giữ chờ khoản thu dư. |
| Trừ phí dịch vụ doanh nghiệp chịu vào nghĩa vụ đã đóng của khách | Nhầm tiền ròng quyết toán với tiền khách đã trả; tạo nợ phí giả | Đối soát riêng tổng thu, phí dịch vụ và tiền ròng. Với 60.000.000 đồng thu, phí doanh nghiệp chịu 60.000 đồng, phân bổ vẫn 60.000.000 đồng nếu bằng chứng phù hợp; không phân bổ 59.940.000 đồng. |
| Hủy ủy quyền rồi bỏ theo dõi lệnh trích đã gửi | Nhầm quyền chặn lệnh mới với khả năng thu hồi lệnh đang chạy; tiền đến muộn không được giải thích | Ghi thời điểm và phạm vi hủy, chặn lệnh mới thuộc phạm vi đó, theo dõi từng lệnh đang chờ tới kết quả cuối. Nếu lệnh cũ thu thật sau khoản trả thủ công, ghi tiền dư chứ không xóa lệnh. |
| Vừa khóa tiền để hoàn vừa cho dùng số đó vào kỳ sau | Không trừ số đang khóa khỏi tiền khả dụng; một khoản tiền được sử dụng hai lần | Ràng buộc phân bổ bằng số khả dụng sau khóa hoàn. Muốn đổi mục đích phải giải quyết hoặc hủy yêu cầu hoàn đúng quyền trước, lưu dấu vết rồi mới giải phóng số tiền thực sự chưa hoàn. |
| Từ trạng thái kỳ phí đủ suy ra mọi yêu cầu quyền lợi đều được chi | Đánh đồng thu tiền với hiệu lực và phạm vi bảo hiểm; có thể áp sai phiên bản hoặc chi trùng hạn mức | Chỉ bàn giao nghĩa vụ, ngày ghi nhận và bằng chứng. Bộ phận có thẩm quyền xét phiên bản tại ngày sự kiện, điều kiện, khấu trừ và số còn khả dụng; hồ sơ bổ sung phải nối hồ sơ gốc, không tạo lại quyền lợi. |

## Bài thực hành

Mỗi bài dưới đây là tình huống độc lập, không cộng dồn tiền giữa các bài.

### Bài 1. Phân vai và tiếp nhận đúng kênh

**Dữ kiện:** Chị Oanh là bên mua hợp đồng `BT-101`, con chị là người được bảo hiểm, anh Tuấn là người thụ hưởng theo chỉ định. Bố chị Oanh muốn trả 5.000.000 đồng từ tài khoản của ông. Doanh nghiệp giả lập cho phép người thứ ba trả thay sau kiểm tra theo quy trình, nhưng đại lý không được thu tiền vào tài khoản cá nhân. Đại lý đề nghị ông chuyển vào tài khoản riêng của mình để “gộp nộp”. Chưa có ủy quyền tự động nào.

**Yêu cầu:** Nêu các vai trò, quyết định về cách chuyển tiền, quyền truy cập và khả năng trích kỳ sau.

<details>
<summary>Đáp án và lập luận</summary>

- Chị Oanh: bên mua; con chị: người được bảo hiểm; anh Tuấn: người thụ hưởng; người bố: người nộp tiền và chủ tài khoản của lần trả này.
- Không dùng tài khoản cá nhân đại lý. Hướng dẫn kênh/tài khoản nhận chính thức được doanh nghiệp chấp thuận và thực hiện kiểm tra người trả thay theo dữ kiện bài.
- Ghi mã hợp đồng/nghĩa vụ, mục đích và thông tin tối thiểu để liên kết giao dịch. Không chuyển quyền bên mua hay quyền xem hồ sơ sức khỏe cho người bố.
- Một lần chuyển khoản không tạo ủy quyền trích nợ. Muốn thu tự động kỳ sau phải có thủ tục và phạm vi ủy quyền hợp lệ riêng.
- Chưa có giao dịch tiền thật trong đề, nên chưa ghi nhận khoản thu 5.000.000 đồng.

</details>

### Bài 2. Thông báo lặp và tiền thu trùng

**Dữ kiện:** Nghĩa vụ `BT-202` là 2.500.000 đồng, chưa nhận tiền. Đối tác A gửi giao dịch `P-11` thành công 2.500.000 đồng hai lần cùng nội dung. Sau đó ngân hàng B gửi giao dịch `P-11` thành công 2.500.000 đồng. Hai đối tác chỉ cam kết mã duy nhất trong phạm vi của chính mình; bằng chứng xác nhận đây là hai khoản tiền khác nhau. Không cho tự phân bổ kỳ sau.

**Yêu cầu:** Có bao nhiêu khoản thu thật, phân bổ bao nhiêu, giữ chờ bao nhiêu? Vì sao chỉ dùng mã `P-11` làm khóa là sai?

<details>
<summary>Đáp án và lập luận</summary>

Có hai khoản thu thật tổng 5.000.000 đồng: `(A, P-11)` và `(B, P-11)`. Thông báo thứ hai của A không tạo thêm tiền. Chỉ phân bổ 2.500.000 đồng để đủ `BT-202`; 2.500.000 đồng còn lại giữ chờ theo quy trình xử lý tiền dư.

Dùng `P-11` không kèm phạm vi đối tác sẽ làm mất khoản tiền thật của B. Dùng số lần nhận thông báo lại làm khóa sẽ tạo ba khoản thu và thừa 2.500.000 đồng trên sổ nội bộ. Cần bảo toàn cả định danh giao dịch và dấu tiếp nhận thông báo.

</details>

### Bài 3. Phí dịch vụ và thiếu phí

**Dữ kiện:** Hai giao dịch độc lập cho hai nghĩa vụ, mỗi nghĩa vụ 3.000.000 đồng. Cả hai nghĩa vụ cho phép phân bổ từng phần; không có dung sai.

- Giao dịch X: khách trả 3.000.000 đồng; đối tác xác nhận thu đủ, giữ lại phí dịch vụ 3.000 đồng do doanh nghiệp chịu, chuyển ròng 2.997.000 đồng.
- Giao dịch Y: bằng chứng cho thấy doanh nghiệp chỉ nhận khoản chuyển 2.997.000 đồng; khách tự chịu phí chuyển và chưa bổ sung phần thiếu. Không có thỏa thuận coi khoản này là đã đủ 3.000.000 đồng.

**Yêu cầu:** Phân biệt số tiền được phân bổ, nghĩa vụ còn thiếu và bằng chứng cần lưu.

<details>
<summary>Đáp án và lập luận</summary>

- X: khoản thu của khách là 3.000.000 đồng; phân bổ đủ nghĩa vụ. Phí dịch vụ 3.000 đồng theo dõi riêng, tiền ròng 2.997.000 đồng để đối soát quyết toán. Giữ bằng chứng giao dịch và thỏa thuận doanh nghiệp chịu phí.
- Y: khoản thu là 2.997.000 đồng; được phân bổ từng phần nên còn thiếu 3.000 đồng. Không tự thêm số tiền thiếu vào giao dịch gốc. Cần khoản bổ sung hoặc quyết định hợp lệ khác theo quy trình.
- Hai số tiền ròng giống nhau không cho phép kết luận hai khách đều thiếu phí hoặc đều đủ phí. Nguồn chênh lệch và trách nhiệm chịu phí quyết định cách xử lý.

</details>

### Bài 4. Hủy ủy quyền trong lúc lệnh đã gửi

**Dữ kiện:** Nghĩa vụ `BT-404` là 8.000.000 đồng. Lệnh `D-404-1` đã gửi lúc 08:00 và chưa có kết quả. Khách yêu cầu hủy ủy quyền lúc 08:15; quy trình giả lập xác nhận việc hủy có hiệu lực cho lệnh mới, không bảo đảm chặn lệnh đã gửi. Lúc 08:30, khách trả thủ công 8.000.000 đồng hợp lệ. Lúc 09:00, `D-404-1` được xác nhận thu thành công. Không được tự phân bổ tiền dư sang mục đích khác.

**Yêu cầu:** Mô tả kết quả và thông báo nên gửi tại 08:15, 08:30 và 09:00.

<details>
<summary>Đáp án và lập luận</summary>

- 08:15: xác nhận tiếp nhận/hủy cho phạm vi lệnh mới theo quy trình; nêu lệnh 08:00 còn chờ kết quả, không cam kết chắc chắn sẽ không bị trích.
- 08:30: ghi khoản thu thủ công và phân bổ 8.000.000 đồng; nghĩa vụ đã đủ. Không tạo lệnh mới; tiếp tục theo dõi `D-404-1`.
- 09:00: ghi khoản thu thật thứ hai 8.000.000 đồng, giữ chờ xử lý dư. Tổng thu 16.000.000 đồng, phân bổ 8.000.000 đồng, dư 8.000.000 đồng. Hướng dẫn xử lý theo quy trình hoàn/sử dụng tiền dư và quyền yêu cầu, chưa khẳng định đã hoàn.
- Hủy ủy quyền không xóa nghĩa vụ phí, không hủy hợp đồng và không xóa giao dịch đã gửi trước đó.

</details>

### Bài 5. Bàn giao đúng phiên bản và chống dùng hạn mức hai lần

**Dữ kiện độc lập:** Hợp đồng sức khỏe giả lập `BT-505` có V1 đến hết 30/06/2027, V2 từ 01/07/2027 không hồi tố. Sự kiện 25/06/2027 đã được xác minh thuộc phạm vi và điều kiện hiệu lực V1. V1 có giới hạn năm 40.000.000 đồng, đã chi 26.000.000 đồng, đã dành chỗ 6.000.000 đồng cho hồ sơ khác. Mỗi đợt khấu trừ 500.000 đồng, chi phí đủ điều kiện của đợt này 10.500.000 đồng. Mô hình trừ số đã dành chỗ khỏi phần khả dụng. Khách gửi lại cùng bộ hóa đơn với tiêu đề “bổ sung”, nhưng chưa có khoản chi mới. Giao dịch đóng phí mới nhận trong tháng 7 không làm đổi ngày sự kiện.

**Yêu cầu:** Chọn phiên bản, tính số tối đa còn có thể dành chỗ cho đợt này, xử lý bản gửi lại và nêu ranh giới của bộ phận thu phí.

<details>
<summary>Đáp án và lập luận</summary>

- Dùng V1 theo ngày sự kiện và dữ kiện hiệu lực đã xác minh, không lấy V2 vì ngày nhận tiền hoặc nhận hồ sơ ở tháng 7.
- Chi phí sau khấu trừ: `10.500.000 - 500.000 = 10.000.000 đồng`.
- Hạn mức khả dụng: `40.000.000 - 26.000.000 - 6.000.000 = 8.000.000 đồng`.
- Số tối đa có thể dành chỗ theo dữ kiện: `min(10.000.000, 8.000.000) = 8.000.000 đồng`; vẫn cần quy trình phê duyệt tương ứng. Không dành lại 8.000.000 đồng cho mỗi bản gửi.
- Liên kết bản “bổ sung” với hồ sơ gốc, kiểm chứng nội dung và chứng từ; không có chi phí mới thì không tạo thêm số chi chỉ vì đổi tiêu đề.
- Thu phí bàn giao số tiền, ngày ghi nhận, tham chiếu nghĩa vụ và ngoại lệ; không tự duyệt quyền lợi hoặc điều chỉnh hạn mức. Các hồ sơ khác cùng hạn mức phải thấy số khả dụng đã thay đổi sau khi dành chỗ hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Khách đưa ảnh báo trừ tiền có đủ để đánh dấu nghĩa vụ đã đủ không?
2. Một mã cổng gửi ba thông báo thành công giống hệt nhau có tạo ba khoản thu không?
3. Hai mã giao dịch độc lập cùng trả một nghĩa vụ có phải bỏ giao dịch sau không?
4. Hủy ủy quyền có tự hủy hợp đồng và các lệnh đã gửi không?
5. Khi nào tiền ròng quyết toán nhỏ hơn tổng phân bổ nhưng vẫn có thể đúng?
6. Trả phí cho hồ sơ yêu cầu bảo hiểm ban đầu có tự đồng nghĩa hợp đồng đã phát hành không?
7. Vì sao ngày nhận hồ sơ bồi thường không quyết định phiên bản hợp đồng cho sự kiện?
8. Một hồ sơ bổ sung có mặc nhiên được dùng lại toàn bộ hạn mức chung không?

<details>
<summary>Đáp án ngắn</summary>

1. Không mặc nhiên; phải kiểm tra bằng chứng được chấp nhận theo kênh. Ảnh có thể phục vụ tra soát.
2. Không; nhận diện một giao dịch tiền thật và các lần thông báo lặp.
3. Không; ghi nhận cả hai tiền thu thật, tránh phân bổ vượt nghĩa vụ, xử lý tiền dư.
4. Không; phạm vi hủy và khả năng dừng lệnh đã gửi theo quy trình/thỏa thuận, hợp đồng là nghiệp vụ khác.
5. Khi có phí dịch vụ hoặc điều chỉnh hợp lệ được theo dõi riêng và doanh nghiệp chịu theo thỏa thuận; phải đối soát đủ cấu phần.
6. Không; còn điều kiện thẩm định, chấp thuận và hiệu lực theo sản phẩm.
7. Phải dùng phiên bản có hiệu lực tại ngày sự kiện theo dữ kiện và điều khoản; ngày nhận hồ sơ là mốc xử lý khác.
8. Không; xác minh bổ sung/trùng, nối hồ sơ gốc và kiểm soát số đã chi/dành chỗ theo từng sản phẩm.

</details>

## Checklist nghiệm thu

- [ ] Đã phân biệt bên mua, người được bảo hiểm, người thụ hưởng, người nộp và chủ tài khoản.
- [ ] Đã liệt kê kênh được phép theo doanh nghiệp, sản phẩm, mục đích và ngày hiệu lực.
- [ ] Đã xác định quyền thu của đại lý, không dùng tài khoản cá nhân làm kênh thay thế.
- [ ] Đã tách số hồ sơ yêu cầu bảo hiểm và số hợp đồng sau phát hành.
- [ ] Đã tách yêu cầu thanh toán, lần thử, giao dịch tiền và khoản thu.
- [ ] Đã định nghĩa bằng chứng chấp nhận theo từng kênh.
- [ ] Đã tách thời điểm kênh, ngày ghi nhận nghiệp vụ và thời điểm xử lý hệ thống.
- [ ] Đã có cách xử lý kết quả chậm, mâu thuẫn và chưa xác định.
- [ ] Đã phân biệt thông báo lặp với hai giao dịch tiền thật.
- [ ] Đã xác định phạm vi khóa chống lặp của từng đối tác.
- [ ] Đã chốt thiếu phí, tiền thừa, dung sai và trách nhiệm chịu phí dịch vụ.
- [ ] Đã bảo toàn tiền giữa phân bổ, giữ chờ, khóa hoàn và đã hoàn.
- [ ] Đã có quy trình điều chỉnh/đảo, không xóa lịch sử.
- [ ] Đã tách ủy quyền tự động khỏi kết quả mỗi lần trích.
- [ ] Đã xử lý giao nhau giữa trả thủ công và lệnh trích đang chạy.
- [ ] Đã có người chịu trách nhiệm theo dõi ngoại lệ đến kết quả cuối.
- [ ] Đã thông báo đúng mức chắc chắn, không hứa hoàn hoặc hiệu lực trước xác nhận.
- [ ] Đã giới hạn dữ liệu cá nhân và quyền truy cập theo mục đích thu phí.
- [ ] Đã bàn giao dữ kiện hiệu lực theo phiên bản, không tự duyệt bồi thường.
- [ ] Đã xem xét hồ sơ bổ sung, hồ sơ trùng và nhiều hồ sơ cùng dùng hạn mức theo sản phẩm.

## Ghi nhớ

**Kết luận:** Thiết kế thu phí đáng tin cậy phải giải thích được từng đồng tiền, từng tham chiếu và từng thời điểm. Kênh thu quyết định cách tạo và xác minh bằng chứng; quy tắc phân bổ quyết định nghĩa vụ nào đã đủ; điều khoản và phiên bản hợp đồng mới là căn cứ để đánh giá hiệu lực và quyền lợi. Giữ các ranh giới đó rõ ràng giúp xử lý thu trùng, kết quả chậm và tranh chấp mà không làm sai quyền lợi bảo hiểm.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được đối chiếu ngày 17/12/2026. Kênh, hướng dẫn và điều khoản có thể thay đổi; phải kiểm tra lại phiên bản đang áp dụng khi triển khai. Chúng minh họa thực tiễn công bố của từng doanh nghiệp, không chứng minh mọi quy tắc giả lập trong bài là quy định thực tế.

1. [AIA Việt Nam: Các kênh và cách kiểm tra đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).
   Tra cứu phạm vi phương thức thanh toán, chứng từ đối chiếu, thanh toán hóa đơn và phí định kỳ qua dịch vụ tự động của AIA.
2. [AIA Việt Nam: Điều khoản và điều kiện sử dụng dịch vụ thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).
   Tra cứu chủ thể sử dụng dịch vụ, điều kiện người trả khác bên mua và quy định hoàn trả; không suy rộng điều khoản AIA sang doanh nghiệp khác.
3. [Prudential Việt Nam: Kênh thanh toán phí bảo hiểm](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/).
   Tra cứu thanh toán chủ động, đăng ký tự động, ủy nhiệm thu và cảnh báo không chuyển tiền vào tài khoản cá nhân/tư vấn viên.
4. [Prudential Việt Nam: Thông báo triển khai giao dịch đóng phí không tiền mặt](https://www.prudential.com.vn/vi/cham-soc-khach-hang/thong-tin-va-chinh-sach/thong-tin-moi/thong-bao-trien-khai-giao-dich-dong-phi-bao-hiem-khong-tien-mat-tren-toan-quoc/).
   Tra cứu phạm vi điểm phục vụ và mốc 02/04/2026 để phân tích cấu hình kênh theo ngày hiệu lực, không mặc định đại lý luôn được thu tiền mặt.
