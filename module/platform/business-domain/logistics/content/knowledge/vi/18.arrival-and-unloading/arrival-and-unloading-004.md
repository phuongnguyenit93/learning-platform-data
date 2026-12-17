# Mở bao, kiểm đếm kiện con và ghi nhận thời điểm nhận thực tế

> **Trọng tâm bài học:** Đối chiếu từng kiện được lấy ra khỏi bao với đúng phiên bản bảng kê, đồng thời giữ bằng chứng và thời điểm kiểm nhận thực tế. **Nguyên tắc cốt lõi:** Nhận bao không thay thế nhận kiện; kiện thừa không bù kiện thiếu, và giờ đồng bộ không thay thế giờ nhận đã được xác minh.

## Mục tiêu học tập

- Phân biệt xác nhận nhận bao, kiểm nhận từng kiện và chốt đối soát phiên mà không suy diễn sang kết quả giao khách.
- Tính số kiện khớp, thiếu, ngoài bảng kê và tổng vật lý từ danh sách mã cùng nhật ký quét, kể cả khi có quét lại hoặc nhãn trùng.
- Xác định giờ nhận thực tế, giờ máy chủ tiếp nhận và cách lưu điều chỉnh khi thiết bị ngoại tuyến hoặc lệch đồng hồ.
- Thiết kế quy tắc giữ ngoại lệ, chuyển trạng thái và bàn giao trách nhiệm khi thiếu kiện, thừa kiện hoặc chưa xác minh danh tính.
- Kiểm chứng tiêu chí nghiệm thu cho quét trùng, dữ liệu đến sai thứ tự và giới hạn cập nhật đơn hàng, lần giao, COD từ sự kiện nhận kho.

Trong khâu nhận chuyến và dỡ tải, một bao đã xuống xe không đồng nghĩa mọi kiện bên trong đã được kho nhận đủ. Nếu hệ thống lấy lần quét bao để tự động xác nhận toàn bộ kiện con, kiện thiếu có thể bị ghi nhận như đang nằm trong kho; nếu lấy thời điểm đồng bộ dữ liệu làm giờ nhận, báo cáo có thể che mất thời gian chờ và làm sai mốc trách nhiệm.

Bài học này tập trung vào cách phân tích nghiệp vụ mở bao, đối chiếu từng kiện con với bảng kê và ghi nhận bằng chứng nhận thực tế. Các trạng thái, mã và số liệu bên dưới là mô hình minh họa để xây dựng yêu cầu, không phải quy định bắt buộc cho mọi mạng lưới logistics.

## 1. Xác định đúng đối tượng được nhận

Một chuyến xe có thể chở nhiều bao, một bao chứa nhiều kiện, còn một đơn hàng có thể được đóng thành nhiều kiện đi khác chuyến. Vì vậy, đối tượng giao nhận vật lý phải được xác định trước khi thiết kế màn hình và quy tắc cập nhật.

| Đối tượng | Ý nghĩa trong khâu mở bao | Điều không được suy ra tự động |
|---|---|---|
| Chuyến vận chuyển | Lượt vận chuyển đến kho, có nguồn đi, điểm đến và người bàn giao | Xe đến không có nghĩa toàn bộ hàng trên bảng kê đã được dỡ |
| Bao hoặc vật chứa gom | Đơn vị gom kiện, có mã riêng và có thể có niêm phong | Nhận bao không đồng nghĩa đã kiểm nhận từng kiện con |
| Kiện hàng | Đơn vị vật lý được đưa ra khỏi bao, nhận diện và đối chiếu | Một kiện không mặc nhiên đại diện cho toàn bộ đơn hàng |
| Vận đơn | Hồ sơ vận chuyển gắn với dịch vụ, hành trình và quan hệ tới kiện | Không mặc định một vận đơn luôn chỉ có một kiện |
| Đơn hàng | Nhu cầu giao hàng của khách, có thể có nhiều dòng hàng và nhiều kiện | Nhận một kiện không chứng minh đơn đã giao đủ cho người nhận |
| Lần giao | Một lần thực hiện giao tới người nhận cuối, có kết quả riêng | Quét nhận tại kho không tạo kết quả giao thành công |
| Phiên mở bao | Một lần tác nghiệp có người thực hiện, phạm vi kiểm đếm và kết quả đối soát | Kết thúc một phiên không nhất thiết đóng toàn bộ hồ sơ chênh lệch |

Cần có quan hệ tra cứu rõ ràng từ mã kiện tới vận đơn và từ vận đơn tới đơn hàng. Nếu doanh nghiệp dùng cùng một mã cho vận đơn và kiện ở một loại dịch vụ, mô hình vẫn phải thể hiện rằng đó là hai vai trò nghiệp vụ khác nhau; không suy rộng sang dịch vụ nhiều kiện.

Quan hệ bao–kiện phải được lưu theo lần đóng hoặc lần tái gom. Một kiện đã được lấy ra rồi đóng vào bao mới không được coi là đồng thời còn nằm trong cả hai bao chỉ vì bảng kê cũ vẫn còn trong lịch sử.

### Ba mức xác nhận cần tách biệt

1. **Đã tiếp nhận vật chứa:** có bằng chứng bao đã được bàn giao tới khu nhận.
2. **Đã kiểm nhận kiện:** đã nhận diện kiện cụ thể, kiểm tra điều kiện nhận và ghi nhận kết quả.
3. **Đã đối soát phiên:** đã tổng hợp kiện khớp, thiếu, thừa và ngoại lệ; có thể còn vụ việc cần xử lý tiếp.

Tùy thỏa thuận bàn giao, trách nhiệm giữ nguyên bao có thể chuyển ở mức 1, còn xác nhận số lượng bên trong diễn ra ở mức 2. BA phải làm rõ mốc trách nhiệm này với vận hành và hợp đồng dịch vụ; không tự chọn mốc quét mã làm mốc pháp lý chung cho mọi trường hợp.

## 2. Chuẩn bị phiên mở bao và nguồn đối chiếu

### 2.1. Điều kiện bắt đầu

Một phiên nên xác định được tối thiểu:

- Kho, khu vực hoặc bàn mở bao và chuyến nhận liên quan.
- Mã bao thực tế; mã niêm phong nếu quy trình có sử dụng.
- Nhân sự tiếp nhận, người bàn giao hoặc hồ sơ bàn giao liên kết.
- Tình trạng bao và niêm phong trước khi mở: nguyên vẹn, rách, ướt, không khớp mã hoặc không xác minh được.
- Bảng kê dùng để đối chiếu, nguồn phát hành và phiên bản đã chốt cho phiên.
- Cách xử lý khi không có kết nối hoặc không truy xuất được bảng kê.

Mã bao đúng nhưng niêm phong không khớp không phải là một lần nhận bình thường. Cần ghi nhận ngoại lệ trước khi mở theo thẩm quyền đã thống nhất; lưu hiện trạng và người cho phép xử lý. Không cho thao tác xác nhận nhanh xóa dấu hiệu bất thường ban đầu.

Nếu chưa có bảng kê, kho có thể được phép ghi nhận danh sách thực thấy trong một phiên tạm, nhưng phải phân biệt **đã thu thập thực tế** với **đã đối soát đủ**. Không gắn nhãn “không thiếu” chỉ vì chưa có danh sách kỳ vọng.

### 2.2. Đóng băng phạm vi kỳ vọng

Bảng kê dùng để so sánh phải có danh sách mã kiện và số lượng tương ứng, không chỉ một tổng số bao. Việc đổi bảng kê giữa phiên có thể biến một kiện thiếu thành “không thuộc phạm vi” mà không ai nhận ra.

Ví dụ, phiên bắt đầu với 24 kiện kỳ vọng. Sau đó đầu đi phát hành bản điều chỉnh còn 23 kiện. Hệ thống cần giữ cả phiên bản ban đầu, bản điều chỉnh, lý do và quyết định áp dụng. Người nhận phải nhìn thấy tác động của thay đổi tới chênh lệch, không âm thầm tính lại lịch sử như thể bản 23 kiện đã tồn tại từ đầu.

Một kiện trên bảng kê nhưng được đầu đi báo giữ lại cần có bằng chứng điều chỉnh được chấp thuận. Cuộc gọi không được lưu nhận hoặc ghi chú tự do không đủ để hệ thống tự xóa kiện khỏi phạm vi đối soát.

## 3. Luồng mở bao và kiểm đếm tại hiện trường

Sơ đồ dưới đây thể hiện điều kiện nghiệp vụ, không hướng dẫn kỹ thuật thao tác với vật chứa. Việc mở bao chỉ thực hiện trong quy trình được đơn vị vận hành cho phép.

```mermaid
flowchart TD
    A["Nhận diện bao, chuyến và điểm nhận"] --> B{"Điều kiện tiếp nhận hợp lệ?"}
    B -->|Không| C["Ghi ngoại lệ, giữ hiện trạng và xin quyết định có thẩm quyền"]
    B -->|Có| D["Mở phiên và cố định phiên bản bảng kê"]
    C -->|Được cho phép tiếp tục| D
    D --> E["Nhận diện từng kiện và ghi giờ thực tế"]
    E --> F{"Mã và tình trạng đã xác minh?"}
    F -->|Chưa| G["Ghi vật thể hoặc kiện ngoại lệ, vị trí giữ và người xử lý"]
    F -->|Rồi| H["Ghi mã duy nhất, đối chiếu kỳ vọng và xét quyền đi tiếp"]
    G --> I["Kiểm tra hết bao và đối chiếu tổng vật lý"]
    H --> I
    I --> J["Tính riêng khớp, thiếu, ngoài bảng kê và phần chưa rõ"]
    J --> K{"Đủ điều kiện chốt theo quy trình?"}
    K -->|Chưa| L["Giữ phiên chờ xác minh hoặc đồng bộ"]
    L --> J
    K -->|Rồi| M["Chốt khớp đủ hoặc chốt có chênh lệch, bàn giao vụ việc còn mở"]
```

| Bước | Thao tác vận hành | Dữ liệu hoặc bằng chứng phải giữ | Điểm kiểm soát |
|---|---|---|---|
| 1. Nhận diện bao | Quét mã bao, đối chiếu chuyến và kho đến | Mã bao, chuyến, điểm nhận, thời điểm tiếp nhận vật chứa | Cảnh báo bao sai điểm đến hoặc đang thuộc phiên khác |
| 2. Kiểm tra trước mở | Quan sát bao, đối chiếu niêm phong nếu có | Tình trạng, ảnh khi cần, người xác nhận ngoại lệ | Không ghi nhận niêm phong nguyên vẹn khi chưa kiểm tra |
| 3. Mở phiên | Gắn người thao tác, bảng kê và vị trí mở | Mã phiên, phiên bản bảng kê, thời điểm mở | Chỉ một phiên có quyền chốt nhận một kiện tại cùng sự kiện bàn giao |
| 4. Lấy và nhận diện kiện | Đưa từng kiện khỏi bao, quét nhãn, kiểm tra tình trạng ngoài | Mã kiện, lần quan sát, giờ thực tế, tình trạng | Không tăng số kiện duy nhất khi quét lại cùng một kiện |
| 5. Phân luồng | Tách kiện khớp, kiện chưa xác minh và kiện bất thường | Vị trí chứa thực tế, mã ngoại lệ, người phụ trách | Không đưa kiện chưa xác minh vào luồng phân loại bình thường |
| 6. Kiểm tra hết bao | Kiểm tra phần còn lại của vật chứa, đối chiếu số kiện | Tổng đếm vật lý, danh sách mã duy nhất, kết quả kiểm tra bao rỗng | Tổng quét không thay thế hoàn toàn kiểm tra vật lý |
| 7. Đối soát | Tính khớp, thiếu, thừa; xác minh các trường hợp chưa rõ | Kết quả theo từng mã, chênh lệch, bằng chứng | Không bù trừ kiện thừa cho kiện thiếu |
| 8. Chốt kết quả | Xác nhận phần đã nhận và mở hồ sơ chênh lệch còn lại | Người chốt, thời điểm, kết luận, trách nhiệm tiếp theo | Chốt có chênh lệch phải khác chốt khớp đủ |

Quét mã và đếm vật lý là hai phép kiểm tra bổ sung cho nhau. Có thể quét hai lần cùng một nhãn nhưng chỉ có một kiện; cũng có thể có hai kiện dán trùng một mã. Trong trường hợp thứ hai, việc khử trùng mã không được làm biến mất kiện vật lý thứ hai. Cần ghi “hai vật thể nghi trùng mã”, cách ly phần chưa xác định và xử lý nhận diện trước khi chốt đủ.

Khi nhãn không đọc được, không tự gán mã của một kiện đang thiếu để làm khớp tổng. Có thể tạo tham chiếu ngoại lệ tạm theo quy trình đã duyệt, ghi vị trí giữ và bằng chứng nhận diện. Tham chiếu tạm không phải vận đơn mới và chưa đủ để cho kiện đi tiếp như một kiện đã xác minh.

## 4. Quy tắc đối chiếu số lượng theo danh tính kiện

Gọi:

- `E` là tập mã kiện kỳ vọng theo phiên bản bảng kê đã chọn.
- `A` là tập mã kiện thực tế đã nhận diện hợp lệ trong phiên, mỗi mã chỉ tính một lần.
- `M = E ∩ A` là tập kiện khớp.
- `L = E − A` là tập kiện chưa tìm thấy so với bảng kê.
- `X = A − E` là tập kiện phát hiện ngoài bảng kê.

Khi dữ liệu kỳ vọng không có mã trùng và tất cả kiện thực tế đã xác minh danh tính:

```text
Số kiện kỳ vọng = Số kiện khớp + Số kiện thiếu
Số kiện thực tế duy nhất = Số kiện khớp + Số kiện ngoài bảng kê
```

Số lượt quét là một chỉ số khác, có thể lớn hơn số kiện duy nhất. Kiện không đọc được nhãn phải được báo riêng và cộng vào tổng vật lý; chưa đưa vào `A` như một mã kiện hợp lệ. Nếu bảng kê có một mã xuất hiện nhiều lần, đó là lỗi nguồn dữ liệu cần xử lý, không được dùng tập hợp để âm thầm bỏ dòng trùng rồi công bố đã đủ.

### Ví dụ không được bù trừ

Bảng kê có 24 mã khác nhau. Khi mở bao, kho thấy 23 kiện, tất cả đã đọc được mã:

- 22 kiện thuộc bảng kê.
- 1 kiện không thuộc bảng kê.
- Có 26 lượt quét do 3 lần quét lại các kiện đã đọc thành công.

Kết quả:

```text
Kỳ vọng:               24
Khớp:                  22
Thiếu so với bảng kê:    2
Ngoài bảng kê:           1
Kiện thực tế duy nhất:  23
Lượt quét:              26
```

Báo cáo “thiếu 1 kiện” chỉ dựa vào `24 − 23` là sai về nghiệp vụ. Kho đang thiếu hai kiện xác định và giữ một kiện cần làm rõ nguồn. Hai việc này có người chịu trách nhiệm và cách xử lý khác nhau.

Tình trạng hư hỏng là chiều thông tin độc lập. Một kiện có thể vừa “khớp bảng kê” vừa “rách vỏ ngoài”. Không cộng thêm kiện hư hỏng vào tổng khớp hoặc tổng thực tế như một nhóm loại trừ nhau. Tương tự, kiện ngoài bảng kê có thể đồng thời bị hư hỏng hoặc sai điểm đến.

## 5. Thời điểm nhận thực tế: đo đúng sự kiện

### 5.1. Không dùng một trường giờ cho mọi mục đích

| Mốc thời gian | Câu hỏi được trả lời | Không thay thế cho |
|---|---|---|
| Xe đến điểm nhận | Phương tiện đã đến lúc nào? | Giờ từng kiện được kiểm nhận |
| Bao được tiếp nhận | Kho nhận giữ vật chứa lúc nào? | Xác nhận đủ kiện bên trong |
| Bắt đầu mở bao | Tác nghiệp kiểm đếm bắt đầu lúc nào? | Giờ nhận của mọi kiện trong bao |
| Kiện được kiểm nhận thực tế | Kiện cụ thể được nhận diện và xác nhận tại đâu, lúc nào? | Giờ giao cho người nhận cuối |
| Thiết bị lưu sự kiện | Thiết bị ghi thao tác vào bộ nhớ lúc nào? | Giờ máy chủ nhận dữ liệu |
| Máy chủ tiếp nhận | Hệ thống trung tâm biết sự kiện lúc nào? | Giờ hoạt động vật lý đã xảy ra |
| Chốt phiên | Người có trách nhiệm xác nhận kết quả khi nào? | Giờ nhận từng kiện hoặc giờ xử lý hết chênh lệch |

Phải định nghĩa rõ thao tác nào tạo “kiện được kiểm nhận thực tế”. Trong mô hình minh họa ở bài này, đó là lúc nhân viên đã cầm kiện tại bàn nhận, nhận diện được mã, kiểm tra điều kiện nhận và xác nhận nhận kiện. Một lần dò mã từ ảnh bảng kê hoặc một thao tác tra cứu không phải kiểm nhận thực tế.

Nếu tổ chức dùng quét để ghi quan sát trước, rồi người khác phê duyệt nhận sau, cần lưu cả giờ quan sát lẫn giờ phê duyệt. Không đổi tên giờ quan sát thành giờ nhận chỉ để rút ngắn thời gian xử lý trên báo cáo.

### 5.2. Các nguyên tắc lưu và sửa giờ

- Lưu ngày, giờ và múi giờ hoặc độ lệch múi giờ; giao diện có thể quy đổi về giờ kho nhưng không làm mất nghĩa của thời điểm gốc.
- Giữ thời gian sự kiện thực tế và thời gian máy chủ tiếp nhận thành hai trường riêng.
- Giữ nguồn thời gian: thiết bị tự ghi, nhập thủ công hay điều chỉnh được duyệt.
- Kiện chưa thấy không có giờ nhận thực tế. Không điền bằng giờ mở bao, giờ chốt hay giờ dự kiến.
- Giờ đóng phiên có thể muộn hơn nhiều so với giờ nhận kiện. Chốt muộn không được đẩy giờ nhận kiện về thời điểm chốt.
- Sửa giờ phải có giá trị trước và sau, lý do, người thực hiện, người duyệt khi cần và bằng chứng liên quan. Không xóa sự kiện gốc.
- Thời gian không đáng tin do đồng hồ thiết bị lệch phải được gắn cờ chờ xác minh. Không tùy tiện coi giờ đồng bộ là giờ vật lý đúng.

Ví dụ giả định: kiện K017 được kiểm nhận lúc 08:12 tại kho, thiết bị đang mất kết nối, đến 08:34 mới gửi được dữ liệu. Hồ sơ phải thể hiện nhận thực tế 08:12, máy chủ tiếp nhận 08:34 và nguồn thời gian từ thiết bị. Độ trễ đồng bộ là 22 phút, không phải thời gian nhân viên giữ kiện chưa nhận.

Một ngưỡng cảnh báo lệch đồng hồ phải được doanh nghiệp lựa chọn theo điều kiện thiết bị và yêu cầu báo cáo; bài học không giả định một ngưỡng chung. Nếu phải tính thời gian vận hành trong khi dữ liệu đang chờ xác minh, báo cáo cần phân biệt số liệu tạm với số đã xác nhận.

## 6. Nhật ký quét và dữ liệu cần giữ để giải thích kết quả

Không chỉ lưu trạng thái cuối “đã nhận”. Khi có khiếu nại, cần tái dựng được ai đã thấy kiện nào, ở đâu, vào lúc nào và vì sao kết quả được chấp nhận hoặc từ chối.

| Nhóm dữ liệu | Trường nghiệp vụ gợi ý | Mục đích |
|---|---|---|
| Định danh tác nghiệp | Mã phiên mở bao, chuyến, bao, lần đóng bao, phiên bản bảng kê | Xác định đúng phạm vi đối chiếu |
| Định danh kiện | Mã kiện, liên kết vận đơn, liên kết đơn hàng nếu có | Không nhầm kiện với đơn hoặc vận đơn |
| Nhận diện sự kiện | Mã sự kiện do thiết bị cấp, loại thao tác, sự kiện gốc nếu là sửa | Nhận biết gửi lại và truy vết điều chỉnh |
| Người và nơi | Nhân sự, thiết bị, kho, bàn nhận hoặc vị trí ngoại lệ | Xác định thao tác có đúng nơi, đúng quyền |
| Thời gian | Giờ thực tế, giờ lưu trên thiết bị, giờ máy chủ nhận, nguồn giờ | Phân biệt diễn biến hiện trường với luồng đồng bộ |
| Kết quả | Khớp/ngoài bảng kê/chưa xác minh, tình trạng ngoài, được nhận hay bị giữ | Giải thích vì sao kiện có hoặc chưa có quyền đi tiếp |
| Bằng chứng | Tham chiếu ảnh, biên bản, mã niêm phong, người chứng kiến khi quy trình yêu cầu | Hỗ trợ đối soát mà không chỉ dựa vào lời kể |
| Xử lý ngoại lệ | Mã vụ việc, vị trí giữ, đơn vị phụ trách, kết luận và lịch sử quyết định | Không để hàng hoặc trách nhiệm bị bỏ quên |

Chỉ thu thập bằng chứng phục vụ giao nhận và xử lý chênh lệch. Ảnh nhãn có thể chứa thông tin người gửi, người nhận, vì vậy quyền xem và thời gian lưu cần phù hợp vai trò. Màn hình kiểm đếm thường không cần hiển thị đầy đủ thông tin liên hệ của khách.

## 7. Quy tắc chuyển trạng thái và quyền cho kiện đi tiếp

Có thể quản lý ba lớp trạng thái độc lập thay vì dồn mọi việc vào một cột:

- **Vật chứa:** chờ nhận → đã nhận bao → đang mở → đã kết thúc mở.
- **Kiểm nhận từng kiện:** chờ xác minh → đã nhận hợp lệ hoặc đang giữ ngoại lệ.
- **Đối soát phiên:** chưa đối soát → đang đối soát → khớp đủ hoặc chốt có chênh lệch.

Đây là tên gợi ý. Điều quan trọng là điều kiện chuyển và tác động vận hành phải rõ ràng.

| Sự kiện | Điều kiện chấp nhận | Tác động được phép | Tác động không được phép |
|---|---|---|---|
| Quét nhận bao | Đúng mã vật chứa, điểm nhận và thẩm quyền | Ghi nhận giữ bao theo quy trình | Đặt mọi kiện trên bảng kê thành đã nhận |
| Nhận kiện khớp | Có kiện thực tế, mã hợp lệ, đúng phạm vi, chưa nhận trùng | Ghi nhận kiện đã nhận; cho đi tiếp nếu không có lệnh giữ | Đánh dấu cả đơn hàng đã giao đủ |
| Thấy kiện ngoài bảng kê | Xác minh được mã nhưng không nằm trong kỳ vọng | Ghi nhận thực tế tại kho và giữ xử lý nguồn | Tự sửa bảng kê hoặc chuyển thành khớp |
| Phát hiện thiếu | Kết thúc kiểm tra thực tế, đã kiểm tra phần còn lại | Mở chênh lệch theo từng mã thiếu | Tạo giờ nhận cho kiện chưa tìm thấy |
| Xác minh kiện thiếu được tìm lại | Có vật thể, danh tính và liên kết chênh lệch | Ghi nhận lần nhận mới và cập nhật kết quả xử lý | Xóa lịch sử lần chốt thiếu trước đó |
| Đóng phiên có chênh lệch | Đã xử lý các điểm chưa rõ để chốt, phân công vụ việc tồn | Kết thúc thao tác tại bàn mở bao | Tuyên bố đã xử lý xong mọi vụ việc hoặc đã đủ hàng |

Một kiện khớp có tình trạng bất thường có thể vẫn được ghi nhận là đang do kho giữ nhưng chưa được đưa vào phân loại hoặc xuất kho. Vì vậy, “đã nhận giữ”, “đã xác minh đúng kiện” và “được phép lưu thông tiếp” không nhất thiết là cùng một quyết định.

### Nhận một phần không phải giao một phần cho khách

Giả sử một đơn có ba kiện, kho mới kiểm nhận hai kiện từ chuyến này. Ở lớp đơn hàng có thể hiển thị “đã nhận tại kho 2/3 kiện” nếu quan hệ dữ liệu đã đủ tin cậy. Không chuyển đơn thành “đã giao một phần” vì chưa có lần giao tới khách và chưa có bằng chứng giao hàng tương ứng.

Bằng chứng giao hàng cuối chặng phải chỉ rõ lần giao, kiện hoặc phần hàng được giao và kết quả người nhận. Nó không được thay thế bằng ảnh mở bao. Nếu phát hiện một kiện đang có kết quả giao thành công nhưng lại xuất hiện ở bàn mở bao, hệ thống phải yêu cầu xác minh luồng hoàn hoặc sai dữ liệu, không tự xóa kết quả giao.

## 8. Xử lý quét trùng, sai thứ tự và mất kết nối

### 8.1. Hai loại trùng cần phân biệt

**Gửi lại cùng một sự kiện:** thiết bị chưa nhận được phản hồi nên gửi lại bản ghi cũ với cùng mã sự kiện. Hệ thống trả lại kết quả đã xử lý, không tạo thêm lần nhận, không tăng số kiện và không tạo thêm giao dịch liên quan.

**Một lần quét mới cùng kiện:** nhân viên bấm quét thêm lần nữa, tạo mã sự kiện mới. Nhật ký có thể giữ lần quan sát mới để giải thích thao tác, nhưng tổng kiện nhận duy nhất vẫn không tăng. Giao diện cần báo “kiện đã nhận trong phiên” kèm thông tin đủ dùng để nhân viên không tiếp tục đếm.

Không dùng riêng mã kiện để loại bỏ mọi sự kiện trùng trên toàn hành trình. Một kiện có thể được nhận hợp lệ tại các kho khác nhau, hoặc quay về trong một luồng hoàn có bằng chứng. Phạm vi phát hiện nhận trùng cần xét sự kiện bàn giao, phiên và bối cảnh hành trình.

Nếu hai bàn cùng nhận một kiện ở hai phiên đang mở, hệ thống cần ngăn chốt nhận hai lần và đưa xung đột cho người có thẩm quyền. Không để cả hai phiên đều tự đóng “đủ” chỉ vì mỗi thiết bị thấy tổng số đúng.

### 8.2. Dữ liệu đến sai thứ tự

Một thiết bị có thể gửi bản ghi kiểm nhận kiện trước khi máy chủ nhận được bản ghi mở phiên. Cách xử lý phải phân biệt:

- Có phiên hợp lệ được tạo khi thiết bị ngoại tuyến, sự kiện chứa đủ tham chiếu và có thể xác minh: giữ chờ liên kết, sau đó xử lý theo ngữ nghĩa nghiệp vụ.
- Không xác minh được phiên hoặc quyền của người thao tác: giữ ngoại lệ, không tự tạo bao hoặc chuyến chỉ để hợp thức hóa.
- Kiện đã được phân loại tiếp khi bản ghi nhận muộn mới đến: bổ sung lịch sử đã xác minh, không kéo trạng thái hiện tại lùi về “vừa nhận”.

Giờ sự kiện sớm hơn chưa đủ để chấp nhận một chuyển trạng thái. Phải xét tính hợp lệ của sự kiện, quan hệ bao–kiện tại thời điểm đó và bằng chứng nghiệp vụ. Ngược lại, thứ tự máy chủ tiếp nhận cũng không đủ để phủ nhận một sự kiện thực tế hợp lệ đến muộn.

### 8.3. Tác nghiệp ngoại tuyến

Khi cho phép mở bao lúc mất kết nối, yêu cầu nghiệp vụ cần quy định:

1. Dữ liệu nào đã có sẵn: bảng kê phiên bản nào, phiên nào, nhân sự nào được quyền thao tác.
2. Việc gì được ghi tạm và việc gì phải đợi xác nhận trung tâm, nhất là chốt đủ hoặc giải phóng kiện ngoại lệ.
3. Cách hiển thị số bản ghi chưa đồng bộ và cảnh báo rủi ro trùng với bàn khác.
4. Cách gửi lại an toàn mà không làm tăng số kiện hoặc thay giờ nhận.
5. Cách xử lý xung đột khi dữ liệu trung tâm đã có một lần nhận khác.
6. Bằng chứng và thủ tục dự phòng nếu thiết bị lỗi trước khi gửi xong.

Màn hình “23 kiện đã quét trên thiết bị” phải khác “23 kiện đã được máy chủ xác nhận”. Khi còn bản ghi chưa gửi, người chốt phải thấy rõ. Không hiển thị biểu tượng hoàn tất chung nếu vẫn có nguy cơ dữ liệu chưa được lưu bền vững theo quy trình của doanh nghiệp.

## 9. Chênh lệch, bàn giao trách nhiệm và giới hạn liên quan COD

Mỗi chênh lệch phải nối được từ kiện hoặc vật thể chưa xác định tới phiên mở bao và bên đang giữ hàng hoặc đang cần giải trình. Hồ sơ tối thiểu gồm loại chênh lệch, bằng chứng, người phát hiện, thời điểm, vị trí hàng thực tế, người xử lý tiếp và kết luận.

| Chênh lệch | Hành động tại kho | Điểm cần làm rõ khi phân tích |
|---|---|---|
| Thiếu so với bảng kê | Lưu mã thiếu, kiểm tra bao và khu dỡ, mở vụ việc | Đầu đi đã đóng thật chưa, có điều chỉnh hợp lệ không, mốc bàn giao nào đã được xác nhận? |
| Thừa hoặc ngoài bảng kê | Ghi nhận thực tế, tách vị trí giữ, xác minh nguồn | Đóng nhầm bao, bảng kê thiếu hay kiện đi sai điểm đến? |
| Không đọc được nhãn | Ghi vật thể tạm và bằng chứng, giữ kiểm tra | Ai được xác nhận danh tính và liên kết lại mã kiện? |
| Hai vật thể cùng mã | Tách hai vật thể, lưu bằng chứng, chặn khớp đủ tự động | Nhãn trùng hay sai nhận diện; vật thể nào đúng hồ sơ? |
| Bao rách, kiện hư hỏng | Giữ tình trạng trước và sau mở, nhận có điều kiện khi được phép | Bất thường đã có trước bàn giao hay mới phát hiện sau mở? |
| Số giờ hoặc vị trí bất hợp lý | Gắn cờ dữ liệu, bảo toàn nhật ký | Lệch đồng hồ, dùng nhầm phiên hay cập nhật sai kho? |

Không tự quy trách nhiệm tài chính chỉ từ một lần quét thiếu. Nhật ký và biên bản là đầu vào xác minh; kết luận phải theo bằng chứng và cơ chế phân định trách nhiệm đã thống nhất.

### Nhận kiện không phải thu tiền COD

Một vận đơn có COD vẫn có thể được kiểm nhận tại kho mà chưa hề có sự kiện thu tiền từ người nhận. Mở bao và nhận kiện không được:

- Tự ghi số tiền COD đã thu.
- Tự xác nhận đã nộp tiền hoặc đã đối soát tiền.
- Cộng COD nhiều lần vì một kiện bị quét lại.
- Tự chia số tiền COD theo tỷ lệ kiện đến kho, nếu chưa có quy tắc phân bổ được doanh nghiệp chấp thuận.

Nếu một vận đơn nhiều kiện có kết quả giao một phần ở cuối chặng, việc xác định số tiền phải thu cần dựa trên quy tắc giao một phần, bằng chứng giao hàng và bảng kê thu hộ. Không suy ra từ tỷ lệ kiện đã mở bao. Ví dụ có một khoản COD 900.000 đồng, việc kho nhận 2/3 kiện không có nghĩa kho được ghi đã thu 600.000 đồng.

Khi hồ sơ COD đang ghi nhận đã thu nhưng kiện vật lý quay lại kho, cần đối chiếu vận đơn, lần giao, bằng chứng giao hàng, giao dịch thu và bảng kê nộp tiền. Chỉ tạo cờ cần xác minh từ sự kiện nhận kho; không tự hoàn tiền, xóa tiền đã thu hoặc kết luận giao thất bại chỉ vì nhìn thấy kiện.

## 10. Sản phẩm mẫu: nhận thiếu, kiện thừa và đồng bộ muộn

Các dữ kiện sau là tình huống giả định độc lập để thực hành, không phải dữ liệu vận hành thực tế.

### Dữ kiện

- Kho N nhận bao B260 trên chuyến T118. Phiên minh họa có mã PB260-01; các mốc giờ thuộc ngày giả định 15/06/2026, UTC+07:00.
- Bảng kê phiên bản V1 có 24 kiện: K001 đến K024.
- Bao được tiếp nhận lúc 08:00, bắt đầu mở lúc 08:05.
- Kho tìm thấy K001 đến K022 và kiện K900, tổng cộng 23 kiện vật lý. K023, K024 không tìm thấy sau khi kiểm tra bao và khu nhận.
- Trong 23 kiện thực tế, K008 bị rách vỏ ngoài và được giữ kiểm tra, các mã còn lại đọc được bình thường.
- Thiết bị ghi 26 lượt quét thành công: mỗi kiện thực tế một lần, cộng thêm một lần cho mỗi mã K003, K010 và K020.
- K017 được kiểm nhận lúc 08:12 nhưng mất kết nối; bản ghi tới máy chủ lúc 08:34. Đồng hồ thiết bị đã được xác minh phù hợp cho ví dụ này.
- Nhân viên hoàn tất kiểm đếm lúc 08:20. Lúc đó vẫn còn bản ghi K017 chưa đồng bộ. Sau khi đồng bộ và xử lý các điểm cần xác minh, trưởng ca chốt phiên có chênh lệch lúc 08:40.
- K021 và K022 thuộc đơn D550 có ba kiện; kiện thứ ba là K023. Hồ sơ vận chuyển của nhóm kiện này có khoản COD 900.000 đồng. Chưa có lần giao tới người nhận cuối và chưa có bằng chứng thu tiền.

### Sản phẩm đầu ra: phiếu đối soát chốt lúc 08:40

| Hạng mục | Kết quả phải ghi |
|---|---|
| Phạm vi | Phiên PB260-01 tại kho N, chuyến T118, bao B260, bảng kê V1, 24 mã K001–K024 |
| Khớp theo mã | 22 kiện: K001–K022 |
| Thiếu theo bảng kê | 2 mã: K023, K024; chưa có giờ nhận thực tế |
| Ngoài bảng kê | K900, một kiện thực tế được giữ xác minh nguồn; không thay cho K023 hoặc K024 |
| Kiểm kê vật lý và nhật ký | 23 kiện vật lý, 23 mã thực tế đã nhận diện, 26 lượt quét; ba lần quét lại không tăng số kiện |
| Tình trạng | K008 vừa thuộc nhóm khớp vừa rách vỏ ngoài; giữ kiểm tra, không cộng thành kiện thứ 24 |
| Mốc K017 | Nhận thực tế 08:12; máy chủ tiếp nhận 08:34; độ trễ đồng bộ 22 phút |
| Mốc phiên | Nhận bao 08:00; bắt đầu mở 08:05; hoàn tất kiểm đếm 08:20; chốt 08:40 |
| Tồn đọng đồng bộ | Bản ghi K017 đã được xác nhận đồng bộ, không xung đột trước khi chốt; không còn bản ghi chờ gửi trong dữ kiện mẫu |
| Quyền đi tiếp | 21 kiện khớp không có bất thường được đi tiếp theo quy trình; K008 giữ kiểm tra, K900 giữ xác minh nguồn |
| Đơn D550 | Đã nhận tại kho 2/3 kiện, là K021 và K022; K023 chưa thấy; chưa có lần giao tới khách |
| COD | Khoản phải thu theo hồ sơ vẫn là 900.000 đồng; chưa xác nhận khoản đã thu. Không sinh thu 600.000 đồng hoặc 900.000 đồng từ phiên mở bao |
| Kết luận | Chốt có chênh lệch; không hiển thị khớp đủ và không tự đóng các vụ việc |

**Bàn giao tiếp theo trong sản phẩm mẫu:** Giả định trưởng ca TC01 chốt và bốn vụ việc dưới đây đã được người xử lý xác nhận nhận việc lúc 08:40. Mã nhân sự, vị trí giữ và hạn phản hồi là dữ liệu giả định bổ sung để hoàn thiện mẫu, không phải cam kết thời gian chung cho mọi kho; hạn phản hồi không đồng nghĩa hạn phải giải quyết xong.

| Vụ việc | Đối tượng và hiện trạng lúc chốt | Người nhận xử lý | Bằng chứng và hạn phản hồi cùng ngày |
|---|---|---|---|
| CL01 | K023 chưa tìm thấy; không có vị trí giữ tại kho N | DS01, đầu mối đối soát kho đi | Liên kết PB260-01/V1 và kết quả kiểm tra hết bao; phản hồi trước 10:40 |
| CL02 | K024 chưa tìm thấy; không có vị trí giữ tại kho N | DS01, đầu mối đối soát kho đi | Liên kết PB260-01/V1 và danh sách mã đã thấy; phản hồi trước 10:40 |
| CL03 | K900 ngoài bảng kê, giữ tại ô N-X1 | XN01, đầu mối xác minh nguồn | Nhật ký quét và ghi nhận vị trí tại phiên PB260-01; phản hồi trước 09:40 |
| CL04 | K008 rách vỏ ngoài, giữ tại ô N-H1 | KT01, đầu mối kiểm tra tình trạng | Biên bản tình trạng lúc kiểm nhận và liên kết PB260-01; phản hồi trước 09:40 |

Bốn vụ việc vẫn mở sau chốt. Người xem phiếu truy được mã vụ việc, người đang xử lý và hàng đang giữ; chưa có kết luận quy trách nhiệm tài chính.

### Giải thích các quyết định thiết kế

1. **Đối chiếu theo danh tính thay vì chênh lệch ròng:** 24 kỳ vọng so với 23 thực tế không có nghĩa chỉ thiếu một kiện. Hai mã thiếu và một mã ngoài bảng kê là ba đầu mối cần xác minh riêng.
2. **Tách tình trạng khỏi tư cách khớp:** K008 đã được tìm thấy và đúng bảng kê, nhưng rách vỏ ngoài làm phát sinh lệnh giữ. Tách hai chiều này vừa tránh đếm hai lần vừa không cho hàng bất thường đi tiếp.
3. **Tách giờ hiện trường khỏi giờ trung tâm biết tin:** Giữ 08:12 và 08:34 của K017 giúp tính riêng tiến độ nhận và độ trễ dữ liệu. Chốt 08:40 không được lấp giờ cho K023 hoặc K024.
4. **Tách nhận kho, giao khách và thu tiền:** D550 mới có 2/3 kiện tại kho. Không có lần giao, bằng chứng giao hàng hoặc bằng chứng thu tiền nên không thể suy ra giao một phần hay COD đã thu.

**Nhánh biên khi đồng bộ chưa xong:** Nếu tại 08:40 K017 vẫn chưa được trung tâm xác nhận và mô hình chốt này yêu cầu hoàn tất đồng bộ, phiên phải giữ chờ xác minh, chưa được chốt theo phiếu trên. Khi bản ghi hợp lệ tới, hệ thống ghi nhận một lần theo giờ 08:12; nếu xung đột với phiên khác thì giữ xử lý thay vì tự tăng số kiện. Đây là nhánh thay thế, không cộng thêm vào kết quả 23 kiện của tình huống chính.

**Nhánh phát hiện lại kiện thiếu:** Nếu K023 được tìm thấy sau mốc chốt, phải có bằng chứng nhận diện, giờ nhận mới và liên kết vụ việc thiếu. Cập nhật tiến trình xử lý K023 nhưng không xóa việc phiên từng chốt thiếu tại 08:40; không tự coi K024 cũng đã được tìm thấy.

## 11. Tiêu chí nghiệm thu cần đưa vào yêu cầu

Các tiêu chí dưới đây minh họa kết quả quan sát được ở vận hành, không ấn định cách triển khai phần mềm.

| Ca kiểm tra | Điều kiện và thao tác | Kết quả phải thấy |
|---|---|---|
| Nhận đủ bình thường | Bảng kê có 10 mã, hiện trường có đúng 10 kiện, không có bất thường | 10 khớp, 0 thiếu, 0 thừa; mỗi kiện có bằng chứng và giờ nhận riêng; phiên có thể chốt khớp đủ |
| Chỉ nhận bao | Quét bao có bảng kê 10 kiện, chưa mở | Bao được ghi nhận tiếp nhận; không kiện nào tự có giờ kiểm nhận |
| Quét lại một kiện | K001 đã được nhận, nhân viên quét thêm một lần trong cùng phiên | Tổng kiện duy nhất không tăng; có phản hồi nhận trùng và giữ được dấu vết thao tác |
| Gửi lại bản ghi | Cùng mã sự kiện được gửi hai lần do mất phản hồi | Chỉ một kết quả nhận được ghi nhận; không tạo hai lần nhận hoặc hai tác động COD |
| Thừa không bù thiếu | Kỳ vọng K001, K002; thực tế K001, K900 | Khớp 1, thiếu K002, ngoài bảng kê K900; không chốt khớp đủ |
| Có kiện không đọc mã | Có 5 vật thể, chỉ xác minh được 4 mã | Tổng vật lý 5, mã hợp lệ 4, một ngoại lệ nhận diện; không tự gán mã của kiện thiếu |
| Trùng nhãn trên hai vật thể | Hai kiện vật lý cùng mang K001 | Cảnh báo nhận diện trùng, giữ ngoại lệ; không kết luận chỉ có một vật thể và không chốt đủ chỉ từ số mã |
| Nhận ngoại tuyến | Kiện nhận thực tế 08:12, gửi được lúc 08:34, giờ thiết bị hợp lệ | Giữ cả hai mốc; giờ nhận không bị đổi thành giờ đồng bộ; số lượng không tăng khi gửi lại |
| Sự kiện đến sai thứ tự | Bản ghi nhận kiện tới trước bản ghi mở phiên hợp lệ | Chờ xác minh liên kết rồi xử lý; không tự tạo hồ sơ bao/chuyến ngoài phạm vi |
| Không cho trạng thái lùi | Kiện đã sang phân loại, sự kiện nhận hợp lệ đến muộn | Bổ sung lịch sử nhận nhưng không đưa trạng thái vận hành hiện tại về bước trước |
| Đổi bảng kê | Có V2 sau khi phiên đã bắt đầu theo V1 | Giữ V1, hiển thị thay đổi, chỉ áp dụng V2 theo quyết định có lưu vết; không xóa âm thầm chênh lệch |
| Nhận một phần | Đơn ba kiện chỉ có hai kiện được nhận tại kho | Hiển thị đúng phần đã nhận; không đánh dấu giao đủ hoặc tạo kết quả lần giao |
| Sửa giờ | Người có quyền sửa một giờ nhận sai | Có giờ cũ, giờ mới, lý do và người sửa; báo cáo dùng dữ liệu đã điều chỉnh nhưng lịch sử không mất |
| Chốt có chênh lệch | Kiểm đếm xong, còn hai kiện thiếu và một kiện giữ xác minh | Chốt phân biệt với khớp đủ; ngoại lệ, vị trí hàng thực tế và người phụ trách vẫn truy cập được |
| COD chưa phát sinh thu | Kiện COD được kiểm nhận tại kho | Không ghi đã thu tiền; số phải thu và số đã thu không bị thay đổi chỉ bởi thao tác mở bao |

Cần nghiệm thu cả phản hồi trên thiết bị, kết quả trung tâm và hồ sơ truy vết. Chỉ kiểm tra con số cuối trên màn hình có thể bỏ sót nhận trùng, ghi sai giờ hoặc mất ngoại lệ sau khi đồng bộ.

## 12. Báo cáo và dấu hiệu quy trình đang sai

Báo cáo phù hợp có thể nhóm theo chuyến, bao, kho, ca và phiên, nhưng luôn phải truy ngược được đến từng kiện. Các số cần phân biệt gồm: kiện kỳ vọng, kiện khớp, mã thiếu, kiện ngoài bảng kê, vật thể chưa xác minh, kiện hư hỏng, bản ghi chưa đồng bộ và vụ việc còn mở.

Để theo dõi thời gian, cần tách chờ mở bao, thời gian kiểm đếm, độ trễ đồng bộ và thời gian xử lý chênh lệch. Với tình huống trên, từ 08:00 đến 08:05 là chờ mở bao; từ 08:05 đến 08:20 là khoảng thực hiện kiểm đếm. Việc chốt lúc 08:40 không biến toàn bộ 35 phút từ lúc mở thành thời gian thao tác kiểm đếm, cũng không chứng minh các vụ việc đã được xử lý xong.

Các dấu hiệu nên đặt câu hỏi nghiệp vụ:

- Mọi kiện trong một bao có cùng một giờ nhận dù được mở và kiểm qua nhiều phút: có thể hệ thống đang sao chép giờ bao.
- Số kiện nhận tăng sau mỗi lần kết nối lại: có thể gửi lại đang bị tính như nhận mới.
- Tổng nhận luôn bằng tổng kỳ vọng nhưng thiếu danh sách mã đã thấy: có thể đang xác nhận theo bảng kê thay vì thực tế.
- Chỉ có chênh lệch ròng, không có danh sách thiếu và thừa riêng: có thể đang bù trừ sai danh tính kiện.
- Kiện ngoại lệ không có vị trí giữ hoặc người phụ trách: hàng đã được ghi nhận nhưng trách nhiệm vận hành đang đứt đoạn.
- COD tăng ngay khi mở bao: sự kiện nhận kho có thể đang bị dùng sai làm sự kiện thu tiền.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Quét bao rồi cho tất cả kiện kỳ vọng thành đã nhận | Nhầm giữ vật chứa với xác nhận nội dung; hệ thống tạo tồn kho cho kiện chưa thấy | Chỉ cập nhật lớp bao; kiện phải có sự kiện kiểm nhận riêng. Sai: nhận B260 → nhận đủ 24; đúng: chờ đối chiếu từng mã |
| Báo thiếu bằng tổng kỳ vọng trừ tổng thực tế | Bù thừa cho thiếu làm mất danh tính cần truy tìm | Báo riêng giao, hiệu hai tập; 24 kỳ vọng, 22 khớp, 1 ngoài bảng kê phải ra thiếu 2 và ngoài bảng kê 1 |
| Mỗi lần quét hoặc gửi lại đều tăng tổng nhận | Không phân biệt sự kiện gửi lại với quét mới cùng kiện; số tồn tăng giả sau kết nối lại | Cùng mã sự kiện chỉ một tác động; quét mới cùng kiện trong cùng lần bàn giao chỉ thêm dấu vết, không thêm kiện |
| Khử trùng hai nhãn giống nhau rồi bỏ qua vật thể thứ hai | Nhầm trùng dữ liệu với trùng danh tính ngoài hiện trường; làm biến mất hàng đang giữ | Lưu hai vật thể, vị trí và bằng chứng; giữ nhận diện ngoại lệ, không tự kết luận chỉ có một kiện vật lý |
| Dùng giờ đồng bộ, mở bao hoặc chốt cho mọi kiện | Chỉ có một trường giờ; che độ trễ và tạo giờ nhận cho kiện thiếu | Tách giờ sự kiện và giờ máy chủ nhận; K017 giữ 08:12/08:34, kiện chưa thấy để chưa có giờ nhận |
| Áp bảng kê mới hoặc đóng mọi vụ việc khi bấm chốt | Thiếu lịch sử phiên bản và nhầm kết thúc thao tác với giải quyết trách nhiệm | Lưu V1 cùng quyết định áp V2; chốt có chênh lệch phải còn vụ việc, người nhận xử lý và vị trí giữ |
| Tự chia COD theo tỷ lệ kiện đã về kho | Nhầm tiến độ vật lý với giao khách và giao dịch tiền; có thể ghi thu trùng hoặc thu khống | Nhận 2/3 kiện không tạo khoản thu 2/3 COD; đối chiếu lần giao, bằng chứng giao hàng, giao dịch và bảng kê thu hộ trước quyết định tài chính |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ kiện; giả định hàng hóa thông thường và thao tác được phân quyền. Ký hiệu mã trong từng bài chỉ có ý nghĩa trong bài đó.

1. **Đối chiếu cơ bản.** Bao A có bảng kê gồm C01, C02, C03, C04, C05. Sau khi kiểm tra hết bao, thấy C01, C02, C03, C05 và X01; mọi mã được xác minh, không hư hỏng. Mỗi kiện quét một lần, riêng C02 quét thêm một lần. **Đầu ra:** Lập dòng báo cáo gồm kỳ vọng, danh sách khớp, thiếu, ngoài bảng kê, tổng vật lý, tổng mã thực tế duy nhất và lượt quét; quyết định có được chốt khớp đủ không.
2. **Phân biệt vật thể với mã.** Bao B kỳ vọng P11, P12, P13. Có bốn vật thể: một mang P11, hai vật thể khác nhau cùng mang P12, một không đọc được nhãn được gắn tham chiếu tạm U01. Chỉ P11 đã được xác minh không có bất thường; chưa biết vật thể P12 nào đúng và U01 là kiện gì. **Đầu ra:** Viết báo cáo tạm tách tổng vật lý, mã quan sát được và danh tính chưa rõ; nêu kiện nào được đi tiếp, điều kiện chốt và hai yêu cầu kiểm soát nhận diện.
3. **Ngoại tuyến và sai thứ tự.** Trong cùng ngày, múi giờ kho UTC+07:00, phiên C mở thực tế 09:00 nhưng bản ghi mở phiên tới trung tâm 09:25. Q01 nhận 09:10, tới trung tâm 09:22; Q02 nhận 09:11, tới trung tâm 09:23. Q02 đã được phân loại hợp lệ lúc 09:18 theo quy trình ngoại tuyến được phép. Lúc 09:26 tất cả liên kết, quyền và giờ thiết bị đã được xác minh; lúc 09:27 thiết bị gửi lại đúng mã sự kiện nhận Q01. Chỉ có hai kiện này trong phạm vi. **Đầu ra:** Nêu xử lý trước và sau 09:25, hai cặp giờ cần lưu, trạng thái Q02 và số kiện nhận sau lần gửi lại.
4. **Tổng hợp bảng kê, nhận một phần và COD.** Phiên D mở theo V1 gồm R1, R2, R3; khi đang kiểm đếm có V2 loại R3 nhưng chưa có quyết định chấp thuận áp dụng. Thực tế chỉ có R1, R2, R9, đều xác minh được mã; R2 rách vỏ ngoài phải giữ. R1, R2, R3 thuộc vận đơn VD880 của đơn D880; khoản COD theo vận đơn là 1.200.000 đồng; chưa có lần giao khách hoặc bằng chứng giao hàng. Sổ ghi thu hiển thị 400.000 đồng, bảng kê nộp hiển thị 300.000 đồng cùng vận đơn VD880 nhưng chưa xác minh được giao dịch liên quan. Các bản ghi nhận kho đã đồng bộ, hàng đã kiểm tra hết; quy trình cho chốt có chênh lệch khi phân công đủ vụ việc. **Đầu ra:** Lập kết quả theo phiên bản có hiệu lực, xử lý trạng thái đơn và lệch tiền, liệt kê vụ việc phải bàn giao; viết bốn tiêu chí Given–When–Then cho phiên bản, số lượng, trạng thái giao và COD.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1:** Kỳ vọng 5; khớp 4 là C01, C02, C03, C05; thiếu C04; ngoài bảng kê X01. Tổng vật lý 5, mã thực tế duy nhất 5, lượt quét 6. Không chốt khớp đủ vì X01 không thay cho C04; lần quét thêm C02 không tạo kiện mới. Nếu đủ điều kiện quy trình, chỉ chốt có chênh lệch kèm vụ việc tương ứng.
2. **Bài 2:** Báo 4 vật thể, 2 chuỗi mã quan sát là P11 và P12, hai vật thể nghi trùng P12 và một vật thể tạm U01 chưa có danh tính. P13 là mã kỳ vọng chưa tìm thấy, chưa được gán cho U01; chưa thể chốt đủ danh tính hoặc tính hai vật thể P12 thành hai kiện hợp lệ cùng mã. Chỉ P11 đủ điều kiện đi tiếp theo dữ kiện. Hai kiểm soát: (a) tách và lưu vị trí, bằng chứng riêng cho hai vật thể P12 để người có quyền xác minh; (b) U01 có hồ sơ tạm, không tự tạo vận đơn hoặc lấy mã P13. Không chốt khớp đủ; việc chốt ngoại lệ, nếu được phép, vẫn phải giữ rõ các điểm chưa xác minh và người nhận xử lý.
3. **Bài 3:** Trước khi xác minh liên kết phiên, giữ sự kiện nhận đến sớm chờ kiểm tra, không tự tạo chuyến hoặc phiên thay thế. Sau 09:25 và hoàn tất xác minh lúc 09:26, ghi lịch sử nhận hợp lệ: Q01 có giờ sự kiện 09:10 và giờ trung tâm nhận 09:22; Q02 là 09:11 và 09:23, kèm ngày và UTC+07:00. Q02 vẫn ở bước đã phân loại, không lùi về vừa nhận vì lịch sử nhận tới muộn. Gửi lại cùng mã sự kiện Q01 lúc 09:27 trả kết quả cũ; tổng nhận vẫn là 2. Thứ tự dữ liệu tới không thay diễn biến vật lý đã xác minh.
4. **Bài 4:** V1 còn hiệu lực cho phiên: kỳ vọng 3, khớp R1/R2 là 2, thiếu R3, ngoài bảng kê R9 là 1, thực tế 3. R2 vẫn tính trong khớp nhưng giữ kiểm tra; R9 giữ xác minh nguồn, chỉ R1 đủ điều kiện đi tiếp theo dữ kiện. Đơn D880 mới nhận kho 2/3 kiện, không được mang kết quả giao một phần hoặc giao đủ. Chênh sổ ghi thu so với bảng kê nộp là 100.000 đồng, chỉ là dấu hiệu cần đối soát, chưa phải kết luận thất thoát hay khoản thu đã được xác nhận. Không sửa tự động 400.000 thành 300.000, không suy ra thu 800.000 từ tỷ lệ kiện, không tạo bút toán từ lần nhận kho. Chốt có chênh lệch sau khi bàn giao vụ việc R3, nguồn R9, tình trạng R2, yêu cầu điều chỉnh bảng kê và xác minh COD; đối chiếu lần giao, bằng chứng giao hàng, giao dịch tiền và bảng kê gốc trước kết luận tài chính.
   - **Tiêu chí 1:** Given phiên mở bằng V1 và V2 chưa được duyệt; When tính đối soát; Then vẫn dùng V1, giữ lịch sử V2 và không âm thầm loại R3.
   - **Tiêu chí 2:** Given hiện trường có R1, R2, R9; When chốt có chênh lệch đúng quyền; Then hiện khớp 2, thiếu R3, ngoài bảng kê R9, R2 có cờ giữ và các vụ việc chưa bị đóng.
   - **Tiêu chí 3:** Given D880 chưa có lần giao hoặc bằng chứng giao hàng; When nhận R1/R2 tại kho; Then chỉ hiển thị nhận kho 2/3, không tạo kết quả giao khách.
   - **Tiêu chí 4:** Given sổ ghi thu 400.000 và kê nộp 300.000 chưa được xác minh; When nhận kho hoàn tất; Then giữ nguyên chứng từ gốc, tạo cờ chênh 100.000 và phân công đối soát, không tự xác nhận thu hoặc điều chỉnh tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhận giữ bao và xác nhận đủ kiện bên trong phải là hai mức xác nhận khác nhau?
2. Gửi lại cùng mã sự kiện khác quét mới cùng kiện ở điểm nào, và khác hai vật thể cùng nhãn ra sao?
3. Nếu giờ thiết bị chưa đáng tin, tại sao không tự thay giờ nhận bằng giờ máy chủ tiếp nhận?
4. Khi số kiện thực tế bằng số kỳ vọng, có thể kết luận không thiếu và không thừa chưa? Vì sao?
5. Chốt phiên có chênh lệch khác đóng toàn bộ hồ sơ ngoại lệ ở điểm nào?
6. Ảnh mở bao có thay thế bằng chứng giao hàng và bảng kê thu hộ để xác nhận giao một phần, đã thu tiền không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Câu 1:** Nhận bao chứng minh vật chứa đã được bàn giao, chưa chứng minh có đủ hoặc đúng từng kiện bên trong. Trách nhiệm giữ bao và trách nhiệm xác nhận số lượng phải theo thỏa thuận; một lần quét không tự giải quyết cả hai.
2. **Câu 2:** Gửi lại cùng mã là cùng sự kiện nên chỉ có một tác động; quét mới cùng kiện là quan sát bổ sung, không tăng số kiện trong cùng lần bàn giao. Hai vật thể cùng nhãn là ngoại lệ danh tính ngoài hiện trường, phải giữ cả hai trong kiểm kê vật lý thay vì khử mất một vật thể.
3. **Câu 3:** Giờ máy chủ nhận chỉ chứng minh lúc dữ liệu tới, không chứng minh lúc nhận vật lý. Giữ cả hai nguồn giờ, gắn cờ chưa xác minh và điều chỉnh có bằng chứng; báo cáo thời gian phải thể hiện trạng thái tạm thay vì tạo độ chính xác giả.
4. **Câu 4:** Chưa. Tổng bằng nhau vẫn có thể là thiếu một mã và thừa một mã khác; chỉ đối chiếu danh tính theo bảng kê đúng phiên bản mới tách được hai nhóm.
5. **Câu 5:** Chốt phiên kết thúc hoặc xác nhận kết quả tác nghiệp tại bàn nhận; hồ sơ ngoại lệ chỉ đóng khi có kết luận và bằng chứng xử lý. Vì vậy sau chốt vẫn cần người phụ trách, vị trí hàng và tiến trình theo từng vụ việc.
6. **Câu 6:** Không. Ảnh mở bao hỗ trợ hiện trạng nhận kho, không chứng minh người nhận cuối đã nhận phần hàng nào hoặc đã trả bao nhiêu. Kết quả giao phải gắn lần giao và bằng chứng tương ứng; thu, nộp COD phải đối chiếu giao dịch và bảng kê, không suy từ số kiện về kho.

</details>

## Checklist nghiệm thu

- [ ] Quét nhận bao chỉ cập nhật lớp vật chứa; kiểm thử cho thấy các kiện chưa quan sát vẫn chưa có giờ nhận.
- [ ] Mỗi phiên lưu đúng chuyến, bao, lần đóng và phiên bản bảng kê; thay phiên bản có quyết định, lý do và lịch sử tra lại được.
- [ ] Báo cáo tách khớp, thiếu, ngoài bảng kê, vật thể chưa xác minh và tình trạng hư hỏng; tổng vật lý không bị thay bằng tổng lượt quét.
- [ ] Gửi lại cùng sự kiện, quét mới cùng kiện và hai vật thể trùng nhãn có ba kết quả kiểm soát riêng; không tăng tồn giả hoặc làm mất vật thể.
- [ ] Kiện đã nhận có giờ thực tế, giờ trung tâm nhận và nguồn giờ; kiện chưa thấy không được tự điền giờ mở hoặc chốt phiên.
- [ ] Kiểm thử mất kết nối cho thấy số chưa đồng bộ được hiển thị; bản ghi chờ liên kết được xác minh, sự kiện muộn không làm lùi trạng thái hiện tại.
- [ ] Kiện hư hỏng, ngoài bảng kê hoặc chưa rõ danh tính bị giữ đúng vị trí và chỉ được giải phóng theo quyền đã quy định.
- [ ] Chốt có chênh lệch khác khớp đủ; mọi vụ việc còn mở có bằng chứng, người nhận xử lý và đầu mối bàn giao truy cập được sau chốt.
- [ ] Nhận một phần tại kho không tự tạo lần giao, bằng chứng giao hàng hoặc giao dịch COD; ca lệch tiền tạo yêu cầu đối soát thay vì tự sửa chứng từ.
- [ ] Điều chỉnh giờ hoặc danh tính giữ được giá trị cũ, mới, lý do và người thực hiện; ảnh nhãn và dữ liệu liên hệ chỉ hiển thị cho vai trò được phép.

## Ghi nhớ

Một thiết kế tốt không chỉ cho kho bấm “đã nhận” nhanh hơn. Nó phải giữ được ranh giới giữa bao và kiện, giữa quan sát và xác nhận, giữa giờ thực tế và giờ hệ thống biết tin, đồng thời không để chốt tác nghiệp che mất chênh lệch và trách nhiệm bàn giao.

## Tài liệu tham khảo

Các đường dẫn dưới đây tới cổng tiêu chuẩn chính thức của GS1; tìm theo tên tài liệu và phiên bản cần áp dụng, không coi chúng là quy trình bắt buộc cho mọi kho.

1. [GS1 EPCIS Standard — cổng tiêu chuẩn GS1](https://www.gs1.org/standards): Tra mô hình sự kiện khả kiến, thời gian sự kiện và thời gian ghi nhận, địa điểm quét, cùng quan hệ gom hoặc tách vật chứa–kiện để thiết kế hồ sơ truy vết.
2. [GS1 Core Business Vocabulary — cổng tiêu chuẩn GS1](https://www.gs1.org/standards): Tra thuật ngữ bước nghiệp vụ như receiving, unpacking và trạng thái nghiệp vụ khi thống nhất nghĩa nhật ký giữa các đơn vị; không dùng tên bước thay cho điều kiện nghiệm thu.
3. [GS1 Global Traceability Standard — cổng tiêu chuẩn GS1](https://www.gs1.org/standards): Tra nguyên tắc sự kiện theo dõi trọng yếu và dữ liệu truy vết cần giữ qua các lần bàn giao để liên kết kiện, bên giao nhận và bằng chứng.
4. [GS1 Logistic Label Guideline — cổng tiêu chuẩn GS1](https://www.gs1.org/standards): Tra định danh đơn vị logistics bằng SSCC và vai trò nhãn trong tiếp nhận; đối chiếu thiết kế phân biệt mã vật chứa với danh tính kiện con.
