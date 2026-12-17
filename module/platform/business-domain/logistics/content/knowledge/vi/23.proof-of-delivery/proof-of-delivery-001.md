# Thành phần bằng chứng lấy hàng, bàn giao nội bộ và giao thành công

> **Trọng tâm bài học:** Xác định bộ bằng chứng cho từng mốc lấy hàng, bàn giao nội bộ và giao thành công, rồi chuyển bằng chứng đó thành điều kiện cập nhật đúng kiện, đúng lần giao. **Nguyên tắc cốt lõi:** Chỉ chốt phần hàng được xác nhận hợp lệ; tách sự thật giao nhận khỏi tiền phải thu, tiền thực thu và tiền đã nộp để không che lấp thiếu kiện hoặc lệch COD.

## Mục tiêu học tập

- Phân biệt phạm vi bằng chứng ở cấp đơn hàng, vận đơn, kiện hàng, lần giao và phiên bàn giao.
- Xác định các thành phần bắt buộc và thành phần hỗ trợ của bộ bằng chứng tại ba mốc giao nhận.
- Thiết kế điều kiện chốt từng kiện khi lấy hoặc giao một phần, quét trùng và nhận sai kiện.
- Kiểm chứng cách xử lý bằng chứng ngoại tuyến, ảnh tải muộn và sự kiện đến sai thứ tự mà không làm lùi trạng thái hợp lệ.
- Tính riêng chênh lệch thu và chênh lệch nộp COD, đồng thời thiết kế dấu vết điều chỉnh và quyền truy cập bằng chứng.

## 1. Bằng chứng phải trả lời được điều gì?

Trong vận hành logistics, một dòng trạng thái “đã lấy”, “đã nhận tại kho” hoặc “giao thành công” chỉ là kết luận của hệ thống. Bằng chứng giao nhận là tập dữ liệu giúp giải thích và kiểm tra kết luận đó: **đối tượng nào đã được ai giao cho ai, ở bước nào, với số lượng và tình trạng nào, vào thời điểm nào, dựa trên căn cứ gì**.

Bài này xét hàng hóa thông thường được xử lý hợp pháp. Các tình huống và mã trong bài là ví dụ học tập, không phải quy định bắt buộc cho mọi đơn vị vận chuyển. Khi phân tích một doanh nghiệp cụ thể, BA cần chốt quy tắc nghiệp vụ với các bên chịu trách nhiệm vận hành, tài chính và bảo vệ dữ liệu của doanh nghiệp.

Có ba mốc cần phân biệt:

- **Lấy hàng:** người gửi giao hàng vào sự quản lý của đơn vị vận chuyển hoặc bên được ủy quyền lấy hàng.
- **Bàn giao nội bộ:** hàng chuyển giữa các vai trò, kho, ca làm hoặc chặng vận chuyển trong mạng lưới. Mốc này làm rõ ai đang giữ và chịu trách nhiệm xử lý hàng theo quy trình.
- **Giao thành công:** hàng được người nhận hợp lệ chấp nhận theo phạm vi cho phép của đơn hàng hoặc dịch vụ. Việc hàng đã đến địa chỉ chưa tự nó chứng minh giao thành công.

Một ảnh hàng ở cửa kho không chứng minh kho đã nhận đủ. Một lần quét mã không chứng minh kiện đã được người nhận chấp nhận. Một chữ ký không gắn với danh sách kiện cụ thể không đủ để xác định người ký đã nhận kiện nào. Giá trị của bằng chứng nằm ở **sự liên kết giữa dữ kiện, đối tượng và sự kiện**, không nằm ở việc thu thật nhiều ảnh.

## 2. Đơn hàng, kiện hàng, vận đơn và lần giao

Không thể thiết kế đúng bằng chứng nếu dùng chung một mã cho mọi đối tượng.

| Đối tượng | Ý nghĩa trong bài | Bằng chứng cần gắn vào đâu? |
|---|---|---|
| Đơn hàng | Yêu cầu kinh doanh của khách hàng, có thể gồm nhiều mặt hàng và yêu cầu dịch vụ | Điều kiện giao một phần, danh sách hàng được phép giao, chỉ dẫn nhận thay và nghĩa vụ thanh toán |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán mã và theo dõi trong các lần di chuyển | Quét nhận, tình trạng bao bì, chênh lệch, nhận hoặc từ chối từng kiện |
| Vận đơn | Hồ sơ vận chuyển theo dịch vụ, dùng để theo dõi và đối soát; có thể bao gồm nhiều kiện theo mô hình doanh nghiệp | Tuyến xử lý, cam kết dịch vụ, liên kết các kiện và các mốc giao nhận |
| Lần giao | Một lần thực hiện việc giao đến người nhận trong một nhiệm vụ cụ thể | Thời điểm đến, kết quả tiếp cận, người nhận hợp lệ, các kiện được nhận hoặc từ chối và kết quả thu hộ của lần đó |
| Phiên bàn giao | Một lần chuyển trách nhiệm giữ hàng giữa hai bên xác định | Danh sách dự kiến, danh sách bên nhận xác nhận thực nhận, sai lệch và kết quả chốt |

Ví dụ, đơn `DH-410` được đóng thành hai kiện `K-410-A`, `K-410-B`, cùng thuộc vận đơn `VD-410`. Lần giao `LG-410-01` chỉ giao được kiện A. Phải lưu được kết quả “kiện A đã nhận, kiện B chưa giao” ở lần giao này; không được biến trạng thái kiện A thành kết luận rằng cả đơn hoặc vận đơn đã hoàn tất.

Quan hệ giữa đơn và vận đơn không nhất thiết giống nhau ở mọi doanh nghiệp. Một đơn có thể được tách thành nhiều vận đơn; dịch vụ gom hàng cũng có quy tắc liên kết khác. BA cần xác nhận quan hệ đang áp dụng, thay vì suy ra từ hình thức mã in trên nhãn.

**Nguyên tắc liên kết:** bằng chứng gắn trực tiếp với sự kiện giao nhận và danh sách đối tượng trong sự kiện đó. Báo cáo ở cấp đơn hoặc vận đơn là kết quả tổng hợp theo quy tắc, không phải dữ liệu được suy đoán từ một ảnh hoặc một lần quét bất kỳ.

## 3. Cấu trúc chung của một bộ bằng chứng

Một bộ bằng chứng đủ dùng thường có các nhóm sau. “Đủ dùng” là đủ để quyết định nghiệp vụ và giải quyết sai lệch trong phạm vi được phép, không có nghĩa mọi trường đều bắt buộc ở mọi mốc.

| Nhóm thành phần | Nội dung cần làm rõ | Lỗi nghiệp vụ nếu thiếu |
|---|---|---|
| Định danh sự kiện | Mã sự kiện duy nhất, loại mốc, phiên bản hoặc liên kết bản điều chỉnh | Gộp nhầm hai lần xử lý hoặc ghi trùng một lần xử lý |
| Phạm vi hàng hóa | Vận đơn, danh sách kiện, số lượng dự kiến và thực nhận; dòng hàng nếu dịch vụ thực sự kiểm nhận đến cấp đó | Không xác định nhận thiếu kiện hay thiếu hàng bên trong |
| Các bên tham gia | Bên giao, bên nhận, vai trò, đơn vị hoặc điểm xử lý; căn cứ ủy quyền nếu cần | Không biết ai đã chấp nhận chuyển trách nhiệm |
| Ngữ cảnh vận hành | Phiên bàn giao, chuyến, điểm kho hoặc lần giao liên quan | Gán đúng mã kiện nhưng nhầm chuyến, nhầm ca hoặc nhầm lần giao |
| Thời gian | Thời điểm xảy ra do thiết bị ghi, thời điểm hệ thống tiếp nhận, dấu hiệu ghi ngoại tuyến | Hiểu nhầm sự kiện đến muộn thành hành động xảy ra muộn |
| Số lượng và tình trạng | Đủ, thiếu, thừa, rách, ướt, móp, sai niêm phong; phạm vi quan sát thực tế | Chuyển trách nhiệm mà không ghi nhận ngoại lệ đã có |
| Sự xác nhận | Ai xác nhận, xác nhận điều gì, bằng cơ chế nào và kết quả xác minh | Nhầm thao tác của người giao với chấp nhận của người nhận |
| Tài liệu hỗ trợ | Tham chiếu ảnh, biên bản, chữ ký hoặc kết quả xác thực phù hợp | Bằng chứng không thể truy cập hoặc không khớp đối tượng |
| Kết quả và lý do | Chấp nhận toàn bộ, một phần, từ chối, chờ đối soát; mã lý do và ghi chú cần thiết | Có dữ kiện nhưng không biết cách xử lý hàng tiếp theo |
| Dấu vết kiểm tra | Nguồn ghi, người tạo, lịch sử sửa, liên kết bản thay thế, kiểm soát truy cập | Không phân biệt dữ liệu gốc và bản đã được điều chỉnh |

### 3.1. Tách điều đã thấy khỏi điều được khai báo

Người lấy hàng có thể xác nhận đã nhận hai kiện còn nguyên bao bì, nhưng không thể mặc nhiên xác nhận bên trong đủ năm sản phẩm nếu không có bước đồng kiểm được phép. Bộ bằng chứng cần phân biệt:

- Số lượng mặt hàng do người gửi khai báo.
- Số kiện người lấy thực đếm và quét.
- Tình trạng bao bì quan sát được.
- Kết quả kiểm đếm bên trong, chỉ có khi quy trình và thỏa thuận cho phép mở kiểm.

Trường “đã nhận đủ hàng” quá mơ hồ nếu không biết “đủ” ở cấp kiện hay cấp sản phẩm. Trong giao diện và tiêu chí nghiệm thu, nên dùng nhãn cụ thể như “đã nhận đủ 2/2 kiện theo danh sách lấy hàng”.

### 3.2. Thời gian nghiệp vụ khác thời gian đồng bộ

Một sự kiện có thể xảy ra lúc thiết bị mất kết nối và được gửi lên sau. Cần giữ cả hai thời điểm, cùng thông tin chất lượng thời gian nếu thiết bị không đáng tin cậy. Thứ tự dữ liệu đến máy chủ không nhất thiết là thứ tự hàng di chuyển.

Không dùng một mình đồng hồ điện thoại hoặc vị trí GPS để giải quyết mọi tranh chấp. Cần xem cùng phiên bàn giao, chủ thể xác nhận, danh sách kiện, các mốc trước sau và ngoại lệ liên quan.

## 4. Thành phần bằng chứng lấy hàng

### 4.1. Điều kiện trước khi nhận

Trước lúc người lấy xác nhận, hệ thống cần biết nhiệm vụ lấy hàng thuộc về ai, điểm lấy hợp lệ nào và những kiện nào được dự kiến tiếp nhận. Nếu người gửi bổ sung kiện ngoài danh sách, quy trình cần xác định cách cập nhật và phê duyệt; không ghép kiện lạ vào một vận đơn chỉ vì cùng có mặt tại điểm lấy.

Bằng chứng lấy hàng nên làm rõ:

1. Mã nhiệm vụ lấy, mã vận đơn và các mã kiện được thực nhận.
2. Người hoặc đơn vị giao hàng và người lấy được phân công.
3. Địa điểm nhận theo quy trình, kèm cách xử lý nếu thay điểm lấy.
4. Số kiện dự kiến, số thực nhận và kết quả đối chiếu.
5. Tình trạng bao bì, niêm phong nếu có, cùng sai lệch quan sát được.
6. Xác nhận của bên giao về phạm vi bàn giao, theo cơ chế dịch vụ cho phép.
7. Tham chiếu chứng từ đi kèm hoặc ảnh cần thiết cho ngoại lệ.
8. Kết luận từng kiện: đã nhận, chưa sẵn sàng, từ chối nhận hoặc chờ xử lý sai lệch.

Các thông tin khối lượng, kích thước hoặc số niêm phong chỉ bắt buộc nếu có tác dụng nghiệp vụ cụ thể, chẳng hạn tính cước, chọn phương tiện hoặc theo dõi niêm phong. Không thêm chúng như thủ tục hình thức.

### 4.2. Chốt phạm vi thực nhận

Giả sử nhiệm vụ lấy hàng dự kiến ba kiện, nhưng chỉ có hai kiện được giao. Nếu dịch vụ cho phép lấy một phần:

- Tạo xác nhận lấy hàng cho đúng hai mã kiện thực nhận.
- Kiện còn lại giữ trạng thái chưa được lấy, có lý do và phương án lấy tiếp hoặc hủy theo thẩm quyền.
- Nhiệm vụ lấy có kết quả một phần; vận đơn không được hiển thị như đã nhận đủ ba kiện.
- Chỉ hai kiện đã nhận được đưa vào danh sách tiếp nhận dự kiến tại kho, hoặc danh sách phải đánh dấu rõ phần chưa nhận.

Nếu dịch vụ yêu cầu lấy đủ trọn bộ, sự thiếu kiện phải dẫn đến ngoại lệ hoặc dừng chốt theo quy định. BA không tự mặc định rằng mọi vận đơn đều cho phép tách.

### 4.3. Tình trạng tại thời điểm nhận

Ảnh rách bao bì phải gắn với mã kiện, sự kiện lấy hàng và ghi chú phần rách quan sát được. Nếu nhận có điều kiện, cần ghi bên nào đã chấp thuận và điều kiện đó ảnh hưởng gì tới bước tiếp theo. Nếu từ chối lấy vì đóng gói không đạt yêu cầu, ghi nhận kết quả từ chối, không tạo một sự kiện nhận thành công rồi sửa bằng ghi chú.

Tài xế chỉ bấm “đã lấy” hoặc quét nhãn nhưng chưa thực nhận hàng không đủ để chuyển trách nhiệm giữ hàng. Quy tắc hoàn tất cần dựa trên bộ bằng chứng đã chốt theo dịch vụ, không chỉ dựa trên thao tác đầu tiên.

## 5. Thành phần bằng chứng bàn giao nội bộ

### 5.1. Bàn giao là đối chiếu giữa hai phía

Bàn giao nội bộ có thể diễn ra giữa người lấy và kho đầu vào, giữa hai ca kho, giữa kho và chuyến trung chuyển, hoặc giữa kho phát và nhân viên giao. Cần xác định cả phía giao lẫn phía nhận; “đã xuất kho” không tự động đồng nghĩa “bên nhận đã nhận đủ”.

Một phiên bàn giao có thể đi qua các bước:

```mermaid
flowchart TD
    A["Lập danh sách dự kiến có phiên bản"] --> B["Bên giao chuẩn bị và ghi nhận xuất giao"]
    B --> C["Bên nhận kiểm nhận từng mã kiện"]
    C --> D["Đối chiếu mã dự kiến, thực nhận và tình trạng"]
    D --> E{"Kiện đủ điều kiện tiếp nhận?"}
    E -->|Có| F["Bên nhận xác nhận phạm vi thực nhận"]
    F --> G["Chốt phần đã nhận và chuyển trách nhiệm tương ứng"]
    E -->|Không| H["Ghi thiếu, thừa hoặc tranh chấp theo từng kiện"]
    H --> I["Giữ mở ngoại lệ và giao người xử lý"]
```

Tên bước có thể thay đổi, nhưng phải phân biệt dữ liệu bên giao khai báo với dữ liệu bên nhận thực sự xác nhận.

### 5.2. Bộ bằng chứng cần có

| Thành phần | Ý nghĩa vận hành |
|---|---|
| Mã phiên và hai điểm trách nhiệm | Xác định cặp bên giao, bên nhận và chặng chuyển |
| Danh sách bàn giao có phiên bản | Biết chính xác hai bên đang đối chiếu danh sách nào |
| Mã kiện dự kiến và thực nhận | Đối chiếu theo đối tượng vật lý, không chỉ theo tổng số |
| Nhật ký quét hợp lệ | Biết ai quét, ở điểm nào, cho phiên nào và vào thời điểm nào |
| Tình trạng lúc giao và lúc nhận | Nhận diện hư hỏng đã có hoặc phát sinh giữa các mốc, không vội kết luận nguyên nhân |
| Xác nhận của bên nhận | Phân biệt hàng đã xuất khỏi bên giao với hàng đã được bên nhận tiếp quản |
| Biên bản hoặc hồ sơ sai lệch | Theo dõi thiếu, thừa, sai tuyến, mã không đọc được hoặc tình trạng bất thường |
| Kết quả chốt từng kiện | Chuyển trách nhiệm cho phần đã xác nhận; phần chưa xác định phải có người xử lý |

Nếu quy trình sử dụng bao, lồng hoặc pallet gom, bằng chứng cần liên kết mã đơn vị gom với danh sách kiện con và phiên bản danh sách tại lúc đóng. Quét một mã bao chỉ được đại diện cho các kiện con khi quy trình đã xác định điều kiện niêm phong, đối chiếu và xử lý sai lệch. Nếu danh sách thay đổi sau khi đóng bao, không được âm thầm sửa lại lịch sử của lần bàn giao trước.

### 5.3. Tổng số đúng vẫn có thể nhận sai

Phiên `BG-201` dự kiến nhận ba kiện `K-A`, `K-B`, `K-C`. Bên nhận quét được `K-A`, `K-B`, `K-X`. Kết quả không phải “đủ 3/3”, mà là:

- Hai kiện đúng danh sách đã được xác nhận.
- Kiện `K-C` chưa được bên nhận xác nhận, cần truy tìm hoặc đối soát.
- Kiện `K-X` là kiện ngoài danh sách, cần xử lý nhận nhầm hoặc điều chỉnh hợp lệ.

Không được dùng kiện thừa để bù về số lượng cho kiện thiếu. Nếu cho phép tiếp nhận kiện ngoài danh sách để bảo quản an toàn, phải có sự kiện tiếp nhận ngoại lệ riêng, không biến nó thành bằng chứng đã nhận kiện `K-C`.

### 5.4. Xử lý trách nhiệm khi có tranh chấp

BA cần làm rõ ba khái niệm khác nhau:

- **Nơi đang giữ hàng thực tế:** dùng để điều phối và bảo quản hàng.
- **Bên được ghi nhận đã tiếp nhận:** dựa trên xác nhận bàn giao hợp lệ.
- **Bên chịu trách nhiệm tài chính cuối cùng:** có thể cần điều tra, thỏa thuận và phê duyệt riêng.

Một lần quét thiếu hoặc một ảnh hư hỏng chưa đủ để tự động kết luận bồi thường. Hệ thống cần giữ được chuỗi bằng chứng để người có thẩm quyền xem xét. Không ép nhân viên nhận đủ trên màn hình chỉ để đóng chuyến khi vẫn còn kiện thiếu.

## 6. Thành phần bằng chứng giao thành công

### 6.1. Chứng minh đúng người, đúng phạm vi, đúng lần giao

Bộ bằng chứng giao thành công thường cần:

- Mã lần giao và nhân viên đang được phân công.
- Vận đơn và danh sách kiện người nhận thực sự chấp nhận.
- Thời điểm và điểm giao theo phạm vi dịch vụ.
- Vai trò người nhận: chính danh, người nhận thay được phép hoặc điểm nhận được ủy quyền.
- Căn cứ xác nhận theo dịch vụ: ký nhận, kết quả xác thực mã dùng một lần, xác nhận điện tử hoặc cơ chế khác đã được chấp thuận.
- Kết quả kiểm nhận ở mức được thỏa thuận, tình trạng kiện và phần từ chối nếu có.
- Kết quả thu hộ hoặc lý do không áp dụng thu hộ.
- Tham chiếu chứng từ hỗ trợ và các ngoại lệ được duyệt.

Xác nhận phải thể hiện người nhận chấp nhận những kiện nào. Một chữ ký cho kiện A không được tái dùng như sự chấp nhận kiện B ở một lần giao khác.

### 6.2. Chọn bằng chứng phù hợp với mô hình giao

| Mô hình | Căn cứ cần chốt | Điều không được mặc định |
|---|---|---|
| Giao trực tiếp cho người nhận | Vai trò người nhận, các kiện được nhận và phương thức xác nhận được phép | Có ảnh tại địa chỉ là người nhận đã chấp nhận |
| Giao cho người nhận thay | Điều kiện nhận thay, cách xác nhận quyền nhận và phạm vi được nhận | Bất kỳ ai ở cùng tòa nhà đều được nhận |
| Giao tại quầy hoặc điểm nhận ủy quyền | Điểm nhận hợp lệ và xác nhận tiếp nhận đúng dịch vụ | Gửi ở một cửa hàng bất kỳ là hoàn thành giao cuối |
| Để hàng tại vị trí được chỉ định | Chỉ dẫn và điều kiện cho phép, vị trí đủ rõ, bằng chứng đặt hàng phù hợp | Mọi đơn đều được để trước cửa khi không liên hệ được |

Nếu việc giao tới điểm nhận chỉ là một chặng trong hành trình, cần dùng trạng thái tiếp nhận tại điểm, không gọi là khách cuối đã nhận hàng. Cùng một địa điểm vật lý có thể có vai trò khác nhau tùy dịch vụ.

Không mặc định bắt buộc đồng thời ảnh, chữ ký, tọa độ và mã xác thực. Ví dụ, ảnh có thể không cho biết người nhận là ai, còn tọa độ có sai số và không chứng minh sự chấp nhận. BA cần nêu mỗi thành phần giải quyết rủi ro nào, khi nào bắt buộc, ai được xem và cách xử lý khi không thu được.

### 6.3. Giao một phần và thu hộ

Giao một phần phải được dịch vụ hoặc chủ thể có thẩm quyền cho phép. Quy tắc cần nêu rõ phần được tách là theo kiện hay theo dòng hàng, có được mở kiện hay không và cách xác định khoản thu cho phần được nhận. Không tự chia tiền theo số kiện nếu giá trị từng kiện khác nhau hoặc còn phí chưa phân bổ.

Ví dụ dưới đây giả định doanh nghiệp cho giao một phần **theo kiện**, không mở kiện, và đã duyệt nghĩa vụ thu hộ riêng:

| Nội dung | Kiện A | Kiện B | Tổng |
|---|---:|---:|---:|
| Tiền phải thu khi giao kiện | 300.000 đồng | 200.000 đồng | 500.000 đồng |
| Kết quả lần `LG-410-01` | Người nhận chấp nhận | Người nhận từ chối | Một phần |
| Tiền thực thu trong lần này | 300.000 đồng | 0 đồng | 300.000 đồng |

Theo giả định này, bằng chứng phải liên kết 300.000 đồng với kiện A và lần `LG-410-01`. Kiện B có lý do từ chối và bước xử lý tiếp theo. Phần 200.000 đồng không được xem là tiền tài xế đã thu rồi làm thiếu. Nếu kiện B được giao sau, phải có lần giao và ghi nhận thu hộ mới.

Cần tách tối thiểu ba kết quả:

1. Hàng đã được người nhận chấp nhận đến đâu.
2. Khách đã thanh toán hoặc nhân viên đã thu được bao nhiêu theo phương thức nào.
3. Nhân viên đã nộp hoặc bàn giao khoản thu đó cho đơn vị đối soát đến đâu.

Việc nhân viên chưa nộp tiền không làm cho bằng chứng người nhận đã nhận hàng tự biến mất. Ngược lại, một khoản chuyển tiền không chứng minh hàng đã giao. Nhãn “hoàn tất nghiệp vụ” có thể cần đồng thời đạt các điều kiện, nhưng dữ liệu phải giữ riêng từng chiều để xử lý đúng ngoại lệ.

Ảnh màn hình chuyển khoản chỉ là tài liệu hỗ trợ, không thay thế kết quả xác nhận thanh toán từ nguồn được doanh nghiệp chấp nhận. Không thu thập thông tin thẻ, mật khẩu hay mã xác thực thanh toán của người nhận để làm bằng chứng giao hàng.

## 7. Từ bằng chứng sang quy tắc chuyển trạng thái

Một thiết kế tốt không cho mọi sự kiện quét mã cập nhật trạng thái như nhau. Cần phân biệt:

- **Sự kiện đã ghi nhận:** dữ liệu đã được lưu hoặc đang chờ đồng bộ.
- **Bằng chứng đã đủ và hợp lệ:** qua các điều kiện định danh, phạm vi, quyền xác nhận và đối chiếu.
- **Chuyển trạng thái được chấp nhận:** hệ thống áp dụng kết quả nghiệp vụ lên đúng đối tượng.

Ví dụ quy tắc, dùng tên trạng thái minh họa:

| Mốc | Điều kiện chấp nhận chính | Kết quả được phép | Khi chưa đạt |
|---|---|---|---|
| Lấy hàng | Nhiệm vụ hợp lệ; đúng mã kiện; thực nhận và xác nhận theo quy trình | Kiện đã lấy; nhiệm vụ lấy đủ hoặc một phần | Giữ chưa lấy hoặc tạo ngoại lệ, không tự đánh dấu đủ |
| Bàn giao nội bộ | Đúng phiên; kiện thuộc phạm vi; bên nhận xác nhận; sai lệch có kết quả riêng | Chuyển điểm trách nhiệm của kiện được nhận | Phần thiếu hoặc tranh chấp chưa được coi là đã nhận |
| Giao thành công | Lần giao hợp lệ; người nhận được phép; xác nhận khớp kiện; điều kiện thu hộ được giải quyết theo quy tắc | Kiện đã giao; tổng hợp vận đơn theo phần đã giao | Chờ xác minh hoặc kết quả không thành công có lý do |
| Điều chỉnh kết quả | Có quyền, lý do, tham chiếu sự kiện gốc và phê duyệt khi cần | Tạo kết quả thay thế có lịch sử | Không cho xóa dấu vết hoặc sửa âm thầm |

Với thu hộ, nên diễn đạt quy tắc chính xác, chẳng hạn: “không được đóng nhiệm vụ là hoàn tất hợp lệ nếu chưa có kết quả thu đúng hoặc ngoại lệ được phê duyệt”. Nếu hàng đã được trao nhưng thiếu tiền, hệ thống vẫn phải ghi sự thật và mở ngoại lệ tiền; không buộc người dùng ghi sai rằng chưa giao để vượt qua màn hình.

Bộ quy tắc cần nêu rõ điều kiện nào chặn thao tác, điều kiện nào cho lưu nháp và điều kiện nào chuyển sang hàng đợi xác minh. Nếu mọi lỗi đều chỉ có nút “thử lại”, nhân viên có thể bị đẩy sang ghi nhận sai để tiếp tục công việc.

## 8. Quét trùng, sai thứ tự và mất kết nối

### 8.1. Quét trùng không làm tăng số kiện

Trong cùng một phiên, quét mã kiện hai lần không tạo thành hai kiện đã nhận. Hệ thống có thể giữ nhật ký thao tác để kiểm tra, nhưng kết quả đối chiếu phải đếm kiện duy nhất theo phạm vi phiên.

Cần phân biệt hai trường hợp:

- Thiết bị gửi lại **cùng mã sự kiện** do chưa nhận được phản hồi: trả về cùng kết quả xử lý, không phát sinh thêm lần giao nhận hoặc khoản thu.
- Nhân viên tạo **sự kiện mới cho cùng kiện**: kiểm tra ngữ cảnh. Có thể là quét trùng trong phiên, cũng có thể là một lần bàn giao thật ở bước sau. Không loại bỏ mọi sự kiện chỉ vì cùng mã kiện.

Khóa chống trùng phải gắn với ý nghĩa nghiệp vụ. Dùng duy nhất mã vận đơn sẽ làm mất các kiện hoặc lần giao hợp lệ khác; chỉ dùng thời gian gần nhau cũng có thể gộp nhầm thao tác thật.

### 8.2. Dữ liệu đến sai thứ tự

Một bản xác nhận giao có thể đến hệ thống trước bản xác nhận nhận hàng tại kho phát do đồng bộ chậm. Hệ thống cần kiểm tra chuỗi sự kiện và tiền điều kiện, không đơn giản áp dụng “bản đến sau thắng”.

Cách xử lý nghiệp vụ cần thống nhất:

- Lưu được sự kiện cùng trạng thái kiểm tra của nó, không làm mất bằng chứng.
- Giữ nguyên các thời điểm và nguồn ghi.
- Chờ bổ sung hoặc chuyển xác minh nếu thiếu mốc bắt buộc.
- Khi bản đến muộn hợp lệ được chấp nhận, bổ sung lịch sử mà không làm kiện đã giao quay lại trạng thái đang ở kho.
- Nếu hai sự kiện mâu thuẫn thực sự, mở hồ sơ sai lệch; không tự chọn người cập nhật cuối là người đúng.

### 8.3. Ngoại tuyến và ảnh tải lên chậm

Ứng dụng có thể cho ghi nhận ngoại tuyến trong phạm vi được phân quyền. Giao diện cần phân biệt “đã lưu trên thiết bị”, “đã đồng bộ”, “đang chờ kiểm tra bằng chứng” và “đã chấp nhận kết quả”. Người vận hành không nên thấy một dấu hoàn thành duy nhất cho tất cả các bước này.

Nếu ảnh là bằng chứng bắt buộc, bản ghi có tham chiếu ảnh nhưng ảnh chưa tải lên đầy đủ chưa được coi là có ảnh hợp lệ. Nếu ảnh chỉ hỗ trợ và bộ xác nhận chính đã đủ, doanh nghiệp có thể cho hoàn tất trước; đó phải là quy tắc rõ ràng chứ không phải cách vượt lỗi tùy ý.

Dữ liệu lưu tạm cần được bảo vệ và xóa theo chính sách sau đồng bộ hoặc hết hạn. Khi mất thiết bị hoặc không thể khôi phục bằng chứng, mở ngoại lệ và lấy xác minh bổ sung được phép; không chụp một cảnh khác hoặc nhờ ký lùi ngày để thay thế sự kiện đã mất.

## 9. Mô hình bản ghi minh họa

Ví dụ rút gọn sau mô tả giao một phần ở mục 6. Các trường được chọn để BA thảo luận phạm vi dữ liệu, không phải đặc tả API bắt buộc. Mã bằng chứng là tham chiếu được kiểm soát quyền truy cập, không phải đường dẫn ảnh công khai.

```json
{
  "eventId": "EV-LG-410-01-A",
  "eventType": "DELIVERY_ACCEPTED",
  "waybillId": "VD-410",
  "deliveryAttemptId": "LG-410-01",
  "occurredAt": "2026-04-10T14:20:00+07:00",
  "receivedAt": "2026-04-10T14:32:00+07:00",
  "capturedOffline": true,
  "actorRef": "NV-028",
  "recipientRole": "AUTHORIZED_RECIPIENT",
  "packages": [
    {
      "packageId": "K-410-A",
      "outcome": "ACCEPTED",
      "outerCondition": "NO_VISIBLE_DAMAGE"
    }
  ],
  "confirmation": {
    "method": "APPROVED_ELECTRONIC_CONFIRMATION",
    "verificationRef": "XN-410-A",
    "scope": ["K-410-A"]
  },
  "cod": {
    "currency": "VND",
    "expectedForAcceptedScope": 300000,
    "collected": 300000,
    "method": "CASH",
    "collectionRecordRef": "TH-410-01"
  },
  "evidenceRefs": ["BC-410-A"],
  "reviewStatus": "PENDING_VALIDATION"
}
```

Bản ghi trên không bao gồm kiện B trong phạm vi đã nhận. Kết quả từ chối kiện B cần bản ghi riêng hoặc dòng kết quả riêng trong hồ sơ cùng lần giao, có lý do và người chịu trách nhiệm xử lý tiếp. `receivedAt` muộn hơn `occurredAt` không tự làm bản ghi vô hiệu, nhưng hệ thống vẫn cần kiểm tra điều kiện ngoại tuyến và chuỗi sự kiện.

`outerCondition` chỉ nói về quan sát bên ngoài. `collected` là khoản thu được ghi nhận, không phải xác nhận nhân viên đã nộp tiền về công ty. `reviewStatus` cho thấy bản ghi chưa được chấp nhận cuối cùng; không thể chỉ nhìn `eventType` để hiển thị ngay “hoàn tất”.

## 10. Bảo vệ dữ liệu và tính toàn vẹn của bằng chứng

Bằng chứng phải giúp vận hành, không trở thành kho dữ liệu cá nhân dư thừa.

- Chỉ thu thập thông tin cần thiết theo mục đích giao nhận đã xác định và chính sách áp dụng. Không mặc định chụp mặt, giấy tờ tùy thân, nội thất nhà hoặc người xung quanh.
- Với ảnh, hướng dẫn khung chụp thể hiện kiện và dấu hiệu cần chứng minh; tránh lộ số điện thoại, địa chỉ đầy đủ hoặc dữ liệu người khác nếu không cần thiết.
- Với mã dùng một lần, lưu kết quả xác minh và tham chiếu giao dịch phù hợp; không đưa mã bí mật vào ảnh, ghi chú hoặc bảng kê xuất ra.
- Với chữ ký, chỉ cho vai trò cần thiết truy cập; chữ ký phải liên kết đúng nội dung đã xác nhận. Một hình ảnh chữ ký đứng riêng không tự chứng minh toàn bộ nghĩa vụ giao nhận.
- Phân quyền theo công việc: nhân viên giao xử lý nhiệm vụ được giao, kho xem bàn giao liên quan, bộ phận khiếu nại xem hồ sơ theo thẩm quyền. Không phát tán toàn bộ ảnh và thông tin người nhận cho mọi người dùng vận đơn.
- Chốt thời hạn lưu, điều kiện hạn chế xóa khi đang giải quyết khiếu nại, cách hết hạn dữ liệu và ai có quyền thực hiện. Không đặt thời hạn tùy ý trong đặc tả khi chưa có căn cứ của doanh nghiệp.
- Giữ lịch sử điều chỉnh: ai sửa, sửa nội dung gì, vì sao, lúc nào và bản ghi gốc liên quan. Điều chỉnh hợp lệ không đồng nghĩa được xóa dấu vết cũ.

Cơ chế kiểm tra tệp có bị thay đổi giúp bảo vệ tính toàn vẹn sau khi ghi nhận, nhưng không chứng minh cảnh trong ảnh là sự thật hoặc người ký có thẩm quyền. BA cần tránh mô tả một biện pháp kỹ thuật như bảo đảm tuyệt đối cho toàn bộ bằng chứng.

## 11. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí dưới đây tập trung vào kết quả quan sát được. Khi áp dụng, thay tên trạng thái và yêu cầu bằng chứng bằng quy tắc đã được doanh nghiệp thống nhất.

| Tình huống | Dữ kiện và thao tác | Kết quả cần nghiệm thu |
|---|---|---|
| Lấy đủ | Nhiệm vụ có hai kiện; người lấy thực nhận và xác nhận đủ đúng hai mã | Hai kiện được ghi đã lấy; phạm vi bằng chứng không chứa kiện khác; nhiệm vụ được chốt đủ |
| Lấy một phần | Dự kiến ba kiện, thực nhận hai; dịch vụ cho phép lấy một phần | Chỉ hai kiện chuyển trạng thái; kiện còn lại có lý do và bước tiếp theo; không hiển thị vận đơn đã nhận đủ |
| Quét trùng tại kho | Cùng kiện được quét hai lần trong một phiên nhận | Tổng thực nhận tăng một; thao tác thứ hai được nhận diện; không sinh hai lần chuyển trách nhiệm |
| Nhận sai kiện | Dự kiến A, B, C; thực nhận A, B, X | Hiện thiếu C và thừa X riêng; không báo đủ chỉ vì tổng số bằng ba |
| Sai phiên bàn giao | Quét đúng mã kiện nhưng vào phiên không chứa kiện đó | Không âm thầm nhập vào phiên; cảnh báo hoặc tiếp nhận ngoại lệ theo quyền, có dấu vết |
| Chưa đủ ảnh bắt buộc | Xác nhận đã đồng bộ nhưng tệp ảnh bắt buộc chưa có | Hiện chờ bằng chứng hoặc ngoại lệ; không coi tham chiếu rỗng là ảnh hợp lệ |
| Đồng bộ lại | Thiết bị gửi cùng `eventId` sau khi mất phản hồi | Trả lại kết quả đã xử lý; không cộng thêm kiện, lần giao hoặc tiền thu |
| Sự kiện đến muộn | Mốc nhận kho đến sau mốc giao đã được chấp nhận | Bổ sung lịch sử đúng cách; không kéo trạng thái hiện tại lùi về kho chỉ vì bản ghi đến sau |
| Giao một phần có COD | Kiện A được nhận, B từ chối; khoản thu được duyệt cho A là 300.000 đồng | Bằng chứng chấp nhận và tiền thu gắn đúng A; B chưa giao; không ghi thiếu 200.000 đồng như tiền đã thu |
| Lệch khoản thu thực tế | Khoản phải thu cho phần nhận là 300.000 đồng, ghi thực thu 280.000 đồng | Hiện lệch 20.000 đồng; không tự đổi nghĩa vụ còn 280.000 đồng; lưu sự thật giao nhận và mở ngoại lệ theo thẩm quyền |
| Nộp COD chưa đủ | Đã ghi nhận thu 300.000 đồng, bảng kê nộp mới xác nhận 280.000 đồng | Chênh lệch nộp 20.000 đồng gắn với bảng kê; không sửa khoản người nhận đã trả hoặc xóa bằng chứng giao |
| Nhận thay không hợp lệ | Người có mặt không đáp ứng điều kiện nhận thay | Không chốt giao thành công bằng tên tự nhập; có kết quả chưa giao hoặc chờ xác minh theo quy trình |
| Sửa sai sau chốt | Nhân viên phát hiện chọn nhầm kết quả của một kiện | Chỉ vai trò có quyền thực hiện điều chỉnh; giữ bản gốc, lý do và liên kết kết quả thay thế |

Cần nghiệm thu cả khả năng người dùng hiểu trạng thái. Ví dụ, người điều phối phải phân biệt được “tài xế đã lưu ngoại tuyến” với “doanh nghiệp đã chấp nhận giao thành công”; bộ phận đối soát phải phân biệt tiền chưa thu với tiền đã thu nhưng chưa nộp.

## 12. Sản phẩm mẫu: bộ quy tắc và kết quả giao nhận đầu-cuối

### Bối cảnh và dữ kiện đầu vào

Một vận đơn có hai kiện `K-501-A`, `K-501-B`. Dịch vụ cho phép giao một phần theo kiện, không mở kiện. Nghĩa vụ COD đã được duyệt: A là 450.000 đồng, B là 150.000 đồng, không có phí khác.

1. Người lấy đã nhận đủ hai kiện còn nguyên bao bì, có xác nhận người gửi.
2. Phiên nhận tại kho phát dự kiến hai kiện. Người nhận quét A hai lần và B một lần, rồi xác nhận đã nhận đủ.
3. Ở lần giao đầu, người nhận hợp lệ chỉ chấp nhận A, từ chối B. Nhân viên thu tiền mặt 450.000 đồng. Bằng chứng được lưu ngoại tuyến và đồng bộ sau.
4. Do ứng dụng chưa nhận phản hồi, cùng sự kiện giao A được gửi lại một lần nữa.
5. Bảng kê nộp COD cuối ca mới xác nhận nhân viên nộp 400.000 đồng cho khoản thu của A.

Các câu hỏi cần giải quyết trong sản phẩm mẫu:

1. Mỗi mốc cần liên kết bằng chứng với đối tượng nào?
2. Kho phát đã nhận mấy kiện? Có được đếm ba lần quét thành ba kiện không?
3. Trạng thái của hai kiện và kết quả tổng hợp của vận đơn sau lần giao đầu là gì?
4. Có bao nhiêu tiền chưa thu vì chưa giao B, và bao nhiêu tiền đã thu nhưng chưa được xác nhận nộp?
5. Gửi lại sự kiện giao A có được tạo thêm 450.000 đồng tiền thu không?

### Sản phẩm đầu ra: bảng quyết định dùng để nghiệm thu

Để nối các mốc trong cùng hồ sơ, quy ước thêm các mã minh họa: vận đơn `VD-501`, nhiệm vụ lấy `LH-501`, phiên nhận kho `BG-501`, lần giao `LG-501-01`, sự kiện giao A `EV-501-A`, bản ghi thu `TH-501-A` và bảng kê nộp `BK-501`. Đây là nhãn cho đúng tình huống trên, không bổ sung một lô hàng khác. Không có dữ kiện về quãng đường hoặc lần bàn giao khác nên sản phẩm không suy diễn thêm các mốc đó.

| Quy tắc | Điều kiện và bằng chứng cần kiểm tra | Kết quả đầu ra của tình huống |
|---|---|---|
| R1 — Chốt lấy hàng | `LH-501` liên kết `VD-501`, đúng hai mã A/B; người lấy thực nhận, xác nhận người gửi khớp phạm vi; chỉ quan sát ngoài bao bì | A và B đã lấy, 2/2 kiện; không kết luận đủ sản phẩm bên trong |
| R2 — Chốt nhận kho | `BG-501` có danh sách dự kiến A/B, nhật ký A, A, B và xác nhận bên nhận | Thực nhận duy nhất là A/B, 2/2 kiện; lần quét A thứ hai không tạo thêm kiện hoặc lần chuyển trách nhiệm |
| R3 — Lưu kết quả lần giao | `LG-501-01` liên kết người giao được phân công, người nhận hợp lệ, xác nhận nhận A và từ chối B; `EV-501-A` lưu ngoại tuyến | Ghi nhận cục bộ A được nhận, B từ chối; chưa công bố kết quả được hệ thống chấp nhận chỉ vì đã lưu trên thiết bị |
| R4 — Chấp nhận bằng chứng | Đồng bộ đủ xác nhận và tài liệu bắt buộc theo dịch vụ, kiểm tra hợp lệ phạm vi A/B và chuỗi mốc | A đã giao; B chưa giao, có lý do từ chối và chuyển điều phối quyết định giao lại hoặc hoàn theo quy tắc; `VD-501` giao một phần |
| R5 — Ghi thu và chống lặp | `TH-501-A` liên kết A, `LG-501-01`, `EV-501-A`; thực thu tiền mặt 450.000 đồng, đúng nghĩa vụ của A | Ghi đúng một khoản thu 450.000 đồng; gửi lại cùng `EV-501-A` chỉ trả kết quả cũ, không tăng thành 900.000 đồng |
| R6 — Đối soát nộp | `BK-501` đối chiếu đúng khoản `TH-501-A`; số đã xác nhận nộp là 400.000 đồng | Mở lệch nộp 50.000 đồng; giữ nguyên đã thu 450.000 đồng, không đổi trạng thái A thành chưa giao |

### Kết quả giải thích cho năm câu hỏi của sản phẩm mẫu

1. **Phạm vi liên kết:** bằng chứng lấy gắn với nhiệm vụ lấy và cả A, B; chỉ xác nhận tình trạng bên ngoài nếu không đồng kiểm bên trong. Bàn giao kho gắn phiên `BG-501` và hai mã kiện; giao nhận gắn `LG-501-01`, xác nhận nhận A/từ chối B; thu tiền gắn A và bản ghi `TH-501-A`; nộp tiền gắn `BK-501` đối chiếu khoản thu đó.
2. **Số kiện kho nhận:** kho nhận hai kiện duy nhất. Lần quét A thứ hai không tạo thêm một kiện hoặc một lần tiếp nhận. Phiên bàn giao phải có xác nhận từ phía nhận vì nhật ký quét riêng lẻ chưa chứng minh đã tiếp quản.
3. **Kết quả giao:** sau khi bộ bằng chứng ngoại tuyến được đồng bộ và chấp nhận, A đã giao; B chưa giao và có kết quả từ chối trong lần giao đó. Vận đơn có kết quả giao một phần, chưa hoàn tất giao cả hai kiện vì B chưa được chấp nhận.
4. **Phân loại tiền:** phần 150.000 đồng của B chưa thu vì B chưa được nhận. Đó không phải khoản nhân viên đã thu rồi còn phải nộp. Với A, đã ghi nhận thu 450.000 đồng nhưng chỉ xác nhận nộp 400.000 đồng, nên chênh lệch nộp là **50.000 đồng**.
5. **Gửi lại sự kiện:** gửi lại cùng sự kiện chỉ nhận lại kết quả xử lý, không sinh khoản thu thứ hai. Hồ sơ thu A vẫn là 450.000 đồng, không phải 900.000 đồng, vì đây là cùng một lần thu nghiệp vụ.

Bằng chứng giao A, bản ghi thu tiền và bảng kê nộp tiền phải liên kết được để giải thích chênh lệch, nhưng không gộp ba nghiệp vụ thành một trạng thái duy nhất.

### Ba quyết định thiết kế và nhánh ngoại lệ

1. **Khóa phạm vi tại lúc xác nhận:** mỗi xác nhận giữ danh sách kiện và phiên bản tương ứng. Nhờ vậy chữ ký nhận A không bị mở rộng thành nhận cả A/B khi danh sách được chỉnh sau đó.
2. **Chốt ở cấp kiện, tổng hợp lên vận đơn:** A đã giao nhưng B còn mở, nên vận đơn chỉ được kết luận giao một phần. Thiết kế này giữ được công việc cần điều phối cho B thay vì làm mất kiện chưa giao khỏi danh sách xử lý.
3. **Tách ba sổ nghiệp vụ có liên kết:** kết quả giao, bản ghi thu và bảng kê nộp được đối chiếu qua mã tham chiếu, không dùng chung một ô “hoàn tất”. Vì thế 150.000 đồng chưa thu của B không bị cộng vào 50.000 đồng lệch nộp của A.

**Nhánh ngoại lệ:** nếu `EV-501-A` đã đồng bộ nhưng tệp bằng chứng bắt buộc chưa tải xong, giữ hồ sơ ở trạng thái chờ kiểm tra bằng chứng, hiển thị sự thật nhân viên đã khai báo giao A và thu 450.000 đồng; không chốt hợp lệ hoặc tạo thêm khoản thu khi gửi lại. Khi tệp hợp lệ đến và các điều kiện khác đạt, đánh giá lại cùng hồ sơ; nếu tệp không thể phục hồi, chuyển xác minh theo quyền, không tạo ảnh thay thế hay ký lùi ngày. Việc thực nhận tiền phải được đưa vào đối soát ngay cả khi kết quả giao đang chờ xác minh.

Các tiêu chí Given–When–Then cho hồ sơ mẫu:

- **AC1:** Given `BG-501` dự kiến A/B và có ba lần quét A, A, B; When bên nhận xác nhận đúng danh sách; Then ghi nhận 2/2 kiện và không phát sinh lần tiếp quản thứ hai cho A.
- **AC2:** Given dịch vụ cho giao một phần và bộ bằng chứng hợp lệ chỉ xác nhận nhận A; When hệ thống chấp nhận `LG-501-01`; Then A đã giao, B chưa giao có lý do từ chối, vận đơn giao một phần và khoản phải thu của phạm vi được nhận là 450.000 đồng.
- **AC3:** Given `EV-501-A` đã được xử lý; When thiết bị gửi lại đúng sự kiện đó; Then trả cùng kết quả, tổng thu A vẫn là 450.000 đồng và không thêm lần giao.
- **AC4:** Given khoản thu A là 450.000 đồng và `BK-501` xác nhận nộp 400.000 đồng; When đối soát; Then tạo ngoại lệ lệch nộp 50.000 đồng, không sửa khoản đã thu hoặc bằng chứng giao A.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Có một ảnh tại địa chỉ là chốt cả vận đơn đã giao | Nhầm tài liệu hỗ trợ với xác nhận; không biết người nhận chấp nhận kiện nào | Sai: ảnh A → cả A/B đã giao. Đúng: kiểm tra lần giao, người nhận và phạm vi xác nhận; chỉ A đủ điều kiện mới được chốt |
| 2 | Quét A hai lần rồi báo đã nhận hai kiện | Đếm số dòng thao tác thay vì mã kiện duy nhất trong phiên; che khuất kiện B còn thiếu | Đối chiếu tập mã dự kiến/thực nhận; giữ log A, A nhưng tổng thực nhận A là một, B vẫn thiếu |
| 3 | Đủ tổng số nên dùng X bù cho C | Không đối chiếu định danh; hàng thực tế và trách nhiệm trên hệ thống lệch nhau | Dự kiến A/B/C, nhận A/B/X → xác nhận A/B, mở thiếu C và thừa X riêng theo quyền tiếp nhận ngoại lệ |
| 4 | Sự kiện nhận kho đến sau ghi đè trạng thái đã giao | Áp dụng thứ tự máy chủ nhận thay cho thứ tự nghiệp vụ; đưa kiện đã giao về danh sách tồn kho | Giữ cả thời điểm xảy ra/tiếp nhận, kiểm tra liên kết mốc; bổ sung lịch sử hợp lệ nhưng không lùi trạng thái giao đã được chấp nhận |
| 5 | Ngoại tuyến hiện “giao thành công” ngay khi lưu mã ảnh | Nhầm đã lưu cục bộ với đã kiểm tra đủ bằng chứng; tệp bắt buộc có thể chưa tồn tại ở hệ thống | Tách đã lưu thiết bị, đã đồng bộ, chờ kiểm tra và đã chấp nhận; chỉ chốt khi đủ tệp bắt buộc hoặc ngoại lệ được duyệt |
| 6 | Gộp tiền chưa thu vì chưa giao với tiền đã thu nhưng chưa nộp | Dùng một số dư COD chung; quy sai nghĩa vụ cho người giao hoặc sửa sai kết quả nhận hàng | Đối chiếu riêng nghĩa vụ phần đã nhận, thực thu và nộp được xác nhận; ví dụ A thu 450.000, nộp 400.000 → lệch nộp 50.000; B chưa giao 150.000 theo dõi riêng |
| 7 | Sửa đè kết quả sau chốt hoặc tái dùng chữ ký từ lần trước | Làm mất phạm vi xác nhận gốc và khả năng giải thích tranh chấp | Điều chỉnh bằng bản ghi liên kết bản gốc, lý do và người có quyền; một lần giao mới phải có xác nhận đúng phạm vi mới |
| 8 | Đưa ảnh giấy tờ, mã xác thực hoặc toàn bộ nhãn nhận hàng vào báo cáo rộng | Thu thừa và mở quá quyền; người không cần biết có thể xem dữ liệu người nhận | Chỉ giữ bằng chứng cần thiết đã được phép, che phần không phục vụ mục đích, lưu tham chiếu có kiểm soát; mã bí mật không xuất vào ghi chú/bảng kê |

## Bài thực hành

Các bài độc lập; chỉ dùng dữ kiện trong từng bài, không cộng dồn tiền hay kiện giữa các bài. Tên trạng thái là nhãn minh họa để diễn đạt kết quả nghiệp vụ.

1. **Chốt lấy một phần.** Nhiệm vụ `LH-610` dự kiến `K-610-A` và `K-610-B`. Dịch vụ cho lấy một phần theo kiện, không mở kiện. Người lấy được phân công thực nhận A còn nguyên bao bì, người gửi xác nhận chỉ bàn giao A; B chưa đóng gói, hẹn điều phối xử lý tiếp. Nhật ký A được quét một lần, không có dữ kiện kiểm hàng bên trong. **Đầu ra:** lập bảng kết quả cho A/B và nhiệm vụ lấy, nêu tối thiểu sáu thành phần bằng chứng cần lưu, rồi viết một tiêu chí Given–When–Then chống chốt đủ hai kiện.
2. **Nhận kho có trùng và sai mã.** Phiên `BG-620` dự kiến A/B/C; log của bên nhận theo thứ tự A, A, B, X. Tất cả mã đọc được, nhưng X không thuộc danh sách. Quy trình cho xác nhận A/B; X được giữ an toàn bằng hồ sơ tiếp nhận ngoại lệ riêng, không sửa danh sách đã chốt; C chưa tìm thấy. **Đầu ra:** liệt kê tập mã dự kiến, mã quét duy nhất, phần đúng, thiếu, thừa; tính số kiện xác nhận thuộc phiên, số kiện thực thấy; viết hai tiêu chí nghiệm thu về quét lặp và X.
3. **Ngoại tuyến và dữ liệu sai thứ tự.** Kiện `K-630` có nhiệm vụ giao `LG-630-01` hợp lệ, người nhận được phép và không có COD. Quy tắc bắt buộc có xác nhận nhận tại kho phát, xác nhận nhận hàng hợp lệ và ảnh kiện tải đầy đủ trước khi chấp nhận giao; không có ngoại lệ được duyệt. Mốc kho `E-K` xảy ra lúc 08:00; giao `E-G` xảy ra lúc 09:00 cùng ngày và được lưu ngoại tuyến. Đồng hồ thiết bị đã được kiểm tra là đáng tin cậy. Thứ tự máy chủ tiếp nhận: (a) 09:10 nhận `E-G` có xác nhận hợp lệ nhưng thiếu tệp ảnh; (b) 09:11 nhận lại cùng `E-G`; (c) 09:12 nhận đủ ảnh hợp lệ; (d) 09:14 nhận `E-K` hợp lệ. **Đầu ra:** xác định kết quả kiểm tra sau mỗi bước a–d, số sự kiện giao nghiệp vụ, cách giữ hai thời điểm và cách hiển thị mốc kho đến muộn mà không làm lùi trạng thái.
4. **Thiết kế đối soát giao một phần.** Vận đơn `VD-640` có A/B, cho giao một phần theo kiện, không mở kiện và không có phí khác. Nghĩa vụ đã duyệt là A = 360.000 đồng, B = 240.000 đồng. Ở `LG-640-01`, bằng chứng hợp lệ xác nhận người nhận chấp nhận A, từ chối B; nhân viên khai và xác nhận thực thu tiền mặt 350.000 đồng. Bảng kê `BK-640` xác nhận nộp 340.000 đồng cho đúng khoản thu này. Quy tắc cho ghi sự thật giao nhận nhưng không đóng nhiệm vụ hoàn tất hợp lệ khi còn lệch tiền chưa được giải quyết; không có phê duyệt giảm nghĩa vụ hay xóa lệch. **Đầu ra:** tính riêng tiền chưa thu của B, lệch thu của A và lệch nộp; đề xuất kết quả từng kiện/nhiệm vụ; viết ba tiêu chí Given–When–Then và nêu cách điều chỉnh nếu phát hiện khai nhầm mà không sửa đè dữ liệu gốc.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** A đã lấy, B chưa lấy với lý do chưa sẵn sàng; `LH-610` lấy một phần 1/2 kiện. Bộ bằng chứng gồm: mã nhiệm vụ và vận đơn liên quan; danh sách dự kiến/thực nhận; người lấy được phân công; người gửi xác nhận; thời điểm và điểm lấy; tình trạng bao bì A; phạm vi xác nhận chỉ A; lý do và người tiếp nhận xử lý B. Không khẳng định đủ hàng bên trong vì không đồng kiểm. Given dự kiến A/B nhưng xác nhận chỉ A và cho lấy một phần; When chốt lấy; Then chỉ A chuyển đã lấy, B còn mở và nhiệm vụ không được hiển thị đã lấy đủ. Phạm vi thực nhận, không phải tổng dự kiến, quyết định kết quả.
2. **Bài 2:** Dự kiến `{A,B,C}`, quét duy nhất `{A,B,X}`, đúng `{A,B}`, thiếu `{C}`, thừa `{X}`. Có ba kiện khác nhau thực thấy nhưng chỉ hai kiện được xác nhận thuộc phạm vi `BG-620`; A quét lần hai không làm tăng bất kỳ số đếm kiện duy nhất nào. Given A đã quét trong phiên; When quét lại A; Then số kiện thuộc phiên không tăng và vẫn giữ dấu vết thao tác. Given X ngoài danh sách; When tiếp nhận để bảo quản; Then tạo hồ sơ ngoại lệ cho X, không báo C đã nhận và không báo phiên đủ 3/3. Tổng số bằng nhau không thay thế đối chiếu mã.
3. **Bài 3:** (a) Lưu `E-G`, chờ bằng chứng và mốc kho, chưa chấp nhận giao. (b) Trả cùng kết quả, vẫn chờ; có một sự kiện giao nghiệp vụ, không thêm lần giao. (c) Đánh dấu ảnh đã đủ nhưng vẫn chờ `E-K`. (d) Kiểm tra chuỗi 08:00 nhận kho → 09:00 giao hợp lệ, chấp nhận giao sau khi đủ mọi điều kiện. Giữ `occurredAt` lần lượt 08:00/09:00 và `receivedAt` lần đầu 09:14/09:10 cho kho/giao, đồng thời có log gửi lại 09:11. Lịch sử thể hiện mốc kho xảy ra trước nhưng đồng bộ muộn, trạng thái hiện tại sau đánh giá là đã giao. Nếu sau này nhận lại `E-K`, không kéo kiện về kho; đến muộn không đồng nghĩa diễn ra muộn.
4. **Bài 4:** B chưa giao nên 240.000 đồng là nghĩa vụ chưa thu gắn B, không phải tiền đã nằm ở nhân viên. A thiếu thu `360.000 − 350.000 = 10.000` đồng; khoản đã thu thiếu nộp `350.000 − 340.000 = 10.000` đồng. Hai khoản lệch phải được theo dõi riêng, không ghi tất cả thành thiếu nộp 20.000 đồng. Ghi A đã được nhận, B từ chối/chưa giao, vận đơn giao một phần; nhiệm vụ chưa hoàn tất hợp lệ do ngoại lệ tiền còn mở. AC1: Given chấp nhận A/từ chối B hợp lệ; When ghi kết quả; Then chỉ A được ghi nhận đã giao và giữ bước xử lý cho B. AC2: Given nghĩa vụ A 360.000 nhưng thực thu 350.000; When đối chiếu thu; Then giữ nguyên hai số và mở lệch thu 10.000, không tự giảm nghĩa vụ. AC3: Given thực thu 350.000 và bảng kê nộp 340.000; When đối soát nộp; Then mở lệch nộp 10.000 và chặn đóng hợp lệ theo quy tắc, không đảo kết quả A. Nếu khai nhầm, người có quyền tạo bản điều chỉnh gắn bản gốc, lý do, bằng chứng bổ sung và phê duyệt cần thiết; hệ thống đánh giá lại số dư có lịch sử, không dùng việc sửa số để che ngoại lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một xác nhận ở cấp vận đơn vẫn cần danh sách mã kiện và phạm vi lần giao?
2. Quét nhãn tại kho khác gì với xác nhận tiếp quản của bên nhận?
3. Khi nào một ảnh rõ nét vẫn không đủ để chốt giao thành công?
4. Vì sao không thể chống trùng mọi sự kiện chỉ bằng mã kiện?
5. Vì sao tệp ảnh có kiểm tra tính toàn vẹn vẫn không chứng minh người ký có quyền nhận hàng?
6. Trường “đã nhận đủ” cần được làm rõ thế nào khi không được mở kiện?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Vận đơn có thể có nhiều kiện và nhiều lần giao. Danh sách mã kiện gắn lần giao giới hạn đúng phần người nhận chấp nhận, nhờ đó không suy từ một kiện sang cả vận đơn hoặc tái dùng xác nhận cho lần khác.
2. **Câu 2:** Quét là ghi nhận thao tác với mã trong một ngữ cảnh; có thể quét nhầm, quét trùng hoặc chưa kiểm nhận. Tiếp quản cần đúng phiên, đúng kiện, kết quả đối chiếu và xác nhận bên nhận theo quy trình, nên quét đơn lẻ chưa đủ chuyển trách nhiệm.
3. **Câu 3:** Ảnh có thể chỉ chứng minh hàng có mặt tại địa điểm, nhưng thiếu người nhận hợp lệ, phạm vi nhận hoặc chỉ dẫn cho phép để hàng. Chỉ chốt khi bộ bằng chứng đáp ứng mô hình dịch vụ và điều kiện của đúng lần giao, không căn cứ vào độ rõ của ảnh.
4. **Câu 4:** Một kiện có nhiều lần bàn giao và lần giao hợp lệ. Chống trùng chỉ bằng mã kiện sẽ loại cả sự kiện thật ở chặng sau; phải phân biệt gửi lại cùng mã sự kiện với thao tác mới trong phạm vi phiên/lần giao cụ thể.
5. **Câu 5:** Tính toàn vẹn giúp phát hiện tệp thay đổi sau khi ghi nhận, không xác minh nội dung lúc chụp hay tư cách người ký. Quyền nhận phải được kiểm chứng theo cơ chế được phép và liên kết với phạm vi xác nhận.
6. **Câu 6:** Phải ghi rõ “đủ số kiện theo danh sách”, kèm số lượng, mã kiện và tình trạng ngoài bao bì. Không tuyên bố đủ sản phẩm bên trong khi không có bước đồng kiểm hợp lệ, vì dữ kiện khai báo và dữ kiện thực quan sát có giá trị khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bằng chứng liên kết đúng mốc, mã sự kiện, mã kiện và nhiệm vụ/phiên/lần giao tương ứng; không dùng mỗi mã vận đơn để đại diện mọi phạm vi.
- [ ] Trường xác nhận thể hiện bên giao, bên nhận có quyền và danh sách kiện được chấp nhận; chỉ người giao thao tác chưa đủ để chốt tiếp quản.
- [ ] Kết quả quan sát ngoài bao bì được tách khỏi số lượng hàng bên trong do người gửi khai báo hoặc đồng kiểm.
- [ ] Đối chiếu thiếu/thừa theo tập mã kiện, không cho kiện ngoài danh sách bù kiện thiếu dù tổng số bằng nhau.
- [ ] Kiểm thử gửi lại cùng mã sự kiện và quét lặp trong phiên đều không tăng số kiện, lần chuyển trách nhiệm hoặc tiền thu.
- [ ] Quy tắc giao/lấy một phần xác định phần được tách và nghĩa vụ COD được duyệt; vận đơn còn kiện chưa giao không bị chốt giao đủ.
- [ ] Ngoại tuyến hiển thị riêng đã lưu thiết bị, đã đồng bộ, chờ kiểm tra và đã chấp nhận; ảnh bắt buộc chưa tải xong không được xem là đã đủ.
- [ ] Thử mốc đến muộn với cả thời điểm xảy ra và tiếp nhận; mốc lịch sử hợp lệ không ghi đè làm lùi trạng thái hiện tại đã được chấp nhận.
- [ ] Báo cáo tách được tiền phải thu của phần được nhận, thực thu và nộp đã xác nhận; lệch thu và lệch nộp có tham chiếu, người xử lý riêng.
- [ ] Điều chỉnh sau chốt yêu cầu quyền, lý do, liên kết bản gốc và phê duyệt cần thiết; không xóa lịch sử hoặc tái dùng xác nhận khác phạm vi.
- [ ] Tệp bằng chứng và bản xuất chỉ cung cấp dữ liệu cần thiết cho đúng người được phép; không lộ mã xác thực, thông tin thanh toán bí mật hoặc giấy tờ không cần thiết.
- [ ] Chính sách lưu, hết hạn và bảo toàn hồ sơ đang có tranh chấp được xác nhận với đơn vị có thẩm quyền; không tự đặt thời hạn trong đặc tả.

## Kết luận

Bộ bằng chứng tốt không đơn thuần là ảnh cộng chữ ký. Ở mỗi mốc, nó phải xác định đúng đối tượng, đúng phạm vi thực nhận, đúng các bên và đúng sự kiện. Lấy hàng chứng minh hàng đã vào sự quản lý của bên vận chuyển; bàn giao nội bộ chứng minh phần nào đã được bên nhận tiếp quản; giao thành công chứng minh phần nào đã được người nhận hợp lệ chấp nhận.

Khi các bằng chứng được liên kết với nhật ký quét mã, lần giao và hồ sơ COD, BA mới có cơ sở thiết kế quy tắc chuyển trạng thái, xử lý giao một phần, chống đếm trùng, tiếp nhận dữ liệu ngoại tuyến và đối soát lệch tiền mà không làm sai sự thật vận hành.

## Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình chia sẻ sự kiện truy xuất, ngữ cảnh thời gian, địa điểm và đối tượng; dùng để rà cách liên kết sự kiện với kiện và chuỗi bàn giao, không xem sự kiện tự động thay thế xác nhận nhận hàng.
- [UN/CEFACT — UNECE](https://unece.org/trade/uncefact): Tra cứu chuẩn và mô hình dữ liệu tham chiếu vận tải đa phương thức, đối tượng lô hàng, kiện và các bên; hỗ trợ thống nhất thuật ngữ chứng từ giao nhận giữa các bên vận hành.
- [UNCITRAL — Electronic Commerce](https://uncitral.un.org/en/texts/ecommerce): Tra cứu Luật mẫu về thương mại điện tử và chữ ký điện tử để phân tích thông điệp dữ liệu, tính toàn vẹn và sự xác nhận; không suy ra mọi chữ ký/ảnh đều có cùng giá trị trong mọi dịch vụ.

Các nguồn trên phục vụ đối chiếu cấu trúc và nguyên tắc. Quy định pháp lý áp dụng, cơ chế xác nhận, quyền nhận thay và thời hạn lưu phải được người có thẩm quyền xác minh cho doanh nghiệp cụ thể trước khi triển khai.
