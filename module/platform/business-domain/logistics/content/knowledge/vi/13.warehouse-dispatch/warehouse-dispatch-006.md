# Ghi nhận hàng bị từ chối nhận tại cửa xuất

> **Trọng tâm bài học:** Ghi nhận đúng kiện bị từ chối trong từng lần đề nghị bàn giao tại cửa xuất, cùng lý do, bằng chứng và người xử lý tiếp. **Nguyên tắc cốt lõi:** Từ chối không tự chứng minh hàng còn ở kho, không xóa một tiếp nhận đã xác nhận và không tạo kết quả giao khách hay thu COD.

## Mục tiêu học tập

- Phân biệt từ chối nhận tại kho với giao khách không thành công và hàng hoàn về kho.
- Xác định đối tượng, thời điểm và bằng chứng cần có để ghi nhận một lần từ chối.
- Tách kết quả bàn giao theo từng kiện khi một bảng kê chỉ được nhận một phần.
- Thiết kế quy tắc xử lý quét trùng, cập nhật sai thứ tự, mất kết nối và bất đồng về người giữ hàng.
- Viết tiêu chí nghiệm thu giữ nhất quán trạng thái hàng, trách nhiệm, bảng kê và COD.

## 1. Bài toán tại điểm bàn giao

Một kiện đã được nhặt, đóng gói, dán nhãn và đưa ra cửa xuất chưa có nghĩa là đơn vị vận chuyển đã nhận kiện đó. Tại cửa xuất, tài xế hoặc nhân viên nhận hàng có thể không đồng ý tiếp nhận vì nhãn không đọc được, thông tin không khớp bảng kê, bao bì có dấu hiệu bất thường hoặc chuyến nhận không còn khả năng tiếp nhận. Nếu kho chỉ có nút “xuất toàn bộ”, một lần từ chối riêng lẻ dễ biến thành sai lệch tồn kho, sai trạng thái vận chuyển và tranh chấp trách nhiệm.

Mục tiêu của nghiệp vụ này là lưu được **kiện nào bị từ chối, trong lần bàn giao nào, ai từ chối, với lý do và bằng chứng gì, kiện thực tế đang ở đâu và ai chịu trách nhiệm xử lý tiếp**. Kết quả không chỉ là một mã lỗi. Nó phải đủ để kho giữ đúng hàng, vận tải nhận đúng hàng và bộ phận chăm sóc khách hàng trả lời đúng tình trạng.

Bài học tập trung vào hàng hóa thông thường, không nguy hiểm. Các quy tắc, thời hạn, tên trạng thái và dữ liệu ví dụ dưới đây thuộc một doanh nghiệp giả định. Chúng là phương án nghiệp vụ để phân tích và nghiệm thu, không phải nghĩa vụ pháp luật hay chuẩn bắt buộc cho mọi đơn vị logistics.

## 2. Từ chối đối tượng nào, ở công đoạn nào?

### 2.1. Bốn đối tượng không được dùng thay cho nhau

| Đối tượng | Ý nghĩa trong bài | Ví dụ | Điều không được suy diễn |
|---|---|---|---|
| Đơn hàng | Cam kết thương mại với người mua, gồm một hoặc nhiều dòng hàng | `DH410` có ba kiện | Một kiện bị từ chối không tự hủy cả đơn |
| Kiện hàng | Đơn vị vật lý có mã để kiểm đếm và bàn giao | `K410-C` | Một kiện không đồng nghĩa toàn bộ vận đơn |
| Vận đơn | Hồ sơ tổ chức vận chuyển, liên kết các kiện theo cách doanh nghiệp cho phép | `VD410` gồm `K410-A/B/C` | Trạng thái tổng hợp không thay thế kết quả từng kiện |
| Lần giao cho khách | Một lần thực hiện giao tại địa chỉ nhận | `LG-410-A-01` | Từ chối tại cửa kho không phải một lần giao khách thất bại |

Ngoài ra cần có **lần đề nghị bàn giao tại cửa xuất**, ví dụ `BG-D01`. Đây là một lần kho đưa một tập kiện cho một bên vận chuyển tiếp nhận. Nó khác chuyến xe, khác bảng kê và khác lần giao khách. Một chuyến có thể nhận bổ sung qua nhiều lần bàn giao; một kiện bị từ chối có thể xuất hiện trong lần đề nghị sau, với liên kết đến lần trước.

Nếu hệ thống chỉ quản lý vận đơn mà không định danh kiện, phải làm rõ mức chi tiết thực tế. Không thể nghiệm thu “nhận hai trong ba kiện” một cách đáng tin chỉ bằng cách đổi một trạng thái chung của vận đơn. Cần bổ sung định danh kiện hoặc chấp nhận rõ hạn chế, không giả vờ rằng dữ liệu đang có đủ độ chi tiết.

### 2.2. Ba tình huống nhìn giống nhau nhưng khác nghiệp vụ

| Tình huống | Điểm xảy ra | Kết quả cần ghi |
|---|---|---|
| Bên vận chuyển từ chối nhận kiện | Cửa xuất, trước khi việc tiếp nhận kiện đó được xác nhận | Kết quả đề nghị bàn giao bị từ chối; xác định lại người giữ và vị trí thực tế |
| Người nhận không nhận hàng | Công đoạn giao cuối sau khi bên vận chuyển đã nhận | Kết quả của lần giao khách; tiếp tục xử lý giao lại hoặc hoàn theo quy tắc riêng |
| Bên vận chuyển trả lại kiện đã nhận | Sau một bàn giao đã được xác nhận | Một nghiệp vụ trả/bàn giao ngược mới; không xóa lịch sử tiếp nhận ban đầu |

**Tín hiệu “đã quét”, “đã chất lên xe” và “đã được chấp nhận bàn giao” không mặc nhiên đồng nghĩa.** Doanh nghiệp phải định nghĩa dấu mốc xác nhận tiếp nhận, người có quyền xác nhận và bằng chứng phù hợp trong thỏa thuận vận hành. Dù hồ sơ chưa đủ để chốt trách nhiệm, hệ thống vẫn phải phản ánh trung thực việc kiện đang ở đâu và ai thực tế đang giữ.

Ví dụ, tài xế đã đưa kiện vào xe rồi thông báo từ chối không có nghĩa hệ thống được ghi ngay “kiện còn tại kho”. Phải xác minh kiện đã được dỡ và bàn giao lại hay chưa. Nếu chưa xác định được, mở vụ việc chờ xác minh, chỉ định người theo dõi và chặn những thao tác đòi hỏi đã biết chắc người giữ kiện.

## 3. Kết quả đầu ra phải phục vụ ai?

| Vai trò | Cần biết | Quyền quyết định cần làm rõ |
|---|---|---|
| Nhân viên cửa xuất | Kiện nào chưa được nhận, đặt ở đâu | Ghi nhận sự kiện và quan sát thực tế trong phạm vi được giao |
| Đại diện bên vận chuyển | Danh sách thực nhận và lý do từ chối | Xác nhận tiếp nhận hoặc từ chối theo phân quyền của bên vận chuyển |
| Điều phối kho | Kiện chờ xử lý thuộc người nào | Chỉ định khu giữ, người xử lý và phương án đề nghị tiếp theo |
| Quản lý ca | Vụ việc chưa thống nhất hoặc quá thời hạn | Duyệt ngoại lệ, điều chỉnh có lý do; không tự thay bên kia xác nhận |
| Bộ phận vận tải | Số kiện thực nhận theo chuyến | Lập chuyến nhận bổ sung hoặc đổi phương án vận chuyển được phê duyệt |
| Chăm sóc khách hàng | Ảnh hưởng đến cam kết giao | Thông báo đúng phạm vi ảnh hưởng, không báo đã giao cho vận chuyển khi chưa có bằng chứng |
| Đối soát | Mối liên hệ giữa bàn giao, giao hàng, phí và COD | Tách nghĩa vụ thu hộ khỏi số tiền thực thu và thực nộp |

Một người có thể kiêm nhiều vai trò, nhưng quyền hạn vẫn phải được chỉ rõ. Việc nhân viên kho nhập lý do do tài xế nói lại cần được gắn nguồn “kho ghi theo lời đại diện vận chuyển”, không thể hiện sai thành chữ ký/xác nhận điện tử của tài xế.

## 4. Mô hình thông tin cho một lần từ chối

### 4.1. Nhóm trường tối thiểu

| Nhóm | Trường minh họa | Mục đích nghiệp vụ |
|---|---|---|
| Định danh | Mã vụ việc, mã sự kiện, mã kiện, mã vận đơn, mã đơn | Truy vết đúng đối tượng, tránh dùng số đơn thay mã kiện |
| Ngữ cảnh bàn giao | Mã lần đề nghị, bảng kê và phiên bản, chuyến, cửa xuất | Biết từ chối trong danh sách và lần nhận nào |
| Chủ thể | Bên giao, bên nhận dự kiến, người thao tác, người nêu lý do | Phân biệt người nhập dữ liệu với người quyết định từ chối |
| Thời gian | Lúc xảy ra, lúc ghi trên thiết bị, lúc máy chủ nhận, lúc xác nhận | Xử lý mất kết nối và dữ liệu đến muộn |
| Kết quả | Từ chối xác nhận, từ chối được báo lại, hoặc đang tranh chấp | Không gộp thông tin chưa kiểm chứng với kết luận đã thống nhất |
| Lý do | Mã lý do, mô tả cụ thể, điều kiện liên quan | Báo cáo được nhưng vẫn giữ bối cảnh |
| Bằng chứng | Ảnh nhãn/bao bì, nhật ký quét, ghi nhận hai bên, liên kết biên bản | Cho phép người khác kiểm tra lại, không chỉ tin trạng thái tổng hợp |
| Hiện trạng | Người đang giữ, vị trí, tình trạng bao bì, thời điểm kiểm đếm | Hỗ trợ tìm và bảo quản đúng kiện |
| Xử lý tiếp | Người phụ trách, hạn xử lý nội bộ, phương án, điều kiện giải phóng | Không để kiện bị từ chối trở thành hàng không người quản lý |
| Liên kết | Sự kiện tiếp nhận trước/sau, yêu cầu sửa nhãn, lần bàn giao lại | Giữ chuỗi trách nhiệm, không tạo lịch sử rời rạc |

Không nhất thiết yêu cầu người thao tác gõ lại mọi trường. Có thể lấy mã vận đơn và đơn từ hồ sơ kiện, lấy cửa xuất từ phiên làm việc, lấy thời điểm nhận dữ liệu từ hệ thống. Tuy nhiên, phải kiểm tra nguồn tự điền và khóa các quan hệ đã xác nhận. Một thao tác quét không được âm thầm chuyển kiện sang vận đơn khác chỉ để làm mất lỗi đối chiếu.

### 4.2. Lý do được nêu và nguyên nhân được xác minh

Hai trường này nên tách nhau:

- **Lý do bên nhận nêu:** “Nhãn không đối chiếu được với bảng kê”. Đây là thông tin tại thời điểm từ chối.
- **Kết quả xác minh:** “Kho in nhầm phiên bản nhãn; mã kiện trong hồ sơ gốc vẫn đúng”. Đây là kết luận sau kiểm tra, có người xác minh và thời điểm.

Không thay lý do ban đầu bằng kết luận sau vì sẽ mất dấu việc hai bên đã nhìn thấy gì tại cửa xuất. Nếu xác minh không ủng hộ lý do từ chối, vẫn giữ cả hai và xử lý bất đồng theo thẩm quyền.

Bộ mã lý do nên đủ ổn định để báo cáo, còn mô tả chi tiết phải đủ cụ thể để xử lý:

| Mã ví dụ | Mô tả nên có | Không được kết luận vội |
|---|---|---|
| `LABEL_MISMATCH` | Trường nào trên nhãn không khớp trường nào của bảng kê | Không mặc định hàng bên trong sai |
| `LABEL_UNREADABLE` | Vùng nhãn mờ hoặc rách, cách nhận diện kiện đang dùng | Không tự cấp mã kiện mới làm mất liên kết mã cũ |
| `PACKAGE_CONDITION` | Vị trí móp, rách hoặc dấu hiệu quan sát được | Bao bì móp chưa chứng minh hàng bên trong hỏng |
| `SERVICE_SCOPE` | Tuyến/dịch vụ đang đề nghị và điều kiện tiếp nhận liên quan | Không tự chuyển sang dịch vụ đắt hơn |
| `CAPACITY_LIMIT` | Chuyến và thông báo không còn khả năng tiếp nhận | Không coi là lỗi đóng gói của kho |
| `DOCUMENT_MISMATCH` | Hồ sơ nào chưa khớp theo quy trình đã thống nhất | Không bịa yêu cầu chứng từ áp dụng cho mọi loại hàng |
| `OTHER` | Mô tả bắt buộc và người phân loại lại | Không dùng làm nơi che tất cả lý do chưa muốn xử lý |

### 4.3. Bằng chứng phải gắn đúng kiện và đúng sự kiện

Một ảnh chụp chung khu xuất có thể minh họa bối cảnh nhưng chưa đủ chứng minh tình trạng của một kiện cụ thể. Nên liên kết bằng chứng với mã kiện, lần bàn giao và người ghi nhận. Nếu không chụp được mã kiện trong cùng ảnh, cần cơ chế nối ảnh với bước nhận diện được kiểm chứng.

Chỉ thu thập dữ liệu cần cho xử lý. Ảnh nhãn có thể chứa địa chỉ, số điện thoại; quyền xem và thời gian lưu phải theo chính sách được doanh nghiệp phê duyệt. Không đưa dữ liệu nhận hàng cá nhân vào một báo cáo lỗi công khai. Ảnh, chữ ký và nhật ký không tự bảo đảm kết luận đúng; chúng là cơ sở để đối chiếu cùng tình trạng hàng và xác nhận của các bên.

## 5. Tách các chiều trạng thái thay vì dùng một nhãn cho mọi việc

Một trường `status = REJECTED` không trả lời được kiện có được phép xuất lại không, đang nằm ở đâu, hay đã giao khách chưa. Mô hình nghiệp vụ nên phân biệt ít nhất:

| Chiều trạng thái | Giá trị minh họa | Câu hỏi được trả lời |
|---|---|---|
| Điều kiện xuất | Đủ điều kiện / chờ sửa nhãn / chờ kiểm tra bao bì | Kiện có thể được đề nghị bàn giao tiếp không? |
| Kết quả lần bàn giao | Chờ phản hồi / đã nhận / từ chối / chờ xác minh | Bên nhận có chấp nhận kiện trong lần này không? |
| Vị trí và người giữ thực tế | Khu cửa xuất, ô giữ ngoại lệ, xe nhận; chủ thể giữ | Ai có thể tìm và kiểm đếm kiện ngay lúc này? |
| Vụ việc ngoại lệ | Mở / đang xử lý / đủ điều kiện thử lại / đã đóng | Ai còn việc phải làm? |
| Giao khách và COD | Chưa giao / giao một phần / đã giao; chưa thu / đã thu / đang lệch | Kết quả giao cuối và nghĩa vụ tiền là gì? |

Tên trạng thái có thể khác giữa các hệ thống. Điều quan trọng là không để một thay đổi ở chiều này tự tạo kết quả không có bằng chứng ở chiều khác.

### Quy tắc cốt lõi

1. Ghi từ chối cho từng kiện trong từng lần đề nghị, không mặc định áp cho cả đơn hoặc cả bảng kê.
2. Từ chối trước khi có tiếp nhận xác nhận không tạo một bàn giao thành công.
3. Nếu đã có tiếp nhận xác nhận rồi phát sinh yêu cầu trả, phải mở quy trình bàn giao ngược hoặc tranh chấp; không ghi đè thành “chưa từng nhận”.
4. Kiện chỉ được ghi đang ở ô giữ của kho sau khi có xác nhận hiện diện và vị trí phù hợp, không chỉ vì người dùng chọn lý do từ chối.
5. Sửa nhãn hoặc xử lý bao bì xong chỉ làm kiện đủ điều kiện đề nghị lại, không tự tạo tiếp nhận của bên vận chuyển.
6. Đóng vụ việc từ chối không đồng nghĩa giao hàng thành công. Có thể đóng do đã bàn giao lại thành công, đã chuyển phương án khác được duyệt, hoặc đã hủy luồng xuất theo quyết định riêng có căn cứ.
7. Từ chối không tự phát sinh thu COD, hoàn COD hoặc xóa số tiền dự kiến phải thu. Phí phát sinh, nếu có, phải có căn cứ riêng.
8. Trường hợp chưa rõ người giữ hàng cần trạng thái chờ xác minh có chủ sở hữu xử lý, thay vì chọn đại kho hoặc vận chuyển để hoàn tất màn hình.

```mermaid
flowchart TD
    A["Kiện được đề nghị bàn giao"] --> B{"Kết quả tiếp nhận đã rõ?"}
    B -->|"Chưa rõ hoặc hai bên bất đồng"| C["Mở vụ việc xác minh và xác định người giữ thực tế"]
    B -->|"Đã rõ"| D{"Bên nhận chấp nhận?"}
    D -->|"Có"| E["Ghi nhận tiếp nhận và bằng chứng bàn giao"]
    D -->|"Không"| F["Ghi từ chối theo kiện và lần đề nghị"]
    F --> G["Kiểm đếm và xác nhận vị trí thực tế"]
    G --> H["Chỉ định người xử lý và giữ kiện đúng khu"]
    H --> I{"Đủ điều kiện đề nghị lại?"}
    I -->|"Chưa"| H
    I -->|"Có"| J["Tạo lần đề nghị tiếp theo có liên kết lịch sử"]
    J --> B
    C --> K["Bổ sung bằng chứng và giải quyết theo thẩm quyền"]
    K --> B
```

Sơ đồ thể hiện logic điều phối, không cho phép lặp vô hạn không người theo dõi. Tại mỗi vòng chờ phải có người phụ trách và thời điểm cần kiểm tra lại theo quy định nội bộ.

## 6. Quy trình từ lúc tài xế từ chối đến lúc khép vụ việc

### Bước 1: Khoanh đúng phạm vi

Quét mã kiện hoặc chọn kiện từ danh sách của lần bàn giao. Đối chiếu kiện thực tế, bảng kê đang sử dụng và bên nhận dự kiến. Nếu mã không thuộc lần bàn giao, đưa vào luồng xác minh ngoài danh sách, không thêm ngầm để bảng kê “khớp”.

Với một danh sách có cả kiện được nhận và bị từ chối, nhân viên phải nhìn thấy hai tập kết quả riêng. Hệ thống không được dùng lần quét cuối làm kết quả cho tất cả kiện đã chọn trước đó.

### Bước 2: Ghi phát biểu và xác nhận tại hiện trường

Ghi thời điểm, người nêu lý do, lý do, hiện trạng và bằng chứng sẵn có. Nếu bên vận chuyển không xác nhận trên thiết bị, lưu đúng mức độ chứng thực: đã được kho ghi nhận, đang chờ xác nhận đối tác hoặc đang bất đồng. Không bắt người kho chọn “hai bên đã xác nhận” chỉ để lưu dữ liệu.

### Bước 3: Kiểm soát hàng vật lý

Kiểm đếm kiện còn tại cửa, kiện đang trên xe và kiện đã được dỡ lại. Chuyển kiện kho thực nhận lại vào vị trí giữ ngoại lệ có nhận diện. Nếu là bao bì bất thường, ghi quan sát và giao người có thẩm quyền kiểm tra; không tự mở kiện ngoài quy trình được phép.

Việc đưa kiện vào ô giữ cần tạo dấu vết di chuyển thực tế. Không chỉ cập nhật ô vị trí trên màn hình trong khi kiện vẫn đang ở xe của bên vận chuyển.

### Bước 4: Chốt kết quả của lần đề nghị bàn giao

Với bảng kê được phép nhận một phần, lưu danh sách chấp nhận, danh sách từ chối và danh sách chưa xác định. Bảng kê gốc thể hiện nội dung đã đề nghị; biên nhận hoặc phần kết quả thể hiện thực nhận. Khi cần sửa, tạo phiên bản hoặc bản điều chỉnh có dấu vết, không xóa kiện bị từ chối khỏi lịch sử rồi làm như chưa từng đưa ra cửa.

Nếu thỏa thuận của một bên vận chuyển chỉ cho phép nhận trọn lô, BA phải mô hình hóa quy tắc đó riêng. Không áp ví dụ nhận một phần trong bài cho mọi hợp đồng. Đặc biệt phải làm rõ cách bảo quản và xác nhận những kiện đã được đưa lên xe khi cả lô chưa được chấp nhận.

### Bước 5: Phân công xử lý nguyên nhân

Ví dụ: bộ phận đóng gói xử lý bao bì, nhân viên phụ trách nhãn đối chiếu và in lại nhãn được duyệt, điều phối đổi lịch nhận khi thiếu tải. Người xử lý phải ghi kết quả đủ chứng minh điều kiện xuất đã được khôi phục.

Nếu phải thay bao bì hoặc thay mã nhận diện, giữ liên kết mã cũ, mã mới và lý do theo quy tắc định danh đã thống nhất. Không tạo hai kiện đang hoạt động cho cùng một đơn vị vật lý hoặc làm mất các sự kiện đã ghi trước đó.

### Bước 6: Đề nghị bàn giao lại và đóng ngoại lệ

Tạo lần đề nghị mới hoặc phần bổ sung được định danh rõ, trỏ về vụ việc từ chối. Chỉ ghi thành công khi bên nhận đã chấp nhận theo cơ chế quy định. Kết quả mới không xóa lần từ chối trước.

Đóng vụ việc với kết quả thực tế và bằng chứng tương ứng. Nếu chưa bàn giao lại, nhưng đã chuyển sang phương án được duyệt khác, lý do đóng phải thể hiện đúng điều đó; không dùng nhãn “đã bàn giao thành công” để giảm số vụ việc mở.

## 7. Ví dụ hoàn chỉnh: bảng kê sáu kiện, nhận bốn kiện

### 7.1. Dữ liệu và giả định của ca

Kho Hòa Bình xuất hàng gia dụng thông thường. Đơn vị vận chuyển giả định cho phép tiếp nhận một phần theo từng kiện. Kho định nghĩa dấu mốc tiếp nhận là xác nhận có thẩm quyền trên danh sách thực nhận đã đối chiếu; quét mã chuẩn bị xếp xe chưa đủ. Các số tiền sau đây là đồng Việt Nam, chỉ là dữ liệu học tập.

Bảng kê `BK-D01/v1`, lần đề nghị `BG-D01`, chuyến `CX-D01` gồm:

| Đơn | Vận đơn | Kiện | COD phân bổ cho kiện | Kết quả tại cửa xuất |
|---|---|---|---:|---|
| `DH410` | `VD410` | `K410-A` | 400.000 | Được chấp nhận |
| `DH410` | `VD410` | `K410-B` | 300.000 | Được chấp nhận |
| `DH410` | `VD410` | `K410-C` | 300.000 | Từ chối vì nhãn không đối chiếu được |
| `DH420` | `VD420` | `K420-A` | 200.000 | Được chấp nhận |
| `DH420` | `VD420` | `K420-B` | 0 | Từ chối vì góc bao bì móp nhìn thấy được |
| `DH430` | `VD430` | `K430-A` | 500.000 | Được chấp nhận |
| **Tổng** | | **6 kiện** | **1.700.000** | **4 nhận, 2 từ chối** |

Giả định kinh doanh cho phép giao từng kiện và cho phép phân bổ COD như bảng. Đây là quyết định riêng cần được phê duyệt trước khi triển khai, không phải điều mặc nhiên đúng chỉ vì đơn có nhiều kiện.

### 7.2. Hai vụ việc từ chối không giống nhau

**Vụ `TC-01`, kiện `K410-C`:** nhãn có thông tin không khớp bảng kê. Kho ghi lý do tài xế nêu, chụp nhãn gắn với kiện và giữ tại ô `EX-01`. Sau đó người phụ trách xác minh đúng kiện nhưng in nhầm phiên bản nhãn. Nhãn được thay theo quy trình, mã kiện không đổi. Kiện đủ điều kiện đề nghị lại, chưa tự chuyển thành đã giao vận chuyển.

**Vụ `TC-02`, kiện `K420-B`:** tài xế đã đặt kiện lên xe rồi báo góc bao bì móp và không chấp nhận tiếp nhận. Kho chưa có xác nhận tiếp nhận hợp lệ cho kiện này. Nhân viên không được lập tức ghi vị trí `EX-02`. Hai bên kiểm đếm, dỡ kiện xuống và kho xác nhận giữ tại `EX-02`; khi đó mới cập nhật vị trí này. Hồ sơ ghi “góc bao bì móp”; chưa kết luận hàng bên trong hỏng hoặc ai gây ra.

Nếu tài xế rời đi khi kiện còn trên xe, không dùng kết quả của ca đã dỡ hàng để xử lý. Phải giữ dấu vết kiện đang do bên nào giữ theo thông tin quan sát được, mở bất đồng bàn giao và chuyển người có quyền giải quyết. Một trạng thái từ chối không làm kiện tự xuất hiện lại trong kho.

### 7.3. Chốt lần đầu

| Kết quả `BG-D01` | Số kiện | Tổng COD phân bổ | Ý nghĩa |
|---|---:|---:|---|
| Chấp nhận | 4 | 1.400.000 | Trách nhiệm đã được ghi theo xác nhận tiếp nhận của ca |
| Từ chối, đã kiểm đếm còn tại kho | 2 | 300.000 | Chưa được nhận trong lần này; có hai vụ việc riêng |
| Chưa xác định | 0 | 0 | Ca này đã đối chiếu đủ |
| **Đã đề nghị** | **6** | **1.700.000** | **4 + 2 + 0 = 6** |

Các tổng COD ở đây là **phân bổ nghĩa vụ thu theo kiện**, chưa phải tiền đã thu hoặc tiền đang do tài xế giữ. Không ghi nhận thu 1.400.000 chỉ vì bốn kiện đã xuất kho.

`VD410` và `VD420` đều được tiếp nhận một phần. `VD430` được tiếp nhận toàn bộ. Nếu hệ thống cần hiển thị trạng thái ở đơn hàng, nó phải tổng hợp từ kết quả các kiện theo quy tắc đã định nghĩa và giữ khả năng xem chi tiết.

### 7.4. Bàn giao bổ sung

Sau khi sửa nhãn, `K410-C` được đưa vào bảng kê `BK-D02/v1`, lần đề nghị `BG-D02` và được bên vận chuyển chấp nhận. `TC-01` được đóng với liên kết đến xác nhận mới. `TC-02` vẫn mở, chờ người phụ trách kiểm tra bao bì và quyết định xử lý.

Tại mốc chốt sau `BG-D02`:

- Có **5 kiện duy nhất** đã được tiếp nhận, tổng COD phân bổ 1.700.000.
- Có **1 kiện** đang được xác nhận giữ tại kho, COD phân bổ bằng 0.
- `BK-D01/v1` vẫn thể hiện sáu kiện từng được đề nghị và kết quả bốn nhận, hai từ chối.
- `BK-D02/v1` có một kiện đề nghị và một kiện được nhận.
- Cộng số dòng đề nghị của hai lần được 7, nhưng không được báo thành 7 kiện đã xuất. `K410-C` đã xuất hiện trong hai lần đề nghị, chỉ có một tiếp nhận thành công.

Nhờ giữ từng lần đề nghị, doanh nghiệp vừa đo được số lần phải xử lý lại, vừa không nhân đôi số kiện đã bàn giao.

### 7.5. Sản phẩm đầu ra và lý do thiết kế

Bộ kết quả nghiệp vụ dưới đây dùng để kiểm tra hồ sơ sau khi hoàn tất cả hai lần bàn giao của ca, không thay thế bảng kê gốc:

| Điều kiện đã có bằng chứng | Kết quả phải lưu | Điều không được tự thay đổi |
|---|---|---|
| Bốn kiện được nhận tại `BG-D01` | Kết quả tiếp nhận theo từng kiện, liên kết `BK-D01/v1` và xác nhận bên nhận | Không coi COD phân bổ 1.400.000 là tiền đã thu |
| `K410-C` bị từ chối tại `BG-D01`, được kiểm đếm tại `EX-01` | `TC-01` giữ lý do ban đầu, ảnh nhãn, người xác minh và kết quả sửa nhãn | Sửa nhãn không sửa kết quả lần đầu thành đã nhận |
| `K410-C` được nhận tại `BG-D02` | Tiếp nhận mới gắn `BK-D02/v1`; đóng `TC-01` bằng kết quả bàn giao lại thành công | Không xóa từ chối tại `BG-D01`, không đếm thành hai kiện vật lý |
| `K420-B` được dỡ và kho kiểm đếm tại `EX-02`, chưa hoàn tất kiểm tra bao bì | `TC-02` còn mở, người xử lý bao bì được chỉ định, vị trí/người giữ có bằng chứng | Không suy hàng bên trong hỏng, không ghi giao khách hoặc thu tiền |
| Nhánh ngoại lệ: `K420-B` chưa được xác minh đã dỡ | Hồ sơ chờ xác minh, ghi nhận quan sát còn trên xe và nguồn thông tin; giao quản lý ca phối hợp đối tác kiểm đếm | Không ghi chắc chắn `EX-02`; không để điều kiện bắt buộc ô kho ép người dùng khai sai |

Bốn lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Định danh cả kiện và lần đề nghị:** cùng `K410-C` có hai kết quả hợp lệ ở hai lần khác nhau. Nhờ vậy có thể đếm 7 dòng đề nghị nhưng chỉ 5 kiện duy nhất được nhận, đồng thời vẫn biết lần nào gây xử lý lại.
2. **Tách vị trí/người giữ khỏi kết quả từ chối:** `K420-B` không tự quay về kho sau một thao tác trên màn hình. Bước kiểm đếm dỡ hàng bảo vệ tồn kho và ngăn chuyển trách nhiệm chỉ dựa vào nhãn trạng thái.
3. **Giữ điều kiện xuất, vụ việc và giao khách/COD độc lập:** hoàn tất sửa nhãn chưa đủ đóng theo kết quả bàn giao lại; bàn giao lại chưa đủ ghi đã giao khách hoặc thu 300.000. Mỗi kết luận cần loại bằng chứng tương ứng.
4. **Giữ lý do ban đầu cùng kết quả xác minh:** lời tài xế nêu và phát hiện in nhầm phiên bản nhãn phục vụ hai câu hỏi khác nhau. Lưu cả hai giúp phân tích nguyên nhân mà không viết lại việc đã xảy ra tại cửa xuất.

## 8. Dữ liệu quét mã: chống sai nghĩa trước khi chống sai số

### 8.1. Một lần quét phải nói rõ nó chứng minh điều gì

Ví dụ nhật ký cần phân biệt:

```text
S01 | K410-C | BG-D01 | SCAN_FOR_LOADING       | thiết bị GATE-2
S02 | K410-C | BG-D01 | REFUSAL_RECORDED       | lý do LABEL_MISMATCH
S03 | K410-C | TC-01  | HOLD_LOCATION_CONFIRMED| vị trí EX-01
S04 | K410-C | TC-01  | LABEL_CORRECTION_DONE  | mã kiện được giữ nguyên
S05 | K410-C | BG-D02 | RECEIPT_CONFIRMED      | có xác nhận bên nhận
```

`S01` không chứng minh nhận hàng. `S04` không thay `S05`. Mỗi sự kiện nên có định danh, thời điểm xảy ra, thời điểm hệ thống nhận, nguồn và liên kết nghiệp vụ. Cách triển khai kỹ thuật có thể thay đổi, nhưng nghĩa của các sự kiện phải ổn định với người vận hành.

### 8.2. Quét trùng và gửi lại khi mạng yếu

Hai tình huống khác nhau:

- Thiết bị gửi lại cùng một sự kiện từ chối với cùng định danh sau khi mất mạng: chỉ tạo một tác động nghiệp vụ, một vụ việc và một lượt thống kê từ chối.
- Nhân viên thực sự đề nghị lại cùng kiện sau khi sửa nhãn, trong một lần bàn giao khác: là hoạt động mới hợp lệ, không được loại chỉ vì trùng mã kiện.

Do đó không chống trùng bằng quy tắc “một mã kiện chỉ được xuất hiện một lần trong toàn hệ thống”. Cũng không coi mọi lượt gửi có mã khác nhau là hoạt động mới chắc chắn: nếu có dấu hiệu hai thiết bị ghi cùng một lần từ chối, cần đối chiếu theo đối tượng, lần bàn giao và bằng chứng, rồi hợp nhất có dấu vết theo thẩm quyền.

### 8.3. Cập nhật sai thứ tự

Giả sử `S02` được ghi ngoại tuyến tại `BG-D01` nhưng đến máy chủ sau `S05` của `BG-D02`. Nếu dùng quy tắc “sự kiện đến sau ghi đè trạng thái hiện tại”, hệ thống sẽ kéo kiện đã được tiếp nhận ở lần hai về chờ tại kho.

Quy tắc đúng của ca:

1. Lưu `S02` vào lịch sử đúng lần `BG-D01`, không xóa vì đến muộn.
2. Kiểm tra trình tự nghiệp vụ, nguồn thời gian và liên kết tới lần bàn giao; không chỉ so đồng hồ của hai thiết bị.
3. Không để từ chối của lần cũ hủy xác nhận tiếp nhận hợp lệ ở lần mới.
4. Nếu bằng chứng mâu thuẫn trong cùng lần, đánh dấu cần giải quyết, không tự chọn sự kiện mới nhận làm sự thật.

Việc sửa một ghi nhận sai phải lưu ai sửa, căn cứ và kết quả thay thế. Tránh xóa nhật ký gốc hoặc “đổi giờ” để ép hệ thống nhận trình tự mong muốn.

### 8.4. Mất kết nối tại cửa xuất

Doanh nghiệp phải quyết định trước điều kiện nào vẫn được nhận hàng khi ngoại tuyến và bằng chứng thay thế nào có hiệu lực. Không để mỗi ca tự đặt quy tắc.

Trong phương án minh họa, thiết bị cho phép ghi sự kiện ngoại tuyến và hiển thị rõ **chưa đồng bộ**. Nếu chưa có cơ chế xác nhận tiếp nhận được phép dùng ngoại tuyến, không hiển thị “bên vận chuyển đã nhận” chỉ vì nhân viên đã bấm hoàn tất. Khi có biên bản ngoại tuyến được phê duyệt, ghi riêng nguồn đó và đối chiếu lúc đồng bộ; trạng thái mạng của ứng dụng không được làm mất sự thật đã bàn giao ngoài đời.

Bàn giao ca phải có danh sách sự kiện chưa đồng bộ và các kiện chưa rõ người giữ, không chỉ tổng số kiện còn trên màn hình. Sự kiện bị máy chủ từ chối khi đồng bộ phải có người xử lý và lý do, không biến mất âm thầm.

## 9. Từ từ chối ở cửa xuất đến giao một phần và đối soát COD

### 9.1. Không trộn các loại bằng chứng

| Câu hỏi | Bằng chứng cần đối chiếu | Bằng chứng không đủ nếu đứng riêng |
|---|---|---|
| Bên vận chuyển đã nhận kiện chưa? | Kết quả bàn giao theo kiện, xác nhận tiếp nhận, bảng kê thực nhận | Lệnh xuất hoặc quét chuẩn bị xếp xe |
| Khách đã nhận phần nào? | Kết quả từng lần giao, kiện/dòng hàng được giao, bằng chứng giao hàng | Bảng kê xuất kho |
| Đã thu bao nhiêu COD? | Giao dịch thu gắn đúng đơn/kiện và bằng chứng theo quy trình | Trạng thái “đã giao” không có thông tin tiền |
| Đã nộp/đối soát bao nhiêu? | Bảng kê tiền và chứng từ nộp/đối soát liên quan | Tổng COD của các kiện đã nhận ở cửa xuất |

Từ chối một kiện ở cửa xuất có thể làm đơn chỉ được giao một phần về sau. Nhưng phải chờ dữ liệu giao hàng thực tế mới kết luận phần đã giao và tiền được phép thu. Không chia tiền đều theo số kiện nếu chính sách thương mại không cho phép.

### 9.2. Nhánh tiếp theo của ca mẫu

Xét một mốc đối soát sau đó, độc lập với mốc chốt cửa xuất nhưng dùng đúng các kiện của ca:

| Kiện | Kết quả giao khách đến mốc này | COD phải thu theo kết quả đã duyệt |
|---|---|---:|
| `K410-A` | Đã giao, có bằng chứng giao hàng | 400.000 |
| `K410-B` | Một lần giao không thành công, chưa thu | 0 |
| `K410-C` | Đã được vận chuyển nhận ở lần hai, chưa có lần giao khách | 0 |
| `K420-A` | Đã giao, có bằng chứng giao hàng | 200.000 |
| `K420-B` | Vẫn giữ tại kho, vụ việc từ chối chưa đóng | 0 |
| `K430-A` | Đã giao, có bằng chứng giao hàng | 500.000 |
| **Tổng phải thu tại mốc này** | | **1.100.000** |

Bảng kê thu hộ gửi về có các dòng:

| Mã giao dịch | Kiện | Số tiền khai thu | Ghi chú |
|---|---|---:|---|
| `TX410A` | `K410-A` | 400.000 | Dòng gốc |
| `TX410A` | `K410-A` | 400.000 | Bản gửi lặp cùng giao dịch |
| `TX420A` | `K420-A` | 200.000 | Dòng gốc |
| `TX430A` | `K430-A` | 480.000 | Dòng gốc, cần đối chiếu |

Tổng thô là 1.480.000. Sau khi xác minh hai dòng `TX410A` là cùng giao dịch, tổng khai thu duy nhất là 1.080.000. So với số phải thu theo kết quả giao đã duyệt 1.100.000, có **lệch thiếu 20.000 cần xác minh ở `K430-A`**. Đây mới là chênh lệch giữa nghĩa vụ thu và số khai thu, chưa đủ kết luận ai làm mất tiền hay tiền thực tế đã nộp bao nhiêu.

Không được lấy COD của `K410-C` còn chưa giao để bù chênh lệch; cũng không ghi đã thu cho `K420-B` chỉ vì đơn `DH420` có phần đã giao. Vụ việc từ chối cửa xuất, lỗi gửi trùng giao dịch và lệch khai thu là các vấn đề khác nhau, có thể liên kết nhưng không được đóng thay cho nhau.

## 10. Những quy tắc cần chốt khi lấy yêu cầu

Không cần hỏi lại toàn bộ quy trình logistics. Tập trung vào những quyết định có tác động trực tiếp đến từ chối tại cửa xuất:

| Câu hỏi nghiệp vụ | Vì sao phải chốt | Đầu ra cần ghi |
|---|---|---|
| Mốc nào được coi là chấp nhận tiếp nhận? | Ngăn nhầm quét chuẩn bị với bàn giao | Sự kiện và loại xác nhận hợp lệ |
| Có cho phép nhận một phần không? Ở mức kiện hay cả lô? | Quyết định cách chốt bảng kê | Quy tắc theo dịch vụ/thỏa thuận và cách tổng hợp |
| Ai được nêu lý do, ai được xác nhận? | Tránh một bên tự xác nhận thay bên kia | Ma trận quyền và nguồn thông tin |
| Nếu hàng đã ở trên xe nhưng bị từ chối thì xử lý thế nào? | Trách nhiệm hồ sơ có thể chưa trùng việc giữ vật lý | Quy trình xác minh, dỡ/bàn giao lại và phân công |
| Thiếu ảnh hoặc đối tác không ký có lưu được không? | Không để bắt buộc bằng chứng gây ghi nhận gian dối | Mức chứng thực, ngoại lệ được phép và người duyệt |
| Ai sửa lỗi nhãn/bao bì và ai giải phóng kiện? | Tránh người ghi từ chối tự kết luận đủ điều kiện mọi trường hợp | Điều kiện hoàn tất và phân quyền |
| Đề nghị lại dùng mã nào? | Chống nhân đôi và giữ lịch sử | Quy tắc mã kiện, lần bàn giao, bảng kê bổ sung |
| Khi nào đóng vụ việc và khi nào báo quá hạn? | Ngăn kiện bị bỏ quên | Kết quả đóng hợp lệ, chủ sở hữu và hạn nội bộ |
| Giao một phần thì thu COD ra sao? | Không tự tạo nghĩa vụ thu sai | Quy tắc phân bổ được duyệt và nguồn bằng chứng giao |
| Chấp nhận điều gì khi ngoại tuyến? | Tránh trạng thái số khác thực tế | Bằng chứng dự phòng, đồng bộ và xử lý xung đột |

Một yêu cầu chưa được chốt phải hiển thị là quyết định còn mở. Không biến một đề xuất của BA thành quy định đã được kho hoặc bên vận chuyển đồng ý.

## 11. Tiêu chí nghiệm thu theo tình huống

### AC01 — Từ chối đúng một kiện

**Cho trước** bảng kê sáu kiện của `BG-D01`, **khi** đại diện nhận từ chối `K410-C`, **thì** hệ thống tạo ghi nhận cho đúng kiện và lần này, không đổi kết quả năm kiện còn lại, không hủy đơn `DH410`.

### AC02 — Nhận một phần

**Cho trước** bốn kiện được chấp nhận và hai kiện từ chối, **khi** chốt lần đề nghị, **thì** kết quả thể hiện 4/2/0 theo ba tập nhận/từ chối/chưa rõ, tổng là sáu; danh sách gốc và bằng chứng thực nhận đều truy xuất được.

### AC03 — Tách quét và tiếp nhận

**Cho trước** kiện chỉ có `SCAN_FOR_LOADING`, **khi** xem người đã nhận trách nhiệm, **thì** hệ thống không suy diễn bên vận chuyển đã chấp nhận từ lần quét này. Người dùng nhìn thấy trạng thái đang chờ xác nhận phù hợp.

### AC04 — Chưa xác định hàng đã dỡ

**Cho trước** kiện nằm trên xe khi tài xế thông báo từ chối và chưa có xác nhận đã dỡ, **khi** nhân viên lưu vụ việc, **thì** không tự ghi kiện đã ở ô giữ của kho; có người phụ trách xác minh và thông tin người giữ theo bằng chứng hiện có.

### AC05 — Gửi lại cùng sự kiện

**Cho trước** cùng mã sự kiện được gửi hai lần do mạng yếu, **khi** máy chủ tiếp nhận cả hai, **thì** chỉ có một tác động, một vụ việc và một lượt từ chối trong chỉ tiêu đếm sự kiện duy nhất; vẫn có thể tra việc nhận lặp nếu cần điều tra.

### AC06 — Đề nghị lại là nghiệp vụ mới

**Cho trước** `K410-C` đã từ chối ở `BG-D01`, **khi** được đề nghị và chấp nhận tại `BG-D02`, **thì** không bị chặn bởi quy tắc chống trùng mã kiện, giữ cả hai lần, ghi nhận chỉ một tiếp nhận thành công cho kiện ở ca này.

### AC07 — Sự kiện lần cũ đến muộn

**Cho trước** xác nhận nhận tại `BG-D02` đã có, **khi** ghi nhận từ chối hợp lệ của `BG-D01` đến muộn, **thì** lịch sử lần đầu được bổ sung nhưng trạng thái hiện hành không bị kéo về kho; xung đột nếu có được đưa vào luồng xác minh.

### AC08 — Đã nhận rồi mới đòi trả

**Cho trước** kiện có tiếp nhận đã xác nhận, **khi** đối tác yêu cầu trả lại, **thì** không sửa lịch sử thành chưa nhận; tạo yêu cầu bàn giao ngược hoặc vụ việc theo quy trình và xác nhận vị trí thực tế trước khi đổi người giữ.

### AC09 — Không đủ bằng chứng xác nhận hai bên

**Cho trước** kho nhập lời từ chối nhưng bên vận chuyển chưa xác nhận, **khi** lưu, **thì** hồ sơ thể hiện đúng nguồn và mức chứng thực, không sinh chữ ký/xác nhận thay đối tác; có phương án tiếp tục xác minh được phân quyền.

### AC10 — Sửa điều kiện xuất không tự nhận hàng

**Cho trước** đã sửa nhãn và được người có quyền xác nhận đủ điều kiện, **khi** hoàn tất sửa, **thì** kiện chỉ sẵn sàng đề nghị lại; chỉ sau tiếp nhận hợp lệ mới cập nhật kết quả bàn giao mới và đóng vụ việc theo kết quả đó.

### AC11 — Giao một phần và COD độc lập

**Cho trước** nhánh giao khách của ca mẫu, **khi** tổng hợp nghĩa vụ thu tại mốc đã nêu, **thì** nhận 1.100.000, không phải 1.700.000 của tất cả kiện. Kiện từ chối còn tại kho không được coi đã giao hay đã thu tiền.

### AC12 — Đối chiếu bảng kê tiền có dòng lặp

**Cho trước** bốn dòng bảng kê tiền ở mục 9.2 và đã xác minh trùng `TX410A`, **khi** đối chiếu, **thì** tổng khai thu duy nhất là 1.080.000, tạo chênh lệch thiếu 20.000 so nghĩa vụ thu; không kết luận số thực nộp nếu chưa có chứng từ liên quan.

### AC13 — Điều chỉnh có dấu vết

**Cho trước** một lý do được nhập sai, **khi** người được phân quyền điều chỉnh, **thì** lưu giá trị cũ, giá trị mới, người thực hiện, thời điểm và căn cứ; báo cáo hiện hành dùng kết quả hợp lệ nhưng lịch sử ban đầu không biến mất.

### AC14 — Ngoại tuyến và bàn giao ca

**Cho trước** thiết bị còn sự kiện chưa đồng bộ, **khi** kết thúc ca, **thì** danh sách bàn giao thể hiện rõ các sự kiện/kiện liên quan, mức xác nhận và người tiếp tục theo dõi; không hiển thị đã đồng bộ hoặc đã được đối tác nhận chỉ vì đã lưu trên thiết bị.

## 12. Báo cáo: đếm đúng mục đích

Nên phân biệt ít nhất các chỉ tiêu:

- **Số kiện duy nhất bị từ chối trong kỳ:** đếm kiện có ít nhất một lần từ chối thuộc kỳ theo quy ước thời gian công bố.
- **Số lượt từ chối:** đếm sự kiện từ chối nghiệp vụ duy nhất, không tính các bản gửi lại.
- **Số lần đề nghị lại:** đếm lần bàn giao tiếp theo có liên kết sau từ chối, không coi đó là kiện mới.
- **Số kiện/vụ việc đang chờ xử lý:** xác định tại mốc chốt, có người phụ trách và vị trí; không dùng tổng phát sinh cả kỳ.
- **Thời gian xử lý từ chối:** phải nói rõ từ khi nào đến khi nào, có tính thời gian chờ bên ngoài không. Thời gian sửa nhãn xong khác thời gian được vận chuyển chấp nhận lại.

Với ca mẫu, hai kiện từng bị từ chối, có hai lượt từ chối, một kiện đã được tiếp nhận lại và một vụ việc còn mở sau `BG-D02`. Không báo “tỷ lệ hàng còn tại kho 2/6” ở mốc sau chỉ vì lần đầu có hai kiện bị từ chối.

Nếu xây tỷ lệ từ chối, phải công bố mẫu số là lượt đề nghị hay kiện duy nhất và điều kiện lọc. Số lượt có thể tăng do cùng kiện bị đề nghị lại nhiều lần; so sánh giữa các kho mà khác mẫu số sẽ dẫn tới quyết định sai.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Thay bằng |
|---|---|---|
| Một nút “từ chối vận đơn” không có danh sách kiện | Giữ nhầm hoặc cho xuất nhầm các kiện được nhận | Kết quả theo kiện, trạng thái tổng hợp có thể xem chi tiết |
| Xóa kiện khỏi bảng kê sau khi bị từ chối | Không còn dấu vết đã đề nghị, khó giải quyết tranh chấp | Bảng kê gốc cộng kết quả/phiên bản điều chỉnh |
| Lấy lần cập nhật đến sau làm trạng thái cuối | Dữ liệu ngoại tuyến kéo kiện đã xuất về kho | Xét lần nghiệp vụ, liên kết và bằng chứng |
| Tự xác nhận vị trí kho khi chọn từ chối | Tồn kho trên hệ thống nhưng hàng ở xe | Xác nhận vật lý và người giữ riêng |
| Dùng ảnh bao bì để kết luận ngay lỗi bên giao | Kết luận vượt quá bằng chứng | Ghi quan sát, tách nguyên nhân và trách nhiệm được xác minh |
| Sửa nhãn xong tự đánh dấu vận chuyển đã nhận | Bỏ qua bàn giao thực tế | Điều kiện xuất và tiếp nhận là hai kết quả khác nhau |
| Dồn toàn bộ COD vào kiện cuối bị từ chối mà không phê duyệt | Thu sai hoặc thiếu tiền khi giao một phần | Phân bổ theo chính sách thương mại được duyệt |
| Đóng vụ việc để đẹp báo cáo trong khi hàng chưa có phương án | Kiện nằm lâu không người chịu trách nhiệm | Kết quả đóng có căn cứ, chủ sở hữu tiếp theo rõ |

## Bài thực hành

Các bài dùng hàng gia dụng thông thường; các ca độc lập, không cộng dồn dữ liệu giữa bài. Mọi số tiền đều là đồng Việt Nam.

1. **Phân loại sự kiện và kết quả bàn giao.** Kiện `K-A` có ba sự kiện theo trình tự thực tế: quét chuẩn bị xếp xe tại `BG-A`, bị từ chối tại `BG-A`, rồi được tiếp nhận có xác nhận hợp lệ tại `BG-B`. Do mất mạng, sự kiện từ chối đến máy chủ cuối cùng. **Đầu ra:** bảng kết quả hai lần, trạng thái hiện hành, hai bằng chứng tối thiểu phải giữ và giải thích vì sao thứ tự đến máy chủ không quyết định kết quả.
2. **Sửa yêu cầu ép ghi sai vị trí.** Tài xế thông báo không nhận `K-X` vì góc bao bì móp. Nhân viên thấy kiện trên xe, chưa có xác nhận tiếp nhận hợp lệ và chưa kiểm tra đã dỡ lại chưa. Màn hình bắt buộc chọn một ô kho mới cho lưu vụ việc. **Đầu ra:** nêu lỗi yêu cầu; viết bản ghi tình trạng trung thực gồm kiện, lần đề nghị `BG-X`, nguồn lý do, mức xác nhận, vị trí/người giữ theo quan sát và trạng thái xử lý; liệt kê việc phải phân công trước bàn giao ca. Không mặc định hàng bên trong hỏng.
3. **Đối chiếu số kiện và tiền ở hai mốc.** Một ca có sáu kiện `K410-A/B/C`, `K420-A/B`, `K430-A`; COD phân bổ tương ứng là 400.000, 300.000, 300.000, 200.000, 0, 500.000. `BG-D01` đề nghị cả sáu, nhận bốn, từ chối `K410-C` và `K420-B`; kho xác nhận giữ hai kiện này. Sau đó `BG-D02` đề nghị và nhận riêng `K410-C`, còn `K420-B` vẫn ở kho. Ở mốc giao khách, chỉ `K410-A`, `K420-A`, `K430-A` có bằng chứng đã giao; các kiện khác chưa giao và chưa thu. Chính sách cho phép thu theo COD từng kiện đã giao. Bảng kê khai thu gồm `TX410A/K410-A/400.000` hai dòng được xác minh cùng giao dịch, `TX420A/K420-A/200.000` và `TX430A/K430-A/480.000`; chưa có chứng từ nộp tiền. **Đầu ra:** số dòng đề nghị, kiện duy nhất được nhận, kiện còn tại kho sau `BG-D02`; số phải thu, khai thu duy nhất, chênh lệch và kết luận có thể/không thể đưa ra về thực nộp.
4. **Thiết kế quy tắc hợp nhất có giữ lịch sử.** `K-Z` bị từ chối tại `BG-Z1` vì nhãn mờ; đã kiểm đếm tại `EX-Z`. Thiết bị gửi sự kiện `E-Z1` hai lần do mạng yếu. Nhãn được sửa có phê duyệt; tiếp đó `BG-Z2` nhận kiện với xác nhận hợp lệ `E-Z2`. Bản gửi thứ hai của `E-Z1` đến sau `E-Z2`. Cùng lúc, thiết bị khác gửi `E-Z9` ghi từ chối tại `BG-Z2` nhưng thiếu xác nhận đối tác. **Đầu ra:** bảng quyết định cho bốn trường hợp: bản gửi lặp, sửa nhãn, tiếp nhận mới và bằng chứng mâu thuẫn trong cùng lần; ba tiêu chí Cho trước–Khi–Thì; danh sách bằng chứng phải chuyển quản lý ca. Không tự coi `E-Z9` là cùng `E-Z1` chỉ vì trùng mã kiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** `BG-A` có kết quả từ chối; `BG-B` có tiếp nhận. Hiện hành phản ánh tiếp nhận hợp lệ ở lần mới, không bị đẩy lùi bởi thứ tự máy chủ nhận dữ liệu. Giữ sự kiện từ chối gắn đúng `BG-A` và bằng chứng tiếp nhận của `BG-B`; đồng thời giữ nguồn, thời điểm xảy ra/nhận và liên kết lần đề nghị để xử lý dữ liệu đến muộn. Quét chuẩn bị không thay được xác nhận tiếp nhận, vì nó chỉ chứng minh một hoạt động chuẩn bị.
2. **Bài 2:** Màn hình ép một vị trí chưa được kiểm chứng, khiến người dùng phải ghi sai mới tiếp tục được. Bản ghi phù hợp: `K-X/BG-X`; lý do góc bao bì móp do tài xế nêu, kho ghi theo lời; mức xác nhận chưa có tiếp nhận hợp lệ; quan sát gần nhất kiện trên xe do tài xế đang giữ theo quan sát, chưa xác minh dỡ lại; vụ việc mở/chờ xác minh, chưa gán ô kho. Phải phân người phối hợp hai bên kiểm đếm, ghi bằng chứng dỡ hoặc xác nhận người giữ hiện tại; sau đó giao người xử lý bao bì và mốc kiểm tra theo quy định nội bộ. Chỉ cập nhật ô kho sau kiểm đếm/bàn giao lại. Nếu chưa giải quyết xong, bàn giao ca nêu rõ chủ sở hữu và việc còn chờ, vì một nhãn từ chối không chứng minh hàng đã quay về kho.
3. **Bài 3:** Tổng dòng đề nghị là `6 + 1 = 7`, số kiện duy nhất đã được tiếp nhận là `4 + 1 = 5`, còn giữ tại kho 1. Nghĩa vụ thu theo kết quả giao đã duyệt là `400.000 + 200.000 + 500.000 = 1.100.000`; tổng khai thu duy nhất là `400.000 + 200.000 + 480.000 = 1.080.000`; lệch thiếu cần xác minh 20.000 ở `K430-A`. Tổng thô trước loại lặp là 1.480.000, không phải số dùng đối chiếu cuối. Chưa đủ kết luận thực nộp hoặc người làm mất tiền vì chưa có chứng từ nộp/đối soát tương ứng. Không lấy 1.700.000 của toàn bộ phân bổ COD làm tiền phải thu tại mốc giao một phần này.
4. **Bài 4:** Bảng quyết định tối thiểu:

   | Trường hợp | Kết quả nghiệp vụ | Căn cứ |
   |---|---|---|
   | Gửi lại `E-Z1` | Một từ chối tại `BG-Z1`, một tác động; lưu dấu nhận lặp nếu cần | Cùng định danh sự kiện, không phải lần đề nghị mới |
   | Sửa nhãn được duyệt | Đủ điều kiện đề nghị lại; không tự nhận vận chuyển | Chưa có xác nhận tiếp nhận ở bước sửa |
   | `E-Z2` nhận tại `BG-Z2` | Lưu tiếp nhận mới liên kết lịch sử; có thể đóng vụ từ chối cũ theo căn cứ này | Bằng chứng của lần mới không xóa lần cũ |
   | `E-Z9` trái với `E-Z2` trong `BG-Z2` | Đánh dấu bất đồng cần xác minh, giữ mức chứng thực của từng nguồn; không tự đảo tiếp nhận đã xác nhận hoặc tự gán lại ô kho | Hai mã khác nhau và mâu thuẫn cùng lần không đủ để kết luận trùng hoặc chọn bản đến sau |

   Ba tiêu chí nghiệm thu: **Cho trước** cùng `E-Z1` gửi hai lần, **khi** đồng bộ, **thì** chỉ có một lượt từ chối tại `BG-Z1`. **Cho trước** đã có tiếp nhận `E-Z2`, **khi** bản lặp `E-Z1` đến muộn, **thì** lịch sử lần một được giữ nhưng không kéo kiện về `EX-Z`. **Cho trước** `E-Z2` và `E-Z9` mâu thuẫn cùng lần, **khi** phát hiện xung đột, **thì** có vụ việc/người xác minh, không ghi đè âm thầm. Hồ sơ chuyển quản lý ca gồm hai bản gốc `E-Z2/E-Z9`, nguồn và người ghi, mức xác nhận, thời điểm xảy ra/nhận, bảng kê `BG-Z2`, liên kết `E-Z1`, bằng chứng sửa nhãn và bằng chứng kiểm đếm/người giữ gần nhất. Cần các bằng chứng này vì xử lý lịch sử và xác minh hiện trạng là hai việc khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao từ chối một kiện tại cửa xuất không được tự tạo một lần giao khách thất bại?
2. Lý do tài xế nêu khác kết quả xác minh nguyên nhân ở điểm nào? Vì sao giữ cả hai?
3. Khi nào yêu cầu trả lại kiện phải đi theo bàn giao ngược thay vì đổi kết quả cũ thành từ chối?
4. Một ảnh bao bì móp có đủ kết luận hàng bên trong hỏng và lỗi thuộc kho không? Cần bổ sung điều gì?
5. Một người được phép ghi lời từ chối có mặc nhiên được xác nhận thay bên nhận không?
6. Vì sao đóng vụ việc từ chối và ghi đã thu COD phải có điều kiện độc lập?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Đây là hai công đoạn và hai đối tượng sự kiện khác nhau. Tại cửa xuất, bên vận chuyển chưa chấp nhận kiện; lần giao khách chỉ hình thành khi thực sự thực hiện giao tới người nhận. Gộp chúng làm sai tỷ lệ giao không thành công và lời giải thích cho khách.
2. **Câu 2:** Lý do là phát biểu tại thời điểm từ chối, có nguồn cụ thể; kết quả xác minh là kết luận sau kiểm tra, có người và bằng chứng chịu trách nhiệm. Giữ cả hai để truy vết quyết định hiện trường và phân tích đúng nguyên nhân, không sửa lịch sử theo thông tin biết sau.
3. **Câu 3:** Khi đã có tiếp nhận hợp lệ trước yêu cầu trả. Tiếp nhận đã xảy ra không biến mất vì đề nghị mới; phải tạo bàn giao ngược hoặc vụ việc tranh chấp, rồi xác nhận người giữ/vị trí thực tế để ghi nhận luồng sau.
4. **Câu 4:** Không. Ảnh chỉ hỗ trợ chứng minh tình trạng quan sát được ở bao bì khi liên kết đúng kiện và sự kiện. Cần kiểm tra có thẩm quyền, bằng chứng trước/sau cùng chuỗi bàn giao để xác minh thiệt hại và trách nhiệm; không suy hai kết luận đó từ một dấu móp.
5. **Câu 5:** Không. Quyền ghi nhận thông tin không đồng nghĩa quyền đại diện đối tác xác nhận. Hồ sơ phải thể hiện nguồn “kho ghi theo lời tài xế”, mức chứng thực và bước xác minh tiếp theo; nếu không sẽ tạo chứng cứ giả về đồng thuận hai bên.
6. **Câu 6:** Vụ việc từ chối theo dõi việc giải quyết ngoại lệ ở cửa xuất, còn COD theo dõi nghĩa vụ/thu/nộp tiền dựa trên chính sách và bằng chứng giao, thu, đối soát. Đóng vụ việc sau bàn giao lại không chứng minh khách đã nhận hay đã trả tiền, nên không được dùng làm điều kiện tự động ghi thu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ghi nhận từ chối truy được đúng mã kiện, vận đơn/đơn liên quan và lần đề nghị bàn giao.
- [ ] Quy tắc theo dịch vụ xác định rõ được nhận một phần theo kiện hay chỉ nhận trọn lô; không mặc định nhận một phần cho mọi hợp đồng.
- [ ] Mốc tiếp nhận hợp lệ, người có quyền xác nhận và loại bằng chứng được ghi rõ; quét chuẩn bị không thay tiếp nhận.
- [ ] Bảng kê giữ tập đề nghị gốc và kết quả nhận/từ chối/chưa rõ; tổng các tập khớp số kiện đề nghị của lần đó.
- [ ] Hồ sơ tách lý do ban đầu, nguồn phát biểu và kết quả xác minh; sửa thông tin lưu giá trị cũ, mới, người sửa và căn cứ.
- [ ] Kiện bị từ chối khi đang trên xe không tự được gán ô kho; chỉ cập nhật sau bằng chứng kiểm đếm/bàn giao thực tế.
- [ ] Sửa nhãn chỉ giải phóng điều kiện đề nghị lại; tiếp nhận lần mới liên kết lịch sử và không xóa lần từ chối.
- [ ] Gửi lại cùng sự kiện chỉ tạo một tác động; đề nghị lại thực sự được định danh riêng, không chặn theo mã kiện toàn cục.
- [ ] Sự kiện lần cũ đến muộn không đảo kết quả hợp lệ lần mới; mâu thuẫn cùng lần có người và luồng xác minh.
- [ ] Quy trình ngoại tuyến thể hiện mức xác nhận và danh sách chưa đồng bộ; bàn giao ca chỉ rõ việc còn mở và người tiếp tục.
- [ ] Báo cáo tách kiện duy nhất, lượt từ chối và dòng đề nghị; công bố mốc chốt/mẫu số trước khi so sánh tỷ lệ.
- [ ] Giao một phần, số phải thu, khai thu và thực nộp COD được đối chiếu bằng nguồn riêng; loại dòng lặp có căn cứ, không bù chênh lệch bằng kiện chưa giao.

## 13. Tóm tắt để áp dụng

Một thiết kế đạt yêu cầu phải nối được bốn câu hỏi: **kiện nào bị từ chối trong lần nào; sự kiện và bằng chứng nói gì; ai đang giữ hàng và xử lý tiếp; trạng thái, bảng kê và tiền nào thực sự được phép thay đổi**.

Giữ lịch sử lần từ chối, xác nhận hiện diện vật lý, tách điều kiện xuất khỏi chấp nhận tiếp nhận và không suy COD từ lệnh xuất. Khi các ranh giới đó rõ, kho có thể xử lý nhận một phần, thử bàn giao lại và dữ liệu đến muộn mà không đánh mất chuỗi trách nhiệm.

## Tài liệu tham khảo

1. [GS1 EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/) — Tra mô hình sự kiện chuỗi cung ứng và phân biệt thời điểm sự kiện `eventTime` với thời điểm kho dữ liệu ghi nhận `recordTime`, hữu ích khi rà dữ liệu cửa xuất đến muộn.
2. [GS1 Core Business Vocabulary Standard, Release 2.0](https://ref.gs1.org/standards/cbv/) — Tra ý nghĩa các bước `loading`, `accepting`, `receiving` để thống nhất từ vựng bàn giao; không đồng nhất một lần quét chuẩn bị với thay đổi người giữ đã được xác nhận.
3. [GS1 Logistic Label Guideline, Release 1.3](https://ref.gs1.org/guidelines/logistic-label/) — Tra cách nhận diện đơn vị logistics bằng nhãn và SSCC, làm cơ sở phân tích nhãn khó đọc, nhãn không khớp và đối chiếu đúng kiện tại cửa xuất.

Các nguồn trên hỗ trợ định danh, diễn giải sự kiện và nhãn logistics; không tự quy định bộ mã `TC-01`, thời hạn xử lý, quyền xác nhận, thỏa thuận nhận một phần hay chính sách COD của doanh nghiệp giả định trong bài.
