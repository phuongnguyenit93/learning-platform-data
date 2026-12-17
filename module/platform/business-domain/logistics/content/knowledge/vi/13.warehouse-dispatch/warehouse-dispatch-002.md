# Gom kiện theo nhà vận chuyển, tuyến và giờ xe nhận

> Trọng tâm bài học là gom đúng từng kiện theo nhà vận chuyển, dịch vụ, tuyến và chuyến nhận có ngày cụ thể, rồi đối chiếu kết quả nhận thực tế. Nguyên tắc cốt lõi là giữ riêng tập dự kiến, tập quét thấy và tập được đối tác xác nhận nhận; đổi kế hoạch hoặc quét mã không tự chuyển trách nhiệm và không chứng minh đã thu tiền COD.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, nhóm gom, chuyến nhận tại kho và lần giao đến khách trong một hồ sơ xuất kho.
- Xác định khóa gom, điều kiện vào nhóm và các mốc khóa danh sách cho từng nhà vận chuyển, dịch vụ và tuyến.
- Tính số kiện duy nhất và COD dự kiến theo tập thực nhận khi một chuyến chỉ nhận một phần.
- Xử lý quét trùng, sửa tuyến, dữ liệu sai thứ tự và mất kết nối mà không ghi đè lịch sử hoặc giao trùng.
- Viết quy tắc quyết định và tiêu chí nghiệm thu có bằng chứng cho việc đổi nhóm, bàn giao và đối soát COD.

## 1. Gom đúng nhóm để giao đúng trách nhiệm

Một kho đã đóng gói xong 300 kiện nhưng chưa chắc đã có 300 kiện được phép đưa lên chiếc xe đang chờ. Có kiện thuộc nhà vận chuyển khác, có kiện đi cùng hướng nhưng khác dịch vụ, có kiện đủ hàng sau hạn chốt chuyến, có kiện đang bị giữ vì sai nhãn. Nếu chỉ gom theo tên tỉnh hoặc giờ xe dự kiến đến, kho rất dễ giao nhầm, bỏ sót hoặc ghi nhận đã bàn giao khi đối tác chưa nhận.

**Gom kiện xuất kho** là xác định tập kiện đủ điều kiện phục vụ một phương án nhận hàng cụ thể, đưa chúng đến đúng khu chờ và đối chiếu từng kiện khi chuyển giao. Ba trục nhà vận chuyển, tuyến và giờ nhận phải liên kết với dịch vụ, chuyến nhận có ngày cụ thể và bằng chứng thực tế.

Bài học tập trung vào nghiệp vụ xuất kho trong chuỗi logistics. Mục tiêu không phải tìm thuật toán tối ưu tuyến xe, mà là làm rõ:

- Kiện nào được vào nhóm và vì sao kiện khác phải chờ.
- Khi nào được đổi nhóm, ai được duyệt và nhãn nào còn hiệu lực.
- Danh sách dự kiến, danh sách quét thấy và danh sách đối tác nhận khác nhau thế nào.
- Giao thiếu, quét trùng, dữ liệu đến muộn hoặc mất kết nối ảnh hưởng đến trạng thái và trách nhiệm ra sao.
- Cách giữ liên kết đến bằng chứng giao hàng và thu hộ mà không coi việc gom kiện là đã giao thành công.

> Các mã, nhà vận chuyển A/B, lịch xe, số tiền và chính sách trong tình huống dưới đây đều là dữ liệu giả định để học. Khi triển khai, phải xác nhận lại bằng hợp đồng, quy trình kho và thỏa thuận tích hợp của từng đối tác. Không có một giờ chốt hay quy tắc chia nhóm áp dụng chung cho mọi hãng.

## 2. Không gom nhầm đối tượng nghiệp vụ

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Câu hỏi mà đối tượng trả lời | Liên hệ với gom kiện |
|---|---|---|
| Đơn hàng | Khách mua những gì, số lượng và điều kiện thực hiện nào? | Một đơn có thể thành nhiều kiện, được xuất ở nhiều thời điểm nếu chính sách cho phép |
| Kiện hàng | Đơn vị vật lý cụ thể nào đang nằm ở đâu? | Là đơn vị cần xác định tư cách vào nhóm và đối chiếu khi bàn giao |
| Vận đơn | Hồ sơ vận chuyển nào gắn với dịch vụ và đối tác nào? | Cần ánh xạ rõ vận đơn chứa một hay nhiều kiện theo mô hình đối tác |
| Lần giao đến người nhận | Đã thực hiện lần tiếp cận người nhận nào và kết quả gì? | Phát sinh ở khâu giao nhận sau đó; không đồng nhất với chuyến xe đến lấy hàng tại kho |
| Chuyến nhận tại kho | Đối tác nhận hàng ở kho trong đợt nào? | Xác định cửa nhận, khoảng giờ, xe/người nhận thực tế và các nhóm được phép lên chuyến |
| Nhóm gom | Tập kiện đang được chuẩn bị theo cùng điều kiện nhận nào? | Là tập phục vụ vận hành, không làm các kiện mất định danh riêng |

Không được giả định `1 đơn = 1 kiện = 1 vận đơn = 1 lần giao`. Nếu một vận đơn có ba kiện, đọc được một mã vận đơn chưa chứng minh đã nhận đủ ba kiện. Cần biết mã vừa đọc đại diện cho kiện, vận đơn hay bao chứa, rồi áp dụng đúng quy tắc kiểm đếm.

Với đơn được phép xuất từng phần, một kiện đã bàn giao chỉ làm tăng số kiện đã bàn giao của đơn. Nó không tự chuyển toàn đơn sang “đã xuất đủ”, càng không chuyển sang “đã giao thành công”. Với đơn bắt buộc đi đủ bộ, điều kiện đủ bộ phải được kiểm tra trước khi đưa các kiện vào nhóm có thể chốt.

### 2.2. Nhóm logic không mặc nhiên là bao hoặc pallet

Hai mươi kiện cùng nhà vận chuyển và tuyến có thể nằm trên hai xe lồng. Ngược lại, một chuyến xe có thể nhận nhiều nhóm tuyến nếu phương án nhận cho phép. Vì thế phải tách:

- **Nhóm logic:** phục vụ phân loại và lập danh sách bàn giao.
- **Vị trí chờ:** làn, cửa xuất, ô sàn hoặc khu chờ thực tế.
- **Đơn vị chứa:** bao, thùng gom, pallet hoặc xe lồng có danh sách kiện con.
- **Phương tiện/chuyến nhận:** nơi hàng được đưa lên để rời kho.

Nếu quét một bao để xác nhận cả nhóm, phải có danh sách kiện con đã được kiểm chứng, trạng thái niêm phong và quy tắc được hai bên chấp nhận. Quét một biển tên làn hoặc mã nhóm không thay cho việc kiểm đếm nội dung chưa được xác nhận.

GS1 mô tả đơn vị logistics có thể là một tổ hợp hàng được lập để lưu kho hoặc vận chuyển và được nhận diện bằng SSCC. Đây là cơ sở tham khảo để phân biệt định danh đơn vị vật lý với mã nhóm kế hoạch, không phải yêu cầu mọi kho phải dùng SSCC trong mọi tình huống. [GS1: Logistics unit and identification](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-).

## 3. Thiết kế khóa gom theo điều kiện nhận thực sự

Một bộ thuộc tính dùng để lựa chọn nhóm có thể gồm:

```text
Kho xuất
+ Nhà vận chuyển chịu trách nhiệm theo dịch vụ
+ Dịch vụ vận chuyển
+ Tuyến nhận / điểm nhận tiếp theo
+ Chuyến nhận có ngày cụ thể
+ Nhóm điều kiện xử lý không được trộn
```

Đây là **mẫu thiết kế nghiệp vụ**, không phải định dạng mã bắt buộc. `group_id` nên là định danh riêng để truy vết; không dùng nguyên chuỗi tên tuyến và giờ làm định danh duy nhất rồi ghi đè khi đổi lịch.

### 3.1. Nhà vận chuyển và người đến nhận không luôn là một

Phải phân biệt nhà vận chuyển mà kho đã giao kết dịch vụ với đơn vị/nhân sự thực tế đến lấy. Nếu A sử dụng nhà thầu phụ, điều cần kiểm tra là phạm vi ủy quyền, chuyến được nhận, danh tính được xác thực và bằng chứng tiếp nhận theo thỏa thuận. Việc người lái xe nói “tôi lấy giúp A” chưa đủ để giao hàng.

Không gộp hai hãng chỉ vì họ dùng chung xe. Danh sách, trách nhiệm và xác nhận nhận hàng của từng hãng vẫn phải xác định được. Nếu đối tác cho phép một biên bản chung, biên bản phải tách rõ phần kiện và người đại diện của từng bên.

### 3.2. Tuyến là mã thuộc phạm vi của đối tác

Tên “Đông” của A không chắc là cùng phạm vi với “Đông” của B. Một tuyến có thể thể hiện điểm trung chuyển tiếp theo chứ không phải địa chỉ cuối cùng của khách. Hồ sơ tuyến cần chỉ ra:

- Nhà vận chuyển và dịch vụ được phép sử dụng.
- Điểm nhận tiếp theo hoặc vùng phục vụ có hiệu lực.
- Thời điểm áp dụng phiên bản phân tuyến.
- Điều kiện ngoại lệ như hàng cồng kềnh hoặc yêu cầu xử lý riêng.

BA phải hỏi: kho phân theo đích cuối, bưu cục nhận, điểm trung chuyển hay tuyến lấy hàng? Nếu các bên hiểu khác nhau, hai màn hình cùng ghi “tuyến Đông” vẫn có thể dẫn đến giao sai xe.

### 3.3. Giờ nhận phải gắn với ngày và chuyến

“Xe 16 giờ” không đủ để phân biệt chuyến hôm nay với chuyến ngày mai hoặc xe bổ sung cùng giờ. Cần mã chuyến, ngày hoạt động, múi giờ, cửa nhận và tình trạng xác nhận lịch.

Những kiện có cùng bộ thuộc tính gom chưa chắc được xếp vào cùng một đơn vị chứa. Phải kiểm tra tương thích vật lý, sức chứa, tải trọng, khả năng giữ điều kiện hàng và quy định của đối tác. Các phép kiểm tra này nhằm tránh dồn hàng không thể nhận, không phải để thiết kế kỹ thuật xếp xe.

## 4. Điều kiện vào nhóm và các mốc chốt

### 4.1. Cổng đủ điều kiện

Trước khi cho kiện vào nhóm có thể bàn giao, phải kiểm tra ít nhất:

| Nhóm điều kiện | Bằng chứng cần nhìn thấy | Không đạt thì làm gì? |
|---|---|---|
| Đóng gói | Kiện đã đóng, kiểm tra cần thiết đã đạt | Giữ ở luồng xử lý, không cộng vào số sẵn sàng |
| Định danh | Mã kiện duy nhất, ánh xạ đúng vận đơn, nhãn có hiệu lực | Cách ly lỗi nhãn/mã, xử lý trước khi quét vào làn |
| Dịch vụ và tuyến | Đối tác, dịch vụ, tuyến hợp lệ tại thời điểm quyết định | Đưa vào hàng chờ phân tuyến hoặc xin đổi phương án |
| Hạn chế vận hành | Không bị giữ; điều kiện nhận và hàng hóa tương thích | Ghi lý do giữ, chủ xử lý và điều kiện giải phóng |
| Chuyến nhận | Chuyến còn nhận bổ sung, có xác nhận khả năng nhận | Chọn chuyến phù hợp khác hoặc tạo ngoại lệ được duyệt |
| Quan hệ với kiện khác | Được phép đi lẻ hay phải đủ bộ | Giữ toàn bộ bộ nếu quy tắc yêu cầu đi cùng |

Có thể lập dự kiến cho kiện chưa sẵn sàng để ước tính tải, nhưng phải hiển thị riêng “dự kiến” và “đủ điều kiện”. Không để dự kiến trở thành số lượng cam kết bàn giao mà không có bước xác nhận.

### 4.2. Không dùng một thời điểm cho mọi việc

| Mốc | Ý nghĩa | Hệ quả khi trễ |
|---|---|---|
| Mục tiêu đưa ra khu chờ | Giúp bố trí nhân sự, vị trí và kiểm tra trước chuyến | Cảnh báo rủi ro; có thể vẫn kịp nếu chưa vượt hạn bắt buộc |
| Hạn bổ sung/khóa danh sách | Chốt tập kiện dự kiến để hai bên đối chiếu | Không thêm ngầm vào bản đã khóa; phải dùng quy trình bổ sung/phiên bản mới nếu được phép |
| Khoảng giờ đối tác nhận | Khoảng thực hiện tiếp nhận theo lịch | Cần ghi thời gian thực tế và xử lý nhận sớm/muộn theo thỏa thuận |
| Hoàn tất bàn giao thực tế | Chốt các kiện đã được nhận bằng chứng cứ hợp lệ | Là căn cứ trạng thái trách nhiệm theo quy tắc đã thống nhất |
| Xe rời kho thực tế | Xác định rời cơ sở, khác với chỉ đưa lên xe | Hữu ích để xác minh hàng còn ở kho hay đã rời đi |

Không tự dời hạn khóa danh sách chỉ vì xe đến muộn. Việc nhận thêm có thể ảnh hưởng đến chứng từ, sức chứa và thời gian xử lý của điểm trung chuyển. Nếu cho phép, cần người có quyền duyệt, lý do, tập kiện bổ sung và xác nhận đối tác.

Tương tự, tải danh sách lên hệ thống hãng không tự chứng minh hãng đã nhận vật lý. GS1 CBV phân biệt các bước đưa ra khu chờ xuất, xếp lên phương tiện và rời đi; cách phân biệt này hữu ích để không dồn mọi việc vào một nhãn “shipping”. Các mốc và điều kiện đổi trách nhiệm của kho vẫn phải được quy định riêng. [GS1 Core Business Vocabulary, mục Business step](https://ref.gs1.org/standards/cbv/).

## 5. Quy trình gom, đối chiếu và bàn giao

```mermaid
flowchart TD
    A["Kiện hoàn tất đóng gói"] --> B{"Đủ điều kiện xuất?"}
    B -->|Không| C["Giữ và ghi lý do xử lý"]
    B -->|Có| D["Chọn đối tác, dịch vụ, tuyến, chuyến"]
    D --> E["Đưa vào đúng khu chờ và quét xác nhận"]
    E --> F["Khóa phiên bản danh sách dự kiến"]
    F --> G["Đối chiếu với người nhận được phép"]
    G --> H{"Kết quả từng kiện"}
    H -->|Được nhận| I["Lưu bằng chứng bàn giao"]
    H -->|Chưa nhận hoặc bị từ chối| J["Giữ tại kho và xác định phương án mới"]
    I --> K["Đối soát tập đã nhận và trách nhiệm"]
    J --> K
```

### 5.1. Bước 1: Chọn nhóm, chưa chuyển trách nhiệm

Hệ thống hoặc điều phối viên chọn nhóm dựa trên dữ liệu đủ điều kiện và phiên bản phân tuyến. Tại bước này kiện vẫn có thể ở khu đóng gói. Cần biết ai tạo quyết định, khi nào và theo quy tắc nào.

Một kiện không được đồng thời có hai tư cách thành viên đang hiệu lực cho hai chuyến nhận thay thế nhau. Nếu nhiều người cùng kéo kiện vào nhóm, kết quả cuối phải có một chủ sở hữu kế hoạch rõ ràng; bên còn lại thấy quyết định xung đột thay vì âm thầm tạo bản sao.

### 5.2. Bước 2: Xác nhận hiện diện ở đúng khu chờ

Nhân viên quét mã kiện và vị trí chờ. Hệ thống đối chiếu vị trí với nhà vận chuyển, dịch vụ, tuyến và chuyến dự kiến. Sai làn phải hiện rõ nơi cần đưa đến, không chỉ báo “thành công” vì mã kiện tồn tại.

Việc in thêm nhãn hoặc quét lại mã không sinh thêm kiện. Nếu cần thay nhãn, giữ liên kết định danh kiện, phiên bản nhãn và bằng chứng thu hồi/che nhãn cũ theo quy trình để tránh hai tuyến cùng được nhìn thấy trên một kiện.

### 5.3. Bước 3: Khóa danh sách có phiên bản

Danh sách bàn giao dự kiến cần có mã, phiên bản, thời điểm khóa, danh sách mã kiện và các tổng kiểm soát. Các tổng này có thể gồm số kiện, trọng lượng phù hợp phương pháp đo, và số tiền COD dự kiến, nhưng không thay thế danh sách định danh.

Sau khi khóa, không xóa âm thầm một kiện để làm cho số dự kiến khớp số nhận. Kiện bị giữ lại phải được thể hiện trong kết quả đối chiếu. Nếu sửa trước khi nhận, phải xác định bản nào bị thay thế và bảo đảm cả kho lẫn đối tác đang dùng đúng bản mới.

### 5.4. Bước 4: Ghi kết quả theo từng kiện

Tối thiểu cần tách ba tập:

```text
E = tập kiện thuộc danh sách dự kiến đã khóa
S = tập kiện được quan sát/quét trong buổi đối chiếu
A = tập kiện có xác nhận nhận hợp lệ của đối tác

Chưa được nhận = E \ A
Phát sinh ngoài danh sách = S \ E
Đã quét nhưng chưa có xác nhận nhận = S \ A
```

Trong quy trình chuẩn không có bổ sung ngoài danh sách, `A` phải là tập con của `E`. Nếu cho phép bổ sung, phải có danh sách bổ sung hợp lệ hoặc bản dự kiến mới trước khi chấp nhận chúng vào kết quả. Tập hợp tính theo mã kiện duy nhất, không theo số dòng quét.

`S` không nhất thiết bằng `A`: nhân viên có thể đã quét một kiện bị từ chối vì rách bao, hoặc đã quét sai làn. Ngược lại, phát hiện bằng chứng nhận mà không có bản ghi quét dự kiến là một ngoại lệ cần xác minh, không được tự phủ nhận bằng chứng chỉ vì thiếu một dòng nhật ký.

### 5.5. Bước 5: Kết thúc buổi nhận, không kết thúc mọi ngoại lệ

Buổi nhận có thể đóng với kết quả “nhận một phần”. Những kiện chưa nhận vẫn có người chịu trách nhiệm, vị trí giữ và bước xử lý tiếp theo. Chốt biên bản một phần không được làm chúng biến mất khỏi tồn kho vận hành.

Theo quy trình giả định trong bài, kiện chỉ được coi là đã bàn giao khi có xác nhận tiếp nhận từng kiện, gắn với đúng người nhận được phép và phiên bản danh sách. Kho phải thống nhất loại bằng chứng có giá trị: ký biên bản, xác nhận điện tử, đối chiếu quét hai bên hoặc tổ hợp đã thỏa thuận. Không suy ra điều kiện chuyển trách nhiệm pháp lý chỉ từ tên trạng thái trên phần mềm.

## 6. Dữ liệu cần đủ để giải thích một quyết định gom

Không cần đưa toàn bộ dữ liệu khách hàng lên màn hình làn xuất. Cần đúng dữ liệu để phân loại và truy trách nhiệm:

| Cụm dữ liệu | Các thông tin quan trọng | Mục đích nghiệp vụ |
|---|---|---|
| Kiện và vận đơn | Mã kiện, mã vận đơn, quan hệ với đơn, số kiện thành phần nếu có | Không bỏ sót hoặc cộng trùng |
| Định tuyến | Đối tác, dịch vụ, tuyến/điểm nhận, phiên bản và hiệu lực | Giải thích vì sao kiện vào nhóm này |
| Chuyến nhận | Mã chuyến, ngày, khoảng nhận, hạn khóa, cửa xuất | Không ghép nhầm ngày hoặc chuyến |
| Thành viên nhóm | Nhóm cũ/mới, thời điểm hiệu lực, trạng thái, người quyết định | Theo dõi đổi nhóm và hủy tư cách cũ |
| Hiện diện vật lý | Vị trí chờ, mã bao/pallet nếu có, thời điểm kiểm tra | Đối chiếu kế hoạch với kiện thật |
| Sự kiện | Mã sự kiện, loại thao tác, thời gian xảy ra, thời gian nhận dữ liệu, nguồn/người quét | Phân biệt trùng, chậm và sai thứ tự |
| Bàn giao | Danh sách/phiên bản, mã kiện được nhận/từ chối, lý do, người giao/nhận, liên kết bằng chứng | Xác định phần đã chuyển giao |
| COD | Số tiền cần thu theo đơn vị đã thỏa thuận, tiền tệ, phiên bản chỉ dẫn thu | Tránh mất hoặc nhân đôi nghĩa vụ thu hộ khi tách kiện |

Danh sách bàn giao chứa COD dự kiến chỉ là chỉ dẫn kiểm soát. Nó chưa phải bảng kê tiền đã thu. Bằng chứng giao hàng cho khách, kết quả lần giao và bảng kê COD sẽ phát sinh sau; các bản ghi đó phải lần ngược được về đúng kiện/vận đơn xuất ở đây.

GS1 EPCIS phân biệt thời gian sự kiện được khai báo là đã xảy ra (`eventTime`) với thời gian kho dữ liệu ghi nhận (`recordTime`). Bài học vận dụng sự phân biệt này để yêu cầu lưu cả thời điểm thao tác và thời điểm nhận dữ liệu, không yêu cầu hệ thống phải triển khai EPCIS mới xử lý được quét ngoại tuyến. [GS1 EPCIS, mục EPCISEvent](https://ref.gs1.org/standards/epcis/2.0.1/).

## 7. Sản phẩm mẫu: sáu kiện, ba đợt nhận

### 7.1. Dữ kiện và quy tắc của kho giả định

Ngày 18/06/2026, kho WH-HCM làm việc theo UTC+07:00. A và B là hai nhà vận chuyển giả định. Tuyến `A-D` đi điểm trung chuyển Đông của A, `A-T` đi điểm trung chuyển Tây của A; `B-D` là tuyến riêng của B, không được coi là `A-D`.

A cho phép cùng chuyến nhận nhiều nhóm tuyến đã tách rõ. Mỗi kiện trong ví dụ có một vận đơn riêng. Kho cho phép đơn O101 xuất và giao từng phần; COD của đơn được phân bổ cố định theo từng kiện, tổng cộng 500.000 đồng. Các đơn còn lại chỉ có một kiện. Không có phí hay khoản khấu trừ COD trong số liệu bài này.

| Chuyến nhận | Mục tiêu vào khu chờ | Khóa danh sách | Khoảng đối tác nhận | Xe dự kiến rời kho |
|---|---|---|---|---|
| A-1806-1600 | 15:25 | 15:35 | 15:40–16:00 | 16:10 |
| B-1806-1630 | 15:55 | 16:05 | 16:10–16:30 | 16:40 |
| A-1806-1800 | 17:25 | 17:35 | 17:40–18:00 | 18:10 |

Hạn khóa danh sách là hạn bắt buộc trong tình huống này; mục tiêu vào khu chờ là mốc điều hành. Không có quyền thêm kiện sau khóa trong các buổi nhận dưới đây.

| Kiện | Đơn / vận đơn | Đối tác / dịch vụ | Tuyến ban đầu | Hoàn tất đóng gói | COD dự kiến |
|---|---|---|---|---|---:|
| K01 | O101 / W-A101 | A / tiêu chuẩn | A-D | 15:10 | 300.000 đ |
| K02 | O101 / W-A102 | A / tiêu chuẩn | A-D | 15:12 | 200.000 đ |
| K03 | O102 / W-A103 | A / tiêu chuẩn | A-T | 15:16 | 0 đ |
| K04 | O103 / W-B104 | B / nhanh | B-D | 15:30 | 400.000 đ |
| K05 | O104 / W-A105 | A / tiêu chuẩn | A-D | 15:38 | 50.000 đ |
| K06 | O105 / W-A106 | A / tiêu chuẩn | A-D | 15:20 | 100.000 đ |

Tổng sáu kiện có COD dự kiến 1.050.000 đồng. Đây không phải tiền đã thu. Tại thời điểm gom chưa có lần giao đến khách nào.

### 7.2. Quyết định trước khi khóa

1. K01 và K02 vào nhóm A, tiêu chuẩn, A-D, chuyến A-1806-1600.
2. K03 vào nhóm A, tiêu chuẩn, A-T, cùng chuyến nhưng không cùng nhóm tuyến với K01.
3. K04 vào nhóm B, nhanh, B-D, chuyến B-1806-1630. Không kéo sang chuyến A dù cùng hướng địa lý.
4. K05 chỉ sẵn sàng lúc 15:38, sau khóa 15:35. Kiện này không đủ điều kiện vào danh sách A-1806-1600; được dự kiến cho A-1806-1800 sau khi kiểm tra các điều kiện còn lại.
5. Lúc 15:28, điều phối phê duyệt sửa tuyến K06 từ A-D sang A-T do phát hiện điểm trung chuyển đúng là Tây. K06 đã ở khu chờ từ 15:23; nhân viên thay nhãn theo quy trình và quét xác nhận sang làn A-T lúc 15:30. Bản danh sách khóa lúc 15:35 dùng tuyến mới.

Đổi tuyến K06 trước khóa không chỉ là sửa một ô trên màn hình. Phải hết hiệu lực tư cách cũ, có tư cách mới, xác nhận vị trí vật lý, xử lý nhãn cũ và giữ lịch sử phê duyệt. Nếu chưa làm xong trước khóa, không tự coi K06 đã sẵn sàng ở đúng tuyến.

### 7.3. Danh sách dự kiến và kết quả nhận một phần

Danh sách A-1806-1600 phiên bản 2 khóa lúc 15:35:

| Nhóm | Kiện dự kiến | Số kiện | COD dự kiến |
|---|---|---:|---:|
| A / tiêu chuẩn / A-D | K01, K02 | 2 | 500.000 đ |
| A / tiêu chuẩn / A-T | K03, K06 | 2 | 100.000 đ |
| **Tổng** | **K01, K02, K03, K06** | **4** | **600.000 đ** |

Trong buổi nhận, A thông báo sức chứa sử dụng thực tế chỉ còn ba kiện do một phần khoang không sử dụng được. Điều phối và đối tác thống nhất nhận K01, K03, K06; K02 bị từ chối với lý do thiếu sức chứa. Đây là ngoại lệ tại buổi nhận, không phải xóa K02 khỏi lịch sử danh sách đã khóa.

Kết quả xác nhận hợp lệ:

```text
E = {K01, K02, K03, K06}
S = {K01, K02, K03, K06}
A = {K01, K03, K06}
E \ A = {K02}
S \ E = {}
S \ A = {K02}
```

Số dự kiến là 4, số quét thấy duy nhất là 4, số được nhận là 3. COD dự kiến gắn với ba kiện được nhận là 400.000 đồng, không phải 600.000 đồng. Phần 200.000 đồng của K02 đi theo phương án vận chuyển tiếp theo của chính K02; nó không được chuyển sang nghĩa vụ thu hộ của K01.

Sau khi xác nhận K02 vẫn tại kho, điều phối kết thúc tư cách của K02 ở chuyến cũ và đưa vào nhóm A-D của chuyến A-1806-1800 cùng K05. Không tạo vận đơn mới chỉ vì lỡ đợt nhận nếu đối tác không yêu cầu thay vận đơn.

| Chuyến | Kiện được nhận cuối cùng | Số kiện | COD dự kiến theo kiện nhận |
|---|---|---:|---:|
| A-1806-1600 | K01, K03, K06 | 3 | 400.000 đ |
| B-1806-1630 | K04 | 1 | 400.000 đ |
| A-1806-1800 | K02, K05 | 2 | 250.000 đ |
| **Cả ngày** | **Sáu mã kiện khác nhau** | **6** | **1.050.000 đ** |

Tổng cả ngày không lấy số 4 dự kiến của chuyến đầu cộng 1 cộng 2 thành 7 kiện. Muốn tính số bàn giao phải dùng tập xác nhận nhận hợp lệ; muốn tính số dự kiến phải giữ định nghĩa khác. Một kiện có thể xuất hiện trong lịch sử hai kế hoạch nhưng chỉ được nhận một lần trên chặng xuất đang xét.

### 7.4. Liên kết đến giao từng phần và COD

Ngày 19/06, K01 giao thành công lần 1, có bằng chứng giao hàng hợp lệ và thu 300.000 đồng. K02 giao lần 1 không thành công, không thu tiền. O101 lúc đó là đơn giao một phần, không phải hoàn tất. Ngày 20/06, K02 giao thành công lần 2 và thu 200.000 đồng. Tổng thu của O101 là 500.000 đồng, không phải 500.000 đồng cho mỗi lần giao hay mỗi vận đơn.

Bằng chứng giao hàng phải xác định đúng kiện/vận đơn và lần giao. Nhật ký quét ở làn xuất kho chỉ chứng minh hoạt động tại kho, không thay bằng chứng khách đã nhận hàng. Giao không thành công lần 1 cũng không tự kéo K02 trở lại trạng thái “chưa bàn giao tại kho”.

Ở một kỳ đối soát giả định sau khi K01 và K06 đều đã giao và thu đúng, bảng kê COD R17 có hai dòng thu hợp lệ 300.000 và 100.000 đồng. Theo giả định không khấu trừ phí, số phải nhận là 400.000 đồng nhưng khoản chuyển tiền đối chiếu chỉ có 390.000 đồng. Chênh thiếu là 10.000 đồng. Cần mở ngoại lệ tiền với tham chiếu hai giao dịch thu và khoản chuyển; không đổi hai kiện về “chưa giao”, cũng không sửa danh sách bàn giao để làm mất khoản thiếu.

Bảng kê COD R17 là kỳ đối soát tiền, không phải chính chuyến nhận A-1806-1600. Giữ quan hệ truy vết để tra cứu, nhưng không ép mọi kỳ thu hộ trùng với một chuyến xe lấy hàng.

### 7.5. Bộ quyết định đầu ra và lý do thiết kế

Bộ hồ sơ mẫu hoàn chỉnh gồm bảng phân nhóm ở mục 7.2, danh sách khóa và kết quả thực nhận ở mục 7.3, liên kết giao hàng/tiền ở mục 7.4 cùng bảng quyết định dưới đây. Mỗi dòng phải truy được mã kiện, phiên bản danh sách và bằng chứng tương ứng; không chỉ lưu các tổng cuối ngày.

| Điều kiện trong ca mẫu | Quyết định đầu ra | Bằng chứng hoặc tổng kiểm soát |
|---|---|---|
| K06 đổi A-D sang A-T trước 15:35 | Dùng tuyến A-T trong danh sách phiên bản 2; kết thúc tư cách nhóm cũ | Duyệt lúc 15:28, thay nhãn và quét làn A-T lúc 15:30 |
| K05 sẵn sàng sau khóa, không có quyền nhận bổ sung | Không đưa vào A-1600; lập kế hoạch A-1800 | Giờ đóng gói 15:38 và hạn khóa 15:35 được giữ nguyên |
| K02 có trong danh sách nhưng A từ chối do sức chứa | Chốt A-1600 nhận một phần; K02 chưa bàn giao và phải xác minh còn tại kho | Giữ E có bốn kiện, A có ba kiện; 200.000 đồng COD vẫn thuộc K02 |
| K02 được xác minh còn tại kho và đủ điều kiện chuyến sau | Hết hiệu lực kế hoạch cũ, đưa K02 cùng K05 sang A-1800 | Chỉ một tư cách chuyến thay thế có hiệu lực; danh sách nhận sau có hai kiện |
| Sau giao, R17 có thu hợp lệ 400.000 đồng nhưng chuyển 390.000 đồng | Mở ngoại lệ thiếu 10.000 đồng, không đảo trạng thái giao hàng | Hai giao dịch thu, bảng kê R17 và tham chiếu tiền chuyển được liên kết |

Ba lựa chọn thiết kế cần giải thích được:

1. **Giữ danh sách khóa bất biến theo phiên bản:** nhờ vậy nhìn thấy K02 từng được dự kiến nhưng bị từ chối, thay vì sửa tổng dự kiến thành ba để che mất ngoại lệ.
2. **Dùng mã kiện và xác nhận nhận làm đơn vị đối chiếu:** một đơn nhiều kiện hoặc nhiều dòng quét vẫn không tạo thêm hàng thật; số thực nhận 3 + 1 + 2 bằng sáu kiện duy nhất.
3. **Tách kế hoạch, quyền giữ hàng và luồng tiền:** K02 lỡ chuyến không làm nghĩa vụ 200.000 đồng chuyển sang K01; R17 thiếu tiền cũng không phủ nhận bằng chứng hàng đã giao.

Nhánh biên quan trọng là K02 đã được đối tác nhận nhưng bằng chứng đến muộn: khi đó không được áp dụng dòng “chuyển sang A-1800” chỉ vì màn hình trung tâm chưa cập nhật. Phải đối chiếu vị trí và bằng chứng với cửa xuất, giữ xung đột để xử lý trước khi tạo phương án thay thế.

## 8. Nhật ký quét không phải bộ đếm và thứ tự đến không phải thứ tự nghiệp vụ

### 8.1. Ví dụ các sự kiện gây hiểu nhầm

Các dòng sau là dữ liệu minh họa trong cùng buổi nhận A-1806-1600:

| Mã sự kiện | Kiện | Xảy ra | Hệ thống nhận | Nội dung | Cách xử lý nghiệp vụ |
|---|---|---|---|---|---|
| E201 | K01 | 15:42:00 | 15:42:01 | Quét đối chiếu tại cửa xuất | Ghi một lần hiện diện trong tập S |
| E201, gửi lại | K01 | 15:42:00 | 15:42:08 | Thiết bị gửi lại cùng sự kiện | Không tăng số kiện, không thêm nghĩa vụ COD |
| E202 | K02 | 15:43:00 | 15:43:01 | Quét đối chiếu tại cửa xuất | Có trong S; chưa suy ra được nhận |
| E203 | K02 | 15:43:05 | 15:43:06 | Nhân viên quét lại cùng kiện, mã sự kiện khác | Giữ dấu vết thao tác, S vẫn chỉ có một K02 |
| E204 | K06 | 15:26:00 | 16:02:00 | Quét ngoại tuyến ở làn A-D cũ | Lưu lịch sử; không ghi đè tuyến A-T đã sửa và xác minh |
| E205 | K03 | 15:44:00 | 16:20:00 | Quét xếp hàng lên xe, đồng bộ muộn | Đối chiếu với bằng chứng nhận hợp lệ lúc 15:56; không kéo lùi trạng thái |

Tập S đầy đủ của buổi nhận còn có các quan sát K03 và K06 ở đúng vị trí. Bảng chỉ chọn những dòng giúp phân tích ngoại lệ, không phải toàn bộ nhật ký.

Hai loại trùng cần phân biệt: gửi lại cùng sự kiện và hai thao tác thực sự trên cùng kiện. Cả hai đều không sinh kiện thứ hai. Tuy nhiên không được xóa mọi sự kiện về cùng mã kiện: quét chuyển làn, quét xếp xe và xác nhận nhận là những hành động khác nhau có giá trị điều tra.

### 8.2. Quy tắc khi cập nhật sai thứ tự

Với E204, hệ thống nhận dữ liệu sau khi K06 đã có tuyến mới và đã bàn giao. Không lấy bản ghi đến cuối làm “sự thật mới nhất”. Cần xem thời gian xảy ra, phiên bản phân tuyến, thao tác chuyển làn và bằng chứng tiếp nhận. Nếu đồng hồ thiết bị đáng ngờ hoặc hai nguồn mâu thuẫn, giữ sự kiện ở trạng thái cần xác minh thay vì tự đổi tuyến đã hoàn tất.

Với E205, hàng thực tế đã được nhận lúc 15:56 theo bằng chứng hợp lệ nhưng một bản quét trước đó đến muộn. Sau đối chiếu, có thể bổ sung lịch sử mà không phát sinh lần bàn giao thứ hai, không cộng lại số kiện hoặc COD, không hạ trạng thái về “đang xếp xe”.

Nếu nhận được thông tin giao thành công trước thông tin tiếp nhận ở mạng lưới đối tác, cần kiểm tra quan hệ định danh, nguồn bằng chứng và dữ liệu còn chờ. Không bịa các sự kiện trung gian chỉ để vẽ đủ chuỗi. Một chuỗi thiếu dữ liệu và một nghiệp vụ không hợp lệ là hai trường hợp cần phân loại riêng.

### 8.3. Mất kết nối trong lúc xe đang nhận

Quy trình dự phòng phải nói rõ kho có được giao khi ngoại tuyến hay không. Có hai lựa chọn nghiệp vụ hợp lệ tùy thỏa thuận: tạm dừng, hoặc tiếp tục bằng cơ chế bằng chứng dự phòng đã phê duyệt. Không mặc định cứ lưu trên thiết bị là đã được đối tác nhận.

Nếu được phép tiếp tục, cần tối thiểu:

- Bản danh sách và phiên bản được dùng, phạm vi kiện và người được thực hiện.
- Bằng chứng nhận có thể kiểm tra lại, thời gian thực tế và mã định danh tránh ghi trùng.
- Hiển thị rõ “đã ghi tại thiết bị/chờ đồng bộ” khác với “đã được hệ thống xác nhận”.
- Khi có mạng, đối chiếu từng kiện, phát hiện xung đột với thay đổi tuyến hoặc lần giao khác, rồi mới xác nhận dữ liệu chính thức.
- Chủ xử lý và hạn xử lý nếu dữ liệu không đồng bộ hoặc bằng chứng hai bên không khớp.

Không tiếp tục giao một kiện sang chuyến khác chỉ vì màn hình trung tâm chưa thấy xác nhận từ thiết bị ngoại tuyến. Phải kiểm tra vị trí và bằng chứng tại cửa xuất trước khi quyết định để tránh giao trùng về mặt hồ sơ hoặc mất kiểm soát kiện thật.

## 9. Quy tắc đổi nhóm và xử lý ngoại lệ

| Tình huống | Quyết định cần áp dụng | Dấu vết không được mất |
|---|---|---|
| Đổi tuyến trước khóa | Hết hiệu lực thành viên cũ, phân nhóm mới, xử lý nhãn và vị trí | Quy tắc/phiên bản cũ-mới, người duyệt, lần quét xác minh |
| Đổi tuyến sau khóa nhưng chưa nhận | Giữ lại hoặc dùng bổ sung được phép; hai bên thống nhất bản có hiệu lực | Danh sách cũ và thay đổi được chấp thuận |
| Một phần kiện bị từ chối | Chỉ xác nhận tập thực nhận; kiện còn lại ở luồng giữ/xử lý | Mã kiện, lý do, người xác nhận, vị trí lưu |
| Kiện không có trong danh sách xuất hiện ở cửa | Cách ly khỏi luồng nhận cho đến khi xác minh | Mã kiện thật và nguồn thao tác, không chỉ số lượng thừa |
| Xe đến sớm | Kiểm tra nhóm đã sẵn sàng và quyền nhận; không lấy giờ đến làm bằng chứng đủ điều kiện | Giờ thực tế và phạm vi nhận được duyệt |
| Xe trễ hoặc hủy | Giữ an toàn, xác định chuyến thay thế và tác động đến cam kết | Lịch cũ-mới, nguyên nhân, nhóm bị ảnh hưởng |
| Kiện đã được nhận nhưng cần đổi phương án | Mở luồng điều chỉnh với bên đang giữ hàng; không đơn thuần kéo thả về kho | Bằng chứng nhận ban đầu và xử lý điều chỉnh |
| Lệch tiền COD sau giao | Đối chiếu giao dịch thu với bảng kê và tiền thực nhận | POD, lần giao, chỉ dẫn thu hợp lệ, chênh lệch và chủ xử lý |

Một thay đổi kế hoạch không làm thay đổi vị trí vật lý. Một thay đổi vị trí cũng không tự sửa dịch vụ hoặc vận đơn. Khi xác định ngoại lệ đã xử lý xong, cần đủ cả quyết định đúng và bằng chứng thực hiện.

## 10. Tiêu chí nghiệm thu gắn với vận hành

Các tiêu chí dưới đây là mẫu cho tình huống giả định, cần chuyển thành ca kiểm thử theo quy trình thực của kho.

| Tiền đề | Khi thực hiện | Kết quả cần nghiệm thu |
|---|---|---|
| K04 thuộc B/nhanh/B-D | Quét vào làn A-D của A | Không xác nhận đúng làn; chỉ rõ nhóm đích hợp lệ và không thêm vào tập dự kiến của A |
| K05 chỉ sẵn sàng 15:38, danh sách A-1600 đã khóa 15:35 | Chọn bổ sung vào chuyến đầu | Từ chối bổ sung theo chính sách ví dụ; có thể dự kiến chuyến sau, không đổi lùi thời gian đóng gói |
| K06 đã đổi sang A-T và đã quét đúng làn | E204 ở A-D cũ đến lúc 16:02 | Không đổi ngược tuyến/vị trí hiện tại; giữ sự kiện và lý do xử lý |
| E201 đã được ghi nhận | Thiết bị gửi lại E201 rồi nhân viên quét K01 lần nữa | Số kiện duy nhất không tăng; nghĩa vụ COD K01 vẫn 300.000 đồng |
| Danh sách A-1600 có bốn kiện, chỉ ba kiện được đối tác nhận | Đóng buổi nhận | Kết quả nhận một phần; K02 vẫn truy được tại kho, không bị ghi là đã bàn giao |
| K02 đã được bố trí lại chuyến A-1800 sau xác minh giữ lại | Một người khác đồng thời thêm K02 vào chuyến thay thế khác | Chỉ một kế hoạch thay thế có hiệu lực; có thông báo xung đột và lịch sử quyết định |
| K01 giao thành công, K02 giao lần 1 không thành công | Tổng hợp kết quả đơn O101 | Đơn giao một phần, tiền thu hiện có 300.000 đồng; không đóng đủ 500.000 đồng |
| Bảng kê R17 hợp lệ 400.000 đồng, tiền nhận 390.000 đồng, không khấu trừ phí | Đối soát COD | Ngoại lệ thiếu 10.000 đồng; trạng thái giao của K01/K06 không bị đảo để làm khớp tiền |

Ngoài màn hình cuối cùng, người nghiệm thu phải kiểm tra danh sách mã kiện, các bản chứng từ có hiệu lực và nhật ký. Một giao diện hiện “3/3 thành công” vẫn sai nếu hệ thống đã tự xóa kiện thứ tư khỏi danh sách dự kiến.

## 11. Những câu hỏi BA phải chốt với kho và đối tác

Không cần hỏi lại lý thuyết mô hình hóa chung. Cần chốt các điểm có thể khiến hàng bị giao nhầm hoặc tranh chấp:

1. Tuyến trong nhãn là tuyến nào, ai phát hành và khi nào thay đổi có hiệu lực?
2. Được gộp nhiều tuyến/dịch vụ lên cùng chuyến không; nếu có, mức tách danh sách và khu vực vật lý là gì?
3. Hạn bắt buộc nào khác với mục tiêu điều hành? Ai có quyền nhận thêm sau chốt và đối tác xác nhận bằng cách nào?
4. Kiện được coi là đã nhận dựa trên sự kiện/bằng chứng nào? Đã xếp lên xe nhưng bị trả xuống xử lý ra sao?
5. Một đơn hoặc một vận đơn nhiều kiện có được nhận từng phần không? Tiền COD được phân bổ theo đơn vị nào?
6. Khi dùng bao/pallet, điều kiện nào cho phép suy ra đã nhận các kiện con? Khi niêm phong không nguyên vẹn phải mở kiểm đếm thế nào?
7. Người nhận thay có được phép nhận không, và ai xác minh phạm vi ủy quyền?
8. Khi mất mạng, kho dừng hay dùng dự phòng? Ai quyết định và khi nào phải hoàn tất đối chiếu?
9. Khi đổi chuyến, thay đổi nào cần thông báo vận hành ở điểm nhận tiếp theo? Tác động đến cam kết giao được đánh giá ở đâu?

Kết quả phân tích nên làm rõ các quy tắc này trong danh sách quyết định, kết quả bàn giao theo kiện, xử lý ngoại lệ và tiêu chí nghiệm thu. Không chỉ dừng ở yêu cầu “hỗ trợ gom tự động”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gom chỉ theo tỉnh hoặc tên “tuyến Đông” | Giao nhầm hãng/dịch vụ vì mã tuyến chỉ có nghĩa trong phạm vi đối tác | Đối chiếu đủ kho, hãng, dịch vụ, mã tuyến và chuyến có ngày; K04 của B không vào A-D |
| Dùng “xe 16 giờ” làm định danh chuyến | Kiện hôm nay bị ghép với chuyến ngày khác hoặc xe bổ sung | Lưu mã chuyến, ngày, múi giờ và cửa nhận; tách các chuyến dù cùng giờ dự kiến |
| Coi mã nhóm, mã vận đơn hoặc quét bao là kiểm đếm mọi kiện | Thiếu kiện thành phần nhưng vẫn báo nhận đủ | Xác định loại mã và danh sách kiện con có hiệu lực; chỉ suy ra nội dung bao theo quy trình niêm phong/kiểm chứng đã thỏa thuận |
| Xe đến trễ nên tự mở lại hạn khóa | Đối tác dùng danh sách cũ, kho âm thầm thêm kiện, tổng và trách nhiệm không khớp | Giữ bản khóa; chỉ nhận thêm qua bản bổ sung/phiên bản mới được duyệt, nếu chính sách cho phép |
| Xóa K02 khỏi danh sách khi bị từ chối | Báo cáo “đủ 3/3” che mất một kiện chưa nhận và khó truy trách nhiệm | Giữ E ban đầu, ghi kết quả từ chối theo mã kiện, vị trí giữ và phương án xử lý |
| Đếm từng dòng quét và tin bản ghi đến cuối | Quét lại làm tăng số kiện/COD; sự kiện muộn kéo tuyến về bản cũ | Tách định danh sự kiện với kiện, tính tập kiện duy nhất, xét thời gian xảy ra, phiên bản và bằng chứng trước khi cập nhật |
| Đổi chuyến trên hệ thống khi dữ liệu ngoại tuyến chưa về | Có thể lập kế hoạch lại cho kiện thực tế đã bàn giao | Kiểm tra hàng thật và bằng chứng cửa xuất; khóa quyết định thay thế đến khi xác minh được xung đột |
| Coi COD dự kiến là đã thu hoặc đảo giao hàng để khớp tiền | Báo thu tiền sớm, nhân đôi nghĩa vụ hoặc che lệch đối soát | Tách chỉ dẫn COD, giao dịch thu, bảng kê và tiền chuyển; R17 thiếu 10.000 đồng phải có ngoại lệ tiền riêng |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập với chính sách giả định nêu ngay trong đề. Không cộng giao dịch hoặc kết quả giữa các bài.

### Bài 1. Chọn nhóm và tính tổng đúng

Kho WH-HCM ngày 18/06/2026, UTC+07:00 có các chuyến A-1600 khóa 15:35, B-1630 khóa 16:05, A-1800 khóa 17:35; không cho thêm sau khóa. A cho phép nhiều nhóm tuyến tách riêng cùng chuyến. Mọi kiện có vận đơn riêng, được xuất từng phần và đã đủ các điều kiện khác. Dữ kiện đóng gói, tuyến có hiệu lực và COD cố định:

| Kiện | Đối tác / dịch vụ / tuyến | Xong đóng gói | COD dự kiến |
|---|---|---|---:|
| K01 | A / tiêu chuẩn / A-D | 15:10 | 300.000 đ |
| K02 | A / tiêu chuẩn / A-D | 15:12 | 200.000 đ |
| K03 | A / tiêu chuẩn / A-T | 15:16 | 0 đ |
| K04 | B / nhanh / B-D | 15:30 | 400.000 đ |
| K05 | A / tiêu chuẩn / A-D | 15:38 | 50.000 đ |
| K06 | A / tiêu chuẩn / A-T | 15:20 | 100.000 đ |

K06 đã hoàn tất sửa tuyến và xác minh vị trí trước khóa. A-1600 dự kiến bốn kiện đủ điều kiện nhưng chỉ nhận K01, K03, K06; K02 bị từ chối vì sức chứa và được xác minh còn tại kho. B nhận K04; A-1800 nhận các kiện còn lại đủ điều kiện. Không có giao dịch thu tiền trong đề.

Yêu cầu:

- Viết nhóm và tập kiện dự kiến lúc khóa A-1600; sau ngoại lệ, viết kế hoạch cho B-1630 và A-1800.
- Chỉ ra tập chưa nhận của chuyến đầu và bước cần có trước khi đưa sang chuyến sau.
- Tính số kiện được nhận và COD dự kiến theo tập thực nhận của từng chuyến, rồi tổng hợp cả ngày.

### Bài 2. Đọc nhật ký đến muộn

Trong một buổi nhận độc lập, K01 và K02 được quét hiện diện; chỉ K01 được xác nhận nhận. K06 đã đổi từ A-D sang A-T, thay nhãn và quét làn A-T lúc 15:30; có bằng chứng bàn giao hợp lệ lúc 15:56. K03 cũng có bằng chứng nhận hợp lệ lúc 15:56. Nhật ký chọn lọc:

| Sự kiện | Kiện / hành động | Xảy ra | Nhận dữ liệu |
|---|---|---|---|
| E201 | K01 / quét hiện diện | 15:42:00 | 15:42:01 |
| E201 gửi lại | K01 / cùng sự kiện | 15:42:00 | 15:42:08 |
| E202 | K02 / quét hiện diện | 15:43:00 | 15:43:01 |
| E203 | K02 / quét lại, sự kiện mới | 15:43:05 | 15:43:06 |
| E204 | K06 / quét làn A-D cũ khi ngoại tuyến | 15:26:00 | 16:02:00 |
| E205 | K03 / quét xếp lên xe | 15:44:00 | 16:20:00 |

Một báo cáo đếm mỗi dòng quét là một kiện, cập nhật tuyến theo dòng đến cuối và coi mọi lần xếp xe là bàn giao mới. Đầu ra cần có: ít nhất hai kết quả sai cụ thể; quy tắc xử lý từng loại E201–E205; tuyến cuối hợp lệ của K06 và lý do K02 chưa được coi là nhận. Không cần thiết kế cơ sở dữ liệu hay thuật toán.

### Bài 3. Không trộn tiến độ hàng với tiền

O101 được phép giao từng phần, có K01 và K02, COD tương ứng 300.000 và 200.000 đồng. K01 đã giao thành công, có POD hợp lệ và xác nhận thu 300.000 đồng; K02 giao lần 1 không thành công, chưa thu tiền. Ở một nhóm đối soát tiền riêng, R17 gồm đúng giao dịch thu 300.000 đồng của K01 và 100.000 đồng của K06, tổng 400.000 đồng, nhưng chỉ nhận tiền chuyển 390.000 đồng; không có khoản khấu trừ hợp lệ. K01 trong R17 là cùng giao dịch đã nêu, không phải một lần thu thêm.

Yêu cầu xác định: trạng thái tổng hợp của O101, số tiền thực thu hiện tại của riêng O101, số tiền thiếu của R17 và những bằng chứng cần xem. Không cộng hai câu chuyện thành một khoản phải thu mới.

### Bài 4. Thiết kế nhận ngoại tuyến và ngăn đổi chuyến sai

Kho giả định có danh sách M9 phiên bản 1 đã khóa, E = {X01, X02, X03}; COD chỉ dẫn lần lượt 80.000, 120.000, 0 đồng. Chính sách cho phép nhận ngoại tuyến đúng tập M9 bằng biên bản dự phòng đã duyệt, có mã biên bản duy nhất, chữ ký người giao/nhận được phép và kết quả từng kiện. Không cho bổ sung ngoài danh sách. Trưởng ca chịu trách nhiệm đối chiếu ngay khi có mạng và trước khi phân nhóm lại kiện chưa rõ kết quả.

Trong lúc mất mạng, biên bản B9 ghi X01 được nhận, X02 từ chối do rách bao, X03 chưa có kết quả rõ ràng. Một nhân viên thấy màn hình trung tâm chưa có xác nhận nên muốn kéo cả ba kiện sang chuyến sau. Sau khi có mạng, B9 được gửi hai lần với cùng mã; chỉ X01 có xác nhận nhận hợp lệ, X02 đã kiểm tra còn tại kho, vị trí X03 còn phải xác minh. Không có lần giao đến khách hoặc thu tiền nào.

Đầu ra: lập bảng quyết định cho ba kiện; tính số kiện và COD dự kiến gắn với phần đã nhận hợp lệ; viết bốn tiêu chí Given–When–Then phủ gửi lại B9, X02, X03 và kiện ngoài M9. Nêu người xử lý và điều kiện đóng ngoại lệ, không tự bịa kết quả cho X03.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

**Bài 1:** A-1600 dự kiến có hai nhóm A/tiêu chuẩn: A-D gồm K01/K02, A-T gồm K03/K06. K05 không vào chuyến đầu vì sẵn sàng 15:38 sau hạn 15:35. Tập chưa được nhận là K02; cần xác nhận kiện còn tại kho, hết hiệu lực ở phương án cũ và phân nhóm chuyến mới. B-1630 có nhóm B/nhanh/B-D gồm K04; A-1800 có nhóm A/tiêu chuẩn/A-D gồm K02/K05. Số thực nhận ba chuyến là 3, 1, 2; COD dự kiến tương ứng 400.000, 400.000, 250.000 đồng. Cả ngày sáu kiện duy nhất và 1.050.000 đồng COD dự kiến, chưa phải tiền đã thu, vì phần xuất kho chỉ xác nhận nhận hàng chứ chưa có giao dịch thu tiền.

**Bài 2:** Gửi lại E201 và quét lại K02 có thể làm tăng giả số kiện; E204 có thể kéo K06 về tuyến cũ; E205 có thể tạo lần bàn giao thứ hai nếu hệ thống xử lý mọi bản ghi xếp xe như nhận mới. Cần phân biệt sự kiện với mã kiện, phân biệt quan sát với tiếp nhận, xét thời gian xảy ra và phiên bản nghiệp vụ, giữ bằng chứng mâu thuẫn để xác minh. Không chỉ sắp xếp theo giờ máy quét rồi tin tuyệt đối nếu đồng hồ chưa đáng tin.

E201 gửi lại không tạo sự kiện mới; E202 và E203 là hai thao tác nhưng chỉ một K02 trong tập hiện diện. K02 chưa có xác nhận nhận nên chưa được tính vào A. E204 là lịch sử cũ, không ghi đè A-T đã xác minh của K06; E205 chỉ bổ sung lịch sử xếp xe trước bằng chứng nhận 15:56 của K03, không tạo lần nhận thứ hai. Tuyến hợp lệ hiện tại của K06 vẫn là A-T vì quyết định sửa và xác minh xảy ra sau thao tác A-D cũ.

**Bài 3:** O101 giao một phần, tiền thu hiện có 300.000 đồng. Chưa thu 200.000 đồng của K02 không có nghĩa là đã mất tiền thu hộ. R17 thiếu 10.000 đồng giữa tiền phải chuyển và tiền thực nhận. Cần kiểm tra chỉ dẫn COD theo từng kiện, POD/lần giao, giao dịch thu, bảng kê và tham chiếu chuyển tiền. K01 xuất hiện trong cả truy vết đơn hàng và đối soát R17 nhưng vẫn chỉ có một giao dịch thu 300.000 đồng hợp lệ trong giả định.

**Bài 4:** Kết quả không được suy ra từ việc màn hình trung tâm còn trống:

| Kiện | Quyết định | Vì sao / điều kiện xử lý tiếp |
|---|---|---|
| X01 | Ghi nhận bàn giao một lần theo B9; không phân sang chuyến sau | Có bằng chứng nhận hợp lệ đúng M9 và người nhận được phép |
| X02 | Chưa bàn giao; giữ tại kho, xử lý rách bao rồi đánh giá điều kiện chuyến sau | B9 ghi từ chối và đã xác minh còn tại kho; trước kế hoạch mới phải kết thúc tư cách cũ |
| X03 | Giữ ngoại lệ chưa rõ kết quả; chưa xác nhận nhận và chưa cho đổi chuyến | Chưa đủ bằng chứng về tiếp nhận hoặc vị trí; không được mặc định còn tại kho hay thất lạc |

Tập nhận hợp lệ A = {X01}, số kiện nhận là 1, COD dự kiến theo phần nhận là 80.000 đồng; **tiền đã thu vẫn là 0** theo dữ kiện. M9 vẫn có ba mã dự kiến, không sửa thành một để khớp kết quả. Bốn tiêu chí mẫu:

1. **Given** B9 đã ghi nhận X01, **When** cùng B9 được gửi lại, **Then** giữ một kết quả nhận X01, một nghĩa vụ COD 80.000 đồng và dấu vết gửi lại; vì bản gửi lại không tạo nghiệp vụ mới.
2. **Given** X02 bị từ chối và còn ở kho, **When** nhân viên xin chuyển chuyến, **Then** chỉ cho lập phương án mới sau xử lý rách bao, xác nhận đủ điều kiện và kết thúc tư cách cũ; vì còn hiện diện không đồng nghĩa sẵn sàng xuất.
3. **Given** X03 chưa rõ vị trí/kết quả, **When** có yêu cầu kéo sang chuyến sau, **Then** chặn quyết định thay thế, giao trưởng ca kiểm chứng B9, người giao/nhận và hàng thật; vì có thể hàng đã được nhận nhưng chứng cứ chưa đầy đủ.
4. **Given** M9 đã khóa và cấm bổ sung, **When** quét một kiện ngoài M9, **Then** giữ ngoài tập nhận chuẩn, ghi ngoại lệ và không cộng vào A; vì một lần quét không thay quyền nhận hàng.

Trưởng ca đối chiếu ngay khi có mạng; ngoại lệ chỉ đóng khi xác định được kết quả từng kiện bằng bằng chứng hợp lệ, vị trí/bên giữ hàng, kế hoạch tiếp theo cần thiết và không còn xung đột ghi trùng. Riêng X03 phải để mở cho đến khi có các chứng cứ đó, không đóng chỉ vì đã đồng bộ B9.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai kiện cùng tỉnh đến vẫn có thể phải ở hai nhóm gom khác nhau?
2. Nhóm gom khác đơn vị chứa có SSCC ở điểm nào, và quét mã nhóm có chứng minh đủ các kiện không?
3. Vì sao phải lưu cả thời gian xảy ra và thời gian nhận dữ liệu, thay vì luôn tin bản ghi đến cuối?
4. Người lái xe đến lấy thay nhà vận chuyển cần được kiểm tra điều gì trước bàn giao?
5. Với quy trình cấm bổ sung ngoài danh sách, quan hệ nào phải có giữa tập được nhận A và tập dự kiến khóa E? Nếu phát hiện bằng chứng nhận ngoài E thì làm gì?
6. Tại sao chênh lệch tiền chuyển COD không phải lý do tự đảo kiện từ “đã giao” về “chưa giao”?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Cùng tỉnh chưa bảo đảm cùng nhà vận chuyển, dịch vụ, tuyến/điểm trung chuyển, chuyến và điều kiện xử lý. Phải kiểm tra toàn bộ điều kiện gom vì trùng địa lý không đồng nghĩa hai bên cùng có quyền nhận.
2. Nhóm gom là tập logic phục vụ kế hoạch, còn đơn vị chứa là đối tượng vật lý có thành phần cần kiểm chứng và có thể dùng SSCC theo mô hình GS1. Quét mã nhóm không tự chứng minh hiện diện hoặc tiếp nhận từng kiện; cần danh sách con, kiểm đếm và bằng chứng được thỏa thuận.
3. Dữ liệu ngoại tuyến có thể đến sau quyết định đổi tuyến hoặc bằng chứng bàn giao mới hơn về nghiệp vụ. Hai mốc thời gian cùng phiên bản và nguồn bằng chứng giúp phân biệt lịch sử đến muộn với thay đổi thực sự; giờ thiết bị đáng ngờ vẫn cần xác minh.
4. Kiểm tra danh tính và ủy quyền có hiệu lực, phạm vi hãng/dịch vụ/chuyến/kiện được nhận, cùng cách xác nhận tiếp nhận đã thống nhất. Lời nói “lấy giúp” hoặc dùng chung xe không đủ vì trách nhiệm nhận phải truy được đúng bên.
5. Trong luồng chuẩn phải có A là tập con của E, vì quyền nhận giới hạn theo danh sách khóa. Bằng chứng nhận ngoài E là ngoại lệ thực tế cần giữ nguyên và điều tra quyền nhận, vị trí cùng trách nhiệm; không xóa bằng chứng, thêm ngầm vào E hay hợp thức hóa thành giao chuẩn.
6. Bằng chứng khách nhận hàng và chứng từ thu/chuyển tiền trả lời hai câu hỏi khác nhau. Cần đối chiếu POD, giao dịch thu, bảng kê, khoản khấu trừ hợp lệ và tiền chuyển để mở ngoại lệ tiền; chỉ điều chỉnh trạng thái giao khi có bằng chứng giao hàng sai, không để làm khớp sổ tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện tra được đơn/vận đơn và không bị đồng nhất với lần giao hoặc chuyến nhận tại kho.
- [ ] Khóa gom xác định đủ nhà vận chuyển, dịch vụ, tuyến trong phạm vi đối tác, chuyến có ngày và điều kiện không được trộn.
- [ ] Phân biệt mục tiêu vào khu chờ, hạn khóa, khoảng nhận và thời gian thực tế; kiểm thử kiện sẵn sàng sau khóa.
- [ ] Đổi tuyến có lịch sử cũ–mới, quyền duyệt, nhãn và vị trí được xác minh; một kiện không có hai kế hoạch thay thế cùng hiệu lực.
- [ ] Danh sách khóa có mã/phiên bản và tổng kiểm soát; sửa đổi hoặc nhận bổ sung phải theo quyền đã thống nhất.
- [ ] Báo cáo tách E, S và A theo mã kiện duy nhất; quét lại hoặc gửi lại không làm tăng số kiện hay COD.
- [ ] Nhận một phần giữ được mã kiện từ chối, lý do, vị trí/bên giữ và kế hoạch xử lý; không xóa khỏi lịch sử E.
- [ ] Bằng chứng nhận gắn đúng kiện, phiên bản và người nhận được phép; quét xếp xe không tự thành POD giao khách.
- [ ] Dữ liệu đến muộn không tự ghi đè tuyến/trạng thái đã xác minh; mâu thuẫn có người xử lý và điều kiện đóng.
- [ ] Quy trình mất mạng quy định dừng hay nhận dự phòng, cách chống ghi trùng và bước xác minh trước đổi chuyến.
- [ ] COD dự kiến, tiền đã thu và tiền chuyển được đối chiếu riêng; lệch tiền có hồ sơ ngoại lệ mà không đảo giao hàng tùy tiện.

## 12. Kết luận

Gom kiện đúng là kết nối một quyết định kế hoạch với một tập hàng thật và một bằng chứng bàn giao có thể kiểm tra. Nhà vận chuyển, dịch vụ, tuyến và chuyến nhận là điều kiện phân nhóm; chúng không thay cho định danh kiện hay xác nhận nhận hàng.

Khi phân tích nghiệp vụ, luôn giữ riêng bốn câu hỏi: dự kiến giao gì, quét thấy gì, đối tác thực nhận gì và tiền đã được thu/chuyển đến đâu. Phân biệt được bốn câu hỏi này mới xử lý đúng đổi tuyến, nhận một phần, quét trùng, đồng bộ muộn và lệch COD mà không làm sai lịch sử hàng hóa.

## Tài liệu tham khảo

- [GS1: What is a logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-) — tham khảo khái niệm đơn vị logistics và định danh SSCC; không dùng để suy diễn mã nhóm kế hoạch là mã kiện.
- [GS1 Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/) — tham khảo ngữ nghĩa các bước `staging_outbound`, `loading`, `departing` và `shipping`; không quy định giờ chốt riêng của kho trong ví dụ.
- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/) — tham khảo cách mô tả sự kiện, phân biệt thời gian xảy ra và ghi nhận; các quy tắc chống đếm trùng, quyền sửa nhóm và COD trong bài là đề xuất nghiệp vụ cho tình huống giả định.
