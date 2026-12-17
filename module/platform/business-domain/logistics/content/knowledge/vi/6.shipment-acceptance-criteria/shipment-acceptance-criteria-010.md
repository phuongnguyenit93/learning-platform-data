# Thực hành lập kết quả kiểm tra khi kiện thiếu chứng từ và sai khối lượng

> Một phiếu kiểm tra có giá trị khi cho biết kiện nào đủ điều kiện đi tiếp, kiện nào phải chờ, ai đang giữ hàng và căn cứ nào còn thiếu. Thiếu chứng từ và lệch khối lượng là hai vấn đề độc lập; sửa xong một vấn đề không tự làm vấn đề còn lại đạt, cũng không chứng minh hàng đã được bàn giao.

## Mục tiêu học tập

- Tính chênh lệch và ngưỡng rà soát riêng của từng kiện từ số khai, số cân và cơ sở bao bì đã xác định.
- Lập phiếu kết quả tách cổng chứng từ, cổng khối lượng, quyền nhận và nhận giữ thực tế theo từng mốc.
- Xác định chủ việc, căn cứ và thẩm quyền cần có để giải phóng một cổng đang thiếu hoặc vượt ngưỡng.
- Đối chiếu bản quét gửi lại, sự kiện đến muộn và hiệu chỉnh sau bàn giao mà không tạo kết quả nhận/giao giả.
- Tổng hợp đúng phạm vi khối lượng thực nhận, COD kế hoạch, tiền thực thu và chênh nộp để viết tiêu chí nghiệm thu.

Bài thực hành đặt người học vào vai người phân tích nghiệp vụ của một dịch vụ giao nhận nội địa giả định. Nhiệm vụ là chuyển nhật ký kiểm nhận thành bộ kết quả có thể dùng để điều phối, trao đổi với người gửi và nghiệm thu hệ thống. Các ngưỡng cân, tên hồ sơ, thời hạn, quyền duyệt và quy tắc COD dưới đây **chỉ là cấu hình của tình huống**, không phải quy định pháp luật hay chính sách của một hãng vận chuyển có thật.

Hàng trong bài là văn phòng phẩm thông thường. Không có hàng nguy hiểm, hàng bị hạn chế hoặc yêu cầu xử lý vật liệu đặc biệt. Nếu quan sát thực tế làm phát sinh nghi ngờ an toàn hoặc phân loại hàng, nhân viên dừng phần việc bị ảnh hưởng và chuyển bộ phận chuyên trách theo quy trình được duyệt; không tự mở, thử, vận chuyển tiếp hay hợp thức hóa hồ sơ để vượt cổng kiểm.

## 1. Phạm vi, đối tượng và sản phẩm phải nộp

Một đơn thương mại có thể gồm nhiều kiện, một vận đơn có thể bao gồm nhiều kiện và mỗi kiện có thể trải qua nhiều lần giao. Phiếu kiểm nhận là hồ sơ của **một lần kiểm đối với phạm vi cụ thể**, không phải bằng chứng thay thế tất cả đối tượng trên.

| Đối tượng | Mã trong bài | Nội dung cần theo dõi |
| --- | --- | --- |
| Đơn hàng | `DH-610` | Nhu cầu ba phần hàng và tổng COD kế hoạch ban đầu |
| Vận đơn | `VD-610` | Yêu cầu vận chuyển theo phạm vi kiện, giữ lịch sử phạm vi dự kiến và thực nhận |
| Kiện | `K-A`, `K-B`, `K-C` | Danh tính vật lý, kết quả từng cổng kiểm, nhận giữ và kết quả giao |
| Lần kiểm | `KT-610-01`, các lần kiểm lại liên kết | Những gì đã quan sát, kiểm chứng và quyết định tại từng thời điểm |
| Lần giao | `LG-A-01`, `LG-B-01`, `LG-B-02` | Phạm vi kiện và kết quả thực hiện cụ thể |
| Hồ sơ thiếu/sai | `HS-TL-C`, `HS-KL-B` | Công việc bổ sung chứng từ và công việc xác minh khối lượng, không gộp làm một |

Người học phải nộp năm sản phẩm:

1. **Phiếu kết quả kiểm nhận ban đầu**, có hàng riêng cho từng kiện và từng vấn đề.
2. **Phiếu kết quả sau xử lý**, thể hiện thay đổi, căn cứ, người duyệt và phạm vi được nhận.
3. **Danh sách công việc còn mở**, phân biệt bổ sung hồ sơ, nhận giữ, giao hàng và đối soát tiền.
4. **Bảng giải thích sự kiện trùng hoặc đến muộn**, nêu sự kiện được lưu nhưng không được làm thay đổi kết quả nào.
5. **Bộ tiêu chí nghiệm thu**, dùng dữ kiện trong bài để chứng minh không nhận nhầm, không bỏ chặn sớm và không ghi thu trùng.

Không cần viết ứng dụng, mã tích hợp hoặc quy trình BA chung. Sản phẩm chính là bảng quyết định và hồ sơ nghiệp vụ có dữ kiện đủ để kiểm chứng.

## 2. Bộ dữ liệu và chính sách giả định

### 2.1. Phần hàng, chứng từ và COD

Ngày `D0`, cửa hàng `CH-01` gửi yêu cầu `DH-610` từ kho của mình đến một người nhận. Kho của người gửi và điểm kiểm nhận là cùng một địa điểm trong tình huống; nhân viên hãng đến kiểm tại kho người gửi. Hàng chỉ chuyển sang hãng khi có xác nhận bàn giao đúng kiện, không phải ngay khi nhân viên cầm máy quét hoặc đặt kiện lên cân.

| Kiện | Hàng kê khai | Khối lượng khai, cả bì | COD kế hoạch | Hồ sơ bắt buộc theo cấu hình dịch vụ |
| --- | --- | ---: | ---: | --- |
| `K-A` | Sổ giấy, 10 cuốn | 2,00 kg | 300.000 đồng | Phiếu nội dung `CT-A` và dòng xuất kho tham chiếu `K-A` |
| `K-B` | Bút viết, 30 hộp | 3,00 kg | 450.000 đồng | Phiếu nội dung `CT-B` và dòng xuất kho tham chiếu `K-B` |
| `K-C` | Bìa hồ sơ, 5 tập | 1,50 kg | 150.000 đồng | Phiếu nội dung `CT-C` và dòng xuất kho tham chiếu `K-C` |
| **Tổng** | Ba phần hàng độc lập | **6,50 kg** | **900.000 đồng** | Không dùng một tệp của kiện khác thay thế |

`CT` và dòng xuất kho ở đây là bằng chứng nghiệp vụ mà hai bên thống nhất để đối chiếu nội dung và phạm vi bàn giao. Bài không khẳng định mọi chuyến hàng văn phòng phẩm đều phải có bộ chứng từ này theo pháp luật.

Cấu hình `DV-ND-v4` cho phép:

- Nhận từng kiện và giao từng kiện nếu người gửi xác nhận phạm vi tách.
- Chỉ thu COD của phần hàng được người nhận chấp nhận; không mở kiện để chia hàng tại lần giao.
- COD mỗi kiện đã được phân bổ và phê duyệt như bảng, không chia đều lại khi một kiện chưa được nhận vào mạng.
- Phần hàng bị hủy trước khi hãng nhận giữ chỉ được loại khỏi phạm vi tương lai sau chấp thuận của người có quyền. Lịch sử kế hoạch ban đầu vẫn giữ.
- Phí vận chuyển do người gửi thanh toán riêng. Bài không tính cước, không bù phí vào COD và không suy giá trị hàng từ khối lượng.

### 2.2. Điều kiện đo và ngưỡng xử lý

Nhân viên kiểm sử dụng cân `CAN-07`, được quy trình nội bộ xác nhận đủ điều kiện dùng tại thời điểm kiểm. Phiếu cân lưu mã cân, người cân, nơi cân, thời điểm phát sinh, đơn vị kg và phạm vi **cả bì của đúng một kiện**. Trong bài, độ đọc là 0,01 kg; các số đã cho là số đọc được ghi nhận, không yêu cầu người học tự suy độ không đảm bảo đo hoặc hiệu chuẩn thiết bị.

Chính sách giả định tính:

- Chênh lệch có dấu: `khối lượng cân − khối lượng khai`.
- Chênh lệch tuyệt đối: trị tuyệt đối của chênh lệch trên.
- Ngưỡng rà soát của kiện: **giá trị lớn hơn giữa 0,10 kg và 5% khối lượng khai**.
- Nếu chênh lệch tuyệt đối **nhỏ hơn hoặc bằng** ngưỡng: cổng đối chiếu khối lượng đạt, với điều kiện dữ kiện cân hợp lệ.
- Nếu vượt ngưỡng: mở hồ sơ xác minh, chưa giải phóng cổng khối lượng. Người có quyền của người gửi và giám sát hãng phải chấp nhận căn cứ cùng cách xử lý trước khi nhận tiếp theo cấu hình này.

Đây là ngưỡng **kích hoạt xử lý nghiệp vụ**, không phải kết luận kiện đủ hàng, cân chính xác tuyệt đối hoặc không có hư hỏng. Khối lượng cả bì cũng không được dùng thay số sản phẩm, khối lượng tịnh, khối lượng thể tích hay khối lượng tính cước.

### 2.3. Quyền quyết định và bằng chứng

| Vai trò | Được làm | Không được suy rộng |
| --- | --- | --- |
| Nhân viên kiểm `NV-K` | Ghi quan sát, cân, đối chiếu tài liệu, đề xuất kết quả theo quy tắc | Không tự đổi COD hoặc bỏ qua chứng từ bắt buộc |
| Giám sát hãng `GS-H` | Duyệt xử lý chênh cân trong phạm vi dịch vụ và quyết định giải phóng cổng | Không ký thay người gửi về nội dung họ chưa xác nhận |
| Đại diện người gửi `DD-S` | Chấp nhận phạm vi gửi, khối lượng xử lý và hủy phần chưa bàn giao theo thẩm quyền | Không biến tệp sai mã kiện thành chứng từ hợp lệ bằng lời nói chung |
| Nhân viên nhận `NV-N` | Xác nhận nhận giữ thực tế những kiện được bàn giao và đủ điều kiện | Không nhận đủ theo số kiện trên vận đơn nếu chưa kiểm đúng phạm vi |
| Nhân viên giao và bộ phận quỹ | Lập bằng chứng giao/thu và xác nhận tiền thực nhận tương ứng | Không sửa kết quả cân hoặc chứng từ để làm COD khớp |

Một thay đổi cần nối được **giá trị trước, giá trị sau, căn cứ, người quyết định, phạm vi và mốc hiệu lực**. Bản dữ liệu mới không được xóa số khai ban đầu hoặc biến lần kiểm cũ thành một lần kiểm đã có đủ căn cứ từ trước.

## 3. Nhật ký đầu vào: hãy lập kết quả theo từng mốc

Các mốc `D0` cùng thuộc một ngày giả định; `D1` là ngày tiếp theo. Mọi thời điểm cùng múi giờ UTC+07:00. “Tiếp nhận dữ liệu” là lúc hệ thống có bản ghi, khác thời điểm sự việc phát sinh và khác thời điểm người có quyền chấp nhận kết quả.

| Mã/mốc phát sinh | Dữ kiện và bằng chứng | Hệ thống biết đến | Ý nghĩa cần xem xét |
| --- | --- | --- | --- |
| `E01`, D0 08:00 | Nhận kế hoạch ba kiện, 6,50 kg, COD 900.000 đồng | 08:00 | Mới có phạm vi dự kiến, chưa nhận giữ |
| `E02`, 08:20 | Kiểm nhãn ba kiện; người gửi xuất trình đủ hồ sơ của A, B; chưa có `CT-C` | 08:20 | C có cổng chứng từ chưa đạt |
| `W-A-01`, 08:25 | Cân A: 2,10 kg cả bì, đủ dữ kiện cân | 08:25 | Tính chênh và ngưỡng của A |
| `W-B-01`, 08:26 | Cân B: 3,65 kg cả bì, đủ dữ kiện cân | 08:26 | Vượt ngưỡng cần xác minh, chưa kết luận nguyên nhân |
| `W-C-01`, 08:27 | Cân C: 1,55 kg cả bì, đủ dữ kiện cân | 08:27 | Cân đạt không giải quyết thiếu `CT-C` |
| `E03`, 08:30 | `DD-S` xác nhận cho nhận tách các kiện đủ điều kiện; hàng vẫn ở khu người gửi | 08:30 | Có quyền tách nhưng chưa có bàn giao thực tế |
| `BG-A-01`, 08:40 | A được `NV-N` chấp nhận nhận giữ, bảng kê ghi đúng `K-A` | 08:40 | Chỉ A vào mạng; B và C vẫn ở người gửi |
| `E04`, 09:00 | Cân kiểm lại B trên cùng cơ sở cả bì được xác nhận: 3,65 kg; kiểm nhãn khớp `K-B` | 09:00 | Có căn cứ xác minh, không tự biến thành chấp thuận |
| `QD-B-01`, 09:15 | `DD-S` xác nhận số khai B nhập sai; `GS-H` duyệt dùng 3,65 kg cho xử lý lô này, không đổi nội dung/COD | 09:15 | Giải phóng cổng khối lượng từ quyết định này; giữ số khai 3,00 |
| `BG-B-01`, 09:20 | B được chấp nhận bàn giao theo quyết định và hồ sơ đã đối chiếu | 09:20 | B vào mạng từ bàn giao, không từ 08:26 |
| `TL-C-01`, 09:35 | Người gửi tải tệp mang tên `CT-C`, nhưng bên trong tham chiếu `K-Q` | 09:35 | Đã có tệp không đồng nghĩa đủ chứng từ cho C |
| `TL-C-02`, 10:05 | Bản đúng tham chiếu `K-C`, dòng hàng và người phát hành khớp; `NV-K` kiểm, `GS-H` chấp nhận hồ sơ | 10:05 | Cổng chứng từ C đạt tại mốc này; C vẫn ở người gửi |
| `YC-HUY-C`, 10:10 | Người gửi hủy phần C trước bàn giao; hãng chấp thuận hủy phần chưa nhận | 10:10 | Không điều phối lấy C; lịch sử việc bổ sung hồ sơ vẫn còn |
| `W-B-01` gửi lại | Thiết bị phát lại đúng bản cân 08:26 với cùng mã và nội dung | 10:20 | Không tạo lần cân/kiện/khoản tiền mới; không đảo quyết định 09:15 |
| `G-A-01`, 13:00 | A giao trong `LG-A-01`, POD đúng kiện, khách trả 300.000 đồng; thiết bị mất mạng | 14:00 | Kết quả ngoài thực tế và thời điểm biết kết quả khác nhau |
| `G-A-01` gửi lại | Cùng sự kiện, cùng POD và khoản thu | 14:03 | Không ghi giao/thu lần hai |
| `G-B-01`, 14:30 | B giao trong `LG-B-01`, người nhận vắng; không bàn giao, không thu | 14:35 | Một lần giao chưa thành công, B còn phải xử lý |
| `G-B-02`, D1 10:00 | B giao lại trong `LG-B-02`, POD đúng phạm vi, thu 450.000 đồng | D1 10:05 | B giao thành công ở lần mới, không sửa lần trước thành thành công |
| `NOP-01`, D1 16:00 | Quỹ xác nhận nhận của A 300.000 đồng và của B 440.000 đồng, cùng phạm vi kỳ đối soát | D1 16:00 | So với thực thu đã xác nhận; không mặc định chủ hàng đã được chuyển trả |

**Yêu cầu tự giải trước khi đọc sản phẩm mẫu:** tại 08:30, 09:25, 10:15 và D1 16:10, lập kết quả riêng cho hồ sơ, khối lượng, quyền nhận và nhận giữ của từng kiện. Xác định tổng nào được cộng, tổng nào không được cộng và phần việc nào chưa được đóng.

## 4. Cách lập phiếu mà không làm mất ý nghĩa bằng chứng

Trước hết, xác định **đối tượng kết luận**. Nếu phiếu chỉ có một dòng `VD-610: chưa đạt`, điều phối không biết A có được lấy hay không. Nếu chỉ ghi `K-C: đạt cân`, người nhận bàn giao có thể hiểu nhầm C đủ mọi điều kiện dù chưa có chứng từ.

Một dòng kết quả cần có tối thiểu:

| Nhóm thông tin | Nội dung phải thể hiện trong tình huống |
| --- | --- |
| Danh tính và phạm vi | Mã kiện, vận đơn, lần kiểm, phiên bản kế hoạch, dòng hàng liên quan |
| Căn cứ hồ sơ | Tài liệu yêu cầu; bản đã nhận; bản bị từ chối; lý do và phạm vi liên kết |
| Căn cứ khối lượng | Số khai, số cân, cơ sở cả bì, mã cân, thời điểm, chênh và ngưỡng |
| Kết luận từng cổng | Đạt, thiếu căn cứ, vượt ngưỡng chờ xử lý hoặc không áp dụng theo cấu hình |
| Quyết định tiếp theo | Được tiếp nhận bàn giao, chưa cho tiếp nhận, hủy phần chưa nhận hoặc quyết định khác có căn cứ |
| Nhận giữ thực tế | Bên giữ được xác nhận, thời điểm và chứng từ chuyển giữ; không suy từ cổng kiểm |
| Theo dõi xử lý | Hồ sơ việc, chủ việc, hạn phản hồi, người duyệt, bằng chứng hoàn tất |
| Dấu vết | Thời điểm sự việc, thời điểm dữ liệu đến, thời điểm kết luận; quan hệ với bản trước |

Các nhãn trên là cách mô hình hóa cho bài học, không phải danh mục trạng thái chung áp đặt lên mọi doanh nghiệp. Khi thiết kế thật, phải thống nhất nghĩa từng nhãn và điều kiện đạt thay vì dùng màu xanh/đỏ để che thiếu dữ kiện.

```mermaid
flowchart TD
    A["Nhận kế hoạch và xác định từng kiện"] --> B["Kiểm phạm vi chứng từ"]
    B --> C["Cân đúng kiện, đơn vị và cơ sở"]
    C --> D["Tính chênh và đối chiếu ngưỡng"]
    D --> E{"Các cổng đã đủ căn cứ?"}
    E -->|Chưa| F["Mở từng hồ sơ thiếu hoặc sai"]
    F --> G["Giao người xử lý và giữ rõ bên đang giữ hàng"]
    G --> H["Bổ sung hoặc kiểm lại theo thẩm quyền"]
    H --> I["Chấp nhận kết quả mới, giữ lịch sử cũ"]
    I --> E
    E -->|Đủ| J["Xác nhận phạm vi gửi còn hiệu lực"]
    J --> K["Bàn giao thực tế theo từng kiện"]
    K --> L["Theo dõi lần giao và bằng chứng"]
    L --> M["Đối chiếu hàng và COD ở các hồ sơ riêng"]
```

Luồng có hai chỗ dừng khác nhau: **chưa đủ điều kiện** và **đủ điều kiện nhưng chưa bàn giao**. Một quyết định hủy C nằm ở công việc tương lai, không dùng để xóa lần kiểm thiếu chứng từ hoặc sửa ngược lịch sử C thành “chưa từng được kiểm”.

## 5. Sản phẩm mẫu: phiếu kiểm nhận và quyết định đầu-cuối

### 5.1. Tính kết quả cân ban đầu

| Kiện | Khai | Cân | Chênh có dấu | 5% số khai | Ngưỡng lớn hơn | Kết quả cổng khối lượng |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | 2,00 kg | 2,10 kg | +0,10 kg | 0,10 kg | 0,10 kg | Đạt, vì chênh bằng ngưỡng và dữ kiện cân hợp lệ |
| B | 3,00 kg | 3,65 kg | +0,65 kg | 0,15 kg | 0,15 kg | Chờ xử lý, vì 0,65 lớn hơn 0,15 |
| C | 1,50 kg | 1,55 kg | +0,05 kg | 0,075 kg | 0,10 kg | Đạt theo ngưỡng 0,10 kg |

Tổng cân ba kiện là **7,30 kg**, khác tổng khai 6,50 kg một lượng **0,80 kg**. Tuy nhiên, không dùng 0,80 kg để xét một ngưỡng chung: cấu hình yêu cầu xét **từng kiện**. Cũng không lấy sai lệch của B trừ cho một sai lệch âm ở kiện khác để cho cả vận đơn đạt.

`K-B` nặng hơn số khai không chứng minh có thêm sản phẩm hoặc gian lận. Phiếu chỉ biết có chênh trên cùng cơ sở cân; nguyên nhân được `DD-S` xác nhận sau đó là nhập sai số khai. Không được ghi nguyên nhân này vào kết quả tại 08:30 như thể đã có bằng chứng từ đầu.

### 5.2. Phiếu kết quả tại 08:30

| Kiện | Cổng chứng từ | Cổng khối lượng | Quyết định kiểm tại 08:30 | Bên giữ được xác nhận | Công việc tiếp |
| --- | --- | --- | --- | --- | --- |
| A | Đạt: đúng nội dung và phạm vi A | Đạt: 0,10 ≤ 0,10 kg | Đủ điều kiện để tiếp nhận bàn giao riêng A | Người gửi, vì chưa có `BG-A-01` | Thực hiện bàn giao A nếu phạm vi gửi còn hiệu lực |
| B | Đạt: hồ sơ B khớp | Chưa đạt cổng giải phóng: vượt ngưỡng | Chưa tiếp nhận theo cấu hình; mở `HS-KL-B` | Người gửi | `NV-K` kiểm lại, `DD-S` giải trình, `GS-H` chấp nhận xử lý |
| C | Thiếu `CT-C` | Đạt: 0,05 ≤ 0,10 kg | Chưa tiếp nhận; mở `HS-TL-C` | Người gửi | `DD-S` bổ sung đúng chứng từ, `NV-K` kiểm phạm vi |

Tại mốc này, số kiện thực nhận của hãng là **0**, không phải 1 hoặc 3. Có một kiện đủ điều kiện để bàn giao, nhưng việc chuyển nhận giữ chỉ phát sinh ở 08:40.

### 5.3. Phiếu kết quả tại 09:25 và 10:15

| Kiện | Tại 09:25 | Tại 10:15 | Căn cứ không được bỏ |
| --- | --- | --- | --- |
| A | Đã nhận giữ từ 08:40; kiểm ban đầu đạt | Tiếp tục trên mạng, không bị hủy theo C | `BG-A-01`, kết quả kiểm và phạm vi A |
| B | Có kiểm lại 3,65 kg, quyết định `QD-B-01` và bàn giao 09:20 | Tiếp tục trên mạng với khối lượng xử lý 3,65 kg | Giữ số khai 3,00, số đo, căn cứ nhập sai, người duyệt và mốc hiệu lực |
| C | Còn thiếu chứng từ hợp lệ; vẫn ở người gửi | Hồ sơ đúng đã được chấp nhận 10:05; phần gửi bị hủy trước nhận 10:10 | Bản sai `TL-C-01` không mất; bản đúng và quyết định hủy có quan hệ riêng |

Kết quả C không nên rút gọn thành `đạt` hoặc `không đạt` mà bỏ mốc. C từng thiếu hồ sơ, sau đó giải quyết được hồ sơ nhưng **không còn yêu cầu nhận giữ đang hiệu lực**. Bộ phận điều phối phải thấy lệnh không lấy C sau hủy; bộ phận hồ sơ phải thấy việc bổ sung đã được kiểm xong.

Sau 10:15:

- Tổng phạm vi kế hoạch ban đầu: 3 kiện, 6,50 kg khai, COD 900.000 đồng.
- Phạm vi thực nhận: A và B, **2 kiện**, khối lượng cân được dùng để xử lý là **2,10 + 3,65 = 5,75 kg**.
- Cân của C là dữ kiện kiểm một kiện không được nhận vào mạng; **không cộng 1,55 kg của C vào tổng thực nhận**.
- COD theo phạm vi gửi còn hiệu lực của A và B: **750.000 đồng**. Đây vẫn là kế hoạch phải thu theo kết quả giao, chưa phải tiền đã thu.
- Phần C 150.000 đồng đã hủy trước nhận theo chấp thuận; không gọi là thiếu nộp COD vì chưa có khoản thu thực tế.

### 5.4. Kết quả giao và tiền tại D1 16:10

| Phạm vi | Kết quả hàng và lần giao | Thực thu được xác nhận | Quỹ thực nhận cùng kỳ | Chênh chưa xử lý |
| --- | --- | ---: | ---: | ---: |
| A | Giao thành công trong `LG-A-01`, POD đúng phạm vi | 300.000 | 300.000 | 0 |
| B | `LG-B-01` chưa giao; `LG-B-02` giao thành công | 450.000 | 440.000 | 10.000 |
| C | Hủy trước nhận giữ, không có lần giao và POD của hãng | 0 | 0 | Không phát sinh từ thu/nộp |
| **Tổng thực hiện của hãng** | **Hai kiện đã giao; lịch sử ba lần giao giữ nguyên** | **750.000** | **740.000** | **10.000** |

Không cộng hai bản `G-A-01` thành 600.000 đồng. Không đưa 150.000 đồng chưa thu của C vào khoản thiếu quỹ 10.000 đồng. Không có dữ kiện chuyển tiền cho chủ hàng, vì vậy không được kết luận đã thanh toán chủ hàng hoặc đã đóng toàn bộ dịch vụ.

Vận đơn cần giữ phạm vi dự kiến ba kiện và phạm vi thực nhận hai kiện, gắn nhãn kết quả phù hợp cấu hình: phần được hãng nhận đã giao đủ, phần C hủy trước nhận. Trạng thái thương mại của đơn phải dựa trên quyết định hủy dòng C, không tự suy chỉ từ số POD.

### 5.5. Vì sao chọn cách biểu diễn này?

1. **Kết luận theo cổng giúp giữ được vấn đề độc lập.** C cân đạt nhưng thiếu hồ sơ; B đủ hồ sơ nhưng chênh cân. Cách ghi này ngăn việc sửa một dữ kiện vô tình giải phóng toàn bộ kiện.
2. **Quyết định và bàn giao là hai sự việc khác nhau.** Cho A đủ điều kiện lúc 08:30 không gán trách nhiệm giữ A cho hãng trước `BG-A-01`. Tương tự, chấp nhận hồ sơ C không tạo một lần lấy hàng chưa xảy ra.
3. **Giữ số khai và số xử lý giúp giải thích lịch sử.** Đổi duy nhất 3,00 thành 3,65 trong một trường sẽ mất căn cứ phát sinh hồ sơ B và làm kết quả kiểm ban đầu trông không còn lý do tồn tại.
4. **Theo dõi từng nghĩa vụ tránh đóng sớm.** Hồ sơ kiểm nhận có thể hoàn tất, giao nhận có thể xong nhưng chênh nộp tiền còn mở. Người xử lý COD không cần sửa POD hoặc giảm tiền khách thực trả để cân sổ.
5. **Phạm vi có phiên bản tránh mẫu số giả.** Sau hủy C, báo cáo thực nhận và thực giao dựa trên hai kiện; báo cáo lịch sử kế hoạch vẫn cho thấy ba kiện. Không dùng báo cáo hiện tại để xóa việc C từng thiếu chứng từ.

## 6. Xử lý ngoại lệ mà không làm sai kết quả kiểm

### 6.1. Tệp bổ sung sai phạm vi

`TL-C-01` có tên giống tài liệu cần tìm nhưng nội dung tham chiếu `K-Q`. Kết quả là **không đáp ứng yêu cầu chứng từ của C**, không phải “chưa tải tệp”. Phải giữ được tệp đã nhận, lý do không chấp nhận, người kiểm, mốc phản hồi và yêu cầu thay thế. Giao diện nên cho người gửi sửa đúng lỗi thay vì tải đi tải lại cùng tệp.

Nếu một tệp hợp lệ cho nhiều kiện, phải có căn cứ xác định phạm vi đó; không mặc định một bản khai chung bao phủ mọi kiện chỉ vì cùng vận đơn. Nếu thiếu quyền xác định, giữ cổng chờ người có thẩm quyền, không tự gán.

### 6.2. Bản cân trùng hoặc đến muộn

Bản `W-B-01` đến lại lúc 10:20 là bản gửi lại cùng sự việc, không phải phép cân thứ ba. Hệ thống lưu dấu vết tiếp nhận lại và tham chiếu bản đã biết, nhưng không nhân số lần kiểm, không đổi bên giữ B và không khôi phục chặn cân đã được xử lý bởi quyết định sau đó.

Nếu cùng mã bản cân nhưng nội dung khối lượng thay đổi, đó là **xung đột dữ liệu**, không phải bản trùng vô hại. Giữ hai nội dung có nguồn, dừng việc tự chọn một bên và mở xác minh. Không áp quy tắc “bản đến cuối thắng”.

Một phép cân thật ở thời điểm mới phải có danh tính sự việc mới, căn cứ đo riêng và lý do cân lại. Nếu kiện đã được đóng lại, cơ sở bao bì đã đổi, không so hai số như hai phép đo cùng điều kiện rồi kết luận cân hỏng hoặc mất hàng.

### 6.3. Mất kết nối tại bàn giao

Tình huống chính đã cho thời điểm bàn giao được xác minh. Xét một **biến thể độc lập**, không cộng sự kiện này vào nhật ký chính: A được bàn giao ngoại tuyến 08:40, nhưng yêu cầu hủy đến máy chủ 08:45 khi máy chủ chưa biết A đã nhận giữ.

Hệ thống không được hứa “đã hủy trước nhận” chỉ vì chưa có bản ghi bàn giao trực tuyến. Phải đối chiếu nhân viên, bằng chứng và mốc phát sinh. Khi xác minh A đã bàn giao, yêu cầu hủy chuyển thành công việc chặn/đổi hướng theo điều kiện dịch vụ, không xóa bàn giao hoặc ghi người gửi vẫn giữ A để hợp thức hóa kết quả cũ. Nếu chưa đủ căn cứ thì ghi chờ xác minh với chủ việc, không kết luận mất hàng hoặc đã hoàn.

### 6.4. Sửa dữ kiện sau khi kiện đã giao

Nếu phát hiện người kiểm gắn sai chứng từ hoặc sai mã cân sau giao, mở hồ sơ sửa sai có phạm vi. Kết quả kiểm có thể phải được hiệu chỉnh và công việc theo sau có thể phải đánh giá lại, nhưng **POD, tiền thực thu và vị trí vật lý không tự bị đảo** bởi thao tác sửa phiếu. Bộ phận có quyền quyết định ảnh hưởng nghiệp vụ và tiền dựa trên bằng chứng thực tế.

Không tự giảm COD theo tỷ lệ khối lượng, không tạo khoản hoàn tiền khi chưa có quyết định và không sửa giờ phát sinh để làm kiện trông như đã đạt trước khi nhận.

## 7. Tiêu chí nghiệm thu cho bộ kết quả

Các tiêu chí sau là điều kiện quan sát được, không chỉ là yêu cầu “hệ thống xử lý chính xác”.

| Mã | Điều kiện đầu vào | Kết quả phải thấy |
| --- | --- | --- |
| AC-01 | A chênh đúng 0,10 kg và ngưỡng 0,10 kg | Cổng khối lượng đạt theo quy tắc nhỏ hơn hoặc bằng, không bị chặn do dùng nhầm dấu nhỏ hơn |
| AC-02 | B đủ chứng từ nhưng vượt ngưỡng cân | Mở `HS-KL-B`, không tự đổi sang đủ điều kiện nhận |
| AC-03 | C cân đạt nhưng thiếu `CT-C` | Cổng hồ sơ còn chờ; cân đạt không xóa chặn hồ sơ |
| AC-04 | Có chấp thuận nhận tách 08:30 nhưng chưa bàn giao | Không kiện nào tự chuyển thành hãng đang giữ chỉ từ quyết định kiểm |
| AC-05 | Chấp nhận B dùng 3,65 kg tại 09:15 | Giữ số khai 3,00, số cân, người duyệt, lý do và mốc hiệu lực; nhận giữ bắt đầu ở 09:20 |
| AC-06 | Tệp `CT-C` bên trong ghi `K-Q` | Báo sai phạm vi, giữ phiên bản bị từ chối; chưa giải phóng chứng từ C |
| AC-07 | C có hồ sơ đúng rồi hủy trước nhận | Hồ sơ bổ sung kết thúc đúng căn cứ; C không được đưa vào lịch lấy tiếp và không có nhận giữ giả |
| AC-08 | `W-B-01` gửi lại sau quyết định xử lý | Không nhân lần cân, không mở lại hồ sơ đã giải quyết nếu không có dữ kiện mới |
| AC-09 | `G-A-01` đến hai lần do mất mạng | Một kết quả giao, một khoản thu 300.000 đồng; giữ được dấu vết gửi lại |
| AC-10 | B lần đầu vắng, lần sau giao được | Hai lần giao riêng của B; không sửa mất kết quả lần đầu và không đếm bản gửi lại thành lần mới |
| AC-11 | D1 thực thu 750.000, quỹ nhận 740.000 | Mở chênh 10.000 đúng phạm vi kỳ; không cộng COD C chưa thu, không sửa POD |
| AC-12 | Xuất lại báo cáo tại 08:30 sau khi đã xử lý hết | Có thể giải thích kết quả theo căn cứ tại mốc cũ; không thay toàn bộ bằng kết quả hiện tại |

Khi nghiệm thu, kiểm cả **điều không được xảy ra**: không nhận C, không thu trùng A, không cộng cân C vào thực nhận, không biến kiểm đạt thành bàn giao và không đóng tiền do hai kiện đã giao.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
| --- | --- | --- |
| Ghi cả vận đơn “đạt” sau khi thấy một kiện đủ | A kéo theo B/C vượt cổng còn thiếu | Kết luận từng kiện/từng cổng; tổng hợp kèm phân bố và phạm vi |
| Có tệp đính kèm là chứng từ đạt | Nhận C dựa trên tài liệu của `K-Q` | Kiểm nội dung, đối tượng, nguồn, phiên bản và thẩm quyền chấp nhận |
| Lấy tổng chênh cân rồi áp một ngưỡng chung | Sai lệch kiện này có thể che sai lệch kiện khác | Tính chênh và ngưỡng của từng kiện trước khi tổng hợp |
| Sửa đè khối lượng khai cho khớp cân | Mất nguyên nhân mở hồ sơ, không giải thích được quyết định cũ | Giữ số khai, số đo và giá trị dùng để xử lý với căn cứ riêng |
| Phiếu kiểm đạt đồng nghĩa hãng đã giữ hàng | Gán sai trách nhiệm tại thời gian chờ bàn giao | Chỉ chuyển nhận giữ khi có xác nhận bàn giao đúng phạm vi |
| Bản đến cuối ghi đè trạng thái | Số cân cũ gửi lại có thể mở chặn hoặc lùi hành trình B | Xử lý theo danh tính, thứ tự nghiệp vụ và quan hệ quyết định; bản xung đột phải xác minh |
| Chia lại COD theo số kiện hoặc cân thực tế | Thu sai tiền khi nội dung và phân bổ đã chốt không đổi | Gắn COD với phần hàng/chính sách được phê duyệt; sửa tiền cần quyền và căn cứ |
| Hàng giao xong thì đóng tất cả hồ sơ | Chênh quỹ 10.000 bị mất chủ việc | Giữ riêng hồ sơ kiểm, giao, thu/nộp và chuyển trả; đóng từng nghĩa vụ theo bằng chứng |

## Bài thực hành

Mỗi bài sau có dữ kiện riêng, **không cộng vào tổng 750.000 đồng của tình huống chính**. Hãy lập đầu ra trước khi đối chiếu gợi ý.

### Bài 1 — Đúng biên cân nhưng sai chứng từ

Kiện `K-11` khai 4,00 kg, cân 4,20 kg cả bì; dữ kiện cân hợp lệ. Áp đúng công thức ngưỡng trong bài. Hồ sơ bắt buộc là phiếu nội dung và dòng xuất kho cùng tham chiếu `K-11`; phiếu nội dung đúng, dòng xuất kho lại tham chiếu `K-12`. Hàng vẫn do người gửi giữ, chưa có bàn giao. COD kế hoạch của `K-11` là 200.000 đồng.

**Đầu ra:** tính chênh/ngưỡng; lập dòng kết quả hai cổng; nêu quyết định nhận, chủ việc và dữ kiện phải bổ sung; cho biết có khoản COD thực thu nào được tạo không.


### Bài 2 — Hai phép cân không còn cùng cơ sở

Kiện `K-21` khai 5,00 kg cả bì. Lần đầu cân 5,40 kg lúc 09:00. Sau đó người gửi đóng thêm lớp bảo vệ được chấp thuận; lần cân 09:30 là 5,70 kg với bản ghi riêng. Khối lượng thêm của lớp bảo vệ chưa được xác nhận; nội dung hàng và COD 600.000 đồng được thông báo không đổi. Chưa có quyết định chấp nhận chênh, chưa bàn giao.

**Đầu ra:** lập bảng hai lần đo và phần chưa biết; xác định vì sao không thể lấy trung bình hoặc chỉ chọn số nhỏ hơn; nêu người cần duyệt và hai tiêu chí nghiệm thu về lịch sử/giải phóng cổng.


### Bài 3 — Mất mạng, nhận một phần và nộp thiếu

Vận đơn `VD-31` dự kiến hai kiện `K-31A` COD 250.000 đồng và `K-31B` COD 350.000 đồng, được phép nhận/giao tách. A đủ cổng, bàn giao ngoại tuyến lúc 10:00; bản bàn giao đến máy chủ 11:10. B thiếu tài liệu và ở người gửi. Yêu cầu hủy toàn vận đơn phát sinh 10:30, đến máy chủ ngay. Người có quyền xác minh các mốc trên lúc 11:20, chấp thuận hủy B nhưng không coi A là hủy trước nhận. A tiếp tục giao theo chỉ dẫn được duyệt, POD hợp lệ và thực thu 250.000 đồng; bản kết quả gửi lại một lần. Quỹ xác nhận nhận 240.000 đồng trong kỳ tương ứng.

**Đầu ra:** viết kết quả theo từng kiện tại 10:35 và sau xác minh 11:20; lập bảng tiền sau giao; nêu cách xử lý bản gửi lại và ba việc không được làm để “khớp” hồ sơ.


### Bài 4 — Rút căn cứ chứng từ sau nhận giữ

Dịch vụ nội địa giả định cho phép nhận tách và áp công thức ngưỡng như tình huống chính. Hai kiện văn phòng phẩm được kiểm tại kho người gửi: K-41A khai 2,00 kg, cân 2,08 kg cả bì, COD kế hoạch 220.000 đồng; K-41B khai 3,00 kg, cân 3,50 kg cả bì, COD 330.000 đồng. Cả hai số cân hợp lệ, nội dung hàng và phân bổ COD không thay đổi.

Nhật ký được máy chủ tiếp nhận ngay tại các mốc sau:

- 08:40: người kiểm chấp nhận bộ chứng từ của A và B, nhưng đã gắn nhầm tệp của B làm căn cứ cho A. Chưa ai biết sai sót này. Cổng cân B chưa được giải phóng do vượt ngưỡng, không có quyết định chấp nhận chênh.
- 09:00: nhân viên nhận bàn giao thực tế A theo quyết định đang có; B ở người gửi. Tại các mốc còn lại, A vẫn nằm ở khu giữ của hãng, chưa xuất tuyến, chưa giao khách hoặc thu tiền.
- 10:00: kiểm soát viên phát hiện tệp nhầm. Giám sát chấp thuận rút kết luận chứng từ cũ của A lúc 10:10, mở hồ sơ sửa sai và chặn xuất A chờ căn cứ đúng. Quyết định này không rút xác nhận bàn giao thực tế.
- 10:20: nhận tệp đúng cho A. Tới 10:40, người kiểm đối chiếu đủ phạm vi và giám sát chấp nhận căn cứ mới, cho giải phóng cổng chứng từ từ 10:40. B không có dữ kiện hay quyết định mới.
- 10:42: thiết bị gửi lại đúng bản cân A lúc đầu, cùng mã và nội dung; không có lần cân thực tế mới.

**Đầu ra:** lập bảng kết quả A/B tại 10:15 và 10:45, gồm hai cổng, bên giữ và công việc tiếp; tính khối lượng thực nhận cùng COD kế hoạch của phạm vi hãng đã nhận; nêu số tiền thực thu có thể ghi. Viết ba tiêu chí nghiệm thu cho sửa sai có lịch sử, giải phóng cổng đúng mốc và bản cân gửi lại. Các mã, quyền và chính sách là dữ liệu riêng của bài này, không cộng vào tình huống chính.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Cân đúng biên nhưng chứng từ sai phạm vi:** chênh 0,20 kg bằng 5% của 4,00 kg, nên cổng cân đạt. Chứng từ chưa đạt đúng phạm vi; yêu cầu sửa hoặc cung cấp căn cứ chứng minh phạm vi, không tự coi `K-12` là lỗi chính tả vô hại. Người gửi vẫn giữ hàng; chưa có thu khách. Không biến 200.000 đồng kế hoạch thành tiền đang thiếu quỹ.

| Cổng hoặc kết quả | Kết luận cho K-11 | Việc cần giao |
| --- | --- | --- |
| Khối lượng | Chênh 4,20 − 4,00 = 0,20 kg; ngưỡng max(0,10; 0,20) = 0,20 kg, đạt | Giữ phiếu cân hợp lệ đúng cơ sở |
| Chứng từ | Chưa đạt vì dòng xuất kho gắn K-12 | Đại diện người gửi bổ sung/sửa, người kiểm đối chiếu, người có quyền chấp nhận |
| Nhận giữ và tiền | Người gửi vẫn giữ; không có thực thu | Chưa nhận tiếp theo cấu hình; COD 200.000 chỉ là kế hoạch |

2. **Bài 2 — Bao bì thay đổi giữa hai lần đo:** ngưỡng ban đầu là 0,25 kg; cả hai số đều vượt ngưỡng khi so số khai, nhưng hai điều kiện bao bì khác nhau. Giữ hai lần đo cùng quan hệ đóng thêm, yêu cầu căn cứ về thay đổi và phương án dùng số nào cho công việc tiếp. Không suy 0,30 kg là đúng toàn bộ lớp bao bì khi chưa đo/xác nhận theo quy trình. Không tự đổi số lượng hàng hay COD. Chỉ giải phóng sau đủ quyết định của các vai trò có quyền; lịch sử phải cho thấy số khai, hai số đo và lý do chọn căn cứ.

| Mốc | Quan sát | So với khai 5,00 kg | Phần chưa được chứng minh |
| --- | --- | --- | --- |
| 09:00 | 5,40 kg, bao bì ban đầu | +0,40 kg > ngưỡng 0,25 kg | Nguyên nhân chênh so số khai |
| 09:30 | 5,70 kg, đã thêm lớp bảo vệ | +0,70 kg > ngưỡng 0,25 kg | Khối lượng lớp thêm và căn cứ dùng số mới |
| Quyết định tiếp | Chưa bàn giao, người gửi còn giữ | Không lấy trung bình 5,55 kg để làm giá trị đo thật | Chưa có chấp thuận giải phóng cổng |

Cần DD-S xác nhận dữ kiện thay đổi và GS-H duyệt cách xử lý theo thẩm quyền sau khi người kiểm lập đủ căn cứ. Hai tiêu chí nghiệm thu: (a) phiếu lưu được cả hai lần đo và liên kết với thao tác thêm bao bì, không ghi đè lần 09:00; (b) khi thiếu chấp thuận xử lý, cổng vẫn chờ và không sinh nhận giữ, dù màn hình đã hiển thị 5,70 kg. Số 600.000 đồng vẫn là COD kế hoạch vì chưa có giao/thu.

3. **Bài 3 — Hai mốc dữ liệu và một khoản thiếu nộp:** ở mốc dữ liệu 10:35 chưa được máy chủ xác minh A đã bàn giao, nên phải giữ kết luận chờ xác minh/khả năng chặn phù hợp, không hứa hủy trước nhận tất cả. Sau 11:20, A đã được hãng nhận giữ từ 10:00 theo căn cứ được chấp nhận, B hủy trước nhận và vẫn ở người gửi. Chỉ một khoản thực thu A 250.000 đồng, quỹ nhận 240.000 đồng, chênh 10.000 đồng; B chưa thu không tạo thiếu quỹ 350.000 đồng. Không xóa bàn giao A, không giảm tiền khách thực trả và không ghi bản gửi lại thành một lần giao mới. Quyết định chỉ dẫn tiếp với A phải được giữ, không suy từ việc đã nhận là mặc nhiên được bỏ qua yêu cầu hủy.

| Mốc hoặc phạm vi | A | B |
| --- | --- | --- |
| Kết luận hệ thống tại 10:35 | Chờ xác minh khả năng chặn; chưa đủ căn cứ trực tuyến để hứa hủy trước nhận | Thiếu tài liệu, người gửi giữ; yêu cầu hủy còn chờ quyết định |
| Sau xác minh 11:20 | Nhận giữ thực tế từ 10:00, tiếp tục theo chỉ dẫn đã duyệt | Hủy trước nhận được chấp thuận, không có nhận giữ |
| Sau giao và cùng kỳ nộp | Thực thu 250.000; quỹ 240.000; thiếu nộp 10.000 | Chưa thu; 350.000 không phải tiền quỹ bị thiếu |

Ba điều bị cấm là xóa bàn giao A, giảm thực thu cho khớp quỹ hoặc đếm bản gửi lại như lần giao/khoản thu mới. Chỉ ghi kết quả vận đơn hỗn hợp theo đúng phạm vi A/B, không dùng trạng thái của A để tuyên bố B đã giao.

4. **Bài 4 — Hiệu chỉnh cổng, không đảo hàng thật:** A chênh 0,08 kg với ngưỡng 0,10 kg nên cân đạt; B chênh 0,50 kg với ngưỡng 0,15 kg nên cổng cân vẫn chờ. Việc phát hiện tài liệu gắn nhầm phải sửa kết luận chứng từ A, không tạo ra một chuyến trả hàng chưa xảy ra.

| Mốc | Kiện | Cổng chứng từ | Cổng khối lượng | Bên giữ và bước tiếp |
| --- | --- | --- | --- | --- |
| 10:15 | A | Kết luận cũ bị rút 10:10, đang chờ hồ sơ đúng | Đạt, số 2,08 kg chưa bị bác | Hãng vẫn giữ A từ 09:00; chặn xuất, chủ hồ sơ sửa sai theo dõi bổ sung và kiểm |
| 10:15 | B | Hồ sơ đúng đã được chấp nhận, không bị ảnh hưởng bởi sửa A | Chờ xử lý +0,50 kg vượt 0,15 | Người gửi giữ; cần kiểm/xác nhận nguyên nhân và quyết định xử lý chênh của bên có quyền |
| 10:45 | A | Căn cứ mới được chấp nhận từ 10:40 | Đạt, bản gửi lại không phải cân mới | Hãng vẫn giữ; đủ điều kiện tiếp tục theo quyết định và kế hoạch hiệu lực, chưa được ghi đã xuất/giao |
| 10:45 | B | Vẫn đạt | Vẫn chờ vì không có căn cứ mới | Người gửi vẫn giữ; không được A kéo sang đạt hoặc thực nhận |

Ở cả hai mốc, phạm vi hãng thực nhận chỉ có A: **1 kiện, 2,08 kg**, COD kế hoạch tương ứng **220.000 đồng**. Tổng khai ban đầu là 5,00 kg và COD 550.000 đồng; không dùng các tổng đó để báo hàng đã nhận. **Thực thu là 0 đồng** theo nhật ký; chưa có khoản nộp hay chênh quỹ phát sinh. Không tính 330.000 đồng của B thành thiếu nộp, cũng không suy A đã được phép xuất ở 10:15 chỉ vì có bàn giao.

Ba tiêu chí nghiệm thu:

- **Sửa có lịch sử:** khi rút chấp nhận chứng từ A, vẫn truy được tệp nhầm, quyết định 08:40, lý do và người rút 10:10, tệp đúng, quyết định 10:40; xác nhận nhận giữ 09:00 không bị xóa hoặc đổi thành người gửi đang giữ.
- **Đúng mốc giải phóng:** nhận tệp lúc 10:20 chưa mở cổng. Chỉ quyết định chấp nhận 10:40 mới cho tiếp tục; báo cáo tại 10:15 vẫn thể hiện chặn xuất và chủ xử lý.
- **Không đếm lại:** bản cân gửi lại 10:42 chỉ thêm dấu vết tiếp nhận, không tạo kiện/lần cân thật mới, không làm mất chặn cân B hoặc sinh thu COD.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao kiện cân đạt nhưng thiếu chứng từ không được tự chuyển thành đủ điều kiện nhận?
2. Ở tình huống chính, A đủ điều kiện lúc 08:30. Bằng chứng nào làm hãng bắt đầu nhận giữ, và vì sao hai mốc này phải tách?
3. Khi chênh bằng đúng ngưỡng, dùng dấu so sánh nào? Vì sao không xét tổng chênh của mọi kiện bằng một ngưỡng?
4. C có chứng từ đúng lúc 10:05 nhưng bị hủy trước nhận lúc 10:10. Báo cáo cần giữ hai kết quả nào?
5. Vì sao bản cân B cũ đến sau quyết định xử lý không được tự mở lại chặn, và khi nào cần hồ sơ xác minh mới?
6. Hai kiện đã giao, khách trả 750.000 đồng, quỹ nhận 740.000 đồng. Có thể đóng toàn bộ dịch vụ hoặc giảm thực thu thành 740.000 không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Hai cổng có căn cứ khác nhau.** Cân chỉ giải quyết đối chiếu khối lượng theo cơ sở đã chốt; không chứng minh tài liệu đúng phần hàng. Cổng chứng từ cần bằng chứng và người chấp nhận riêng, nên vẫn phải giao người bổ sung/kiểm khi còn thiếu.
2. **Bàn giao BG-A-01 lúc 08:40.** Mốc 08:30 chỉ cho phép nhận tách A nếu phạm vi gửi còn hiệu lực. Xác nhận thực nhận 08:40 mới chứng minh hàng được bàn giao, giúp xác định bên giữ trong khoảng chờ mà không gán trách nhiệm sớm.
3. **Nhỏ hơn hoặc bằng.** Cấu hình cho chênh bằng ngưỡng đạt khi dữ kiện cân hợp lệ. Ngưỡng phụ thuộc từng kiện; gộp số có thể che một kiện vượt ngưỡng hoặc bù sai lệch dương/âm, nên phải xét riêng rồi mới tổng hợp.
4. **Chấp nhận hồ sơ và hủy phạm vi tương lai.** Hồ sơ đúng được kiểm xong là một kết quả; hủy trước nhận đã được chấp thuận là kết quả khác. Giữ cả mốc và phiên bản, để không điều phối lấy C nhưng vẫn truy được quá trình sửa tài liệu.
5. **Không có sự việc hay căn cứ mới.** Cùng mã và nội dung chỉ là gửi lại lần đo 08:26 đã biết, không phủ định quyết định 09:15. Nội dung khác dưới cùng mã hoặc một phép cân mới có bằng chứng mâu thuẫn mới cần xác minh có phạm vi, không dùng bản đến cuối để chọn tự động.
6. **Không.** Khách đã trả và quỹ đã nhận là hai sự việc; chênh 10.000 đồng còn chủ việc/điều kiện đóng riêng. Giữ thực thu 750.000, thực nộp 740.000 và hồ sơ xử lý, không sửa POD hay số khách đã trả; chưa có bằng chứng chuyển tiền chủ hàng để coi nghĩa vụ đó đã xong.

</details>

## Checklist nghiệm thu

- [ ] Phiếu xác định đúng đơn, vận đơn, mã kiện, lần kiểm và phiên bản phạm vi để không dùng một dòng tổng thay ba kết quả riêng.
- [ ] Mỗi phép cân có đơn vị kg, cơ sở cả bì, mã cân, người/nơi/thời điểm đo và căn cứ hợp lệ của đúng kiện.
- [ ] Chênh tuyệt đối và ngưỡng max(0,10 kg; 5% số khai) được tính riêng; trường hợp bằng ngưỡng được kiểm thử bằng A.
- [ ] Cổng chứng từ kiểm nội dung, phạm vi và phiên bản; tệp ghi K-Q không được dùng để giải phóng K-C chỉ vì tên tệp giống.
- [ ] Cổng chờ có hồ sơ, chủ việc, căn cứ còn thiếu và người có quyền quyết định; sửa một cổng không tự mở cổng khác.
- [ ] Nhận giữ chỉ bắt đầu từ bàn giao được chấp nhận; báo cáo 08:30 không gán A cho hãng trước 08:40.
- [ ] Hủy C trước nhận giữ không xóa hồ sơ kiểm, không tạo bàn giao/hoàn giả và không cộng khối lượng C vào 5,75 kg thực nhận.
- [ ] Bản cân và kết quả giao gửi lại không nhân lần kiểm, kiện, lần giao hay khoản thu; nội dung xung đột có nhánh xác minh.
- [ ] COD kế hoạch 900.000 ban đầu, 750.000 theo phần đã nhận, thực thu 750.000, quỹ 740.000 và chênh 10.000 được đối chiếu đúng phạm vi/kỳ.
- [ ] Hiệu chỉnh sau bàn giao giữ giá trị trước/sau, bằng chứng, người duyệt và mốc hiệu lực; không tự đảo hàng thật, POD hoặc tiền đã phát sinh.

## 8. Ghi nhớ khi trả kết quả kiểm tra

Phiếu kiểm không chỉ thông báo “có lỗi”; nó phải giúp người vận hành biết **lỗi ở đâu, ảnh hưởng kiện nào, ai đang giữ hàng, việc gì được tiếp tục và việc gì phải chờ ai quyết định**. Chứng từ, khối lượng, quyền nhận và bàn giao thực tế là các lớp liên quan nhưng không thay thế nhau.

Trong tình huống này, ba kiện đã được kiểm nhưng chỉ hai kiện vào mạng; khối lượng thực nhận dùng để xử lý là 5,75 kg, không phải tổng cân cả ba 7,30 kg. Hai kiện giao xong tạo thực thu 750.000 đồng, không phải COD kế hoạch ban đầu 900.000 đồng; tiền nộp 740.000 đồng để lại chênh 10.000 đồng. Những con số này có ý nghĩa vì luôn đi cùng phạm vi, mốc thời gian và bằng chứng.

## Tài liệu tham khảo

- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra các khái niệm thời điểm ghi nhận, điểm đọc và địa điểm nghiệp vụ khi thiết kế dấu vết kiểm nhận. Không lấy schema sự kiện làm quy tắc chấp nhận COD hay chứng từ giả định của bài.
- [UPS Việt Nam — Shipping Dimensions and Weight](https://www.ups.com/vn/en/support/shipping-support/shipping-dimensions-weight): đối chiếu sự khác nhau giữa khối lượng thực và khối lượng tính cước, đồng thời nhận biết điều kiện đo phụ thuộc dịch vụ. Bài không sử dụng hệ số, giới hạn hoặc cách làm tròn của UPS cho tình huống giả định.
- [DHL — Required export documents](https://www.dhl.com/discover/en-us/ship-with-dhl/export-with-dhl/required-export-documents): tham khảo việc chứng từ gắn với nội dung và phạm vi lô hàng trong một bối cảnh xuất khẩu cụ thể. Không suy yêu cầu xuất khẩu của tài liệu này thành nghĩa vụ pháp lý cho chuyến nội địa văn phòng phẩm trong bài.
