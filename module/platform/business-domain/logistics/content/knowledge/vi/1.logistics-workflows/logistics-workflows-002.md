# Phân biệt kho hoàn tất đơn, bưu cục, trung tâm chia chọn và điểm trung chuyển

> **Trọng tâm bài học:** Phân biệt bốn vai trò cơ sở bằng đối tượng đầu vào, thao tác thực tế và kết quả được nghiệm thu, không chỉ bằng tên địa điểm. **Nguyên tắc cốt lõi:** Mỗi thay đổi vị trí, trách nhiệm giữ hàng hoặc kết quả giao phải gắn với đúng kiện và bằng chứng chấp nhận; kế hoạch tuyến, lần đọc mã và khoản COD dự kiến không thay thế bằng chứng đó.

## Mục tiêu học tập

- Phân loại chức năng kho hoàn tất đơn, bưu cục, trung tâm chia chọn và điểm trung chuyển từ mô tả hoạt động cụ thể.
- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi xác định dữ liệu đầu vào, đầu ra của từng cơ sở.
- Thiết kế điều kiện chuyển trạng thái dựa trên nhật ký quét và bằng chứng bàn giao, kể cả khi một cơ sở kiêm nhiều chức năng.
- Xử lý nhận thiếu, quét trùng và sự kiện tải lên muộn mà không làm sai số kiện thực nhận hoặc vị trí hiện tại.
- Xây dựng tiêu chí nghiệm thu tách kết quả giao từng phần, tiền đã thu và đối soát COD.

Cùng một kiện hàng có thể đi qua nhiều địa điểm mang tên “kho”, nhưng mỗi nơi đang giải quyết một bài toán vận hành khác nhau. Kho hoàn tất đơn biến yêu cầu mua hàng thành hàng đã được lấy và đóng gói; bưu cục thực hiện các chức năng phục vụ gửi, nhận hoặc tổ chức phát theo phạm vi được giao; trung tâm chia chọn xác định và thực hiện hướng đi của kiện; điểm trung chuyển kết nối các chặng vận chuyển và kiểm soát bàn giao.

Phân biệt đúng bốn vai trò giúp người phân tích nghiệp vụ trả lời được: cần quản lý tồn sản phẩm hay kiện đang lưu giữ, sự kiện nào được phép đổi trạng thái, ai đang giữ hàng và bằng chứng nào chứng minh đã hoàn thành một công đoạn. Tên địa điểm trên biển hiệu không đủ để trả lời những câu hỏi đó.

## 1. Nhìn vào chức năng trước khi nhìn vào tên gọi

Bài học sử dụng bốn **vai trò vận hành**, không coi đây là bốn loại cơ sở loại trừ nhau hoặc một hệ thống phân loại pháp lý. Một cơ sở có thể vừa chia chọn vừa trung chuyển; một bưu cục có thể chỉ nhận gửi, chỉ tổ chức phát hoặc thực hiện cả hai. Chức năng thực tế còn tùy mô hình mạng và quy trình của doanh nghiệp.

Trước khi gắn nhãn một địa điểm, cần thu thập năm thông tin:

1. **Đầu vào:** sản phẩm còn nằm trong tồn kho, kiện đã đóng gói, túi chứa kiện hay phương tiện vận tải?
2. **Công việc chính:** lấy hàng theo đơn, chấp nhận gửi, phân hướng hay đổi chặng vận chuyển?
3. **Đầu ra được nghiệm thu:** kiện đủ hàng, biên nhận gửi, kiện đúng tuyến hay bàn giao đủ số lượng?
4. **Đối tượng được theo dõi:** dòng sản phẩm, kiện, vận đơn, túi, chuyến hay lần giao?
5. **Trách nhiệm tại điểm đó:** giữ hàng, điều phối, phát cho người nhận, thu hộ hay chỉ giao nhận giữa hai chặng?

Cách hỏi này tránh hai sai lệch: gọi mọi địa điểm là kho rồi áp dụng chung quy trình tồn kho; hoặc dùng tên “hub” để mặc định địa điểm có mọi chức năng của cả mạng.

## 2. Bảng đối chiếu bốn vai trò

| Tiêu chí | Kho hoàn tất đơn | Bưu cục | Trung tâm chia chọn | Điểm trung chuyển |
| --- | --- | --- | --- | --- |
| Câu hỏi vận hành trọng tâm | Lấy sản phẩm nào, số lượng bao nhiêu để hoàn tất đơn? | Chấp nhận gửi hoặc tổ chức giao/nhận tại địa bàn như thế nào? | Kiện phải đi về hướng, tuyến hoặc cửa ra nào? | Bàn giao đơn vị vận chuyển nào sang chặng tiếp theo? |
| Đầu vào điển hình | Đơn được phép xử lý và tồn sản phẩm khả dụng | Kiện từ người gửi hoặc kiện chuyển đến để phát/nhận | Kiện từ nhiều tuyến đến, kèm dữ liệu định tuyến | Kiện, túi hoặc đơn vị chứa hàng từ chuyến đến |
| Hoạt động chính | Nhập, cất, lấy hàng, kiểm, đóng gói và xuất bàn giao | Nhận gửi, lưu giữ, giao nhận tại điểm hoặc điều phối phát theo chức năng được cấp | Đọc mã, đối chiếu địa chỉ/tuyến, phân hướng và gom chuyến | Dỡ, đối chiếu bàn giao, chờ nối chuyến, chuyển tải và xếp chuyến đi |
| Đơn vị quản lý thường gặp | SKU, lô, vị trí kệ; sau đóng gói có thêm kiện | Kiện và vận đơn; lần giao khi tổ chức phát | Kiện, túi/bao, tuyến, chuyến | Đơn vị chứa hàng, kiện, chuyến và biên bản giao nhận |
| Trạng thái không được suy ra chỉ từ việc hàng đến | Đã giao cho hãng vận chuyển | Đã giao thành công cho người nhận | Đã ra khỏi trung tâm hoặc đã giao | Đã chia chọn từng kiện hoặc đã phát thành công |
| Loại sai lệch cần xử lý | Thiếu/sai sản phẩm; đóng gói sai | Sai điều kiện nhận gửi; giao thất bại; thiếu bằng chứng giao | Sai hướng, không đọc được mã, thiếu dữ liệu tuyến | Thiếu bàn giao, sai niêm phong, không nối được chuyến |

Đây là bảng định hướng phân tích, không phải danh sách quyền tự động được cấp cho mọi địa điểm. Ví dụ, bưu cục có khả năng nhận COD không có nghĩa mọi nhân viên tại đó đều được xác nhận thu tiền hoặc điều chỉnh số tiền phải thu.

## 3. Kho hoàn tất đơn: từ tồn sản phẩm sang kiện sẵn sàng bàn giao

Kho hoàn tất đơn, thường gọi là fulfillment center, gắn với việc đáp ứng đơn hàng từ sản phẩm đang được lưu giữ. Phạm vi dịch vụ hoàn tất đơn của DHL mô tả các hoạt động lưu hàng, lấy và đóng gói theo đơn. Đây là cơ sở tham khảo để phân biệt hoàn tất đơn với việc chỉ chuyển một kiện đã đóng gói sang tuyến khác. [DHL Fulfillment Network](https://www.dhl.com/vn-en/microsites/supply-chain/fulfillment-network.html).

### 3.1. Đối tượng thay đổi trong quá trình xử lý

Giả sử đơn `DH-2401` gồm một máy xay và hai bộ cốc. Trước đóng gói, kho phải trả lời được sản phẩm nằm ở đâu, số lượng khả dụng bao nhiêu và đã được giữ cho đơn nào. Sau đóng gói, có thể hình thành:

- Kiện `K-2401-A`: một máy xay.
- Kiện `K-2401-B`: hai bộ cốc.
- Vận đơn `VD-2401`: hồ sơ vận chuyển tham chiếu cả hai kiện trong mô hình ví dụ này.

**Đơn hàng** biểu diễn yêu cầu thương mại; **kiện hàng** là đơn vị vật lý đã đóng gói; **vận đơn** là hồ sơ/mã phục vụ vận chuyển. Quan hệ một vận đơn có nhiều kiện là giả định được chọn cho ví dụ, không áp đặt cho mọi hãng. Khi làm dự án, phải xác nhận hãng dùng một mã vận đơn cho nhiều kiện hay một mã cho từng kiện.

Kho hoàn tất đơn cần ghi lại quan hệ giữa dòng đơn, số lượng đã đóng gói và từng kiện. Một dòng đơn đã được lấy đủ chưa chứng minh cả hai kiện đã được hãng vận chuyển nhận đủ.

### 3.2. Hai mốc không được nhập làm một

- **Hoàn tất đóng gói:** kiểm hàng, đóng gói và gắn đúng mã; kiện có thể vẫn nằm tại khu chờ xuất của kho.
- **Bàn giao vận chuyển:** bên nhận đã chấp nhận đơn vị hàng theo bằng chứng bàn giao và quy tắc đã thỏa thuận.

In nhãn hoặc tạo vận đơn chỉ tạo thông tin. Nếu tài xế nhận một kiện trong danh sách hai kiện, không được đánh dấu cả đơn “đã bàn giao đủ”. Cần ghi bàn giao một phần, giữ rõ kiện còn lại và người/đơn vị đang chịu trách nhiệm giữ kiện đó.

### 3.3. Hàng hoàn về không tự trở thành tồn bán được

Kiện hoàn được bưu cục tiếp nhận hoặc được đưa về cổng kho chưa đồng nghĩa sản phẩm trong kiện đủ điều kiện đưa vào tồn khả dụng. Kho có thể phải kiểm tình trạng, đối chiếu hàng thực nhận với dòng đơn và quyết định nhập lại, cách ly hoặc xử lý theo chính sách. Việc di chuyển kiện và quyết định về chất lượng sản phẩm là hai nghiệp vụ khác nhau.

## 4. Bưu cục: điểm phục vụ và tổ chức giao nhận theo phạm vi được giao

Trong mạng bưu chính/chuyển phát, bưu cục thường gắn với hoạt động tiếp cận người gửi, người nhận hoặc tổ chức phát tại một địa bàn. Tài liệu hỗ trợ của Vietnam Post có nội dung riêng về điều kiện nhận gửi, đóng gói, tra cứu bưu cục và hành trình bưu gửi. Khi áp dụng cho một mạng cụ thể, phải đọc đúng điều kiện dịch vụ của mạng đó thay vì suy ra quyền phục vụ từ tên địa điểm. [Vietnam Post: Hỗ trợ khách hàng](https://vietnampost.vn/vi/ho-tro).

### 4.1. Ba nhóm chức năng cần xác nhận riêng

| Nhóm chức năng | Nghiệp vụ phải làm rõ | Bằng chứng đầu ra cần có trong thiết kế |
| --- | --- | --- |
| Nhận gửi | Có nhận loại hàng/dịch vụ này không; kiện đã được chấp nhận thực tế chưa? | Biên nhận hoặc sự kiện chấp nhận gắn mã kiện, thời điểm và bên nhận |
| Tổ chức phát | Kiện thuộc tuyến nào; ai nhận đi giao; có bao nhiêu lần giao? | Danh sách phân công, bàn giao cho người giao, kết quả từng lần giao |
| Giao/nhận tại điểm | Kiện đã sẵn sàng nhận chưa; ai được nhận; phải kiểm tra gì? | Xác nhận giao đúng người theo chính sách và bằng chứng giao hàng |

Một bưu cục nhận gửi không nhất thiết được phép mở kiện để lấy thêm sản phẩm, thay đổi nội dung đơn thương mại hoặc tự chuyển kiện sang dịch vụ khác. Một bưu cục tổ chức phát không nhất thiết có quầy cho khách tự đến nhận.

### 4.2. Kiện đến bưu cục khác với kiện đã giao

Với `K-2401-A`, các sự kiện sau mang ý nghĩa khác nhau:

1. Bưu cục xác nhận thực nhận kiện.
2. Kiện được phân cho nhân viên giao.
3. Nhân viên đã nhận kiện để thực hiện lần giao `LG-01`.
4. Lần giao có kết quả và bằng chứng tương ứng.

Chỉ bước cuối, khi đáp ứng điều kiện nghiệp vụ, mới có thể xác nhận giao thành công. Không dùng “đã đến bưu cục đích” làm bằng chứng khách đã nhận hàng. Đơn có hai kiện cũng không được coi là hoàn tất chỉ vì một kiện đã có bằng chứng giao.

### 4.3. COD cần gắn với kết quả giao và nghĩa vụ thu

Bưu cục có thể giữ vai trò quản lý tiền thu hộ hoặc đối soát tiền do người giao nộp về. Điều đó không làm các mốc dưới đây trở thành một:

- Khách đã nhận hàng.
- Người giao đã thu tiền.
- Tiền đã được nộp về.
- Tiền đã được đối soát và chuyển cho chủ hàng.

Nếu một đơn được phép giao từng phần, phải có quy tắc phân bổ COD được chủ hàng chấp thuận trước. Không lấy số tiền trên toàn đơn rồi tự chia đôi theo số kiện, và không ghi nhận hoàn thành đối soát chỉ từ một sự kiện quét giao thành công.

## 5. Trung tâm chia chọn: quyết định hướng đi của kiện

Trung tâm chia chọn tập trung xử lý việc kiện đi về đâu trong mạng. Địa chỉ, mã vùng phục vụ, loại dịch vụ, giới hạn khai thác và tuyến kết nối có thể tham gia quyết định phân hướng. Dây chuyền tự động chỉ là một cách thực hiện; thao tác thủ công vẫn cần những quy tắc nghiệp vụ tương tự.

Vietnam Post mô tả hệ thống chia chọn dựa trên đọc mã và xử lý thông tin bưu gửi để phân hướng. Từ đó có thể thấy cần phân biệt **đã đọc được mã** với **đã phân đúng tuyến và thực sự xếp sang luồng ra**. [Vietnam Post: Hệ thống chia chọn tự động](https://vnpost.vn/vi/hoat-dong-nganh/vietnam-post-van-hanh-he-thong-chia-chon-tu-dong-hang-chuc-nghin-buu-kien-moi-gio).

### 5.1. Đọc mã, phân hướng và xuất chuyến là ba việc

- **Đọc mã:** xác định kiện và tìm dữ liệu liên quan; có thể đọc nhiều lần tại cùng khu vực.
- **Phân hướng:** chọn hướng ra hợp lệ, đưa kiện vào đúng luồng và ghi nhận kết quả.
- **Xuất chuyến:** kiện hoặc túi chứa kiện thực sự được chấp nhận lên một chuyến và được xác nhận rời điểm theo quy trình.

Một lần đọc mã thành công không đủ để đánh dấu đã chia chọn. Một quyết định tuyến trên màn hình cũng không đủ để xác nhận kiện đã được xếp lên xe.

### 5.2. Các câu hỏi phân tích cần trả lời

1. Kết quả phân hướng được tính theo dữ liệu tại thời điểm nào? Có lưu phiên bản tuyến để giải thích quyết định cũ không?
2. Kiện không đọc được mã đi vào khu xử lý ngoại lệ nào, ai xác minh và bằng chứng nào cho phép nhập lại luồng?
3. Kiện có địa chỉ không đủ hoặc không còn tuyến khả dụng bị giữ, chuyển xử lý hay trả lại theo quy tắc nào?
4. Khi đổi tuyến, hệ thống có hủy phân công trước và ngăn một kiện đồng thời thuộc hai chuyến đang mở không?
5. Khi kiện nằm trong túi, có kiểm soát quan hệ kiện–túi và thời điểm đóng/mở túi không?

Không cần lựa chọn loại máy quét hoặc thiết kế thuật toán băng chuyền để trả lời các câu hỏi trên. Trọng tâm BA ở đây là điều kiện nghiệp vụ, trạng thái, ngoại lệ và bằng chứng kiểm chứng được.

## 6. Điểm trung chuyển: kết nối chặng và bảo toàn chuỗi bàn giao

Điểm trung chuyển được nhìn từ chức năng nối chặng: chuyển hàng giữa xe đến và xe đi, giữa các tuyến hoặc giữa các đơn vị khai thác. Hoạt động có thể gồm dỡ hàng, lưu tạm, đối chiếu, gom tải và xếp lại. Một điểm trung chuyển có thể kèm chia chọn; nhưng không được mặc định mỗi kiện đều đã được mở túi và quét riêng tại đó.

Trong mô hình cross-docking mà OSHA mô tả cho kho hàng thực phẩm, hàng được chuyển từ luồng nhận sang luồng xuất thay vì cất vào vị trí lưu kho. Đây là ví dụ giúp nhận diện chức năng chuyển luồng, không phải định nghĩa rằng mọi điểm trung chuyển ở mọi mạng đều không được lưu tạm. [OSHA: Grocery Warehousing](https://www.osha.gov/etools/grocery-warehousing).

### 6.1. Bàn giao theo túi không có nghĩa kiểm đếm từng kiện

Ví dụ túi `TUI-82` có danh sách 40 kiện và niêm phong `NP-82`. Điểm trung chuyển nhận nguyên túi rồi chuyển sang chuyến khác, không mở túi.

Có thể xác nhận: đã nhận một túi mang mã và niêm phong đã kiểm tra, có danh sách khai báo 40 kiện. Không nên diễn đạt thành: nhân viên đã kiểm đếm và xác nhận thực tế đủ 40 kiện. Muốn suy ra hành trình cho các kiện con, phải có quan hệ đóng túi đáng tin cậy, bằng chứng kiểm tra đơn vị chứa hàng và quy tắc rõ ràng về mức độ xác nhận.

Nếu túi thiếu, rách hoặc sai niêm phong, cần ghi ngoại lệ và mức độ kiểm tra thực tế. Không đóng nhận “đủ” để kịp chuyến rồi để bộ phận sau tự xử lý.

### 6.2. Chờ nối chuyến là một trạng thái vận hành cần giải thích được

Một kiện có thể đã được nhận tại điểm trung chuyển nhưng chưa được xếp đi vì chuyến tiếp theo chưa đến hoặc năng lực đã hết. Phải phân biệt:

- Đã đến điểm và đang chờ.
- Đã được phân vào chuyến dự kiến.
- Đã được xác nhận xếp và bàn giao.
- Đã rời điểm trên chuyến thực tế.

Thời gian lưu chờ cần có điểm bắt đầu/kết thúc đã thống nhất. Không dùng ngày tạo vận đơn làm thời điểm hàng vào điểm trung chuyển; cũng không dùng thời điểm tải dữ liệu lên máy chủ thay cho thời điểm sự kiện thực tế xảy ra.

## 7. Một cơ sở, nhiều vai trò; một hành trình, không bắt buộc đủ bốn điểm

```mermaid
flowchart LR
    A["Kho hoàn tất đơn: lấy và đóng gói"] --> B["Bưu cục nhận gửi: chấp nhận kiện"]
    B --> C["Trung tâm chia chọn: phân hướng"]
    C --> D["Điểm trung chuyển: nối chuyến"]
    D --> E["Bưu cục phát: tổ chức lần giao"]
    E --> F["Người nhận: xác nhận kết quả giao"]
    A --> C
    C --> E
    E --> G["Ngoại lệ: lưu chờ hoặc hoàn theo phê duyệt"]
```

Sơ đồ là hành trình minh họa, không phải tuyến chuẩn áp dụng cho mọi kiện. Mũi tên đi thẳng từ kho tới trung tâm chia chọn thể hiện hãng có thể nhận hàng trực tiếp tại kho, không qua một bưu cục nhận gửi riêng. Mũi tên từ trung tâm chia chọn tới bưu cục phát thể hiện không phải lúc nào cũng có điểm trung chuyển độc lập.

Nếu cùng địa chỉ vừa chia chọn vừa trung chuyển, mô hình dữ liệu nên giữ một mã cơ sở và nhiều chức năng/khu vực nghiệp vụ khi phù hợp. Không tạo hai địa điểm vật lý giả chỉ vì tên hai bộ phận khác nhau. Ngược lại, cũng không gộp hai cơ sở thật chỉ vì đều có nhãn “hub miền Bắc”.

| Tầng mô tả | Ví dụ giả định | Mục đích |
| --- | --- | --- |
| Cơ sở vật lý | `CS-H01` | Xác định địa chỉ và nơi giữ hàng |
| Khu vực thao tác | Cửa nhận `IN-02`, luồng chia `SORT-03`, cửa xuất `OUT-05` | Xác định nơi xảy ra quét/bàn giao |
| Chức năng được phép | Chia chọn; trung chuyển; không giao khách tại quầy | Kiểm soát nghiệp vụ được thực hiện |
| Người/đơn vị giữ hàng | Đội khai thác ca sáng, nhà thầu chuyến `CX-18` | Truy trách nhiệm vận hành theo bàn giao |
| Định tuyến | Bưu cục đích `BC-D01`, chuyến dự kiến `CX-19` | Thể hiện kế hoạch, không thay thế vị trí thực tế |

## 8. Dữ liệu cần thiết để không nhầm địa điểm với trạng thái

### 8.1. Thông tin tối thiểu của một sự kiện vận hành

Bảng sau là thiết kế nghiệp vụ minh họa, không phải schema bắt buộc của một hãng hay bản triển khai đầy đủ EPCIS.

| Trường thông tin | Ý nghĩa | Sai lệch cần tránh |
| --- | --- | --- |
| Mã sự kiện | Nhận diện một sự kiện và phát hiện gửi lại | Mỗi lần đồng bộ lại tạo một lần nhận hàng mới |
| Mã đối tượng và loại đối tượng | Kiện, túi, chuyến hoặc lần giao | Dùng mã vận đơn để thay cho mọi kiện con |
| Loại thao tác | Nhận, phân hướng, xếp chuyến, giao khách | Chỉ ghi “quét” mà không biết quét để làm gì |
| Cơ sở/khu vực xảy ra | Nơi thực hiện thao tác | Dùng bưu cục đích trong kế hoạch làm vị trí hiện tại |
| Thời điểm xảy ra và thời điểm hệ thống nhận | Phân biệt diễn biến thực tế với dữ liệu tải lên muộn | Đảo hành trình khi thiết bị mất kết nối |
| Bên giao, bên nhận, người thao tác | Phân biệt người nhập dữ liệu với đơn vị đang giữ hàng | Xem người quét mã là bên chịu mọi trách nhiệm |
| Mã chuyến/túi/biên bản liên quan | Liên kết bằng chứng bàn giao | Không truy được kiện đi trên chuyến nào |
| Kết quả và ngoại lệ | Đã chấp nhận đủ, thiếu hoặc cần xác minh | Chỉ lưu trạng thái thành công chung |

GS1 EPCIS tách thời điểm sự kiện, thời điểm kho dữ liệu ghi nhận, điểm đọc và địa điểm nghiệp vụ. Sự phân biệt đó là tham khảo hữu ích khi thiết kế nhật ký mất kết nối; nó không tự giải quyết quy tắc chuyển trạng thái cho từng mạng. [GS1: EPCIS and CBV Implementation Guideline](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/).

### 8.2. Ba nguyên tắc xử lý nhật ký

**Quét trùng:** nếu thiết bị gửi lại cùng mã sự kiện nhận kiện, giữ dấu vết nhận lại dữ liệu khi cần nhưng không tăng số kiện thực nhận, không tạo thêm trách nhiệm giữ hàng và không cộng thêm COD. Hai sự kiện khác mã nhưng nghi trùng cần quy tắc phát hiện và xác minh, không tùy tiện xóa mọi lần quét cùng kiện.

**Đến sai thứ tự:** nếu sự kiện nhận tại điểm trung chuyển tải lên sau sự kiện xuất khỏi điểm, lưu cả hai để dựng lại chuỗi theo bằng chứng và thời điểm xảy ra; không tự đưa kiện đang ở bưu cục phát quay về trạng thái “vừa đến trung chuyển”. Nếu thời điểm hoặc nội dung mâu thuẫn, giữ ngoại lệ để xác minh thay vì sửa cho hành trình trông đẹp.

**Mất kết nối:** thiết bị phải giữ được ngữ cảnh thao tác, địa điểm, thời điểm và mã sự kiện theo thiết kế đã chốt. Lúc đồng bộ, kiểm tra lại đối tượng, tính trùng và quyền thao tác; không coi thời điểm máy chủ nhận dữ liệu là thời điểm hàng mới đến.

## 9. Ví dụ hoàn chỉnh: hai kiện của một đơn đi qua các chức năng khác nhau

### 9.1. Dữ kiện và chính sách của tình huống

Các mã, thời điểm, số tiền và chính sách dưới đây được tạo cho bài học, không đại diện quy trình bắt buộc của một nhà vận chuyển.

- Đơn `DH-2401` gồm hai kiện đã đóng gói tại `FC-01`: `K-2401-A` và `K-2401-B`.
- Vận đơn `VD-2401` tham chiếu cả hai kiện.
- Tổng COD là **800.000 đồng**, được chủ hàng phê duyệt phân bổ: A **300.000 đồng**, B **500.000 đồng**; được phép giao riêng từng kiện.
- Hãng nhận trực tiếp tại kho; không có bưu cục nhận gửi độc lập trong tuyến này.
- `HUB-01` có chức năng chia chọn; `TC-02` thực hiện trung chuyển; `BC-03` tổ chức phát.
- Nhận tại cơ sở phải có xác nhận chấp nhận của bên nhận; đưa vào danh sách dự kiến chưa chuyển trách nhiệm giữ hàng.

### 9.2. Dòng sự kiện và kết quả nghiệp vụ

| Bước | Bằng chứng ghi nhận | Ý nghĩa được phép kết luận | Kết luận chưa được phép |
| --- | --- | --- | --- |
| 1 | `FC-01` kiểm đủ dòng hàng, đóng A và B, gắn mã | Hai kiện sẵn sàng bàn giao | Hãng đã nhận đủ; khách đã nhận |
| 2 | Biên bản `BG-01` được hãng chấp nhận A và B | Hai kiện đã chuyển sang bên giữ hàng tiếp theo | Hai kiện đã đến bưu cục phát |
| 3 | `HUB-01` nhận A và B, phân cùng hướng `BC-03` | Cả hai được tiếp nhận và có hướng hợp lệ | Cả hai chắc chắn đã lên chuyến |
| 4 | Chuyến `CX-18` bàn giao A tại `TC-02`; B chưa có xác nhận thực nhận | A đang do `TC-02` giữ; B có sai lệch bàn giao cần truy tìm | Tự đánh dấu B đã nhận theo danh sách dự kiến |
| 5 | `TC-02` xếp A lên chuyến đi, bên nhận xác nhận | A tiếp tục hành trình; B vẫn có hồ sơ ngoại lệ riêng | Toàn bộ vận đơn đã qua trung chuyển đủ |
| 6 | `BC-03` nhận A, giao A trong lần `LG-A-01`, có bằng chứng giao và thu 300.000 đồng | A giao thành công; nghĩa vụ còn lại 500.000 đồng thuộc B | Đơn đã hoàn tất, đủ 800.000 đồng đã thu |
| 7 | B được tìm thấy tại khu chờ xuất `HUB-01`, xác minh và tiếp tục chuyển | Vị trí B và nguyên nhân sai lệch đã được cập nhật có bằng chứng | Ghi lùi rằng `TC-02` đã nhận B từ bước 4 |
| 8 | B đến `BC-03`; lần `LG-B-01` không giao được vì người nhận vắng | Ghi thất bại của lần giao B; chưa thu 500.000 đồng | Chuyển B thành đã giao hoặc thu COD cho đủ đơn |
| 9 | Lần `LG-B-02` giao thành công, có bằng chứng và thu 500.000 đồng | Hai kiện đã giao; tổng tiền thu ghi nhận 800.000 đồng | Mặc định tiền đã nộp và chuyển đủ cho chủ hàng |

Tiền thu tại bước 6 và 9 còn phải được đối chiếu với bảng kê nộp tiền/đối soát. Nếu bảng kê chỉ ghi nhận 790.000 đồng, phát sinh chênh lệch **10.000 đồng**; không sửa giảm số phải thu hoặc xóa bằng chứng giao để làm khớp sổ.

### 9.3. Sản phẩm phân tích: bộ quy tắc tiếp nhận và hoàn thành

| Mã | Quy tắc áp dụng trong tình huống | Điều kiện đạt |
| --- | --- | --- |
| QT-01 | Quản lý vị trí và tình trạng theo từng kiện, tổng hợp lên vận đơn/đơn | A đi tiếp không kéo B sang cùng vị trí |
| QT-02 | Bàn giao chỉ xác nhận phạm vi bên nhận thực sự chấp nhận | Biên bản thiếu B tạo ngoại lệ; không tự nhận đủ |
| QT-03 | Giao thành công phải gắn kiện và lần giao cụ thể với bằng chứng | Thất bại `LG-B-01` được giữ lại; thành công thuộc `LG-B-02` |
| QT-04 | COD theo phân bổ đã phê duyệt, không phân bổ theo suy đoán tại điểm | Giao A thu 300.000 đồng, không thu toàn bộ 800.000 đồng |
| QT-05 | Kết thúc giao hàng và kết thúc đối soát tiền là hai điều kiện độc lập | Giao đủ hai kiện chưa tự đóng hồ sơ chênh lệch 10.000 đồng |
| QT-06 | Sự kiện tải lên muộn không xóa diễn biến đã có bằng chứng | Bổ sung lịch sử hợp lệ hoặc tạo yêu cầu xác minh, không ghi đè vị trí mù quáng |

**Ba quyết định thiết kế quan trọng:**

1. **Theo dõi theo kiện** vì mạng có thể tách luồng thực tế; chỉ giữ trạng thái vận đơn sẽ che mất B.
2. **Phân biệt kế hoạch và thực nhận** vì danh sách xếp chuyến có thể khác hàng được bên sau chấp nhận; cần biết điểm cuối cùng có bằng chứng giữ B.
3. **Tách lần giao, giao hàng và đối soát COD** vì B có nhiều lần giao, còn tiền nộp có thể lệch dù hai kiện đều đã được nhận.

**Nhánh biên:** nếu tình huống không cho phép giao một phần, `BC-03` phải xử lý A theo quy tắc giữ chờ hoặc xin quyết định có thẩm quyền, không lấy quy tắc cho phép giao riêng ở ví dụ này áp sang mọi đơn. Nếu chỉ có bằng chứng giao A mà không có bằng chứng thu 300.000 đồng, trạng thái giao và tiền phải được phản ánh riêng, không tự tạo số tiền thực thu.

### 9.4. Tiêu chí nghiệm thu minh họa

- **Cho trước** biên bản dự kiến gồm A và B, **khi** `TC-02` chỉ chấp nhận A, **thì** chỉ A được ghi đã nhận; B có sai lệch và vẫn truy được điểm xác nhận gần nhất.
- **Cho trước** sự kiện nhận A đã được áp dụng, **khi** cùng mã sự kiện được gửi lại, **thì** số kiện thực nhận không tăng và không sinh bản bàn giao thứ hai.
- **Cho trước** A đã được `BC-03` chấp nhận, **khi** nhật ký nhận A tại `TC-02` được tải lên muộn với thời điểm xảy ra trước đó, **thì** bổ sung lịch sử phù hợp mà không đưa vị trí hiện tại của A về `TC-02`.
- **Cho trước** A đã giao và thu 300.000 đồng, B chưa giao, **khi** tổng hợp đơn, **thì** hiển thị giao một phần, đã thu 300.000 đồng và còn nghĩa vụ 500.000 đồng; chưa kết luận hoàn tất đơn.
- **Cho trước** hai kiện đã giao và tổng thu ghi nhận 800.000 đồng, **khi** bảng kê nộp tiền là 790.000 đồng, **thì** ghi nhận chênh 10.000 đồng và chưa đánh dấu đối soát khớp.

## Lỗi thường gặp và cách sửa

| Cách hiểu sai | Hệ quả vận hành | Cách sửa trong yêu cầu |
| --- | --- | --- |
| Cơ sở nào có chữ “kho” cũng quản lý tồn SKU khả dụng | Hàng đang vận chuyển bị cộng vào tồn bán | Tách tồn sản phẩm của kho hoàn tất đơn khỏi kiện đang lưu giữ trong mạng |
| Bưu cục nào cũng cho khách đến nhận | Khách đến điểm không phục vụ nhận tại quầy | Cấu hình chức năng theo cơ sở và điều kiện dịch vụ, kiểm tra kiện sẵn sàng trước khi hướng dẫn |
| Đã quét mã là đã chia chọn xong | Không phát hiện kiện còn ở luồng lỗi hoặc sai cửa ra | Tách sự kiện đọc mã, kết quả phân hướng và xác nhận xuất chuyến |
| Một túi đã nhận đồng nghĩa từng kiện con đã được kiểm đếm | Che giấu thiếu kiện trong túi | Lưu mức kiểm tra, quan hệ kiện–túi và ngoại lệ niêm phong |
| Tạo vận đơn hoặc nhãn là đã bàn giao | Gán trách nhiệm cho bên chưa nhận hàng | Đòi bằng chứng chấp nhận của bên nhận theo quy tắc đã thống nhất |
| Một kiện có bằng chứng giao thì đóng cả đơn | Hàng còn thiếu không được tiếp tục theo dõi | Tổng hợp từ toàn bộ kiện bắt buộc; giữ lần giao riêng cho từng kiện |
| Thiết bị tải dữ liệu muộn thì cập nhật theo thứ tự máy chủ nhận | Hành trình đi lùi, vị trí hiện tại sai | Lưu hai loại thời điểm và giải quyết thứ tự theo bằng chứng nghiệp vụ |

## 10. Tự áp dụng vào một mạng thực tế

Khi khảo sát một địa điểm, hãy lập một trang mô tả gồm: mã cơ sở, chức năng được phép, đối tượng đầu vào/đầu ra, thao tác làm thay đổi trách nhiệm giữ hàng, bằng chứng bắt buộc và cách xử lý sai lệch. Sau đó thử ba tình huống: nhận thiếu một kiện, gửi lại cùng nhật ký quét và cập nhật một sự kiện cũ sau khi kiện đã đi tiếp.

Đầu ra cần chỉ rõ từng kiện đang ở đâu theo bằng chứng gần nhất, đơn vị nào đang giữ hoặc phải xác minh, trạng thái nào chỉ là dự kiến và điều kiện nào mới cho phép kết thúc công đoạn. Nếu chỉ mô tả được “hàng đang ở kho”, mô hình vẫn chưa đủ để điều hành và nghiệm thu.

## Bài thực hành

Các tình huống dưới đây độc lập, sử dụng dữ liệu giả định cho học tập. Không cộng số kiện hoặc COD giữa các bài.

1. **Phân loại chức năng từ bằng chứng.** Khảo sát bốn cơ sở: `CS-A` lưu tồn SKU, lấy hàng theo đơn rồi đóng kiện; `CS-B` chấp nhận kiện của người gửi và phân công nhân viên phát, nhưng không phục vụ khách đến nhận tại quầy; `CS-C` đọc mã, xác định hướng ra và xử lý kiện không có tuyến hợp lệ; `CS-D` nhận túi niêm phong từ chuyến đến để chuyển sang chuyến đi, không mở túi hay quét từng kiện. Hãy lập bảng bốn dòng với vai trò, đối tượng quản lý chính, bằng chứng kết thúc công đoạn và một điều không được suy ra. Nêu thêm cách mô hình hóa nếu `CS-C` đồng thời thực hiện chức năng của `CS-D` tại cùng địa chỉ.

2. **Nhận thiếu và gửi lại nhật ký.** Danh sách bàn giao `BG-51` từ `H-S` sang `TC-T` khai báo ba kiện `X`, `Y`, `Z`. Bên nhận kiểm thực tế và chỉ chấp nhận `X`, `Y` trong sự kiện `EV-52`; `Z` không có bằng chứng xếp chuyến hoặc nhận tại `TC-T`, điểm xác nhận giữ kiện gần nhất là `H-S`. Thiết bị gửi lại nguyên sự kiện `EV-52` thêm một lần. Hãy xác định số kiện thực nhận, thông tin vị trí/trách nhiệm được phép ghi cho `Z`, hồ sơ sai lệch cần mở và viết hai tiêu chí Cho trước–Khi–Thì cho nhận thiếu, quét trùng. Không tự kết luận vị trí vật lý hiện tại của `Z`.

3. **Mất kết nối và cập nhật sai thứ tự.** Với kiện `K-73`, ba sự kiện có bằng chứng hợp lệ là: `E-1` nhận tại `TC-X`, xảy ra 08:10 và tải lên 09:20 vì mất kết nối; `E-2` bàn giao xuất khỏi `TC-X`, xảy ra 08:25 và tải lên 08:26; `E-3` nhận tại `BC-Y`, xảy ra 09:00 và tải lên 09:01. Các mốc cùng một ngày, cùng múi giờ; bằng chứng của `E-2` và `E-3` đã được chấp nhận trước khi `E-1` tải lên. Hãy dựng thứ tự lịch sử, xác định vị trí hiện tại sau 09:20, chỉ ra hai trường thời điểm cần giữ và viết một tiêu chí nghiệm thu ngăn hành trình đi lùi. Nêu cách xử lý nếu thời điểm của `E-1` mâu thuẫn với biên bản thay vì phù hợp như dữ kiện trên.

4. **Thiết kế nghiệm thu giao một phần và COD.** Đơn `DH-91`, vận đơn `VD-91` có hai kiện `P1`, `P2`; chủ hàng cho phép giao riêng và duyệt COD tương ứng **450.000 đồng**, **150.000 đồng**. Cơ sở `CS-M` vừa chia chọn vừa trung chuyển; `BC-N` tổ chức phát. `P1` đã giao trong `LG-P1-1`, có bằng chứng giao và thực thu 450.000 đồng; `P2` thất bại ở `LG-P2-1`, sau đó giao thành công ở `LG-P2-2`, có bằng chứng và thu 150.000 đồng. Bảng kê nộp tiền của đúng hai khoản chỉ ghi **590.000 đồng**. Lập một phiếu quy tắc gồm cách nhận diện bốn đối tượng, cách gắn chức năng vào `CS-M`, kết quả giao và tiền ở thời điểm chỉ giao `P1` và thời điểm cuối. Viết ít nhất bốn tiêu chí Cho trước–Khi–Thì, gồm nhánh chính sách đổi sang không cho phép giao một phần; không suy ra tiền đã chuyển cho chủ hàng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bảng phân loại và cơ sở kiêm nhiệm:**

   | Cơ sở | Vai trò và đối tượng chính | Bằng chứng kết thúc công đoạn | Điều chưa được phép suy ra |
   | --- | --- | --- | --- |
   | `CS-A` | Kho hoàn tất đơn; dòng đơn, SKU, vị trí tồn và kiện sau đóng gói | Kiểm đủ hàng, đóng gói và liên kết kiện với dòng đơn | Hãng vận chuyển đã chấp nhận toàn bộ kiện |
   | `CS-B` | Bưu cục nhận gửi/tổ chức phát; kiện, vận đơn và từng lần giao | Biên nhận khi nhận gửi; bằng chứng kết quả khi phát | Khách có thể tự đến quầy nhận chỉ vì đây là bưu cục |
   | `CS-C` | Trung tâm chia chọn; kiện và hướng/tuyến ra | Kết quả phân hướng hợp lệ, xử lý ngoại lệ theo quyền | Kiện đã lên xe hoặc đã rời cơ sở |
   | `CS-D` | Điểm trung chuyển; túi, niêm phong, chuyến và biên bản bàn giao | Bên nhận chấp nhận đơn vị chứa hàng, ghi mức kiểm tra và bàn giao chuyến tiếp theo | Đã mở túi, kiểm đếm từng kiện hoặc chia chọn từng kiện |

   Khi `CS-C` kiêm trung chuyển, giữ một mã cơ sở vật lý và khai báo cả hai chức năng, có thể tách khu vực thao tác và loại sự kiện. Cách này giữ đúng vị trí thực tế nhưng vẫn phân biệt nghiệm thu phân hướng với nghiệm thu chuyển chặng; không nhân đôi cơ sở chỉ để phản ánh tên bộ phận.

2. **Nhận thiếu, không nhận bù bằng dữ liệu:** Số thực nhận tại `TC-T` là **2 kiện duy nhất**, không phải 3 theo danh sách hoặc 4 sau khi nhận lại sự kiện. Với `Z`, lưu điểm giữ hàng cuối đã được xác nhận là `H-S` và tình trạng chưa xác minh vị trí hiện tại, không gán `TC-T` làm bên đã chấp nhận. Mở sai lệch bàn giao liên kết `BG-51`, kiện thiếu `Z`, bằng chứng hai bên, người/đơn vị đầu mối xác minh và kết quả xử lý sau này. Đó là trách nhiệm điều tra vận hành theo quy trình, chưa phải kết luận trách nhiệm bồi thường.

   - **Cho trước** `BG-51` khai báo ba kiện, **khi** `TC-T` chỉ chấp nhận `X`, `Y`, **thì** thực nhận bằng 2 và phát sinh sai lệch riêng cho `Z`, không tự nhận đủ.
   - **Cho trước** `EV-52` đã áp dụng, **khi** gửi lại cùng mã và nội dung sự kiện, **thì** không thêm lần nhận hay tăng số lượng; dấu vết đồng bộ lại được giữ nếu thiết kế yêu cầu.

   Hai tiêu chí tách sai lệch vật lý khỏi lỗi truyền lặp. Sửa số lượng cho khớp danh sách sẽ che mất kiện chưa có bằng chứng.

3. **Lịch sử theo diễn biến đã xác nhận:** Thứ tự là nhận `TC-X` lúc 08:10 → xuất `TC-X` lúc 08:25 → nhận `BC-Y` lúc 09:00. Sau 09:20, vị trí hiện tại theo bằng chứng mới nhất vẫn là `BC-Y`. Phải giữ **thời điểm xảy ra** và **thời điểm hệ thống nhận** cho từng sự kiện; thời điểm tải lên của `E-1` chỉ giải thích độ trễ, không biến nó thành một lần hàng quay về `TC-X`.

   - **Cho trước** `E-2`, `E-3` đã được chấp nhận và kiện đang ở `BC-Y`, **khi** nhận `E-1` có bằng chứng phù hợp với mốc 08:10, **thì** bổ sung lịch sử trước 08:25 mà không đổi vị trí hiện tại về `TC-X`.

   Nếu `E-1` mâu thuẫn với biên bản, ghi ngoại lệ và giữ cả dữ liệu gốc lẫn bằng chứng để xác minh. Không chỉ sắp xếp mọi sự kiện theo đồng hồ rồi coi kết quả đó là sự thật; đồng hồ hoặc thao tác nhập có thể sai.

4. **Phiếu quy tắc đầu ra:** `DH-91` là đơn thương mại; `VD-91` là hồ sơ vận chuyển tham chiếu hai kiện trong mô hình giả định; `P1`, `P2` là hai đơn vị hàng vật lý; ba mã `LG-P1-1`, `LG-P2-1`, `LG-P2-2` là ba lần giao riêng. `CS-M` là một cơ sở với hai chức năng và sự kiện nghiệp vụ phân biệt, không phải hai vị trí vật lý. Khi chỉ `P1` đã giao, kết quả là giao một phần, thực thu 450.000 đồng, còn nghĩa vụ 150.000 đồng gắn `P2`; chưa đóng toàn đơn. Cuối tình huống, hai kiện đã giao, tổng thực thu ghi nhận **600.000 đồng**, bảng kê nộp **590.000 đồng**, chênh thiếu **10.000 đồng** và đối soát còn mở. Không có dữ kiện để xác nhận đã chuyển tiền cho chủ hàng.

   - **Cho trước** `CS-M` có hai chức năng, **khi** chỉ xác nhận phân hướng, **thì** ghi hoàn thành phân hướng nhưng chưa xác nhận xuất chuyến nếu thiếu bằng chứng bàn giao thực tế.
   - **Cho trước** cho phép giao riêng và COD đã phân bổ, **khi** `P1` có bằng chứng giao cùng thu 450.000 đồng, **thì** chỉ `P1` hoàn tất giao; `P2` và 150.000 đồng còn được theo dõi riêng.
   - **Cho trước** `LG-P2-1` thất bại, **khi** `LG-P2-2` thành công có bằng chứng, **thì** giữ lịch sử cả hai lần và gắn thành công với lần thứ hai, không sửa lần đầu thành thành công.
   - **Cho trước** tổng thực thu 600.000 đồng, **khi** bảng kê đúng phạm vi chỉ có 590.000 đồng, **thì** mở chênh lệch 10.000 đồng, không sửa nghĩa vụ thu hoặc đóng đối soát khớp.
   - **Cho trước** một đơn khác không cho phép giao một phần, **khi** chỉ một trong hai kiện sẵn sàng, **thì** giữ chờ hoặc xin quyết định theo chính sách có thẩm quyền, không tự lấy quyền giao riêng từ `DH-91` để áp dụng.

   Việc tách bốn đối tượng và từng loại bằng chứng giúp kết quả giao không che mất lần giao thất bại hoặc chênh lệch tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biển hiệu “kho” hoặc “hub” chưa đủ để xác định dữ liệu và chức năng cần quản lý?
2. Một trung tâm chia chọn cùng địa chỉ với điểm trung chuyển có bắt buộc phải có hai mã cơ sở vật lý không? Cần tách điều gì thay vì nhân đôi địa điểm?
3. Nhận một túi niêm phong có danh sách 40 kiện cho phép khẳng định điều gì, và chưa cho phép khẳng định điều gì?
4. Bằng chứng một kiện đã giao có đủ để kết luận tiền COD đã được chuyển cho chủ hàng không? Vì sao?
5. Vì sao kiện hoàn đến cổng kho chưa đủ để cộng sản phẩm vào tồn bán được?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Tên gọi không cho biết đầu vào, đối tượng quản lý, thao tác được phép hoặc bằng chứng kết thúc. Phải khảo sát chức năng thực tế; nếu chỉ theo tên, kiện đang lưu chuyển có thể bị hiểu sai thành tồn SKU để bán.
2. Không bắt buộc. Có thể giữ một mã cơ sở và tách chức năng, khu vực thao tác, loại sự kiện cùng điều kiện nghiệm thu; phân hướng xong khác với bàn giao lên chuyến, dù xảy ra trong cùng khuôn viên.
3. Có thể xác nhận đã chấp nhận túi, mã/niêm phong và phạm vi kiểm tra thực tế kèm danh sách khai báo. Chưa thể nói đã kiểm đếm thực tế từng kiện; muốn suy hành trình kiện con phải có liên kết kiện–túi đáng tin cậy và nêu rõ mức bằng chứng.
4. Không. Giao hàng, thu tiền, nộp tiền, đối soát và chuyển cho chủ hàng là các mốc có bằng chứng riêng. Bằng chứng giao không tự chứng minh giao dịch tiền ở các mốc sau.
5. Cần đối chiếu nội dung thực nhận, tình trạng và quyết định xử lý theo chính sách. Xác nhận kiện đến chỉ nói về di chuyển và giữ hàng, chưa chứng minh sản phẩm đạt chất lượng để đưa lại vào tồn khả dụng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi cơ sở có chức năng được phép, đối tượng đầu vào và kết quả đầu ra xác định, không chỉ có nhãn “kho/hub”.
- [ ] Kho hoàn tất đơn liên kết được dòng đơn và số lượng đóng gói với từng kiện, không trộn tồn SKU với kiện quá cảnh.
- [ ] Quyền nhận gửi, tổ chức phát và nhận tại quầy của từng bưu cục được kiểm tra riêng.
- [ ] Phân biệt lần đọc mã, kết quả phân hướng và bàn giao xuất chuyến bằng các điều kiện nghiệm thu riêng.
- [ ] Cơ sở kiêm nhiều chức năng không bị tạo trùng vị trí vật lý hoặc nhập nhằng kết quả công đoạn.
- [ ] Biên bản thực nhận thiếu tạo sai lệch cho đúng kiện; danh sách dự kiến không tự xác nhận đã nhận đủ.
- [ ] Bàn giao nguyên túi ghi rõ niêm phong, liên kết kiện–túi và mức kiểm tra, không nhận là đã kiểm đếm từng kiện.
- [ ] Gửi lại cùng sự kiện không tăng số kiện, số lần bàn giao hoặc số tiền thu hộ.
- [ ] Sự kiện tải lên muộn giữ hai loại thời điểm, không làm vị trí hiện tại đi lùi khi bổ sung lịch sử hợp lệ.
- [ ] Giao từng phần, các lần giao thất bại và nghĩa vụ COD được gắn đúng kiện, đúng chính sách đã phê duyệt.
- [ ] Đối soát tiền có bằng chứng riêng, số chênh được tính và theo dõi, không tự đóng từ bằng chứng giao hàng.
- [ ] Kiện hoàn chỉ làm tăng tồn bán được sau kiểm tra và quyết định nhập lại hợp lệ.

## Tổng kết

Bốn vai trò khác nhau trước hết ở **đối tượng xử lý và kết quả cần tạo ra**: kho hoàn tất đơn xử lý sản phẩm theo đơn; bưu cục thực hiện dịch vụ giao nhận trong phạm vi được giao; trung tâm chia chọn phân hướng; điểm trung chuyển nối chặng và kiểm soát bàn giao. Một cơ sở có thể kiêm nhiều vai trò, một hành trình có thể bỏ qua một số loại điểm.

Với người phân tích nghiệp vụ logistics, câu hỏi quyết định không phải “đây là loại kho gì” mà là “thao tác nào đã xảy ra, trên đối tượng nào, ai chấp nhận và có bằng chứng gì”. Đó là nền tảng để xử lý giao một phần, quét trùng, sự kiện đến sai thứ tự, mất kết nối và chênh lệch COD mà không làm sai hành trình của kiện.

## Tài liệu tham khảo

1. [DHL Fulfillment Network](https://www.dhl.com/vn-en/microsites/supply-chain/fulfillment-network.html): tham khảo phạm vi lưu hàng, lấy hàng và đóng gói trong dịch vụ hoàn tất đơn.
2. [Vietnam Post: Hỗ trợ khách hàng](https://vietnampost.vn/vi/ho-tro): tra cứu điều kiện nhận gửi, hướng dẫn bưu gửi và thông tin bưu cục của một mạng cụ thể; không dùng để suy ra chức năng của mọi doanh nghiệp.
3. [Vietnam Post: Hệ thống chia chọn tự động](https://vnpost.vn/vi/hoat-dong-nganh/vietnam-post-van-hanh-he-thong-chia-chon-tu-dong-hang-chuc-nghin-buu-kien-moi-gio): tham khảo quan hệ giữa đọc mã bưu gửi và hoạt động chia chọn; bài này không sử dụng số liệu công suất làm định mức chung.
4. [OSHA: Grocery Warehousing](https://www.osha.gov/etools/grocery-warehousing): đối chiếu lưu kho, lấy hàng và cross-docking trong bối cảnh kho hàng thực phẩm; không thay thế quy trình của mạng chuyển phát.
5. [GS1: EPCIS and CBV Implementation Guideline 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/): tham khảo các khái niệm thời điểm, điểm đọc và địa điểm nghiệp vụ khi phân tích nhật ký theo dõi hàng.
