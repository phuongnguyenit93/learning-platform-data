# Lập bảng kê xuất và liên kết từng kiện với chuyến nhận

> Trọng tâm bài học là lập bảng kê có phiên bản và liên kết từng mã kiện với đúng chuyến nhận, để đối chiếu được cả phần nhận lẫn phần còn tại kho. Nguyên tắc cốt lõi là tách kế hoạch, quan sát quét mã và xác nhận chuyển trách nhiệm: chỉ kết quả nhận có bằng chứng hợp lệ mới được tính vào tập đã bàn giao, không phải số lần quét hay số dòng trên bản in.

## Mục tiêu học tập

- Phân biệt bảng kê dự kiến, sự kiện xuất trình và kết quả bên vận chuyển chấp nhận từng kiện.
- Thiết kế phần đầu, dòng kiện và liên kết phiên bản để truy được chuyến dự kiến, chuyến thực nhận và bên đang giữ kiện.
- Tính số kiện duy nhất, số vận đơn và COD dự kiến theo đúng tập kết quả nhận, kể cả khi nhận một phần hoặc quét trùng.
- Xử lý đổi chuyến, kiện ngoài bảng kê và quan sát ngoại tuyến đến muộn mà không ghi đè lịch sử bàn giao.
- Viết quy tắc và tiêu chí nghiệm thu kiểm chứng được bằng mã kiện, nhật ký quét và bằng chứng xác nhận của các bên.

## 1. Bảng kê xuất phải trả lời được điều gì?

Trong xuất kho logistics, bảng kê xuất không chỉ là danh sách mã vận đơn để in cho tài xế. Nó xác định **những kiện nào dự kiến bàn giao, cho chuyến nhận nào, theo phiên bản nào**, rồi cung cấp cơ sở đối chiếu với những kiện bên nhận thực sự chấp nhận.

Nếu chỉ lưu “vận đơn đã xuất”, người vận hành khó trả lời các câu hỏi quan trọng:

- Một vận đơn gồm ba kiện nhưng chuyến này chỉ nhận hai kiện thì kiện còn lại đang ở đâu?
- Kiện đã được xếp vào bảng kê nhưng chưa qua cửa xuất có được coi là bên vận chuyển đang giữ không?
- Tài xế đổi xe hoặc kiện được chuyển sang chuyến khác thì lịch sử cũ có còn đối chiếu được không?
- Máy quét gửi lại dữ liệu khi có mạng thì có làm tăng số kiện xuất hoặc chuyển kiện về chuyến cũ không?
- Tổng COD trên bảng kê là khoản dự kiến cần thu khi giao hay tiền kho đã bàn giao?

Mục tiêu bài học là xây dựng được cấu trúc bảng kê, quy tắc liên kết kiện với chuyến nhận và tiêu chí nghiệm thu có thể kiểm chứng bằng chứng từ, nhật ký quét và xác nhận bàn giao. Phạm vi kết thúc ở việc xác định tập kiện được nhận hoặc chưa được nhận tại cửa xuất; các sự kiện giao hàng và đối soát tiền về sau chỉ được sử dụng để chỉ rõ ranh giới, không thay thế quy trình giao nhận hay tài chính.

> Các mã, số lượng, số tiền, thời điểm và quy tắc phê duyệt trong bài là dữ liệu và chính sách giả định để học phân tích nghiệp vụ. Khi áp dụng, phải xác nhận lại với đơn vị kho và đơn vị vận chuyển; không coi đây là quy định chung của ngành hoặc quy định pháp luật.

## 2. Phân biệt đối tượng trước khi thiết kế bảng kê

| Đối tượng | Ý nghĩa trong bài | Không được đánh đồng với |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách; có thể được chia để thực hiện nhiều đợt | Một kiện vật lý hoặc một lần xuất kho |
| Kiện hàng | Đơn vị vật lý có mã nhận diện riêng, được kiểm đếm và bàn giao | Một dòng hàng hóa hoặc toàn bộ vận đơn |
| Vận đơn | Hồ sơ vận chuyển; trong tình huống này có thể liên kết nhiều kiện | Mã chuyến nhận hoặc bằng chứng mọi kiện đã được giao |
| Chuyến nhận | Một lần bên vận chuyển đến nhận hàng tại kho, có mã riêng và phạm vi nhận cụ thể | Tuyến đường chung, lịch xe lặp lại hoặc một tài xế |
| Bảng kê xuất | Tập dự kiến xuất có định danh, phiên bản, các dòng kiện và thông tin chuyến | Biên bản xác nhận bên nhận đã giữ đủ hàng |
| Kết quả bàn giao | Tập kiện thực nhận, từ chối hoặc chưa xuất trình, gắn bằng chứng và người xác nhận | Danh sách dự kiến trước bàn giao |
| Lần giao | Một lần tổ chức giao tới người nhận cuối; có thể thành công, một phần hoặc thất bại | Chuyến đến kho lấy hàng |
| Bằng chứng giao hàng | Bằng chứng của kết quả giao tới người nhận, theo chính sách chấp nhận của doanh nghiệp | Chữ ký tài xế nhận hàng tại kho |

Ví dụ: đơn `DH-31` được đóng thành `K-31A`, `K-31B`, cùng vận đơn `VD-31`. Bảng kê `BK-01` dự kiến xuất cả hai cho chuyến `CN-01`. Nếu bên vận chuyển chỉ nhận `K-31A`, không được chuyển `K-31B` sang trạng thái đã bàn giao chỉ vì hai kiện có chung vận đơn.

Một chuyến nhận nên có mã nghiệp vụ ổn định. Biển số xe, tài xế, khung giờ dự kiến, cửa kho và tuyến là thuộc tính hỗ trợ nhận diện, không nên là khóa duy nhất. Cùng một xe có thể quay lại hai lần; một chuyến cũng có thể đổi xe trước khi nhận hàng. Doanh nghiệp cần quyết định thay đổi nào chỉ là cập nhật thuộc tính, thay đổi nào tạo chuyến mới, và ai được xác nhận quyết định đó.

## 3. Ba lớp thông tin cần tách riêng

### 3.1. Kế hoạch xuất

Kế hoạch trả lời: kho **định** xuất những kiện nào, tới đâu, cho chuyến nào. Đưa kiện vào bản nháp chỉ tạo ý định; khóa bảng kê chỉ cố định phạm vi để các bên đối chiếu.

### 3.2. Quan sát tại cửa xuất

Quan sát trả lời: nhân viên hoặc thiết bị đã thấy mã nào tại vị trí nào. Một lần quét có thể là kiểm tra trước xuất, đưa lên xe, đưa xuống xe, nhận dạng lại hoặc quét nhầm. Ý nghĩa nghiệp vụ phụ thuộc thao tác được chọn và bối cảnh thực hiện, không chỉ phụ thuộc chuỗi mã.

### 3.3. Xác nhận chuyển trách nhiệm giữ hàng

Xác nhận trả lời: bên nào nhận trách nhiệm giữ những kiện nào, tại điểm bàn giao nào, có chấp nhận ngoại lệ hay không. Trong mô hình giả định của bài, quyền xác nhận chuyển giữ hàng cần đủ xác nhận của kho và người đại diện nhận hàng đã được ủy quyền. Nếu doanh nghiệp có cơ chế khác, phải mô tả rõ bằng chứng được chấp nhận và cách giải quyết khi một bên không đồng ý.

**Hệ quả:** bảng kê đã khóa, quét tại cửa và bên nhận chấp nhận là ba sự kiện khác nhau. Không được lấy một lớp thay thế hai lớp còn lại.

| Dữ kiện đã có | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Kiện nằm trong bản nháp | Có ý định xếp vào chuyến | Kiện đang ở cửa xuất |
| Kiện nằm trong bảng kê đã khóa | Thuộc phạm vi dự kiến đã chốt | Bên nhận đã nhận kiện |
| Có quét “xuất trình tại cửa” hợp lệ | Kiện đã được ghi nhận trong thao tác xuất trình | Hai bên đồng ý chất lượng, số lượng và trách nhiệm |
| Có xác nhận nhận kiện hợp lệ | Bên nhận chấp nhận kiện theo phạm vi bằng chứng | Xe đã rời kho hoặc khách đã nhận hàng |
| Xe đã rời kho | Chuyến có sự kiện rời điểm nhận | Mọi dòng kế hoạch đều có trên xe |

## 4. Cấu trúc thông tin của bảng kê

### 4.1. Phần đầu bảng kê

| Nhóm thông tin | Nội dung cần làm rõ |
|---|---|
| Định danh | Mã bảng kê, phiên bản, trạng thái, mã bảng kê được thay thế nếu có |
| Điểm xuất | Kho, cửa hoặc khu vực bàn giao, đơn vị vận hành kho |
| Chuyến nhận | Mã chuyến, đơn vị nhận, điểm đến tiếp theo, tuyến nếu có |
| Đại diện | Người lập, người duyệt, người xuất, người đại diện nhận và phạm vi ủy quyền |
| Phương tiện | Thông tin xe thực tế và lịch sử thay đổi cần lưu |
| Thời gian | Dự kiến nhận, khóa bảng kê, bắt đầu đối chiếu, xác nhận bàn giao |
| Phạm vi | Điều kiện chọn kiện, phiên bản dữ liệu đóng gói, trường hợp bị loại |
| Tổng hợp | Số kiện dự kiến; số vận đơn khác nhau; khối lượng theo đơn vị xác định; COD dự kiến nếu có |
| Dấu vết | Lý do sửa, người sửa, phiên bản trước, bằng chứng và xác nhận liên quan |

Không cộng số vận đơn theo số dòng. Một vận đơn có hai kiện tạo hai dòng kiện nhưng chỉ là một vận đơn khi tính tổng số vận đơn khác nhau. Tương tự, cần công bố tổng số đơn hàng được đếm theo mã đơn riêng biệt, không suy ra bằng số vận đơn.

### 4.2. Mỗi dòng là một kiện có định danh

| Trường trên dòng | Mục đích và lưu ý nghiệp vụ |
|---|---|
| Mã dòng ổn định | Đối chiếu cùng dòng qua các phiên bản; không dùng số thứ tự in làm căn cứ duy nhất |
| Mã kiện | Xác định đúng đơn vị vật lý, kiểm tra phạm vi mã duy nhất |
| Mã vận đơn, mã đơn tham chiếu | Truy ngược hồ sơ; không dùng để thay cho mã kiện khi bàn giao từng kiện |
| Phiên bản đóng gói | Xác định kiện hiện hành nếu đã tách, gộp hoặc đóng lại |
| Chuyến dự kiến | Chuyến kiện đang được đặt chỗ để xuất trong phạm vi thao tác |
| Chuyến thực nhận | Chỉ có khi có kết quả nhận hợp lệ; khác với chuyến dự kiến |
| Kết quả đối chiếu | Được nhận, từ chối, chưa xuất trình, chờ xử lý hoặc hủy trước bàn giao |
| Số đo | Khối lượng, kích thước nếu cần; có đơn vị, nguồn đo và thời điểm đo |
| Điều kiện nhận | Tình trạng bao bì, niêm phong, hàng cần xử lý riêng, giới hạn nhận của chuyến |
| Tham chiếu COD | Khoản dự kiến cần thu và cơ sở phân bổ; có thể ở mức vận đơn nếu chưa được phép phân bổ |
| Bằng chứng | Nhật ký quét, phiếu ngoại lệ, chữ ký hoặc xác nhận điện tử theo chính sách |

Nếu một kiện chứa hàng từ nhiều đơn, hoặc một vận đơn bao nhiều kiện, cần mô hình liên kết tương ứng. Không nhân đôi dòng kiện chỉ để thể hiện nhiều mã đơn vì sẽ làm sai số kiểm đếm. Có thể hiển thị các tham chiếu chi tiết ở phần đính kèm, trong khi danh sách bàn giao vẫn có đúng một dòng cho mỗi kiện thuộc tập xuất.

### 4.3. Dữ liệu sự kiện phục vụ đối chiếu

Một sự kiện quét hoặc xác nhận nên có tối thiểu: định danh sự kiện, mã kiện, loại thao tác, điểm thực hiện, người hoặc thiết bị thực hiện, mã chuyến, mã bảng kê và phiên bản được dùng, thời điểm phát sinh, thời điểm tiếp nhận, tham chiếu bằng chứng, kết quả kiểm tra và liên kết tới sự kiện điều chỉnh nếu có.

Đây là nhu cầu dữ liệu phục vụ vận hành và kiểm toán, không phải yêu cầu về một kiến trúc công nghệ cụ thể. BA phải làm rõ trường nào bắt buộc cho thao tác nào, ai chịu trách nhiệm cung cấp, và thiếu trường thì chặn hay đưa vào hàng đợi xác minh.

## 5. Những bất biến phải bảo vệ

1. **Không có hai liên kết dự kiến đang có hiệu lực cho cùng một kiện trong cùng phạm vi xuất.** Một kiện được giữ chỗ cho một chuyến nhận; muốn đổi chuyến phải giải phóng liên kết cũ bằng thao tác hợp lệ. Lịch sử liên kết cũ vẫn tồn tại.
2. **Không ghi nhận hai lần chuyển giữ hàng cho cùng một lần bàn giao vật lý.** Quét lại, gửi lại hoặc xác nhận lại không tạo thêm một kiện đã xuất.
3. **Mỗi kết quả nhận phải truy về được đúng kiện, chuyến, bảng kê hoặc chứng từ bổ sung và người có thẩm quyền.** Không chỉ lưu tổng “nhận 30 kiện” nếu yêu cầu quản lý tới từng kiện.
4. **Tổng hợp phải được tính từ tập mã kiện và kết quả có hiệu lực.** Không cộng thẳng số bản ghi quét hoặc số lần in bảng kê.
5. **Kiện chưa được nhận vẫn có người giữ và nơi xử lý tiếp theo.** “Không đi chuyến này” không đồng nghĩa “không rõ đang ở đâu”.
6. **Thay đổi kế hoạch không được sửa lùi sự thật bàn giao.** Nếu kiện đã được nhận, muốn chuyển sang bên khác cần nghiệp vụ bàn giao tiếp hoặc nhận lại thực tế có bằng chứng.
7. **Chứng từ dự kiến không tạo kết quả giao cuối hay kết quả tiền.** Xuất kho không tự tạo POD, tiền đã thu hoặc tiền đã nộp.
8. **Kiện đã bị thay thế sau đóng lại không được xuất bằng mã cũ.** Cần truy được quan hệ kiện cũ, kiện mới và trạng thái vô hiệu của liên kết cũ.

“Cùng phạm vi xuất” cần được định nghĩa. Một kiện đã được nhận tại kho A rồi xuất tiếp ở trung tâm B có thể có nhiều chặng hợp lệ trong lịch sử. Quy tắc duy nhất không được chặn lịch sử đa chặng; nó ngăn các liên kết mâu thuẫn cho cùng bước bàn giao đang xử lý.

## 6. Luồng lập và đối chiếu bảng kê

```mermaid
flowchart TD
    A["Chọn chuyến nhận và điểm bàn giao"] --> B["Lấy tập kiện đủ điều kiện"]
    B --> C["Kiểm tra trùng liên kết, đóng gói và điều kiện nhận"]
    C --> D["Lập bảng kê nháp"]
    D --> E["Duyệt và khóa phiên bản"]
    E --> F["Xuất trình kiện tại cửa và đối chiếu"]
    F --> G{"Kết quả từng kiện"}
    G --> H["Bên nhận chấp nhận"]
    G --> I["Từ chối hoặc chưa xuất trình"]
    G --> J["Kiện ngoài bảng kê"]
    H --> K["Ghi nhận chuyển giữ hàng có bằng chứng"]
    I --> L["Giữ trách nhiệm tại kho và xử lý ngoại lệ"]
    J --> M["Xác minh và lập chứng từ bổ sung nếu được duyệt"]
    K --> N["Chốt kết quả nhận và phần còn lại"]
    L --> N
    M --> F
```

### 6.1. Chọn chuyến và lấy tập kiện đủ điều kiện

Điều kiện cần xác nhận với vận hành gồm: kiện đã đóng gói xong, không bị giữ xử lý, có mã hợp lệ, phù hợp đơn vị nhận và điểm đến tiếp theo, chưa có liên kết xuất đang hiệu lực, còn trong giới hạn nhận của chuyến.

Không nên mặc định mọi kiện trong một vùng chờ đều được phép xuất. Vùng chờ có thể chứa hàng đang kiểm tra, hàng bị đưa nhầm hoặc hàng của chuyến trước chưa xử lý xong.

### 6.2. Giữ chỗ và kiểm tra đồng thời

Khi hai điều phối viên cùng chọn một kiện cho hai chuyến, kết quả phải có một liên kết hợp lệ duy nhất. Người còn lại nhận thông báo về chuyến đang giữ kiện và cách yêu cầu giải phóng, không âm thầm ghi đè.

Giữ chỗ quá lâu cũng gây tắc kho. Doanh nghiệp cần quy định khi nào được hết hạn hoặc hủy giữ chỗ, ai phê duyệt, có phải kiểm tra vị trí kiện trước không. Hết hạn giữ chỗ không có quyền xóa một xác nhận bàn giao đã phát sinh.

### 6.3. Khóa phiên bản và chuyển thông tin cho bên nhận

Bản nháp có thể điều chỉnh theo quyền. Khi khóa, tập kiện và thông tin cần đối chiếu được cố định tại phiên bản đó. Bản in, màn hình kho và màn hình bên nhận phải nhận biết được mã phiên bản để không đối chiếu hai danh sách khác nhau mà tưởng là một.

Trong mô hình này, sửa tập kiện sau khóa tạo phiên bản mới hoặc bảng kê bổ sung theo chính sách; không thay đổi âm thầm bản đã gửi. Nếu đã có xác nhận bàn giao, giữ nguyên chứng từ gốc, tạo kết quả ngoại lệ hoặc chứng từ điều chỉnh liên kết rõ ràng.

### 6.4. Đối chiếu và chốt theo từng kiện

Tại cửa xuất, đối chiếu ba tập:

- **P:** các kiện trong phạm vi kế hoạch đã khóa.
- **X:** các kiện đã xuất trình có quan sát hợp lệ.
- **A:** các kiện được bên nhận chấp nhận bằng xác nhận hợp lệ.

Với bảng kê gốc không nhận hàng ngoài danh sách, `A` phải nằm trong `P`. Kiện ngoài `P` không được lén thêm vào tổng nhận; cần được xác minh rồi đưa vào chứng từ bổ sung được duyệt trước khi có thể nhận hợp lệ.

Trong tập `P`, cần tách các kết quả không chồng lấn khi chốt:

`Số kiện kế hoạch = số kiện được nhận + số kiện bị từ chối + số kiện chưa xuất trình + số kiện còn chờ xử lý`.

Chỉ gọi đối chiếu đã hoàn tất khi không còn dòng chờ chưa được quyết định. Đối chiếu hoàn tất vẫn có thể có từ chối hoặc thiếu xuất trình; nó không có nghĩa đã nhận đủ kế hoạch.

Một sự kiện xuất trình có thể thiếu do thiết bị hỏng nhưng vẫn có xác nhận nhận hợp lệ theo quy trình dự phòng. Khi đó cần phân biệt “thiếu bản ghi quét” với “không có kiện”, dùng bằng chứng dự phòng được phê duyệt; không bịa nhật ký quét để làm đủ hồ sơ.

## 7. Vòng đời bảng kê và vòng đời liên kết không phải một

| Đối tượng | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Bảng kê | Nháp | Đang chọn tập kiện, chưa là phạm vi đối chiếu chính thức |
| Bảng kê | Đã khóa | Có phiên bản kế hoạch cố định được phép mang ra đối chiếu |
| Bảng kê | Đang đối chiếu | Đã bắt đầu ghi nhận kết quả tại cửa xuất |
| Bảng kê | Đã chốt kết quả | Tất cả dòng có quyết định cuối cho lần nhận này |
| Bảng kê | Hủy trước bàn giao | Không còn sử dụng cho xuất; phải kiểm tra chưa có nhận hàng hợp lệ |
| Liên kết kiện với chuyến | Dự kiến | Đặt chỗ cho chuyến, chưa chuyển trách nhiệm |
| Liên kết kiện với chuyến | Được nhận | Có bằng chứng nhận hợp lệ của chuyến đó |
| Liên kết kiện với chuyến | Không nhận | Lần xuất này kết thúc mà không chuyển trách nhiệm |
| Liên kết kiện với chuyến | Đã hủy trước nhận | Liên kết kế hoạch bị hủy hợp lệ, giữ lịch sử |

Ví dụ, bảng kê `BK-01` đã chốt có 6 kiện được nhận và 2 kiện không nhận là một hồ sơ hoàn chỉnh của lần đối chiếu đó. Không nên để nó “đang mở” chỉ vì hai kiện còn lại phải đi chuyến sau. Chuyến sau sử dụng bảng kê riêng và liên kết tới kết quả cũ để truy nguyên.

Tên trạng thái thực tế có thể khác. Quan trọng là định nghĩa đầu vào, điều kiện chuyển, tác động tới quyền giữ hàng và cách xử lý những dòng chưa xong. Tránh một trạng thái chung “đã xuất” vừa có nghĩa đã chọn kế hoạch, vừa có nghĩa đã lên xe, vừa có nghĩa đã chuyển trách nhiệm.

## 8. Thay đổi chuyến, nhận một phần và bao gộp

### 8.1. Đổi chuyến theo thời điểm nghiệp vụ

| Tình huống | Cách xử lý trong mô hình giả định | Điều không được làm |
|---|---|---|
| Bảng kê còn nháp, chưa bàn giao | Người có quyền hủy giữ chỗ cũ rồi gắn chuyến mới; lưu lý do | Để cả hai chuyến cùng có liên kết dự kiến hiệu lực |
| Đã khóa, chưa có nhận hàng | Lập phiên bản hoặc chứng từ thay đổi được duyệt, vô hiệu bản dùng để nhận cũ | Sửa im lặng bản đã được bên nhận dùng |
| Đang đối chiếu, kiện bị từ chối | Ghi kết quả từ chối, vị trí lưu lại; sau xử lý mới lập liên kết mới | Coi việc bị từ chối là đã giao trả từ một bên đã nhận |
| Kiện đã được nhận, xe chưa rời kho | Xác minh bên đang giữ; thực hiện nhận lại hoặc điều chỉnh có bằng chứng theo chính sách | Hủy một dòng kế hoạch để giả định trách nhiệm tự quay về kho |
| Kiện đã rời kho với bên nhận | Dùng quy trình bàn giao tiếp hoặc hoàn nhận thực tế | Sửa trường chuyến cũ thành chuyến mới để mất dấu chặng |

Đổi tài xế hoặc biển số không tự động chuyển toàn bộ kiện sang chuyến khác. Trước hết xác định đó là thay đại diện trong cùng lần nhận hay thay lần nhận; kiểm tra quyền nhận, cập nhật chứng từ cần thiết và giữ lịch sử.

### 8.2. Một vận đơn nhận nhiều đợt

Cần xác nhận doanh nghiệp có cho phép tách các kiện cùng vận đơn qua nhiều chuyến hay không. Nếu không cho phép, chỉ một kiện không đạt cũng có thể chặn xuất cả nhóm theo quy tắc rõ ràng. Nếu cho phép, phải hiển thị được tập kiện đã nhận, tập còn tại kho và điều kiện xử lý tiếp.

Không dùng phần trăm chung “vận đơn đã xuất 50%” thay cho danh sách mã kiện khi cần truy trách nhiệm. Hai kiện có thể khác giá trị, số lượng hàng, yêu cầu bảo quản và cơ sở thu tiền.

### 8.3. Quét bao, lồng hoặc pallet

Quét một mã bao có thể đại diện cho tập kiện con **chỉ khi** nghiệp vụ đã cho phép và có danh sách thành viên được xác nhận, phiên bản đóng bao, niêm phong và mức kiểm tra tương ứng. Phải nêu rõ bên nhận chấp nhận bao nguyên niêm phong hay kiểm đếm từng kiện.

Nếu bao đã mở hoặc thành viên thay đổi sau khóa, không được dùng danh sách cũ để suy ra tất cả kiện con đã được nhận. Nếu kiện con được quét thêm sau khi đã ghi nhận qua bao, thao tác đó không làm tăng tổng kiện; nó bổ sung bằng chứng hoặc phát hiện mâu thuẫn cần xử lý.

Mã bao cũng không thay mã kiện trong lịch sử truy vết. Cần biết tại lần bàn giao nào kiện nằm trong bao nào và bằng chứng đang ở mức bao hay mức từng kiện.

## 9. Quét trùng, sai thứ tự và mất kết nối

### 9.1. Quét trùng không phải lúc nào cũng giống nhau

- **Gửi lại cùng sự kiện:** thiết bị gửi lại vì chưa nhận xác nhận. Cùng định danh và cùng nội dung hợp lệ chỉ tạo một tác động nghiệp vụ; có thể lưu dấu nhận lại để kiểm tra.
- **Hai lần quét độc lập cùng kiện:** có thể là kiểm tra lần hai hoặc quét nhầm. Lưu hai quan sát nhưng số kiện trong một tập vẫn chỉ đếm một mã kiện. Chỉ tác động chuyển trạng thái khi thỏa quy tắc của thao tác đó.
- **Cùng định danh nhưng nội dung khác:** không coi là bản gửi lại bình thường. Đưa vào diện xung đột để xác minh, không chọn tùy tiện một bản.
- **Cùng kiện nhưng khác chuyến:** kiểm tra phiên bản, liên kết hiệu lực, thời điểm và quyền; đây có thể là đổi chuyến hợp lệ hoặc mâu thuẫn giữ hàng.

### 9.2. Không dùng “đến hệ thống sau cùng thì thắng”

Cần phân biệt ít nhất ba mốc: lúc thao tác phát sinh, lúc dữ liệu tới hệ thống và lúc nghiệp vụ được chấp nhận. Đồng hồ thiết bị có thể lệch; thời điểm phát sinh do thiết bị ghi không tự chứng minh thứ tự chính xác.

Ví dụ, một quét xuất trình cho `CN-01` phát sinh trước khi kiện được chuyển hợp lệ sang `CN-02` nhưng được gửi lên sau. Quét đến muộn vẫn là dữ liệu lịch sử cần giữ. Nó không được tự mở lại liên kết đã đóng, thay chuyến thực nhận hoặc tạo một bàn giao thứ hai.

Khi bằng chứng mâu thuẫn, cần hiển thị lý do giữ xử lý, người chịu trách nhiệm xác minh và kết luận có căn cứ. Không sửa thời điểm hoặc xóa sự kiện chỉ để làm chuỗi trạng thái trông hợp lý.

### 9.3. Mất kết nối tại cửa xuất

Một chính sách dự phòng có thể cho phép ghi nhận cục bộ hoặc dùng phiếu đánh số, nhưng phải làm rõ:

1. Những thao tác nào được phép tiếp tục khi mất mạng, thao tác nào phải chờ.
2. Bản danh sách và phiên bản nào được dùng; cách nhận biết bản đã lỗi thời.
3. Người có thẩm quyền ký nhận và cách bảo quản bằng chứng.
4. Khi kết nối lại, tiêu chí ghép phiếu hoặc sự kiện với kiện và chuyến.
5. Cách xử lý khi có giao dịch trực tuyến xung đột trong thời gian ngoại tuyến.
6. Trạng thái nào là “chờ đồng bộ”, trạng thái nào thực sự là “được nhận” theo chính sách chứng từ.

Trong tình huống bài học, người thao tác ngoại tuyến không được tự đổi chuyến. Quét với phiên bản hết hiệu lực được giữ để đối chiếu và chuyển người có quyền xác minh. Đây là lựa chọn giảm rủi ro vận hành giả định, không phải yêu cầu bắt buộc cho mọi kho.

## 10. Ví dụ hoàn chỉnh: tám kiện, hai chuyến nhận

### 10.1. Dữ liệu trước bàn giao

Kho `KHO-A` lập `BK-A01`, phiên bản `v1`, cho chuyến `CN-A01`. Mỗi dòng dưới đây là một kiện độc lập. Toàn bộ số tiền là VND. Tình huống giả định đã có chính sách cho phép phân bổ COD tới từng kiện như bảng; không được tự áp cách phân bổ này cho đơn vị khác.

| Kiện | Đơn hàng | Vận đơn | COD dự kiến của kiện | Kế hoạch |
|---|---|---|---:|---|
| K01 | DH01 | VD01 | 100.000 | CN-A01 |
| K02 | DH01 | VD01 | 80.000 | CN-A01 |
| K03 | DH02 | VD02 | 0 | CN-A01 |
| K04 | DH03 | VD03 | 120.000 | CN-A01 |
| K05 | DH03 | VD03 | 120.000 | CN-A01 |
| K06 | DH04 | VD04 | 90.000 | CN-A01 |
| K07 | DH05 | VD05 | 0 | CN-A01 |
| K08 | DH06 | VD06 | 160.000 | CN-A01 |

Tổng kế hoạch: **8 kiện, 6 vận đơn, 6 đơn hàng**, COD dự kiến **670.000 VND**. Đây là mức tiền có thể phải thu ở bước giao sau này, không phải tiền đã thu hoặc tiền xuất khỏi quỹ kho.

### 10.2. Kết quả tại cửa xuất của CN-A01

- Bên nhận chấp nhận `K01`, `K02`, `K03`, `K04`, `K05`, `K07`; kho và bên nhận xác nhận bằng chứng tương ứng.
- `K06` chưa được xuất trình; kiểm tra tại kho xác định vẫn nằm ở khu chờ, nhân viên kho tiếp tục giữ trách nhiệm.
- `K08` được xuất trình nhưng bị từ chối vì tình trạng bao bì chưa đạt điều kiện đã thỏa thuận; được đưa về khu xử lý, chưa có chuyển trách nhiệm sang bên nhận.
- `K02` được quét xuất trình hai lần độc lập; không tạo thêm một kiện.

| Nhóm kết quả của BK-A01.v1 | Số kiện duy nhất | Mã kiện | COD dự kiến tương ứng |
|---|---:|---|---:|
| Được nhận | 6 | K01, K02, K03, K04, K05, K07 | 420.000 |
| Bị từ chối | 1 | K08 | 160.000 |
| Chưa xuất trình | 1 | K06 | 90.000 |
| Chờ quyết định | 0 | Không có | 0 |
| Tổng | 8 | Tám mã kiện khác nhau | 670.000 |

Tập được nhận có **4 vận đơn**: `VD01`, `VD02`, `VD03`, `VD05`. Không phải 6 vận đơn dù có 6 kiện. Quét trùng `K02` không làm kết quả thành 7 kiện hoặc làm COD dự kiến tăng thêm 80.000 VND.

`BK-A01.v1` được chốt kết quả với phần không nhận được ghi rõ. Danh sách kế hoạch gốc vẫn có 8 kiện. Xóa `K06`, `K08` khỏi bản gốc để bảng kê trông “khớp đủ” sẽ làm mất bằng chứng về chênh lệch đã xảy ra.

### 10.3. Hai kiện còn lại sang chuyến sau

Sau khi xác minh `K06` đủ điều kiện và xử lý bao bì `K08`, kho đóng các liên kết dự kiến không thành công với `CN-A01`. Điều phối lập `BK-A02.v1` cho chuyến `CN-A02`, có đúng hai dòng `K06`, `K08`, dẫn chiếu kết quả không nhận của lần trước. Cả hai được nhận hợp lệ ở chuyến sau.

Kết quả cuối tại kho:

| Chuyến thực nhận | Số kiện duy nhất | COD dự kiến gắn với tập nhận |
|---|---:|---:|
| CN-A01 | 6 | 420.000 |
| CN-A02 | 2 | 250.000 |
| Tổng qua hai chuyến | 8 | 670.000 |

Không cộng 8 dòng kế hoạch cũ với 2 dòng kế hoạch mới để kết luận đã xuất 10 kiện. Báo cáo tổng xuất phải sử dụng **tập kết quả nhận có hiệu lực**, còn báo cáo kế hoạch theo phiên bản có mục đích khác.

Sau đó máy quét gửi lên một quan sát ngoại tuyến cũ: `K08`, thao tác xuất trình, `CN-A01`, `BK-A01.v1`. Hệ thống giữ quan sát và đánh dấu cần đối chiếu với kết quả từ chối đã chốt. Nó không đổi chuyến thực nhận của `K08` từ `CN-A02` về `CN-A01`, không tăng số kiện nhận và không xóa lịch sử xử lý bao bì.

### 10.4. Ranh giới với giao một phần và tiền COD

Giả sử ở bước giao sau đó, `K04` đã giao thành công có POD hợp lệ, `K05` chưa giao. Vì chính sách tình huống đã cho phép phân bổ, khoản COD dự kiến phát sinh theo phần đã giao của `VD03` là 120.000 VND; không tự ghi cả vận đơn đã giao hoặc cả 240.000 VND đã thu. Việc tiền thực tế được ghi nhận bao nhiêu vẫn cần bằng chứng thu tiền riêng.

Nếu nhật ký thu ghi 120.000 VND nhưng bảng kê nộp tiền chỉ có 100.000 VND cho cùng khoản được đối chiếu, phần lệch là **20.000 VND** cần được điều tra. Không sửa COD trên bảng kê xuất hoặc sửa kết quả giao để che phần lệch. Nếu có bản gửi lại của cùng biên nhận thu 120.000 VND, không cộng thành 240.000 VND; phân biệt bản ghi truyền lặp với hai khoản thu độc lập thực tế.

Như vậy, liên kết kiện với chuyến cung cấp đường truy trách nhiệm, nhưng không tự là bằng chứng khách nhận hàng, người giao đã thu tiền hoặc kế toán đã nhận tiền.

### 10.5. Sản phẩm đầu ra và lý do thiết kế

Sau khi hai chuyến đã nhận theo dữ kiện trên, sổ liên kết có hiệu lực phải trả được kết quả sau. Các xác nhận hai bên nêu ở tình huống là căn cứ chuyển trách nhiệm; quan sát quét được giữ như bằng chứng bổ trợ, không thay cho xác nhận.

| Kiện | Bảng kê và chuyến thực nhận | Kết quả có hiệu lực | Dấu vết cần truy được | COD dự kiến, VND |
|---|---|---|---|---:|
| K01 | BK-A01.v1 / CN-A01 | Được nhận | Xác nhận nhận của kho và đại diện CN-A01 | 100.000 |
| K02 | BK-A01.v1 / CN-A01 | Được nhận | Xác nhận nhận; hai quét xuất trình nhưng chỉ một tác động nhận | 80.000 |
| K03 | BK-A01.v1 / CN-A01 | Được nhận | Xác nhận nhận của kho và đại diện CN-A01 | 0 |
| K04 | BK-A01.v1 / CN-A01 | Được nhận | Xác nhận tại kho; POD giao cuối là hồ sơ riêng | 120.000 |
| K05 | BK-A01.v1 / CN-A01 | Được nhận | Xác nhận tại kho; không suy ra đã giao như K04 | 120.000 |
| K06 | BK-A02.v1 / CN-A02 | Được nhận | Chưa xuất trình ở A01, xác minh tại kho, đóng liên kết cũ rồi nhận ở A02 | 90.000 |
| K07 | BK-A01.v1 / CN-A01 | Được nhận | Xác nhận nhận của kho và đại diện CN-A01 | 0 |
| K08 | BK-A02.v1 / CN-A02 | Được nhận | Từ chối ở A01, xử lý bao bì, nhận ở A02; giữ quét cũ đến muộn | 160.000 |

Bộ hồ sơ hoàn chỉnh gồm hai phạm vi kế hoạch đã khóa, kết quả của từng dòng, xác nhận nhận tương ứng và liên kết ngoại lệ K06/K08 từ lần trước sang lần sau. Báo cáo có hiệu lực trả **8 kiện, 670.000 VND COD dự kiến**; người giữ sau bàn giao là bên nhận của chuyến tương ứng. Việc hoàn tất hai lần nhận tại kho không đóng các hồ sơ giao cuối hoặc đối soát tiền đang còn việc phải làm.

Các điểm phân tích thiết kế:

1. **Giữ tập kế hoạch theo phiên bản:** BK-A01.v1 vẫn có tám mã kiện dù chỉ nhận sáu, vì cần chứng minh chính xác hai chênh lệch thay vì sửa số gốc cho đẹp báo cáo.
2. **Tách liên kết dự kiến với kết quả nhận:** K06/K08 có lịch sử ở cả hai bảng kê nhưng chỉ có một chuyến thực nhận có hiệu lực trong bước bàn giao này, vì lịch sử lựa chọn không phải hai lần chuyển giữ hàng.
3. **Đếm theo kiện và kết quả, không theo quan sát:** K02 vẫn là một kiện khi có hai lần quét, vì thiết bị ghi nhận thêm bằng chứng chứ không sinh thêm đơn vị vật lý hoặc thêm 80.000 VND phải thu.
4. **Tách COD kế hoạch khỏi thu và nộp:** bảng kê xuất vẫn giữ 670.000 VND dự kiến; lệch 20.000 VND ở ví dụ đối soát phải nằm tại hồ sơ tiền tương ứng, vì sửa kế hoạch sẽ che nguyên nhân thay vì giải quyết nó.

**Nhánh ngoại lệ cần nghiệm thu:** khi quét cũ của K08 dùng BK-A01.v1 tới sau xác nhận nhận ở CN-A02, phải giữ bản ghi và giao người có quyền đối chiếu với kết quả từ chối; tổng vẫn là tám kiện và chuyến thực nhận của K08 vẫn là CN-A02. Chỉ một kết luận điều chỉnh được phê duyệt dựa trên bằng chứng thực tế mới được tạo tác động mới; thứ tự dữ liệu tới hệ thống không đủ căn cứ.

## 11. Bảng quy tắc nghiệp vụ có thể đưa vào đặc tả

| Mã | Quy tắc của mô hình bài học | Khi không thỏa |
|---|---|---|
| Q01 | Kiện phải có mã và phiên bản đóng gói hiện hành trước khi đưa vào tập xuất | Chặn chọn, chỉ rõ mã hoặc quan hệ thay thế cần sửa |
| Q02 | Một kiện chỉ có một liên kết dự kiến hiệu lực cho bước bàn giao đang xử lý | Chặn xung đột, hiển thị chuyến đang giữ và người xử lý |
| Q03 | Khi khóa bảng kê, lưu tập mã kiện và tổng hợp tại phiên bản đó | Không cho dùng bảng kê chưa khóa để xác nhận nhận hàng chính thức |
| Q04 | Kiện ngoài bản đã khóa chỉ được nhận sau khi có chứng từ bổ sung hợp lệ | Chuyển xác minh; không tự thêm và coi như đã nằm trong bản gốc |
| Q05 | Xác nhận nhận cần đúng người có quyền, chuyến, kiện và bằng chứng theo chính sách | Giữ trạng thái chờ xác minh, không chuyển trách nhiệm |
| Q06 | Một tác động nhận hợp lệ không được nhân đôi do gửi lại | Trả kết quả đã ghi nhận, giữ dấu vết bản truyền lặp |
| Q07 | Quét lịch sử đến muộn không được thay thế kết quả nhận đang có hiệu lực | Giữ quan sát, đối chiếu hoặc tạo ngoại lệ có người phụ trách |
| Q08 | Từ chối hoặc thiếu xuất trình phải có vị trí giữ và hướng xử lý tiếp | Chưa cho đóng ngoại lệ nếu chưa xác định trách nhiệm |
| Q09 | Chốt kết quả phải phân loại đủ mọi dòng trong phạm vi kế hoạch | Hiển thị danh sách còn chờ, không chỉ báo tổng số lệch |
| Q10 | Chuyển chuyến sau khi đã nhận cần bằng chứng nghiệp vụ nhận lại hoặc bàn giao tiếp | Không cho sửa trực tiếp chuyến thực nhận để thay lịch sử |
| Q11 | Tổng số kiện nhận tính từ mã kiện duy nhất và kết quả có hiệu lực | Không dùng tổng số lần quét hoặc tổng số dòng của mọi phiên bản |
| Q12 | COD kế hoạch, COD thực thu và COD đã nộp là các đại lượng riêng | Báo chênh lệch đúng giai đoạn, không bù bằng sửa bảng kê xuất |

Đặc tả thật cần bổ sung người có quyền, thông báo, phạm vi áp dụng và bằng chứng được chấp nhận cho từng quy tắc. Không để từ “hợp lệ” đứng một mình mà không có tiêu chí kiểm tra.

## 12. Tiêu chí nghiệm thu theo tình huống

| Mã | Cho trước | Khi | Kết quả cần kiểm chứng |
|---|---|---|---|
| NT01 | K01 đủ điều kiện và chưa có liên kết hiệu lực | Điều phối thêm K01 vào CN-A01 | Có một dòng kiện và một liên kết dự kiến; chưa có kết quả nhận |
| NT02 | K01 đang được giữ cho CN-A01 | Người khác thêm K01 vào CN-A02 | Không tạo liên kết thứ hai; hiển thị xung đột và không thay liên kết cũ |
| NT03 | BK-A01.v1 đã khóa với 8 kiện | Người dùng xem hoặc in lại | Cùng phạm vi 8 mã kiện và cùng phiên bản; không tạo lần xuất mới |
| NT04 | K02 có một sự kiện xác nhận nhận hợp lệ | Thiết bị gửi lại đúng sự kiện đó | Số kiện nhận và tổng COD dự kiến không đổi; truy được lần nhận lại dữ liệu |
| NT05 | K02 đã có quét xuất trình | Có quét độc lập lần hai cùng thao tác | Lưu được hai quan sát, tập kiện xuất trình vẫn có một K02 |
| NT06 | K08 bị từ chối và đang do kho giữ | Chốt BK-A01.v1 | K08 không có chuyến thực nhận CN-A01; có lý do, nơi giữ và người xử lý |
| NT07 | K06 chưa xuất trình, K08 bị từ chối, 6 kiện đã được nhận | Hoàn tất đối chiếu | Hiện đúng 8 = 6 + 1 + 1, không còn dòng chưa quyết định; bảng kê gốc vẫn truy được 8 kiện |
| NT08 | Một mã kiện không nằm trong BK-A01.v1 | Nhân viên quét để nhận vào CN-A01 | Không tự nhận; yêu cầu kiểm tra và chứng từ bổ sung được duyệt |
| NT09 | K08 đã được nhận vào CN-A02 sau xử lý | Quan sát cũ của CN-A01 đến muộn | Không đổi chuyến thực nhận, không tăng số kiện; giữ quan sát và kết luận đối chiếu |
| NT10 | Thiết bị ngoại tuyến dùng phiên bản đã hết hiệu lực | Dữ liệu được gửi lên | Không tự áp tác động nhận; giữ bằng chứng, thông báo chờ xác minh và có người phụ trách |
| NT11 | Hai kiện VD03 đã xuất nhưng chỉ K04 có POD thành công | Nhận kết quả giao của K04 | Không đổi toàn bộ VD03 thành giao đủ; K05 còn kết quả riêng |
| NT12 | Có khoản thu 120.000 và nộp 100.000 cho cùng phạm vi đối chiếu | Lập kết quả đối soát | Hiện lệch 20.000, không sửa COD kế hoạch hoặc ghi nhận thêm lần giao để làm khớp |
| NT13 | Bao chứa K01, K02 đã được nhận theo chính sách chấp nhận bao có danh sách con | K02 được quét lại riêng | Không tăng tổng nhận; thể hiện được hai cấp bằng chứng và quan hệ thành viên |
| NT14 | K01 đã được bên nhận chấp nhận | Người điều phối yêu cầu đổi sang chuyến khác | Không sửa lùi kế hoạch để thay trách nhiệm; yêu cầu nghiệp vụ nhận lại hoặc bàn giao tiếp phù hợp |

Ngoài việc kiểm tra màn hình báo thành công hay thất bại, mỗi ca phải kiểm tra danh sách mã kiện, tổng hợp, lịch sử người thao tác và bên đang chịu trách nhiệm. Một thông báo đúng nhưng số tổng hoặc lịch sử bị sai vẫn là chưa đạt.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi một dòng cho VD01 rồi đánh dấu cả vận đơn đã nhận | Không biết K01 hay K02 thực sự được bàn giao khi nhận một phần | Lập một dòng cho mỗi mã kiện; tổng vận đơn là số mã vận đơn khác nhau có kết quả phù hợp phạm vi báo cáo |
| Đếm số lần quét để tính tổng nhận | Quét lại K02 làm tăng kiện và COD dù không có hàng vật lý mới | Giữ nhật ký quét nhưng tổng nhận lấy tập mã kiện có xác nhận nhận có hiệu lực; bản gửi lại cùng sự kiện không tạo tác động thứ hai |
| Xóa K06/K08 khỏi BK-A01.v1 sau khi bị thiếu hoặc từ chối | Mất phạm vi đã cam kết và bằng chứng chênh lệch tại cửa kho | Giữ nguyên bản khóa tám kiện, ghi kết quả riêng và lập BK-A02.v1 có dẫn chiếu sau khi xử lý |
| Gắn một kiện vào hai chuyến đang có hiệu lực | Hai điều phối cùng giữ chỗ, không xác định được nơi phải xuất trình | Chặn liên kết mới khi liên kết cũ còn hiệu lực; giải phóng bằng thao tác có quyền và lưu lý do trước khi chọn lại |
| Lấy quét ngoại tuyến đến sau để đổi chuyến thực nhận | Nhầm thời điểm tiếp nhận dữ liệu với thứ tự nghiệp vụ, có thể đảo ngược trách nhiệm | Đối chiếu chuyến, phiên bản, quyền và bằng chứng hiện hành; giữ quét cũ ở lịch sử và hàng đợi xác minh, không tự ghi đè |
| Đồng nhất bảng kê đã khóa với đã chuyển giữ hàng | Kho bỏ theo dõi kiện chưa xuất trình dù bên nhận chưa chấp nhận | Chỉ cập nhật kết quả nhận khi đủ căn cứ theo chính sách; dòng từ chối hoặc thiếu phải có nơi giữ, người phụ trách và bước xử lý tiếp |
| Coi COD xuất kho là tiền thực thu hoặc đã nộp | Ghi doanh số thu sai giai đoạn và che lệch tiền của lần giao sau | Tách ba đại lượng; đối chiếu POD, biên nhận thu và bảng kê nộp trong đúng phạm vi, không sửa COD kế hoạch để bù lệch |

## Bài thực hành

### Bài 1. Tính đúng tập kiện và chỉ ra lỗi báo cáo

**Dữ kiện độc lập:** `BK-B01.v1` có 5 kiện `B01` đến `B05`. `B01`, `B02` thuộc cùng vận đơn `VB1`; `B03`, `B04` thuộc `VB2`; `B05` thuộc `VB3`. Bên nhận chấp nhận `B01`, `B02`, `B03`; `B04` bị từ chối; `B05` chưa xuất trình. Thiết bị ghi hai quan sát xuất trình riêng cho `B02`. Không có dòng chờ quyết định.

**Yêu cầu:**

1. Tính số kiện kế hoạch, số kiện được nhận và số vận đơn có ít nhất một kiện được nhận.
2. Phân biệt “vận đơn có phát sinh nhận” với “vận đơn đã được nhận đủ các kiện theo bảng kê”.
3. Nhận xét báo cáo ghi “đã nhận 4 kiện vì có 4 lần quét của các kiện được nhận”.

### Bài 2. Đổi chuyến khi sự kiện đến sai thứ tự

**Dữ kiện độc lập:** kiện `C01` ban đầu có liên kết dự kiến với `CN-C1`, chưa có bên nhận chấp nhận. Điều phối được ủy quyền hủy liên kết đó theo chứng từ thay đổi và gắn vào `CN-C2`. `C01` sau đó được `CN-C2` nhận hợp lệ. Một quét xuất trình ngoại tuyến của `CN-C1` được gửi lên sau; quét dùng phiên bản cũ và không chứa xác nhận nhận hàng.

**Yêu cầu:** xác định chuyến thực nhận, tác động của quét đến muộn, dấu vết phải giữ và điều kiện nào mới đủ để điều chỉnh kết quả đã có. Viết một tiêu chí nghiệm thu tránh ghi đè bằng dữ liệu tới sau cùng.

### Bài 3. Phân biệt kế hoạch COD với giao và nộp tiền

**Dữ kiện độc lập:** vận đơn `VD-D1` có hai kiện `D01`, `D02`, mỗi kiện có COD dự kiến 150.000 VND theo chính sách cho phép phân bổ. Cả hai được nhận tại kho. Sau đó `D01` có POD thành công và khoản thu được xác nhận 150.000 VND; `D02` chưa giao. Cùng một biên nhận thu của `D01` được truyền lại một lần với cùng định danh. Bảng kê nộp tiền có khoản đối chiếu 140.000 VND cho biên nhận này. Không có khoản thu khác.

**Yêu cầu:** tính COD kế hoạch xuất, tiền thu có hiệu lực, tiền nộp và chênh lệch; nêu những trạng thái không được tự suy ra cho `D02` và `VD-D1`.

### Bài 4. Thiết kế bảng kê có ngoại lệ và chốt kết quả

**Dữ kiện độc lập:** kho lập `BK-E1.v1` đã khóa cho `CN-E1`, gồm `E01`, `E02`, `E03`, `E04`. Mỗi kiện có vận đơn riêng; tất cả không thu COD. `E01` và `E02` đã có xác nhận nhận hợp lệ của hai bên; `E02` được quét xuất trình hai lần. `E03` bị từ chối do rách bao bì, đang ở khu xử lý do tổ kho phụ trách. `E04` chưa xuất trình, chưa xác định vị trí. Một kiện `E05` không nằm trong bảng kê được đưa tới cửa xuất; chưa có phê duyệt bổ sung và kho vẫn giữ kiện. Chính sách chỉ cho chốt khi tất cả dòng kế hoạch có quyết định, nơi giữ và người chịu trách nhiệm; kiện ngoài bảng kê chỉ được nhận sau khi có chứng từ bổ sung được duyệt.

**Yêu cầu:** lập bảng kết quả cho cả năm mã kiện, phân biệt tập kế hoạch với ngoại lệ ngoài danh sách; tính tổng nhận hiện tại và tổng kế hoạch. Quyết định có được chốt hay chưa, chỉ rõ việc phải xác minh và chủ thể cần được giao xử lý. Viết ba tiêu chí Cho trước–Khi–Thì để kiểm tra quét trùng, kiện ngoài bảng kê và điều kiện chốt. Không tự giả định E04 đã được tìm thấy hoặc E05 đã được nhận.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** kế hoạch có 5 kiện; được nhận 3 kiện; có 2 vận đơn phát sinh nhận là `VB1`, `VB2`. `VB1` được nhận đủ hai kiện trong phạm vi bảng kê; `VB2` mới được nhận một trong hai; `VB3` chưa có kiện nào được nhận. Bốn quan sát không phải bốn kiện. Kết quả đối chiếu là `5 = 3 nhận + 1 từ chối + 1 chưa xuất trình`.

2. **Bài 2:** chuyến thực nhận là `CN-C2`. Giữ liên kết cũ, chứng từ hủy, liên kết mới, bằng chứng nhận và quan sát đến muộn. Quét cũ không có quyền chuyển trách nhiệm hoặc hồi sinh liên kết. Một điều chỉnh phải dựa trên xác minh bằng chứng thực tế, thẩm quyền và nghiệp vụ phù hợp; không dựa đơn thuần vào thời điểm nhận dữ liệu. Tiêu chí mẫu: “Cho trước C01 đã được CN-C2 nhận hợp lệ; khi quét xuất trình dùng phiên bản cũ của CN-C1 được tiếp nhận; thì chuyến thực nhận vẫn là CN-C2, tổng nhận không tăng, sự kiện cũ được giữ cùng kết quả đối chiếu”.

3. **Bài 3:** COD kế hoạch xuất là 300.000 VND; khoản thu có hiệu lực là 150.000 VND; tiền nộp theo bảng kê là 140.000 VND; chênh lệch cần xử lý là 10.000 VND. Bản truyền lại không tạo thêm khoản thu. Không suy ra `D02` đã giao, đã thu tiền hoặc toàn bộ `VD-D1` đã hoàn thành. Cũng không suy ra đã nộp đủ chỉ từ việc `D01` có POD. Không cộng các số của bài tập này vào tình huống tám kiện ở phần trước.

4. **Bài 4:** sản phẩm đối chiếu tối thiểu như sau; cột phạm vi ngăn việc tự thêm E05 vào mẫu số kế hoạch.

   | Kiện | Phạm vi | Kết quả hiện tại | Trách nhiệm và xử lý |
   |---|---|---|---|
   | E01 | BK-E1.v1 | Được nhận | Bên nhận CN-E1 giữ; lưu xác nhận hai bên |
   | E02 | BK-E1.v1 | Được nhận | Bên nhận CN-E1 giữ; hai quét không tạo hai kiện |
   | E03 | BK-E1.v1 | Từ chối | Tổ kho giữ tại khu xử lý; xử lý bao bì trước lần nhận sau |
   | E04 | BK-E1.v1 | Chưa xuất trình, ngoại lệ vị trí còn mở | Kho chưa có căn cứ chuyển trách nhiệm; phải chỉ định người xác minh vị trí và hoàn tất kết luận |
   | E05 | Ngoài BK-E1.v1 | Chờ xác minh ngoài danh sách, chưa nhận | Kho giữ; điều phối kiểm tra điều kiện và xin duyệt chứng từ bổ sung nếu muốn xuất |

   Tổng kế hoạch là **4 kiện**, nhận hiện tại **2 kiện / 2 vận đơn**, không thu COD. E05 chưa được nhận nên không cộng vào hai đại lượng này. Phân loại kế hoạch là `4 = 2 nhận + 1 từ chối + 1 chưa xuất trình`, nhưng **chưa được chốt** vì điều kiện nơi giữ và người xử lý cụ thể của E04 chưa đủ. Phương trình số lượng đúng không thay thế việc xử lý ngoại lệ vị trí; phải giao người xác minh tại kho, bổ sung kết luận có bằng chứng rồi mới đánh giá lại điều kiện chốt.

   - **TC1:** Cho trước E02 đã nhận hợp lệ và có một quan sát xuất trình; khi tiếp nhận quan sát xuất trình độc lập thứ hai của E02; thì tổng nhận vẫn là hai kiện và giữ được cả hai quan sát, vì quét không sinh thêm chuyển giữ hàng.
   - **TC2:** Cho trước E05 ngoài BK-E1.v1 và chưa có chứng từ bổ sung; khi quét để nhận; thì không tạo kết quả nhận, chỉ tạo ngoại lệ có người phụ trách, vì bản khóa không bao gồm E05.
   - **TC3:** Cho trước E04 chưa rõ vị trí và chưa hoàn tất phân công xác minh; khi yêu cầu chốt; thì chặn chốt, chỉ rõ dòng E04 cùng thông tin còn thiếu, vì chưa thỏa chính sách về trách nhiệm và nơi giữ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã xe không phù hợp làm định danh duy nhất của chuyến nhận?
2. Bảng kê đã chốt có một dòng từ chối có nhất thiết là bảng kê lỗi hoặc chưa hoàn tất không?
3. Khi nào một quét mã bao có thể đại diện cho các kiện con, và điều gì làm căn cứ đó không còn dùng được?
4. Hai bản ghi có cùng định danh sự kiện nhưng khác mã chuyến có được gộp như bản truyền lại bình thường không? Vì sao?
5. Tại sao đã có POD của người nhận cuối vẫn chưa đủ để kết luận tiền COD đã nộp đủ?
6. Quy tắc một liên kết dự kiến hiệu lực có cấm cùng kiện xuất hiện ở nhiều kho trong lịch sử không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không dùng riêng mã xe:** cùng xe có thể thực hiện nhiều lần nhận và một chuyến có thể đổi xe. Cần mã chuyến ổn định, còn xe và đại diện nhận là thuộc tính có lịch sử để tránh gộp nhầm hai lần bàn giao.
2. **Không nhất thiết:** chốt là mọi dòng được quyết định và ngoại lệ được xác định trách nhiệm theo chính sách, không phải nhận đủ. Dòng từ chối phải giữ lý do, nơi giữ và hướng xử lý; không xóa dòng để biến kết quả thành nhận đủ giả tạo.
3. **Khi có chính sách chấp nhận và tập thành viên được xác nhận:** phiên bản đóng bao, niêm phong và mức kiểm tra phải phù hợp. Bao bị mở hoặc thay thành viên làm danh sách cũ không đủ căn cứ suy ra mọi kiện con đã nhận; cần kiểm tra lại thay vì tiếp tục áp tổng cũ.
4. **Không:** khác mã chuyến là khác nội dung có ý nghĩa trách nhiệm, dù định danh giống nhau. Phải giữ hai bản để xác minh xung đột theo bằng chứng, không tự chọn bản tới cuối hoặc âm thầm loại bản đầu.
5. **Vì là hai kết luận khác nhau:** POD xác nhận kết quả giao theo chính sách; số thực thu cần biên nhận, số thực nộp cần bảng kê/chứng từ nộp và đối chiếu cùng phạm vi. Thành công ở bước giao không chứng minh đủ tiền đã chuyển về.
6. **Không:** tính duy nhất áp dụng cho cùng bước bàn giao đang xử lý. Một kiện có thể có nhiều chặng đã hoàn tất; lưu kho, chặng, chuyến và bằng chứng từng chặng để giữ lịch sử mà không cho hai chuyến cạnh tranh cùng một lần giữ chỗ.

</details>

## Checklist nghiệm thu

Trước khi bàn giao đặc tả, kiểm chứng từng mục trên hồ sơ và kết quả thử cụ thể:

- [ ] Mẫu bảng kê có phần đầu, một dòng cho mỗi mã kiện, mã phiên bản và công thức tổng theo tập mã duy nhất.
- [ ] Định nghĩa chuyến nhận chỉ rõ khi đổi xe, tài xế, thời gian hoặc đơn vị nhận là cập nhật thuộc tính hay tạo chuyến mới; có người có quyền quyết định.
- [ ] Có điều kiện chọn kiện, giữ chỗ, khóa, đổi chuyến, nhận một phần và bổ sung ngoài bảng kê, kèm hành vi khi không đủ điều kiện.
- [ ] Sơ đồ hoặc bảng vòng đời tách kế hoạch, quan sát, kết quả nhận và bên chịu trách nhiệm; khóa bảng kê không tự sinh chuyển giữ hàng.
- [ ] Mỗi kết luận nhận có căn cứ được chấp nhận và đại diện có quyền; phân biệt dấu quét, xác nhận tại kho và POD.
- [ ] Truy được lịch sử sửa, bản gửi lại, xung đột, ngoại tuyến và dữ liệu sai thứ tự; thử quét cũ không đổi chuyến thực nhận.
- [ ] Mẫu đối chiếu chỉ ra từng mã kiện chênh lệch, nơi giữ, người phụ trách và bước xử lý tiếp; kiểm tra điều kiện chốt với ngoại lệ còn mở.
- [ ] Bộ ca nghiệm thu có trường hợp đúng, sai, lặp, thiếu dữ liệu và đồng thời giữ chỗ; đối chiếu cả kết quả, tổng hợp và dấu vết.
- [ ] Nhận một phần vẫn giữ nguyên phạm vi bản khóa; kết quả chuyến sau không làm cộng lặp kiện đã xuất trên báo cáo có hiệu lực.
- [ ] COD kế hoạch, thực thu và đã nộp có phạm vi riêng; thử POD một phần và biên nhận truyền lại không tự hoàn tất tiền hay toàn bộ vận đơn.

## Ghi nhớ

Câu kiểm tra cuối cùng là: **Từ một mã kiện bất kỳ, có xác định được nó được dự kiến cho chuyến nào, đã thực sự được ai nhận, căn cứ nào chứng minh và phần chưa hoàn tất đang do ai xử lý không?** Nếu phải suy đoán từ tổng số vận đơn hoặc bản in mới nhất, liên kết bảng kê với từng kiện vẫn chưa đủ rõ.

## Tài liệu tham khảo

1. [GS1 Logistic Label Guideline](https://www.gs1.org/docs/tl/GS1_Logistic_Label_Guideline.pdf): tra cứu cách liên kết định danh đơn vị logistics trên nhãn với thông tin Despatch Advice/ASN để đối chiếu tập hàng dự kiến và hàng xuất trình.
2. [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/): tra cứu cấu trúc dữ liệu sự kiện, thời điểm phát sinh/ghi nhận, điểm đọc, giao dịch liên quan và quan hệ bao–kiện khi đặc tả dấu vết bàn giao.
3. [GS1 Core Business Vocabulary – Shipping](https://ref.gs1.org/cbv/BizStep-shipping): tra cứu sự phân biệt giữa các bước nghiệp vụ xuất, xếp hàng, rời điểm và nhận hàng; dùng để thống nhất ý nghĩa thao tác, không coi một nhãn trạng thái là toàn bộ quá trình chuyển trách nhiệm.

Các nguồn hỗ trợ chuẩn hóa định danh và ý nghĩa sự kiện; quy tắc về thẩm quyền nhận, chốt ngoại lệ và phân bổ COD trong bài vẫn là chính sách giả định cần xác nhận với đơn vị vận hành.
