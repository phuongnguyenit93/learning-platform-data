# Đếm hàng thực nhận theo từng kiện và từng vận đơn

> Đếm hàng thực nhận là xác định những kiện cụ thể mà bên nhận đã kiểm và chấp nhận trong một lần bàn giao, không phải cộng số lượt quét hoặc chép số kiện trên vận đơn. Kết quả phải giữ được phần đã nhận, phần chưa bàn giao và phần bất thường, để một vận đơn nhận đủ không che khuất vận đơn khác còn thiếu và một bản tin gửi lại không tạo thêm hàng.

## Mục tiêu học tập

- Phân biệt số kiện dự kiến, số vật thể quan sát, số danh tính được chấp nhận và số lượt quét trong cùng lần bàn giao.
- Lập bảng đối chiếu tập mã theo từng vận đơn và kiểm chứng đẳng thức giữa phần đã nhận với phần còn mở.
- Xác định phạm vi nhận giữ và mức kiểm của kiện, bao hoặc pallet từ danh sách và bằng chứng được hai bên xác nhận.
- Xử lý nhận tách, đổi nhãn, báo cáo trùng hoặc đến muộn mà không cộng thêm hàng hay làm mất lịch sử.
- Thiết kế tiêu chí nghiệm thu tách kết quả lấy, giao cuối, COD thực thu và tiền nộp để phát hiện sai lệch đúng phạm vi.

Bài học tập trung vào bước lấy hàng và bàn giao giữa người gửi với đơn vị vận chuyển. Khi áp dụng tại kho hoặc giữa hai nhà thầu, vẫn phải xác định lại đúng bên giao, bên nhận, phạm vi kiểm và bằng chứng của lần bàn giao đó. Các mã, giờ, số tiền và chính sách trong ví dụ là dữ liệu giả định, không phải quy định chung của một hãng hay kết luận về trách nhiệm pháp lý.

## 1. Chốt câu hỏi đang đếm trước khi thao tác

Câu “đã nhận năm kiện” còn thiếu ít nhất bốn thông tin: nhận ở đâu, nhận từ ai, thuộc phạm vi nào và đã kiểm đến mức nào. Cùng một xe nhận hàng của nhiều người gửi, cùng một đơn có nhiều vận đơn, cùng một vận đơn được lấy nhiều đợt; vì vậy số tổng trên chuyến không đủ để xác nhận từng nghĩa vụ.

Một phát biểu có thể kiểm chứng là:

**“Tại lần bàn giao BG-82 phiên bản kết quả R2, nhân viên NV-M của hãng VC-A đã chấp nhận nhận giữ bốn kiện A1, A2, B1, B2 từ người gửi GH-S tại điểm lấy KHO-S; chỉ kiểm mã và ngoại quan theo chính sách đã chốt.”**

Phát biểu này không tự khẳng định đã mở và đếm mọi món hàng bên trong, đã giao người nhận cuối hoặc đã thu COD. Nó cũng không có nghĩa toàn bộ đơn thương mại đã được thực hiện.

| Thực thể | Điều cần quản lý | Sai lầm nếu dùng thay cho số kiện thực nhận |
| --- | --- | --- |
| Đơn hàng | Nhu cầu thương mại, dòng hàng và lượng phải thực hiện | Đếm một đơn như một kiện, dù đơn được chia nhiều gói |
| Kiện hàng | Đơn vị vật lý cần nhận diện và theo dõi | Gộp hai vật thể cùng dán một mã thành một kết quả “đủ” |
| Vận đơn | Phạm vi dịch vụ và tập kiện liên quan có hiệu lực | Quét mã vận đơn một lần rồi tự xác nhận mọi kiện con |
| Lần lấy/lần bàn giao | Một lần thực hiện, có bên giao/nhận, địa điểm và bằng chứng | Cộng các lần đến lại thành số hàng đã nhận |
| Lần giao người nhận | Công việc giao cuối, kết quả có thể theo từng kiện | Coi đã lấy đủ là đã giao đủ |
| Sự kiện quét | Một quan sát hoặc báo cáo trong bối cảnh cụ thể | Coi tám dòng quét là tám kiện |

**Đơn vị đếm phải ghi rõ.** “Bốn kiện nguyên” khác “bốn thùng sản phẩm”, “một pallet chứa bốn kiện” và “bốn món”. Trong bài, một kiện được đếm là một đơn vị vật lý đã có danh tính được xác minh, không phải một lần nhãn được đọc thành công.

## 2. Tách danh sách dự kiến, quan sát và chấp nhận

Để không làm đẹp số bằng cách sửa kế hoạch theo hàng đang có, cần giữ ba lớp dữ liệu.

### 2.1. Danh sách dự kiến có phiên bản

Danh sách dự kiến trả lời người gửi dự định bàn giao kiện nào của vận đơn nào. Tối thiểu cần có mã vận đơn, mã kiện hoặc cách xác lập danh tính trước nhận, số kiện dự kiến, điểm lấy, người được bàn giao và phiên bản có hiệu lực. Nếu chỉ có “ba kiện” mà chưa có danh sách mã, bước kiểm phải có quy tắc lập và xác nhận danh sách mã trước khi chốt nhận; không bịa ba mã từ ba dòng quét bất kỳ.

Đây là **căn cứ đối chiếu**, không phải bằng chứng hàng đã nằm trong tay hãng. Thay đổi từ năm xuống bốn kiện phải có người yêu cầu, thẩm quyền chấp thuận, phạm vi và thời điểm; không tự giảm số dự kiến để số nhận trông khớp. Số dự kiến gốc và bản điều chỉnh được duyệt đều cần truy lại được.

### 2.2. Quan sát tại điểm lấy

Nhân viên có thể thấy năm vật thể, đọc được bốn nhãn hoặc quét cùng một mã ba lần. Ba con số đó khác nhau. Một kiện đặt cạnh cửa chưa chắc thuộc lô đang lấy; một bản quét thành công chưa chứng minh người giao đồng ý bàn giao kiện ấy hoặc người nhận đã kiểm điều kiện nhận.

Một quan sát nên giữ được:

- Mã đọc nguyên gốc và nguồn mã; nếu chưa đọc được, ghi nhận quan sát chưa phân giải theo cách của quy trình.
- Vị trí kiểm, thời điểm xảy ra, nhân viên và thiết bị hoặc phương thức ghi nhận.
- Mối liên hệ với lần bàn giao đang xét, không chỉ với chuyến xe.
- Tình trạng nhìn thấy và mức kiểm thực tế: nhãn/ngoại quan, kiểm niêm phong hay kiểm nội dung được phép.
- Kết quả xử lý quan sát: hợp lệ để đối chiếu, trùng, ngoài danh sách, chưa rõ danh tính hoặc cần xác minh.

Mã quan sát tạm, nếu có, chỉ giúp nối ảnh và hồ sơ; nó không tự trở thành mã kiện chính thức mới. Nhân viên không được “tạo thêm một kiện” chỉ để bỏ qua nhãn không đọc được.

### 2.3. Chấp nhận nhận giữ

Kết quả nhận giữ phải dựa trên kiện cụ thể và điều kiện đã kiểm. Tùy quy trình, việc xác nhận có thể thực hiện từng kiện hoặc chốt một danh sách gồm nhiều kiện; dù cách nào, danh sách kết quả phải chỉ ra đúng tập mã và phần bị loại trừ.

Cần phân biệt hai chiều:

| Chiều | Ví dụ kết quả | Ý nghĩa |
| --- | --- | --- |
| Quyết định cung cấp dịch vụ | Nhận vào luồng, chờ điều kiện, không nhận | Kiện có được đi tiếp theo dịch vụ đang xét hay không |
| Nhận giữ vật lý | Chưa chuyển, đã chuyển, giữ tạm có xác nhận | Bên nào thực sự giữ kiện và phải bảo quản/theo dõi trong phạm vi đã nhận |

Nếu hãng giữ tạm kiện chưa đủ hồ sơ, phải có chứng từ giữ tạm và người xử lý; không ghi “chưa nhận” rồi bỏ mất trách nhiệm thực tế. Ngược lại, kiện vẫn trên bàn của người gửi và chưa được bên nhận chấp nhận không được cộng vào số đã nhận chỉ vì nhân viên đã cầm lên đọc nhãn. Phạm vi và ranh giới này phải được chốt trong chính sách của dịch vụ.

Trong ví dụ chính bên dưới, kiện chờ xác minh vẫn do người gửi quản lý tại khu đã thống nhất; không có nghiệp vụ giữ tạm của hãng. Như vậy số thực nhận vào dịch vụ cũng là số đã chuyển nhận giữ trong lần lấy này. Không mặc định hai số luôn bằng nhau ở mọi mô hình.

## 3. Đếm bằng tập kiện, không bằng tổng số bản ghi

Với một vận đơn và một phiên bản danh sách đối chiếu, ký hiệu:

- **E:** tập kiện dự kiến bàn giao trong phạm vi đang kiểm.
- **O:** tập danh tính kiện được quan sát và phân giải hợp lệ; vẫn có thể gồm kiện ngoài danh sách.
- **R:** tập kiện thuộc phạm vi được chấp nhận nhận giữ, mỗi danh tính chỉ xuất hiện một lần trong kết quả của lần bàn giao.
- **N:** phần dự kiến chưa được nhận, bằng E trừ phần đã được chấp nhận thuộc E.
- **U:** kiện ngoài phạm vi đã được xác minh hoặc quan sát chưa nối được vào yêu cầu hợp lệ; phải có cách xử lý riêng.

Khi chưa có thay đổi được phê duyệt, các kiện trong R phải thuộc E. Nếu xuất hiện kiện bổ sung hợp lệ, trước khi nhận phải ghi căn cứ bổ sung và bản danh sách có hiệu lực; không đưa kiện vào R rồi âm thầm sửa lại E cho khớp.

Trong trường hợp chỉ nhận theo danh sách hiện hữu:

```text
Số dự kiến = số kiện dự kiến đã được nhận + số kiện dự kiến chưa được nhận
Số thực nhận của lần bàn giao = số danh tính kiện được chấp nhận, không lặp
Số quét thô không tham gia đẳng thức bảo toàn số kiện
```

“Số ngoài phạm vi” không phải một vế cộng thêm vào số thiếu. Thiếu một kiện và thấy thừa một kiện khác không được triệt tiêu nhau. Nếu E là {A1, A2, A3} và R là {A1, A2}, việc nhìn thấy X1 không làm A3 trở thành đã nhận. Báo cáo đúng là “nhận 2/3, A3 chưa nhận, X1 ngoài danh sách”.

### 3.1. Tổng hợp theo từng vận đơn rồi mới theo lần lấy

Một lần lấy có thể gồm VD-A ba kiện và VD-B hai kiện. Kết quả bốn kiện tổng chỉ có ý nghĩa khi phân rã được VD-A 2/3, VD-B 2/2. Không được hiển thị “4/5” nhưng không chỉ ra vận đơn nào cần tiếp tục lấy.

Nếu một kiện được gắn nhầm đồng thời vào hai vận đơn hiệu lực, phải giữ hồ sơ xung đột; không cộng một lần cho mỗi vận đơn để tạo hai kết quả nhận. Nhóm tổng hợp cần là các tập không chồng lấn theo mô hình đã thống nhất. Một vận đơn tham chiếu nhiều đơn thương mại cũng không cho phép cộng số kiện của nó nhiều lần khi tổng hợp lên điểm lấy.

### 3.2. Đếm theo đợt và đếm lũy kế là hai báo cáo

VD-A có ba kiện, đợt BG-1 nhận A1, A2; đợt BG-2 nhận A3. Khi ấy:

| Báo cáo | Kết quả |
| --- | --- |
| Thực nhận của BG-1 | Hai kiện: A1, A2 |
| Thực nhận của BG-2 | Một kiện: A3 |
| Lũy kế lấy của VD-A sau BG-2 | Ba kiện phân biệt: A1, A2, A3 |
| Tổng lượt quét của hai đợt | Chưa biết và không dùng thay số trên |

Nếu BG-2 quét lại A1 để tra cứu thì lũy kế vẫn là ba kiện. Nếu A1 thực sự được trả lại người gửi rồi lấy lại theo một nghiệp vụ mới, cần lịch sử chuyển nhận giữ và phạm vi của lần lấy lại; không xóa kết quả BG-1 cũng không coi có thêm một vật thể A1 mới.

Nhận tại kho đích sau khi đã lấy hàng là một **lần bàn giao khác**. A1 được nhận tại điểm lấy và được kho nhận tiếp không tạo ra hai kiện hàng trong mạng. Khi báo cáo số lượt xử lý, có thể đếm hai sự kiện nghiệp vụ nếu định nghĩa chỉ tiêu như vậy; không gọi chỉ tiêu đó là số kiện duy nhất.

## 4. Quy trình kiểm nhận tại điểm bàn giao

```mermaid
flowchart TD
    A["Chọn lần bàn giao và danh sách hiệu lực"] --> B["Đối chiếu người giao, điểm lấy và phạm vi"]
    B --> C["Tách kiện của lần lấy khỏi hàng khác"]
    C --> D["Đếm vật lý và phân giải mã từng kiện"]
    D --> E{"Danh tính khớp và không xung đột?"}
    E -->|Chưa| F["Giữ quan sát, xác minh nhãn hoặc phạm vi"]
    E -->|Có| G["Kiểm điều kiện nhận đúng mức được phép"]
    G --> H["Lập kết quả nhận hoặc chưa nhận theo kiện"]
    F --> H
    H --> I["Đối chiếu tập mã với từng vận đơn"]
    I --> J["Xác nhận danh sách bàn giao và ngoại lệ"]
    J --> K["Xếp đúng phần đã nhận, bàn giao kho tiếp"]
    J --> L["Giao chủ xử lý cho phần còn mở"]
    K --> M["Đọc lại kết quả và giữ lịch sử đồng bộ"]
    L --> M
```

### 4.1. Cô lập phạm vi kiểm trước khi quét

Người giao và người nhận xác định khu vực chứa hàng của lần lấy. Không dùng thao tác quét vòng quanh một kho dùng chung để quyết định hàng nào thuộc khách. Nếu có nhiều vận đơn, có thể xếp theo nhóm hoặc dùng danh sách để đối chiếu nhưng vẫn phải kiểm danh tính từng kiện theo mức đã thống nhất.

Số vật thể đếm bằng mắt là một kiểm soát chéo hữu ích: ba vật thể nhưng hai danh tính kiện có thể là nhãn trùng; hai vật thể nhưng ba dòng nhận có thể là quét lặp. Số tổng khớp không thay thế kiểm đúng mã.

### 4.2. Kiểm nhãn và đối tượng trước khi tăng số nhận

Có ba tình huống cần tách:

1. **Cùng kiện được quét lại:** không tăng số kiện, nhưng có thể lưu bản quét để giải thích thao tác.
2. **Hai vật thể cùng mang một mã:** xung đột danh tính, chưa được coi là một kiện đủ điều kiện cộng vào số nhận hai lần. Xác minh với người gửi theo quy trình, không tự thêm hậu tố để hợp thức hóa.
3. **Đổi nhãn trên cùng kiện:** giữ liên kết mã cũ–mã mới và căn cứ đổi; không thêm kiện vật lý mới vào kết quả đã nhận.

Không lấy số lượng trên màn hình làm bằng chứng thứ hai cho chính sự kiện đã tạo ra con số đó. Cần đối chiếu với vật thể, danh sách nguồn và xác nhận bàn giao.

### 4.3. Kiểm theo đúng mức, không khẳng định quá phạm vi

Nếu dịch vụ chỉ kiểm mã kiện và ngoại quan, phiếu nhận phải nói rõ mức đó. Đã nhận hai kiện nguyên niêm phong không tự xác nhận bên trong có đủ hai mươi sản phẩm hay đúng số sê ri. Khi phát hiện niêm phong bất thường, thiếu nhãn hoặc khối lượng khác biệt, xử lý bằng chính sách kiểm/giữ/từ chối phù hợp và người có thẩm quyền; không tự mở kiện hoặc xác nhận “đủ món” để đóng hồ sơ.

Với một bao hoặc pallet chứa nhiều kiện, cần chốt cấp đối tượng nhận. Nhận một bao niêm phong chỉ có căn cứ để ghi nhận đúng cấp bao theo thỏa thuận. Muốn suy số kiện con, phải có quan hệ thành phần đúng phiên bản và mức xác nhận được các bên chấp thuận. Nếu yêu cầu nghiệp vụ là đếm từng kiện, quan hệ kê khai không thay cho việc kiểm từng kiện. Không được cộng “một bao + bốn kiện trong bao” thành năm kiện ở cùng chỉ tiêu.

### 4.4. Chốt kết quả trước khi hàng rời phạm vi kiểm

Danh sách nhận cần có phiên bản hoặc cách nhận diện bất biến, gồm kiện được nhận và ngoại lệ; bên giao/nhận biết rõ đang xác nhận tập nào. Khi chỉ một phần được nhận, giấy hoặc màn hình không được có câu chung khiến người đọc hiểu “đủ toàn vận đơn” nếu đó không phải kết quả thực tế.

Sau xác nhận, chỉ xếp phần được phép vào phương tiện. Nếu một vật thể bị đưa lên xe ngoài danh sách đã chốt, đây là sai lệch cần xử lý ngay, không chờ kho sau tự làm số khớp. Một kiện đã được chấp nhận nhưng chưa xếp xe vẫn đã phát sinh nhận giữ theo ranh giới được chốt; không đợi quét xuất chuyến mới cho rằng hãng có trách nhiệm theo dõi kiện.

## 5. Hồ sơ nhận cần nối được hàng, người và bằng chứng

Không nhất thiết dùng một màn hình hay schema cố định, nhưng người phân tích nghiệp vụ cần chỉ ra dữ kiện tối thiểu sau:

| Nhóm dữ kiện | Nội dung cần xác định | Lý do |
| --- | --- | --- |
| Lần bàn giao | Mã lần lấy/bàn giao, phiên bản danh sách dự kiến và phiên bản kết quả | Không trộn hai đợt hoặc sửa kết quả mà không dấu vết |
| Bên và địa điểm | Người giao, thẩm quyền, người nhận, điểm kiểm và nơi tiếp tục giữ | Chỉ ra ai đang phải hành động |
| Danh tính kiện | Mã nội bộ, mã nguồn/đối tác liên quan, vận đơn hiệu lực | Không cộng trùng do đổi nhãn hoặc trùng chuỗi mã giữa khách |
| Kết quả theo kiện | Đã nhận, chưa bàn giao, chờ xác minh, không nhận theo quyết định | Không có trạng thái chung che hết ngoại lệ |
| Mức kiểm | Mã/ngoại quan/niêm phong/nội dung theo thẩm quyền | Không nhận xét vượt bằng chứng |
| Sự việc | Giờ xảy ra, giờ hệ thống tiếp nhận, nguồn và định danh sự kiện | Giải thích mất mạng và bản tin đến muộn |
| Xác nhận | Tập kiện được hai bên xác nhận và chứng từ/ảnh/biên bản liên quan | Biết chữ ký áp dụng cho những kiện nào |
| Ngoại lệ | Đối tượng, lý do, người xử lý, hạn phản hồi và bước tiếp | Không để “thiếu một kiện” thành ghi chú không chủ |
| Dấu vết sửa | Bản cũ, bản mới, căn cứ, người duyệt và kết quả bị ảnh hưởng | Không âm thầm đổi số nhận sau khi hàng đi |

Ảnh chụp nhiều thùng trong kho chỉ là bằng chứng hỗ trợ trong phạm vi nhận diện được; không tự chứng minh cả danh sách đã chuyển nhận giữ. Vị trí GPS và đăng nhập thiết bị cũng không tự thay cho xác nhận bàn giao. Nên thu thập vừa đủ dữ liệu nghiệp vụ, tránh đưa thông tin cá nhân không cần thiết vào các báo cáo chia sẻ rộng.

## 6. Ví dụ hoàn chỉnh: năm kiện dự kiến, bốn kiện thực nhận

### 6.1. Dữ kiện và chính sách đã chốt

Người gửi GH-S có hai vận đơn được lấy tại KHO-S trong lần BG-82. Danh sách dự kiến P1:

| Vận đơn | Kiện dự kiến | COD được phê duyệt theo từng kiện |
| --- | --- | ---: |
| VD-A | A1, A2, A3 | A1: 200.000; A2: 300.000; A3: 100.000 đồng |
| VD-B | B1, B2 | B1: 250.000; B2: 150.000 đồng |
| **Tổng** | **Năm kiện** | **1.000.000 đồng COD kế hoạch** |

Quy tắc của tình huống:

- Được lấy và giao tách theo kiện; từng kiện được liên kết rõ với phần hàng và COD tương ứng.
- Nhận giữ chuyển sau khi người nhận kiểm mã/ngoại quan và hai bên xác nhận đúng danh sách nhận. Không kiểm nội dung bên trong.
- Hàng chờ xác minh tại điểm vẫn thuộc phạm vi quản lý của GH-S trên bàn riêng, chưa giao cho hãng; không có giữ tạm của hãng trong ca này.
- Chỉ người phụ trách được phép xác nhận việc sửa nhãn. Sửa nhãn không tạo kiện mới hoặc đổi COD.
- Phí lấy/vận chuyển được thanh toán riêng, không trừ vào COD trong các phép tính này.
- Bản gửi lại cùng định danh sự kiện không tạo thêm một kết quả nhận hoặc khoản thu. Bản tin mâu thuẫn phải chờ xác minh.

Tại điểm lấy, GH-S xuất trình A1, A2, B1, B2 và X1. A3 chưa sẵn sàng nên chưa được đưa ra bàn giao. X1 là hàng của một yêu cầu khác, chưa được bổ sung vào BG-82. B2 có nhãn mờ; nhân viên không được suy đó là B2 chỉ vì thiếu đúng một mã.

### 6.2. Nhật ký kiểm và bàn giao

| Mốc | Quan sát/hành động | Kết quả nhận có căn cứ |
| --- | --- | --- |
| 09:15 | NV-M đọc danh sách P1, xác nhận GH-S và điểm lấy; kiểm được năm vật thể trên bàn | Năm vật thể xuất trình chưa bằng năm kiện trong P1 |
| 09:20 | Quét A1 hợp lệ, rồi quét A1 thêm lần nữa trên cùng vật thể | Một ứng viên A1; hai lượt đọc không tạo hai kiện |
| 09:21 | Đọc A2 và B1, đối chiếu đúng danh sách | Có ba danh tính hợp lệ A1, A2, B1 |
| 09:22 | Đọc B2 lỗi; X1 đọc được nhưng ngoài P1 | B2 chưa phân giải; X1 ngoài phạm vi; chưa cộng vào nhận |
| 09:30 | Hai bên xác nhận kết quả R1: nhận A1, A2, B1 | Đã nhận ba kiện; A3 chưa bàn giao; B2 còn chờ ở GH-S |
| 09:35 | GH-S và người được duyệt đối chiếu hồ sơ, nhãn gốc và vật thể; xác định đúng B2, thay nhãn theo quy trình | Danh tính B2 đã có căn cứ; không tạo kiện B2 mới |
| 09:40 | Quét B2 sau thay nhãn; kiểm ngoại quan và xác nhận bổ sung vào kết quả R2 | Đã nhận thêm một kiện; lũy kế BG-82 là bốn |
| 09:42 | X1 được chuyển về khu hàng khác của GH-S, chưa từng được hãng chấp nhận | Không có kết quả nhận X1; giữ dấu vết ngoài phạm vi đã xử lý |
| 09:45 | Đối chiếu bốn vật thể đã nhận với R2 trước khi xếp xe | Xếp A1, A2, B1, B2; không xếp A3 hoặc X1 |
| 10:15 | Thiết bị kết nối lại, gửi lại sự kiện B1 đã xác nhận tại 09:30 | Lưu/nhận diện bản gửi lại; số thực nhận vẫn bốn |
| 10:20 | Bản trạng thái “chuẩn bị lấy B1” cũ đến máy chủ | Giữ lịch sử, không đưa B1 về chưa nhận |

Có tám lần thử/đọc được nêu trong ca: A1 hai lần, A2 một, B1 một, B2 lỗi một, X1 một, B2 đọc lại một và B1 gửi lại một. Đây là số quan sát/gửi lại dùng để minh họa, **không phải tám kiện thực nhận**. Một triển khai có thể lưu lần đọc lỗi và bản truyền lại ở các loại nhật ký khác nhau; tên chỉ tiêu phải theo định nghĩa thực tế, không ép mọi dòng thành “quét thành công”.

### 6.3. Sản phẩm đầu ra của lần lấy

**Bảng nhận tại R2:**

| Vận đơn | Dự kiến P1 | Đã nhận | Chưa được nhận | Kết luận bước lấy |
| --- | ---: | --- | --- | --- |
| VD-A | 3 | A1, A2: 2 | A3: 1, chưa bàn giao | Nhận một phần; cần quyết định cho A3 |
| VD-B | 2 | B1, B2: 2 | 0 | Đủ phạm vi lấy, chưa phải giao thành công |
| **BG-82** | **5** | **4 kiện phân biệt** | **1 kiện** | **5 = 4 + 1** |

**Danh sách ngoại lệ:**

| Hồ sơ | Phạm vi và kết quả | Chủ thể/bước tiếp |
| --- | --- | --- |
| EX-A3 | A3 chưa sẵn sàng, chưa chuyển nhận giữ | GH-S xác nhận giờ sẵn sàng; điều phối chốt lấy bổ sung hoặc rút phần chưa lấy theo thẩm quyền |
| EX-B2 | Nhãn mờ đã được xác minh và thay; B2 nhận tại 09:40 | Giữ căn cứ sửa nhãn, đối chiếu ánh xạ để kho sau nhận đúng danh tính |
| EX-X1 | Hàng ngoài P1, không được nhận; vẫn do GH-S quản lý | Kết thúc xử lý ca ngoài phạm vi sau khi GH-S xác nhận đưa về khu đúng; không tự tạo vận đơn |
| EX-SYNC | B1 gửi lại và trạng thái cũ đến muộn | Không cộng nhận lần nữa, không làm lùi nhận giữ; giữ dấu vết xử lý |

Tại kho nhận tiếp theo, BG-KHO-82 kiểm đủ A1, A2, B1, B2. Đây là một lần bàn giao mới xác nhận bốn kiện vào kho. Không sửa BG-82 thành tám kiện sau khi cộng lần lấy với lần kho nhận.

Bốn lựa chọn thiết kế quan trọng:

1. **Giữ P1 làm mẫu số:** A3 chưa ra bàn không bị xóa khỏi kế hoạch, nhờ đó phần chưa lấy vẫn có người xử lý. Nếu sau đó rút A3 được duyệt, lưu bản điều chỉnh và kết quả đã có, không giả như P1 ban đầu chỉ có bốn kiện.
2. **R1/R2 chứa danh sách, không chỉ con số:** biết B2 được nhận bổ sung lúc nào và vì sao; chữ ký hoặc xác nhận R1 không bị diễn giải thành xác nhận trước cho B2.
3. **Ngoại lệ theo kiện, không khóa nhầm toàn bộ:** theo chính sách cho tách, A1/A2/B1 đi được trong khi B2 đang xác minh; việc cho đi là quyết định có căn cứ, không phải mặc định của mọi dịch vụ.
4. **Giữ các chiều độc lập:** đủ bước lấy của VD-B không đóng giao cuối hoặc đối soát COD; dữ liệu cũ không được ghi đè bằng chứng mới đã được chấp nhận.

### 6.4. Theo dõi sau lấy mà không làm sai số ban đầu

Đến cuối D+1, giả sử A1, A2, B1 đã giao có POD hợp lệ; A2 có một lần giao thất bại rồi lần giao mới thành công. B2 đang chờ xác minh địa chỉ ở điểm phát, chưa giao; A3 chưa được lấy bổ sung. Cùng tập dữ liệu lúc chốt:

| Phạm vi | Kết quả |
| --- | --- |
| Lấy của BG-82 | Vẫn là bốn kiện; một lần giao lại A2 không tăng số nhận |
| Giao cuối trên bốn kiện đã nhận | Ba đã giao, một còn mở: B2 |
| Năm kiện dự kiến ban đầu | Ba đã giao, B2 chưa giao, A3 chưa vào mạng |
| COD thực thu | 200.000 + 300.000 + 250.000 = **750.000 đồng** |
| COD kế hoạch của B2 đã nhận nhưng chưa giao | **150.000 đồng**, chưa phải tiền thực thu |
| COD kế hoạch của A3 chưa được nhận | **100.000 đồng**, chưa phải tiền thất thoát |
| Quỹ xác nhận nhận nộp | **740.000 đồng**; chênh với thực thu **10.000 đồng** cần xử lý riêng |

Đối chiếu phạm vi kế hoạch: **1.000.000 = 750.000 đã thu + 150.000 thuộc B2 chưa giao + 100.000 thuộc A3 chưa lấy**. Đây không phải đối chiếu tiền quỹ; đối chiếu tiền quỹ là **750.000 = 740.000 đã nộp + 10.000 chưa khớp**. Không cộng 100.000 và 150.000 vào tiền thiếu nộp, không sửa số kiện lấy hoặc POD để làm sổ tiền cân.

## 7. Sự kiện trùng, sai thứ tự và mất kết nối

### 7.1. Nhận diện trùng theo sự việc, không chỉ theo chuỗi mã

Cùng mã kiện ở hai công đoạn khác nhau là hai quan sát có ý nghĩa khác nhau; không xóa bản nhận kho vì đã có bản nhận tại điểm lấy. Trong cùng lần bàn giao, cùng danh tính kiện và cùng kết quả đã xác nhận không được làm tăng số nhận khi nhân viên quét lại hoặc thiết bị gửi lại.

Nếu hai bản tin cùng định danh sự kiện nhưng một bản báo nhận A1, bản khác báo A2, không được coi bản sau là cập nhật hợp lệ chỉ vì đến muộn. Cần hồ sơ xung đột, bảo toàn hai báo cáo và căn cứ xác định kết quả; không tự nhận thêm A2 hoặc chuyển tiền sang A2.

### 7.2. Lưu thời điểm sự việc và thời điểm hệ thống biết

Khi nhận B1 tại 09:30 nhưng hệ thống biết lúc 10:15, báo cáo tại 10:00 có thể chưa có đủ dữ liệu để hiển thị nhận B1. Sau xác minh, báo cáo hồi cứu có thể bổ sung sự việc 09:30, nhưng phải giữ dấu vết rằng thông tin được tiếp nhận sau. Không nói “hệ thống đã biết từ 09:30” nếu thực tế chưa biết.

Đánh giá bàn giao phải dựa trên bằng chứng và quan hệ nghiệp vụ, không áp dụng quy tắc “bản đến cuối thắng”. Một bản “chuẩn bị lấy” xảy ra trước không được làm lùi nhận giữ đã được xác minh.

### 7.3. Hết mạng không tự cho phép lấy lại hoặc hủy nhận

Nếu chưa biết NV-M đã nhận B1 ngoài hiện trường hay chưa, điều phối không được giao NV-N đi lấy B1 lần nữa chỉ vì màn hình còn chưa nhận. Cần xác minh với bên đang thực hiện/người gửi, chốt phạm vi công việc còn lại và bằng chứng chuyển quyền trước khi điều phối bổ sung.

Nếu kết quả nhận đã được lưu ngoại tuyến nhưng tệp ảnh chưa tải lên, phải mô tả trạng thái dữ liệu chờ theo chính sách. Không đánh dấu đủ chứng từ khi chưa đủ, cũng không xóa trách nhiệm giữ hàng đang có bằng chứng thực tế. Thiếu một thành phần hồ sơ cần một việc bổ sung có chủ, không phải tự tạo nhận lần hai.

### 7.4. Sửa nhầm bằng bản điều chỉnh có dấu vết

Nếu sau xác minh thấy B2 bị gán nhầm vào VD-A, cần sửa quan hệ hiệu lực và bảng tổng hợp bị ảnh hưởng, giữ lại kết quả gốc, lý do và người duyệt. Kiện vật lý B2 vẫn là một; chuyển từ nhóm A sang B không làm tổng từ bốn thành năm.

Nếu đã xác nhận nhận một kiện nhưng thực tế chưa nhận, phải điều tra và điều chỉnh đúng kết luận sai; không xóa toàn bộ lần bàn giao gồm các kiện khác đã nhận đúng. Nếu hàng thực sự đã nhận rồi mới trả lại, ghi một nghiệp vụ bàn giao trả có bằng chứng, không dùng “sửa nhầm” để phủ nhận giai đoạn hãng đã giữ hàng.

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Bảng dưới là sản phẩm yêu cầu cho dịch vụ giả định, không phải hướng dẫn triển khai phần mềm:

| Mã | Điều kiện đầu vào | Kết quả phải quan sát được |
| --- | --- | --- |
| NT-01 | VD-A dự kiến A1/A2/A3, chỉ A1/A2 được chấp nhận | Nhận 2/3; A3 chưa nhận và có chủ xử lý; không tự sửa dự kiến thành 2 |
| NT-02 | Quét A1 hai lần trên cùng vật thể trong BG-82 | Danh sách nhận chỉ một A1; có thể truy lại hai quan sát |
| NT-03 | Hai vật thể khác nhau cùng nhãn A1 | Có xung đột danh tính, không nhận thành hai A1 hoặc tự phát mã mới |
| NT-04 | X1 ngoài danh sách nhưng đọc mã thành công | Không cộng vào nhận; ghi phạm vi ngoài danh sách và cách xử lý hàng thực tế |
| NT-05 | B2 nhãn mờ, người gửi bảo “chính là kiện còn thiếu” | Chưa nhận theo suy đoán; cần căn cứ xác minh và quyết định đúng quyền |
| NT-06 | B2 thay nhãn được duyệt và xác nhận nhận sau R1 | R2 thêm một danh tính B2, giữ R1 và thời điểm bổ sung; không tạo hai B2 |
| NT-07 | Một lần lấy có nhiều vận đơn | Có số và tập mã theo từng vận đơn; tổng bằng hợp các tập hợp lệ, không đếm chồng |
| NT-08 | Ký nhận một bao, chưa kiểm từng kiện con | Nêu cấp bao và mức kiểm; không khẳng định đã kiểm đủ mã kiện con ngoài thỏa thuận |
| NT-09 | Sự kiện nhận được gửi lại sau mất mạng | Số nhận và nhận giữ không tăng thêm; giữ sự việc nguồn cùng mốc tiếp nhận |
| NT-10 | Bản trạng thái trước nhận đến sau bản nhận đã xác minh | Lưu lịch sử, không làm lùi kết quả chỉ theo thứ tự tải lên |
| NT-11 | Lấy đủ VD-B nhưng B2 chưa có POD | Bước lấy có thể đủ, giao cuối còn mở; không tự tạo khoản COD thực thu của B2 |
| NT-12 | Đã thu 750.000, quỹ nhận 740.000 | Hồ sơ chênh 10.000 có người xử lý; số kiện nhận/POD hợp lệ được giữ nguyên |

Để kiểm chứng, người nghiệm thu cần đọc được danh sách đầu vào, kết quả từng kiện, lịch sử xác nhận và quyết định ngoại lệ. Chỉ chụp số tổng sau xử lý không đủ chứng minh các quy tắc chống trùng và chống nhận sai đã hoạt động.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Đếm số dòng quét làm số nhận | Quét lặp và truyền lại tạo hàng ảo, sai phí và điều phối | Đếm danh tính kiện được chấp nhận trong đúng lần bàn giao; báo số quét riêng |
| Số tổng khớp là kết luận đủ | Một kiện thiếu bị bù bằng kiện khác hoặc hàng ngoài phạm vi | Đối chiếu tập mã và kết quả theo từng vận đơn, ghi thiếu/thừa riêng |
| Quét mã vận đơn rồi nhận mọi kiện | Không thấy phần người gửi chưa giao hoặc kiện chưa kiểm | Xác định tập kiện thực nhận và bằng chứng tương ứng; vận đơn chỉ là phạm vi tổng hợp |
| Hạ số dự kiến để bằng số nhận | Xóa nghĩa vụ lấy còn lại và không truy được thay đổi | Giữ phiên bản kế hoạch, bản điều chỉnh được duyệt và căn cứ rút phần chưa nhận |
| Quét bao và các kiện con đều cộng vào một chỉ tiêu | Đếm cùng phần hàng nhiều cấp, kho đích báo thừa giả | Chốt đơn vị tính và cấp đối tượng; quan hệ chứa là dữ liệu riêng |
| Nhãn mới được xem như kiện mới | Lịch sử và COD bị tách, có thể xuất hiện hai nghĩa vụ cho một vật thể | Giữ liên kết mã và bằng chứng đổi nhãn trên cùng danh tính kiện |
| Dùng bản đến cuối để sửa nhận giữ | Dữ liệu chuẩn bị lấy tải muộn kéo lùi kiện đã nhận hoặc gây lấy kép | Lưu nhiều mốc thời gian; quyết định hiệu lực theo sự việc và bằng chứng |
| Nhận đủ đồng nghĩa giao đủ/thu đủ | Đóng sớm việc giao và che chênh lệch tiền | Tách kết quả lấy, nhận kho, giao cuối, thực thu và nộp tiền theo đúng phạm vi |

## Bài thực hành

Các ca dưới đây độc lập, không cộng hàng hoặc tiền của ca này vào ví dụ BG-82.

### Bài 1 — Số tổng bằng nhau nhưng sai tập mã

Danh sách P1 của VD-C là C1, C2, C3. Nhân viên thấy ba vật thể D1, C1, C2; D1 thuộc vận đơn khác và không được nhận trong lần này. C1 được đọc hai lần trên cùng vật thể. C1 và C2 đủ điều kiện, hai bên xác nhận nhận giữ; C3 chưa ra bàn.

Yêu cầu: lập bảng dự kiến/quan sát/đã nhận/chưa nhận/ngoài phạm vi; nêu số kiện nhận của VD-C và hai hành động tiếp theo có chủ. Giải thích vì sao ba vật thể hoặc bốn lượt đọc không chứng minh VD-C được nhận đủ.

### Bài 2 — Nhận từng đợt và dữ liệu đến muộn

VD-D có D1, D2, D3. BG-D1 xác nhận nhận D1/D2 tại 09:00; thiết bị gửi dữ liệu lúc 10:30. Trong lúc chưa thấy kết quả trên máy chủ, nhân viên khác được đề nghị lấy “ba kiện còn chưa nhận”. Tại 10:40 người gửi xác nhận D1/D2 đã rời điểm từ 09:05 và chỉ D3 còn tại chỗ. BG-D2 sau đó nhận D3 hợp lệ lúc 11:00. Cùng sự kiện nhận D2 được gửi lại lúc 11:10.

Yêu cầu: viết quyết định an toàn tại thời điểm chưa rõ kết quả; lập số thực nhận mỗi lần và số lũy kế sau 11:10; nêu cách thể hiện báo cáo tại 10:00 khác với báo cáo hồi cứu.

### Bài 3 — Bao niêm phong và COD không cùng cấp bằng chứng

Một bao B-90 được ký nhận nguyên niêm phong tại 14:00. Danh sách người gửi khai bao chứa K1, K2, K3; thỏa thuận ở lần này chỉ xác nhận bao và tình trạng niêm phong, chưa xác nhận từng mã kiện con. Khi mở kiểm đúng quyền tại kho lúc 15:00, thực tế chỉ có K1/K2. Sau đó K1 giao có POD và thu 200.000 đồng; K2 chưa giao, COD kế hoạch 300.000 đồng. Quỹ nhận 190.000 đồng từ khoản K1, không có khoản phí khấu trừ nào được duyệt.

Yêu cầu: lập hai bản kết luận theo cấp bao và cấp kiện, giữ mốc của từng kết luận; chỉ ra câu hỏi xác minh K3; tính chênh nộp và phần COD chưa thu. Viết hai tiêu chí nghiệm thu để không tự đóng đủ ba kiện hoặc sửa POD cho khớp quỹ.

### Bài 4 — Đổi nhãn và sửa nhóm vận đơn sau nhận tách

Danh sách P1 gồm VD-E có E1/E2 và VD-F có F1. COD đã duyệt là E1: 220.000, E2: 320.000, F1: 180.000 đồng; phí dịch vụ trả riêng và không có thay đổi COD trong ca này. Chính sách cho nhận tách, xác nhận bằng danh sách ký theo từng lần; đổi nhãn không đổi danh tính kiện, vận đơn hoặc COD. BG-E1 ký lúc 08:00 chỉ nhận E1/F1; E2 chưa được bàn giao. Lúc 08:20, F1 được đổi nhãn sang NF1 có ánh xạ và phê duyệt hợp lệ, không đổi người giữ. BG-E2 ký nhận E2 lúc 08:35. Thiết bị của BG-E1 mất mạng; lúc 09:00 bản gửi lại cùng định danh sự kiện lại liệt kê E1/F1/E2, trái với danh sách ký. Bản này chưa được chấp nhận; hồ sơ xung đột đã giao cho điều phối. Một bảng tổng hợp lỗi đồng thời xếp F1 vào cả VD-E và VD-F. Lúc 09:20 người có thẩm quyền xác minh: BG-E1 vẫn là E1/F1, E2 thuộc BG-E2, F1 thuộc VD-F; giữ cả báo cáo sai và quyết định sửa.

Cuối ngày, E1 và F1 có POD hợp lệ, lần lượt thu 220.000 và 180.000 đồng; E2 chưa giao, COD kế hoạch 320.000 đồng. Quỹ xác nhận 390.000 đồng từ đúng hai khoản thu; không có khoản khấu trừ được duyệt. Dữ liệu các ca khác không thuộc tình huống này.

Yêu cầu: (a) lập bảng kết quả từng lần bàn giao và từng vận đơn sau xác minh, chỉ rõ tập mã; (b) nêu quyết định tại 09:00, phạm vi được sửa tại 09:20 và dấu vết phải giữ; (c) tách COD kế hoạch, thực thu, chưa thu và thiếu nộp; (d) viết ba tiêu chí Given–When–Then về đổi nhãn, bản tin mâu thuẫn và sửa tổng hợp. Giải thích vì sao không được xóa nhận F1 hoặc nhận thêm E2 trong BG-E1 để làm bảng tổng trông khớp.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đối chiếu tập mã, không bù số:** kết quả của VD-C là nhận **2/3**, vì chỉ C1/C2 có xác nhận nhận giữ.

   | Lớp kết quả | Tập mã và số lượng |
   | --- | --- |
   | Dự kiến VD-C | C1, C2, C3: 3 |
   | Quan sát vật lý | D1, C1, C2: 3 vật thể; đọc C1 lặp một lần |
   | Đã nhận thuộc VD-C | C1, C2: 2 |
   | Dự kiến chưa nhận | C3: 1 |
   | Ngoài phạm vi | D1: 1, không bù C3 và không nhập vào tập nhận VD-C |

   Người gửi xác nhận C3 đang ở đâu/khi nào sẵn sàng; điều phối quyết định lấy tiếp hoặc rút phần chưa nhận đúng quyền. Người gửi tiếp tục quản lý D1 và xác minh yêu cầu thật; người kiểm nhận lưu kết quả ngoài phạm vi, không tự đổi vận đơn cho D1. Ba vật thể có một kiện không thuộc VD-C; bốn lượt đọc lại gồm một lần lặp nên cả hai chỉ tiêu đều không chứng minh nhận đủ C1/C2/C3.

2. **Bài 2 — Hai đợt không biến thành bốn kiện:** khi chưa rõ kết quả ngoài hiện trường, phải xác minh với người đang thực hiện và người gửi, chưa giao người khác lấy lại cả ba. Sau khi xác minh D1/D2 đã rời điểm, chỉ giao D3 với quyền và phạm vi còn lại rõ ràng.

   | Phạm vi báo cáo | Kết quả đúng |
   | --- | --- |
   | BG-D1 | D1, D2: 2 kiện, sự việc nhận tại 09:00 |
   | BG-D2 | D3: 1 kiện, nhận tại 11:00 |
   | Lũy kế VD-D sau 11:10 | D1, D2, D3: 3 danh tính phân biệt |
   | Gửi lại sự kiện D2 | Không thêm kết quả nhận hoặc lượt lấy vật lý mới |

   Tại 10:00, báo cáo theo dữ liệu máy chủ lúc đó có thể chưa biết D1/D2 đã nhận; phải ghi rõ mốc dữ liệu và phần cần xác minh, không kết luận sự việc chưa xảy ra. Báo cáo hồi cứu sau xác minh bổ sung sự việc 09:00 cùng mốc tiếp nhận 10:30 và căn cứ, không viết lại lịch sử rằng máy chủ đã biết lúc 09:00. BG-D2 không có nghĩa được cộng nhận lại D1/D2.

3. **Bài 3 — Giữ hai cấp bằng chứng:** các kết luận cần tách như sau.

   | Mốc và cấp kiểm | Được kết luận | Không được kết luận |
   | --- | --- | --- |
   | 14:00, cấp bao | Đã nhận một bao B-90 nguyên niêm phong theo phạm vi thỏa thuận | Đã kiểm đủ từng mã K1/K2/K3 hoặc đã kiểm đủ nội dung |
   | 15:00, mở kiểm được phép | Quan sát/kiểm có K1/K2, thiếu K3 so với danh sách khai; lập hồ sơ theo đúng mức kiểm | Tự xác định bên làm mất hoặc tự sửa bản khai thành hai kiện để xóa chênh |

   Hồ sơ K3 cần đối chiếu phiên bản danh sách đóng bao, mốc/địa điểm đóng, niêm phong và bằng chứng kiểm mở có người thực hiện; giao chủ xác minh và hạn phản hồi. Phạm vi giữ bao trước đó vẫn được bảo toàn; kết quả mở kiểm không mặc nhiên chứng minh hãng đã kiểm ba kiện tại 14:00. COD: **200.000 thực thu = 190.000 quỹ nhận + 10.000 chênh nộp**; **300.000 của K2 chưa thu** là nghĩa vụ theo điều kiện giao, không phải khoản nhân viên đã giữ mà thiếu nộp. Hai tiêu chí đạt: (a) khi chỉ có xác nhận bao tại 14:00, hệ thống không hiển thị đã kiểm đủ ba mã con và sau 15:00 có hồ sơ K3 riêng; (b) khi quỹ nhận 190.000 từ khoản thu 200.000, mở chênh 10.000 có chủ xử lý, giữ POD K1 và không tự sửa số đã thu.

4. **Bài 4 — Sửa phân nhóm không tạo lại hàng:** tại 09:00 giữ kết quả đã ký E1/F1 và mở hồ sơ mâu thuẫn cho báo cáo có E2; không lấy bản đến sau làm kết quả có hiệu lực. Điều phối xác minh nguồn, phiên bản danh sách ký và nhận giữ hiện tại, chưa mở lần lấy E2 mới trong khi BG-E2 đã có bằng chứng cần được đối chiếu. Sau quyết định 09:20:

   | Phạm vi | Tập kiện có căn cứ | Số |
   | --- | --- | ---: |
   | BG-E1 | E1, F1 | 2 |
   | BG-E2 | E2 | 1 |
   | Lũy kế VD-E | E1, E2 | 2/2 |
   | Lũy kế VD-F | F1, nhãn hiện hành NF1 của cùng kiện | 1/1 |
   | Toàn bộ ba kiện dự kiến | E1, E2, F1, không chồng lấn | 3 |

   Chỉ sửa ánh xạ/phân nhóm và kết quả dẫn xuất sai; không hủy sự việc nhận F1 hợp lệ, không thêm E2 vào BG-E1, không xem NF1 là vật thể thứ tư. Phải lưu P1, danh sách ký hai lần, ánh xạ F1–NF1/phê duyệt, báo cáo mâu thuẫn 09:00, người quyết định 09:20 và các báo cáo chịu ảnh hưởng. Kết quả tiền là **720.000 kế hoạch = 400.000 đã thu + 320.000 E2 chưa thu**; đối soát tiền là **400.000 đã thu = 390.000 nộp + 10.000 chênh**. Đổi nhãn/phân nhóm không được phát sinh lại khoản thu F1.

   Ba tiêu chí nghiệm thu mẫu:
   - **Given** F1 đã nhận và có ánh xạ nhãn hợp lệ, **When** quét NF1 ở cùng phạm vi xác nhận, **Then** danh tính vẫn F1, số kiện lũy kế vẫn ba sau BG-E2, không thêm COD.
   - **Given** BG-E1 đã ký E1/F1, **When** cùng định danh sự kiện được gửi lại với E2, **Then** lưu mâu thuẫn và người xử lý, không tự nhận E2 ở BG-E1 hoặc xóa kết quả gốc.
   - **Given** quyết định sửa lúc 09:20 xác minh F1 thuộc VD-F, **When** tính lại bảng tổng hợp, **Then** VD-E=2/2, VD-F=1/1 và tổng ba danh tính; giữ bảng lỗi cùng lịch sử sửa, không thay thời điểm nhận của BG-E2.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số vật thể nhìn thấy, số lượt đọc mã và số kiện được chấp nhận có thể khác nhau trong một lần lấy?
2. Khi một kiện bị gắn vào hai vận đơn đang hiệu lực, có được cộng một lần cho mỗi vận đơn rồi cộng hai tổng không? Cần xử lý điều gì trước?
3. Đổi nhãn được phê duyệt trên cùng vật thể có làm phát sinh một kiện thực nhận mới không? Căn cứ nào phải giữ?
4. Vì sao số nhận của một lần bàn giao khác với lũy kế nhận của một vận đơn qua nhiều đợt?
5. Một bản quét “chuẩn bị lấy” đến sau xác nhận nhận giữ có được đưa kiện về chưa nhận không? Khi chưa biết kết quả ngoại tuyến thì điều phối nên làm gì?
6. Nhận đủ kiện vào mạng có chứng minh đã giao đủ sản phẩm bên trong và đã nộp đủ COD không? Hãy chỉ rõ ba phạm vi bằng chứng khác nhau.

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Ba chỉ tiêu đo ba việc khác nhau.** Vật thể nhìn thấy có thể gồm hàng ngoài phạm vi hoặc nhãn chưa phân giải; lượt đọc có thể lặp; chỉ tập danh tính có điều kiện kiểm và xác nhận đúng phạm vi mới là kết quả chấp nhận. Vì vậy không lấy một số tổng tiện có thay cho số thực nhận.
2. **Không được đếm chồng.** Cần xác minh quan hệ kiện–vận đơn theo phiên bản, phạm vi dịch vụ và bằng chứng; giữ hồ sơ xung đột trước khi kết luận bảng tổng. Hai nhóm không còn rời nhau thì cộng số nhóm có thể làm cùng một vật thể thành hai kiện.
3. **Không tạo kiện mới.** Phải giữ danh tính bền, mã cũ/mới, phạm vi và mốc hiệu lực, căn cứ phê duyệt cùng đối chiếu vật thể. Nhãn là phương tiện nhận diện, không phải chứng cứ xuất hiện thêm hàng hay chuyển nhận giữ mới.
4. **Mỗi lần đếm phần nhận trong một lần thực hiện, lũy kế lấy hợp các tập danh tính đã nhận qua nhiều đợt.** Một lần quét tra cứu ở đợt sau không tăng lũy kế; nhận trả rồi lấy lại phải có nghiệp vụ và lịch sử riêng, không làm xuất hiện vật thể thứ hai cùng danh tính.
5. **Không áp dụng “đến sau thắng”.** Bản cũ bổ sung lịch sử nếu hợp lệ nhưng không phủ nhận nhận giữ đã xác minh. Khi chưa rõ sự việc ngoài hiện trường, điều phối xác minh với nhân viên/người gửi và chốt phần còn lại trước khi giao bổ sung, tránh lấy kép; dữ liệu chưa tải lên không chứng minh chưa nhận hàng.
6. **Không.** Phiếu nhận chỉ xác nhận tập kiện/mức kiểm tại bàn giao; POD xác nhận giao đúng phần hàng/người nhận/lần giao theo điều kiện; bảng kê và xác nhận quỹ chứng minh dòng tiền nộp. Nếu không mở kiểm nội dung thì nhận kiện không tự xác nhận đủ món, và có POD vẫn chưa suy đã nộp hoặc chuyển COD đủ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả đếm nêu rõ lần bàn giao, bên giao/nhận, điểm kiểm và phiên bản danh sách đối chiếu.
- [ ] Dự kiến, vật thể quan sát, tập mã đã phân giải và tập kiện được chấp nhận được giữ riêng, không thay nhau.
- [ ] Có tập mã cùng số theo từng vận đơn; tổng các nhóm hợp lệ không cộng chồng một danh tính kiện.
- [ ] Kiện ngoài phạm vi, thiếu bàn giao hoặc xung đột nhãn có kết quả, bên đang giữ, chủ xử lý và bước tiếp theo.
- [ ] Nhận tách giữ được danh sách xác nhận từng đợt; số lũy kế không tăng do quét lại hoặc kho nhận tiếp.
- [ ] Mức kiểm bao/pallet/kiện và phạm vi kiểm nội dung được nêu rõ; không cộng cùng phần hàng ở hai cấp.
- [ ] Đổi nhãn có ánh xạ/căn cứ hiệu lực và không tạo thêm kiện, lần nhận hoặc nghĩa vụ COD.
- [ ] Bản tin trùng, mâu thuẫn hoặc đến muộn có cách xử lý và lịch sử; dữ liệu chưa rõ không gây lấy kép.
- [ ] Mọi sửa kết luận/phân nhóm giữ bản gốc, căn cứ, người duyệt và báo cáo chịu ảnh hưởng; hàng thực nhận rồi trả có nghiệp vụ riêng.
- [ ] Kết quả lấy, giao cuối, COD thực thu/chưa thu và nộp tiền đối chiếu riêng; chênh tiền không sửa POD hay số nhận để làm cân.

## 9. Ghi nhớ khi thiết kế kết quả nhận

Một kết quả kiểm nhận đáng tin phải đi từ **phạm vi dự kiến có phiên bản → quan sát vật lý → quyết định theo từng kiện → xác nhận danh sách → tổng hợp theo vận đơn**. Đếm tập mã đúng phạm vi giúp phát hiện thiếu, thừa, trùng và nhận tách; đếm dòng sự kiện không làm được việc đó.

Sau khi hàng rời điểm lấy, danh sách đã nhận phải còn giải thích được ai giữ kiện, bằng chứng nào xác nhận và phần nào còn mở. Dữ liệu đến muộn hoặc sửa nhãn không được tạo thêm hàng; nhận đủ không thay cho giao đủ, và cả hai không thay cho đối soát COD.

## Tài liệu tham khảo

- [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): tra cứu đơn vị logistics và vai trò của SSCC khi nối vật thể với thông tin; các mã A1/B1 trong bài chỉ là mã giả định, không phải SSCC mẫu.
- [GS1: EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tham khảo mô hình thông tin sự kiện, đối tượng và các mốc thời gian khi phân tích dữ liệu đến muộn; quy tắc nhận giữ và COD của tình huống là thiết kế học tập riêng.
- [GS1: Accepting Organization](https://ref.gs1.org/voc/OrganizationRoleType-ACCEPTING_PARTY): tham khảo sự khác nhau về vai trò kiểm ban đầu, nhận vật lý và kiểm nội dung; không suy chuyển quyền sở hữu hoặc nghĩa vụ pháp lý của mọi hợp đồng từ một bản quét hay chữ ký trong ví dụ.
