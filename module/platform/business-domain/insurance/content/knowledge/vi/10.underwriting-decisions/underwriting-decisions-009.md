# Kiểm soát thay đổi quyết định sau khi đã chuyển phát hành

> Chuyển một quyết định sang phát hành không làm cho mọi thông tin xuất hiện sau đó trở nên vô nghĩa, nhưng cũng không cho phép người xử lý âm thầm thay nội dung đã được chuyển. Muốn thay đổi an toàn, phải xác định đúng phạm vi quyết định, kết quả phát hành thực tế, thẩm quyền và bộ bằng chứng mà mỗi bên đang sử dụng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt đề nghị sửa, quyết định sửa đã duyệt, yêu cầu dừng phát hành, xác nhận dừng và kết quả phát hành cuối cùng.
- Khoanh vùng người, quyền lợi, đối tượng và phiên bản chịu ảnh hưởng của một thay đổi.
- Lập bảng chênh lệch đủ để quyết định cần thẩm định lại, giải thích lại, xác nhận lại hoặc tính lại phí hay không.
- Đặc tả các điểm chặn khi yêu cầu thay đổi và tác vụ phát hành chạy gần nhau.
- Thiết kế bộ bàn giao thay thế có thể truy nguyên, không làm mất bộ bàn giao trước.
- Kiểm chứng hồ sơ bổ sung, thông điệp trùng và phản hồi đến muộn mà không tạo thêm hợp đồng hoặc phân bổ tiền hai lần.
- Nối kết quả kiểm soát thay đổi với phiên bản hợp đồng có hiệu lực tại ngày sự kiện và hạn mức chi trả dùng chung.

## 1. Phạm vi: thay quyết định đang được sử dụng, không sửa một nhãn trạng thái

### 1.1 Bài toán nghiệp vụ

Một hồ sơ đã được thẩm định. Bộ phận phát hành nhận gói hồ sơ và bắt đầu xử lý. Sau đó có thể xuất hiện bản khai bổ sung, yêu cầu điều chỉnh quyền lợi, bằng chứng đính chính hoặc phát hiện rằng kết quả trước sử dụng sai phiên bản.

Câu hỏi không chỉ là “cho sửa hay không”. BA cần làm rõ:

1. Điều gì thay đổi, trên căn cứ nào và do ai đề nghị?
2. Người có thẩm quyền đã quyết định nội dung mới chưa?
3. Bên phát hành đang chờ, đã tiếp nhận, đang thực hiện hay đã tạo kết quả?
4. Có thể ngăn tác vụ cũ hoàn tất bằng cơ chế đã được xác nhận không?
5. Nội dung nào cần được giải thích và xác nhận lại với đúng chủ thể?
6. Nếu đã có hợp đồng hoặc nghĩa vụ có thể đã phát sinh, quy trình được phép xử lý là gì?

Bài này tập trung vào chuỗi từ **phát hiện nhu cầu đổi quyết định sau bàn giao** đến **xác lập kết quả xử lý và bàn giao tiếp theo**. Không hướng dẫn người học tự kết luận y khoa, tự đặt mức phí, tự hủy hợp đồng hoặc tự quyết định hậu quả pháp lý của một khai báo mới.

### 1.2 Căn cứ và ranh giới phải giữ

Điều 17–18 Luật Kinh doanh bảo hiểm nêu nội dung hợp đồng và bằng chứng giao kết; Điều 20–22 đề cập nghĩa vụ giải thích, cung cấp và khai báo thông tin. Vì vậy, nhãn kỹ thuật “chưa in” không đủ để kết luận chưa có giao kết hoặc chưa có trách nhiệm. Khi đã có hoặc có thể đã có nghĩa vụ, phải chuyển người có thẩm quyền xác định cách xử lý phù hợp, không dùng thao tác sửa dữ liệu để thay thế căn cứ đó. [Văn bản hợp nhất 31/VBHN-VPQH, ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Quy trình công khai của AIA tách bước thẩm định, phát hành và yêu cầu điều chỉnh thông tin hợp đồng. Đây là ví dụ giúp nhận diện các chặng nghiệp vụ, không chứng minh rằng mọi doanh nghiệp có cùng điểm khóa, cùng thứ tự thu phí hoặc cùng cơ chế dừng tác vụ. [Quy trình cung cấp sản phẩm, dịch vụ qua môi trường mạng](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html).

**Quy ước của bài:** mọi mã hồ sơ, vai trò vận hành, thời gian, số tiền, ma trận quyền và cơ chế chặn dưới đây đều là giả lập. Chúng dùng để luyện phân tích, không mô tả chính sách của AIA, Prudential hoặc doanh nghiệp cụ thể.

## 2. Xác định đúng người, đúng quyết định và đúng phạm vi

### 2.1 Không dùng một ô “khách hàng” cho mọi quyền

| Chủ thể | Điều phải xác định trong yêu cầu thay đổi | Không được suy ra |
|---|---|---|
| Bên mua bảo hiểm | Tư cách đề nghị và phản hồi đối với phương án; quyền đại diện nếu có | Mọi lời khai về người khác đều do bên mua tự xác nhận thay |
| Người được bảo hiểm | Thông tin và quyền lợi gắn với mình; xác nhận hoặc đồng ý cần thiết theo sản phẩm và căn cứ áp dụng | Là bên mua chỉ vì tên xuất hiện trên quyết định |
| Người thụ hưởng | Chỉ định và phạm vi quyền liên quan | Có quyền tự giảm bảo vệ hoặc chấp thuận phương án thay bên mua |
| Người nộp tài liệu | Danh tính, nguồn nộp, phạm vi được phép chuyển tài liệu | Có quyền quyết định hoặc đồng ý với mọi sửa đổi |
| Người thẩm định | Phạm vi sản phẩm, loại quyết định, mức quyền và điều kiện ủy quyền | Cứ từng duyệt hồ sơ là luôn còn quyền duyệt mọi bản sửa |
| Người điều phối phát hành | Quyền yêu cầu dừng, lập hoặc chuyển gói, đối soát kết quả | Có quyền tự thay kết luận chuyên môn |
| Người thực hiện phát hành | Bộ nguồn hợp lệ, quyền thực hiện, điều kiện phát hành | Có quyền dùng ý kiến miệng để thay quyết định đã duyệt |

Một người có thể giữ nhiều vai trò, nhưng bằng chứng phải nói rõ họ đang hành động theo vai trò nào. Tài liệu do đại lý tải lên có thể hợp lệ về kênh tiếp nhận mà chưa đủ về người xác nhận nội dung.

### 2.2 Phạm vi nhỏ nhất phải có thể chỉ ra

Một thay đổi nên trả lời được chuỗi sau:

`Hồ sơ → người/đối tượng → sản phẩm → quyền lợi → quyết định → phương án → bộ tài liệu → lần bàn giao → tác vụ phát hành`.

Ví dụ: “giảm hạn mức nội trú của Minh trong phương án P2” không đồng nghĩa giảm số tiền bảo hiểm tử vong của Minh, không tác động tới hợp đồng đã có của Lan và không tự đổi chỉ định thụ hưởng.

Nếu dữ liệu chỉ lưu “khách hàng đổi từ chuẩn sang có điều kiện”, bên phát hành khó xác định thành phần nào giữ nguyên. Nếu lưu “quyền lợi H của người I02, từ giới hạn 150 triệu xuống 100 triệu theo D2, các thành phần khác theo bảng chênh lệch”, việc đối chiếu trở nên kiểm chứng được.

## 3. Phân loại thay đổi trước khi quyết định đường xử lý

### 3.1 Bốn câu hỏi phân loại

- **Bản chất:** đính chính dữ liệu, thay đổi nhu cầu, xuất hiện thông tin mới hay sửa quyết định sai?
- **Thời gian:** sự việc có từ trước nhưng mới được khai, phát sinh sau lần đánh giá hay chỉ do nhập sai ngày?
- **Ảnh hưởng:** có đổi kết luận nhận bảo hiểm, phí, quyền lợi, điều kiện, chủ thể hoặc thời điểm không?
- **Giai đoạn:** gói cũ còn chặn được, đã tạo kết quả hay chưa xác định được kết quả?

Không tự suy ra “thông tin mới” là “khách hàng gian dối”. Trước hết phải phân biệt ngày xảy ra sự việc, ngày tài liệu được lập, ngày doanh nghiệp nhận và ngày người có thẩm quyền đánh giá.

### 3.2 Ma trận gợi ý để đặt câu hỏi

| Nhóm thay đổi | Việc cần đánh giá | Điểm chặn điển hình |
|---|---|---|
| Sửa lỗi hiển thị không đổi nội dung đã xác nhận | Có thật chỉ là lỗi trình bày? Nguồn nào chứng minh? | Không đổi quyền lợi dưới nhãn “chỉnh tên trường” |
| Sửa thông tin định danh | Có cùng người hay đã đổi chủ thể? Tài liệu nào nối hai thông tin? | Không chuyển kết quả thẩm định giữa hai người |
| Khai báo bổ sung có thể ảnh hưởng rủi ro | Người thẩm định có cần đánh giá lại? Phạm vi nào bị ảnh hưởng? | Không phát hành từ kết luận chưa xét thông tin đó |
| Khách hàng đổi số tiền hoặc quyền lợi | Có vượt quyền, thay phụ thuộc quyền lợi, phí hoặc tái bảo hiểm không? | Không giữ xác nhận cũ cho nội dung đã đổi |
| Sửa quyết định chuyên môn | Ai được duyệt bản thay thế? Lý do và căn cứ? | Không cho điều phối viên sửa trực tiếp kết luận |
| Phản hồi nhà tái thay đổi | Là ý kiến, báo giá hay cam kết? Phạm vi còn khớp không? | Không coi mọi phản hồi là đủ năng lực nhận |
| Phát hiện sau kết quả phát hành | Nghĩa vụ nào đã có, cần điều chỉnh theo quy trình nào? | Không quay lại sửa bản bàn giao cũ để che kết quả |

Ma trận này không phải bộ máy tự quyết định bảo hiểm. Nó giúp BA xác định câu hỏi và người chịu trách nhiệm cho từng nhánh.

### 3.3 Bảng chênh lệch phải có cả phần không đổi

Một bảng đối chiếu dùng được nên ghi:

- Giá trị cũ và giá trị mới, đơn vị, phạm vi áp dụng.
- Người hoặc đối tượng liên quan.
- Căn cứ đề nghị và căn cứ phê duyệt.
- Ảnh hưởng tới phí, điều kiện, bằng chứng xác nhận, tái bảo hiểm và phát hành.
- Thành phần đã kiểm tra và kết luận không đổi.
- Thành phần còn chưa đủ dữ kiện, người xử lý và điều kiện được đi tiếp.

“Không đổi” là một kết luận có phạm vi, không phải bỏ trống. Với thành phần chưa được đánh giá, phải ghi “chưa kết luận” thay vì để trống khiến người nhận tưởng đã kiểm tra.

## 4. Tách trạng thái thay đổi khỏi trạng thái phát hành

### 4.1 Bốn trục trạng thái

| Trục | Một số trạng thái nghiệp vụ có thể dùng | Ý nghĩa |
|---|---|---|
| Yêu cầu thay đổi | Đã nhận, cần làm rõ, đang đánh giá, được duyệt, không được duyệt, rút yêu cầu | Nói về việc xử lý đề nghị |
| Quyết định | Có hiệu lực sử dụng trong quy trình, bị hạn chế sử dụng, được thay thế trong phạm vi xác định | Nói về quyền dùng kết quả chuyên môn |
| Kiểm soát tác vụ cũ | Chưa yêu cầu dừng, đã yêu cầu dừng, đã xác nhận chặn, đã hoàn tất trước chặn, kết quả chưa rõ | Nói về tác vụ đã chuyển |
| Phát hành/bàn giao mới | Chưa đủ điều kiện, gói đã lập, bên nhận đã tiếp nhận, đang thực hiện, có kết quả cuối | Nói về bộ nguồn mới và kết quả xử lý |

Các trạng thái cần định nghĩa bằng bằng chứng chuyển trạng thái. Không có bằng chứng nhận từ phía phát hành thì “đã gửi yêu cầu dừng” chưa được đổi thành “đã dừng”.

### 4.2 Ba nhầm lẫn gây hậu quả lớn

**Nhầm yêu cầu dừng với kết quả dừng.** Một thông điệp có thể đang chờ xử lý, bị từ chối vì tác vụ đã hoàn tất hoặc chưa đến bên nhận. Bộ phận thẩm định không được tự viết lại gói cũ trong lúc chờ để “đảm bảo bên kia dùng bản mới”.

**Nhầm thay thế nội bộ với sửa hợp đồng.** Đánh dấu D1 được thay thế bởi D2 cho một vòng phát hành không tự làm thay đổi quyền và nghĩa vụ trong hợp đồng đã giao kết.

**Nhầm một biên nhận với mọi kết quả.** Biên nhận của bộ phận phát hành chứng minh họ tiếp nhận đúng gói nếu nội dung biên nhận thể hiện điều đó. Nó không tự chứng minh đã tạo hợp đồng, gửi bộ hợp đồng cho khách hàng hoặc xác lập thời điểm hiệu lực.

## 5. Điểm khó nhất: tác vụ cũ và yêu cầu thay đổi chạy gần nhau

### 5.1 Cần trả lời “bên nào đã chốt trước?” bằng bằng chứng

Giả sử lúc 14:02 có yêu cầu chặn gói B1. Cùng thời điểm, tác vụ phát hành B1 đang xử lý. Có ba kết quả nghiệp vụ khác nhau:

1. **Chặn được trước khi tạo kết quả cuối:** bên phát hành xác nhận B1 không thể tiếp tục bằng bộ nguồn cũ; kết quả đối soát cho biết chưa có kết quả cuối.
2. **Kết quả phát hành đã được tạo trước khi chặn có hiệu lực:** ghi nhận chính xác kết quả ấy và chuyển quy trình sau phát hành/pháp lý phù hợp. Không mô tả là đã dừng thành công.
3. **Chưa xác định được:** không gửi thêm một lệnh phát hành có khả năng tạo hợp đồng thứ hai; mở nhiệm vụ đối soát trên mã tác vụ đã có.

Dấu thời gian do máy người gửi ghi không đủ để xác định thứ tự chốt tại bên thực hiện. Thiết kế phải có nguồn xác nhận có thẩm quyền về trạng thái tác vụ và kết quả.

### 5.2 Hai cổng kiểm soát nên được đặc tả

**Cổng A — xác định số phận tác vụ cũ.** Phải biết B1 còn có thể tạo kết quả không, có hợp đồng/kết quả nào đã được tạo không và bằng chứng xác nhận là gì. Không kết thúc cổng chỉ vì màn hình không còn hiển thị tác vụ.

**Cổng B — cho phép gói mới đi tiếp.** Chỉ kiểm tra trên cùng bộ nguồn đã được duyệt và xác nhận, gồm nội dung mới, tiền, điều kiện, thẩm quyền và trạng thái của tác vụ cũ. Nếu một thành phần đổi trong lúc kiểm tra, kết quả kiểm tra trước đó không đủ cho gói mới.

BA không cần bắt dự án dùng một cơ chế kỹ thuật cụ thể. Yêu cầu nghiệp vụ cần đạt là: một tác vụ không được tạo kết quả cuối từ gói đã bị chặn hợp lệ trước điểm chốt; việc gửi lại không tạo kết quả thứ hai; gói mới không mượn kết quả kiểm tra của bộ nguồn khác.

### 5.3 Đừng tạo “khoảng trống trách nhiệm” bằng thao tác hủy hàng đợi

Chặn tác vụ cũ để đánh giá thay đổi không đồng nghĩa kết luận khách hàng không được bảo hiểm ở bất kỳ đâu. Có thể tồn tại hợp đồng khác, bảo vệ tạm thời hoặc căn cứ giao kết cần xem xét. Hệ thống nên mô tả trạng thái xử lý đang được xác minh, không tự gửi thông báo chấm dứt bảo vệ.

Nếu người dùng bấm dừng nhầm, việc khôi phục tác vụ cũng phải có quyền và kiểm tra lại. Không có quyền “undo” vô điều kiện sau khi gói mới đã được chốt hoặc bên khác đã xử lý tiếp.

## 6. Bộ dữ liệu thay đổi và bằng chứng bàn giao

### 6.1 Một yêu cầu thay đổi cần lưu gì?

| Nhóm dữ liệu | Ví dụ trường nghiệp vụ | Mục đích |
|---|---|---|
| Nhận diện | Mã thay đổi, hồ sơ, người/đối tượng, quyền lợi | Không áp dụng nhầm phạm vi |
| Nền đang sử dụng | Quyết định, phương án, bộ tài liệu, lần bàn giao, tác vụ cũ | Xác định thứ đang bị thay |
| Nguồn mới | Mã tài liệu, bản sửa, ngày sự việc, ngày nhận, người cung cấp | Phân biệt dữ kiện với thời điểm tiếp nhận |
| Phân loại | Đính chính/bổ sung/đổi nhu cầu/sửa kết luận; mức ảnh hưởng | Chọn luồng và thẩm quyền |
| Kiểm soát tác vụ | Mã lệnh dừng, trạng thái, biên nhận, kết quả đối soát | Biết gói cũ còn chạy được không |
| Quyết định mới | Người duyệt, quyền, thời điểm, căn cứ, bảng chênh lệch | Giải thích vì sao đổi |
| Phản hồi chủ thể | Bộ tài liệu được trình bày, người phản hồi, nội dung, thời điểm | Không kéo xác nhận sang nội dung khác |
| Tiền | Số đã nhận, phân bổ, phần chênh lệch, chỉ dẫn hoàn/chuyển, tình trạng thực hiện | Không nhầm chỉ dẫn với tiền đã xử lý |
| Gói thay thế | Phiên bản các thành phần, kết quả cổng kiểm tra, bên gửi/nhận | Bàn giao có thể kiểm chứng |
| Kết quả cuối | Mã kết quả phát hành hoặc kết luận còn chờ; người theo dõi | Tránh đóng việc sớm |

Dữ liệu y khoa hoặc tài chính không cần được sao chép toàn bộ vào thông báo tác nghiệp. Bên phát hành cần đủ căn cứ để dùng đúng quyết định và điều kiện; người xem lý do chi tiết phải có quyền phù hợp.

### 6.2 Bộ bàn giao cũ không bị viết lại

Giữ nguyên B1 để biết bên phát hành đã nhận gì. B2 tham chiếu B1 và nêu quan hệ thay thế theo phạm vi. Tài liệu mới không được đặt vào đường dẫn hoặc mã bản cũ theo cách khiến lịch sử hiển thị nội dung hôm nay thay cho nội dung đã gửi hôm qua.

Một danh mục thành phần có thể gồm:

- Quyết định chuyên môn D2 và căn cứ hợp lệ.
- Phương án P2 và bảng so sánh với P1.
- Bộ tài liệu trình bày M2 và phản hồi phù hợp.
- Bảng phí F2, các điều kiện trước phát hành và kết quả kiểm tra từng điều kiện.
- Bằng chứng về tác vụ B1 và kết quả đối soát cuối.
- Bản ghi tiền với phiên bản nền.
- Quyền lập, chuyển, tiếp nhận và thực hiện còn phù hợp tại thời điểm chốt.

Danh mục phải chỉ tới **đúng bản cụ thể**. Một danh sách chỉ ghi “tờ khai, quyết định, phí” chưa xác định được gói nào đã được bàn giao.

### 6.3 Bổ sung không luôn là thay thế

Tài liệu A/2 có thể thay A/1 nếu quan hệ đó đã được xác định. Một tệp B cùng tên do người khác nộp có thể là bản scan của cùng tài liệu, tài liệu cho người khác hoặc thông tin bổ sung độc lập. Không chọn “tệp mới nhất” chỉ theo ngày tải lên.

Tương tự, bản D2 mới đến không tự làm mọi căn cứ của D1 vô hiệu. Cần đánh giá thành phần nào còn được dùng lại, ai xác nhận và trong phạm vi nào.

## 7. Luồng nghiệp vụ có các điểm dừng rõ ràng

```mermaid
flowchart TD
    A["Nhận đề nghị hoặc thông tin cần đổi"] --> B["Xác định người, phạm vi và bộ nguồn cũ"]
    B --> C["Đối soát tác vụ và nghĩa vụ có thể đã phát sinh"]
    C --> D{"Kết quả phát hành cũ đã rõ?"}
    D -->|"Chưa"| E["Giữ nhánh thay thế và đối soát cùng mã tác vụ"]
    E --> C
    D -->|"Đã có kết quả cuối"| F["Chuyển xử lý sau phát hành theo thẩm quyền"]
    D -->|"Chưa có, còn chặn được"| G["Yêu cầu chặn và nhận xác nhận hợp lệ"]
    G --> H["Đánh giá tác động và duyệt quyết định mới"]
    H --> I["Trình bày đúng gói, nhận xác nhận cần thiết"]
    I --> J["Đối chiếu tiền và điều kiện còn lại"]
    J --> K{"Cùng phiên bản, đủ quyền và đủ điều kiện?"}
    K -->|"Không"| H
    K -->|"Có"| L["Ghi gói thay thế, chuyển và theo dõi kết quả cuối"]
```

Luồng có 12 nút. Đây là trình tự kiểm soát giả lập, không yêu cầu mọi việc phải chờ tuần tự tuyệt đối. Chẳng hạn có thể đánh giá sơ bộ ảnh hưởng trong khi đối soát tác vụ cũ, nhưng chưa được cho B2 phát hành trước khi các điểm chặn bắt buộc được giải quyết.

Nhánh F không phải “tự hủy rồi phát hành lại”. Nó là bàn giao sang người có quyền xác định phương án xử lý trên kết quả và nghĩa vụ đã có.

## 8. Ví dụ hoàn chỉnh: quyết định đổi khi gói cũ đã vào hàng đợi phát hành

### 8.1 Dữ kiện và quy tắc riêng của tình huống

Hồ sơ giả lập `APP-1009` có:

| Vai trò/đối tượng | Giá trị |
|---|---|
| Bên mua bảo hiểm | Lan, mã P01 |
| Người được bảo hiểm | Minh, mã I02, người thành niên |
| Người thụ hưởng quyền lợi tử vong | Chi, mã B03, tỷ lệ 100% |
| Người điều phối hồ sơ | OPS-09 |
| Người thẩm định có quyền duyệt cả hai phương án trong ca | UW-09 |
| Đơn vị phát hành | ISS-09 |

Sản phẩm học tập `L-H` có quyền lợi tử vong T và quyền lợi sức khỏe H. Mọi số tiền trong bảng sau là số giả lập:

| Thành phần | P1, quyết định D1 | P2, quyết định D2 được duyệt sau đó |
|---|---|---|
| Tử vong T của Minh | 2 tỷ đồng | Giữ nguyên 2 tỷ đồng |
| Giới hạn H theo năm quyền lợi | 150 triệu đồng | 100 triệu đồng |
| Khấu trừ H theo sự kiện | 1 triệu đồng | 2 triệu đồng |
| Tổng phí năm | 18 triệu đồng | 17 triệu đồng |
| Chỉ định thụ hưởng T | Chi 100% | Giữ nguyên |
| Phạm vi các điều khoản còn lại | Theo bộ điều khoản TC/v1 | Giữ nguyên theo kết luận của UW-09 |

Trong ca này, tài liệu mới cần được Minh xác nhận về nội dung khai báo. Phương án thay đổi cần được giải thích và Lan phản hồi cả gói P2; nội dung đồng ý liên quan của Minh được thu theo ma trận quyền giả lập `ROLE-LH/v3`. Không dùng việc Chi là người thụ hưởng để thay hai xác nhận đó.

Ngày 12/04/2027, B1 đã được bên phát hành tiếp nhận nhưng chưa tạo kết quả cuối. Bộ phận có thẩm quyền trong tình huống đã xác minh tại mốc 14:03 rằng chưa có giao kết hoặc bảo vệ tạm thời riêng phát sinh từ hồ sơ này; kết luận được lưu ở `LEGAL-SCOPE-09/01`. **Đây là dữ kiện của ca, không được áp thành mặc định cho hồ sơ thực.**

### 8.2 Nhật ký đã xảy ra

| Thời điểm 12/04/2027 | Sự kiện và bằng chứng | Kết luận đúng ở thời điểm đó |
|---|---|---|
| 14:00 | ISS-09 tiếp nhận B1 gồm D1, P1, M1, F1; biên nhận `RCPT-B1` | Đã tiếp nhận B1, chưa có kết quả phát hành cuối |
| 14:01 | OPS-09 nhận bản khai bổ sung `DECL-09/2`; nguồn khai I02 đã xác nhận, trạng thái kiểm tra đầy đủ | Có đầu vào mới cần đánh giá; chưa có D2 |
| 14:02 | OPS-09 gửi yêu cầu chặn `STOP-B1/01` đúng quyền và phạm vi | Đã yêu cầu chặn, chưa được nói đã dừng |
| 14:03 | ISS-09 ghi `ACK-STOP-B1/01`: B1 bị chặn trước điểm tạo kết quả cuối; đối soát `RECON-B1/01` không có kết quả cuối | Cổng tác vụ cũ đạt trên phạm vi và thời điểm đã xác minh |
| 14:10 | UW-09 đánh giá DECL-09/2 và duyệt D2; bảng chênh lệch `DELTA-09/2` ghi rõ T không đổi, H đổi như trên | Có quyết định mới theo đúng quyền giả lập |
| 14:15 | Gói M2 gồm P2, thư giải thích và bảng so sánh được trình bày; Lan phản hồi đồng ý P2 qua `CONS-LAN/2`, Minh có xác nhận phù hợp `CONS-MINH/2` | Có phản hồi đúng gói và đúng vai trò, không phải chỉ đã mở thư |
| 14:18 | Bộ phận thu phí xác nhận đã nhận 18 triệu, phân bổ 17 triệu cho P2 theo chỉ dẫn hợp lệ; 1 triệu ở tài khoản chờ hoàn `REF-09/1` | Đủ phần phí cần cho ca; 1 triệu chưa được nói là đã hoàn |
| 14:20 | `CHECK-09/r7` xác nhận cùng D2/P2/M2/F2, DECL-09/2, sổ tiền r7 và trạng thái B1; quyền các bên còn hợp lệ | Đủ nền kiểm tra để chốt gói mới nếu nền không đổi |
| 14:21 | `HANDOFF-1009/02` được ghi và ISS-09 xác nhận tiếp nhận bằng `RCPT-B2/01` cho đúng gói B2 | Bàn giao B2 hoàn tất; chưa có kết quả phát hành cuối của B2 |

Nguồn xác nhận pháp lý của ca và nguồn xác nhận tác vụ là hai bằng chứng khác nhau. `LEGAL-SCOPE-09/01` không thay thế `ACK-STOP-B1/01`; ngược lại, chặn được tác vụ không tự chứng minh không có nghĩa vụ.

### 8.3 Bản bàn giao đã điền

| Thành phần của `HANDOFF-1009/02` | Giá trị đã chốt |
|---|---|
| Hồ sơ và phạm vi | APP-1009, người I02, sản phẩm L-H, quyền lợi T/H theo DELTA-09/2 |
| Gói được thay | B1; nguồn D1/P1/M1/F1; giữ nguyên trong lịch sử |
| Số phận tác vụ cũ | Bị chặn trước tạo kết quả cuối, ACK-STOP-B1/01 và RECON-B1/01 |
| Nền pháp lý của nhánh trước phát hành | LEGAL-SCOPE-09/01, phạm vi hồ sơ này tại 14:03 |
| Căn cứ thẩm định | DECL-09/2 đã kiểm tra và D2 do UW-09 duyệt |
| Nội dung mới | T 2 tỷ giữ nguyên; H 100 triệu/năm, khấu trừ H 2 triệu/sự kiện; tổng phí năm 17 triệu |
| Bộ trình bày và phản hồi | M2/P2; CONS-LAN/2; CONS-MINH/2; đúng ROLE-LH/v3 |
| Tiền | Sổ r7: 17 triệu được phân bổ; 1 triệu chờ hoàn REF-09/1, chưa thanh toán hoàn |
| Kết quả điều kiện | CHECK-09/r7, không có mục chặn còn mở trên phạm vi đã kiểm tra |
| Ảnh chụp chốt | SNAP-1009/r7 liên kết các bản nêu trên; được kiểm tra lại ngay lúc ghi |
| Bên gửi và quyền | OPS-09 có quyền lập/chuyển B2; UW-09 còn quyền sử dụng quyết định trong phạm vi này |
| Bên nhận và quyền | ISS-09 còn quyền tiếp nhận/thực hiện; RCPT-B2/01 gắn đúng B2 và SNAP-1009/r7 |
| Công việc đã hoàn tất | Chốt và chuyển trách nhiệm thực hiện phát hành theo B2 |
| Công việc còn theo dõi | Kết quả phát hành cuối của B2; thực hiện và đối soát hoàn 1 triệu |
| Điều kiện đóng toàn bộ thay đổi | Có kết quả cuối đã đối chiếu đúng B2, hoàn tiền có kết quả thực hiện và không còn xung đột chưa xử lý |

Ngay tại thời điểm ghi, cơ chế chốt xác nhận bộ nền vẫn là r7, không có D3, khai báo mới hoặc tiền r8 chưa được đánh giá; các quyền lập/chuyển/tiếp nhận vẫn còn phù hợp. Cổng tác vụ cũ vẫn dựa trên ACK-STOP-B1/01 và RECON-B1/01, không có bằng chứng khôi phục B1 hoặc kết quả cuối mới; LEGAL-SCOPE-09/01 vẫn được người có thẩm quyền xác nhận dùng được cho đúng nhánh đang chốt, không có thông tin làm đổi kết luận ấy. Đây là kết quả kiểm tra của ca, không biến kết luận lúc 14:03 thành bảo đảm vô thời hạn. Không lấy kết quả kiểm tra lúc 14:20 để chốt một gói đã bị sửa lúc 14:20:30.

### 8.4 Ba quyết định thiết kế và lý do

**Quyết định 1: giữ B1 bất biến và tạo B2 có quan hệ thay thế.** Nếu sửa nội dung B1 tại chỗ, người kiểm tra không biết ISS-09 đã nhận D1 hay D2. Quan hệ thay thế làm rõ nội dung mới và giữ được bằng chứng về tác vụ cũ.

**Quyết định 2: cổng tác vụ cũ cần cả xác nhận chặn và đối soát kết quả.** Một ACK nhận thông điệp không đủ. Trong ca, ACK nêu đã chặn trước điểm chốt, còn RECON xác nhận không có kết quả cuối. Hai nội dung này ngăn nhầm “người nhận thấy yêu cầu” với “tác vụ không thể phát hành”.

**Quyết định 3: bàn giao xong vẫn còn hai công việc theo dõi.** RCPT-B2/01 đóng việc chuyển trách nhiệm nhưng chưa đóng phát hành cuối và hoàn tiền. Tách như vậy giúp tránh báo khách hàng “đã phát hành và đã hoàn” trong khi chỉ mới giao việc.

### 8.5 Sáu biến thể ngoại lệ độc lập

Mỗi dòng dưới đây là biến thể riêng, không cộng dồn vào kết quả chính:

| Biến thể | Xử lý cần có |
|---|---|
| Kết quả B1 đã tạo trước khi STOP có hiệu lực | Lưu đúng kết quả, chặn nhánh thay thế đơn giản; chuyển người có quyền xác định xử lý trên nghĩa vụ đã có |
| Chỉ có biên nhận nhận thông điệp STOP, chưa có kết quả chặn | Giữ trạng thái chờ đối soát; chưa phát hành B2 và chưa thông báo B1 đã dừng |
| Lan chỉ đồng ý P1, không phản hồi P2 | D2 đã duyệt nhưng gói mới chưa đủ phản hồi; không dùng CONS-LAN/1 cho P2 |
| D3 xuất hiện trước lúc ghi B2 | CHECK-09/r7 không đủ cho nền mới; đánh giá lại ảnh hưởng và lập kiểm tra đúng phiên bản |
| Ghi B2 thành công nhưng mất phản hồi về phía OPS-09 | Tra cứu theo mã B2 và nội dung đã chốt, đối soát biên nhận; không tạo B3 chỉ để thử lại |
| Có bằng chứng mới làm người có thẩm quyền sửa kết luận LEGAL-SCOPE-09/01 trước khi ghi B2 | Giữ lịch sử kết luận cũ nhưng dừng dùng nhánh trước phát hành đã dựa vào nó; xác định lại nghĩa vụ và quy trình được phép, dù tác vụ B1 vẫn đang bị chặn |

Nếu việc ghi B2 được xác nhận thất bại trước khi có bất kỳ bản ghi bền vững hoặc gửi đi nào, có thể thử lại theo quy tắc của quy trình. Nếu chưa rõ kết quả thì phải đối soát trước. Hai trường hợp không dùng chung nhãn “lỗi”.

## 9. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

### 9.1 Các bất biến cần giữ

1. Mỗi gói phát hành phải chỉ ra bộ nguồn cụ thể được phép sử dụng.
2. Nội dung đã gửi không bị thay đổi âm thầm dưới cùng mã phiên bản.
3. Đề nghị sửa chưa được duyệt không tự trở thành quyết định mới.
4. Chưa xác minh số phận tác vụ cũ thì không tạo nhánh có khả năng phát hành trùng.
5. Phản hồi của khách hàng gắn với đúng nội dung, vai trò và phạm vi.
6. Việc phân bổ hoặc hoàn phí cần có bằng chứng riêng; dự kiến không phải đã thực hiện.
7. Thay đổi nội bộ không tự sửa hiệu lực pháp lý hoặc kết quả quyền lợi của thời kỳ trước.
8. Một thông điệp hoặc tài liệu gửi lại không tạo thêm quyết định, hợp đồng hay khoản giữ hạn mức nếu vẫn cùng một hành động nghiệp vụ.

### 9.2 Tiêu chí Given–When–Then mẫu

| Mã | Given — dữ kiện | When — thao tác/sự kiện | Then — kết quả nghiệm thu |
|---|---|---|---|
| AC01 | B1 đã tiếp nhận, chưa có bằng chứng dừng | Người dùng gửi STOP-B1/01 | Hiển thị đã yêu cầu chặn; không tự đổi thành đã dừng |
| AC02 | ACK chỉ xác nhận nhận thông điệp | Chuẩn bị B2 | Giữ cổng xác minh tác vụ cũ; không coi ACK đó là xác nhận chặn trước phát hành |
| AC03 | Đối soát cho thấy B1 đã có kết quả cuối | Nhận D2 | Không sửa D1/B1 tại chỗ; mở nhánh xử lý có thẩm quyền trên kết quả và nghĩa vụ đã có |
| AC04 | D2 chỉ đổi H của I02, DELTA ghi T không đổi | Sinh gói B2 | T giữ nguyên, H đúng D2; không giảm quyền lợi của người hoặc hợp đồng khác |
| AC05 | Có CONS-LAN/1 cho P1, P2 đổi H và phí | Kiểm tra phản hồi cho B2 | P1 không đáp ứng cho P2; nêu rõ phản hồi còn thiếu |
| AC06 | 18 triệu đã nhận, 17 triệu phân bổ, 1 triệu chờ hoàn | Xem tình trạng tiền | Không hiển thị đã hoàn 1 triệu khi chưa có kết quả giao dịch hoàn |
| AC07 | CHECK/r7 đạt nhưng D3 được chốt trước khi ghi B2 | Ghi bàn giao | Không công bố B2 đủ điều kiện từ kết quả r7; giữ lịch sử và đánh giá lại nền mới |
| AC08 | B2 đã ghi, phản hồi gửi về bị mất | Người vận hành thử lại cùng hành động | Đối soát theo B2/nội dung đã chốt; không tạo thêm lần phát hành độc lập |
| AC09 | Bổ sung scan trùng DECL-09/2 cho cùng hồ sơ | Tiếp nhận lại | Ghi lần nhận, nối chứng cứ trùng; không tự tạo D3 hoặc tác vụ phát hành mới |
| AC10 | Quyền chuyển của OPS-09 đã hết trước chốt | Thực hiện chuyển B2 | Không cho chuyển bằng quyền hết hiệu lực; chỉ định người có quyền, không tự hủy D2 |
| AC11 | RCPT-B2/01 chứng minh tiếp nhận nhưng chưa có kết quả cuối | Đóng thay đổi | Chỉ đóng bước bàn giao; kết quả phát hành cuối và hoàn tiền còn theo dõi |
| AC12 | Hồ sơ quyền lợi có ngày sự kiện trước hiệu lực phiên bản mới | Xét phạm vi và hạn mức | Chọn phiên bản áp dụng cho sự kiện theo hợp đồng; không dùng D2 mới nhất để thay quá khứ |
| AC13 | B1 đã chặn nhưng kết luận về giao kết/bảo vệ riêng được người có thẩm quyền sửa trước chốt B2 | Kiểm tra nhánh xử lý | Không lấy ACK-STOP thay căn cứ pháp lý; giữ lịch sử, giao đúng người xác định lại nghĩa vụ và đường đi trước khi chuyển tiếp |

Để kiểm thử AC07, cần tạo dữ kiện sửa đổi nằm giữa lần kiểm tra và lúc chốt, không chỉ kiểm tra hai màn hình tĩnh. Để kiểm thử AC08, cần phân biệt mất phản hồi với thao tác thực sự chưa xảy ra.

## 10. Tiền, thông báo và dấu vết phải đi cùng nội dung quyết định

### 10.1 Tính lại tiền không đồng nghĩa đã xử lý tiền

Khi quyết định thay đổi, có thể xuất hiện tiền cần đóng thêm, tiền còn dư, khoản chưa phân bổ hoặc cần hoàn. Nên phân biệt:

- Phí theo phương án mới và phiên bản cách tính.
- Số tiền thực nhận đã được đối soát.
- Số tiền được phép phân bổ cho gói mới.
- Chỉ dẫn chuyển/hoàn có hợp lệ không, do ai xác nhận.
- Giao dịch chuyển/hoàn đã thực hiện hay còn chờ.

Không dùng tiền dư ở hồ sơ của người này cho hồ sơ người khác chỉ vì cùng đại lý. Không tự khấu trừ khoản chưa có căn cứ. Bài không đặt một nguyên tắc chung rằng mọi sản phẩm phải thu đủ phí trước phát hành; điều kiện cụ thể phải lấy từ sản phẩm, thỏa thuận và quy trình được phê duyệt.

### 10.2 Thông báo nên nói đúng điều đã xảy ra

| Không nên thông báo | Cách mô tả chính xác hơn |
|---|---|
| “Quyết định cũ đã hủy” khi mới gửi STOP | “Đang xác minh việc dừng tác vụ phát hành theo gói cũ” |
| “Anh/chị đã chấp thuận điều kiện mới” vì đã mở thư | “Đã xem tài liệu; chưa ghi nhận phản hồi hợp lệ cho phương án mới” |
| “Hợp đồng đã thay đổi” khi D2 mới được duyệt | “Kết quả thẩm định mới đã được phê duyệt; đang hoàn tất các điều kiện áp dụng” |
| “Đã hoàn phí” khi mới lập chỉ dẫn | “Khoản chênh lệch đã được đưa vào quy trình hoàn, chưa có kết quả thực hiện” |
| “Không còn được bảo hiểm” từ lỗi chặn tác vụ | Nêu trạng thái xử lý và hướng xác minh, không tự kết luận phạm vi bảo vệ |

Thông báo cho khách hàng không cần chứa chi tiết y khoa, mã đánh giá nội bộ hoặc tên người không có quyền nhận. Nhưng tài liệu giải thích phương án phải đủ rõ để người có quyền phản hồi hiểu nội dung thay đổi.

## 11. Nối sang phiên bản hợp đồng và hạn mức dùng chung

### 11.1 Bản mới nhất không phải bản luôn được dùng

Quyết định thẩm định, quyết định sửa, hợp đồng và phụ lục là các đối tượng liên quan nhưng không thay thế nhau. Sau khi có hợp đồng, cần liên kết quyết định đã dùng để tạo đúng nội dung hợp đồng, cùng thời điểm hiệu lực của từng thay đổi hợp lệ.

Ngày nhận yêu cầu quyền lợi không tự quyết định phiên bản áp dụng. Phải xác định ngày sự kiện, sản phẩm, quyền lợi, điều kiện hợp đồng và bằng chứng hiệu lực. Không dùng việc hệ thống vừa hiển thị D2 để áp phạm vi mới cho sự kiện cũ.

### 11.2 Ví dụ quyền lợi độc lập với APP-1009

Đây là một hợp đồng học tập khác, `POL-X`, của người được bảo hiểm X. Không cộng các con số này với case APP-1009.

Quy tắc giả lập của POL-X:

- Năm quyền lợi từ 01/01 đến hết 31/12/2027, không tái lập hạn mức trong năm khi có phụ lục.
- V1 áp dụng trước 00:00 ngày 01/07/2027: giới hạn chung H là 100 triệu, khấu trừ 1 triệu/sự kiện.
- V2 có hiệu lực từ 00:00 ngày 01/07/2027: giới hạn chung H là 150 triệu, khấu trừ 2 triệu/sự kiện; số đã sử dụng trong năm vẫn được mang sang theo điều khoản giả lập.
- Mọi chi phí trong ví dụ đã được xác minh thuộc phạm vi, không vướng giới hạn phụ hoặc đồng chi trả.
- Tại lúc kiểm tra hồ sơ C1: đã trả 55 triệu; đang giữ hợp lệ 15 triệu cho một sự kiện khác. Hai khoản này không bao gồm C1.
- C1 có ngày sự kiện 30/06, chi phí được chấp nhận 60 triệu, nộp hồ sơ ngày 03/07.

Với C1, dùng V1 vì sự kiện xảy ra trước mốc hiệu lực V2. Số sau khấu trừ là `60 − 1 = 59 triệu`. Phần còn khả dụng theo sổ tại lúc kiểm tra là `100 − 55 − 15 = 30 triệu`. Theo mô hình của ca, số có thể ghi giữ/đề nghị chi trả cho C1 bị giới hạn ở `min(59, 30) = 30 triệu`, trước các bước phê duyệt và thanh toán tương ứng.

Không lấy `150 − 55 − 15 = 80 triệu` của V2 để trả 59 triệu cho sự kiện 30/06. Cũng không lấy ngày nhận hồ sơ 03/07 làm ngày sự kiện.

### 11.3 Bổ sung và nhiều hồ sơ cùng dùng một hạn mức

Nếu C1 nộp thêm chứng từ, trước hết xác định đó là bổ sung cho cùng sự kiện, bản thay thế hay một sự kiện khác. Nếu vẫn là C1, không tạo thêm khoản giữ 30 triệu chỉ vì có lần tải tệp thứ hai.

Nếu C1 cần giữ 30 triệu và C2 độc lập cần giữ 20 triệu trong khi phần khả dụng chung là 30 triệu, hai bộ xử lý không được cùng ghi giữ tổng 50 triệu từ cùng một ảnh chụp cũ. Kết quả phụ thuộc quy tắc phân bổ và thứ tự chốt có thẩm quyền. Nếu C1 được ghi giữ 30 triệu trước thì phần còn lại bằng 0; nếu C2 được ghi giữ 20 triệu trước thì phần còn lại bằng 10 triệu. Không tự đặt ưu tiên theo độ lớn hồ sơ khi sản phẩm/quy trình chưa quy định.

Khi thanh toán khoản đã giữ, sổ phải chuyển đúng nghĩa từ giữ sang đã trả, không vừa giữ vừa trả cùng khoản khiến hạn mức bị giảm hai lần. Khi hồ sơ bị rút hoặc khoản giữ được điều chỉnh, việc giải phóng phải có căn cứ và chỉ thực hiện một lần cho khoản đó.

Điểm nối với bài này là **quyết định sửa không được làm mất nguồn gốc của giới hạn, khấu trừ và phần sử dụng**. Nếu không giữ lịch sử hiệu lực, lỗi ở khâu phát hành có thể trở thành lỗi chi trả nhiều tháng sau.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa |
|---|---|---|
| Đổi trực tiếp D1 sau khi bên phát hành đã nhận | Mỗi bên nhìn một nội dung dưới cùng mã | Giữ D1 và tạo bản thay thế có phạm vi |
| Xem STOP đã gửi là dừng thành công | Gói cũ vẫn có thể tạo kết quả | Yêu cầu bằng chứng kết quả chặn và đối soát |
| Xem chưa in là chưa có giao kết | Xử lý sai nghĩa vụ đã có thể phát sinh | Xác minh căn cứ giao kết/hiệu lực, chuyển đúng thẩm quyền |
| Tự tạo B2 trong lúc chưa rõ B1 đã tạo hợp đồng chưa | Có thể phát hành trùng hoặc nghĩa vụ xung đột | Đối soát cùng mã tác vụ trước khi cho nhánh mới đi tiếp |
| Dùng xác nhận P1 cho P2 đổi phí/quyền lợi | Khách hàng không phản hồi nội dung đang áp dụng | Trình bày đúng gói và thu phản hồi cần thiết |
| Chấp thuận của người thụ hưởng thay bên mua | Sai tư cách quyết định | Kiểm tra vai trò, đại diện và ma trận xác nhận |
| Gộp toàn bộ hồ sơ thành “có điều kiện” | Áp thay đổi sang quyền lợi/người không liên quan | Dùng bảng chênh lệch có phần giữ nguyên |
| Tài liệu đến muộn tự ghi đè bằng chứng đã dùng | Không tái dựng được lý do của D1/D2 | Lưu bản, quan hệ thay thế và thời điểm tiếp nhận/đánh giá |
| Mọi thông báo lỗi đều được thử lại bằng mã mới | Tạo thêm lệnh, hợp đồng hoặc tác vụ hoàn | Phân biệt thất bại đã xác nhận và kết quả chưa rõ |
| Kiểm tra đầu ca nhưng không kiểm tra tại lúc chốt | Dùng nền cũ sau D3 hoặc đổi quyền | Ràng buộc việc chốt với đúng bộ nguồn và quyền hiện hành |
| Tiền chênh lệch bị ghi là đã hoàn ngay khi lập yêu cầu | Thông báo sai và khó đối soát | Tách chỉ dẫn, thực hiện và kết quả đối soát |
| Bàn giao xong thì đóng mọi việc | Không ai theo dõi phát hành cuối hoặc hoàn tiền | Đóng từng bước, giữ rõ người chịu trách nhiệm phần còn lại |
| Dùng phiên bản mới nhất cho sự kiện cũ | Sai phạm vi, khấu trừ hoặc giới hạn | Chọn phiên bản theo hiệu lực tại sự kiện và điều khoản |
| Bổ sung C1 thành C1 mới với khoản giữ mới | Ăn hạn mức hai lần | Đối chiếu sự kiện/hồ sơ/khoản giữ, cập nhật đúng quan hệ |

## 13. Bài thực hành

Các bài dưới đây độc lập với nhau và với APP-1009/POL-X. Chỉ dùng dữ kiện của từng bài; mọi quy tắc và mã đều giả lập.

### Bài 1 — Đã nhận thông điệp dừng hay đã dừng tác vụ?

**Dữ kiện:** Gói B-A đã được bộ phận phát hành tiếp nhận. Lúc 09:05, OPS-A gửi STOP-A. Phản hồi duy nhất là “đã nhận thông điệp STOP-A”. Màn hình bên gửi không hiển thị số hợp đồng. Chưa có đối soát từ nguồn phát hành và chưa có xác minh về giao kết hoặc bảo vệ tạm thời. UW-A đã duyệt quyết định D2 khác D1.

**Yêu cầu:**

1. Ghi trạng thái đúng của STOP-A và kết quả B-A.
2. Nêu ba bằng chứng hoặc kết luận còn cần có trước khi chọn nhánh thay thế trước phát hành.
3. Viết một thông báo nội bộ hai câu, không khẳng định quá dữ kiện.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

STOP-A đang ở mức đã gửi/đã được xác nhận nhận thông điệp, chưa chứng minh chặn được. Kết quả cuối của B-A chưa rõ. Không hiển thị số hợp đồng ở bên gửi không phải bằng chứng không có hợp đồng.

Cần ít nhất: kết quả trạng thái tác vụ từ nguồn có thẩm quyền; kết quả đối soát về bản ghi/kết quả phát hành đã tạo; xác minh căn cứ giao kết, hiệu lực hoặc bảo vệ riêng để biết có dùng được nhánh trước phát hành hay phải chuyển quy trình khác. Đồng thời xác định phạm vi, thời điểm hiệu lực của kiểm soát chặn nếu còn chặn được.

Thông báo mẫu: “STOP-A đã được phía nhận xác nhận tiếp nhận thông điệp; chưa có kết luận tác vụ B-A đã dừng. Giữ nhánh bàn giao thay thế và giao ISS-A đối soát kết quả phát hành, đồng thời chuyển bộ phận có thẩm quyền xác định tình trạng nghĩa vụ liên quan.”

D2 đã được duyệt là căn cứ chuyên môn mới, không tự giải quyết số phận B-A.

</details>

### Bài 2 — Phản hồi của ai và cho gói nào?

**Dữ kiện:** Hồ sơ APP-B có Mai là bên mua, Hùng là người được bảo hiểm thành niên, An là người thụ hưởng tử vong. D1/P1 có T 1,5 tỷ, H 120 triệu/năm, phí 16 triệu. D2/P2 giữ T nhưng đổi H thành 80 triệu/năm, phí 15 triệu. Theo ma trận giả lập đã được duyệt, Mai phải phản hồi phương án cả gói và Hùng phải xác nhận nội dung đồng ý liên quan của mình. B1 đã được chặn và đối soát không có kết quả cuối; tình trạng trước giao kết được xác minh cho ca. Có bằng chứng Mai đồng ý P1, Hùng xác nhận cho P2 và An nhắn “đồng ý P2”. Chưa có phản hồi của Mai cho P2.

**Yêu cầu:** Lập bảng quyền lợi cũ/mới, nêu phản hồi nào dùng được và phản hồi nào còn thiếu. Viết hai tiêu chí nghiệm thu ngăn áp sai người hoặc sai phiên bản. Không tự tạo phản hồi chưa có.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

| Thành phần | Cũ | Mới | Kết luận |
|---|---|---|---|
| T của Hùng | 1,5 tỷ | 1,5 tỷ | Giữ nguyên |
| H của Hùng | 120 triệu/năm | 80 triệu/năm | Thay đổi cần được trình bày rõ |
| Phí năm | 16 triệu | 15 triệu | Thay đổi theo P2 |

Xác nhận Hùng cho P2 dùng được trong phạm vi ma trận và bằng chứng đã cho. Mai đồng ý P1 không đáp ứng cho P2 đã đổi H/phí. Tin nhắn An không thay phản hồi của Mai; tư cách thụ hưởng không trao quyền ấy. Còn thiếu phản hồi hợp lệ của Mai cho P2 và các điều kiện khác chưa được đề bài chứng minh.

- Given P2 đổi H/phí và chỉ có phản hồi Mai cho P1; When kiểm tra sẵn sàng bàn giao; Then chỉ rõ còn thiếu phản hồi Mai cho P2, không đánh dấu đã đồng ý.
- Given An là người thụ hưởng và Hùng đã xác nhận P2 theo ma trận; When xử lý tin An; Then giữ tin như bằng chứng tiếp nhận đúng nguồn nhưng không thay phản hồi của bên mua, không bỏ xác nhận của Hùng.

Không cần sửa vai trò của An để “làm cho hồ sơ đủ”. Cần nhận đúng bằng chứng còn thiếu.

</details>

### Bài 3 — Kết quả phát hành đến sau yêu cầu chặn

**Dữ kiện:** Hồ sơ APP-C có B1 từ D1. 10:00 OPS-C gửi STOP-C, 10:01 nhận phản hồi hệ thống phía nhận đã tiếp nhận thông điệp. 10:03 nguồn phát hành có thẩm quyền trả kết quả POL-C: bản ghi phát hành được tạo lúc 09:59 từ B1. Một log khác lúc 10:02 ghi tác vụ gửi tài liệu đang chờ. Đã có D2 nhưng chưa xác định căn cứ pháp lý để xử lý POL-C. Không có thông tin về sự kiện quyền lợi.

**Yêu cầu:** Phân biệt phát hành với gửi tài liệu; chọn nhánh xử lý; liệt kê những điều không được làm và đầu ra bàn giao cần có. Không tự kết luận POL-C vô hiệu hoặc chưa có hiệu lực.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Đã có kết quả phát hành từ B1 trước lúc gửi STOP theo dữ kiện nguồn phát hành. Tác vụ gửi tài liệu đang chờ là việc khác, không phủ nhận bản ghi POL-C. Nhánh thay thế trước phát hành đơn giản không còn đủ căn cứ.

Cần giữ D1/B1/POL-C và dòng thời gian; chuyển người có thẩm quyền xác minh giao kết, hiệu lực, quyền và nghĩa vụ, khả năng xử lý sau phát hành cùng D2. Có thể kiểm soát tác vụ tiếp theo trong phạm vi được phép, nhưng không tự suy ra ngừng gửi tài liệu làm hủy hợp đồng.

Không sửa D1 thành D2 tại chỗ; không xóa POL-C; không phát hành thêm POL-C2 để “thay”; không thông báo khách hàng chưa từng được bảo hiểm; không tự quyết định hậu quả pháp lý khi thiếu căn cứ.

Bản bàn giao cần có mã APP-C/B1/POL-C, mốc tạo kết quả, nguồn xác nhận, tình trạng gửi tài liệu riêng, D2 và lý do thay đổi, câu hỏi cần quyết định, người nhận có quyền, bằng chứng tiếp nhận và các việc còn mở. Nếu chưa có biên nhận thì ghi chưa được chứng minh tiếp nhận, không bịa ACK.

</details>

### Bài 4 — Phiên bản theo ngày sự kiện và hồ sơ bổ sung

**Dữ kiện:** Hợp đồng POL-D có năm quyền lợi 01/01–31/12/2027. V1 áp dụng đến trước 00:00 ngày 01/09: giới hạn chung H 90 triệu, khấu trừ 2 triệu/sự kiện. V2 từ 00:00 ngày 01/09: giới hạn 130 triệu, khấu trừ 3 triệu; không đặt lại số đã dùng trong năm. Sự kiện E1 xảy ra 31/08, chi phí thuộc phạm vi đã xác nhận 42 triệu; nhận hồ sơ ngày 05/09. Sổ trước E1 có đã trả 48 triệu và giữ 12 triệu cho sự kiện khác, không bao gồm E1. Không có đồng chi trả, giới hạn phụ hoặc vấn đề phạm vi khác. Sau khi E1 được giữ đúng số tính được, khách hàng tải lại cùng chứng từ kèm bản giải thích bổ sung, không đổi chi phí và vẫn cùng E1.

**Yêu cầu:** Chọn phiên bản, tính số sau khấu trừ, phần khả dụng và mức có thể ghi giữ cho E1 theo ca. Nêu cách xử lý lần bổ sung và cách cập nhật sổ khi khoản E1 đã giữ được trả đủ.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Dùng V1 vì E1 ngày 31/08 trước mốc hiệu lực V2. Ngày nhận 05/09 không đổi ngày sự kiện.

- Sau khấu trừ: `42 − 2 = 40 triệu`.
- Khả dụng trước E1: `90 − 48 − 12 = 30 triệu`.
- Có thể ghi giữ theo ca: `min(40, 30) = 30 triệu`, gắn đúng E1 và phiên bản sổ lúc chốt.

Sau giữ E1, đã trả vẫn 48 triệu, tổng đang giữ là `12 + 30 = 42 triệu`, khả dụng V1 bằng 0. Bản giải thích và chứng từ tải lại được tiếp nhận cho E1, kiểm tra tính trùng/bổ sung; không tạo khoản giữ 30 triệu thứ hai.

Nếu khoản E1 30 triệu được trả đủ với bằng chứng thanh toán/đối soát hợp lệ, đã trả tăng thành `48 + 30 = 78 triệu`, khoản giữ E1 chuyển khỏi đang giữ; đang giữ chỉ còn 12 triệu cho sự kiện khác. `90 − 78 − 12 = 0`. Không để vừa đã trả 30 vừa giữ 30 cho cùng E1.

Không tự dùng giới hạn 130 triệu của V2 để ghi giữ 40 triệu cho sự kiện cũ.

</details>

### Bài 5 — Thiết kế bàn giao thay thế khi nền có thể đổi

**Dữ kiện gốc:** APP-E có bên mua P-E, người được bảo hiểm I-E; hai người khác nhau và đều có phản hồi hợp lệ đúng vai trò cho P2 theo ma trận ROLE-E/v1. B1 đã bị chặn trước kết quả cuối bằng ACK-S1 và RECON-S1; bộ phận có thẩm quyền xác nhận ca chưa có giao kết/bảo vệ riêng. UW-E duyệt D2 đúng quyền: giữ T 2 tỷ, giảm H từ 140 xuống 100 triệu/năm, phí từ 20 xuống 19 triệu. M2 đã trình bày đúng P2; CONS-P2/1 và CONS-I2/1 đã được kiểm tra. Sổ r10 ghi thực nhận 20 triệu, phân bổ 19 triệu, 1 triệu chờ hoàn theo REF-E/1 chưa thực hiện. CHECK-E/r10 đã đạt, nguồn gồm D2/P2/M2, DECL-E/2 và sổ r10. OPS-E có quyền ghi/chuyển, ISS-E có quyền nhận; chưa có bằng chứng B2 được ghi hoặc gửi, chưa có kết quả phát hành B2.

**Bốn biến thể độc lập, không cộng dồn:**

- A: ngay trước ghi, sổ đổi thành r11 vì một phân bổ bị đảo; CHECK-E/r10 chưa được đánh giá lại.
- B: việc ghi B2 được nguồn lưu trữ xác nhận thành công cho đúng gói; phản hồi về OPS-E mất, chưa có bằng chứng ISS-E tiếp nhận.
- C: nền r10 không đổi nhưng quyền chuyển của OPS-E bị thu hồi trước lúc chốt; D2 vẫn hợp lệ trong phạm vi chuyên môn.
- D: sau CHECK-E/r10 nhưng trước khi ghi B2, nhận DECL-E/3 đúng người I-E; chuyên viên xác nhận đây là thông tin bổ sung mới, không phải bản scan trùng của DECL-E/2. Chưa ai đánh giá ảnh hưởng của bản mới tới D2, P2 hoặc phản hồi đã có; sổ vẫn r10 và quyền OPS-E còn hợp lệ.

**Yêu cầu:**

1. Lập bản bàn giao dự kiến đã điền từ dữ kiện gốc, phân biệt giá trị đã biết và kết quả chưa được chứng minh.
2. Lập bảng quyết định cho gốc/A/B/C/D; nêu được hoặc chưa được làm gì và ai còn chịu trách nhiệm.
3. Viết ít nhất năm GWT bao phủ đúng phiên bản, tiền, phản hồi mất, quyền chuyển và khai báo bổ sung chưa được đánh giá.
4. Nêu điều kiện để đóng bước bàn giao và điều kiện để đóng toàn bộ thay đổi. Không tự tạo mã hợp đồng hay biên nhận thành công.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Bản bàn giao **dự kiến**, chưa được coi là đã ghi:

| Thành phần | Giá trị/đầu ra từ đề bài |
|---|---|
| Phạm vi | APP-E, I-E, quyền lợi T/H; bên mua P-E |
| Tác vụ cũ | B1 đã bị chặn trước kết quả cuối; ACK-S1/RECON-S1; ca được xác minh trước giao kết/bảo vệ riêng |
| Quyết định mới | D2/P2, T 2 tỷ giữ nguyên; H 100 triệu/năm; tổng phí 19 triệu |
| Khai báo và bộ trình bày | DECL-E/2; M2/P2 |
| Phản hồi | CONS-P2/1 và CONS-I2/1, đúng ROLE-E/v1 |
| Tiền | r10: nhận 20, phân bổ 19, 1 triệu chờ hoàn REF-E/1, chưa hoàn |
| Nền kiểm tra | CHECK-E/r10; phải kiểm tra lại tương thích và quyền tại chốt |
| Bên lập/chuyển dự kiến | OPS-E theo quyền hợp lệ tại lúc thực hiện |
| Bên nhận dự kiến | ISS-E; chưa có biên nhận |
| Kết quả hiện tại | Chưa có bằng chứng B2 đã ghi/gửi, chưa có phát hành cuối |
| Công việc còn mở | Ghi/chuyển hợp lệ, xác minh tiếp nhận, theo dõi kết quả phát hành và hoàn 1 triệu |

| Nhánh | Quyết định kiểm soát |
|---|---|
| Gốc | Có thể tiến tới cổng chốt nếu cùng nền r10 và quyền vẫn hợp lệ; chưa được báo đã bàn giao khi chưa có kết quả ghi/nhận |
| A | Dừng dùng CHECK/r10 cho sổ r11, đánh giá ảnh hưởng phân bổ/điều kiện tiền, kiểm tra lại trước chốt; không tự bù tiền hoặc giả định vẫn đủ 19 triệu |
| B | B2 đã ghi đúng gói nhưng chưa chứng minh phía ISS-E nhận; đối soát theo mã/nội dung B2 rồi tiếp tục cùng hành động theo quy tắc; không tạo B3 vì mất phản hồi và không tự ghi ACK |
| C | Không chuyển bằng OPS-E; giao người có quyền thực hiện sau kiểm tra lại nền; không suy ra D2 bị hủy hoặc khách hàng mất bảo vệ |
| D | Chưa chốt từ CHECK/r10 chỉ dựa DECL-E/2. Giao người thẩm định đủ quyền đánh giá DECL-E/3 và ghi phạm vi dùng lại hay cần sửa D2/P2, xác định có cần trình bày/xác nhận lại không; sau đó kiểm tra đúng nền mới. Không tự coi bản bổ sung là D3, không tự hủy D2 hay kết luận phải đổi phí |

GWT mẫu:

1. Given CHECK/r10 đạt nhưng sổ đã là r11; When chốt B2; Then không dùng kết quả cũ, ghi rõ thành phần phải đánh giá lại và giữ lịch sử r10.
2. Given r10 phân bổ 19 triệu và 1 triệu chỉ chờ hoàn; When lập mô tả tiền; Then ghi đúng hai trạng thái, không nói 1 triệu đã hoàn.
3. Given B2 được xác nhận đã ghi và OPS-E mất phản hồi; When người xử lý thử lại; Then đối soát cùng B2/nội dung, không tạo lần phát hành mới hoặc biên nhận ISS-E chưa tồn tại.
4. Given quyền chuyển OPS-E đã bị thu hồi nhưng D2 còn hợp lệ; When yêu cầu chuyển; Then không cho chuyển bằng quyền cũ, chuyển trách nhiệm cho người đủ quyền mà không tự hủy D2.
5. Given đủ phản hồi đúng P2 nhưng chưa có kết quả tiếp nhận; When đóng bước bàn giao; Then chưa được đóng hoàn tất chuyển trách nhiệm chỉ từ việc đã lập gói.
6. Given DECL-E/3 là thông tin mới chưa được đánh giá dù sổ r10 và quyền còn hợp lệ; When chốt B2 từ CHECK/r10 chỉ xét DECL-E/2; Then giữ cổng đánh giá tác động, lưu bản mới đúng quan hệ, không tự chuyển xác nhận P2 sang nội dung chưa được xem xét hoặc phát sinh D3 chỉ từ lần nhận tài liệu.

Đóng bước bàn giao khi có bằng chứng ghi/gửi và bên nhận tiếp nhận đúng bộ nguồn theo tiêu chí của quy trình. Đóng toàn bộ thay đổi còn cần kết quả phát hành cuối đã đối chiếu, kết quả hoàn tiền và xử lý hết xung đột/công việc còn mở. Người lập theo dõi phần gửi/nhận; bên phát hành chịu trách nhiệm kết quả thực hiện sau khi tiếp nhận; bộ phận tiền chịu trách nhiệm kết quả hoàn, với đầu mối điều phối rõ ràng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao gửi lệnh dừng chưa đủ để thay gói phát hành?
2. Một bản ghi chưa in hoặc chưa gửi tài liệu có chứng minh chưa giao kết không?
3. Quyết định D2 được duyệt có tự làm phản hồi P1 phù hợp với P2 không?
4. Vì sao phải ghi phần quyền lợi không đổi trong bảng chênh lệch?
5. Thất bại đã được xác nhận khác mất phản hồi ở điểm nào?
6. Cần phân biệt ba trạng thái nào khi xử lý tiền dư?
7. Tại sao bản khai bổ sung không luôn tạo khoản giữ hạn mức mới?
8. Khi một thay đổi hợp đồng có hiệu lực sau ngày sự kiện, phải bắt đầu xác định chi trả từ đâu?

<details>
<summary>Gợi ý tự kiểm tra</summary>

1. Lệnh có thể chưa được xử lý hoặc tác vụ cũ đã tạo kết quả. Cần biết kết quả chặn và đối soát thực tế trước khi chọn nhánh.
2. Không. Trạng thái kỹ thuật không thay thế căn cứ giao kết, hiệu lực hoặc bảo vệ riêng. Phải xác minh theo thẩm quyền và trường hợp cụ thể.
3. Không. D2 là kết quả chuyên môn; phản hồi phải gắn với nội dung P2 và đúng vai trò/phạm vi cần có.
4. Để người nhận không hiểu mọi thành phần đều giảm, bị loại hoặc chưa được kiểm tra; đồng thời làm rõ phạm vi được phép dùng lại.
5. Thất bại được xác nhận cho biết hành động chưa được ghi/thực hiện trong phạm vi đã đối soát. Mất phản hồi có thể xảy ra sau thành công, nên phải tra cứu trước khi lặp hành động có hậu quả.
6. Số dư đã xác định; chỉ dẫn chuyển/hoàn đã được phê duyệt; giao dịch đã thực hiện và đối soát. Một trạng thái không chứng minh trạng thái tiếp theo.
7. Có thể chỉ là bổ sung hoặc bản scan trùng cho cùng sự kiện; phải xác định quan hệ và khoản đã giữ, tránh nhân đôi phần sử dụng.
8. Xác định ngày sự kiện, người/quyền lợi, phiên bản và điều kiện có hiệu lực theo hợp đồng, rồi kiểm tra khấu trừ, các giới hạn và sổ phần sử dụng đúng phạm vi. Không bắt đầu từ quyết định mới nhất trên màn hình.

</details>

## 15. Checklist nghiệm thu đặc tả

- [ ] Đã phân biệt yêu cầu thay đổi với quyết định mới đã được duyệt.
- [ ] Xác định đúng bên mua, người được bảo hiểm, người thụ hưởng và người đại diện nếu có.
- [ ] Khoanh được sản phẩm, quyền lợi, người/đối tượng và phiên bản chịu ảnh hưởng.
- [ ] Có bảng chênh lệch gồm cả phần giữ nguyên và phần chưa kết luận.
- [ ] Bộ bàn giao cũ được giữ nguyên, không âm thầm đổi nội dung dưới mã cũ.
- [ ] Trạng thái yêu cầu dừng, nhận thông điệp, chặn được và kết quả cuối được tách biệt.
- [ ] Có nhánh đối soát khi kết quả phát hành chưa rõ.
- [ ] Có nhánh xử lý có thẩm quyền khi đã có hoặc có thể có nghĩa vụ phát sinh.
- [ ] Phản hồi cần thiết gắn với đúng người, nội dung, vai trò và phiên bản.
- [ ] Có kiểm tra chuyên môn, thẩm quyền và điều kiện liên quan tới thay đổi.
- [ ] Phí tính lại, tiền nhận, phân bổ và tiền chờ hoàn có bằng chứng/trạng thái riêng.
- [ ] Kết quả kiểm tra tại lúc chốt ràng buộc cùng bộ nguồn và quyền còn phù hợp.
- [ ] Tài liệu bổ sung, bản thay thế và lần gửi trùng được phân biệt.
- [ ] Thử lại khi mất phản hồi không tạo thêm hợp đồng, tác vụ hoặc giao dịch ngoài ý định.
- [ ] Bản bàn giao mới chỉ ra nội dung, nguồn, bên gửi/nhận và kết quả thực tế đã có.
- [ ] Đóng bàn giao không làm mất người chịu trách nhiệm theo dõi phát hành cuối và tiền.
- [ ] Phiên bản hợp đồng tại ngày sự kiện được giữ để phục vụ giải quyết quyền lợi.
- [ ] Nhiều hồ sơ dùng một hạn mức không được giữ hoặc trừ trùng từ ảnh chụp lỗi thời.

## 16. Ghi nhớ

Kiểm soát thay đổi sau bàn giao là kiểm soát **quyền dùng một bộ nguồn để tạo kết quả**, không chỉ kiểm soát ai được bấm sửa. Một yêu cầu mới phải được nối tới phạm vi cũ, số phận tác vụ cũ, quyết định mới và các xác nhận cần thiết.

Bản bàn giao có thể đã hoàn tất trong khi phát hành cuối hoặc hoàn tiền vẫn còn chờ. Nói rõ ranh giới ấy giúp người vận hành biết việc gì đã xong, việc gì còn mở và ai phải xử lý tiếp.

## 17. Tài liệu tham khảo và giới hạn sử dụng

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026 — Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc Điều 17–18 về nội dung/bằng chứng giao kết và Điều 20–22 về trách nhiệm thông tin; đây là căn cứ pháp lý nền, không cung cấp ma trận dừng hàng đợi của bài.
2. [AIA Việt Nam — Mô tả quy trình cung cấp sản phẩm, dịch vụ qua môi trường mạng](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/quy-trinh-cung-cap-san-pham-dich-vu-qua-moi-truong-mang.html). Đối chiếu các mục lập hồ sơ, thẩm định, phát hành và yêu cầu thay đổi thông tin; không suy diễn cơ chế chặn hoặc thứ tự nghiệp vụ chung cho mọi doanh nghiệp.
3. [Prudential Việt Nam — Hướng dẫn sử dụng website PRUOnline, cập nhật 15/07/2025](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-su-dung-website-pruonline.pdf.coredownload.inline.pdf). Mục 10.5.3, trang hiển thị 84–86, minh họa việc đọc thư chấp thuận, chọn đồng ý/không đồng ý và xác thực/lưu thông tin. Nguồn cho thấy các thao tác riêng biệt, không khẳng định một phản hồi đó tự hoàn tất phát hành hoặc thiết lập phiên bản hợp đồng.

Các mô hình trạng thái, bảng chênh lệch, điểm chốt, mã bằng chứng và bài tập là thiết kế học tập độc lập. Khi áp dụng thực tế cần đối chiếu sản phẩm, điều khoản, phân quyền, quy trình và pháp luật hiện hành, không dùng tình huống giả lập làm chính sách quyết định bảo hiểm.
