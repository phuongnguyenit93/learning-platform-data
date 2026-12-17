# Phân biệt nhập hàng lưu kho với tiếp nhận kiện để chuyển tiếp

> Một xe đưa hàng qua cửa kho chưa cho biết kho đang bổ sung hàng để thực hiện đơn hay chỉ nhận giữ các kiện trên hành trình vận chuyển. Phải xác định mục đích nhận, đối tượng được kiểm, phạm vi trách nhiệm và bằng chứng đủ cho từng kết luận; kiện nằm qua đêm ở trung tâm không tự trở thành hàng tồn có thể đem bán.

## Mục tiêu học tập

- Phân biệt mục đích nhập sản phẩm để lưu/cấp theo đơn với nhận giữ kiện để tiếp tục một dịch vụ vận chuyển.
- Xác định đúng đơn vị kiểm đếm, phạm vi bằng chứng và quyền sử dụng hàng trong từng luồng nhận.
- Lập bảng đối chiếu lượng dự kiến, thực nhận, chờ kiểm và phần thiếu mà không cộng trùng các cấp bao gói.
- Thiết kế kết quả nhận từng phần, nhận bổ sung và chuyển mục đích có căn cứ, giữ được trách nhiệm và lịch sử.
- Kiểm chứng cách xử lý bản quét trùng/đến muộn và tách kết quả nhận kho khỏi POD, COD thu–nộp.

Bài học xem xét hai luồng có thể diễn ra trong cùng một cơ sở: **nhập hàng để lưu trữ và quản lý lượng sản phẩm**, và **tiếp nhận kiện đã đóng để tiếp tục chuyển đến nơi khác**. Trọng tâm là yêu cầu nghiệp vụ tại cửa nhận, không phải cách cấu hình một phần mềm kho hoặc hướng dẫn hạch toán kế toán.

Các mã, thời điểm, số lượng và chính sách trong ví dụ là dữ liệu giả định của dịch vụ học tập. Hàng hóa là văn phòng phẩm và đồ gia dụng thông thường. Việc nhận giữ, quyền sở hữu, giá trị tồn kế toán và quyền sử dụng hàng phải được xác định theo thỏa thuận và quy trình áp dụng; không suy chúng từ một chữ ký hay một bản quét.

## 1. Phân biệt bằng mục đích nghiệp vụ, không bằng tên địa điểm

### 1.1. Nhập hàng lưu kho

Ở luồng này, đầu ra cần quản lý là **lượng hàng của đúng chủ hàng, mã hàng, đơn vị tính và tình trạng**, tại vị trí phù hợp trong kho. Hàng có thể được nhận từ nhà cung cấp, kho khác, sản xuất hoặc một luồng hoàn được cho phép. Nguồn khác nhau có thể có điều kiện kiểm và quyền chấp nhận khác nhau.

Ví dụ, chủ hàng thuê kho giữ 30 cuốn sổ để sau đó lấy theo từng đơn bán. Ba thùng bên ngoài là đơn vị vận chuyển hoặc kiểm đếm tại cửa. Muốn xác nhận 30 cuốn, phải có căn cứ kiểm nội dung ở mức được quy định, không chỉ đếm ba thùng.

Một hồ sơ nhận phù hợp cần giúp trả lời:

- Kho được yêu cầu nhận phần hàng nào và cho chủ hàng nào?
- Số đã kiểm thực tế là bao nhiêu, theo đơn vị nào?
- Phần nào được chấp nhận, phần nào có chênh lệch hoặc đang chờ quyết định?
- Hàng đã có vị trí giữ chưa, đã được phép cấp cho đơn hay vẫn bị giữ để kiểm?
- Ai xử lý phần thiếu, thừa hoặc sai mã/lô và căn cứ nào đóng hồ sơ?

**Nhận vào kho không nhất thiết là sẵn sàng xuất.** Trong các giải pháp quản lý tồn, một lần nhận có thể được đưa vào phần chờ kiểm chất lượng thay vì được cấp dùng ngay. Đây là ví dụ cho việc cần tách kết quả nhận khỏi quyền sử dụng; không áp nguyên tên trạng thái của một sản phẩm vào mọi doanh nghiệp. [SAP: Planning Goods Receipts Using Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/9a63bd534f22b44ce10000000a174cb4.html?locale=en-US).

### 1.2. Tiếp nhận kiện để chuyển tiếp

Ở luồng này, đầu ra cốt lõi là **tập kiện được bên nhận chấp nhận giữ, tình trạng nhận, nơi giữ và công việc tiếp theo của từng kiện**. Kho có thể đối chiếu vận đơn, danh sách bàn giao, niêm phong hoặc mã kiện, rồi phân hướng và bàn giao chặng sau.

Một kiện có thể chứa nhiều sản phẩm nhưng trung tâm chỉ được kiểm ngoại quan và nhận nguyên kiện. Khi đó, xác nhận nhận kiện không được diễn đạt thành “đã kiểm đủ sản phẩm bên trong”. Việc không mở kiện không đồng nghĩa không cần kiểm: vẫn cần đúng mã, đúng phạm vi, số kiện riêng biệt, mức bằng chứng và quyết định đối với bất thường.

Các câu hỏi chính là:

- Kiện nào đã được xuất trình và kiện nào thực sự được chấp nhận?
- Kiện có thuộc đúng đợt bàn giao, dịch vụ và phạm vi vận đơn không?
- Ai giữ kiện từ mốc nào, có bảo lưu gì và cần chuyển cho ai tiếp theo?
- Có đủ điều kiện phân hướng, lên chuyến hay phải chờ xác minh?
- Phần chưa bàn giao còn thuộc ai xử lý, chứ không chỉ đang mang nhãn “thiếu”?

### 1.3. Không tạo hai loại cơ sở loại trừ nhau

Một kho hoàn tất đơn có thể vừa lưu sản phẩm vừa nhận kiện hoàn; một trung tâm vận chuyển có thể có khu giữ kiện chờ phát và khu xử lý ngoại lệ. **Phân loại theo luồng của đúng đối tượng và công việc**, không bắt mọi thứ trong cùng tòa nhà dùng chung một quy tắc nhận.

Ngược lại, chuyển tiếp có thể cần lưu qua đêm vì giờ chốt hoặc thiếu chuyến. Thời gian nằm tại cơ sở không tự đổi mục đích thành tồn sản phẩm. Muốn chuyển mục đích phải có quyết định, phạm vi lượng, bên có quyền và lịch sử liên kết, không chỉ chuyển kiện sang một kệ khác.

## 2. Bảng đối chiếu hai luồng tại cửa nhận

| Tiêu chí | Nhập hàng lưu kho | Tiếp nhận kiện để chuyển tiếp |
| --- | --- | --- |
| Mục đích | Quản lý lượng hàng cho lưu giữ, sử dụng hoặc thực hiện nhu cầu sau đó | Giữ đúng kiện và tiếp tục hành trình dịch vụ |
| Đơn vị cần kết luận | Dòng hàng với mã, lượng, đơn vị và thuộc tính cần quản lý | Kiện hoặc đơn vị gom, trong phạm vi xác nhận đã quy định |
| Hồ sơ dự kiến | Yêu cầu nhập, dòng hàng, chủ hàng, nguồn, điều kiện kiểm | Bảng kê bàn giao, vận đơn, mã kiện, chặng/điểm đích |
| Kiểm số lượng | Đối chiếu lượng theo dòng và đơn vị tính; mức mở kiểm do quy trình quyết định | Đối chiếu tập mã kiện; không dùng số lượt quét thay cho số kiện |
| Kiểm nội dung | Có thể kiểm mã, lô, sê ri hoặc chất lượng theo phạm vi được giao | Thường nhận nguyên kiện theo thỏa thuận; chỉ kết luận về phần đã kiểm |
| Chênh lệch | Thiếu/thừa lượng, sai mã hoặc thuộc tính, chưa đạt điều kiện nhận | Thiếu/ngoài phạm vi kiện, trùng mã, sai hướng, không khớp bàn giao |
| Kết quả nhận | Lượng thực nhận được chấp nhận với trạng thái và nơi giữ | Kiện được nhận giữ, tình trạng và công việc tiếp theo |
| Điều kiện đi tiếp | Đủ điều kiện đưa vào vị trí và cấp dùng/xuất theo quy tắc | Đủ điều kiện phân hướng, bàn giao tuyến hoặc tiếp tục xử lý |
| Báo cáo còn mở | Lượng chưa nhận, chênh lệch, phần chờ kiểm hoặc chưa có vị trí | Kiện chưa bàn giao, tồn tại điểm, lỡ chuyến, chờ xác minh và chủ việc |
| Quan hệ với đơn hàng | Lượng nhập có thể phục vụ nhiều đơn về sau; chưa đồng nghĩa đơn bán đã giao | Một kiện đến kho chỉ là mốc hành trình, chưa đồng nghĩa đơn khách đã nhận |
| Quan hệ với tiền | Có thể liên quan chi phí hay chứng từ mua nhưng không tự xác nhận thanh toán | COD theo kết quả giao và giao dịch thực thu riêng; nhận kiện chưa tạo thực thu |

Bảng là khung phân tích, không phải danh mục chứng từ bắt buộc cho mọi mạng. Với hàng nhận theo bao niêm phong, cần thêm mức kiểm: **nhận một bao nguyên trạng** khác với **kiểm và chấp nhận mọi kiện con**. Một câu “nhận đủ” phải chỉ rõ đủ cái gì.

## 3. Bốn đối tượng logistics và hai cách nhìn lượng hàng

### 3.1. Đơn hàng, kiện, vận đơn và lần giao không thay thế nhau

| Đối tượng | Vai trò trong bài toán nhận | Kết luận không được suy ra từ việc kho nhận |
| --- | --- | --- |
| Đơn hàng | Nhu cầu thương mại hoặc yêu cầu dịch vụ; nối đến các phần hàng được thực hiện | Đã giao toàn bộ nhu cầu cho người nhận |
| Kiện hàng | Đơn vị vật lý cần nhận diện trong bàn giao và hành trình | Đã kiểm đủ mọi món bên trong nếu chỉ nhận nguyên kiện |
| Vận đơn | Phạm vi dịch vụ vận chuyển và liên kết các kiện theo mô hình đã chốt | Mọi kiện thuộc vận đơn đều đến khi mới có một kiện được nhận |
| Lần giao | Một lượt thực hiện giao đến người nhận với kết quả theo phạm vi | Có lần giao thành công chỉ vì kiện được quét tại trung tâm |

Ở luồng lưu kho, cần thêm **dòng hàng nhập** và **đơn vị chứa**. Một pallet có thể chứa nhiều dòng, một dòng có thể trải trên nhiều thùng. Các quan hệ này cần được giữ lại để đi từ số thùng tại cửa đến lượng có thể cấp cho đơn, nhưng không được nhân lượng khi ghi cả cấp pallet, thùng và sản phẩm.

### 3.2. Hàng đang giữ không đồng nghĩa hàng có thể cấp cho đơn

Một cơ sở có thể cần ít nhất hai góc nhìn:

1. **Đối tượng vật lý đang thuộc phạm vi giữ:** kiện/thùng nào ở khu nào, ai giữ và có bằng chứng gì.
2. **Lượng sản phẩm theo mục đích và quyền sử dụng:** mã hàng nào, thuộc chủ hàng nào, bao nhiêu đã đạt điều kiện cấp cho công việc.

Đây không nhất thiết là hai bảng kỹ thuật hoặc hai hệ thống. Điều bắt buộc là hai ý nghĩa không được trộn. Một kiện chuyển tiếp vẫn có thể nằm trong danh sách tồn tại trung tâm để theo dõi trách nhiệm. Danh sách đó không tự cho phép bộ phận bán hàng lấy sản phẩm bên trong để thực hiện đơn khác.

Định nghĩa trong chuẩn cũng phải đọc theo ngữ cảnh. GS1 CBV phân biệt các bước `arriving`, `accepting`, `receiving` và `stocking`; không nên dịch tất cả thành một mã “nhập kho”. Nếu áp dụng EPCIS, phải chọn cách biểu diễn theo đúng nghĩa của chuẩn và hồ sơ thực tế, không gắn máy móc một mã tiếng Anh với một nhãn nội bộ. [GS1: Core Business Vocabulary – Business Step](https://ref.gs1.org/cbv/BizStep).

### 3.3. Không cộng các cấp đếm khác nhau

Giả sử có ba thùng, mỗi thùng khai 10 cuốn sổ. “3 thùng” và “30 cuốn” mô tả hai đại lượng khác nhau của cùng lô hàng, không phải 33 đơn vị để cộng vào báo cáo. Nếu mở kiểm chỉ thấy 28 cuốn, phải giữ được cả:

- Ba thùng đã được xuất trình và xử lý theo hồ sơ nhận.
- 28 cuốn thực kiểm; hai cuốn thiếu so với kế hoạch.
- Lượng theo từng dòng/tình trạng, vị trí và quyết định dùng hoặc chờ.

Tương tự, cùng một mã kiện quét ba lần vẫn chỉ là một kiện nếu cả ba bản quét hợp lệ đều nói về cùng vật thể. Hai vật thể cùng nhãn lại là vấn đề danh tính cần giữ riêng, không tự gộp thành một kiện đã nhận.

## 4. Tách các cổng xác nhận trong quy trình nhận

Một từ “nhập” thường đang che ít nhất sáu mốc. Khi phân tích, hãy đặt tên theo kết quả mà mốc thật sự chứng minh.

| Mốc | Điều được xác nhận | Điều vẫn có thể còn mở |
| --- | --- | --- |
| Xe tới cửa | Phương tiện hoặc chuyến đã đến điểm được ghi nhận | Hàng còn trên xe; chưa kiểm mã; chưa chuyển giữ |
| Xuất trình hàng | Có các vật thể được đưa vào phạm vi kiểm | Chưa chắc đúng danh sách hoặc đủ điều kiện nhận |
| Kiểm và đối chiếu | Có kết quả kiểm theo mức, lượng và bằng chứng | Bất đồng, quyền chấp nhận hoặc điều kiện còn thiếu |
| Chấp nhận nhận giữ | Bên nhận xác nhận giữ đúng phạm vi, tại mốc có căn cứ | Chờ kiểm sâu, giữ ngoại lệ, chưa cho xuất hoặc cấp dùng |
| Hoàn thành công việc nội bộ | Có xác nhận đưa đúng hàng vào vị trí/khu xử lý | Chưa hẳn đã được giải phóng mọi chặn hoặc lên chuyến |
| Bàn giao bước sau | Bên tiếp theo chấp nhận đúng phạm vi hàng | Kết quả giao cuối, chứng từ hoặc tiền vẫn riêng |

Các mốc có thể xảy ra sát nhau, và quy trình có thể kết hợp một số xác nhận. Nhưng khi điều kiện thất bại, hồ sơ vẫn phải cho biết **đang dừng ở cổng nào**. Không tạo một bước giả chỉ để đủ số trạng thái; cũng không bỏ mất ranh giới có hậu quả vận hành.

```mermaid
flowchart TD
    A["Xe và hàng đến điểm nhận"] --> B["Xác định mục đích cùng phạm vi hồ sơ"]
    B --> C["Đối chiếu danh tính và phần hàng xuất trình"]
    C --> D{"Đủ điều kiện nhận đúng phạm vi?"}
    D -->|Chưa| E["Giữ kết quả kiểm, mở ngoại lệ và giao người xử lý"]
    E --> C
    D -->|Đủ| F["Xác nhận nhận giữ và tình trạng"]
    F --> G{"Luồng đã được chấp thuận?"}
    G -->|Lưu kho| H["Xác nhận lượng theo dòng, chủ hàng và đơn vị"]
    H --> I["Đưa vào vị trí và áp quyền cấp dùng"]
    G -->|Chuyển tiếp| J["Giữ mã kiện, đích chặng và thời hạn xử lý"]
    J --> K["Phân hướng, giữ chờ hoặc chuẩn bị xuất"]
    K --> L["Bên chặng sau xác nhận nhận kiện"]
    I --> M["Đối chiếu lượng và phần việc còn mở"]
    L --> M
```

Một bài kiểm tra tốt là bỏ chữ “kho” ra khỏi tên trạng thái và hỏi: **ai vừa xác nhận điều gì cho phần hàng nào?** Nếu không trả lời được, quy trình còn đang dựa quá nhiều vào tên màn hình.

## 5. Hồ sơ, quyền và đối chiếu cho từng nhánh

### 5.1. Hồ sơ nhập hàng lưu kho

Bộ dữ liệu nghiệp vụ nên thể hiện tối thiểu:

- Mã lần nhận và nguồn yêu cầu nhập; chủ hàng hoặc đơn vị có quyền quyết định.
- Dòng dự kiến: mã hàng, lượng, đơn vị; lô/sê ri/hạn dùng chỉ khi đối tượng cần quản lý có thuộc tính đó.
- Đơn vị chứa đã xuất trình và quan hệ với các dòng; không tự suy số món từ số nhãn.
- Kết quả kiểm thực tế và mức kiểm, kể cả chỗ chưa đủ căn cứ.
- Lượng chấp nhận theo tình trạng; lượng chờ, từ chối hoặc thiếu và người xử lý.
- Nơi giữ, xác nhận đưa vào vị trí và điều kiện cho phép cấp hàng.
- Bằng chứng, người quyết định, thời điểm hiệu lực và quan hệ với lần sửa hoặc nhận bổ sung.

Không phải mọi trường đều phải nhập tay hoặc lặp trên mọi màn hình. Yêu cầu là có thể truy được quyết định và không tạo tồn khả dụng từ dữ liệu dự kiến.

### 5.2. Hồ sơ tiếp nhận kiện chuyển tiếp

Tập trung vào các liên kết khác:

- Bảng kê/chặng/phiên bản mà hai bên đang đối chiếu.
- Tập mã kiện dự kiến, quan sát và chấp nhận; vận đơn tương ứng.
- Bên giao và bên nhận, thẩm quyền, mốc chuyển giữ và mức bảo lưu.
- Địa điểm kiểm khác với vị trí giữ được xác nhận, nếu có.
- Kết quả ngoại quan hoặc niêm phong trong phạm vi được phép; không ghi kết luận nội dung vượt mức kiểm.
- Đích chặng, hướng phân loại, giờ xử lý hoặc điều kiện giữ chờ.
- Bằng chứng xuất và chấp nhận của bước sau; phần chưa đi có công việc còn mở.

Nếu cùng cửa nhận phục vụ cả hai nhánh, phải đủ thông tin phân biệt trước khi áp kết quả. Mã khách hoặc tên kho chưa chắc đủ: cùng một chủ hàng có thể gửi sản phẩm để lưu và gửi kiện đã đóng để giao ngay trong một chuyến.

### 5.3. Đối chiếu bằng tập và lượng, không cân số cho đẹp

Với một đợt chuyển tiếp có tập dự kiến `P`, tập được chấp nhận thuộc kế hoạch `A` và phần chưa nhận `U`, có thể kiểm:

`P = A ∪ U`, với `A ∩ U = ∅`.

Kiện ngoài kế hoạch là tập riêng, không được tự thêm vào `A` cho đến khi danh tính, dịch vụ và quyền nhận được xác nhận. Nhận bổ sung làm thay đổi kết quả ở mốc sau, không sửa lùi rằng kiện đã có từ đợt đầu.

Ở luồng lưu kho, dùng phương trình theo **cùng dòng, cùng đơn vị và cùng phạm vi**. Ví dụ 30 cuốn dự kiến = 28 cuốn thực nhận được chấp nhận + 2 cuốn còn thiếu. Bên trong 28 cuốn, 20 được cấp dùng và 8 chờ kiểm. Không cộng 28 với 20 và 8 thành 56 cuốn; 20 và 8 là phân bố của 28.

Phương trình kiểm số không thay thế bằng chứng. Nếu chỉ biết tổng khớp nhưng không biết từng kiện hoặc từng dòng nào được chấp nhận, chưa đủ để chuyển trách nhiệm hay phát hành báo cáo “nhận đủ”.

## 6. Những luồng dễ bị phân loại nhầm

### 6.1. Cross-docking không có nghĩa là bỏ xác nhận nhận hàng

Cross-docking hướng phần hàng phù hợp từ nguồn nhận sang khu xuất hoặc khu chờ xuất, giảm nhu cầu đưa vào vị trí lưu thông thường. Tài liệu Microsoft cũng mô tả phần không phù hợp chuyển tiếp có thể vẫn đi theo đưa vào vị trí thông thường. Vì vậy, một lần nhận có thể chia hướng xử lý; không phải mọi thứ đi qua cửa đều cùng đích. [Microsoft Learn: Planned cross-docking](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/planned-cross-docking).

Tuy nhiên, **cross-docking hàng tồn để thực hiện đơn** và **trung tâm nhận kiện vận chuyển nguyên trạng** không phải hai tên đồng nghĩa. Cả hai có thể tránh lưu dài ngày, nhưng đối tượng và nghĩa vụ khác nhau. Người phân tích phải hỏi có xác nhận lượng sản phẩm/cấp dùng hay chỉ nhận giữ kiện; không lấy thuật ngữ tối ưu luồng hàng để bỏ cổng kiểm.

### 6.2. Kiện chờ ở kho nhiều ngày vẫn có thể là kiện chuyển tiếp

Một kiện bị lỡ chuyến hai ngày cần vị trí giữ, người theo dõi và điều kiện bảo quản đã chốt. Nó có thể xuất hiện trên báo cáo “tồn kiện tại điểm”. Việc này không biến nó thành hàng có thể phân bổ cho một đơn mới, cũng không mặc nhiên cho phép mở kiện để lấy một phần nội dung.

Công việc đúng là xử lý lỡ chuyến hoặc quyết định thay hướng theo thẩm quyền, chứ không đổi loại nghiệp vụ chỉ để xóa cảnh báo thời gian lưu.

### 6.3. Hàng hoàn cần quyết định mục đích nhận mới

Kho nhận lại một kiện hoàn không tự biết sản phẩm bên trong có thể bán tiếp. Cần giữ liên kết với lần giao, yêu cầu hoàn và bằng chứng nhận hoàn; nếu muốn đưa sản phẩm về tồn để thực hiện nhu cầu mới, phải có bước kiểm và chấp nhận lượng/tình trạng phù hợp.

Ngược lại, kiện hoàn có thể chỉ đi qua trung tâm để tiếp tục về người gửi. Trung tâm không được tự ghi sản phẩm vào tồn chủ hàng của kho lưu trữ chỉ vì kiện đang đi theo chiều ngược.

### 6.4. Thay mục đích giữa hành trình không phải sửa một nhãn

Nếu chủ hàng yêu cầu giữ một phần hàng vốn định chuyển tiếp để nhập lưu, cần xác minh:

1. Đúng chủ thể được phép ra chỉ dẫn và đúng phần hàng bị ảnh hưởng.
2. Đơn/chặng cũ đã có kết quả nào và công việc nào phải dừng hoặc thay thế.
3. Quyền kiểm, lượng và đơn vị cần xác nhận cho nhánh mới.
4. Vị trí, bên giữ và điều kiện cấp dùng sau chuyển mục đích.
5. Quan hệ nối từ kiện/hồ sơ cũ sang kết quả mới để không đếm hai lần.

Nếu chưa đủ căn cứ, ghi chờ quyết định và giao người xử lý. Không tự mở một kiện đang bị tranh chấp chỉ để tạo đủ lượng nhập dự kiến.

## 7. Ví dụ hoàn chỉnh: cùng cửa nhận, hai mục đích khác nhau

### 7.1. Dữ kiện và chính sách đã chốt

Cơ sở `KHO-09` có khu lưu sản phẩm `L`, khu chuyển tiếp `T` và khu chờ xác minh `X`. Cùng sáng ngày D, xe mang hai bộ hàng độc lập:

| Hồ sơ | Mục đích | Dự kiến | Quy tắc kiểm và chấp nhận |
| --- | --- | --- | --- |
| `NH-81`, chủ hàng `CH-S` | Nhập lưu văn phòng phẩm | Ba thùng S1/S2/S3, mỗi thùng khai 10 cuốn sổ mã `SO-A`; tổng 30 cuốn | Kho được mở kiểm theo quy trình; lượng được cấp dùng chỉ sau kết quả và quyết định tương ứng |
| `BG-81`, khách `CH-T` | Nhận nguyên kiện để chuyển tiếp | `VD-81` có A/B; `VD-82` có C/D; tổng bốn kiện | Nhận theo mã kiện và ngoại quan; không mở nội dung; bên nhận xác nhận từng kiện |

Mã S1/S2/S3 trong bài chỉ là mã thùng nội bộ. A/B/C/D là mã kiện được theo dõi độc lập. Không dùng các mã ngắn này như ví dụ về cấu trúc mã chuẩn ngành.

Với nhánh chuyển tiếp, khách đã chấp thuận giao riêng từng kiện, phân bổ COD: A 250.000 đồng, B 150.000, C 200.000, D 300.000; tổng kế hoạch 900.000 đồng. Không thu phí vận chuyển trong COD của ví dụ. Nhận kiện tại kho chưa phát sinh khoản COD thực thu.

Kho có thể nhận giữ C với bảo lưu về băng dán bên ngoài, nhưng phải đặt ở X và chờ người có quyền cho đi tiếp. Bảo lưu không xác nhận hàng bên trong hỏng hay còn đủ. D chưa xuất trình thì chưa có xác nhận nhận giữ tại kho.

### 7.2. Nhật ký nhận và xử lý

| Mốc | Sự việc và bằng chứng | Kết luận đúng phạm vi |
| --- | --- | --- |
| 08:00 | Xe tới cửa, cả hai hồ sơ xuất hiện trên danh sách dự kiến | Xe đã đến; chưa nhận đủ hai bộ hàng |
| 08:10 | Mở kiểm S1 và S2, mỗi thùng có đủ 10 cuốn `SO-A`; kết quả được chấp nhận | 20 cuốn có căn cứ thực nhận; tiếp tục đưa vào vị trí L theo công việc đã giao |
| 08:15 | S3 chỉ có tám cuốn; hai cuốn có trên danh sách nhưng không tìm thấy | Ghi thực kiểm tám, thiếu hai; không sửa số dự kiến thành 28 để che chênh lệch |
| 08:20 | Người có quyền cho nhận giữ tám cuốn S3 ở trạng thái chờ kiểm; hồ sơ kiểm sâu được giao | Tổng lượng đã nhận 28; 20 đạt kiểm để tiếp tục đưa vào vị trí, tám chờ; hai thiếu còn mở với đầu mối nguồn hàng |
| 08:25 | Bên giao và kho cùng xác nhận A/B; C có băng dán không khớp mô tả và được nhận giữ có bảo lưu; D chưa có trước mặt | A/B ở T; C ở X với chủ việc; D vẫn là phần chưa bàn giao, không tự coi kho làm mất |
| 08:28 | Nhân viên gửi lại bản quét B do mất phản hồi; nội dung và mã sự kiện không đổi | Lưu dấu gửi lại nếu cần; số kiện nhận vẫn là ba, không phải bốn |
| 08:35 | Xác nhận đưa 20 cuốn vào vị trí L-01; C đã có vị trí X-02 | Có vị trí được xác nhận cho đúng đối tượng; C không tạo tồn 200 cuốn hay một lượng sản phẩm suy từ nhãn |
| 09:00 | Kết quả kiểm tám cuốn S3 đạt; người có quyền giải phóng và kho xác nhận đưa vào L-02 | 28 cuốn đã đạt điều kiện cấp dùng; phần thiếu hai vẫn mở, không bị đóng theo kết quả kiểm |
| 09:30 | D được tìm thấy trên xe; lập xác nhận bổ sung `BG-81-BS1`, kho nhận D | Bốn kiện đã được nhận qua hai mốc; không sửa biên bản 08:25 thành nhận đủ ngay từ đầu |
| 10:00 | Bên tuyến nhận A/B, đối chiếu và ký đúng hai kiện | A/B rời phạm vi giữ của công đoạn kho theo bằng chứng; C/D chưa bị kéo sang cùng kết quả |
| 10:20 | Hồ sơ của C được xác minh, khách và người có quyền chấp thuận cho chuyển tiếp với ghi nhận hiện trạng; không mở kiểm nội dung | C được phép đi tiếp theo căn cứ đã duyệt; bảo lưu cũ vẫn còn trong lịch sử |
| 11:00 | Bên tuyến nhận C/D và xác nhận danh sách chặng sau | Kết thúc công việc chuyển tiếp của kho cho C/D trong phạm vi đã chấp nhận |

Thiết bị có thể tải bản quét “đang kiểm B” lúc 09:40 dù sự việc xảy ra trước 08:25. Bản tin này bổ sung lịch sử; không kéo B từ kết quả nhận đã chấp nhận về “chưa nhận”. Một xung đột khác nội dung hoặc không khớp vật thể phải được tách sang xác minh, không mặc định mọi bản đến muộn đều vô hại.

### 7.3. Sản phẩm đầu ra sau nhận kho

**Phiếu lượng lưu kho `NH-81` sau 09:00:**

| Đại lượng | Kết quả | Căn cứ và phần còn mở |
| --- | ---: | --- |
| Dự kiến `SO-A` | 30 cuốn | Yêu cầu nhập gốc được giữ nguyên |
| Thực nhận được chấp nhận | 28 cuốn | S1 10 + S2 10 + S3 8 |
| Đã đủ điều kiện cấp dùng và có vị trí | 28 cuốn | 20 ở L-01, tám ở L-02 sau quyết định kiểm |
| Chờ kiểm còn lại | 0 cuốn | Hồ sơ kiểm tám cuốn đã được giải quyết |
| Thiếu so với dự kiến | 2 cuốn | Chủ việc đối chiếu với nguồn hàng vẫn chưa đóng |

**Bảng chuyển tiếp `BG-81` theo mốc chốt:**

| Mốc chốt | Đã nhận giữ tại kho | Chưa bàn giao | Phân bố đang giữ/đã bàn giao bước sau |
| --- | --- | --- | --- |
| 08:40 | A/B/C | D | A/B ở T; C ở X, chưa được cho đi |
| 09:40 | A/B/C/D | Không còn trong bộ dự kiến | A/B/D ở T; C ở X |
| 10:10 | A/B/C/D | Không còn | A/B đã được tuyến nhận; C ở X, D ở T |
| 11:10 | A/B/C/D | Không còn | A/B/C/D đã được tuyến tiếp theo nhận đúng phạm vi |

Không cộng 28 cuốn lưu kho với bốn kiện chuyển tiếp thành một chỉ tiêu “32 hàng nhập”. Nếu cần chỉ tiêu khối lượng thao tác cửa nhận, phải định nghĩa đại lượng đo riêng và không làm mất các số chi tiết khác đơn vị.

Bộ quy tắc nghiệm thu cho hai hồ sơ:

| Mã | Điều kiện và sự kiện | Kết quả cần quan sát |
| --- | --- | --- |
| R1 | Xe có cả `NH-81` và `BG-81` cùng tới cửa | Mỗi phần hàng được nối đúng mục đích; không chỉ dùng biển số xe để áp một loại nhận cho tất cả |
| R2 | S3 kiểm được tám thay vì 10 | Lưu tám thực nhận và hai thiếu; không ghi đủ 30 cuốn |
| R3 | Tám cuốn chưa có quyết định kiểm đạt | Chúng không được cấp cho đơn dù đã được kho nhận giữ |
| R4 | B quét lại cùng sự kiện đã nhận | Số kiện duy nhất vẫn là A/B/C tại mốc 08:40 |
| R5 | D chưa được xuất trình | Không tạo nhận kho cho D và không kết luận nguyên nhân mất hàng |
| R6 | D nhận bổ sung 09:30 | Có hồ sơ và thời điểm mới; báo cáo 08:40 không bị viết lại |
| R7 | C có bảo lưu ngoại quan | Giữ trách nhiệm và người xử lý, chặn xuất đến khi đủ căn cứ; không cộng sản phẩm bên trong vào tồn cấp dùng |
| R8 | Tuyến chỉ nhận A/B lúc 10:00 | C/D vẫn nằm trong phần việc của kho; không đóng toàn bộ bảng kê bằng kết quả A/B |

### 7.4. Nối đến POD và COD mà không đổi nghĩa kết quả nhận

Ở ngày D+1, A/B/C được người nhận chấp nhận trong các lần giao tương ứng, có POD theo kiện; tổng thực thu là 250.000 + 150.000 + 200.000 = **600.000 đồng**. D bị người nhận từ chối, sau đó có chỉ dẫn hoàn hợp lệ; đến D+3 bên nhận hoàn ký nhận D. D không phát sinh COD thực thu trong nhánh này.

Bảng kê thu thô chứa A 250.000, B 150.000, C 200.000 và bản gửi lại của cùng giao dịch C 200.000: tổng dòng thô **800.000 đồng**, nhưng thực thu được chấp nhận chỉ **600.000 đồng**. Quỹ xác nhận thực nhận 590.000 đồng, nên chênh nộp đang mở là **10.000 đồng**. Phần 300.000 đồng của D chưa từng thu không phải khoản nhân viên đã thu mà làm thiếu.

Kết quả đúng phải đồng thời giữ được:

- `NH-81`: 28 cuốn đạt điều kiện lưu/cấp dùng, thiếu hai cuốn chưa giải quyết với nguồn hàng.
- `VD-81`: A/B giao thành công với POD; nhận tại kho trước đó chỉ là một mốc hành trình.
- `VD-82`: C giao thành công, D nhận hoàn; không ghi toàn vận đơn “đã giao” theo C.
- COD: 900.000 kế hoạch, 600.000 thực thu, 590.000 thực nộp, 10.000 chênh nộp; khoản tiền chuyển chủ hàng chưa có bằng chứng nên chưa được kết luận.

Bốn quyết định thiết kế quan trọng trong ví dụ là: tách mục đích nhận để không tạo tồn bán giả; tách nhận giữ khỏi quyền cấp dùng/xuất để bảo lưu có tác dụng thật; dùng phạm vi kiện/dòng và mốc bổ sung để không che phần thiếu; giữ tiền theo giao dịch thực thu để bản quét kho hoặc kết quả giao một phần không sinh COD giả.

## 8. Quy tắc xử lý ngoại lệ và tiêu chí nghiệm thu

Một bộ yêu cầu vận hành có thể dùng các tiêu chí sau. Tên trạng thái cụ thể do doanh nghiệp quyết định, nhưng kết quả phải kiểm chứng được.

1. **Phân loại trước khi áp kết quả:** mỗi đối tượng nhận có mục đích và căn cứ; trường hợp chưa rõ không tự chọn theo khu để hàng.
2. **Nhận theo phần thực tế:** cho phép kết quả từng dòng/kiện; phần không nhận giữ người xử lý riêng, không đóng cả hồ sơ theo một phần đạt.
3. **Không nhân tồn theo bao gói:** có thể truy từ thùng đến sản phẩm nhưng một lượng không được cộng ở cả hai cấp.
4. **Giữ đơn vị tính:** số thùng, số kiện, số món, kg và m³ có nhãn rõ; phép đối chiếu chỉ dùng cùng cơ sở.
5. **Không cấp dùng sớm:** lượng chờ kiểm hoặc kiện bị chặn không đi vào công việc mà điều kiện chưa cho phép.
6. **Không bỏ nhận giữ:** hàng đã được chấp nhận giữ có vị trí hoặc hồ sơ tìm/đối chiếu; nhãn chờ không xóa trách nhiệm thực tế.
7. **Kiện ngoài phạm vi có kết quả riêng:** không tự cộng để bù cho kiện thiếu; không nhận theo một vận đơn khác chỉ vì số lượng tổng bằng nhau.
8. **Gửi lại không tăng lượng:** cùng sự kiện/kết quả chỉ áp hiệu lực một lần; sự kiện mới có danh tính riêng và được kiểm phạm vi trước khi áp.
9. **Đến muộn không thắng tự động:** lưu thời điểm xảy ra và tiếp nhận; chỉ thay kết luận khi có bằng chứng cùng quy tắc hợp lệ.
10. **Sửa sai giữ lịch sử:** biết kết quả cũ, căn cứ bị rút/sửa, người có quyền và ảnh hưởng đến tồn, tuyến hoặc báo cáo; không xóa biên bản cũ.
11. **Bàn giao tiếp có xác nhận nhận:** lập danh sách xuất không đồng nghĩa chặng sau đã nhận; phần chưa được chấp nhận còn chủ việc.
12. **Hàng và tiền được đối chiếu riêng:** nhận vào cửa, cấp dùng hoặc giao chặng không tự ghi COD; khi có POD và thực thu thì đối chiếu theo đúng giao dịch, không theo số bản tin.

Nếu một giao dịch sai đã làm phát sinh công việc sau, không chỉ đảo trạng thái đầu vào. Cần xác định hàng đang ở đâu và ai đang giữ, ngăn tác vụ trùng còn chưa làm, rồi xử lý các kết quả đã phát sinh theo thẩm quyền. Ví dụ đã xuất một phần sản phẩm dựa trên lượng nhận sai thì phải theo dõi tác động đó, không ghi giảm tồn để màn hình cân mà bỏ mất hàng đã đi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Xe tới cửa thì đánh dấu cả bảng kê đã nhận | Phần còn trên xe hoặc chưa kiểm biến thành trách nhiệm kho không có căn cứ | Tách mốc tới cửa, xuất trình và chấp nhận theo từng phần; giữ bằng chứng bên nhận |
| Kho có chữ “lưu” thì mọi kiện tại đó là tồn bán | Kiện đang chuyển tiếp có thể bị cấp cho đơn không liên quan | Gắn mục đích và chủ thể có quyền ở cấp hồ sơ/phần hàng; tách lượng cấp dùng khỏi đối tượng đang giữ |
| Ba thùng khai 10 cuốn được ghi thành 30 cuốn đã kiểm | Không phát hiện thiếu nội dung và không biết mức kiểm | Lưu thùng đã nhận cùng kết quả kiểm theo dòng; chỉ xác nhận 30 khi có căn cứ đúng mức |
| Nhận vào kho đồng nghĩa đã đạt chất lượng | Hàng chờ kiểm được xuất trước quyết định | Theo dõi tình trạng và quyền cấp dùng/xuất riêng; có người giải phóng chặn |
| Quét lặp để đủ tổng hoặc lấy kiện thừa bù kiện thiếu | Danh tính hành trình sai, hai bên không truy được kiện mất | So tập mã dự kiến–chấp nhận–ngoài phạm vi; không cân tổng thay đối chiếu |
| Nhận bổ sung rồi sửa thời điểm nhận đầu thành đủ | Che nguyên nhân chậm và làm sai trách nhiệm ở khoảng giữa | Lập kết quả bổ sung nối hồ sơ gốc, giữ báo cáo theo từng mốc dữ liệu |
| Cross-docking được hiểu là không cần nhận giữ hay kiểm | Kiện lên tuyến mà không có căn cứ chặng trước và sau | Tối giản đưa vị trí nếu phù hợp, nhưng giữ cổng nhận và xác nhận bàn giao đúng phạm vi |
| Một POD của vận đơn được dùng đóng cả tiền và hàng | Kiện còn hoàn bị bỏ theo dõi, COD dự kiến thành thực thu hoặc thiếu giả | Nối POD với kiện/lần giao, tổng hợp hỗn hợp và đối chiếu giao dịch thu–nộp riêng |

## Bài thực hành

Các bài sau độc lập với ví dụ `NH-81/BG-81` và độc lập với nhau. Không cộng lượng hay tiền giữa các bài.

### Bài 1 — Cùng xe, cùng loại sản phẩm nhưng khác mục đích

Kho nhận hai hồ sơ:

- `NH-01`: hai thùng sách để lưu kho cho CH-A, mỗi thùng khai 12 cuốn. Kho được mở kiểm và thấy thùng S1 đủ 12, S2 có 11; CH-A cho nhận giữ cả 23 cuốn. Trong đó 11 cuốn S2 chờ kiểm điều kiện cấp dùng; 12 cuốn S1 đã được cho phép cấp dùng và có vị trí xác nhận.
- `BG-01`: ba kiện P1/P2/P3 thuộc một vận đơn chuyển tiếp cho CH-B. Nhân viên chỉ được kiểm ngoại quan. P1/P2 được hai bên xác nhận; P3 vẫn nằm trên xe vì nhãn không khớp danh sách, chưa có quyền nhận.

Lập hai bảng kết quả, chỉ rõ đại lượng, trạng thái và phần còn mở. Nêu ít nhất ba kết luận không được ghi và đầu mối công việc cần giữ cho mỗi phần chưa xong.

### Bài 2 — Nhận theo bao và dữ liệu tải muộn

Dịch vụ chấp thuận nhận bao B-01 niêm phong nguyên trạng. Danh sách kê khai bao chứa X1/X2/X3, nhưng tại 09:00 kho chỉ đối chiếu mã bao/niêm phong và nhận giữ bao; quy trình chưa xác nhận nhận từng kiện con. Lúc 09:20, mở bao theo quyền đã giao thấy X1/X2, thiếu X3. X1 được quét hai lần do mất phản hồi. Bản quét bao xảy ra 09:00 nhưng một bản gửi lại tới máy chủ lúc 09:30.

Cho biết kho được kết luận gì tại 09:05 và 09:25. Lập bảng phạm vi bằng chứng và kết quả cho B-01, X1/X2/X3; nêu cách xử lý gửi lại và việc cần điều tra. Không giả định bên nào đã làm mất X3 khi dữ kiện chưa đủ.

### Bài 3 — Giữ kiện qua đêm, giao một phần và tiền thiếu nộp

Vận đơn VD-03 gồm A/B, được phép giao tách. COD A 180.000 đồng, B 320.000 đồng. Kho nhận giữ đủ hai kiện tối D0 nhưng lỡ chuyến, phải giữ đến sáng D1. Không có quyết định mở kiện hoặc chuyển sang tồn sản phẩm.

Ngày D1 A được giao thành công với POD; B bị từ chối và được người có quyền cho hoàn, đến D3 mới có xác nhận nhận hoàn. Bảng kê thô có hai dòng cùng giao dịch thu A 180.000 đồng vì gửi lại. Quỹ xác nhận nộp 175.000 đồng.

Lập kết quả ở ba phạm vi: tồn kiện tại điểm, giao/hoàn vận đơn và tiền. Giải thích vì sao “hai kiện tồn kho” không phải hai sản phẩm cấp dùng, “lệnh hoàn” không phải “đã nhận hoàn”, và tính số tiền còn phải tra soát.

### Bài 4 — Chuyển một kiện sang lưu kho nhưng vẫn giữ lịch sử chuyển tiếp

Hai kiện A4/B4 đã được kho xác nhận nhận giữ nguyên kiện để chuyển tiếp lúc 08:00 theo BG-04. A4 được kê khai chứa tám cuốn sổ SO-B; chưa mở kiểm, nên chưa có lượng sản phẩm được chấp nhận vào tồn cấp dùng. B4 không có yêu cầu đổi mục đích.

- 08:30: đúng chủ hàng phê duyệt chuyển A4 sang lưu kho; quy trình yêu cầu dừng nhiệm vụ xuất A4 và xác nhận mở kiểm trước khi tạo lượng nhập sản phẩm.
- 08:40: tuyến ký nhận B4; danh sách có chữ ký chỉ gồm B4. A4 vẫn do kho giữ tại khu chờ, nhiệm vụ xuất A4 chưa có xác nhận dừng.
- 08:50: điều phối và bộ phận xuất xác nhận đã dừng nhiệm vụ xuất A4, không có bàn giao A4 cho tuyến; người được giao chấp thuận mở kiểm A4 theo hồ sơ CM-04.
- 09:00: mở kiểm thấy bảy cuốn; kho chấp nhận nhận đủ bảy cuốn thực có theo hồ sơ NH-04, sáu đạt điều kiện cấp dùng và có vị trí, một ở khu chờ kiểm. Một cuốn thiếu so với kê khai được giao chủ hồ sơ tra soát. A4 không còn là kiện nguyên trạng chờ xuất; liên kết bao gói gốc vẫn được lưu.
- 09:20: thiết bị gửi lại chính kết quả nhận bảy cuốn của NH-04 với cùng mã sự kiện, nội dung không đổi.
- 09:25: bản quét A4 “nhận để chuyển tiếp” xảy ra 08:05 mới tải lên; không có chứng cứ mới về bàn giao hay thay đổi thẩm quyền.

Lập bảng kết quả tại 08:45 và 09:30 cho A4, B4 và lượng SO-B. Nêu điều kiện cho phép chuyển mục đích, phương trình đối chiếu lượng, phần còn mở/chủ việc và ba tiêu chí nghiệm thu chống tạo tồn trùng. Không tạo POD, COD hay lượng bán được từ một bản quét nhận kho.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Hai mục đích, hai bảng kết quả:**

   | Phạm vi lưu kho NH-01 | Kết quả | Phần còn mở và đầu mối |
   | --- | --- | --- |
   | Nhu cầu dự kiến | 24 cuốn | Giữ yêu cầu gốc; không giảm xuống 23 để che thiếu |
   | Thực nhận được chấp nhận | 23 cuốn = S1 12 + S2 11 | Hai thùng là cấp chứa, không cộng thành 25 cuốn |
   | Cấp dùng đã được xác nhận | 12 cuốn S1 | Có quyền và vị trí theo dữ kiện |
   | Chờ kiểm | 11 cuốn S2 | Người phụ trách kiểm/duyệt xử lý trước khi cấp dùng |
   | Thiếu | Một cuốn | Chủ hồ sơ nhập đối chiếu nguồn hàng và chứng từ |

   | Phạm vi chuyển tiếp BG-01 | Kết quả | Phần còn mở và đầu mối |
   | --- | --- | --- |
   | P1/P2 | Hai kiện được kho chấp nhận nhận giữ | Theo dõi phân hướng/chặng sau; không kết luận nội dung đã kiểm |
   | P3 | Chưa được kho chấp nhận; vẫn trên xe theo dữ kiện | Bên đang giữ bảo quản; người đối chiếu nhãn và người có quyền quyết định nhận xử lý |
   | Toàn vận đơn | Nhận hai trong ba kiện dự kiến | Giữ hồ sơ P3 riêng; không đóng nhận đủ |

   Không được ghi “NH-01 nhận đủ 24”, cấp 11 cuốn S2 đang chờ, hay ghi ba kiện BG-01 đều đã kiểm nội dung. Cũng không nhận P3 chỉ để số tổng khớp. Các kết luận bị chặn vì phạm vi bằng chứng, quyền cấp dùng và vật thể thực nhận khác nhau.

2. **Bài 2 — Nhận bao khác kiểm nhận kiện con:**

   | Đối tượng | Tại 09:05 | Tại 09:25 | Giới hạn kết luận |
   | --- | --- | --- | --- |
   | B-01 | Một bao niêm phong đã được nhận giữ | Có thêm lịch sử mở bao theo thẩm quyền lúc 09:20 | Mốc nhận bao không tự chứng minh đã kiểm mọi kiện con |
   | X1 | Chỉ có trong danh sách kê khai | Đã tìm thấy một kiện, dù có hai lượt quét | Chỉ xác nhận nhận giữ riêng khi có căn cứ chấp nhận theo quy trình |
   | X2 | Chỉ có trong danh sách kê khai | Đã tìm thấy một kiện khi mở bao | Kết quả kiểm và kết quả nhận giữ vẫn phải đúng mức bằng chứng |
   | X3 | Chưa có bằng chứng kiểm riêng | Thiếu so với danh sách mở bao, hồ sơ xác minh còn mở | Chưa đủ căn cứ gán bên làm mất |

   Bản gửi lại bao đến 09:30 không tạo bao thứ hai hoặc đảo ngược kết quả mở kiểm. Giữ thời điểm sự việc 09:00 cùng thời điểm tiếp nhận và quan hệ gửi lại; không coi thứ tự tới máy chủ là thứ tự hàng di chuyển. Người xử lý phải đối chiếu phiên bản đóng bao, niêm phong, bàn giao và mở bao để xác định X3 có nằm trong phạm vi đã chuyển hay không. Khi chưa có xác nhận nhận từng kiện, báo cáo ghi đúng “đã kiểm thấy” thay vì tự nâng thành “đã nhận đủ”.

3. **Bài 3 — Chờ chuyến, kết quả giao và tiền được đối chiếu riêng:**

   | Phạm vi | Kết quả đúng | Điều chưa được phép suy ra |
   | --- | --- | --- |
   | Tồn kiện tại điểm tối D0 | A/B đang do kho giữ chờ chuyến | Không có quyết định tạo tồn sản phẩm cấp cho đơn khác |
   | VD-03 sau giao D1 | A giao có POD; B đi theo quyết định hoàn | Lệnh hoàn chưa chứng minh người gửi đã nhận B; nơi đang giữ B theo chứng từ chặng thực tế |
   | VD-03 sau xác nhận D3 | A giao, B đã nhận hoàn; kết quả hỗn hợp | Không ghi giao đủ vận đơn theo POD của A |
   | Tiền | Dòng thô 360.000; thực thu duy nhất 180.000; quỹ nhận 175.000 | Không thu hai lần vì gửi lại cùng giao dịch |

   Chênh nộp cần tra soát là 180.000 − 175.000 = **5.000 đồng**, có người chịu trách nhiệm xử lý theo hồ sơ thu/nộp. Khoản 320.000 của B chưa thu không phải tiền đã thu bị thiếu. Tổng COD kế hoạch 500.000 còn được giữ để giải thích phạm vi, không dùng thay cho thực thu. Không có bằng chứng chuyển trả chủ hàng nên chưa chốt công việc tài chính xong.

4. **Bài 4 — Thay mục đích không tạo thêm hàng:**

   | Phạm vi | Tại 08:45 | Tại 09:30 |
   | --- | --- | --- |
   | A4 và công việc xuất | Kho đang giữ; chỉ dẫn đổi mục đích đã duyệt nhưng cổng dừng xuất chưa đủ | Nhiệm vụ xuất đã dừng có xác nhận 08:50; A4 được mở theo CM-04, nối đến NH-04, không còn là kiện nguyên trạng chờ chuyển tiếp |
   | B4 | Tuyến đã nhận lúc 08:40 theo đúng danh sách | Tiếp tục theo dõi chặng và trách nhiệm của tuyến, không kéo vào NH-04 |
   | SO-B | Tám cuốn chỉ là kê khai trong A4, chưa phải lượng nhập được chấp nhận | Bảy cuốn thực nhận = sáu cấp dùng + một chờ; một thiếu so với kê khai |

   Điều kiện chuyển mục đích gồm đúng người có quyền, đúng A4, xác nhận ngừng công việc cũ, quyền mở kiểm và hồ sơ lượng mới có liên kết. Trước 08:50 không tự tạo tồn cấp dùng chỉ từ phê duyệt 08:30. Tại 09:30 giữ cả 8 = 7 + 1 thiếu và 7 = 6 + 1 chờ; không cộng “một A4” vào bảy cuốn, không cộng bản gửi lại để thành 14. Một chờ kiểm thuộc người kiểm/duyệt; một thiếu thuộc chủ hồ sơ nhập đối chiếu nguồn. Công việc theo dõi B4 thuộc điều phối chặng và bên nhận tuyến, không tự đóng khi A4 chuyển mục đích.

   Ba tiêu chí nghiệm thu: (a) thiếu xác nhận dừng xuất thì A4 chưa được giải phóng vào nhánh mới; (b) gửi lại cùng kết quả NH-04 không tăng lượng hoặc tạo phiếu nhập thứ hai; (c) quét nhận chuyển tiếp cũ tải muộn giữ lịch sử nhưng không đảo quyết định CM-04 hay tái tạo nhiệm vụ xuất. Không có sự kiện giao người nhận hoặc tiền thực thu trong dữ liệu nên không tạo POD/COD.

</details>

## 9. Câu hỏi cần chốt với bộ phận vận hành

Trước khi thống nhất nhãn “nhập kho”, hãy chốt các câu hỏi có thể làm thay đổi thiết kế:

- Cơ sở đang nhận sản phẩm để cấp theo đơn hay nhận kiện nguyên trạng theo chặng? Có hồ sơ hỗn hợp không?
- Ai được mở kiểm, ai chấp nhận lượng, ai nhận giữ và ai giải phóng điều kiện cho xuất?
- “Nhận đủ” ở cấp bao, kiện hay dòng hàng; chứng từ hai bên đang nói cùng cấp chưa?
- Hàng ở vị trí nào sau nhận, ai xác nhận di chuyển và phần chưa có vị trí được xử lý ra sao?
- Khi nhận một phần, khách có cho phần đạt đi trước không; COD và nhiệm vụ tiếp theo chia theo căn cứ nào?
- Khi bản quét muộn mâu thuẫn với kết quả đã chấp nhận, ai có quyền quyết định và báo cáo nào bị ảnh hưởng?
- Hồ sơ thiếu được đóng khi tìm ra hàng, khi nhận bổ sung hay khi có quyết định giải quyết khác? Các điều kiện đó có bị gộp không?
- Chuyển từ kiện hoàn/chuyển tiếp sang hàng lưu cần những căn cứ nào để không tạo tồn trùng?

## Câu hỏi tự kiểm tra

1. Vì sao một kiện chuyển tiếp nằm ở kho hai ngày vẫn chưa phải sản phẩm được phép cấp cho đơn bán?
2. Tại sao xác nhận “nhận ba thùng” không đủ để kết luận “đã kiểm đủ 30 cuốn”?
3. Một phần hàng cross-docking đi thẳng ra khu xuất có cần căn cứ nhận và bàn giao chặng sau không? Vì sao?
4. Nhận giữ có bảo lưu và cho phép cấp dùng/xuất khác nhau ở điều kiện nào?
5. Bản quét nhận cũ đến sau hồ sơ nhận bổ sung được xử lý ra sao để không làm sai số lượng và lịch sử?
6. Khi một kiện đã có POD nhưng kiện còn lại đang hoàn, kết quả kho và số COD phải được tổng hợp theo phạm vi nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Mục đích và quyền sử dụng chưa đổi; kho chỉ được giữ kiện để hoàn tất dịch vụ đã chấp thuận. Thời gian lưu không tạo quyền mở, bán hoặc phân bổ nội dung cho nhu cầu khác.
2. Thùng và cuốn là hai cấp đếm, còn khai báo và thực kiểm là hai mức bằng chứng. Chỉ căn cứ kiểm nội dung đúng phạm vi mới cho phép kết luận lượng cuốn, kể cả khi số thùng khớp hoàn toàn.
3. Có. Giảm công việc đưa vào vị trí lưu không xóa ranh giới ai chấp nhận phần hàng, điều kiện đi tiếp và ai nhận ở khu xuất/chặng sau; nếu thiếu một bên chấp nhận thì trách nhiệm còn mở.
4. Nhận giữ xác nhận bên đang giữ đúng phạm vi; bảo lưu ghi điều chưa đạt hoặc chưa chắc. Cấp dùng/xuất cần thêm kết quả kiểm, quyết định giải phóng và các điều kiện đã chốt, nên chữ ký nhận giữ không tự giải phóng chặn.
5. Lưu thời điểm phát sinh, tiếp nhận và quan hệ với kết quả cũ; cùng sự kiện không tăng lượng. Hồ sơ bổ sung giữ thời điểm thật của phần mới nhận; một xung đột có nội dung khác cần xác minh, không tự cho bản đến sau thắng.
6. Kho chỉ tổng hợp phần từng chặng đã nhận/bàn giao bằng chứng; vận đơn giữ kết quả hỗn hợp của từng kiện/lần giao. COD dùng giao dịch thực thu duy nhất của phần đã giao và bảng kê thực nộp, tách khoản chưa từng thu khỏi khoản thu rồi còn thiếu nộp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ nhận nêu mục đích lưu sản phẩm hoặc chuyển tiếp và đúng chủ hàng/phạm vi được chấp thuận.
- [ ] Mọi đại lượng gắn mã đối tượng và đơn vị; không cộng thùng, cuốn và kiện vào cùng tổng số lượng.
- [ ] Kết quả phân biệt dự kiến, quan sát, chấp nhận nhận giữ và quyền cấp dùng/xuất theo căn cứ thực tế.
- [ ] Phần chờ kiểm, thiếu, ngoài danh sách hoặc có bảo lưu có người xử lý và điều kiện đóng rõ ràng.
- [ ] Nhận bao nguyên trạng không tự trở thành kết quả kiểm/chấp nhận mọi kiện con.
- [ ] Nhận từng phần và bổ sung giữ danh sách, mốc sự việc và xác nhận hai bên; không sửa lịch sử thành nhận đủ từ đầu.
- [ ] Bản tin gửi lại không tăng tồn; dữ liệu cũ đến muộn không tự lùi kết quả đã được chấp nhận.
- [ ] Bàn giao bước sau có xác nhận đúng tập hàng; phần chưa được nhận vẫn có chủ việc và nơi giữ hoặc hồ sơ tìm xác minh.
- [ ] Chuyển mục đích nối được công việc cũ đã dừng với quyền kiểm và lượng mới, không để đồng thời cấp dùng và xuất cùng phần hàng.
- [ ] POD/COD được đối chiếu riêng theo kiện, lần giao và giao dịch duy nhất; khoản chưa thu không bị tính thành thiếu nộp.

## 10. Ghi nhớ

Hãy đọc mỗi lần nhận theo bốn điểm: **mục đích, đối tượng, bằng chứng và phần việc tiếp theo**. Nhập hàng lưu kho thường cần kết luận về lượng theo dòng và quyền cấp dùng; nhận kiện chuyển tiếp cần bảo toàn danh tính, phạm vi nhận giữ và chuỗi bàn giao. Cả hai đều phải xử lý phần thiếu, điều kiện chờ và dữ liệu đến muộn mà không sửa lịch sử cho đẹp.

Một cơ sở có thể thực hiện hai luồng, và một lượng hàng có thể đổi mục đích theo quyết định hợp lệ. Điều không được đổi tùy tiện là sự thật đã được xác nhận: ai giữ phần nào, vào lúc nào, đã kiểm tới đâu và còn hàng hay tiền nào chưa được giải quyết.

## Tài liệu tham khảo

1. [GS1 — Core Business Vocabulary: Business Step](https://ref.gs1.org/cbv/BizStep): tra cứu phạm vi của arriving, accepting, receiving, stocking và các bước liên quan; không đồng nhất chúng chỉ vì cùng được dịch là nhập hoặc nhận.
2. [Microsoft Learn — Planned cross-docking](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/planned-cross-docking): đối chiếu luồng hàng từ nguồn nhận đến khu xuất/khu chờ xuất và phần đi vào vị trí lưu thông thường; không phải mô hình thay thế mọi trung tâm nhận kiện.
3. [SAP Help — Planning Goods Receipts Using Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/9a63bd534f22b44ce10000000a174cb4.html?locale=en-US): tham khảo cách kết quả nhận có thể được đưa vào phần chờ kiểm chất lượng trong một giải pháp cụ thể; không dùng để suy bút toán hoặc nghĩa vụ pháp lý của tình huống giả định.
