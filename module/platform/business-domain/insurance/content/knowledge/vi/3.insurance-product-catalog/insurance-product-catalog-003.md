# Chương trình bảo hiểm, gói quyền lợi và phân hạng bảo vệ

> Tên một chương trình hoặc nhãn “Cao cấp” chưa cho biết một người thực sự được bảo hiểm cho quyền lợi nào. Khi phân tích danh mục sản phẩm, phải tách cấu hình được phép chào bán, lựa chọn đã được chấp thuận trên hợp đồng và phiên bản có hiệu lực tại ngày xảy ra sự kiện; chỉ sau đó mới xác định phạm vi, cách tính và phần hạn mức còn được sử dụng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt sản phẩm, chương trình triển khai, gói quyền lợi, phân hạng bảo vệ và lựa chọn thực tế của người tham gia.
- Chuyển một bảng so sánh thương mại thành ma trận cấu hình có điều kiện bắt buộc, tùy chọn, phụ thuộc và không tương thích.
- Đặc tả sự khác biệt giữa các hạng bằng quyền lợi, đơn vị giới hạn, khấu trừ, phạm vi và điều kiện, không chỉ bằng tên hoặc mức phí.
- Truy ngược từ hồ sơ yêu cầu đến đúng cấu hình hợp đồng theo người, quyền lợi và ngày sự kiện.
- Xử lý thay đổi gói, nâng hạng, hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ dùng chung hạn mức mà không tự tạo quyền lợi hoặc nạp lại hạn mức.

Bài học dành cho phân tích nghiệp vụ bảo hiểm, không hướng dẫn chọn mua một sản phẩm cụ thể. Các mã, tổ chức, con người, điều khoản, thời điểm và số tiền trong ví dụ đều là giả định học tập. Mô hình phân tầng dưới đây là cách tổ chức một danh mục để phân tích, không phải một hệ thuật ngữ pháp lý áp dụng cho mọi doanh nghiệp.

## 1. Một tên gọi có thể đang chỉ nhiều lớp khác nhau

### 1.1. Tách câu hỏi trước khi đặt tên thực thể

Trong trao đổi nghiệp vụ, người bán hàng có thể nói “chương trình”, bộ phận sản phẩm nói “plan”, bảng quyền lợi nói “gói”, còn màn hình tiếp nhận chỉ hiển thị “hạng Vàng”. Các từ này không bảo đảm quan hệ một-một. Cần xác nhận từng bên đang dùng chúng cho đối tượng nào.

| Lớp phân tích | Câu hỏi cần trả lời | Ví dụ giả định | Không được tự suy ra |
|---|---|---|---|
| Sản phẩm | Bộ cam kết và cơ chế nghiệp vụ nào đang được cung cấp? | Sản phẩm sức khỏe `SK-27` | Mọi người mua sản phẩm đều có cùng quyền lợi |
| Chương trình triển khai | Sản phẩm được tổ chức cho nhóm khách hàng, kênh hoặc thỏa thuận nào? | Chương trình nhân viên `ABC-2027` | Chương trình chính là hợp đồng của từng người |
| Gói quyền lợi | Những nhóm quyền lợi nào được kết hợp hoặc lựa chọn cùng nhau? | `CORE`, `CORE-OUT` | Tên gói bao hàm mọi quyền lợi xuất hiện trong danh mục |
| Phân hạng bảo vệ | Mức tham số hoặc phạm vi nào được áp dụng cho gói? | `C1`, `C2` | Hạng cao hơn luôn tốt hơn ở mọi chiều |
| Lựa chọn trên hợp đồng | Người nào đã được chấp thuận tham gia cấu hình nào và từ khi nào? | Minh: `CORE-OUT/C1` từ 01/01 | Cấu hình được phép bán là cấu hình Minh đã mua |
| Quyền lợi cụ thể | Sự kiện nào được xét và tính bằng quy tắc nào? | Nội trú, ngoại trú | Có tên nhóm quyền lợi là đủ để được chi trả |

Nếu trong một doanh nghiệp, “chương trình 1” thực chất là một cột mức quyền lợi, hãy ghi đúng nghĩa đó trong bảng thuật ngữ của dự án. Không ép doanh nghiệp đổi tên chỉ để khớp sơ đồ. Điều cần giữ là ranh giới giữa **danh mục**, **tổ hợp được phép**, **lựa chọn đã chấp thuận** và **quyền lợi được thực hiện**.

### 1.2. Danh mục không phải hồ sơ tham gia

Một danh mục có thể chứa nhiều gói và hạng nhưng hợp đồng cụ thể chỉ chọn một phần. Ngược lại, một hợp đồng có nhiều thành viên có thể gắn cấu hình khác nhau cho từng nhóm hoặc từng người nếu thỏa thuận cho phép.

Ví dụ:

- Danh mục cho phép `CORE` hoặc `CORE-OUT` ở hai hạng C1/C2.
- Chương trình ABC chỉ mở C1 cho nhóm N1, mở C1/C2 cho nhóm N2.
- Minh thuộc nhóm N1 nên tại thời điểm đề nghị chỉ có các lựa chọn C1 được phép.
- Một phương án C2 trên màn hình so sánh không chứng minh Minh đã được chấp thuận C2.
- Người có thẩm quyền phê duyệt thay đổi C2 vào một ngày sau đó không tự làm C2 áp dụng cho sự kiện cũ.

Cần lưu được lý do một lựa chọn bị chặn: không có trong chương trình, không đủ điều kiện tham gia, thiếu quyền lợi nền bắt buộc hay chưa đến thời điểm thay đổi. Các lý do này khác với quyết định một yêu cầu chi trả có thuộc phạm vi hay không.

## 2. Gói quyền lợi là một tổ hợp có quy tắc

### 2.1. Không xem gói như danh sách nhãn

Một gói có thể có thành phần bắt buộc, thành phần chọn thêm và lựa chọn loại trừ nhau. Đặc tả phải nói được cả **những gì có trong gói** và **những tổ hợp không được tạo**.

Bảng sau là mô hình giả định của sản phẩm `SK-27`:

| Thành phần | Ý nghĩa trong mô hình | Quy tắc lựa chọn đã chốt |
|---|---|---|
| `CORE` | Nhóm quyền lợi điều trị nội trú | Bắt buộc cho mọi cấu hình được chấp thuận |
| `OUT` | Nhóm quyền lợi điều trị ngoại trú | Tùy chọn, chỉ được chọn khi đã có CORE |
| `DENT` | Nhóm quyền lợi nha khoa | Không mở trong chương trình ABC-2027 |
| `C1` hoặc `C2` | Bộ tham số phân hạng | Mỗi người chỉ có một hạng cho toàn bộ cấu hình tại một thời điểm trong ví dụ |
| Phạm vi địa lý | Nơi quyền lợi có thể được xét | Một lựa chọn đã chốt riêng; không suy từ hạng |

Từ các quy tắc trên, các cấu hình mở trong chương trình ABC có thể là:

| Mã cấu hình | Thành phần | Hạng | Kết quả kiểm tra |
|---|---|---|---|
| `ABC-CORE-C1` | CORE | C1 | Hợp lệ nếu người đủ điều kiện C1 |
| `ABC-CORE-OUT-C1` | CORE + OUT | C1 | Hợp lệ nếu người đủ điều kiện C1 |
| `ABC-CORE-C2` | CORE | C2 | Hợp lệ nếu người đủ điều kiện C2 |
| `ABC-CORE-OUT-C2` | CORE + OUT | C2 | Hợp lệ nếu người đủ điều kiện C2 |
| `ABC-OUT-C1` | OUT đơn lẻ | C1 | Không hợp lệ: thiếu CORE bắt buộc |
| `ABC-CORE-DENT-C2` | CORE + DENT | C2 | Không hợp lệ trong chương trình này: DENT chưa mở |
| `ABC-CORE-C1-OUT-C2` | Hai hạng khác nhau | C1/C2 | Không hợp lệ theo giả định đồng hạng của chương trình |

Đây không phải quy tắc chung của bảo hiểm sức khỏe. Nó là một hợp đồng hành vi của danh mục giả định. Trong thực tế, từng mô-đun có thể cho phép hạng khác nhau; phải đọc đúng bảng quyền lợi và quy tắc kết hợp của sản phẩm.

Một ví dụ có thể quan sát từ nguồn chính thức: bảng quyền lợi Care for Vietnam của Allianz Care công bố các mức bảo vệ cùng các mô-đun Core, Out-patient và Dental, có điều kiện kết hợp giữa chúng. Ví dụ này minh họa rằng khả năng chọn thành phần là một quy tắc cần đọc, không phải phép tích mọi ô trong bảng. Không chuyển quy tắc của tài liệu đó sang `SK-27`. [Nguồn: Table of Benefits — Care for Vietnam](https://health.allianzcare-publications.com/story/vietnam-care/page/1).

### 2.2. Quyền lợi tùy chọn chưa mua không phải quyền lợi bị từ chối

Ba trạng thái sau cần được phân biệt:

1. **Không có trong danh mục hoặc chương trình:** chưa có cơ sở chào cấu hình đó trong phạm vi đang xét.
2. **Có thể chọn nhưng chưa tham gia:** hợp đồng hoặc thành viên chưa được chấp thuận quyền lợi đó.
3. **Đã tham gia nhưng hồ sơ cụ thể cần xét điều kiện:** tiếp tục kiểm tra sự kiện, hiệu lực, bằng chứng, loại trừ, cách tính và hạn mức.

Ví dụ, với người chỉ tham gia CORE, một yêu cầu ngoại trú cần được đối chiếu đúng định nghĩa quyền lợi và cấu hình. Không tự dùng khoản hạn mức CORE còn dư để trả ngoại trú nếu bộ điều khoản không cho phép. Cũng không xóa yêu cầu khỏi lịch sử chỉ vì thấy tên gói không phù hợp; phải lưu kết quả và căn cứ xử lý theo quy trình.

### 2.3. Thay đổi một gói có thể ảnh hưởng nhiều nơi

Một chỉnh sửa danh mục cần được đánh giá ít nhất trên:

- Báo giá và kiểm tra tổ hợp được phép.
- Thẩm định, phát hành và xác nhận tham gia của thành viên.
- Bảng quyền lợi, phụ lục và các tài liệu gửi khách hàng.
- Tính phí theo dữ kiện và quy tắc đã chốt.
- Chọn quy tắc cho sự kiện cũ và sự kiện mới.
- Khóa hạn mức, sử dụng tích lũy, giữ chỗ và điều chỉnh.
- Tái tục, ngừng bán và tra cứu hợp đồng đang tồn tại.

Ngừng bán một cấu hình không tự làm mất trách nhiệm đối với những hợp đồng còn hiệu lực đã phát hành theo cấu hình đó. Phải đặc tả trạng thái “được chào mới” tách khỏi trạng thái “đang phục vụ hợp đồng cũ”.

## 3. Phân hạng bảo vệ phải được so sánh bằng nhiều chiều

### 3.1. Một con số hạn mức không đại diện toàn bộ hạng

Hai hạng có thể khác nhau về:

| Chiều so sánh | Câu hỏi phải chốt | Dữ liệu không đủ để kết luận |
|---|---|---|
| Quyền lợi có hoặc không | Hạng nào có quyền lợi nào, theo điều kiện nào? | Tên “toàn diện” |
| Giới hạn tổng | Theo người, hợp đồng, gia đình, năm hay sự kiện? | Một số tiền không có đơn vị |
| Giới hạn thành phần | Một ngày, một lần, một quyền lợi bị chặn ở mức nào? | Chỉ biết hạn mức tổng |
| Khấu trừ hoặc phần người tham gia chịu | Tính trước hay sau trần nào; áp dụng theo đơn vị gì? | Một tỷ lệ hoặc số tiền không có thứ tự tính |
| Phạm vi địa lý, cơ sở cung cấp | Có giới hạn địa điểm hoặc mạng lưới nào không? | Nhãn cao cấp |
| Điều kiện và loại trừ | Có yêu cầu về thời gian, bằng chứng hoặc nhánh ngoại lệ không? | Bảng quyền lợi tóm tắt |
| Quan hệ hạn mức | Các quyền lợi chia sẻ hay dùng tài khoản riêng? | Mỗi dòng đều hiển thị một trần |
| Phí và thời điểm áp dụng | Mức phí thuộc phiên bản và kỳ nào, đã được chấp thuận chưa? | Một con số minh họa tư vấn |

HealthCare.gov giải thích rằng các nhóm kim loại của Marketplace Hoa Kỳ phản ánh cách chia sẻ chi phí, không phải chất lượng chăm sóc. Đây là ví dụ cho việc cần xác định ý nghĩa của “hạng”, không phải căn cứ gán cùng ý nghĩa cho C1/C2 hoặc cho sản phẩm tại Việt Nam. [Nguồn: Health plan categories](https://www.healthcare.gov/choose-a-plan/plans-categories/).

### 3.2. Không tự giả định thứ tự tốt hơn tuyệt đối

Nếu C2 có trần tổng cao hơn C1 nhưng khác vùng bảo vệ, khấu trừ hoặc thành phần đã chọn, không được chỉ dựa vào số thứ tự để nói C2 bao phủ mọi tình huống của C1. Muốn định nghĩa “nâng hạng” theo nghiệp vụ, cần chốt:

- Những quyền lợi nào giữ nguyên, thêm, bỏ hoặc đổi tham số?
- Việc thay đổi có cần đề nghị, thẩm định hay xác nhận riêng không?
- Ngày nào bắt đầu áp dụng cho người hoặc quyền lợi nào?
- Những dữ kiện lịch sử nào được giữ nguyên?
- Phần phí và việc duy trì hiệu lực được xử lý thế nào?
- Sổ hạn mức có chuyển tiếp không, theo quy tắc nào?

Khi thiếu câu trả lời, đầu ra phân tích là một vấn đề cần xác nhận, không phải câu lệnh mặc định “thay mọi C1 thành C2”.

### 3.3. Khóa các ô còn mơ hồ trước khi cấu hình

Bảng so sánh “C1: 100; C2: 150” chưa thể đưa thẳng vào hệ thống. Một dòng quy tắc tối thiểu cần thêm:

```text
Quyền lợi/nhóm: CORE
Giới hạn: 100 triệu ở C1, 150 triệu ở C2
Đơn vị: mỗi người được bảo hiểm, mỗi năm bảo hiểm
Phạm vi dùng chung: nội trú và phẫu thuật thuộc CORE
Giới hạn sự kiện: 30 ở C1, 50 ở C2
Khấu trừ: 1 ở C1, 0,5 ở C2, một lần cho cùng sự kiện
Thứ tự tính: chi phí hợp lệ -> khấu trừ -> trần sự kiện -> hạn mức năm
Cách chọn phiên bản: theo cấu hình đã chấp thuận tại ngày sự kiện
Cách chuyển tiếp hạng: không reset sử dụng năm; xử lý theo quy tắc đã chốt
Nguồn: mã tài liệu, điều/mục và phiên bản của sản phẩm giả định
```

Các con số ở khối trên chỉ thuộc ví dụ của bài. Đặc biệt, thứ tự tính và đơn vị khấu trừ không phải quy tắc dùng chung cho các doanh nghiệp bảo hiểm.

## 4. Lựa chọn có hiệu lực phải gắn với đúng người và đúng thời gian

### 4.1. Ba chủ thể không được gộp vào “khách hàng”

Trong một chương trình bảo hiểm nhóm có thể có:

- **Bên mua bảo hiểm:** tổ chức giao kết, thực hiện các nghĩa vụ theo thỏa thuận và gửi những yêu cầu thuộc thẩm quyền của mình.
- **Người được bảo hiểm:** người có rủi ro hoặc quyền lợi được bảo vệ theo cấu hình đã chấp thuận.
- **Người thụ hưởng:** người được chỉ định hoặc xác định theo căn cứ phù hợp đối với một quyền lợi, không mặc nhiên là người nhận mọi khoản tiền của hợp đồng.

Người nộp hồ sơ, người đóng một phần phí và tài khoản nhận tiền là các vai trò cần xác minh riêng. Trong ví dụ, công ty ABC là bên mua, Minh là người được bảo hiểm; người được chỉ định cho quyền lợi tử vong không tự trở thành người nhận khoản hoàn trả chi phí điều trị của Minh.

Một bảng theo dõi lựa chọn có thể gồm:

| Thành viên | Cấu hình đã chấp thuận | Từ ngày | Đến trước ngày | Căn cứ |
|---|---|---|---|---|
| Minh | CORE-OUT/C1 | 01/01/2027 | 01/07/2027 | Xác nhận tham gia ban đầu |
| Minh | CORE-OUT/C2 | 01/07/2027 | 01/01/2028 | Xác nhận thay đổi có hiệu lực tương lai |
| Lan | CORE/C1 | 01/01/2027 | 01/01/2028 | Xác nhận tham gia riêng của Lan |

Các khoảng trong ví dụ là nửa kín: có ngày bắt đầu, không bao gồm ngày ở cột “đến trước ngày”. Cần thể hiện chính xác quy ước này khi thiết kế; không dùng hai dòng cùng bao gồm ngày 01/07 rồi để người xử lý tự chọn.

### 4.2. Bản đang bán và bản phải dùng để xét hồ sơ có thể khác nhau

Cần tách ít nhất bốn nhóm mốc:

1. Ngày công bố danh mục hoặc bảng quyền lợi mới.
2. Ngày doanh nghiệp chấp thuận cấu hình của hợp đồng/thành viên.
3. Ngày cấu hình hoặc thay đổi bắt đầu có hiệu lực.
4. Ngày sự kiện, tiếp nhận và bổ sung hồ sơ.

Một yêu cầu đến tháng 8 cho sự kiện tháng 6 vẫn phải tra cấu hình áp dụng cho sự kiện tháng 6. Ngày nộp bổ sung không tự mở lại quyền chọn gói hoặc hạng mới cho sự kiện đó. Nếu quyền lợi định nghĩa sự kiện hoặc điều kiện thời gian theo cách đặc biệt, phải đọc điều khoản tương ứng, không chỉ so một trường ngày.

Allianz Care hướng dẫn người tham gia đối chiếu giấy chứng nhận, bảng quyền lợi và hướng dẫn quyền lợi để hiểu phạm vi đã chọn và điều kiện. Nguồn này minh họa lý do không dùng một ô danh mục riêng lẻ thay toàn bộ hồ sơ áp dụng. [Nguồn: Insurance Cover Queries](https://www.allianzcare.com/en/support/member-resources/frequently-asked-questions/topics/cover-queries.html).

### 4.3. Bảo toàn lịch sử thay vì ghi đè tên hạng

Một kết quả quyết định cần tra lại được:

```text
Hợp đồng và thành viên
Phiên bản chương trình
Gói/thành phần thực sự tham gia
Hạng có hiệu lực tại ngày sự kiện
Quyền lợi đang xét và phiên bản quy tắc
Sự kiện và chứng từ đã sử dụng
Khóa hạn mức cùng lịch sử chi/giữ chỗ
Căn cứ xác minh người nhận
Quyết định, khoản đã trả và khoản còn phải trả
```

Không bắt buộc mọi hệ thống phải có đúng các bảng hoặc tên trường trên. Đây là danh sách bằng chứng nghiệp vụ cần truy được, dù cách lưu có thể khác. Sao chép tên hạng hiện tại vào một hồ sơ cũ mà không giữ nguồn cấu hình sẽ làm mất khả năng giải thích quyết định sau này.

```mermaid
flowchart TD
    A["Danh mục sản phẩm và phiên bản"] --> B["Chương trình mở các cấu hình được phép"]
    B --> C["Kiểm tra gói, hạng và quan hệ phụ thuộc"]
    C --> D["Đề nghị tham gia hoặc thay đổi"]
    D --> E["Chấp thuận và ghi nhận khoảng hiệu lực"]
    E --> F["Tiếp nhận sự kiện và yêu cầu quyền lợi"]
    F --> G["Tra đúng người và cấu hình tại ngày sự kiện"]
    G --> H["Xác minh phạm vi, chứng từ và người nhận"]
    H --> I["Tính đúng quyền lợi và hạn mức dùng chung"]
    I --> J["Phê duyệt, thanh toán và lưu lịch sử"]
```

## 5. Ví dụ hoàn chỉnh: nâng hạng không viết lại sự kiện cũ

### 5.1. Bộ quy tắc giả định đã được chốt

Tất cả số tiền dưới đây là **triệu đồng**. Các dữ kiện là độc lập với tài liệu tham khảo; không gán chúng cho một doanh nghiệp có thật.

Chương trình `ABC-2027` sử dụng sản phẩm `SK-27`, năm bảo hiểm từ 01/01 đến hết 31/12/2027. CORE bao gồm hai quyền lợi nội trú và phẫu thuật cùng dùng một hạn mức năm theo từng người. OUT là quyền lợi ngoại trú có tài khoản riêng; không được dùng số dư CORE để bù OUT hoặc ngược lại.

| Tham số | CORE/C1 | CORE/C2 | OUT/C1 | OUT/C2 |
|---|---:|---:|---:|---:|
| Hạn mức năm theo người | 100 | 150 | 8 | 12 |
| Trần theo sự kiện | 30 | 50 | Không dùng trong ca này | Không dùng trong ca này |
| Khấu trừ theo sự kiện | 1 | 0,5 | Quy tắc riêng, không xét trong ca này | Quy tắc riêng, không xét trong ca này |
| Dùng chung giữa nội trú và phẫu thuật | Có | Có | Không tham gia quỹ CORE | Không tham gia quỹ CORE |

Bộ giả định bổ sung:

- Công ty ABC là bên mua; Minh là người được bảo hiểm; nhóm quyền lợi đang xét hoàn trả cho Minh sau xác minh người nhận. Anh của Minh chỉ được chỉ định cho một quyền lợi tử vong riêng, không phải khoản điều trị này.
- Minh tham gia CORE-OUT/C1 từ 01/01. Hồ sơ xác nhận Minh chuyển sang nhóm N2 đủ điều kiện chọn C2 từ 01/07. Xác nhận chuyển lên CORE-OUT/C2 đã được chấp thuận, có hiệu lực từ 01/07 và **không hồi tố** cho sự kiện trước ngày đó.
- Thay hạng trong năm không tạo tài khoản hạn mức mới và không xóa lịch sử sử dụng. Khi xét sự kiện cũ, dùng trần của hạng tại ngày sự kiện cùng dữ liệu sử dụng chung của năm.
- Cùng một sự kiện được cộng chi phí hợp lệ, trừ khấu trừ một lần rồi áp trần sự kiện. Chứng từ bổ sung liên quan được tính lại trên sự kiện gốc, không phát sinh khấu trừ mới.
- Sử dụng năm và khoản giữ chỗ được kiểm tra theo khóa `hợp đồng + Minh + CORE + năm 2027`. Chuyển từ giữ chỗ sang đã chi không cộng trùng hai trạng thái.
- Các khoản còn chờ do cạnh tranh hạn mức phải theo trạng thái và thứ tự phân bổ được chương trình chốt. Bài không đặt ra một thứ tự ưu tiên phổ quát.

### 5.2. Dữ kiện hồ sơ A

- Sự kiện `EV-A` xảy ra ngày **15/06/2027**; hồ sơ A được nhận ngày **02/08/2027**.
- Nội trú và phẫu thuật cho cùng sự kiện có tổng chi phí ban đầu đã xác minh thuộc phạm vi là **20**; chứng từ không bị trùng.
- Trước khi quyết định A, các sự kiện khác của Minh trong cùng tài khoản CORE đã chi **70**; không có giữ chỗ khác.
- Các điều kiện hiệu lực, phạm vi và người nhận đã được xác minh đầy đủ theo giả định.
- Ngày 20/08 có chứng từ hợp lệ mới cho cùng EV-A, làm tổng chi phí hợp lệ tăng thêm **10**.

Giao diện hiện tại của Minh đã hiển thị C2. Tuy nhiên, sự kiện 15/06 thuộc khoảng hiệu lực C1. Không dùng ngày nhận 02/08 hoặc ngày bổ sung 20/08 để áp khấu trừ C2 hay trần 150. Đơn vị giải quyết cần giữ đường dẫn từ EV-A đến xác nhận C1 đã có hiệu lực, đồng thời ghi đã xem xét thay đổi C2 nhưng không áp dụng hồi tố.

### 5.3. Quyết định lần đầu

```text
Chi phí hợp lệ ban đầu = 20
Sau khấu trừ C1 một lần = max(20 - 1, 0) = 19
Trần sự kiện C1 = 30
Hạn mức CORE còn tại thời điểm xét = 100 - 70 = 30
Quyền lợi A lần đầu = min(19, 30, 30) = 19
```

Giả sử 19 được duyệt và thanh toán thành công cho Minh. Tổng sử dụng CORE là **70 + 19 = 89**, còn **11** chưa sử dụng. Hạn mức OUT riêng không thay đổi. Không trả cho công ty ABC chỉ vì đó là bên mua, cũng không trả cho người được chỉ định ở quyền lợi tử vong.

Một bảng quyết định đủ căn cứ nên thể hiện:

| Thành phần | Kết quả và bằng chứng cần lưu |
|---|---|
| Cấu hình nguồn | CORE-OUT/C1 của Minh tại 15/06; mã xác nhận và khoảng hiệu lực |
| Quyền lợi | Nội trú/phẫu thuật thuộc CORE; không dùng OUT để bù |
| Phương pháp | Chi phí hợp lệ, khấu trừ một lần, trần sự kiện rồi trần năm |
| Sổ hạn mức | 70 từ các sự kiện khác, 19 cho A, tổng 89 |
| Chủ thể nhận | Minh theo quyền lợi và hồ sơ đã xác minh |
| Quyết định và thanh toán | 19 được duyệt, 19 đã trả, số còn phải trả của quyết định này là 0 |

### 5.4. Bổ sung trên cùng sự kiện, không tạo gói hoặc hạn mức mới

Trong **nhánh chính**, không có thay đổi sử dụng hoặc giữ chỗ nào khác giữa hai lần xét:

```text
Tổng chi phí hợp lệ EV-A = 20 + 10 = 30
Sau khấu trừ C1 một lần = max(30 - 1, 0) = 29
Trần sự kiện C1 = 30
Phần trần năm dành được cho toàn bộ A = 100 - 70 = 30
Tổng quyền lợi A sau bổ sung = min(29, 30, 30) = 29
Đã chi cho chính A = 19
Khoản chi thêm = max(29 - 19, 0) = 10
```

Sau khi chi thêm 10, tổng sử dụng CORE là **70 + 19 + 10 = 99**, còn **1**. Không lấy 11 còn lại sau lần đầu làm trần tổng của A rồi trừ tiếp 19; cách đó đã trừ khoản chi của A hai lần. Không lấy riêng chứng từ 10 trừ khấu trừ 1 nữa; vẫn là một EV-A theo giả định.

### 5.5. Nhánh độc lập: có hồ sơ B cạnh tranh hạn mức

Nhánh này quay về thời điểm **sau lần chi đầu A**, khi tổng sử dụng là 89 và còn 11. Không cộng nhánh này vào kết quả cuối nhánh chính.

Một hồ sơ B khác của Minh thuộc cùng tài khoản CORE, đã đủ điều kiện nhận 6 trước khi xét hạn mức chung. B không phải bản sao A và không phải chứng từ của EV-A. Giả sử thứ tự phân bổ đã được chốt trong nhánh này cho phép B được giữ chỗ 6 trước khoản bổ sung A:

```text
Đã chi các sự kiện khác và lần đầu A = 70 + 19 = 89
Giữ chỗ B = 6
Khả dụng còn cho quyết định mới = 100 - 89 - 6 = 5
Khoản bổ sung A đủ điều kiện trước trần chung = 29 - 19 = 10
Khoản bổ sung A được phân bổ lúc này = min(10, 5) = 5
Tổng đã chi/được phân bổ = 70 + 19 + 6 + 5 = 100
```

Phần A còn chưa được phân bổ là 5; cần ghi đúng trạng thái theo quy tắc của chương trình và giải thích căn cứ, không gọi ngay là chứng từ trùng hoặc không thuộc phạm vi. Nếu B sau đó bị hủy hoặc điều chỉnh, việc giải phóng hạn mức và xét lại phải theo luồng có dấu vết. Không tự chạy lại phép chi 10 mà bỏ qua khoản 5 đã được cấp cho A.

Hai nhân viên cùng đọc số dư 11 không được cấp 10 cho A và 6 cho B một cách độc lập. Khóa dùng chung phải bảo đảm kiểm tra và ghi nhận nhất quán. Đây là yêu cầu bảo toàn tổng quyền lợi, không phải một lựa chọn giao diện.

### 5.6. Nhánh biên: gửi lại, đổi người và thay tên gói

- **Gửi lại chứng từ đã tính:** không tăng chi phí hợp lệ hoặc phát khoản chi mới. Cần kiểm tra nội dung chứng từ, người, hợp đồng, sự kiện và lịch sử đã sử dụng; một ảnh mới có thể vẫn là cùng hóa đơn.
- **Gửi lại lệnh thanh toán:** không phải một quyết định quyền lợi mới. Đối chiếu mã quyết định và kết quả thực hiện trước khi thử lại; thành công một lần phải chỉ ghi tiền một lần.
- **Yêu cầu của Lan:** không trừ vào tài khoản của Minh chỉ vì cùng công ty ABC, trừ khi hợp đồng thực sự quy định quỹ chung khác; ví dụ này dùng quỹ theo từng người.
- **Đổi tên thương mại C1:** không tự thay mã hoặc tham số đã phát hành. Tên trình bày có thể đổi nhưng quyết định cũ vẫn cần tái hiện đúng căn cứ.
- **Chưa tìm được xác nhận C2:** không tự kết luận đã nâng hoặc chưa nâng; xác minh trước khi chọn cấu hình. Sự tồn tại của C2 trong danh mục không thay thế chấp thuận hợp đồng.

### 5.7. Những điểm phân tích rút ra

1. Gói xác định tổ hợp quyền lợi, hạng xác định một tập tham số; cả hai phải được gắn vào lựa chọn có hiệu lực của người cụ thể.
2. Ngày sự kiện nối đến phiên bản dùng để xét trách nhiệm; ngày tiếp nhận chỉ nói khi nào vận hành nhận yêu cầu trong ca này.
3. Nâng hạng không mặc nhiên tạo năm bảo hiểm mới, nạp lại quỹ hoặc xóa lịch sử.
4. Bổ sung, yêu cầu trùng và hồ sơ khác tranh hạn mức là ba nhánh khác nhau, không được xử lý bằng một nhãn “trùng”.
5. Số dư đúng cần cả cấu hình hợp đồng và sổ sử dụng nhất quán. Một bảng danh mục đúng không thể bù cho việc cấp cùng số dư hai lần.

### 5.8. Sản phẩm bàn giao: bộ tiêu chí nghiệm thu cấu hình và hồ sơ

Bộ tiêu chí dưới đây là đầu ra đặc tả cho chương trình giả định ABC-2027, không phải các quy tắc mới áp cho nguồn tham khảo. Mỗi ca bắt đầu từ bộ dữ kiện ghi ở cột **Cho trước**; ca cạnh tranh hạn mức độc lập với kết quả cuối nhánh chính. Đơn vị tiền là triệu đồng. Các điều kiện phạm vi và người nhận được coi là đã xác minh chỉ trong những ca có nêu giả định đó.

| Mã | Cho trước (Given) | Khi (When) | Kết quả và bằng chứng đạt (Then) |
|---|---|---|---|
| AC-01 | Chương trình bắt buộc CORE, OUT phụ thuộc CORE, DENT chưa mở; nhóm N1 chỉ được chọn C1 | Kiểm tra đề nghị N1 chọn CORE-OUT/C1, rồi kiểm tra độc lập N1 chọn CORE/C2 hoặc OUT/C1 đơn lẻ | Đề nghị đầu đáp ứng quy tắc tổ hợp; đề nghị C2 bị chặn bởi phạm vi nhóm, OUT đơn lẻ bị chặn bởi phụ thuộc. Lưu đúng mã lý do, không tự sửa nhóm hay tự thêm CORE; tổ hợp hợp lệ vẫn cần các bước chấp thuận tiếp theo. |
| AC-02 | Minh có C1 đến trước 01/07, C2 từ 01/07 không hồi tố; EV-A là 15/06 và hồ sơ nhận 02/08 | Chọn tham số xét EV-A | Dùng CORE/C1 với trần năm 100, trần sự kiện 30, khấu trừ 1; lưu xác nhận tham gia, khoảng hiệu lực và ngày sự kiện. Không đọc đè C2 từ giao diện hiện tại. |
| AC-03 | A có chi phí hợp lệ 20, các sự kiện khác đã chi 70, không giữ chỗ; các điều kiện và người nhận Minh đã xác minh | Duyệt và thanh toán lần đầu thành công | Duyệt 19 và trả 19 cho Minh, sử dụng CORE thành 89, còn 11; quyết định liên kết được phép tính, cấu hình C1 và kết quả thanh toán. Không ghi tiền cho ABC hoặc người được chỉ định ở quyền lợi tử vong. |
| AC-04 | Nhánh chính: đã trả A 19; chi phí EV-A được bổ sung hợp lệ thêm 10; các sự kiện khác vẫn đã chi 70, không có giữ chỗ mới | Tính lại và thanh toán phần bổ sung | Tổng quyền lợi A là 29, khoản trả thêm là 10, sử dụng CORE thành 99, còn 1. Khấu trừ chỉ một lần; khoản 19 của A không bị trừ hai lần khi chọn trần năm. |
| AC-05 | Nhánh cạnh tranh độc lập: sau lần đầu A, sử dụng là 89; B được giữ chỗ 6 trước khi cấp phần bổ sung A theo thứ tự đã chốt | Phân bổ phần A đủ điều kiện thêm 10 | Cấp thêm A 5, ghi còn chờ phân bổ 5; tổng đã chi và giữ chỗ là 100, không cấp A 10 đồng thời vẫn giữ B 6. Lưu khóa chung, thứ tự và dấu vết thay đổi; không gọi phần đang chờ là chứng từ trùng. |
| AC-06 | Một bộ chứng từ hoặc yêu cầu đã được ghi nhận cho A được gửi lại qua kênh khác | Kiểm chứng và liên kết yêu cầu lặp | Không cộng lại chi phí, không tạo thêm khấu trừ hay hạn mức; lưu đối chiếu người, hợp đồng, sự kiện, nội dung chứng từ và lần sử dụng trước. Chỉ thông tin thực sự mới đã xác minh mới đi theo nhánh bổ sung. |
| AC-07 | Trong từng nhánh, khoản CORE của Minh đã được phê duyệt theo giả định; OUT là tài khoản riêng và Lan có tài khoản theo người riêng | Ghi nhận sử dụng, thực hiện chi hoặc thử lại một lệnh đã thành công | Chỉ cập nhật đúng tài khoản CORE của Minh; không bù bằng OUT hoặc trừ sang Lan. Lệnh đã thành công không tạo khoản chi thứ hai; khi giữ chỗ chuyển thành đã chi, tổng sử dụng không tăng thêm một lần nữa. |
| AC-08 | Có xác nhận C2 từ 01/07 nhưng chưa hoàn tất căn cứ đối chiếu cấu hình; hoặc chỉ có tên thương mại mới của C1 | Tái hiện một quyết định cũ hoặc xử lý thiếu bằng chứng | Tên mới không thay mã/tham số lịch sử. Nếu thiếu căn cứ để xác định khoảng hiệu lực thì ghi rõ vấn đề và xác minh trước khi tự động chọn cấu hình; không biến thiếu chứng cứ thành kết luận đã nâng hạng hoặc tự đặt lại sử dụng năm về 0. |

Để nghiệm thu được, không chỉ so số tiền trên màn hình. Người kiểm tra phải dựng lại được chuỗi **lựa chọn được phép → chấp thuận và hiệu lực → quyền lợi của sự kiện → phép tính → phân bổ hạn mức → người nhận và thanh toán**. Nhờ vậy, cùng một kết quả số học nhưng dùng nhầm gói, nhầm người hoặc mất lịch sử vẫn bị phát hiện.

## 6. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Gộp sản phẩm, chương trình, gói và hạng vào một tên | Không biết thay đổi tác động danh mục hay hợp đồng đã phát hành | Lập thuật ngữ theo từng câu hỏi và xác nhận quan hệ thực tế |
| Xem mọi ô trên bảng quyền lợi là đã mua | Xét quyền lợi tùy chọn chưa tham gia | Đối chiếu lựa chọn đã chấp thuận theo từng người và khoảng hiệu lực |
| Coi hạng cao hơn luôn bao phủ mọi tình huống | Bỏ sót phạm vi, khấu trừ hoặc thành phần khác nhau | So sánh theo nhiều chiều và định nghĩa rõ thế nào là nâng hạng |
| Cho chọn thành phần bổ sung độc lập | Tạo cấu hình không được phép chấp thuận | Kiểm tra thành phần bắt buộc, phụ thuộc, loại trừ và cùng hạng nếu có |
| Dùng cấu hình hiện tại cho sự kiện cũ | Chi theo tham số mới không áp dụng | Tra phiên bản tại ngày sự kiện, kiểm tra hiệu lực và điều kiện chuyển tiếp |
| Nâng hạng rồi đặt sử dụng hạn mức về 0 | Cấp thêm quyền lợi không có căn cứ | Đặc tả chuyển tiếp và khóa sổ dùng chung, bảo toàn lịch sử |
| Mỗi gói hoặc mỗi hồ sơ có một hạn mức riêng | Tổng chi vượt giới hạn của một người | Gắn quyền lợi vào đúng nhóm giới hạn và đúng đơn vị tính |
| Bổ sung bị trừ khấu trừ lần nữa | Tính thấp quyền lợi cùng sự kiện | Tính lại tổng, trừ phần đã chi, giữ số sự kiện theo chứng cứ |
| Bên mua hoặc người nộp được mặc định là người nhận | Chuyển tiền sai tư cách | Xác minh người nhận của quyền lợi, chỉ định hoặc đại diện phù hợp |
| Gộp chứng từ trùng với hồ sơ độc lập | Bỏ sai chi phí mới hoặc trả lặp | Kiểm chứng quan hệ theo sự kiện, chứng từ và lịch sử sử dụng |
| Ngừng bán cấu hình đồng nghĩa xóa lịch sử | Không giải thích được hồ sơ cũ | Tách trạng thái chào mới khỏi phục vụ hợp đồng tồn tại |

## 7. Bài thực hành

Mỗi bài là một ca độc lập. Các bộ tham số dưới đây chỉ là giả định, không dùng chúng để báo giá hay giải quyết hợp đồng thật.

### Bài 1: Kiểm tra tổ hợp được phép

Chương trình X bắt buộc CORE. OUT tùy chọn nhưng phải đi cùng CORE. DENT không mở trong X. Mỗi người chỉ có một hạng, C1 hoặc C2, cho toàn bộ cấu hình. Nhóm N1 chỉ được chọn C1, nhóm N2 được chọn C1 hoặc C2.

Hãy phân loại năm đề nghị và nêu căn cứ:

1. Người N1 chọn CORE-OUT/C1.
2. Người N1 chọn CORE/C2.
3. Người N2 chọn OUT/C2 không có CORE.
4. Người N2 chọn CORE/C1 và OUT/C2.
5. Người N2 chọn CORE-DENT/C2.

Không chỉ ghi đúng/sai; chỉ ra lớp quy tắc nào đang chặn và việc nào cần xác nhận nếu đề nghị không đáp ứng.

### Bài 2: Chọn đúng hạng theo sự kiện

Một người tham gia C1 từ 01/01 đến trước 01/07/2027, chuyển C2 từ 01/07. Xác nhận nêu rõ không hồi tố. Một sự kiện xảy ra 30/06, nhận hồ sơ 05/07; sự kiện khác xảy ra 02/07, nhận hồ sơ 03/07. Người xử lý đề nghị dùng C2 cho cả hai vì màn hình hiện tại hiển thị C2.

Xác định hạng cần tra cho từng sự kiện. Nêu các bằng chứng cần lưu và cách xử lý khi phần hồ sơ thiếu trang ghi ngày hiệu lực thay đổi. Không tự suy ngày từ tên tập tin.

### Bài 3: Bổ sung không tạo hạn mức mới

Một ca độc lập thuộc CORE/C1. Hạn mức năm theo người là 80, trần sự kiện 25, khấu trừ 1 cho cùng sự kiện. Các hồ sơ khác đã chi 50, không có giữ chỗ. Chi phí ban đầu hợp lệ của A là 18; khoản tính đúng lần đầu đã thanh toán. Sau đó có chứng từ mới hợp lệ thêm 9 cùng sự kiện, không có hồ sơ khác dùng hạn mức giữa hai lần.

Tính lần đầu, tổng quyền lợi A, khoản thêm và tổng sử dụng năm. Giải thích tại sao không trừ khấu trừ cho riêng 9 và không lấy số dư sau lần đầu làm trần tổng A rồi trừ tiếp tiền A đã nhận.

### Bài 4: Đặc tả thay đổi gói có hồ sơ đang mở

Danh mục có gói CORE và CORE-OUT. Lan đã tham gia CORE/C1. Ngày 10/08 Lan đề nghị thêm OUT, được chấp thuận có hiệu lực từ 01/09 và không hồi tố. Một yêu cầu ngoại trú của sự kiện 20/08 được nộp ngày 15/09. Trong lúc đó có một hồ sơ CORE tháng 7 đang chờ bổ sung, dùng tài khoản năm đã có lịch sử sử dụng. Quy tắc giả định nêu rõ thêm OUT không reset CORE và OUT có tài khoản riêng.

Lập bảng ít nhất bốn quy tắc hoặc tiêu chí nghiệm thu: chọn quyền lợi, chọn phiên bản, xử lý hồ sơ CORE cũ, bảo toàn hạn mức và người nhận. Phân biệt điều gì đã kết luận được từ đề với điều gì vẫn cần xác minh trong hồ sơ thật.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Đề nghị | Kết quả theo giả định | Căn cứ |
|---|---|---|
| N1 CORE-OUT/C1 | Tổ hợp được phép nếu các điều kiện tham gia khác đạt | Có CORE, OUT đi kèm, một hạng C1 được N1 chọn |
| N1 CORE/C2 | Không đáp ứng phạm vi lựa chọn nhóm | N1 không được chọn C2; không phải lỗi thiếu quyền lợi nền |
| N2 OUT/C2 | Không đáp ứng phụ thuộc | Thiếu CORE bắt buộc |
| N2 CORE/C1 và OUT/C2 | Không đáp ứng đồng hạng | Mỗi người chỉ một hạng trong ca này |
| N2 CORE-DENT/C2 | Không mở trong chương trình | DENT chưa được cung cấp trong X dù N2 được chọn C2 |

Đề nghị cần được điều chỉnh hoặc chuyển người có thẩm quyền xem xét theo quy trình, không tự thêm quyền lợi/hạng hoặc sửa nhóm của người để vượt kiểm tra. “Tổ hợp được phép” vẫn chưa chứng minh đã phát hành, có hiệu lực hoặc đủ điều kiện chi trả cho một sự kiện.

**Bài 2**

Sự kiện 30/06 tra C1; sự kiện 02/07 tra C2. Thứ tự nộp hồ sơ không đổi khoảng hiệu lực. Lưu mã thành viên, xác nhận ban đầu và thay đổi, khoảng hiệu lực, ngày sự kiện, quyền lợi, quy tắc liên quan và lý do chọn hạng. Khi thiếu trang hiệu lực, xác minh bản xác nhận đầy đủ trước khi tự động chọn tham số; không coi màn hình hiện tại hoặc ngày nộp là bằng chứng thay thế.

**Bài 3**

```text
Hạn mức cho toàn bộ A trước khi xét A = 80 - 50 = 30
Lần đầu = min(max(18 - 1, 0), 25, 30) = 17
Chi phí sự kiện sau bổ sung = 18 + 9 = 27
Tổng quyền lợi A = min(max(27 - 1, 0), 25, 30) = 25
Khoản thêm = 25 - 17 = 8
Tổng sử dụng năm = 50 + 17 + 8 = 75
Còn lại = 80 - 75 = 5
```

Khấu trừ chỉ một lần cho sự kiện. Khoản 9 không phải sự kiện mới. Trần tổng A vẫn dựa trên 30 dành được sau các hồ sơ khác; nếu sử dụng số dư 13 sau lần đầu rồi trừ tiếp 17 thì đã trừ tiền A hai lần. Khoản bổ sung thêm 8 bị giới hạn bởi trần sự kiện 25, không phải vì 1 triệu chứng từ mới bị loại trừ riêng.

**Bài 4**

| Cho trước | Khi | Kết quả cần kiểm tra |
|---|---|---|
| OUT bắt đầu 01/09, không hồi tố | Xét sự kiện ngoại trú 20/08 | Không dùng OUT mới chỉ vì hồ sơ nhận 15/09; xác minh liệu còn quyền lợi khác áp dụng, không tự chuyển sang CORE |
| CORE tháng 7 đang chờ bổ sung | Nhận chứng từ mới | Tiếp tục chọn cấu hình và sự kiện gốc; không tạo hồ sơ hưởng hạn mức mới |
| CORE đã có sử dụng năm | Thêm OUT | Giữ lịch sử CORE, không đặt về 0; OUT dùng tài khoản riêng theo quy tắc |
| Người nộp có thể khác người được bảo hiểm | Chuẩn bị quyết định và chuyển tiền | Xác minh quyền yêu cầu và người nhận của quyền lợi, không suy từ tên tài khoản |
| Cấu hình được chấp thuận có khoảng hiệu lực rõ | Mở lại quyết định cũ | Tái hiện đúng nguồn và tham số đã áp dụng, không đọc đè từ danh mục hiện hành |

Đề không cung cấp đủ chứng từ để kết luận mọi yêu cầu thực tế thuộc hay không thuộc phạm vi, hoặc chắc chắn được trả bao nhiêu. Cần xác minh định nghĩa sự kiện, các điều kiện, chứng cứ và người nhận. Những điều chưa biết phải được ghi riêng, không bổ sung bằng giả định ngầm.

</details>

## 8. Câu hỏi tự kiểm tra

1. Tại sao một gói/hạng có trong danh mục chưa chứng minh người tham gia được hưởng quyền lợi đó?
2. Những chiều nào phải so sánh trước khi khẳng định hạng cao hơn bao phủ hơn hạng thấp?
3. Phải giữ những gì khi thay đổi gói giữa kỳ để xử lý được một sự kiện cũ nộp hồ sơ muộn?
4. Hồ sơ bổ sung, chứng từ trùng và hồ sơ khác dùng chung hạn mức khác nhau thế nào?
5. Vì sao công ty là bên mua hoặc một người là người thụ hưởng không đủ để kết luận ai nhận khoản hoàn trả chi phí?
6. Một hạn mức năm theo người có tự được nhân lên theo số gói, số quyền lợi hoặc số lần nâng hạng không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Danh mục chỉ mô tả lựa chọn có thể có. Cần kiểm tra chương trình mở lựa chọn đó, người đáp ứng điều kiện, cấu hình đã được chấp thuận, hiệu lực và quyền lợi cụ thể trong hợp đồng. Sau đó vẫn phải xét hồ sơ sự kiện.
2. Thành phần quyền lợi, trần tổng và trần con, đơn vị tính, khấu trừ/phần tự chịu và thứ tự tính, phạm vi địa lý/cơ sở, điều kiện và loại trừ, quan hệ hạn mức cùng lựa chọn thực tế. Tên hạng hoặc phí cao không thay thế các chiều này.
3. Giữ cấu hình cũ và mới, chấp thuận, khoảng hiệu lực, điều kiện chuyển tiếp, định nghĩa ngày sự kiện, lịch sử tham gia, nguồn điều khoản, sổ sử dụng/giữ chỗ, quyết định và thanh toán. Không ghi đè mọi hồ sơ bằng hạng hiện tại.
4. Bổ sung làm rõ hoặc thêm dữ kiện được xác minh cho sự kiện/hồ sơ gốc; chứng từ trùng là khoản đã có hoặc đã sử dụng được gửi lại; hồ sơ khác có sự kiện hoặc căn cứ độc lập nhưng có thể chia sẻ một quỹ. Phải xác minh quan hệ trước khi cộng chi phí, trừ khấu trừ hoặc phân bổ tiền.
5. Các vai trò có căn cứ khác nhau. Bên mua giao kết, người được bảo hiểm là đối tượng được bảo vệ, người thụ hưởng gắn với quyền lợi và chỉ định phù hợp; người nhận khoản đang xét cần được xác minh theo điều khoản và hồ sơ, kể cả đại diện hoặc ủy quyền khi liên quan. Một chỉ định ở quyền lợi khác không tự mở rộng sang khoản này.
6. Không được tự nhân lên. Phải đọc đơn vị và phạm vi dùng chung, khóa tài khoản, quy tắc chuyển tiếp và lịch sử sử dụng. Nếu cấu hình thật có nhiều quỹ riêng hoặc điều chỉnh trần, phải mô tả đúng từng quỹ và điều kiện, không suy từ số dòng trên bảng so sánh.

</details>

## 9. Checklist rà soát cấu trúc chương trình và gói

- [ ] Thuật ngữ chương trình, gói và hạng đã được định nghĩa theo đúng sản phẩm đang làm.
- [ ] Đã tách tổ hợp trong danh mục khỏi lựa chọn được chấp thuận trên hợp đồng.
- [ ] Đã xác định thành phần bắt buộc, tùy chọn, phụ thuộc và không tương thích.
- [ ] Đã chốt điều kiện nhóm/người được chọn từng cấu hình và hạng.
- [ ] Các hạng được so sánh theo phạm vi và tham số, không chỉ tên hoặc phí.
- [ ] Mỗi giới hạn có đơn vị theo người, sự kiện, quyền lợi và kỳ phù hợp.
- [ ] Khấu trừ, trần thành phần và trần tổng có thứ tự tính được xác nhận.
- [ ] Các quyền lợi dùng chung và dùng riêng có khóa hạn mức rõ ràng.
- [ ] Lựa chọn của từng người có khoảng hiệu lực và căn cứ chấp thuận truy được.
- [ ] Đã mô tả chuyển tiếp khi thêm gói, đổi hạng, tái tục hoặc ngừng bán.
- [ ] Hồ sơ cũ truy được phiên bản tại ngày sự kiện thay vì đọc đè cấu hình hiện hành.
- [ ] Bổ sung, trùng, hồ sơ độc lập và lệnh thanh toán thử lại được phân biệt.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng, người nộp và người nhận đã tách đúng.
- [ ] Có thể tái hiện một kết quả từ cấu hình nguồn đến số tiền, sử dụng hạn mức và thanh toán.

## 10. Ghi nhớ

Chương trình xác định bối cảnh triển khai và những lựa chọn được mở theo mô hình đã xác nhận; gói kết hợp quyền lợi; hạng đặt các tham số hoặc phạm vi. Nhưng quyền lợi thực tế luôn cần nối đến cấu hình đã chấp thuận của đúng người và đúng thời điểm.

Bảng so sánh là điểm bắt đầu, không phải bộ máy quyết định đầy đủ. Một đặc tả tốt phải xử lý được tổ hợp không hợp lệ, thay đổi giữa kỳ, sự kiện cũ, chứng từ bổ sung, yêu cầu trùng và quỹ dùng chung mà vẫn giữ được căn cứ của từng kết quả.

## Tài liệu tham khảo

Các nguồn sau đã được mở đối chiếu ngày 17/12/2026. Chúng minh họa những cách thể hiện gói, mô-đun, phân hạng và bộ tài liệu; các dữ kiện `SK-27`/`ABC-2027` là tự đặt, không sao chép quyền lợi từ nguồn.

1. [Allianz Care — Table of Benefits: Care for Vietnam](https://health.allianzcare-publications.com/story/vietnam-care/page/1): ví dụ về mức bảo vệ, các mô-đun và điều kiện kết hợp; cần đọc phiên bản tài liệu phù hợp, không dùng bảng này cho sản phẩm khác.
2. [Allianz Care — Insurance Cover Queries](https://www.allianzcare.com/en/support/member-resources/frequently-asked-questions/topics/cover-queries.html): hướng dẫn đối chiếu giấy chứng nhận, bảng quyền lợi và hướng dẫn quyền lợi để xác định phạm vi đã chọn.
3. [HealthCare.gov — Health plan categories](https://www.healthcare.gov/choose-a-plan/plans-categories/): ví dụ trong Marketplace Hoa Kỳ về ý nghĩa của phân nhóm; không phải quy tắc phân hạng tại Việt Nam hay đánh giá chất lượng mọi sản phẩm.
