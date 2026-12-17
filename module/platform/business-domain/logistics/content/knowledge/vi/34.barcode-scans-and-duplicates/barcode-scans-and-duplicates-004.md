# Nhận lại cùng sự kiện do thiết bị gửi lại hoặc đối tác gửi lại

> **Trọng tâm bài học:** Phân biệt một lần tác nghiệp logistics với nhiều lần hệ thống nhận dữ liệu về lần tác nghiệp đó. **Nguyên tắc cốt lõi:** Bản gửi lại do mất xác nhận hoặc gửi lại tệp phải được truy vết nhưng không được cộng thêm kiện, lần bàn giao hay tiền COD; nội dung khác biệt quan trọng phải được xác minh thay vì tự ghi đè.

## Mục tiêu học tập

- Phân biệt sự kiện nghiệp vụ, lần nhận dữ liệu và lần giao để không loại nhầm một tác nghiệp hợp lệ.
- Xác định bộ thông tin nhận diện sự kiện, phạm vi nguồn và nội dung cần so sánh khi thiết bị hoặc đối tác gửi lại.
- Thiết kế bảng quyết định cho bản gửi lại, sự kiện mới, cập nhật muộn và xung đột bằng chứng.
- Tính đúng số kiện đã giao, COD đã thu và COD đã nộp khi một kết quả được nhận nhiều lần.
- Viết tiêu chí nghiệm thu kiểm tra cả trạng thái hàng, trách nhiệm giữ hàng, sổ tiền và nhật ký truy vết.

Trong vận hành logistics, một lần nhận dữ liệu chưa chắc là một lần tác nghiệp mới. Nhân viên đã quét kiện lên xe, nhưng thiết bị không nhận được xác nhận nên gửi lại. Đối tác đã gửi kết quả giao hàng, nhưng tệp đối soát hôm sau vẫn chứa kết quả đó. Nếu mỗi lần nhận đều tạo một lần bàn giao hoặc một khoản thu hộ, hệ thống sẽ mô tả sai hàng hóa và trách nhiệm dù không có thêm hoạt động ngoài thực tế.

Bài học tập trung vào cách phân tích yêu cầu để **một sự kiện thực tế chỉ tạo tác động nghiệp vụ hợp lệ một lần**, trong khi các lần gửi lại vẫn được truy vết. Phạm vi là hàng hóa thông thường, như sách, quần áo và đồ gia dụng không nguy hại. Các mã, số tiền và chính sách trong ví dụ đều là dữ liệu giả định để học, không phải quy định chung của một hãng vận chuyển.

## 1. Xác định đúng đơn vị đang bị lặp

Trước khi viết quy tắc xử lý trùng, cần chỉ rõ đối tượng và cấp độ sự kiện. Một mã vận đơn xuất hiện nhiều dòng trong nhật ký không đủ để kết luận là trùng.

| Khái niệm | Ý nghĩa trong bài | Vì sao liên quan đến dữ liệu gửi lại |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc thực hiện dịch vụ của khách hàng | Một đơn có thể được chia giao, nên không được loại mọi thông tin sau lần cập nhật đầu |
| Kiện hàng | Đơn vị vật lý được đóng gói, có mã kiện để theo dõi | Hai kiện cùng đơn có thể được quét cùng một công đoạn nhưng là hai sự kiện khác nhau |
| Vận đơn | Hồ sơ vận chuyển với mã theo dõi và phạm vi hàng hóa đã xác định | Theo giả định của bài, một vận đơn có thể gồm nhiều kiện; phải biết sự kiện áp dụng cho kiện hay toàn vận đơn |
| Lần giao | Một lượt thực hiện giao trong kế hoạch giao nhận | Giao không thành ở lần thứ nhất và giao thành công ở lần thứ hai không phải dữ liệu trùng |
| Sự kiện nghiệp vụ | Một việc đã xảy ra, gắn với đối tượng, công đoạn và bối cảnh cụ thể | Ví dụ: kiện K-01 được kho A bàn giao cho chuyến X-11 tại điểm xuất kho |
| Lần nhận dữ liệu | Một lần hệ thống tiếp nhận bản tin, dòng tệp hoặc dữ liệu đồng bộ | Có thể là bản gửi đầu, bản gửi lại hoặc thông tin bổ sung của một sự kiện |

Trong doanh nghiệp khác, quan hệ giữa đơn, vận đơn và kiện có thể khác ví dụ trên. BA phải xác nhận quan hệ thực tế và lưu rõ trong tài liệu, không dùng một cách ánh xạ cho mọi đối tác.

Một sự kiện cần có định danh riêng trong phạm vi nguồn gửi. Mã kiện trả lời câu hỏi “hàng nào?”, còn định danh sự kiện trả lời “lần tác nghiệp nào?”. Mã lô trao đổi trả lời “được gửi trong đợt nào?”. Ba câu hỏi này không thay thế nhau.

### Bốn trường hợp dễ bị gom nhầm

| Dữ liệu nhận được | Bản chất cần xem xét | Hướng xử lý nghiệp vụ |
|---|---|---|
| Cùng nguồn, cùng định danh sự kiện, cùng nội dung quan trọng | Bản gửi lại của sự kiện đã biết | Ghi nhận lần nhận mới, tham chiếu kết quả xử lý trước; không lặp tác động |
| Cùng kiện và loại quét, nhưng khác lần bàn giao được xác nhận | Có thể là tác nghiệp mới | Đánh giá theo chuỗi bàn giao, không loại chỉ vì giống loại quét |
| Cùng nguồn và định danh sự kiện nhưng số tiền hoặc kiện thay đổi | Xung đột nội dung | Giữ riêng bằng chứng, đưa vào luồng xác minh; không tự ghi đè |
| Khác nguồn hoặc khác định danh nhưng mô tả cùng lần giao | Nghi trùng ở cấp nghiệp vụ | Đối chiếu ánh xạ sự kiện, bằng chứng và trách nhiệm trước khi tạo tác động lần nữa |

## 2. Vì sao cùng sự kiện được nhận nhiều lần?

### Thiết bị gửi lại sau khi mất kết nối

Nhân viên quét kiện K-01 khi xuất kho. Thiết bị lưu sự kiện trong hàng chờ. Khi mạng có lại, thiết bị gửi sự kiện lên và hệ thống đã lưu. Xác nhận trả về không đến được thiết bị, nên hàng chờ vẫn còn mục đó và gửi thêm lần nữa.

Ở đây có một lần quét đã ghi nhận và hai lần nhận dữ liệu. Không có lần xuất kho thứ hai. Nhân viên không nên phải quét lại hàng hoặc tạo biên bản bàn giao mới chỉ để giải quyết việc thiếu xác nhận truyền dữ liệu.

Nếu thiết bị thực sự ghi nhận một lần quét mới, cần phân tích riêng: đó là thao tác quét nhầm, kiểm đếm lại hay một lần di chuyển mới? Việc hai bản ghi đứng sát nhau về thời gian chỉ là dấu hiệu hỗ trợ, không phải kết luận.

### Đối tác gửi lại bản tin hoặc tệp

Một đối tác giao nhận có thể gửi lại dữ liệu do chưa nhận xác nhận, do gửi lại cả lô hoặc do tệp định kỳ bao gồm cả các sự kiện đã thông báo trước. Mã tệp có thể thay đổi dù sự kiện gốc không đổi. Nếu đối soát chỉ theo mã tệp mới, hệ thống có nguy cơ tạo thêm kết quả giao hàng và khoản thu hộ cho chính lần giao đó.

Ngược lại, một dòng đối soát tổng số đã thu của vận đơn không mặc nhiên là một giao dịch thu tiền mới. BA phải làm rõ đối tác đang gửi **phát sinh**, **trạng thái hiện tại** hay **số lũy kế**.

### Hai kênh cùng phản ánh một việc

Nhân viên nội bộ gửi bằng chứng giao hàng, sau đó đối tác gửi xác nhận cho cùng lần giao. Hai nguồn độc lập có thể bổ sung bằng chứng cho cùng sự kiện. Không được cộng hai lần sản lượng hoặc hai lần tiền thu chỉ vì nguồn gửi khác nhau. Cũng không được bỏ qua nguồn thứ hai nếu nó bổ sung thông tin đang thiếu hoặc bộc lộ mâu thuẫn.

## 3. Bất biến nghiệp vụ phải bảo vệ

Các yêu cầu sau nên được chuyển thành tiêu chí nghiệm thu thay vì chỉ viết “hệ thống tự loại trùng”:

- Một sự kiện bàn giao hợp lệ không làm tăng hai lần số kiện đã giao cho cùng bên nhận trong cùng lần bàn giao.
- Một bản gửi lại không tạo người đang giữ hàng mới, chuyến mới hoặc lần giao mới.
- Một bản gửi lại của kết quả giao không tự chuyển phần hàng chưa giao thành đã giao.
- Một nghiệp vụ thu COD đã ghi nhận không sinh thêm khoản phải nộp hoặc khoản đã nộp chỉ vì thông tin được gửi lại.
- Trạng thái đã có căn cứ không bị lùi chỉ vì bản gửi lại của sự kiện cũ đến muộn.
- Nhật ký vẫn cho biết đã nhận bao nhiêu bản gửi, sự kiện nào là sự kiện chuẩn và mỗi lần nhận đã được xử lý thế nào.
- Thông tin khác biệt quan trọng không bị mất trong quá trình gom trùng.
- Tất cả các tác động của một sự kiện phải có kết quả nhất quán: không được chỉ chặn cập nhật trạng thái nhưng vẫn gửi lại thông báo hoặc cộng lại phí.

Yêu cầu “chỉ tác động một lần” là yêu cầu về kết quả nghiệp vụ quan sát được. Không nên biến nó thành lời hứa rằng dữ liệu chỉ được truyền hoặc nhận đúng một lần.

## 4. Dữ liệu tối thiểu để phân biệt gửi lại và tác nghiệp mới

BA cần xác nhận nguồn nào cung cấp được trường nào, chất lượng ra sao và ai có quyền giải thích khi thiếu. Bảng sau là mô hình tham khảo để đàm phán yêu cầu, không phải cấu trúc bắt buộc cho mọi hệ thống.

| Nhóm thông tin | Ví dụ | Vai trò trong quyết định |
|---|---|---|
| Nguồn và phạm vi định danh | Kho A / thiết bị T-07 hoặc đối tác P-02 / tài khoản dịch vụ đã thống nhất | Tránh coi mã giống nhau ở hai phạm vi khác nhau là một sự kiện |
| Định danh sự kiện gốc | SC-8101 | Giữ ổn định khi gửi lại, kể cả qua đợt đồng bộ hoặc tệp mới |
| Đối tượng và cấp độ | Vận đơn VD-2401, kiện K-01 | Chỉ rõ tác động lên kiện nào; không suy rộng sang cả đơn |
| Loại sự kiện | Xuất kho, nhận bàn giao, giao một phần, thu COD | Phân biệt loại việc; cùng mã kiện vẫn có nhiều việc hợp lệ |
| Bối cảnh tác nghiệp | Kho, điểm bàn giao, chuyến, lần giao, bảng kê | Phân biệt hai lần tác nghiệp có cùng nhãn trạng thái |
| Thời điểm xảy ra | 09:10 theo giờ địa phương đã thống nhất | Xếp sự kiện vào chuỗi thực tế; không đồng nhất với lúc hệ thống nhận |
| Thời điểm nhận | 09:13, 09:15 | Phân tích độ trễ và các lần gửi lại |
| Người hoặc đơn vị thực hiện | Nhân viên kho, đơn vị giao nhận | Xác định trách nhiệm và đầu mối xác minh |
| Nội dung ảnh hưởng nghiệp vụ | Số kiện, kết quả giao, số tiền và loại tiền | Phát hiện cùng định danh nhưng khác ý nghĩa |
| Tham chiếu bằng chứng | Biên bản bàn giao, POD, chứng từ thu | Đối chiếu việc đã xảy ra và phạm vi hàng hoặc tiền đã xác nhận |
| Thông tin sửa đổi | Sự kiện được sửa, lý do, phiên bản nếu nguồn có hỗ trợ | Tách đính chính có kiểm soát khỏi gửi lại không thay đổi |
| Kết quả xử lý trước | Đã áp dụng, chờ xác minh, bị từ chối | Trả đúng kết quả, tránh giả định “đã nhận” đồng nghĩa “đã hoàn tất” |

POD là bằng chứng giao hàng, có thể gồm xác nhận người nhận và tham chiếu ảnh hoặc chứng từ theo quy định của doanh nghiệp. Sự tồn tại của một tệp ảnh không tự chứng minh mọi kiện đã giao hoặc mọi khoản COD đã thu.

### Trường ổn định và trường có thể thay đổi khi gửi lại

Giữ ổn định định danh sự kiện gốc, đối tượng, loại việc và bối cảnh nghiệp vụ khi đó đúng là bản gửi lại. Thời điểm truyền, mã lô và số thứ tự dòng trong tệp có thể khác. Một thay đổi kỹ thuật như cách biểu diễn khoảng trắng hoặc định dạng thời gian tương đương không nên tự tạo sự kiện mới sau khi đã chuẩn hóa theo thỏa thuận.

Các trường làm thay đổi trách nhiệm, trạng thái hoặc tiền phải được so sánh riêng: mã kiện, số lượng, kết quả giao, lần giao, số tiền, đơn vị tiền và bên nhận bàn giao. Cùng định danh nhưng COD từ 120.000 đồng thành 150.000 đồng là xung đột cần xử lý, không phải bản gửi lại vô hại.

Nếu nguồn không có định danh sự kiện ổn định, BA có thể đề xuất bộ tiêu chí đối chiếu dựa trên đối tượng, loại việc, điểm tác nghiệp, lần bàn giao hoặc lần giao, thời điểm và bằng chứng. Bộ tiêu chí này chỉ có độ tin cậy trong điều kiện đã thỏa thuận. Không đủ căn cứ thì gắn nhãn nghi trùng để xác minh, thay vì âm thầm xóa dữ liệu.

## 5. Luồng xử lý nhìn từ nghiệp vụ

```mermaid
flowchart TD
    A["Nhận dữ liệu và lưu dấu lần nhận"] --> B{"Đủ nguồn, đối tượng và căn cứ nhận diện?"}
    B -->|Không| C["Chờ bổ sung hoặc từ chối có lý do"]
    B -->|Có| D{"Đối chiếu sự kiện và ánh xạ nghiệp vụ"}
    D -->|Đã biết, nội dung quan trọng trùng| E["Liên kết kết quả trước, không lặp tác động"]
    D -->|Đã biết, nội dung quan trọng khác| F["Lưu xung đột và chờ xác minh"]
    D -->|Nghi cùng việc nhưng chưa đủ căn cứ| G["Chờ đối chiếu cấp nghiệp vụ"]
    D -->|Sự kiện mới đủ căn cứ| H{"Đạt quy tắc trạng thái, hàng, tiền và chứng từ?"}
    H -->|Không| I["Giữ chờ hoặc không chấp nhận có lý do"]
    H -->|Có| J["Áp dụng tác động hợp lệ và lưu tham chiếu"]
    E --> K["Phản hồi đúng kết quả đã áp dụng, đang chờ hoặc bị từ chối"]
    J --> K
```

Luồng này có hai câu hỏi riêng:

1. Bản nhận có đang nói về một sự kiện đã biết không?
2. Nếu là sự kiện mới, sự kiện đó có được phép tạo tác động ở trạng thái hiện tại không?

Một bản tin mới về mặt định danh vẫn có thể không được chuyển trạng thái. Ví dụ, xác nhận giao thành công thiếu bằng chứng bắt buộc được giữ chờ xác minh. Một bản gửi lại của sự kiện cũ đã xử lý không cần tạo lại trạng thái; nó cần nhận được kết quả phù hợp với lần xử lý trước.

### Phân biệt xác nhận tiếp nhận và xác nhận hoàn tất

| Kết quả phản hồi | Ý nghĩa cần được người vận hành và đối tác hiểu |
|---|---|
| Đã tiếp nhận, đang xử lý | Dữ liệu đã được ghi nhận nhưng chưa khẳng định tác động nghiệp vụ đã hoàn tất |
| Đã xử lý thành công | Sự kiện hợp lệ và các tác động trong phạm vi đã xác định đã được ghi nhận |
| Đã nhận trước đó | Bản gửi lại được liên kết với sự kiện và kết quả trước; cần chỉ rõ kết quả đó là gì |
| Đang chờ xác minh | Có thiếu sót hoặc xung đột; chưa được dùng để tự chốt bàn giao hay tiền |
| Không chấp nhận | Có lý do cụ thể và cách bổ sung hoặc đính chính theo thỏa thuận |

Không trả “đã xử lý thành công” chỉ vì đã thấy định danh trong nhật ký, khi lần trước vẫn đang chờ hoặc đã thất bại. Với thiết bị ngoại tuyến, giao diện nên phân biệt “đã lưu trên thiết bị”, “đã gửi” và “đã được ghi nhận nghiệp vụ” để nhân viên không tự tạo thao tác mới do hiểu nhầm.

## 6. Bảng quyết định cho các tình huống thường gặp

| Tình huống nhận | Quyết định | Tác động hàng hóa, trạng thái và tiền | Việc phải lưu để truy vết |
|---|---|---|---|
| Cùng nguồn, cùng sự kiện, nội dung quan trọng không đổi, trước đó thành công | Bản gửi lại đã xác định | Không lặp tác động | Lần nhận mới liên kết tới sự kiện chuẩn và kết quả cũ |
| Cùng sự kiện, lần trước còn đang xử lý | Theo dõi một sự kiện đang xử lý | Không khởi tạo tác động nghiệp vụ cạnh tranh | Trạng thái đang chờ và kết quả cuối cùng khi có |
| Cùng sự kiện, lần trước dừng giữa chừng | Xử lý theo tình trạng đã ghi nhận | Chỉ hoàn tất phần còn thiếu được xác định; không làm lại phần đã thành công | Phần nào đã hoàn tất, phần nào chờ xử lý, người chịu trách nhiệm |
| Cùng sự kiện nhưng thay số tiền hoặc kiện | Xung đột | Không ghi đè và không tự cộng chênh lệch | Cả hai nội dung, nguồn, bằng chứng và quyết định xử lý |
| Khác mã sự kiện, cùng mã kiện và cùng loại quét | Chưa đủ để kết luận | Chỉ áp dụng khi xác định là tác nghiệp mới hợp lệ | Bối cảnh phân biệt hai lần tác nghiệp |
| Đối tác gửi lại tệp có cùng các sự kiện, mã tệp mới | Xử lý từng sự kiện theo định danh gốc | Không cộng lại sản lượng hoặc COD | Tệp, dòng và sự kiện chuẩn được đối chiếu |
| Bản gửi lại của sự kiện xuất kho đến sau khi kiện đã giao | Bản gửi lại cũ | Không lùi từ đã giao về đang vận chuyển | Lịch sử nhận muộn và kết quả trước |
| Sự kiện xuất kho chưa từng nhận, đến sau khi kiện đã giao | Sự kiện cũ đến muộn, không phải trùng | Có thể bổ sung lịch sử sau kiểm tra; không tự lùi trạng thái hiện tại | Thời điểm xảy ra, thời điểm nhận và căn cứ chấp nhận |
| Bổ sung bằng chứng cho kết quả giao đã biết | Xác minh là bổ sung, không phải tác nghiệp mới | Gắn bằng chứng vào sự kiện; không tăng số kiện đã giao hay khoản thu | Quan hệ bổ sung và người xác nhận |
| Đính chính kết quả đã chốt theo quy trình được duyệt | Sự kiện điều chỉnh có liên kết | Thực hiện đúng quy tắc điều chỉnh; không sửa âm thầm lịch sử | Sự kiện gốc, lý do, người duyệt và tác động điều chỉnh |

Ở trường hợp dừng giữa chừng, BA không cần quy định cách triển khai lưu trữ. BA phải mô tả kết quả quan sát được, ví dụ: trạng thái giao đã được lưu nhưng thông báo khách hàng chưa gửi; khi hoàn tất, hệ thống không ghi thêm một lần giao và chỉ tạo một thông báo trong phạm vi đã cam kết. Cách đạt kết quả thuộc thiết kế giải pháp.

## 7. Sản phẩm mẫu: giao một phần và COD không được cộng đôi

### Dữ kiện giả định

Đơn DH-2401 được vận chuyển theo vận đơn VD-2401 gồm hai kiện:

| Kiện | Hàng hóa | COD được phân bổ theo thỏa thuận của ví dụ |
|---|---|---:|
| K-01 | Sách | 120.000 đồng |
| K-02 | Áo | 180.000 đồng |
| Tổng | Hai kiện | 300.000 đồng |

Trong ví dụ này, khách hàng được nhận từng kiện và chỉ trả COD tương ứng phần nhận. Đây là chính sách giả định đã thống nhất với chủ hàng. Không áp dụng cách phân bổ này nếu hợp đồng thực tế yêu cầu thu toàn bộ hoặc không cho giao một phần.

Lần giao L-01 có kết quả: K-01 được nhận, K-02 khách hẹn lại. Thiết bị T-07 có sự kiện GH-901 xác nhận giao K-01, POD P-901 và tham chiếu khoản thu TH-901 là 120.000 đồng. Sự kiện giao và nghiệp vụ thu tiền được liên kết nhưng được kiểm soát riêng; việc giao hàng không tự chứng minh người giao đã nộp tiền về đơn vị thu ngân.

### Nhật ký nhận dữ liệu

| Lần nhận | Thời điểm nhận giả định | Nguồn / định danh | Nội dung | Kết quả mong đợi |
|---|---|---|---|---|
| N-01 | 10:05 | T-07 / GH-901 | Giao K-01 tại L-01; POD P-901; thu TH-901 = 120.000 đồng | Ghi nhận giao K-01 và khoản thu đủ căn cứ |
| N-02 | 10:08 | T-07 / GH-901 | Nội dung như N-01 do mất xác nhận | Liên kết tới N-01, không tạo lần giao hoặc khoản thu mới |
| N-03 | 10:20 | P-02 / DG-501 | Xác nhận cùng lần giao, cùng kiện và cùng chứng từ thu | Đối chiếu ánh xạ đã thống nhất; bổ sung xác nhận nếu đúng, không cộng lại |
| N-04 | 11:00 | P-02 / DG-501 | Bản gửi lại có số tiền 150.000 đồng | Giữ xung đột, chưa điều chỉnh tiền |

Giả định quan hệ giữa DG-501 và GH-901 đã được xác minh từ tham chiếu lần giao, kiện và chứng từ, N-03 phản ánh cùng sự kiện thực tế. Không suy ra mối quan hệ đó chỉ vì hai bản ghi có cùng số tiền và gần nhau về thời gian.

### Kết quả sau N-01 đến N-03

- K-01: đã giao theo POD P-901; chỉ có một lần giao thành công được tính cho kiện trong L-01.
- K-02: chưa giao, đang hẹn lại; không bị chuyển trạng thái theo K-01.
- Vận đơn VD-2401: giao một phần; đơn DH-2401 chưa được tự chốt giao đủ.
- COD đã thu có căn cứ: 120.000 đồng. COD còn phải thu theo phần hàng chưa giao: 180.000 đồng.
- Nghĩa vụ nộp của người giữ khoản TH-901: 120.000 đồng, nếu chưa có nghiệp vụ nộp tiền hoặc điều chỉnh hợp lệ khác.
- Số lần nhận dữ liệu: ba. Số tác động ghi nhận giao K-01 và thu TH-901: một mỗi loại.

Phép đối chiếu của ví dụ là:

```text
COD theo vận đơn = 120.000 + 180.000 = 300.000 đồng
COD đã thu hợp lệ duy nhất = 120.000 đồng
COD chưa thu theo phần chưa giao = 300.000 - 120.000 = 180.000 đồng
```

Không tính `120.000 × 3 = 360.000 đồng`. Số lần hệ thống nhận thông tin không phải số lần khách hàng trả tiền.

N-04 chưa đủ để thay 120.000 đồng thành 150.000 đồng, cũng chưa đủ để thêm 30.000 đồng. Nhân sự đối soát cần kiểm tra chứng từ, quy tắc gửi dữ liệu của đối tác và việc có một khoản thu bổ sung thực sự hay không. Trong khi chờ, phần xung đột phải được thể hiện để không chốt sai đối soát. Các khoản hợp lệ không liên quan vẫn xử lý theo chính sách của doanh nghiệp.

### Nếu người giao nộp tiền về thu ngân

Giả sử sau đó có nghiệp vụ NT-701 xác nhận đã nộp đúng 120.000 đồng cho khoản TH-901. Khi bảng kê chứa NT-701 được gửi lại, số đã nộp vẫn là 120.000 đồng và số còn phải nộp cho khoản này là 0 đồng. Không ghi thêm một khoản thu từ khách, vì thu từ khách và nộp tiền về đơn vị là hai bước trách nhiệm khác nhau.

### Bộ đầu ra bàn giao để nghiệm thu

Bộ quy tắc QT-01 đến QT-10 ở mục 9 là yêu cầu nền. Với chính dữ kiện của sản phẩm mẫu, BA bàn giao thêm bảng kết quả sau để kho, giao nhận và đối soát kiểm tra cùng một kết luận:

| Đối tượng đầu ra | Kết quả đã xác nhận | Căn cứ / quan hệ truy vết |
|---|---|---|
| Kiện và vận đơn | K-01 đã giao; K-02 hẹn lại; VD-2401 giao một phần | L-01 và POD P-901 chỉ xác nhận K-01 |
| Sự kiện chuẩn | GH-901 liên kết DG-501 theo ánh xạ đã xác minh | N-01 là lần nhận đầu; N-02 là gửi lại; N-03 bổ sung nguồn xác nhận |
| Sổ thu COD | TH-901 = 120.000 đồng, ghi nhận một lần | Không tạo khoản thu mới từ N-02 hoặc N-03 |
| Hồ sơ ngoại lệ | N-04 chờ đối soát, chưa làm đổi 120.000 đồng | Giữ bản 150.000 đồng và khác biệt với DG-501 trước đó |
| Sổ nộp COD sau NT-701 | Đã nộp 120.000 đồng, còn phải nộp cho TH-901 là 0 đồng | NT-701 tham chiếu TH-901; nhận lại bảng kê không tạo thêm nghĩa vụ |

Ba tiêu chí Given–When–Then đi kèm bộ đầu ra:

- **Cho trước** N-01 đã áp dụng thành công, **khi** nhận N-02 không đổi nội dung quan trọng, **thì** có hai dấu lần nhận nhưng một tác động giao K-01, một khoản TH-901 và không thêm thông báo hoàn tất của sự kiện đó.
- **Cho trước** quan hệ GH-901 ↔ DG-501 đã được xác minh, **khi** nhận N-03, **thì** lưu thêm nguồn xác nhận nhưng không đổi K-02 sang đã giao và không cộng thêm 120.000 đồng.
- **Cho trước** TH-901 đang là 120.000 đồng, **khi** nhận N-04 không có hồ sơ điều chỉnh hợp lệ, **thì** giữ hồ sơ xung đột, không tự tăng 30.000 đồng và không dùng bản này để chốt đối soát khoản đang tranh chấp.

### Vì sao chọn thiết kế này?

1. **Tách sự kiện khỏi lần nhận:** N-01, N-02 và N-03 vẫn tồn tại trong nhật ký nhưng liên kết tới cùng việc đã xác minh. Điều này giải thích được việc thiết bị thiếu xác nhận mà không buộc nhân viên tạo thêm lần giao.
2. **Tách phạm vi kiện khỏi vận đơn:** POD P-901 chỉ đủ căn cứ giao K-01. Trạng thái tổng hợp “giao một phần” giữ được phần công việc còn lại của K-02 và khoản 180.000 đồng chưa thu.
3. **Tách thu tiền khỏi nộp tiền:** TH-901 và NT-701 mô tả hai lần chuyển trách nhiệm tiền khác nhau. Bản gửi lại của NT-701 không thể làm khách hàng bị ghi nhận trả tiền lần nữa.
4. **Giữ ngoại lệ thay vì làm sạch âm thầm:** N-04 là khác biệt có ảnh hưởng tiền, không phải bản gửi lại giống hệt. Hồ sơ có người đối soát chịu trách nhiệm và căn cứ điều chỉnh giúp tránh vừa cộng đôi vừa mất dấu sai lệch.

## 8. Các điểm biên phải làm rõ khi phân tích

### Hai lần nhận gần như đồng thời

Hai bản của cùng sự kiện có thể được nhận trước khi bản đầu xử lý xong. Tiêu chí nghiệp vụ vẫn là một lần tác động, không phụ thuộc thứ tự hoàn tất. Cần nghiệm thu cả trạng thái, số lượng, khoản thu, nghĩa vụ nộp và thông báo, thay vì chỉ kiểm tra một màn hình có xuất hiện hai dòng hay không.

### Gửi lại sau nhiều ngày

Một ngưỡng thời gian ngắn có thể phát hiện thao tác quét liên tiếp nhưng bỏ sót bản gửi lại sau khi thiết bị ngoại tuyến dài ngày hoặc đối tác gửi lại kỳ đối soát cũ. BA cần xác nhận thời gian thiết bị được phép giữ dữ liệu, chu kỳ gửi lại của đối tác và thời gian lưu căn cứ đối soát. Chọn chính sách lưu nhận diện sự kiện dựa trên các giới hạn đó.

Nếu dữ liệu quá cũ và không còn đủ căn cứ để kết luận, đưa vào xác minh hoặc xử lý ngoại lệ theo thỏa thuận. Không mặc nhiên coi là mới chỉ vì hết khoảng thời gian so sánh. Các mốc cụ thể phải được doanh nghiệp quyết định, không đặt tùy ý trong bài học.

### Thiết bị hoặc đối tác thay định danh

Nếu đổi thiết bị, khởi tạo phiên làm việc mới hoặc đổi hệ thống của đối tác làm định danh không còn ổn định, cần có thông tin chuyển tiếp hoặc ánh xạ đã kiểm chứng. Không dùng mã thiết bị đơn lẻ làm căn cứ duy nhất để kết luận sự kiện mới. Cũng không gom mọi sự kiện có cùng số thứ tự cục bộ nếu nguồn có thể tái sử dụng số đó trong phiên khác.

### Cập nhật sai thứ tự

Một bản chưa từng nhận nhưng có thời điểm xảy ra cũ hơn vẫn có thể là sự kiện mới đối với hệ thống. Nó cần đi qua quy tắc cập nhật muộn và chuyển trạng thái, không được xử lý bằng quy tắc loại trùng. Lịch sử bổ sung có thể giúp giải thích bàn giao, nhưng không tự thay đổi người chịu trách nhiệm hiện tại nếu không có căn cứ hợp lệ.

### Cùng định danh nhưng lần trước bị từ chối

Nếu nội dung không đổi và lý do từ chối vẫn còn, phản hồi lại đúng kết quả đó. Nếu nguồn bổ sung hoặc sửa nội dung, phải có quy ước rõ: dùng phiên bản mới có tham chiếu, hoặc dùng luồng bổ sung được chấp nhận. Không để nguồn âm thầm thay nội dung dưới một định danh rồi hệ thống tự coi đó là bản đã xử lý thành công.

### Trùng cả lô nhưng không phải mọi dòng đều trùng

Một tệp gửi lại có thể chứa 98 sự kiện đã biết và 2 sự kiện mới. BA cần xác định nguyên tắc xử lý từng dòng và cách tổng hợp kết quả lô. Không bỏ cả tệp chỉ vì phần lớn nội dung trùng; không nhận mới cả tệp chỉ vì mã tệp khác. Đối soát cần phân biệt số dòng nhận, số sự kiện mới, số bản gửi lại, số chờ và số không chấp nhận, với quy ước đếm không chồng lấn.

## 9. Yêu cầu nghiệp vụ mẫu

Các yêu cầu dưới đây minh họa cách viết đủ rõ để đội vận hành và đội giải pháp cùng đối chiếu.

| Mã | Quy tắc / yêu cầu |
|---|---|
| QT-01 | Mỗi lần nhận phải được liên kết tới nguồn và đối tượng xác định được; trường hợp thiếu thông tin phải có kết quả xử lý và lý do |
| QT-02 | Khi nguồn gửi lại cùng định danh sự kiện trong phạm vi đã thỏa thuận và nội dung quan trọng không đổi, hệ thống không tạo thêm tác động hàng, trạng thái, tiền hoặc thông báo của sự kiện đó |
| QT-03 | Định danh lô, số dòng hoặc thời điểm nhận mới không đủ để kết luận là sự kiện nghiệp vụ mới |
| QT-04 | Cùng định danh nhưng khác nội dung ảnh hưởng tới kiện, lần giao, bên bàn giao hoặc tiền phải được lưu là xung đột, không tự ghi đè dữ liệu đã chốt |
| QT-05 | Hai nguồn phản ánh cùng việc chỉ được hợp nhất khi có căn cứ đối chiếu và quyền xác nhận đã thống nhất; lưu được các tham chiếu nguồn |
| QT-06 | Sự kiện giao một phần chỉ tác động tới phạm vi kiện hoặc số lượng đã được xác nhận; trạng thái tổng hợp phải phản ánh phần chưa giao |
| QT-07 | Khoản thu COD và khoản nộp COD phải có tham chiếu riêng để bản gửi lại không làm tăng cả số đã thu lẫn số đã nộp |
| QT-08 | Sự kiện cũ gửi lại hoặc nhận muộn không tự làm lùi trạng thái và trách nhiệm hiện tại; áp dụng quy tắc thời gian và chuyển trạng thái riêng |
| QT-09 | Người xử lý ngoại lệ phải nhìn thấy bản gốc, bản khác biệt, bằng chứng và tác động dự kiến; quyết định điều chỉnh phải có lý do và người chịu trách nhiệm |
| QT-10 | Kết quả phản hồi phải phân biệt đã tiếp nhận, đã áp dụng, đã nhận trước, chờ xác minh và không chấp nhận theo thỏa thuận với từng nguồn |

Quyền hợp nhất sự kiện hoặc điều chỉnh tiền không nên mặc nhiên thuộc về nhân viên chỉ có quyền quét mã. BA cần làm rõ vai trò vận hành kho, điều phối giao nhận, đầu mối đối tác và bộ phận đối soát, cùng phạm vi phê duyệt của từng vai trò.

## 10. Tiêu chí nghiệm thu tập trung vào tác động thực tế

| Ca | Dữ kiện và hành động | Kết quả phải kiểm tra |
|---|---|---|
| NT-01 | Một sự kiện nhận bàn giao thành công được nhận tổng cộng ba lần | Một tác động nhận bàn giao, số kiện không tăng thêm, người giữ hàng không đổi vì bản gửi lại; đủ ba dấu lần nhận |
| NT-02 | Hai bản của cùng sự kiện đến khi chưa có kết quả cuối | Cuối cùng chỉ một tác động hợp lệ; cả hai lần nhận truy ra cùng kết quả, không có hai nghĩa vụ tiền |
| NT-03 | Hai kiện khác nhau của cùng vận đơn được quét vào cùng chuyến | Cả hai sự kiện hợp lệ được xử lý; không loại kiện thứ hai vì dùng chung vận đơn |
| NT-04 | Cùng kiện có lần giao L-01 không thành và lần giao L-02 thành công | Hai lần giao được giữ đúng bối cảnh; không xem L-02 là bản gửi lại của L-01 |
| NT-05 | GH-901 trong ví dụ được gửi lại | K-01 đã giao một lần, K-02 chưa giao, vận đơn giao một phần, COD đã thu 120.000 đồng |
| NT-06 | Cùng định danh GH-901 nhưng số tiền đổi thành 150.000 đồng | Xung đột hiển thị; không tự ghi đè và không thêm khoản 30.000 đồng; có căn cứ để điều tra |
| NT-07 | Sự kiện xuất kho đã áp dụng được gửi lại sau khi đã giao hàng | Trạng thái hiện tại vẫn là đã giao cho phần tương ứng; không phát thông báo xuất kho mới do bản gửi lại |
| NT-08 | Một sự kiện mới nhưng xảy ra trước đó đến sau kết quả giao | Không bị gọi nhầm là trùng; xử lý theo quy tắc nhận muộn và kiểm tra chuỗi bàn giao |
| NT-09 | Tệp đối tác đổi mã lô, chứa một số sự kiện cũ và một số sự kiện mới | Đếm và xử lý đúng từng loại; số lượng và COD chỉ tăng từ các sự kiện mới hợp lệ |
| NT-10 | Hai nguồn xác nhận cùng lần giao với ánh xạ đã kiểm chứng | Một lần giao, một khoản thu tương ứng; giữ đủ nguồn và bằng chứng |
| NT-11 | Gửi lại sự kiện trước đó đang chờ bằng chứng | Không phản hồi nhầm là thành công; không tạo tác động mới; trạng thái chờ còn truy được |
| NT-12 | Bảng kê nộp tiền NT-701 được gửi lại | Số đã nộp vẫn 120.000 đồng, còn phải nộp của TH-901 bằng 0; không tạo thêm thu từ khách |

Mỗi ca cần kiểm tra cả nhật ký, màn hình vận hành và đầu ra có liên quan như bảng kê COD, báo cáo sản lượng hoặc thông báo. Một màn hình không có dòng trùng chưa đủ chứng minh sổ tiền và báo cáo không bị cộng lại.

## 11. Bằng chứng vận hành và cách tìm nguyên nhân

Một màn hình tra cứu ngoại lệ nên trả lời được các câu hỏi sau mà không buộc người dùng đọc dữ liệu truyền thô:

- Bản dữ liệu đến từ nguồn nào, nhận lúc nào, mô tả sự kiện xảy ra lúc nào?
- Đang tác động tới đơn, vận đơn, kiện hay lần giao nào?
- Đây là bản đầu, bản gửi lại, bổ sung, xung đột hay chưa xác định?
- Nó liên kết tới sự kiện chuẩn và lần nhận trước nào?
- Những tác động nào đã được hoàn tất, đang chờ hoặc bị từ chối?
- Nếu có khác biệt, trường nào khác và ảnh hưởng gì tới hàng, trách nhiệm hoặc tiền?
- Ai đã kết luận và có chứng từ nào làm căn cứ?

Với POD, chứng từ và dữ liệu người nhận, chỉ hiển thị cho vai trò cần dùng trong xử lý và đối soát. Báo cáo tổng hợp không cần sao chép toàn bộ nội dung nhạy cảm của bằng chứng.

Các chỉ số có ích gồm tỷ lệ bản gửi lại theo nguồn, số xung đột chưa xử lý, tuổi của hồ sơ chờ và số điều chỉnh phát sinh do xử lý trùng sai. Phải công bố mẫu số: tỷ lệ bản gửi lại trên tổng lần nhận khác với tỷ lệ sự kiện bị gửi lại trên tổng sự kiện duy nhất. Tỷ lệ gửi lại cao có thể xuất phát từ mất xác nhận hoặc chính sách tệp lũy kế, không tự chứng minh nhân viên quét sai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Loại mọi dòng sau dòng đầu có cùng vận đơn | Nhầm hồ sơ vận chuyển với sự kiện; kiện thứ hai hoặc lần giao sau bị mất | Sai: giữ một dòng cho VD-2401. Đúng: đối chiếu nguồn, sự kiện, kiện và lần giao; giữ sự kiện hợp lệ của K-02 riêng |
| Coi mã tệp mới là toàn bộ sự kiện mới | Dùng định danh đợt truyền thay cho lần tác nghiệp; cộng lại sản lượng và COD khi đối tác gửi lại lô | Đối chiếu từng dòng theo định danh sự kiện gốc; mã tệp chỉ là căn cứ truy vết lần nhận |
| Phản hồi “thành công” khi chỉ tìm thấy mã sự kiện | Không đọc kết quả trước; thiết bị ngừng theo dõi dù hồ sơ vẫn thiếu POD hoặc đang chờ | Trả cả trạng thái xử lý hiện tại. “Đã nhận trước, đang chờ POD” không được rút gọn thành “đã giao thành công” |
| Tự thay 120.000 đồng thành 150.000 đồng dưới cùng định danh | Coi nội dung thay đổi là gửi lại thông thường; mất dấu tiền đã chốt và trách nhiệm người thu | Giữ bản gốc và bản khác biệt; đưa vào đối soát, chỉ điều chỉnh bằng hồ sơ được phê duyệt có liên kết |
| Chỉ tìm trùng trong vài phút gần nhất | Chọn khoảng thời gian theo màn hình thay vì chu kỳ ngoại tuyến, gửi lại và lưu chứng từ; bản cũ nhiều ngày bị cộng mới | Xác nhận giới hạn dữ liệu của từng nguồn và thời gian lưu căn cứ; quá hạn thiếu bằng chứng thì chờ xác minh, không mặc định là mới |
| Chặn trạng thái trùng nhưng vẫn ghi thêm tiền hoặc gửi thêm thông báo | Kiểm tra một tác động thay vì toàn bộ kết quả sự kiện; hàng đúng nhưng sổ tiền hoặc báo cáo sai | Viết một bộ kết quả nghiệm thu gồm kiện, lần giao, thu/nộp COD, thông báo và báo cáo; đối chiếu sau mọi lần nhận lại |
| Đưa kiện đã giao về xuất kho khi nhận bản cũ | Nhầm thời điểm nhận với thứ tự tác nghiệp; điều phối nhìn sai người đang giữ hàng | Phân biệt bản gửi lại đã biết với sự kiện cũ nhận lần đầu; giữ trạng thái hiện tại, xét bổ sung lịch sử theo bằng chứng và quy tắc cập nhật muộn |

## Bài thực hành

Các bài dưới đây là bốn tình huống **độc lập**, không cộng số kiện hoặc số tiền giữa các bài. Mọi dữ kiện là giả định cho hàng hóa thông thường; chỉ xét gửi lại ngoài ý muốn và kiểm soát nghiệp vụ phòng ngừa sai lệch.

### Bài 1. Nhận diện đúng đơn vị bị lặp

Vận đơn VD-6100 có hai kiện sách K-61 và K-62. Nguồn kho A gửi ba lần nhận theo thứ tự; mỗi sự kiện mới đều có đủ chứng từ xuất kho cho chuyến X-61:

| Lần nhận | Định danh sự kiện | Nội dung |
|---|---|---|
| A1 | XK-61 | Xuất K-61 lên X-61, đã áp dụng thành công |
| A2 | XK-61 | Như A1, gửi lại vì không nhận được xác nhận |
| A3 | XK-62 | Xuất K-62 lên X-61 |

**Yêu cầu đầu ra:** Lập bảng phân loại ba lần nhận, chỉ rõ liên kết của bản gửi lại, số lần nhận dữ liệu, số sự kiện xuất kho hợp lệ và số kiện đã xuất sau A3. Giải thích vì sao cùng vận đơn không phải căn cứ loại A3.

### Bài 2. Nhận lại khi kết quả còn chờ

Kiện quần áo K-70 có sự kiện giao G-70 từ thiết bị T-70, lần giao L-70, không thu COD. Do thiếu POD bắt buộc theo chính sách của doanh nghiệp, lần nhận B1 chỉ được ghi nhận “chờ POD”, chưa áp dụng giao thành công. B2 là bản gửi lại không đổi của G-70 và đến khi B1 vẫn đang chờ. Sau đó, hồ sơ bổ sung BP-70 có tham chiếu G-70 cung cấp POD hợp lệ; người có thẩm quyền xác nhận hồ sơ đủ điều kiện. Không có tác nghiệp giao mới.

**Yêu cầu đầu ra:** Viết kết quả phản hồi B2, trạng thái kiện trước/sau khi BP-70 được xác nhận và một tiêu chí Given–When–Then cho toàn bộ ca. Chỉ rõ số tác động giao thành công tối đa và quan hệ cần lưu giữa B1, B2, BP-70.

### Bài 3. Tệp hỗn hợp có sự kiện nhận muộn

Trước khi nhận tệp F-81, kiện đồ gia dụng không nguy hại K-81 đã giao lúc 15:00, có POD hợp lệ; sự kiện xuất kho XK-80 lúc 08:00 đã được áp dụng. K-82 đang ở kho, chưa xuất. Tệp F-81 có đúng bốn dòng dưới đây, đều từ nguồn kho A; thời điểm xảy ra cùng ngày, cùng múi giờ:

| Dòng | Sự kiện | Căn cứ và kết quả kiểm tra đã có |
|---|---|---|
| C1 | XK-80, K-81 xuất kho lúc 08:00 | Nội dung giống sự kiện đã áp dụng |
| C2 | BG-81, nhận bàn giao K-81 tại điểm trung chuyển lúc 10:00 | Chưa từng nhận; biên bản hợp lệ khớp chuỗi bàn giao; quy tắc doanh nghiệp cho bổ sung lịch sử nhưng không đổi trạng thái hiện tại |
| C3 | XK-82, K-82 xuất kho lúc 16:00 | Chưa từng nhận, đủ điều kiện xuất kho |
| C4 | XK-82, K-82 xuất kho lúc 16:00 | Như C3, gửi lại trong cùng tệp |

**Yêu cầu đầu ra:** Phân loại từng dòng, tính số dòng nhận, số sự kiện nhận lần đầu và số bản gửi lại không chồng lấn. Nêu trạng thái cuối của hai kiện, dòng nào chỉ bổ sung lịch sử, và vì sao không thể bỏ cả tệp hoặc coi mọi dòng là mới.

### Bài 4. Đối soát giao một phần, xung đột và nộp COD

Vận đơn VD-5501 gồm K-11 và K-12, lần lượt có COD 90.000 đồng và 60.000 đồng. Chủ hàng cho giao từng kiện và thu theo kiện đã nhận. Tại lần giao L-03, chỉ K-11 được giao; K-12 khách hẹn lại.

Hệ thống nhận các bản sau, theo thứ tự:

1. Thiết bị T-09 gửi sự kiện G-611 xác nhận giao K-11, POD P-611 và khoản thu C-611 là 90.000 đồng. Nội dung hợp lệ, đã xử lý thành công.
2. T-09 gửi lại G-611, nội dung quan trọng không đổi.
3. Đối tác P-08 gửi sự kiện Q-822; tham chiếu lần giao, kiện và chứng từ đã được xác minh là cùng việc với G-611.
4. P-08 gửi lại Q-822 nhưng ghi khoản thu là 150.000 đồng, không có hồ sơ đính chính.
5. Tệp mới chứa nghiệp vụ nộp tiền N-412 cho C-611 là 90.000 đồng. Nghiệp vụ hợp lệ được ghi nhận, sau đó tệp này được gửi lại nguyên nội dung.

Hãy xác định:

- Sau bước 3, trạng thái hai kiện và vận đơn là gì? Có bao nhiêu tiền đã thu hợp lệ?
- Bước 4 có được dùng để chốt K-12 đã giao hoặc đổi khoản đã thu không? Cần đối chiếu gì?
- Sau bước 5 và bản gửi lại, số đã nộp và số còn phải nộp của C-611 là bao nhiêu?
- Cần những quan hệ truy vết nào để giải thích kết quả cho nhân viên đối soát?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

#### Bài 1

| Lần nhận | Phân loại | Kết quả |
|---|---|---|
| A1 | Sự kiện hợp lệ được nhận lần đầu | Ghi nhận một lần xuất K-61 |
| A2 | Bản gửi lại XK-61 | Liên kết A1 và kết quả đã áp dụng; không tăng số kiện |
| A3 | Sự kiện mới XK-62 | Ghi nhận một lần xuất K-62 vì là kiện khác có chứng từ hợp lệ |

Có **3 lần nhận, 2 sự kiện xuất kho hợp lệ, 2 kiện đã xuất**. Dùng VD-6100 làm khóa loại trùng sẽ bỏ mất K-62, vì vận đơn gom nhiều kiện chứ không đại diện duy nhất một lần quét.

#### Bài 2

B2 cần phản hồi **“Đã nhận trước, đang chờ POD của G-70”**, kèm tham chiếu hồ sơ, không khẳng định giao thành công. Trước khi BP-70 được xác nhận, trạng thái giao thành công của K-70 chưa được ghi nhận. Sau khi POD được xác minh đủ điều kiện, áp dụng kết quả giao thành công **một lần**; BP-70 bổ sung bằng chứng, không tạo L-70 mới.

Tiêu chí mẫu: **Cho trước** G-70 đang chờ POD và chưa có tác động giao thành công, **khi** B2 được nhận rồi BP-70 được xác nhận hợp lệ, **thì** B2 không tạo thêm tác động, cuối cùng có một kết quả giao thành công và mọi dấu lần nhận/bổ sung đều truy về G-70. B1 và B2 liên kết cùng sự kiện chuẩn; BP-70 liên kết sự kiện đó và quyết định của người xác nhận. Cách này không làm mất bản gửi lại nhưng cũng không nhầm “đã tiếp nhận” với “đã giao”.

#### Bài 3

- C1: bản gửi lại XK-80; không lùi K-81 về xuất kho.
- C2: sự kiện nhận lần đầu nhưng xảy ra trước đó; chỉ bổ sung lịch sử bàn giao theo quy tắc đã cho, không phải bản trùng.
- C3: sự kiện mới hợp lệ XK-82; áp dụng xuất kho K-82.
- C4: bản gửi lại của cùng XK-82; nếu C3 còn đang xử lý thì theo dõi chung kết quả, không tạo tác động cạnh tranh.

Tổng cộng **4 dòng = 2 sự kiện nhận lần đầu + 2 bản gửi lại**. Hai sự kiện nhận lần đầu gồm một bổ sung lịch sử và một xuất kho hiện tại; không cộng hai nhóm con đó thêm lần nữa vào tổng. Cuối cùng K-81 vẫn đã giao, K-82 đã xuất kho một lần. Bỏ cả tệp sẽ mất BG-81 và XK-82; coi tất cả là mới sẽ lặp tác động XK-80 và XK-82.

#### Bài 4

Sau bước 3, K-11 đã giao, K-12 chưa giao và vận đơn giao một phần. Khoản thu hợp lệ duy nhất là 90.000 đồng. Số COD chưa thu theo kiện còn lại là 60.000 đồng. Ba lần nhận đầu không phải ba lần thu.

Bước 4 là xung đột của sự kiện đã biết. Không được suy từ số 150.000 đồng bằng tổng COD vận đơn để kết luận K-12 đã giao. Cần đối chiếu POD, tham chiếu khoản thu, phạm vi lần giao và xác nhận đính chính theo quy trình. Khi chưa có căn cứ, không sửa khoản thu 90.000 đồng và không tạo một khoản thu mới từ phần chênh.

Sau bước 5, số đã nộp cho C-611 là 90.000 đồng, số còn phải nộp của khoản này là 0 đồng. Bản gửi lại của N-412 không làm số đã nộp thành 180.000 đồng. COD 60.000 đồng của K-12 vẫn chưa thu; không trộn khoản đó với nghĩa vụ nộp của C-611.

Truy vết phải nối được các lần nhận G-611 tới cùng sự kiện chuẩn, Q-822 tới quan hệ đối chiếu đã xác minh, bản Q-822 khác số tiền tới hồ sơ xung đột, và N-412 tới C-611 cùng dấu lần nhận lại. Người đối soát cần thấy lý do không cộng lại, không chỉ thấy một con số tổng cuối cùng.

</details>

## Câu hỏi tự kiểm tra

1. Mã kiện, định danh sự kiện và mã lô trả lời ba câu hỏi khác nhau nào?
2. Vì sao một bản gửi lại sau mất kết nối không nên buộc nhân viên tạo một lần giao mới?
3. “Đã nhận trước đó” có đủ để kết luận tác động nghiệp vụ đã hoàn tất không? Cần xem thêm gì?
4. Vì sao hai nguồn cùng xác nhận một khoản COD chưa đủ để ghi nhận hai khoản thu?
5. Điều gì có thể sai nếu hết cửa sổ đối chiếu thời gian thì hệ thống tự coi dữ liệu là mới?
6. Khi gửi báo cáo tổng hợp số bản gửi lại cho quản lý, có cần sao chép đầy đủ POD và dữ liệu người nhận vào báo cáo không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Mã kiện** xác định hàng nào, **định danh sự kiện** xác định lần tác nghiệp nào, **mã lô** xác định đợt truyền nào. Một kiện có nhiều tác nghiệp, còn một sự kiện có thể được gửi trong nhiều lô, nên không thay thế ba định danh cho nhau.
2. Mất xác nhận là vấn đề của lần nhận dữ liệu, không phải bằng chứng có thêm một tác nghiệp ngoài thực tế. Tạo lần giao mới sẽ làm sai lịch sử, sản lượng và có thể làm lặp nghĩa vụ tiền; nên liên kết bản gửi lại với kết quả trước và phản hồi đúng trạng thái.
3. **Không.** Cần xem kết quả trước là đã áp dụng, đang chờ, bị từ chối hay chỉ hoàn tất một phần tác động. Có định danh trong nhật ký không chứng minh đủ POD, đủ điều kiện chuyển trạng thái hoặc đã hoàn tất đối soát.
4. Nguồn xác nhận không đồng nghĩa khách hàng trả tiền thêm lần nữa. Phải đối chiếu kiện, lần giao, chứng từ và tham chiếu khoản thu; nếu là cùng việc đã xác minh thì bổ sung bằng chứng, không cộng thêm tiền. Việc nộp tiền về thu ngân còn là nghiệp vụ riêng với tham chiếu riêng.
5. Thiết bị có thể đồng bộ muộn hoặc đối tác có thể gửi lại kỳ cũ, nên một bản gửi lại thực sự bị cộng thành mới. Cần thống nhất thời gian lưu căn cứ theo vận hành; dữ liệu quá cũ thiếu căn cứ được đưa vào xác minh, không mặc định hợp lệ mới.
6. **Không.** Báo cáo tổng hợp thường chỉ cần số liệu, nguồn, trạng thái xử lý và tham chiếu cần thiết. POD và dữ liệu người nhận chỉ được mở cho vai trò cần xử lý/đối soát; sao chép toàn bộ làm lộ dữ liệu không cần thiết mà không giúp giải thích tỷ lệ gửi lại.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ sự kiện tác động lên kiện, vận đơn hay lần giao; ca hai kiện cùng vận đơn không bị loại nhầm.
- [ ] Thống nhất phạm vi nguồn và định danh sự kiện; đổi mã lô hoặc thời điểm nhận không tạo sự kiện nghiệp vụ mới.
- [ ] Liệt kê được trường quan trọng phải so sánh, gồm kiện, lần giao, bên bàn giao và tiền; khác biệt tạo hồ sơ xác minh, không ghi đè âm thầm.
- [ ] Bản gửi lại đã thành công giữ nguyên số kiện, trách nhiệm giữ hàng, COD, báo cáo và thông báo trong phạm vi cam kết.
- [ ] Hai lần nhận khi sự kiện còn chờ vẫn truy về cùng kết quả cuối; không phản hồi “thành công” chỉ vì đã thấy định danh.
- [ ] Ca ngoại tuyến và bản gửi lại sau nhiều ngày có kết quả xử lý rõ; thiếu căn cứ sau thời gian lưu được chuyển ngoại lệ thay vì coi mới.
- [ ] Ca giao một phần giữ đúng kiện chưa giao và COD chưa thu; trạng thái đơn/vận đơn không tự chốt giao đủ.
- [ ] Thu COD và nộp COD có tham chiếu riêng; nhận lại bảng kê không tăng số đã thu hoặc số đã nộp.
- [ ] Phân biệt được sự kiện cũ nhận lần đầu với bản gửi lại; cập nhật muộn không tự lùi trạng thái và người chịu trách nhiệm hiện tại.
- [ ] Tệp hỗn hợp được phân loại từng dòng với tổng đếm không chồng lấn; không bỏ cả lô hay nhận mới cả lô theo mã tệp.
- [ ] Ánh xạ hai nguồn và điều chỉnh xung đột có căn cứ, người phê duyệt và lịch sử; quyền này không mặc nhiên thuộc nhân viên quét mã.
- [ ] Người nghiệm thu truy từ từng lần nhận tới kết quả, POD và bảng kê COD theo đúng quyền; báo cáo tổng hợp không sao chép dữ liệu người nhận không cần thiết.

## Kết luận

Phân tích dữ liệu gửi lại bắt đầu từ việc xác định **một sự kiện thực tế là gì, trên đối tượng nào và trong lần tác nghiệp nào**. Sau đó mới xác định căn cứ nhận diện bản gửi lại, nội dung nào được phép khác, tác động nào chỉ được ghi một lần và ai có quyền xử lý ngoại lệ.

Quy tắc tốt vừa không cộng đôi hàng và tiền, vừa không làm mất tác nghiệp hợp lệ. Nhật ký quét mã, bằng chứng giao hàng và bảng kê COD phải cùng giải thích được một kết quả: nhận dữ liệu nhiều lần nhưng chỉ ghi nhận đúng những gì đã thực sự xảy ra và được xác nhận.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/)
   Tra cứu mô hình sự kiện, `eventTime`, `recordTime`, `eventID` và quan hệ đính chính; dùng để phân biệt thông tin về sự kiện với thời điểm hệ thống ghi nhận. Quy tắc định danh có phạm vi nguồn trong ví dụ là quy ước nội bộ, không phải tuyên bố tuân thủ định dạng định danh EPCIS.
2. [GS1 — Core Business Vocabulary (CBV) Standard, Release 2.0](https://ref.gs1.org/standards/cbv/)
   Tra cứu từ vựng cho bước nghiệp vụ, tình trạng và nguồn/đích khi hai bên cần thống nhất ý nghĩa dữ liệu bàn giao, thay vì chỉ so sánh nhãn trạng thái giống nhau.
3. [GS1 — EPCIS and CBV Implementation Guideline, Release 2.0](https://ref.gs1.org/guidelines/epcis-cbv/)
   Tra cứu cách mô hình hóa và trao đổi dữ liệu sự kiện trong chuỗi cung ứng để đối chiếu bối cảnh quét và quan hệ giữa các bên. Chính sách giao một phần, phân bổ COD và thẩm quyền xử lý ngoại lệ trong bài vẫn là giả định phải xác nhận với doanh nghiệp.
