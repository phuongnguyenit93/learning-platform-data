# Bài tập xác định người nhận quyền lợi sau thay đổi chỉ định thụ hưởng

> **Trọng tâm:** Người đang được ghi là người thụ hưởng trên màn hình hôm nay chưa chắc là người được hưởng quyền lợi của một sự kiện đã xảy ra. Bài tập yêu cầu chứng minh đúng người, đúng phiên bản chỉ định, đúng quyền lợi và đúng số tiền trước khi lập lệnh chi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng, người nộp hồ sơ và người được phép nhận tiền thay.
2. Lập dòng thời gian tách ngày ký yêu cầu, ngày doanh nghiệp nhận yêu cầu, ngày xác nhận, ngày hiệu lực thay đổi và ngày xảy ra sự kiện bảo hiểm.
3. Chọn phiên bản hợp đồng và chỉ định thụ hưởng thích hợp cho từng quyền lợi, không dùng bản mới nhất một cách máy móc.
4. Kiểm tra phạm vi thay đổi, sự đồng ý cần thiết, danh tính, tỷ lệ và thẩm quyền của người ký.
5. Tính phần quyền lợi của từng người, tách quyền được hưởng khỏi điều kiện thực hiện thanh toán.
6. Xử lý hồ sơ bổ sung, hồ sơ trùng và các yêu cầu cùng tiêu dùng một hạn mức mà không trả trùng.
7. Chuyển kết luận thành bảng quyết định, dấu vết kiểm chứng và tiêu chí nghiệm thu có thể kiểm thử.

## 1. Bối cảnh và phạm vi

Đây là bài thực hành phân tích nghiệp vụ trong bảo hiểm nhân thọ và tai nạn, không phải bài học lại kỹ thuật BA cơ bản. Sản phẩm, hợp đồng, con người, ngày tháng và số tiền trong bộ đề đều **giả lập**; không phải hồ sơ khách hàng hay điều khoản của một doanh nghiệp cụ thể.

Bài tập tập trung vào quyền lợi khi người được bảo hiểm tử vong. Quyền lợi điều trị, thương tật, đáo hạn, hoàn phí hoặc giá trị hoàn lại phải có quy tắc người nhận riêng. Không mặc định người thụ hưởng tử vong được nhận mọi khoản phát sinh từ hợp đồng.

## 2. Căn cứ tra cứu và ranh giới áp dụng

### 2.1. Ba tầng cần tách biệt

**Tầng pháp luật.** Điều 41 Luật Kinh doanh bảo hiểm, trong Văn bản hợp nhất 31/VBHN-VPQH, quy định về chủ thể chỉ định, tỷ lệ hoặc thứ tự hưởng, sự đồng ý và thông báo khi thay đổi; doanh nghiệp phải xác nhận sau khi nhận thông báo. Điều 42 quy định riêng cho hợp đồng nhóm. Vì vậy, phải xác định loại hợp đồng trước khi gán quyền thay đổi cho một người. [Nguồn Quốc hội qua Cổng Thông tin điện tử Chính phủ, Điều 41–42](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=22).

**Tầng điều khoản sản phẩm.** Ví dụ, Điều 7.1 của SUN – VỮNG BƯỚC có điều kiện về sự đồng ý bằng văn bản và việc doanh nghiệp chấp nhận thay đổi. Đây là ví dụ cho nhu cầu lưu điều kiện hiệu lực theo sản phẩm, không phải căn cứ áp cùng một mốc cho mọi hợp đồng. [Quy tắc và điều khoản SUN – VỮNG BƯỚC, bản 22/04/2026](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-sun-vung-buoc-22042026.pdf#page=7).

**Tầng chứng từ và vận hành.** Hướng dẫn giao dịch Manulife yêu cầu đơn chỉ định, giấy tờ nhận diện người thụ hưởng và chữ ký phù hợp trong trường hợp bên mua khác người được bảo hiểm. BA cần biến yêu cầu hồ sơ thành điều kiện kiểm tra, không chỉ thêm ô nhập tên. [Hướng dẫn thay đổi người thụ hưởng của Manulife](https://www.manulife.com.vn/vi/dich-vu/cac-giao-dich-lien-quan-den-hop-dong-bao-hiem.html).

Các quy tắc đánh số R1–R9 dưới đây là **giả định riêng của bộ đề**. Khi xử lý thật, phải xác định pháp luật áp dụng, văn bản hợp đồng có hiệu lực và thẩm quyền phê duyệt; không dùng bài tập để kết luận một tranh chấp pháp lý.

### 2.2. Năm câu hỏi phải có câu trả lời riêng

| Câu hỏi | Bằng chứng chính | Không được thay thế bằng |
|---|---|---|
| Sự kiện nào tạo quyền yêu cầu? | Chứng từ sự kiện, định nghĩa quyền lợi | Ngày người thân nộp đơn |
| Quyền lợi có thuộc phạm vi bảo hiểm không? | Phiên bản hợp đồng và phụ lục áp dụng | Chỉ định thụ hưởng hợp lệ |
| Ai có quyền hưởng khoản đó? | Phiên bản chỉ định, tỷ lệ, thứ tự, điều kiện người nhận | Người đang giữ bản hợp đồng |
| Người nộp hồ sơ có được làm thủ tục không? | Danh tính và căn cứ đại diện/ủy quyền trong phạm vi thích hợp | Quan hệ gia đình được khai miệng |
| Có thể chuyển tiền cho ai, vào đâu? | Hồ sơ thanh toán, thẩm quyền nhận thay và kiểm soát tài khoản | Quyền được hưởng của một người khác |

Một người có thể đồng thời giữ nhiều vai trò. Dữ liệu phải lưu từng vai trò và căn cứ của nó, thay vì suy từ trường “người liên hệ”.

## 3. Ví dụ hoàn chỉnh: hợp đồng BH-EX-019

### 3.1. Nhân vật và vai trò

| Mã giả lập | Người | Vai trò đã được chứng minh trong bộ đề |
|---|---|---|
| P01 | Lan | Bên mua bảo hiểm; vợ của Minh; một người thụ hưởng trong B0 và B1 |
| P02 | Minh | Người được bảo hiểm; không phải bên mua bảo hiểm |
| P03 | Bà An | Mẹ của Minh; người thụ hưởng trong B0 |
| P04 | Bảo | Con của Minh và Lan, 12 tuổi; người thụ hưởng trong B1 |
| P05 | Hoàng | Anh của Minh; được An và Lan ủy quyền nộp, bổ sung hồ sơ; **không có quyền nhận tiền thay** theo giấy ủy quyền này |
| INS-X | Doanh nghiệp bảo hiểm giả lập | Quản lý hợp đồng, xác nhận thay đổi và giải quyết quyền lợi |

Giấy tờ nhận diện của An và Lan khớp hồ sơ hợp đồng. Không có thông tin về người thụ hưởng mất trước Minh, chuyển giao hợp đồng, quyền của chủ nợ, tranh chấp tỷ lệ hoặc yêu cầu phong tỏa. Nếu xuất hiện một trong các dữ kiện đó, phải mở nhánh kiểm tra mới, không tự suy diễn từ đề chính.

### 3.2. Những quy tắc giả lập được cung cấp

| Mã | Quy tắc áp dụng trong bộ đề |
|---|---|
| R1 | BH-EX-019 là hợp đồng cá nhân, đang có hiệu lực tại thời điểm xảy ra sự kiện; không phải hợp đồng bảo hiểm nhóm. |
| R2 | Quyền lợi MAIN-D: trả cố định 1.200.000.000 đồng nếu tử vong thuộc phạm vi; không có khấu trừ, khoản nợ phải cấn trừ hay khoản đã chi của quyền lợi này trong đề. |
| R3 | Quyền lợi ACC-D: trả thêm cố định 300.000.000 đồng nếu tử vong đáp ứng định nghĩa tai nạn được bảo hiểm; không dùng chung một hạn mức với MAIN-D. Không suy ra ACC-D được trả chỉ vì MAIN-D được chấp thuận. |
| R4 | Một thay đổi chỉ được dùng từ mốc hiệu lực ghi trong xác nhận hợp lệ. Ngày ký, ngày tiếp nhận và ngày nhập hệ thống không tự thay mốc đó. Không hồi tố thay đổi cho sự kiện trước mốc hiệu lực. |
| R5 | Thay đổi chỉ tác động các quyền lợi được liệt kê rõ trong yêu cầu và xác nhận. Nếu chỉ nêu MAIN-D thì chỉ định của ACC-D vẫn được giữ nguyên. |
| R6 | Khi Lan thay đổi chỉ định, hồ sơ cần văn bản đồng ý hợp lệ của Minh. B1 trong đề chính có đầy đủ chứng từ và chữ ký này; không có tranh chấp xác thực. |
| R7 | Với MAIN-D và ACC-D của bộ đề, ngày phát sinh sự kiện tử vong là mốc xác định phiên bản chỉ định nhận quyền lợi tử vong. Tử vong xảy ra ngay trong sự kiện được nêu; không có khoảng cách giữa ngày tai nạn và ngày tử vong để phải giải thích thêm. |
| R8 | Chỉ tạo lệnh chi cho người có quyền hưởng, hoặc người nhận thay đã được kiểm chứng đủ thẩm quyền. Quyền nộp hồ sơ không bao gồm quyền nhận tiền. Phần của người chưa thành niên phải kiểm tra cơ chế đại diện và thanh toán thích hợp. |
| R9 | Mỗi quyền lợi có sổ quyết định và sổ chi trả riêng. Tài liệu bổ sung không tạo thêm quyền lợi; hồ sơ trùng không tạo thêm số tiền phải trả. Phần đã rõ có thể được giải quyết riêng theo quy trình được phê duyệt nếu không bị ràng buộc bởi tranh chấp chung. |

R4 là dữ kiện đã được xác lập của bộ đề, không phải kết luận rằng mọi yêu cầu đều được phép có hiệu lực tương lai hoặc rằng ngày xác nhận luôn quyết định mọi sản phẩm. Khi điều khoản và thông báo có mâu thuẫn, BA phải ghi nhận và chuyển thẩm quyền giải thích; không tự chọn mốc có lợi cho một bên.

### 3.3. Phiên bản chỉ định

| Phiên bản | Phạm vi | Người thụ hưởng và tỷ lệ | Hiệu lực |
|---|---|---|---|
| B0 | MAIN-D và ACC-D | An 60%; Lan 40% | Từ 01/06/2026; MAIN-D bị thay thế khi B1 bắt đầu; ACC-D không bị B1 thay thế |
| B1 | **Chỉ MAIN-D** | Lan 70%; Bảo 30% | Từ 00:00 ngày 12/09/2026 theo xác nhận hợp lệ |

Các mốc giờ trong bài dùng UTC+07:00. Khoảng áp dụng được hiểu theo dạng **gồm mốc bắt đầu, không gồm mốc kết thúc**. B0 cho MAIN-D kết thúc đúng 00:00 ngày 12/09/2026; B1 bắt đầu đúng mốc đó, không chồng lấn và không có khoảng trống.

### 3.4. Dòng thời gian và chứng từ

| Mốc | Dữ kiện giả lập | Ý nghĩa cần phân tích |
|---|---|---|
| 01/06/2026 | Hợp đồng và B0 có hiệu lực | Thiết lập căn cứ ban đầu |
| 10/09/2026, 09:00 | Lan ký yêu cầu B1; Minh ký đồng ý | Thời điểm lập yêu cầu; chưa tự chứng minh B1 có hiệu lực |
| 10/09/2026, 14:00 | INS-X nhận đủ yêu cầu và chữ ký | Có bằng chứng tiếp nhận; khác ngày hiệu lực |
| 11/09/2026, 10:00 | INS-X xác nhận B1, ghi hiệu lực 00:00 ngày 12/09/2026 | Đã xác nhận nhưng chưa đến ngày bắt đầu |
| 11/09/2026, 18:30 | Minh tử vong trong một sự kiện được khai báo là tai nạn | Mốc xét phiên bản chỉ định cho quyền lợi tử vong |
| 13/09/2026 | Hoàng nộp hồ sơ theo ủy quyền thủ tục | Hồ sơ được nộp sau ngày B1 bắt đầu nhưng cho một sự kiện trước ngày đó |
| 14/09/2026 | Màn hình hồ sơ khách hàng hiển thị Lan 70%, Bảo 30% ở mục MAIN-D hiện hành | Đây là trạng thái hiện tại, không thay lịch sử sự kiện |
| 15/09/2026 | Quyền lợi MAIN-D được xác minh thuộc phạm vi; chứng từ nguyên nhân cho ACC-D còn thiếu | Có thể có trạng thái giải quyết khác nhau giữa hai quyền lợi |

Hồ sơ cung cấp gồm: hợp đồng, bảng quyền lợi, B0, yêu cầu B1, đồng ý của Minh, bằng chứng tiếp nhận, xác nhận B1, chứng từ tử vong, giấy tờ nhận diện An/Lan, giấy ủy quyền của Hoàng và nhật ký hệ thống. Chứng từ nguyên nhân tai nạn chưa đầy đủ là thiếu sót **riêng của ACC-D**, không làm mất bằng chứng tử vong đã đủ cho MAIN-D trong bộ đề.

### 3.5. Yêu cầu người học thực hiện trước khi xem lời giải

1. Chọn phiên bản chỉ định cho từng quyền lợi và giải thích vì sao không dùng dữ liệu hiện hành ngày 14/09.
2. Tính số tiền MAIN-D của An, Lan, Bảo và Hoàng.
3. Phân biệt số tiền ACC-D có thể tính theo giả định với số tiền hiện đủ điều kiện phê duyệt.
4. Nêu ít nhất bốn bằng chứng phải đính kèm quyết định MAIN-D.
5. Chỉ ra Hoàng được làm gì, không được làm gì; thiết kế trạng thái hồ sơ phù hợp.
6. Nêu dữ liệu còn thiếu nếu hệ thống chỉ lưu một danh sách thụ hưởng mới nhất.

### Lời giải và sản phẩm quyết định của đề chính

### 3.6. Chọn phiên bản trước, chia tiền sau

Với mỗi quyền lợi, cần xác định đồng thời:

- Hợp đồng và phụ lục nào áp dụng tại mốc sự kiện liên quan.
- Chỉ định nào có phạm vi bao phủ quyền lợi đó.
- Chỉ định đó đã hợp lệ và đã bắt đầu hiệu lực chưa.
- Có bị thay thế, hủy, tranh chấp hoặc giới hạn bởi một căn cứ khác cần xử lý không.

Có thể biểu diễn phép chọn của bộ đề như sau:

```text
D = các chỉ định hợp lệ của đúng hợp đồng và đúng người được bảo hiểm
    có chứa quyền lợi đang xét trong phạm vi
    có effective_from <= event_time < effective_to

Nếu D có đúng một phiên bản: dùng phiên bản đó.
Nếu D rỗng: kiểm tra thiếu dữ liệu hoặc điều khoản người nhận mặc định.
Nếu D có hơn một phiên bản: báo xung đột lịch sử, không tự lấy bản mới nhất.
```

Đây là quy tắc nghiệp vụ, không phải đoạn mã cho phép hệ thống tự kết luận mọi tranh chấp. Cần lưu cả thời điểm tài liệu có hiệu lực trong thực tế và thời điểm hệ thống biết/ghi nhận tài liệu đó. Nếu một phụ lục hợp lệ được tìm thấy muộn, phải tái thẩm định có kiểm soát, không sửa âm thầm lịch sử đã chi.

### 3.7. Kết luận người được hưởng

Sự kiện xảy ra lúc 18:30 ngày 11/09, **trước** 00:00 ngày 12/09. Theo R4 và R7, B1 chưa được dùng cho sự kiện này. MAIN-D dùng B0. ACC-D cũng dùng B0; ngoài lý do thời gian, B1 vốn không có phạm vi sửa ACC-D.

| Người | Quyền hưởng MAIN-D theo B0 | Phép tính | Số tiền |
|---|---:|---|---:|
| An | 60% | 1.200.000.000 × 60% | 720.000.000 đồng |
| Lan | 40% | 1.200.000.000 × 40% | 480.000.000 đồng |
| Bảo | 0% của sự kiện này | Không thuộc B0 | 0 đồng |
| Hoàng | 0% | Chỉ đại diện làm thủ tục | 0 đồng |
| **Tổng** | **100%** | | **1.200.000.000 đồng** |

“Bảo nhận 0 đồng” chỉ là kết quả của **MAIN-D trong sự kiện cụ thể này**, không phủ nhận B1 tồn tại và cũng không kết luận về quyền của Bảo trong mọi quan hệ dân sự khác.

MAIN-D là khoản cố định theo giả định, không phải hoàn trả chi phí tang lễ. Không yêu cầu hóa đơn tang lễ để biến khoản này thành bồi hoàn thực chi; cũng không áp một mức khấu trừ của sản phẩm điều trị khác vào MAIN-D.

### 3.8. Trạng thái quyền lợi và trạng thái thanh toán

| Nhánh | Kết luận ở thời điểm 15/09 | Việc được làm | Việc chưa được làm |
|---|---|---|---|
| MAIN-D | Đã đủ căn cứ phạm vi và người hưởng trong đề | Phê duyệt An 720 triệu, Lan 480 triệu; tiếp tục kiểm tra thông tin thanh toán | Chuyển toàn bộ 1,2 tỷ vào tài khoản Hoàng |
| ACC-D | Chưa đủ bằng chứng nguyên nhân theo định nghĩa tai nạn | Yêu cầu bổ sung đúng chứng từ còn thiếu; bảo lưu B0 làm căn cứ người hưởng | Phê duyệt thêm 300 triệu chỉ từ nhãn “tai nạn” trên đơn |
| ACC-D nếu sau đó đủ điều kiện | B0 phân bổ An 60%, Lan 40% | Tính An 180 triệu, Lan 120 triệu và mở quyết định riêng | Tính lại MAIN-D như một quyền lợi mới hoặc dùng B1 cho ACC-D |

300 triệu là số tiền **có điều kiện**. Khi chưa đủ bằng chứng, bảng dự tính không phải quyết định chi. Không cộng 1,2 tỷ và 300 triệu thành khoản đã được chấp thuận 1,5 tỷ.

Quyền nộp và bổ sung của Hoàng được ghi nhận trên hồ sơ. Nếu An hoặc Lan muốn cho Hoàng nhận thay, phải có căn cứ mới đúng phạm vi, còn hiệu lực và được kiểm chứng theo quy trình; không sửa nghĩa của giấy ủy quyền cũ.

### 3.9. Một biên bản kết luận tối thiểu

```text
Hồ sơ: CLM-EX-019 / Sự kiện: EV-019
Quyền lợi: MAIN-D
Mốc sự kiện: 11/09/2026 18:30 UTC+07:00
Căn cứ hợp đồng: BH-EX-019 / phiên bản hiệu lực tại sự kiện
Căn cứ chỉ định: B0, phạm vi MAIN-D, An 60%, Lan 40%
B1: đã xác nhận nhưng bắt đầu 12/09/2026 00:00; không áp cho EV-019
Quyền lợi được chấp thuận: 1.200.000.000 đồng
Phân bổ: An 720.000.000; Lan 480.000.000
Người nộp: Hoàng; thẩm quyền: nộp và bổ sung, không nhận tiền
Thanh toán: lập riêng theo từng người hưởng sau kiểm tra điều kiện nhận tiền
ACC-D: hồ sơ nhánh đang chờ chứng từ nguyên nhân, không tính là đã chấp thuận
Tài liệu tham chiếu: chứng từ sự kiện, hợp đồng, B0, B1 và xác nhận hiệu lực
```

Biên bản thật còn cần người xử lý, người duyệt, thời điểm quyết định, phiên bản quy tắc, danh sách chứng từ có mã và lịch sử điều chỉnh. Không lưu dữ liệu định danh đầy đủ trong phần ghi chú chia sẻ rộng nếu chỉ mã tham chiếu là đủ.

### 3.10. Mẫu đầu ra khép kín: chi trả và đối soát

Để khép kín sản phẩm mẫu đầu-cuối, bổ sung **riêng các dữ kiện giả lập sau cho bước vận hành tiếp theo**. Chúng không làm thay đổi kết luận tại ngày 15/09 khi ACC-D còn chờ bằng chứng:

- Ngày 16/09, thông tin thanh toán của An và Lan đã được kiểm chứng; không phát sinh nhận thay hoặc ràng buộc chung.
- Ngày 17/09, hai giao dịch MAIN-D thành công và được đối soát với đúng hai dòng phân bổ.
- Ngày 20/09, chứng từ bổ sung xác minh sự kiện đáp ứng định nghĩa ACC-D; người có thẩm quyền duyệt riêng 300 triệu theo R3.
- Ngày 21/09, hai giao dịch ACC-D thành công, đối soát xong. Không có quyền lợi khác đang mở trong mẫu.

| Quyền lợi / người hưởng | Căn cứ chỉ định | Đã duyệt | Đã chi thành công | Còn chờ chi |
|---|---|---:|---:|---:|
| MAIN-D / An | B0, 60% | 720 triệu | 720 triệu | 0 |
| MAIN-D / Lan | B0, 40% | 480 triệu | 480 triệu | 0 |
| ACC-D / An | B0, 60% | 180 triệu | 180 triệu | 0 |
| ACC-D / Lan | B0, 40% | 120 triệu | 120 triệu | 0 |
| **Tổng của nhánh hoàn tất này** | **Hai nghĩa vụ riêng** | **1.500 triệu** | **1.500 triệu** | **0** |

Hồ sơ EV-019 chỉ đóng khi các nhánh đã có quyết định, lệnh chi liên kết đúng nghĩa vụ, giao dịch thành công đã được đối soát và không còn việc chờ. Trước ngày 20/09, không được báo ACC-D đã duyệt; trước khi ngân hàng xác nhận thành công, không được ghi đã trả.

**Điểm kiểm soát cuối:** nếu một giao dịch thất bại, giữ nguyên quyền hưởng và quyết định còn hợp lệ; kiểm tra trạng thái giao dịch trước khi lập lần chi lại để tránh trường hợp giao dịch cũ thực tế đã thành công. Không lập thêm quyền lợi hoặc cộng tiền lần thử lại. Các quyết định, chứng từ bổ sung, dòng phân bổ, giao dịch và kết quả đối soát phải truy được về nhau. Ba lựa chọn thiết kế ở mục 4 giải thích vì sao cần tách lịch sử, nhánh quyền lợi và người thực hiện giao dịch; mục 5 giữ các ngoại lệ độc lập để không trộn vào kết quả mẫu này.

## 4. Luồng xác định người nhận và ba lựa chọn thiết kế

### 4.1. Sơ đồ nghiệp vụ

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu"] --> B["Nhận diện hợp đồng và người được bảo hiểm"]
    B --> C["Đối chiếu yêu cầu trùng"]
    C --> D{"Trùng cùng nghĩa vụ?"}
    D -->|Có| E["Gắn về hồ sơ gốc, không chi mới"]
    D -->|Không| F["Tách từng quyền lợi"]
    F --> G["Kiểm chứng sự kiện và thời điểm"]
    G --> H["Chọn bản hợp đồng áp dụng"]
    H --> I["Chọn chỉ định theo thời gian và phạm vi"]
    I --> J{"Căn cứ người hưởng đã rõ?"}
    J -->|Chưa| K["Bổ sung hoặc chuyển xử lý xung đột"]
    J -->|Rồi| L["Xét phạm vi và tính khoản được hưởng"]
    L --> M["Đối chiếu đã duyệt, đã trả và hạn mức liên quan"]
    M --> N["Phân bổ theo người hưởng"]
    N --> O["Kiểm tra đại diện và tài khoản nhận tiền"]
    O --> P["Phê duyệt, chi trả và ghi sổ"]
    P --> Q["Đối soát và lưu dấu vết quyết định"]
    K --> I
```

Hồ sơ bổ sung quay lại điểm đang thiếu, không quay về đầu để sinh một nghĩa vụ thanh toán mới. Nhánh trùng chỉ được đóng sau khi chứng minh cùng nghĩa vụ; cùng một người hoặc cùng một ngày chưa đủ kết luận trùng.

### 4.2. Lựa chọn 1: lưu lịch sử chỉ định thay vì ghi đè

**Thiết kế:** mỗi phiên bản lưu mã, phạm vi quyền lợi, các bên, tỷ lệ/thứ tự, hiệu lực từ–đến, chứng từ và trạng thái pháp lý/nghiệp vụ. Lưu riêng ngày ký, ngày nhận, ngày xác nhận và thời điểm ghi hệ thống.

**Vì sao:** nếu chỉ lưu Lan 70% và Bảo 30% như trạng thái hiện tại, hệ thống không thể tái hiện B0 cho sự kiện ngày 11/09. Phục hồi từ ghi chú tự do vừa khó kiểm chứng vừa dễ sửa nhầm kết quả đã chi.

**Cái giá:** cần xử lý xung đột phiên bản và truy vấn lịch sử, nhưng đổi lại mọi quyết định có thể giải thích bằng chứng từ cụ thể. Không coi việc sửa lỗi nhập liệu là một thay đổi người thụ hưởng mới nếu bản chất chỉ là sửa dữ liệu hiển thị.

### 4.3. Lựa chọn 2: quyết định theo từng quyền lợi

**Thiết kế:** một sự kiện có thể có nhiều nhánh MAIN-D, ACC-D và các quyền lợi khác. Mỗi nhánh giữ bản hợp đồng, chỉ định, tình trạng chứng từ, số tiền và sổ tiêu dùng giới hạn riêng hoặc liên kết đến đúng hạn mức chung.

**Vì sao:** chứng từ tử vong đủ cho MAIN-D không chứng minh đủ nguyên nhân cho ACC-D. B1 chỉ sửa MAIN-D cũng không được lan sang ACC-D. Tách nhánh giúp không giữ toàn bộ hồ sơ chỉ vì một phần chưa rõ, nếu quy trình và căn cứ cho phép giải quyết riêng.

**Cái giá:** trạng thái hồ sơ tổng phải phản ánh “một phần đã quyết định, một phần đang bổ sung”, không giản lược thành đã trả hoặc chưa trả. Cần tránh gửi thông báo làm khách hàng hiểu dự tính là khoản đã duyệt.

### 4.4. Lựa chọn 3: tách người hưởng khỏi người thực hiện giao dịch

**Thiết kế:** lưu riêng người có quyền hưởng, người nộp, người đại diện, người nhận thay và chủ tài khoản. Mỗi quan hệ đại diện có phạm vi, chứng từ và thời hạn.

**Vì sao:** Hoàng có quyền nộp hồ sơ nhưng không có quyền nhận tiền. Ngược lại, người chưa thành niên có thể có phần quyền lợi xác định nhưng chưa hoàn tất điều kiện giải ngân. Một trường “người nhận” duy nhất sẽ làm mất sự khác nhau này.

**Cái giá:** quy trình có thêm kiểm tra thẩm quyền và thông tin thanh toán. Đây là kiểm soát thực chất để tránh trả sai người, không phải lý do tùy tiện yêu cầu lại mọi giấy tờ đã được xác minh.

## 5. Ba ngoại lệ độc lập để mở rộng phân tích

Các nhánh sau **độc lập**, không cộng dồn vào đề chính và không cộng số tiền giữa các nhánh.

### Ngoại lệ A: có xác nhận B1 nhưng thiếu văn bản đồng ý của Minh

**Dữ kiện thay thế:** sự kiện xảy ra ngày 13/09; bản quét đồng ý trong hồ sơ B1 không tồn tại, hoặc chữ ký đang bị tranh chấp. Không giữ giả định R6 của đề chính.

**Xử lý:** không chỉ dựa vào trạng thái “đã xác nhận” để kết luận B1 hợp lệ. Lập yêu cầu kiểm chứng sự đồng ý, chứng từ gốc và tính hợp lệ của xác nhận; đánh dấu nhánh người hưởng đang cần làm rõ. Nếu có mâu thuẫn pháp lý, chuyển đúng thẩm quyền.

Không tự kết luận “B1 vô hiệu nên trả ngay B0” khi thẩm quyền giải thích chưa xác định hoặc còn bằng chứng chưa được kiểm tra. B0 là căn cứ lịch sử cần đối chiếu, không phải nút dự phòng để bỏ qua một tranh chấp có thật. Nếu sau kiểm chứng B1 không hợp lệ và B0 vẫn là chỉ định áp dụng, quyết định mới dựa B0 phải có căn cứ được phê duyệt.

### Ngoại lệ B: khoảng thời gian tử vong cắt qua mốc đổi phiên bản

**Dữ kiện thay thế:** chứng từ ban đầu chỉ xác định tử vong trong khoảng 23:30 ngày 11/09 đến 00:30 ngày 12/09. Không có mốc chính xác đã được chứng minh.

**Xử lý:** cả B0 và B1 đều có thể ảnh hưởng kết quả MAIN-D. Ghi rõ sự không chắc chắn và chứng từ cần làm rõ; không đổi thời điểm thành 00:30 chỉ vì đó là thời gian muộn nhất, cũng không dùng ngày nộp hồ sơ.

Nếu không thể làm rõ bằng chứng, cơ chế xử lý phải theo điều khoản, pháp luật và thẩm quyền giải quyết của doanh nghiệp. BA cần mô hình trạng thái “chưa xác định được phiên bản”, người chịu trách nhiệm và dấu vết quyết định, không tự phát minh quy tắc chia đôi.

### Ngoại lệ C: B1 đã áp dụng nhưng Bảo chưa đủ hồ sơ đại diện

**Dữ kiện thay thế:** sự kiện xảy ra ngày 13/09, B1 đầy đủ và hợp lệ. MAIN-D được chấp thuận 1,2 tỷ; không có tranh chấp người hưởng. Chưa đủ bằng chứng về cơ chế đại diện và tài khoản nhận phần của Bảo.

**Kết quả quyền hưởng:** Lan 840 triệu, Bảo 360 triệu. Phần Bảo không chuyển thành phần Lan chỉ vì Lan là mẹ; việc Lan có đồng thời là người đại diện hợp pháp và được nhận khoản đó theo hình thức nào phải được kiểm chứng.

**Kết quả thanh toán:** có thể ghi “đã xác định quyền hưởng 360 triệu, chưa đủ điều kiện giải ngân” cho Bảo. Với phần Lan, giải quyết riêng nếu không có ràng buộc chung ngăn cản. Không ghi 360 triệu là đã trả, không xóa tên Bảo, không giữ toàn bộ 1,2 tỷ một cách tự động.

## 6. Bổ sung hồ sơ, yêu cầu trùng và hạn mức chung

### 6.1. Ba khái niệm khác nhau

| Tình huống | Cách nhận diện | Hành vi nghiệp vụ |
|---|---|---|
| Bổ sung chứng từ | Cùng sự kiện, cùng quyền lợi, cùng hồ sơ gốc; thêm bằng chứng hoặc khoản chi mới cần xét | Tạo phiên bản đánh giá và chỉ tính phần tăng thêm hợp lệ |
| Yêu cầu trùng | Hai kênh hoặc hai người gửi cùng nghĩa vụ đã được ghi nhận | Liên kết về nghĩa vụ gốc; không cộng lại số tiền |
| Nhiều yêu cầu hợp lệ dùng chung giới hạn | Các nghĩa vụ khác nhau nhưng thuộc cùng khóa hạn mức theo điều khoản | Phân bổ giới hạn còn lại có kiểm soát, không cho từng hồ sơ dùng toàn bộ số dư |

Hai đơn của An và Lan cho cùng MAIN-D không phải hai quyền lợi tử vong độc lập 1,2 tỷ. Hệ thống nên liên kết về một nghĩa vụ 1,2 tỷ và nhiều dòng phân bổ người hưởng. Hai lần gửi cùng ảnh qua cổng và email cũng không mặc nhiên là hai hồ sơ khác nhau.

Ngược lại, MAIN-D và ACC-D trong đề là hai quyền lợi riêng có thể cùng phát sinh; không được loại ACC-D như một yêu cầu trùng chỉ vì cùng sự kiện và cùng người được bảo hiểm.

### 6.2. Ví dụ phụ độc lập: quyền lợi điều trị MED-X

Ví dụ này dùng **sản phẩm giả lập khác và người được bảo hiểm khác còn sống**, không cộng vào BH-EX-019. Người nhận quyền lợi điều trị thực hiện theo điều khoản MED-X; không mang danh sách thụ hưởng tử vong B0/B1 sang đây.

Quy tắc MED-X cho bộ đề phụ:

- Hạn mức bồi hoàn 80 triệu đồng/người/năm bảo hiểm, cùng một nhóm quyền lợi.
- Khấu trừ 2 triệu đồng **mỗi sự kiện**, không trừ lại ở mỗi lần bổ sung của sự kiện đó.
- Không có đồng chi trả hay giới hạn con trong ví dụ; toàn bộ chi phí nêu ra đều đã được kiểm chứng hợp lệ.
- Khoản đã chi trước E7 là 45 triệu đồng. E7 ban đầu có chi phí 22 triệu, đã trả 20 triệu sau khấu trừ.
- E7 bổ sung hóa đơn mới 18 triệu, chưa từng được xét hoặc chi; một bản gửi email và một bản trên cổng là cùng hóa đơn.

Tính tại thời điểm trước khi có nghĩa vụ khác chiếm dụng giới hạn:

```text
Tổng chi phí E7 sau bổ sung = 22 + 18 = 40 triệu
Quyền lợi E7 trước xét giới hạn năm = 40 - 2 = 38 triệu
E7 đã trả = 20 triệu
Phần tăng thêm trước giới hạn = 38 - 20 = 18 triệu
Hạn mức năm còn lại = 80 - 45 - 20 = 15 triệu
Phần bổ sung được chấp thuận tối đa = min(18, 15) = 15 triệu
E7 nhận lũy kế = 20 + 15 = 35 triệu
Tổng chi năm sau lần này = 45 + 35 = 80 triệu
```

Không trả thêm 38 triệu, không khấu trừ lại 2 triệu, không trả 15 triệu cho mỗi kênh gửi. Ba triệu không được bồi hoàn vì hết hạn mức phải có lý do quyết định rõ; không đổi thành khấu trừ hay loại trừ.

### 6.3. Nhánh đồng thời: hồ sơ E8 đã chiếm dụng 12 triệu

Đây là **nhánh thay thế** cho phép tính phần bổ sung E7 ở trên. Giả sử trước khi duyệt bổ sung E7, một hồ sơ E8 hợp lệ cùng người, cùng năm và cùng nhóm giới hạn đã được duyệt 12 triệu nhưng chưa chuyển tiền.

```text
Đã chi thực tế = 65 triệu
Đã duyệt chưa chi E8 = 12 triệu
Giới hạn còn khả dụng = 80 - 65 - 12 = 3 triệu
E7 bổ sung tối đa = min(18, 3) = 3 triệu
Tổng nghĩa vụ sau duyệt = 65 + 12 + 3 = 80 triệu
```

Nếu chỉ trừ tiền đã ra ngân hàng, cả E7 và E8 có thể cùng dùng một số dư và làm vượt giới hạn. Cần giữ chỗ nghĩa vụ trong một thao tác kiểm soát đồng thời; quy tắc ưu tiên hồ sơ phải được xác định, không để thứ tự nhấn nút tùy tiện quyết định quyền khách hàng.

Phân biệt khoản đã duyệt chưa chi với giữ chỗ tạm để xử lý: nếu có cả hai, phải quy định thời hạn và chuyển trạng thái để **không trừ hai lần cùng một nghĩa vụ**. Khi hủy quyết định hoặc giao dịch thất bại, hoàn lại/giữ lại giới hạn phải theo đúng trạng thái nghĩa vụ, không chỉ theo mã lỗi ngân hàng.

## 7. Dữ liệu và bảng quyết định cần bàn giao

### 7.1. Bộ dữ liệu tối thiểu

| Nhóm | Dữ liệu nghiệp vụ cần có | Mục đích |
|---|---|---|
| Định danh hợp đồng | Mã hợp đồng, loại cá nhân/nhóm, người được bảo hiểm, phiên bản sản phẩm | Không lấy quyền thay đổi của hợp đồng cá nhân áp cho hợp đồng nhóm |
| Lịch sử chỉ định | Mã phiên bản, quyền lợi thuộc phạm vi, người hưởng, tỷ lệ hoặc thứ tự, hiệu lực từ–đến | Tái hiện đúng chỉ định tại sự kiện |
| Bằng chứng thay đổi | Người yêu cầu, thẩm quyền, chữ ký/đồng ý, ngày nhận, ngày xác nhận, chứng từ | Kiểm chứng tính hợp lệ, không chỉ hình thức trạng thái |
| Sự kiện | Mã sự kiện, loại sự kiện, thời điểm và độ chắc chắn, chứng từ nguồn | Chọn phiên bản và xét điều kiện quyền lợi |
| Nghĩa vụ quyền lợi | Mã quyền lợi, số được duyệt, căn cứ tính, người hưởng, lần điều chỉnh | Không tạo thêm nghĩa vụ khi bổ sung |
| Đại diện và thanh toán | Người đại diện, phạm vi, thời hạn, căn cứ nhận thay, người đứng tên tài khoản | Chuyển tiền đúng thẩm quyền |
| Giới hạn | Khóa giới hạn, kỳ bảo hiểm, nhóm sản phẩm/quyền lợi, đã chi và nghĩa vụ chưa chi | Kiểm soát dùng chung và số dư |
| Dấu vết | Người xử lý/duyệt, thời điểm, phiên bản quy tắc, thay đổi và lý do | Có thể giải trình, đối soát và tái thẩm định |

Không yêu cầu thu thập thêm toàn bộ thông tin gia đình nếu không cần cho quyết định. Bằng chứng nhạy cảm phải được phân quyền; bản mô tả nghiệp vụ dùng mã và ví dụ giả lập.

### 7.2. Bảng quyết định rút gọn

| Điều kiện | Quyết định người hưởng | Hướng xử lý hồ sơ |
|---|---|---|
| B1 hợp lệ nhưng sự kiện trước hiệu lực B1 | Dùng phiên bản trước còn hiệu lực trong đúng phạm vi | Nêu rõ mốc so sánh, không dùng trạng thái hiện hành |
| B1 hợp lệ, sự kiện từ mốc hiệu lực, phạm vi có MAIN-D | Dùng B1 cho MAIN-D | Kiểm tra tỷ lệ, danh tính, điều kiện nhận tiền |
| B1 không bao phủ ACC-D | Không thay chỉ định ACC-D bằng B1 | Tìm phiên bản áp dụng riêng cho ACC-D |
| Chưa chứng minh đồng ý hoặc có tranh chấp chữ ký | Chưa tự chốt phiên bản mới | Bổ sung/kiểm chứng, chuyển thẩm quyền khi cần |
| Người nộp chỉ được ủy quyền thủ tục | Không biến thành người hưởng hoặc người nhận tiền | Cho làm thủ tục trong phạm vi được chứng minh |
| Người hưởng chưa đủ hồ sơ đại diện để nhận tiền | Giữ kết quả quyền hưởng đã có căn cứ | Tách trạng thái chưa giải ngân, yêu cầu đúng phần thiếu |
| Hồ sơ là bản gửi trùng | Giữ nghĩa vụ gốc và phần phân bổ gốc | Liên kết, không sinh lệnh chi mới |
| Hồ sơ hợp lệ nhưng cùng dùng một giới hạn | Xét trong số dư có tính nghĩa vụ đang tồn tại | Cập nhật giới hạn và quyết định một cách nhất quán |

Nếu một người thụ hưởng chết trước người được bảo hiểm, không được tự chuyển tỷ lệ của họ cho người nộp hồ sơ hoặc mặc định chia lại cho những người còn sống. Phải tìm điều khoản người thụ hưởng dự phòng, điều kiện thứ tự và căn cứ pháp luật phù hợp; thời điểm chết và quan hệ đại diện/thừa kế là dữ kiện phải kiểm chứng. Trường hợp người hưởng chết sau khi quyền đã phát sinh là nhánh khác, không dùng chung một quy tắc tự động.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa trong phân tích nghiệp vụ |
|---|---|---|
| Dùng danh sách mới nhất trên màn hình | Sự kiện cũ bị chuyển sang người mới | Truy vấn lịch sử theo ngày sự kiện và phạm vi quyền lợi |
| Lấy ngày ký yêu cầu làm ngày hiệu lực | B1 được áp sớm hơn căn cứ | Lưu và đối chiếu riêng từng mốc, chỉ dùng mốc có căn cứ |
| Lấy ngày nộp yêu cầu chi trả làm mốc chọn chỉ định | Người nộp muộn làm thay đổi kết quả | Dùng mốc sự kiện theo đúng định nghĩa của quyền lợi |
| Thấy đã xác nhận là bỏ qua hồ sơ đồng ý có tranh chấp | Công nhận thay đổi chưa được kiểm chứng | Có kiểm soát tính hợp lệ và nhánh chuyển thẩm quyền |
| B1 sửa MAIN-D nhưng hệ thống sửa mọi quyền lợi | ACC-D bị phân bổ sai | Chỉ định phải có phạm vi; không tự sao chép qua sản phẩm |
| Đồng nhất bên mua với người được bảo hiểm | Thiếu chữ ký hoặc gán sai quyền | Lưu vai trò riêng và điều kiện của từng vai trò |
| Cho Hoàng nhận tiền vì đã nộp đủ hồ sơ | Trả sai người có quyền hưởng | Kiểm tra riêng thẩm quyền nhận tiền và tài khoản |
| Chuyển phần của Bảo vào phần Lan | Làm mất quyền lợi độc lập của trẻ | Tách chủ thể hưởng và người đại diện, kiểm chứng cơ chế chi |
| Tự chia lại phần người đã chết hoặc coi mọi khoản là di sản | Áp sai nhánh pháp lý/nghiệp vụ | Xác định thời điểm, điều khoản dự phòng và thẩm quyền kết luận |
| Cộng hai đơn cho cùng MAIN-D thành hai khoản 1,2 tỷ | Trả trùng nghĩa vụ | Một nghĩa vụ, nhiều dòng phân bổ và nhiều người làm thủ tục |
| Xem ACC-D là hồ sơ trùng của MAIN-D | Từ chối một quyền lợi riêng có thể hợp lệ | So khớp ở cấp quyền lợi và nghĩa vụ, không chỉ cấp sự kiện |
| Bổ sung hóa đơn thì trả lại tổng lũy kế | Trả trùng phần đã giải quyết | Tính mức lũy kế mới rồi trừ nghĩa vụ đã ghi nhận phù hợp |
| Chỉ trừ hạn mức đã thực trả | Nhiều hồ sơ duyệt đồng thời vượt trần | Tính cả nghĩa vụ đã duyệt chưa chi, quản lý giữ chỗ không trùng |
| Đưa khấu trừ điều trị vào quyền lợi tử vong cố định | Trả thiếu không có căn cứ | Lấy đúng quy tắc theo quyền lợi và phiên bản hợp đồng |
| Ghi “đã trả” khi mới duyệt người hưởng | Sai đối soát và thông báo khách hàng | Tách xác định quyền hưởng, duyệt khoản chi và giao dịch thành công |

## 8. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dành cho thiết kế của bộ đề. Có thể triển khai thành ca kiểm thử, không thay thế thẩm định pháp lý của hồ sơ thật.

1. **AC01 – Sự kiện trước B1:** Với sự kiện 11/09 lúc 18:30, dù hồ sơ nộp 13/09, MAIN-D chọn B0 và lưu lý do loại B1 do chưa tới hiệu lực.
2. **AC02 – Đúng ranh giới:** Với sự kiện đúng 00:00 ngày 12/09 và B1 hợp lệ, MAIN-D chọn B1; B0 không đồng thời áp dụng.
3. **AC03 – Phạm vi thay đổi:** Khi B1 chỉ có MAIN-D, kết quả ACC-D vẫn dựa phiên bản dành cho ACC-D, không kế thừa Lan 70%/Bảo 30%.
4. **AC04 – Tỷ lệ và số tiền:** Với đề chính, phân bổ MAIN-D là An 720 triệu, Lan 480 triệu, tổng 1,2 tỷ; không có dòng hưởng cho Hoàng hoặc Bảo.
5. **AC05 – Bằng chứng hiệu lực:** Mọi quyết định chọn B0/B1 truy ra được xác nhận và khoảng hiệu lực, không chỉ trạng thái hiện tại trên hồ sơ khách hàng.
6. **AC06 – Thiếu đồng ý:** Khi thiếu hoặc tranh chấp chứng từ đồng ý của Minh, hệ thống không tự dùng B1 để giải ngân; có nhánh kiểm chứng và người chịu trách nhiệm.
7. **AC07 – Không rõ thời điểm:** Khi khoảng thời gian sự kiện cắt qua mốc đổi phiên bản, kết quả là cần làm rõ, không tự chọn mốc đầu/cuối khoảng.
8. **AC08 – Đúng thẩm quyền:** Giấy ủy quyền của Hoàng chỉ cho làm thủ tục không cho tạo lệnh chi vào tài khoản Hoàng.
9. **AC09 – Người chưa thành niên:** Với B1 hợp lệ sau hiệu lực, phần Bảo vẫn là 360 triệu khi thiếu hồ sơ đại diện; chưa giải ngân không đồng nghĩa không được hưởng.
10. **AC10 – Tách nhánh quyền lợi:** Chứng từ nguyên nhân ACC-D còn thiếu không tự làm MAIN-D quay về chưa đủ hồ sơ nếu MAIN-D đã đủ căn cứ và không có ràng buộc chung.
11. **AC11 – Hồ sơ trùng:** Gửi lại cùng MAIN-D qua kênh khác liên kết nghĩa vụ gốc, không sinh thêm tổng quyền lợi hoặc lệnh chi.
12. **AC12 – Bổ sung tăng thêm:** MED-X có chi phí lũy kế 40 triệu, khấu trừ một lần 2 triệu, đã trả 20 triệu và còn giới hạn 15 triệu thì chỉ duyệt thêm tối đa 15 triệu.
13. **AC13 – Giới hạn dùng chung:** Nếu E8 đã duyệt chưa chi 12 triệu trong nhánh đồng thời, E7 chỉ còn khả dụng 3 triệu; tổng nghĩa vụ không vượt 80 triệu.
14. **AC14 – Không nhân đôi giữ chỗ:** Một khoản chuyển từ giữ chỗ sang đã duyệt rồi đã chi chỉ tiêu dùng giới hạn một lần; hủy hoặc điều chỉnh phải có dấu vết.
15. **AC15 – Điều chỉnh muộn:** Tài liệu hợp lệ tìm thấy sau quyết định mở quy trình tái thẩm định/điều chỉnh; không sửa lịch sử và gửi lại toàn bộ tiền như một khoản mới.
16. **AC16 – Đối soát:** Kết quả tách được số có quyền hưởng, số đã duyệt, số đã chi thành công và số đang chờ; tổng phân bổ khớp nghĩa vụ của từng quyền lợi.

## Bài thực hành

Mỗi bài là một tình huống **độc lập**. Chỉ thay những dữ kiện được nêu, không cộng tiền giữa các bài. Hãy ghi căn cứ phiên bản, phép tính và hành động tiếp theo trước khi mở đáp án.

### Bài 1. Sự kiện sau ngày B1 bắt đầu

Giữ quy tắc và phiên bản của BH-EX-019, nhưng sự kiện tử vong xảy ra 09:00 ngày 13/09. B1 đầy đủ và hợp lệ; MAIN-D và ACC-D đều đã đủ điều kiện chi. Tính phần của từng người theo từng quyền lợi.

<details>
<summary>Đáp án và giải thích bài 1</summary>

MAIN-D dùng B1: Lan nhận 1.200 × 70% = **840 triệu**, Bảo nhận **360 triệu**. Việc giải ngân phần Bảo còn phụ thuộc kiểm tra cơ chế đại diện theo R8; quyền hưởng không đổi vì thủ tục này.

ACC-D không thuộc phạm vi B1 nên dùng B0: An nhận 300 × 60% = **180 triệu**, Lan nhận **120 triệu**. Tổng nghĩa vụ hai quyền lợi là 1,5 tỷ, nhưng phải giữ dòng phân bổ và chứng từ riêng. Hoàng không có phần hưởng.

Lỗi cần tránh: chia cả 1,5 tỷ cho Lan/Bảo theo 70%/30%, hoặc cho rằng B1 tự thay toàn bộ B0.

</details>

### Bài 2. Không có tỷ lệ hoặc thứ tự

Một hợp đồng cá nhân khác có quyền lợi tử vong cố định 1,2 tỷ đồng, chỉ định hợp lệ ba người X, Y, Z; không xác định tỷ lệ hay thứ tự. Đề cho biết áp dụng nguyên tắc chia đều theo Điều 41 khoản 2; không có quyền ưu tiên hoặc tình huống đặc biệt khác. Người X nộp toàn bộ hồ sơ. X có nhận nhiều hơn không?

<details>
<summary>Đáp án và giải thích bài 2</summary>

Mỗi người có phần **400 triệu đồng**. X nộp hồ sơ không làm thay đổi tỷ lệ hưởng. Phải kiểm tra riêng quyền làm thủ tục, đại diện và phương thức chi cho từng người; không trả toàn bộ cho X nếu không có căn cứ nhận thay hợp lệ.

Đây là nhánh không xác định cả tỷ lệ lẫn thứ tự theo dữ kiện bài. Nếu có chỉ định theo thứ tự ưu tiên, không được biến thành ba phần chia đều mà chưa đọc điều kiện của thứ tự đó.

</details>

### Bài 3. Có dấu “đã xử lý” nhưng thiếu căn cứ đồng ý

Sự kiện xảy ra 13/09. Màn hình ghi B1 “đã xử lý”, nhưng không tìm được văn bản đồng ý của Minh; người hưởng theo B0 và B1 đang có ý kiến khác nhau. Có được trả ngay cho Lan và Bảo theo B1 không? Có được tự trả B0 không?

<details>
<summary>Đáp án và giải thích bài 3</summary>

Không trả ngay theo B1 chỉ từ dấu “đã xử lý”. Cần tìm chứng từ tiếp nhận, đồng ý, xác nhận và kiểm chứng tính hợp lệ; ghi nhận tranh chấp và chuyển thẩm quyền khi cần.

Cũng không tự chọn B0 để giải ngân toàn bộ như thể không có tranh chấp. Phải làm rõ phiên bản áp dụng và cơ sở giải quyết trước. Hồ sơ ghi rõ phần thiếu, ai xử lý, thời điểm theo dõi và căn cứ cho quyết định sau cùng; không đóng với lý do chung chung “sai người thụ hưởng”.

</details>

### Bài 4. Phần của trẻ đã xác định nhưng chưa giải ngân

MAIN-D đã áp dụng B1 hợp lệ và được duyệt 1,2 tỷ. Lan có đủ điều kiện nhận phần riêng của mình; chưa xác minh được cơ chế đại diện và tài khoản nhận 360 triệu của Bảo. Không có lệnh phong tỏa hay tranh chấp chung; quy trình giả lập cho phép giải quyết riêng phần đã đủ căn cứ. Hãy mô tả kết quả quyền hưởng, kết quả thanh toán và việc cần bổ sung.

<details>
<summary>Đáp án và giải thích bài 4</summary>

Quyền hưởng: Lan **840 triệu**, Bảo **360 triệu**. Phần Bảo ghi đã xác định quyền hưởng nhưng chưa đủ điều kiện giải ngân. Không gộp 360 triệu vào phần Lan, không ghi là bị từ chối.

Theo quy trình giải quyết riêng đã được cho trong đề, phần Lan có thể tiếp tục thanh toán sau các kiểm tra thông thường. Phần Bảo cần bằng chứng về người đại diện, phạm vi thẩm quyền và phương thức nhận tiền phù hợp. Không mặc định chỉ vì quan hệ mẹ–con mà mọi tài khoản của Lan đều được phép nhận thay.

</details>

### Bài 5. Bổ sung cùng hóa đơn và giới hạn đã bị chiếm dụng

Dùng MED-X: đã trả 65 triệu trong năm, gồm 20 triệu của E7; bổ sung E7 làm phần tăng thêm trước giới hạn là 18 triệu. E8 cùng giới hạn đã duyệt chưa chi 12 triệu. Hóa đơn bổ sung E7 được gửi qua hai kênh. Số tối đa duyệt thêm cho E7 là bao nhiêu? Bản gửi thứ hai làm gì? Bàn giao thêm một dòng quyết định có khóa hạn mức và ba điều kiện nghiệm thu để hai kênh xử lý đồng thời không vượt trần hoặc nhân đôi nghĩa vụ.

<details>
<summary>Đáp án và giải thích bài 5</summary>

Giới hạn còn khả dụng là 80 − 65 − 12 = **3 triệu đồng**. E7 được duyệt thêm tối đa **3 triệu**, không phải 15 hoặc 18 triệu. Tổng đã chi và nghĩa vụ mới là 65 + 12 + 3 = 80 triệu.

Bản gửi thứ hai liên kết về cùng chứng từ và nghĩa vụ E7, không tạo thêm khoản 3 triệu. Khấu trừ được áp một lần mỗi sự kiện theo giả định; không khấu trừ lại chỉ vì có lần bổ sung hoặc kênh gửi khác.

**Dòng quyết định mẫu:** `MED-X / người được bảo hiểm của ví dụ / năm bảo hiểm đang xét / nhóm quyền lợi MED-X`: đã chi 65 triệu; E8 đã duyệt chưa chi 12 triệu; còn khả dụng 3 triệu; bổ sung E7 duyệt 3 triệu; phần tăng thêm 15 triệu còn lại không được duyệt do hết hạn mức; bản gửi trùng liên kết về nghĩa vụ E7. Khóa dùng chính người, năm và nhóm giới hạn đã cho, không dùng tên người nộp hoặc kênh gửi làm khóa mới.

Ba điều kiện nghiệm thu cần bàn giao:

1. Hai kênh gửi cùng hóa đơn E7 chỉ tạo một phần điều chỉnh 3 triệu; kênh đến sau trả lại mã nghĩa vụ đã có, không trừ hạn mức lần hai.
2. Kiểm tra số dư và ghi nhận nghĩa vụ mới phải nhất quán; sau khi duyệt E7, `65 + 12 + 3 = 80 triệu`, không có giao dịch đồng thời nào tiếp tục dùng lại 3 triệu đó.
3. Khi E8 chuyển từ đã duyệt sang đã chi, số khả dụng vẫn bằng 0, vì chỉ chuyển trạng thái cùng nghĩa vụ 12 triệu. Nếu E8 bị hủy hợp lệ, chỉ hoàn lại đúng 12 triệu một lần và lưu căn cứ; mọi lần xét lại E7 là một quyết định điều chỉnh có kiểm soát, không tự động chi lại toàn bộ E7.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ngày doanh nghiệp nhận yêu cầu thay đổi chưa đủ để chọn người hưởng?
2. Vì sao phải có phạm vi quyền lợi trên phiên bản chỉ định?
3. Người được ủy quyền nộp hồ sơ có mặc nhiên được nhận tiền không?
4. MAIN-D đã đủ nhưng ACC-D đang thiếu chứng từ thì có phải mọi nhánh đều dừng không?
5. Khi nào cùng một sự kiện không có nghĩa là yêu cầu trùng?
6. Vì sao giới hạn còn lại không thể chỉ tính từ tiền đã chuyển thành công?
7. Người hưởng chết trước người được bảo hiểm có tự động được thay bằng người thừa kế của họ không?
8. Khi tài liệu hiệu lực được tìm thấy muộn, có được sửa trực tiếp người hưởng trên quyết định đã chi không?

<details>
<summary>Gợi ý đáp án tự kiểm tra</summary>

1. Phải đối chiếu điều kiện hợp lệ và mốc hiệu lực trong căn cứ áp dụng; ngày nhận là một mốc chứng cứ, không tự thay mọi mốc khác.
2. Một thay đổi có thể chỉ áp một quyền lợi. Không có phạm vi dễ làm chỉ định MAIN-D lan sang ACC-D hoặc khoản điều trị.
3. Không. Thẩm quyền làm thủ tục và nhận tiền là hai phạm vi riêng, cần bằng chứng thích hợp.
4. Không tự động. Xét từng nhánh và ràng buộc chung; bộ đề cho phép giải quyết MAIN-D riêng nếu đã đủ căn cứ.
5. Khi có hai quyền lợi khác nhau như MAIN-D và ACC-D cùng phát sinh, hoặc hai nghĩa vụ hợp lệ khác nhau. Cần so khớp đến cấp nghĩa vụ.
6. Khoản đã duyệt chưa chi và giữ chỗ hợp lệ có thể đã chiếm dụng giới hạn; bỏ qua sẽ cho nhiều hồ sơ cùng sử dụng một số dư.
7. Không tự động. Cần điều khoản dự phòng, thứ tự, thời điểm chết và căn cứ pháp luật được giải thích đúng thẩm quyền.
8. Không. Phải tái thẩm định/điều chỉnh có kiểm soát, lưu quyết định cũ, số đã chi, nghĩa vụ tăng/giảm và căn cứ phê duyệt mới.

</details>

## Checklist nghiệm thu

- [ ] Xác định hợp đồng cá nhân hay nhóm, không gán sai quyền chỉ định.
- [ ] Phân biệt bên mua bảo hiểm với người được bảo hiểm.
- [ ] Phân biệt người hưởng với người nộp, người đại diện và chủ tài khoản.
- [ ] Có chứng từ nguồn và độ chắc chắn của thời điểm sự kiện.
- [ ] Có bản hợp đồng, sản phẩm và phụ lục áp dụng tại sự kiện.
- [ ] Lưu đủ ngày ký, ngày nhận, ngày xác nhận, ngày hiệu lực và ngày ghi hệ thống.
- [ ] Mỗi chỉ định có phạm vi quyền lợi rõ ràng.
- [ ] Không có khoảng hiệu lực chồng lấn hoặc khoảng trống chưa được giải thích.
- [ ] Đã kiểm chứng sự đồng ý và thẩm quyền ký cần thiết.
- [ ] Đã kiểm tra danh tính, tỷ lệ hoặc thứ tự và tình trạng người hưởng liên quan.
- [ ] Có nhánh riêng cho người chưa thành niên hoặc cần đại diện.
- [ ] Không tự quyết nhánh người hưởng chết trước, chết sau hoặc đang tranh chấp.
- [ ] Tách quyền lợi cố định khỏi quyền lợi bồi hoàn chi phí.
- [ ] Lấy đúng khấu trừ, giới hạn, khoản cấn trừ và số còn được chi theo từng sản phẩm.
- [ ] Một nghĩa vụ có thể có nhiều người nộp nhưng không nhân đôi tổng số tiền.
- [ ] Hồ sơ bổ sung gắn về hồ sơ gốc và chỉ tạo phần thay đổi hợp lệ.
- [ ] Hạn mức chung tính cả nghĩa vụ đã duyệt chưa chi, không trừ trùng giữ chỗ.
- [ ] Tách trạng thái xác định quyền hưởng, phê duyệt và thanh toán thành công.
- [ ] Mỗi kết luận truy ra được chứng từ, phiên bản quy tắc và người phê duyệt.
- [ ] Thông báo và dữ liệu chia sẻ không làm lộ thông tin định danh không cần thiết.

## Ghi nhớ

**Kết luận:** Xác định đúng người nhận không bắt đầu từ số tài khoản mà từ quyền lợi, thời điểm sự kiện và lịch sử chỉ định có căn cứ. Sau khi chứng minh quyền hưởng, vẫn phải kiểm tra đại diện, nghĩa vụ đã ghi nhận và số còn được chi để không trả sai người, trả trùng hoặc vượt giới hạn.

## Tài liệu tham khảo

1. **Văn phòng Quốc hội – Luật Kinh doanh bảo hiểm, Văn bản hợp nhất 31/VBHN-VPQH.** Đối chiếu Điều 41 về chỉ định/thay đổi người thụ hưởng và Điều 42 về hợp đồng nhóm. [Bản PDF trên Cổng Thông tin điện tử Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).
2. **Sun Life Việt Nam – Quy tắc và điều khoản SUN – VỮNG BƯỚC, bản 22/04/2026.** Điều 7.1 là ví dụ điều kiện thay đổi theo một sản phẩm cụ thể; không áp nguyên xi sang BH-EX-019 hay doanh nghiệp khác. [Tài liệu sản phẩm chính thức](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-sun-vung-buoc-22042026.pdf).
3. **Manulife Việt Nam – Các giao dịch liên quan đến hợp đồng bảo hiểm.** Mục thay đổi người thụ hưởng minh họa yêu cầu chứng từ và chữ ký vận hành. [Hướng dẫn dịch vụ chính thức](https://www.manulife.com.vn/vi/dich-vu/cac-giao-dich-lien-quan-den-hop-dong-bao-hiem.html).

