# Mã định danh nội bộ, mã của đối tác và mã tham chiếu của khách hàng

> **Trọng tâm bài học:** Phân giải mã nội bộ, mã đối tác và tham chiếu khách theo đúng bên cấp, loại đối tượng và hiệu lực để không gắn nhầm kiện, POD hoặc khoản thu. **Nguyên tắc cốt lõi:** Tra đúng hồ sơ chỉ xác định danh tính; mọi thay đổi nhận giữ, kết quả giao và COD vẫn phải có bằng chứng đúng phạm vi.

## Mục tiêu học tập

- Phân biệt vai trò của mã nội bộ, mã đối tác và tham chiếu khách đối với đơn, kiện, vận đơn và lần giao.
- Thiết kế bảng liên kết xác định được bên cấp, loại mã, phạm vi duy nhất, hiệu lực và căn cứ xác nhận.
- Kiểm chứng cách bảo toàn chuỗi mã và xử lý mã chưa biết, trùng chuỗi hoặc có nhiều đích trái quy tắc.
- Phân tích việc in lại, thay nhãn và tiếp nhận sự kiện offline mà không sinh thêm kiện hoặc làm mất lịch sử.
- Đối chiếu phiếu tra cứu, POD và bảng kê COD để phát hiện phạm vi chưa giao, bản gửi lại và khoản thiếu nộp.

Một nhân viên kho quét mã `00073128`, khách hàng gọi hỏi đơn `WEB-008842`, còn bảng điều hành hiển thị `VD-7301`. Ba chuỗi này có thể cùng dẫn tới một hồ sơ giao nhận, nhưng chúng do các bên khác nhau cấp và có phạm vi sử dụng khác nhau. Nếu hệ thống coi mọi chuỗi giống nhau là cùng một đối tượng, hàng có thể bị nhận nhầm, bằng chứng giao gắn sai vận đơn và tiền thu hộ được đối soát sang đơn khác.

Bài học tập trung vào cách phân tích quan hệ giữa các mã trong vận hành logistics: ai cấp, mã nhận diện đối tượng nào, có giá trị trong phạm vi nào và cần bằng chứng gì để liên kết. Các mã, số tiền, thời điểm và chính sách trong ví dụ là dữ liệu giả định phục vụ học tập, không đại diện quy trình của một hãng vận chuyển.

## 1. Ba nhóm mã trả lời ba nhu cầu khác nhau

| Nhóm mã | Bên cấp hoặc quản lý | Công dụng chính | Điều cần chốt trước khi sử dụng |
| --- | --- | --- | --- |
| Mã định danh nội bộ | Hệ thống logistics của doanh nghiệp | Giữ danh tính ổn định của từng đơn, kiện, vận đơn, lần giao và giao dịch | Loại đối tượng, phạm vi duy nhất, quy tắc cấp và việc có được tái sử dụng hay không |
| Mã của đối tác | Hãng vận chuyển, nhà thầu kho, bên trung chuyển hoặc hệ thống tích hợp | Tra cứu, nhận/gửi sự kiện và đối chiếu hồ sơ giữa các bên | Đối tác, tài khoản kết nối, loại mã, đối tượng được nhận diện và vòng đời của mã |
| Mã tham chiếu của khách hàng | Chủ hàng, sàn hoặc hệ thống bán hàng của khách | Giúp khách liên hệ yêu cầu logistics với nghiệp vụ của họ | Tài khoản khách, hệ thống nguồn, loại tham chiếu, phạm vi duy nhất và quan hệ một–nhiều |

**Mã nội bộ** là điểm neo cho hồ sơ của doanh nghiệp. Ví dụ `K-5101` nhận diện một kiện trong suốt chuỗi bàn giao đã xác định. Nó không cần thay đổi chỉ vì kiện chuyển sang một nhà thầu khác hoặc được in lại nhãn.

**Mã đối tác** giúp hai hệ thống hiểu cùng một đối tượng, nhưng chỉ có ý nghĩa khi biết bên cấp và loại đối tượng. Mã vận đơn của đối tác A không mặc nhiên là mã kiện, và chuỗi trùng ở đối tác B không mặc nhiên liên quan.

**Mã tham chiếu khách hàng** thường phục vụ tra cứu và trao đổi với chủ hàng. Khách có thể dùng số đơn bán hàng, mã yêu cầu lấy hàng, số phiếu xuất hoặc mã giao dịch sàn. Không được tự giả định mọi tham chiếu đều duy nhất hoặc đều là mã đơn hàng.

Trong bài này, doanh nghiệp chọn chính sách không tái sử dụng mã nội bộ đã cấp và không cho sửa trực tiếp mã đó. Đây là quyết định thiết kế của tình huống. Với mã bên ngoài, phải kiểm chứng cam kết của bên cấp thay vì áp chính sách nội bộ cho họ.

## 2. Xác định đối tượng trước khi nối các mã

Một đơn có thể tạo nhiều vận đơn; một vận đơn có nhiều kiện; mỗi kiện có thể đi qua nhiều lần giao. Liên kết mã phải theo đúng cấp này.

| Đối tượng | Ví dụ mã nội bộ | Bản chất | Ví dụ mã liên quan nhưng không thay thế danh tính |
| --- | --- | --- | --- |
| Đơn hàng | `DH-206` | Yêu cầu thương mại hoặc yêu cầu thực hiện hàng hóa được quản lý | Tham chiếu đơn bán hàng `WEB-008842` |
| Vận đơn | `VD-7301` | Hồ sơ yêu cầu vận chuyển theo phạm vi dịch vụ đã xác định | Mã vận đơn đối tác A `00073128` |
| Kiện hàng | `K-5101`, `K-5102` | Hai đơn vị vật lý được nhận, giữ và bàn giao riêng | Mã nhãn đối tác A `A-5101`, `A-5102` |
| Lần giao | `LG-9201`, `LG-9202` | Một lần thực hiện nhiệm vụ giao trong phạm vi cụ thể | Mã nhiệm vụ giao của ứng dụng đối tác |
| Sự kiện quét | `EV-105` | Một quan sát hoặc ghi nhận nghiệp vụ có định danh riêng | Mã sự kiện do nguồn gửi để nhận biết gửi lại |
| Khoản thu COD | `THU-701` | Một giao dịch tiền thực nhận theo phạm vi được chấp nhận | Tham chiếu giao dịch hoặc dòng bảng kê của bên thu |

Các quan hệ trên không cho phép suy ra rằng một mã vận đơn bên ngoài đủ để gắn mọi sự kiện xuống từng kiện. Nếu đối tác chỉ báo vận đơn và “đã giao”, người phân tích phải hỏi: dịch vụ có một kiện hay nhiều kiện, kết quả áp dụng cho toàn bộ hay một phần, và bằng chứng đang xác nhận phần hàng nào?

Ví dụ, `VD-7301` gồm hai kiện nhưng POD chỉ liệt kê `K-5101`. Hệ thống được phép xác nhận kết quả của kiện này khi các điều kiện còn lại đạt; không được dùng mã vận đơn để kéo `K-5102` sang đã giao. Nếu nguồn không nêu phạm vi, hồ sơ cần chờ xác minh thay vì chọn một kiện ngẫu nhiên.

Theo cách phân loại của GS1, SSCC nhận diện đơn vị logistics, còn GSIN và GINC dành cho các nhóm logic với ý nghĩa khác nhau. Điều đó cho thấy cần chọn mã theo đối tượng, không theo cảm giác chuỗi nào “giống mã vận chuyển”. Không được đổi tên mọi mã vận đơn nội bộ thành GSIN/GINC hoặc tuyên bố một mã kiện là SSCC khi chưa áp dụng đúng chuẩn. [GS1: các khóa định danh cho nhóm đơn vị logistics](https://support.gs1.org/support/solutions/articles/43000734410-which-gs1-identification-key-should-be-used-for-logical-groupings-of-logistics-units-)

## 3. Đọc mã cùng với phạm vi cấp mã

**Phạm vi cấp mã** là phần ngữ cảnh cho biết cần tìm chuỗi mã trong tập hồ sơ nào. Có thể hiểu như nhãn của ngăn tra cứu: cùng chuỗi ký tự nhưng nằm ở hai ngăn khác nhau thì chưa phải một danh tính.

Với một mã của đối tác, bộ thông tin phân biệt có thể gồm:

- Đối tác hoặc tổ chức cấp mã.
- Tài khoản/hợp đồng tích hợp, nếu đối tác cấp mã theo từng tài khoản.
- Loại đối tượng hoặc loại mã: vận đơn, kiện, nhiệm vụ, bảng kê.
- Chuỗi mã gốc, giữ nguyên những ký tự có ý nghĩa.
- Khoảng hiệu lực hoặc phiên bản liên kết, nếu vòng đời mã cần phân biệt.

Không phải doanh nghiệp nào cũng cần đủ năm thành phần trong khóa tra cứu. Yêu cầu nghiệp vụ phải chứng minh tập thành phần đã chọn thực sự phân biệt được hồ sơ theo hợp đồng kết nối. Nếu đối tác bảo đảm mã vận đơn duy nhất trong toàn mạng của họ thì không cần bịa thêm điều kiện để làm tra cứu phức tạp; vẫn cần giữ bên cấp và loại đối tượng.

Với tham chiếu của khách hàng, thường cần biết ít nhất **khách nào, nguồn nào và loại tham chiếu nào**. Hai khách cùng dùng `WEB-008842` là tình huống bình thường. Ngay một khách cũng có thể dùng số này ở hai cửa hàng hoặc trong hai hệ thống nếu hợp đồng chưa cấm.

### Một bảng liên kết cần diễn đạt được những gì?

| Trường nghiệp vụ | Ý nghĩa | Câu hỏi nghiệm thu |
| --- | --- | --- |
| Loại đối tượng nội bộ | Đơn, vận đơn, kiện hoặc đối tượng khác | Mã bên ngoài đang chỉ đúng cấp cần xử lý không? |
| Mã nội bộ | Đích liên kết đã được xác nhận | Có tồn tại và thuộc đúng khách/phạm vi dịch vụ không? |
| Bên cấp, tài khoản và loại mã | Ngữ cảnh phân biệt mã bên ngoài | Có tách được hai đối tác cùng cấp một chuỗi không? |
| Mã gốc và giá trị dùng tra cứu | Bằng chứng đầu vào và cách xử lý được duyệt | Có mất số 0 đầu hoặc tự đổi hoa/thường không? |
| Hiệu lực liên kết | Khi nào dùng cho xử lý mới, khi nào chỉ tra lịch sử | Quét nhãn cũ sau thay nhãn được xử lý thế nào? |
| Căn cứ xác nhận | Kết quả tạo vận đơn, bảng kê, xác nhận đổi nhãn | Ai chấp nhận liên kết này và dựa trên hồ sơ nào? |
| Lịch sử sửa và người duyệt | Khả năng truy nguyên khi phát hiện gắn sai | Có thấy đích cũ, đích mới và sự kiện bị ảnh hưởng không? |

Bảng liên kết không được trở thành nơi “sửa nhanh cho hết lỗi” bằng cách chuyển mã từ kiện này sang kiện khác mà không lưu vết. Một liên kết sai có thể đã được dùng cho POD hoặc khoản thu. Sửa dữ liệu tra cứu và sửa hậu quả nghiệp vụ là hai công việc cần được theo dõi riêng.

## 4. Bảo toàn chuỗi mã và quản lý vòng đời

### 4.1. Mã là chuỗi nhận diện, không phải số để tính toán

`00073128` phải được bảo toàn nếu các số 0 đầu có ý nghĩa trong quy tắc bên cấp. Chuyển sang kiểu số rồi lưu `73128` có thể làm hỏng liên kết, nhãn hoặc đối soát. Cũng không được tự bỏ dấu gạch nối, khoảng trắng bên trong, tiền tố hoặc đổi chữ hoa/thường cho mọi nguồn.

Người phân tích cần lập quy tắc theo từng loại mã:

| Thao tác | Khi nào có thể chấp nhận? | Cần giữ lại gì? |
| --- | --- | --- |
| Bỏ ký tự xuống dòng do thiết bị đọc thêm | Được xác nhận là phần bao gói của lần nhập, không thuộc giá trị mã | Giá trị nhận ban đầu và quy tắc làm sạch |
| Loại khoảng trắng ngoài cùng | Nguồn cấp xác nhận khoảng trắng không có nghĩa và không tạo va chạm | Mã gốc và mã dùng tra cứu |
| Chuyển chữ thường thành chữ hoa | Loại mã được xác nhận không phân biệt hoa/thường | Quy tắc theo nguồn; không áp sang mã khác |
| Bỏ số 0 đầu | Không thực hiện nếu chưa có quy tắc định danh cho phép | Không dùng phép chuyển số như một quy tắc nghiệp vụ |
| Bỏ tiền tố hãng hoặc tài khoản | Chỉ khi phần ngữ cảnh đó được giữ riêng và không làm mất khả năng phân biệt | Bên cấp, loại mã và giá trị gốc |

Mã vạch hoặc QR là cách biểu diễn dữ liệu trên nhãn; quét thành công chỉ chứng minh thiết bị đọc được một nội dung. Nó chưa chứng minh kiện đúng người giữ, nhãn đúng phiên bản hoặc đối tượng đã được bàn giao. Với nhãn theo GS1, tài liệu về SSCC giúp đối chiếu mối liên hệ giữa mã và đơn vị logistics; không thể suy ra một mã tùy ý đọc được bằng máy là SSCC. [GS1: SSCC và cách cấp/cấu trúc](https://support.gs1.org/support/solutions/articles/43000734330-what-is-an-sscc-and-how-is-it-allocated-and-structured-)

### 4.2. In lại nhãn không phải tạo kiện mới

Nếu nhãn `A-5102` bị mờ nhưng kiện vật lý và quan hệ vận chuyển không đổi, in lại đúng nhãn không sinh thêm `K-5102`. Hệ thống cần lưu lần in và người thực hiện nếu phục vụ kiểm soát, nhưng số kiện thực tế vẫn là một.

Nếu bên cấp yêu cầu đổi sang mã mới `A-5102-R`, phải có căn cứ đổi nhãn và xác định rõ:

1. Mã mới vẫn chỉ kiện cũ hay chỉ một kiện được đóng lại?
2. Từ thời điểm nào mã mới được dùng để thực hiện giao dịch mới?
3. Mã cũ còn được tra cứu lịch sử không?
4. Thiết bị chưa đồng bộ đang mang nhãn hoặc bản ghi nào?
5. POD, sự kiện quét và bảng kê đã phát sinh có cần rà soát không?

**Đổi tên mã**, **thay nhãn cùng một kiện**, **đóng lại thành kiện mới** và **tạo vận đơn thay thế** là các nghiệp vụ khác nhau. Không được gộp thành một thao tác “cập nhật mã”. Nếu hai kiện cũ được đóng thành một kiện mới, cần quan hệ nguồn–đích, bảo toàn hàng và bằng chứng đóng lại; chỉ thêm bí danh cho một kiện cũ sẽ làm mất thông tin.

### 4.3. Không lấy thời gian nhận bản tin thay cho hiệu lực nghiệp vụ

Một sự kiện quét nhãn cũ xảy ra trước khi đổi nhãn có thể tới máy chủ sau đó vì thiết bị mất mạng. Cần dùng cả thời điểm phát sinh, thời điểm tiếp nhận, nguồn gửi và căn cứ đổi nhãn để đánh giá. Không mặc nhiên loại bỏ lịch sử hợp lệ chỉ vì liên kết cũ không còn dùng cho giao dịch mới.

Ngược lại, chỉ có một thời điểm cũ do thiết bị khai báo cũng chưa đủ để chấp nhận. Khi đồng hồ sai, thiếu bản ghi hoặc chuỗi bàn giao mâu thuẫn, sự kiện cần được giữ để xác minh. Chuẩn EPCIS phân biệt thông tin về sự kiện và thời điểm ghi nhận tại kho dữ liệu; quy tắc chấp nhận nhãn cũ vẫn là chính sách nghiệp vụ phải được chốt cho từng kết nối. [GS1: EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/)

## 5. Quy trình tra cứu an toàn trước khi đổi trạng thái

Một yêu cầu tra cứu chỉ có chuỗi ký tự chưa chắc đủ để thực hiện nghiệp vụ. Nguồn đáng tin cậy như kênh tích hợp đã xác thực có thể cung cấp sẵn đối tác và tài khoản; màn hình nhập tay phải thể hiện rõ các bộ lọc cần thiết.

```mermaid
flowchart TD
    A["Nhận mã gốc và nguồn cấp"] --> B["Xác định loại đối tượng và phạm vi tra cứu"]
    B --> C["Áp quy tắc định dạng đã chấp nhận"]
    C --> D["Tìm liên kết có căn cứ và hiệu lực phù hợp"]
    D --> E{"Số đích phù hợp?"}
    E -->|Không có| F["Giữ hồ sơ chưa phân giải và giao người xác minh"]
    E -->|Nhiều đích| G["Báo xung đột, không chọn tự động"]
    E -->|Một đích| H["Kiểm phạm vi kiện, lần giao và bằng chứng"]
    H --> I{"Đủ điều kiện nghiệp vụ?"}
    I -->|Có| J["Ghi sự kiện vào đúng đối tượng"]
    I -->|Không| K["Lưu yêu cầu xác minh, không chuyển trạng thái"]
    F --> L["Lưu mã gốc, kết quả và dấu vết xử lý"]
    G --> L
    J --> L
    K --> L
```

Bước phân giải mã trả lời **“hồ sơ nào?”**. Bước kiểm nghiệp vụ trả lời **“được làm gì với hồ sơ đó?”**. Tra ra đúng kiện không tự cho phép xác nhận đã nhận, đã giao hoặc đã thu COD.

Kết quả cần phân biệt:

| Kết quả tra cứu | Xử lý phù hợp | Không được làm |
| --- | --- | --- |
| Không có liên kết | Giữ dữ liệu gốc, tìm hồ sơ bàn giao/đăng ký mã, giao đúng người xử lý | Tạo kiện mới chỉ vì chưa tra thấy mã |
| Có nhiều đích phù hợp | Báo xung đột, thu thập thêm căn cứ, chặn thao tác đổi trạng thái | Chọn bản ghi mới nhất hoặc đầu tiên |
| Có một đích nhưng sai phạm vi | Hiển thị lý do, không nhận vào chuyến/lần giao đang thao tác | Đổi đích liên kết để ép nhận được |
| Có một đích, đúng phạm vi, bằng chứng đạt | Ghi kết quả theo chính sách và giữ tham chiếu mã đã dùng | Suy thêm rằng toàn đơn hoặc dòng tiền đều đã hoàn tất |
| Chỉ có liên kết lịch sử | Cho tra soát theo quyền; xác định riêng khả năng dùng cho giao dịch mới | Mặc định alias cũ còn quyền phát sinh kết quả hiện tại |

Màn hình tra cứu theo mã khách hàng có thể trả về nhiều vận đơn của cùng một đơn. Đây không phải lỗi nếu quan hệ một–nhiều là đúng. Cần hiển thị trạng thái từng kiện/vận đơn và các mã liên quan, thay vì âm thầm chỉ trả một dòng khiến khách tưởng toàn đơn đã xong.

## 6. Sản phẩm mẫu: cùng chuỗi mã, hai đối tác và một đơn giao tách

### 6.1. Dữ kiện và chính sách đã được chấp nhận

Khách `KH-LAN` tạo đơn bán hàng có tham chiếu `WEB-008842` từ hệ thống `SHOP-LAN`. Doanh nghiệp logistics quản lý nó bằng mã `DH-206`, tạo vận đơn `VD-7301` gồm:

| Kiện nội bộ | Nhãn đối tác A | Phần hàng | COD được phân bổ |
| --- | --- | --- | ---: |
| `K-5101` | `A-5101` | Phần hàng X | 450.000 đồng |
| `K-5102` | `A-5102` | Phần hàng Y | 250.000 đồng |
| Tổng | Hai kiện | Một đơn, một vận đơn | 700.000 đồng |

Điều kiện của tình huống:

- Cho phép giao riêng từng kiện, không mở kiện để chia hàng khi giao.
- Thu đúng COD của kiện được người nhận chấp nhận; phí vận chuyển do người gửi trả riêng.
- Đối tác A dùng mã vận đơn `00073128`, liên kết với `VD-7301`.
- Đối tác B cũng có mã vận đơn `00073128`, nhưng liên kết với `VD-8840`, không thuộc `DH-206`.
- Khách `KH-MAI` cũng có tham chiếu `WEB-008842`, dẫn đến đơn `DH-909` khác. Không cần đọc chi tiết đơn này để xử lý đơn của `KH-LAN`.
- Trong các tài khoản giả định này, mã vận đơn của mỗi đối tác duy nhất theo tài khoản; mã nhãn kiện của A được quản lý riêng với mã vận đơn.
- Mỗi lần giao, sự kiện và khoản thu có định danh riêng. Bản gửi lại cùng sự kiện không sinh thêm kết quả hoặc khoản thu.

### 6.2. Bảng liên kết đã xác nhận

| Bên cấp / tài khoản | Loại mã | Giá trị bên ngoài | Đối tượng nội bộ | Căn cứ |
| --- | --- | --- | --- | --- |
| `KH-LAN` / `SHOP-LAN` | Tham chiếu đơn bán hàng | `WEB-008842` | Đơn `DH-206` | Yêu cầu tạo đơn đã được chấp nhận |
| `KH-MAI` / `SHOP-MAI` | Tham chiếu đơn bán hàng | `WEB-008842` | Đơn `DH-909` | Yêu cầu độc lập của khách khác |
| Đối tác A / `TAI-KHOAN-A1` | Mã vận đơn | `00073128` | Vận đơn `VD-7301` | Kết quả đăng ký vận đơn A |
| Đối tác B / `TAI-KHOAN-B1` | Mã vận đơn | `00073128` | Vận đơn `VD-8840` | Kết quả đăng ký vận đơn B |
| Đối tác A / `TAI-KHOAN-A1` | Mã nhãn kiện | `A-5101` | Kiện `K-5101` | Danh sách kiện đã đối chiếu |
| Đối tác A / `TAI-KHOAN-A1` | Mã nhãn kiện | `A-5102` | Kiện `K-5102` | Danh sách kiện đã đối chiếu |

`00073128` có hai đích trên toàn tập dữ liệu nhưng chỉ một đích trong đúng phạm vi đối tác/tài khoản/loại mã. Mâu thuẫn thật phát sinh khi **cùng một khóa đầy đủ, trong cùng hiệu lực đang xét**, lại được liên kết với hai vận đơn khác nhau mà chính sách không cho phép.

### 6.3. Nhật ký và quyết định theo từng bước

| Mốc | Đầu vào và bằng chứng | Cách xác định hồ sơ | Kết quả được phép |
| --- | --- | --- | --- |
| Ngày D, 08:00 | A xác nhận nhận đủ hai kiện theo bảng kê `BG-110` | A/A1 + mã kiện tương ứng | Ghi nhận giữ `K-5101`, `K-5102` theo điều kiện bàn giao |
| D, 10:00 | Nhãn `A-5102` bị mờ, nhân viên in lại cùng nội dung | Cùng liên kết và cùng kiện vật lý | Lưu lần in lại; không tạo kiện thứ ba |
| D, 15:00 | Lần giao `LG-9201` có POD `POD-701` cho `A-5101`, thu 450.000 đồng; người nhận chỉ chấp nhận kiện này, xin giao lại kiện còn lại | Phân giải `A-5101` thành `K-5101`; gắn đúng lần giao | `K-5101` đã giao; `K-5102` chưa giao; vận đơn giao một phần |
| D, 17:00 | Thiết bị mất mạng gửi lại `EV-105` của kết quả trên hai lần | Cùng nguồn và định danh sự kiện; cùng nội dung đã xác nhận | Giữ dấu vết gửi lại, không tăng POD, số lần giao hoặc khoản thu |
| D, 17:05 | Bản quét “đang giao” của `K-5101` xảy ra 14:30 mới tới | Đúng mã kiện nhưng sự kiện xảy ra trước POD | Ghi lịch sử phù hợp, không làm lùi kết quả giao |
| D+1, 09:00 | A yêu cầu thay nhãn kiện thứ hai bằng `A-5102-R`; hồ sơ `DN-12` xác nhận cùng kiện, chưa đổi hàng | Thêm liên kết mới tới `K-5102`, quản lý hiệu lực hai mã | Vẫn chỉ hai kiện; mã cũ còn tra lịch sử, không mặc định dùng giao dịch mới |
| D+1, 09:30 | Sự kiện quét `A-5102` xảy ra D lúc 16:00 tới muộn | Kiểm thời điểm, nguồn và hồ sơ `DN-12` | Tiếp nhận như lịch sử nếu đủ căn cứ; không coi là lần nhận mới sau đổi nhãn |
| D+1, 11:00 | Lần giao mới `LG-9202`, POD `POD-702` cho `A-5102-R`, khoản thu 250.000 đồng | Phân giải nhãn mới tới `K-5102` | Kiện thứ hai đã giao; tổng COD thực thu khách 700.000 đồng |
| D+1, cuối kỳ nộp | Bảng kê `BK-TIEN-80` được quỹ xác nhận nhận 690.000 đồng | Nối đúng hai khoản thu của đơn qua tham chiếu đã đối chiếu | Mở chênh lệch 10.000 đồng; không sửa kết quả giao hoặc số tiền khách đã trả |

Ở mốc D 15:00, nếu A chỉ gửi mã vận đơn `00073128` và chữ “đã giao”, thiếu phạm vi kiện và POD, hệ thống không được tự suy rằng cả hai kiện đều hoàn tất. Kênh A đã giúp chọn đúng vận đơn, nhưng chưa giải quyết được phạm vi kết quả giao.

Ở mốc thay nhãn, liên kết mới được lưu sau khi có xác nhận `DN-12`. Không dùng chuỗi có hậu tố `-R` để tự suy ra “nhãn thay thế”; chữ này chỉ là quy ước minh họa. Nếu không có xác nhận, `A-5102-R` phải ở trạng thái chưa phân giải.

### 6.4. Đầu ra cần bàn giao cho vận hành

Một phiếu tra cứu theo `KH-LAN` / `SHOP-LAN` / `WEB-008842` sau D+1 phải thể hiện tối thiểu:

| Phạm vi | Danh tính và mã tra cứu | Kết quả nghiệp vụ |
| --- | --- | --- |
| Đơn | `DH-206`, tham chiếu khách `WEB-008842` | Hai phần hàng đã giao theo phạm vi ví dụ |
| Vận đơn | `VD-7301`, A/A1: `00073128` | Hai kiện đã có bằng chứng giao; không bao gồm vận đơn của B |
| Kiện thứ nhất | `K-5101`, nhãn `A-5101` | Giao trong `LG-9201`, POD `POD-701`, thực thu 450.000 đồng |
| Kiện thứ hai | `K-5102`, nhãn mới `A-5102-R`, nhãn cũ `A-5102` có lịch sử | Giao trong `LG-9202`, POD `POD-702`, thực thu 250.000 đồng |
| Tiền | Hai khoản thu tổng 700.000 đồng, bảng kê nộp 690.000 đồng | Chênh lệch 10.000 đồng đang có người xử lý; chưa coi đối soát xong |

Phiếu nội bộ có thể hiển thị mã kỹ thuật phục vụ điều tra. Cổng của khách chỉ hiển thị dữ liệu thuộc phạm vi họ được phép xem; tra được một chuỗi không phải quyền đọc đơn của khách khác.

### 6.5. Vì sao chọn cách phân tích này?

1. **Giữ mã nội bộ ổn định** để POD và khoản thu không bị tách khỏi kiện khi thay nhãn. Một thay đổi biểu diễn không tạo ra một đơn vị hàng vật lý mới.
2. **Tách bên cấp và loại mã** để hai đối tác dùng cùng chuỗi không gắn nhầm sự kiện. Chỉ chuỗi `00073128` chưa đủ cho thao tác làm thay đổi dữ liệu.
3. **Giữ hiệu lực và căn cứ đổi nhãn** để giải thích được bản tin cũ tới muộn, đồng thời không cho mọi lần quét nhãn hết hiệu lực tiếp tục nhận hàng.
4. **Tách định danh sự kiện/lần giao/khoản thu** để chống gửi trùng đúng cấp. Trùng mã kiện không phải trùng sự kiện, vì một kiện được quét nhiều lần hợp lệ.
5. **Theo dõi COD qua giao dịch tiền riêng** để phát hiện khoản thiếu nộp thực tế, không biến chênh lệch tiền thành thay đổi giả ở danh tính kiện hoặc kết quả giao.

## 7. Bộ quy tắc và tiêu chí nghiệm thu mẫu

Các quy tắc dưới đây áp dụng cho cấu hình của ví dụ, cần được đối chiếu lại nếu doanh nghiệp có vòng đời mã khác.

| Mã quy tắc | Quy tắc nghiệp vụ | Tiêu chí nghiệm thu cụ thể |
| --- | --- | --- |
| ID-01 | Mỗi đối tượng có danh tính nội bộ ổn định | In lại nhãn `A-5102` không tăng số kiện của `VD-7301` từ hai lên ba |
| ID-02 | Tra mã bên ngoài theo phạm vi đã chốt | A/A1/waybill/`00073128` trả `VD-7301`; B/B1/waybill/cùng chuỗi trả `VD-8840` |
| ID-03 | Không dùng mã khách làm khóa duy nhất toàn hệ thống | Hai khách có `WEB-008842` không bị gộp đơn; mỗi khách chỉ xem hồ sơ được phép |
| ID-04 | Không làm mất ký tự định danh | Sau nhập tay, đọc mã và xuất bảng kê, `00073128` vẫn giữ nguyên nếu quy tắc yêu cầu |
| ID-05 | Liên kết một mã với nhiều đích trái quy tắc là xung đột | Khi cùng khóa đầy đủ trỏ hai vận đơn đang hiệu lực, chặn cập nhật và ghi hồ sơ xử lý |
| ID-06 | Đổi nhãn cần căn cứ và lịch sử | `A-5102-R` chỉ được dùng sau xác nhận `DN-12`; mã cũ còn truy được lịch sử |
| ID-07 | Phân giải đúng chưa đồng nghĩa được chuyển trạng thái | Bản tin chỉ có vận đơn “đã giao” không đóng hai kiện khi thiếu phạm vi bằng chứng |
| ID-08 | Gửi lại cùng sự kiện không phát sinh kết quả lần hai | Hai lần nhận `EV-105` vẫn chỉ có một khoản thu 450.000 đồng |
| ID-09 | Mã kiện không phải khóa chống trùng của mọi sự kiện | Hai lần quét khác nghiệp vụ trên `K-5102` vẫn được lưu khi hợp lệ |
| ID-10 | Chênh lệch tiền không được sửa bằng đổi liên kết hàng | Thu 700.000, nộp 690.000 mở hồ sơ thiếu nộp 10.000; POD vẫn đúng kiện/lần giao |

Ví dụ diễn đạt một tiêu chí theo Given–When–Then:

- **Given:** Hai đối tác A và B có cùng chuỗi mã vận đơn `00073128`, mỗi bên đã có liên kết hợp lệ riêng.
- **When:** Kênh A/A1 gửi một sự kiện vận đơn, loại mã đã được xác định.
- **Then:** Hệ thống chỉ phân giải trong phạm vi A/A1, không dùng kết quả của B; mọi bước cập nhật tiếp theo vẫn phải kiểm tra loại sự kiện và bằng chứng.
- **Trường hợp biên:** Người dùng chỉ nhập `00073128` ở tra cứu nội bộ toàn mạng. Hệ thống yêu cầu thêm phạm vi hoặc hiển thị danh sách lựa chọn được phép, không tự chọn vận đơn mới nhất.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| Có một cột “mã đơn” chứa lẫn đơn khách, vận đơn hãng và mã kiện | Người giao và quỹ đối chiếu khác cấp, mất khả năng xác định phần hàng | Tách loại đối tượng, bên cấp và quan hệ; đặt tên trường rõ nghĩa |
| Dùng chuỗi mã đối tác làm khóa duy nhất toàn mạng | Hai hãng trùng chuỗi làm sự kiện chạy sang đơn khác | Chốt phạm vi cấp mã và kiểm thử va chạm giữa các đối tác/tài khoản |
| Tự biến mã số thành số nguyên | Mất số 0 đầu, bảng kê không nối được với nhãn | Lưu dạng chuỗi; chỉ làm sạch theo quy tắc đã xác nhận |
| Mỗi lần quét mã chưa thấy thì tạo kiện | Một kiện mất nhãn hoặc chậm đồng bộ thành nhiều kiện trên sổ | Có luồng chưa phân giải; chỉ tạo kiện qua nghiệp vụ có quyền và bằng chứng |
| Dùng mã tham chiếu khách để chống mọi yêu cầu lặp | Gộp nhầm đợt xuất bổ sung hoặc bỏ sót yêu cầu hợp lệ | Quy định khóa chống tạo lặp riêng, ràng buộc với nội dung và phạm vi yêu cầu |
| Dùng mã kiện để bỏ mọi sự kiện thứ hai | Mất lịch sử nhập, xuất, bàn giao, giao lại của cùng kiện | Phân biệt danh tính đối tượng với danh tính sự kiện và lần giao |
| Thay mã bằng cách sửa đè rồi xóa mã cũ | POD và bản tin offline mất khả năng tra ngược | Lưu lịch sử liên kết, hiệu lực và căn cứ; rà soát sự kiện bị ảnh hưởng |
| Gắn nhãn mới vào kiện gần giống nhất trên danh sách | Sai hàng được hợp thức hóa và khó điều tra | Đối chiếu chứng từ, đơn vị vật lý và người xác nhận; xung đột phải chặn |

Khóa chống tạo lặp của một yêu cầu là thỏa thuận riêng giữa hai hệ thống. Ví dụ, việc nhận lại đúng yêu cầu đăng ký vận đơn không nên tạo một vận đơn mới. Tuy nhiên, cùng tham chiếu khách nhưng khác phạm vi xuất hàng có thể là yêu cầu bổ sung hợp lệ. Người phân tích cần quy định cách phát hiện “cùng khóa nhưng khác nội dung”, không được coi mọi lần dùng lại tham chiếu là lỗi hoặc tự cập nhật hồ sơ cũ.

## Bài thực hành

### Bài 1. Hai chuỗi giống nhau, hai đích khác nhau

Dữ liệu đã xác nhận:

| Bên cấp | Tài khoản | Loại mã | Mã | Đích |
| --- | --- | --- | --- | --- |
| Hãng P | `P-01` | Vận đơn | `005810` | `VD-101` |
| Hãng Q | `Q-01` | Vận đơn | `005810` | `VD-202` |
| Hãng P | `P-01` | Kiện | `005810` | `K-303` |

Ba yêu cầu đến: một bản tin từ kênh P-01 xác nhận đây là mã vận đơn, một nhân viên chỉ nhập chuỗi `005810`, và một máy quét tại P-01 được cấu hình đọc mã kiện.

**Yêu cầu:** Nêu đích được phép phân giải cho từng yêu cầu; chỉ ra trường hợp cần thêm thông tin và việc nào chưa được phép kết luận chỉ từ mã.

### Bài 2. Mã cũ tới muộn sau khi đổi nhãn

Kiện `K-808` có nhãn `OLD-808`. Lúc 10:00, hồ sơ `DN-808` được duyệt để thay bằng `NEW-808`, vẫn là cùng kiện vật lý. Mã cũ còn dùng tra lịch sử, nhưng giao dịch mới từ 10:00 cần nhãn mới. Lúc 11:00, hệ thống nhận một bản quét nhãn cũ có thời điểm phát sinh 09:45. Sau đó, nhân viên kho quét trực tiếp `OLD-808` lúc 11:10.

**Yêu cầu:** Phân biệt hai bản quét, nêu các bằng chứng cần kiểm tra và kết quả không được tự tạo.

### Bài 3. Từ tham chiếu khách đến COD

Khách `C-01`, nguồn `ERP-01`, dùng tham chiếu `PO-060` cho đơn `DH-606`. Đơn tạo hai vận đơn `VD-61` và `VD-62`. Mỗi vận đơn có một kiện, COD tương ứng 300.000 và 200.000 đồng. Bằng chứng cho thấy kiện của `VD-61` đã giao và thu 300.000; kiện của `VD-62` giao không thành công, chưa thu. Nguồn gửi lại cùng sự kiện thu của `VD-61` hai lần. Bảng kê nộp của khoản thu đã xác nhận là 290.000 đồng. Dịch vụ cho phép giao riêng từng kiện, phí do người gửi trả ngoài COD.

**Yêu cầu:** Lập phiếu tra cứu theo tham chiếu khách, xác định số vận đơn cần hiển thị, COD thực thu, tiền còn dự kiến ở kiện chưa giao và chênh lệch nộp. Nêu cách chống nhầm giữa sự kiện lặp với hai lần thu hợp lệ.

### Bài 4. Xung đột liên kết và hậu quả cần sửa riêng

Trong một kết nối giả định, khóa vận đơn gồm hãng, tài khoản, loại mã và chuỗi mã; cùng một khóa đang hiệu lực chỉ được trỏ đến một vận đơn. Lúc 08:00, hồ sơ được duyệt xác nhận P/P-01/waybill/`009900` liên kết với `VD-401` của khách `C-04`, có kiện `K-41`. Lúc 09:00, nhân viên nhập nhầm một liên kết thứ hai cho chính khóa này tới `VD-402` của khách `C-05`, có kiện `K-42`. Hai nhãn ngoài vẫn ghi nguyên chuỗi `009900`.

Lúc 09:10, nguồn gửi sự kiện `EV-44`: POD xác nhận người nhận của `K-41`, thu 150.000 đồng, nhưng bộ xử lý đã chọn liên kết mới nhất và gắn kết quả vào `K-42`. Chưa có bằng chứng giao hoặc thu tiền cho `K-42`. Bộ phận đối soát phát hiện lúc 09:30; bảng kê tiền chưa chốt. Không có phê duyệt chuyển hàng giữa hai vận đơn hoặc chuyển khoản thu giữa hai khách.

**Yêu cầu:** Lập bảng ít nhất bốn hành động gồm việc phải chặn, bằng chứng cần đối chiếu, đối tượng bị ảnh hưởng và điều kiện mở lại xử lý. Nêu rõ vì sao sửa bảng liên kết chưa đủ để sửa POD/khoản thu; đề xuất ba tiêu chí nghiệm thu, trong đó có kiểm tra bảo toàn số kiện và tiền.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** Bản tin vận đơn P-01 dẫn tới `VD-101`; máy đọc mã kiện dẫn tới `K-303` nếu cấu hình và liên kết được xác nhận. Nhập chuỗi không phạm vi chưa đủ để chọn một đích. Cả ba trường hợp đều chưa tự chứng minh đã nhận hàng hay đã giao, vì còn thiếu nghiệp vụ, phạm vi và bằng chứng.

2. **Bài 2:** Bản 09:45 có thể bổ sung lịch sử nếu nguồn, đồng hồ và chuỗi bàn giao phù hợp với `DN-808`; nhận lúc 11:00 không biến nó thành giao dịch mới. Quét trực tiếp 11:10 phải đi luồng xử lý nhãn cũ theo chính sách, không tự dùng hiệu lực lịch sử để nhận hàng. Không sinh kiện mới hoặc xóa bản quét cũ. Nếu chưa xác minh được thời điểm thì giữ sự kiện chờ xử lý, không khẳng định đã bàn giao.

3. **Bài 3:** Hiển thị cả `VD-61` và `VD-62`, không đóng toàn đơn. Thực thu là 300.000 đồng, không phải 600.000 do bản gửi lại và không phải 500.000 theo kế hoạch. Phần COD 200.000 của kiện chưa giao chưa phải tiền thiếu nộp. Chênh lệch giữa khoản đã thu và khoản quỹ thực nhận là 10.000 đồng, có đầu mối xử lý riêng. Dựa vào định danh nguồn/sự kiện và nội dung giao dịch để nhận bản gửi lại; nếu hai khoản thu khác nhau nhưng cùng mã kiện thì phải kiểm tra bản chất từng khoản, không tự bỏ một khoản chỉ vì trùng kiện.

4. **Bài 4:** Chặn các cập nhật mới dựa vào khóa xung đột; không mặc định liên kết mới nhất đúng. Khôi phục liên kết đúng phải dựa vào hồ sơ duyệt và chứng từ vận hành, đồng thời giữ vết liên kết sai cùng người xử lý. Đầu ra tối thiểu:

   | Hành động | Căn cứ và phạm vi | Điều kiện tiếp tục |
   | --- | --- | --- |
   | Giữ sự kiện mới của khóa xung đột để xác minh | P/P-01/waybill/`009900` có hai đích trái chính sách | Xác minh đủ căn cứ và người có quyền duyệt liên kết |
   | Đối chiếu và sửa hiệu lực bảng liên kết có lưu vết | Hồ sơ duyệt 08:00, nhãn, danh sách kiện của `VD-401`/`VD-402` | Chỉ một đích phù hợp trong hiệu lực; không mất chuỗi có số 0 đầu |
   | Mở hồ sơ điều chỉnh kết quả giao đã gắn sai | `EV-44`, POD, `K-41`, `K-42` và hai khách | Có phê duyệt điều chỉnh đúng phạm vi; `K-42` không còn kết quả giao không có bằng chứng |
   | Rà soát khoản thu và bảng kê chưa chốt | Khoản 150.000 đồng và tham chiếu của `EV-44` | Khoản thu chỉ được ghi một lần cho phạm vi được xác minh; giữ lịch sử điều chỉnh, không tạo thêm tiền |
   | Rà quyền hiển thị và tái xử lý sự kiện chờ | Hai tài khoản khách và các hồ sơ đã dùng liên kết sai | Khách chỉ xem dữ liệu được phép; gửi lại `EV-44` không ghi giao hoặc thu lần thứ hai |

   Ba tiêu chí nghiệm thu: (a) cùng khóa chỉ phân giải được `VD-401` sau khi căn cứ được xác nhận; bản ghi sai vẫn truy nguyên được; (b) vẫn có đúng hai kiện nội bộ `K-41`, `K-42`, chỉ `K-41` có bằng chứng giao trong tình huống, không tạo kiện thay thế để né sửa sai; (c) tổng thu thực tế vẫn 150.000 đồng sau điều chỉnh và sau khi nhận lại `EV-44`, không thành 300.000 đồng. Sửa bảng tra cứu chỉ ảnh hưởng cách phân giải tiếp theo; nó không tự sửa những kết quả đã ghi, nên POD, khoản thu và quyền xem phải được rà riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chuỗi mã của đối tác không nên mặc định là danh tính nội bộ của kiện?
2. Hai tài khoản khách có cùng tham chiếu đơn bán hàng có nhất thiết là dữ liệu trùng không? Cần thêm gì để kết luận?
3. Có một kết quả tra cứu duy nhất có đủ để ghi nhận “đã nhận hàng” không? Vì sao?
4. Vì sao không dùng mã kiện làm khóa loại bỏ mọi sự kiện gửi lại?
5. Khi một mã có hai đích đang hiệu lực trái chính sách, vì sao không chọn đích cập nhật gần nhất?
6. Nhãn cũ hết hiệu lực cho giao dịch mới có nghĩa lịch sử quét bằng nhãn đó phải bị xóa không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Mã đối tác thuộc phạm vi cấp và vòng đời của họ, có thể thay đổi khi chuyển mạng hoặc đổi nhãn. Danh tính nội bộ ổn định giữ POD, sự kiện và COD nối đúng kiện qua các thay đổi đó; liên kết cần được xác nhận chứ không suy từ hình dạng chuỗi.
2. Không nhất thiết. Cần đối chiếu khách, hệ thống nguồn, loại tham chiếu và cam kết duy nhất; cùng chuỗi ở hai khách là hai phạm vi độc lập, không phải lý do gộp đơn.
3. Chưa đủ. Tra cứu xác định hồ sơ, còn nhận hàng cần đúng nhiệm vụ, phạm vi kiện, bên nhận và bằng chứng chấp nhận; nếu thiếu thì chỉ lưu yêu cầu xác minh.
4. Một kiện có nhiều sự kiện hợp lệ như nhập kho, xuất kho, giao thất bại và giao lại. Cần nhận diện nguồn/sự kiện cùng nội dung và kiểm tra xung đột; chỉ trùng mã kiện không chứng minh trùng giao dịch.
5. Thời điểm sửa không chứng minh đích đúng. Chọn tự động có thể gắn nhầm POD và tiền; phải chặn cập nhật, đối chiếu căn cứ và quản lý hậu quả của các lần dùng liên kết sai.
6. Không. Mã cũ còn giá trị tra lịch sử theo quyền; sự kiện offline có thể xảy ra trước đổi nhãn. Cần đối chiếu thời điểm, nguồn và chứng từ, không xóa lịch sử hoặc dùng nó để hợp thức hóa một thao tác mới sau hiệu lực.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ mã đơn, vận đơn, kiện, lần giao, sự kiện và khoản thu trong màn hình cùng bảng kê.
- [ ] Mỗi loại mã bên ngoài có bên cấp và phạm vi duy nhất được xác nhận, không suy từ mẫu chuỗi.
- [ ] Kiểm thử hai đối tác/tài khoản cấp cùng chuỗi mà vẫn phân giải đúng hồ sơ.
- [ ] Nhập, quét, lưu và xuất `00073128` không làm mất số 0 đầu hoặc ký tự có nghĩa.
- [ ] Mã chưa biết và mã có nhiều đích trái quy tắc không tự tạo kiện hoặc tự chọn hồ sơ mới nhất.
- [ ] In lại nhãn không tăng số kiện; đổi mã có căn cứ, hiệu lực và lịch sử truy ngược.
- [ ] Kiểm thử riêng sự kiện nhãn cũ phát sinh trước đổi nhãn nhưng đến muộn và lần quét mới sau đổi nhãn.
- [ ] Một POD chỉ xác nhận đúng kiện/lần giao, không tự đóng mọi kiện trong cùng vận đơn.
- [ ] Gửi lại một sự kiện không nhân đôi lần giao hay COD; sửa liên kết không tự xóa hậu quả đã ghi.
- [ ] Tra tham chiếu khách hiển thị đủ hồ sơ được phép, tách COD chưa thu với tiền đã thu nhưng thiếu nộp.

## 8. Ghi nhớ khi thiết kế liên kết mã

Một liên kết dùng được cần trả lời rõ **bên cấp, loại đối tượng, phạm vi duy nhất, đích nội bộ, hiệu lực và căn cứ xác nhận**. Mã nội bộ giữ danh tính; mã đối tác nối các mạng vận hành; tham chiếu khách giúp tìm đúng yêu cầu của họ. Ba vai trò có thể cùng xuất hiện trên một màn hình nhưng không được tráo đổi ý nghĩa.

Khi có mã chưa biết hoặc xung đột, ưu tiên giữ dữ liệu gốc và giao người xác minh. Khi đã phân giải được mã, vẫn phải kiểm tra kiện nào, lần giao nào, bằng chứng nào và tiền nào. Như vậy, thay nhãn, gửi trùng hoặc mất kết nối không biến thành kiện ảo, kết quả giao kép hay khoản COD bị gắn sai đơn.

## Tài liệu tham khảo

1. [GS1: What is an SSCC and how is it allocated and structured?](https://support.gs1.org/support/solutions/articles/43000734330-what-is-an-sscc-and-how-is-it-allocated-and-structured-): tra cứu SSCC với tư cách khóa nhận diện đơn vị logistics và phân biệt mã chuẩn với mã nhãn tự quy ước.
2. [GS1: Which identification key should be used for logical groupings of logistics units?](https://support.gs1.org/support/solutions/articles/43000734410-which-gs1-identification-key-should-be-used-for-logical-groupings-of-logistics-units-): đối chiếu đối tượng nhận diện của GSIN/GINC; không dùng để áp đặt cấu trúc mã cho mọi vận đơn nội bộ.
3. [GS1: EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): đối chiếu mô hình sự kiện, eventTime và recordTime khi phân tích dữ liệu tới muộn; chính sách đổi nhãn và chấp nhận giao dịch trong bài là quy tắc minh họa riêng.
