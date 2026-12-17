# Thực hành xử lý sai lệch giữa trạng thái trong kho và trạng thái của hãng giao hàng

> **Trọng tâm bài học:** Đối soát trạng thái kho với hãng giao hàng bằng chuỗi sự kiện, chứng từ bàn giao, POD và dòng COD ở đúng cấp kiện và lần giao. **Nguyên tắc cốt lõi:** Chỉ công nhận kết quả khi chứng cứ khớp đối tượng; dữ liệu đến muộn hoặc gửi lại không được tự làm lùi trạng thái, nhân đôi hàng hay tiền.

## Mục tiêu học tập

- Phân biệt lệch trạng thái do thời điểm đồng bộ, do thiếu sự kiện và do bằng chứng không hợp lệ.
- Xác định trạng thái được công nhận theo **từng kiện**, rồi mới tổng hợp lên đơn hàng; không dùng một lần giao thành công để đóng cả đơn nhiều kiện.
- Đối chiếu nhật ký quét mã, biên bản bàn giao, bằng chứng giao hàng và bảng kê COD để chỉ ra điều đã biết, điều còn tranh chấp và người cần xác minh.
- Viết yêu cầu và tiêu chí nghiệm thu cho quét trùng, sự kiện đến sai thứ tự, thiết bị mất kết nối, giao một phần và chênh lệch tiền thu hộ.

Một kiện đang hiện **Chờ bàn giao** trong hệ thống kho nhưng hãng giao hàng báo **Đã giao** chưa chắc là kiện còn nằm trong kho, cũng chưa chắc hãng báo sai. Có thể hàng đã ra khỏi kho nhưng sự kiện bàn giao chưa được ghi nhận; cũng có thể một bằng chứng giao hàng được gắn nhầm kiện. Việc đối soát phải làm rõ hàng đang do ai giữ, sự kiện nào thực sự xảy ra và khoản tiền nào đủ điều kiện ghi nhận, thay vì chỉ chọn một màn hình để tin.

Bài thực hành thuộc chương **Dữ liệu và tích hợp**, tập trung vào nghiệp vụ logistics: tiếp nhận đơn, xử lý tại kho, bàn giao, giao nhận và thu hộ. Kiến thức BA cơ bản đã có ở module BUSINESS_ANALYSIS; ở đây, người học trực tiếp lập kết quả đối soát, quy tắc chuyển trạng thái và tiêu chí nghiệm thu cho một tình huống cụ thể. Công nghệ chỉ được xem xét ở mức tác động đến khả năng kiểm soát hàng và tiền của kho, hãng giao hàng và bộ phận đối soát.

## 1. Bối cảnh và nguyên tắc xử lý

Tình huống sử dụng hàng hóa thông thường và dữ liệu giả lập. Mọi thao tác sửa sai đều là điều chỉnh được phân quyền, có chứng cứ và giữ lịch sử. Không xóa dấu vết, sửa chứng từ gốc hoặc thay đổi trạng thái để che chênh lệch.

### Không coi hai nhãn khác nhau là lỗi ngay lập tức

Hệ thống kho và hệ thống giao hàng thường mô tả hai góc nhìn khác nhau:

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Trạng thái xử lý tại kho | Kho đã làm xong bước nào? | Đã đóng gói, chờ bàn giao, đã bàn giao |
| Vị trí và quyền giữ hàng | Kiện đang ở đâu, do bên nào nhận giữ? | Trong khu xuất kho, trên tuyến, tại bưu cục giao |
| Kết quả giao khách | Khách đã nhận bao nhiêu kiện, vào lần giao nào? | Đã giao một kiện, một kiện giao chưa thành công |
| Nghĩa vụ thu hộ | Đã thu bao nhiêu, phải chuyển bao nhiêu, đã chuyển bao nhiêu? | Thu 600.000 đồng, chuyển thiếu 10.000 đồng so với số thuần đến hạn |
| Tình trạng dữ liệu | Thông tin nào đang chờ kiểm tra? | Chậm đồng bộ, trùng sự kiện, POD không khớp kiện |

Ví dụ, **Đã bàn giao khỏi kho** và **Đang giao** có thể cùng đúng. Ngược lại, **Đã giao cho khách** và một bằng chứng cho thấy kiện vẫn nằm tại bưu cục cần được điều tra. Trạng thái xử lý sai lệch là một lớp thông tin riêng, không thay thế lịch sử vận hành của kiện.

## 2. Phân biệt các đối tượng trước khi đối soát

| Đối tượng | Ý nghĩa trong bài | Không được suy ra |
|---|---|---|
| Đơn hàng | Cam kết giao một tập hàng cho khách; có thể được chia nhiều kiện | Một kiện đã giao không có nghĩa cả đơn đã hoàn thành |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán mã và bàn giao | Một lần quét kiện không chứng minh đã giao cho khách |
| Vận đơn | Hồ sơ vận chuyển của hãng; liên kết kiện với dịch vụ và hành trình | Mã vận đơn không tự thay thế mã đơn hoặc mã kiện |
| Lần giao | Một lần thực hiện giao khách, có kết quả và bằng chứng riêng | Hai sự kiện giao thất bại khác lần không phải bản ghi trùng |
| Sự kiện | Một ghi nhận xảy ra tại một thời điểm, có đối tượng và nguồn | Một sự kiện nhận muộn không nhất thiết là việc vừa xảy ra |
| Bảng kê COD | Danh sách khoản thu hộ và khoản phải thanh toán giữa các bên | Một dòng trên bảng kê không tự chứng minh khách đã nhận hàng và trả tiền |

Trong thực tế có mô hình một vận đơn nhiều kiện hoặc đổi vận đơn khi chuyển hãng. Bài này **quy ước một kiện tương ứng một vận đơn**, không đổi mã giữa hành trình. Khi áp dụng ở doanh nghiệp khác, phải xác nhận quan hệ thực tế, không mặc định dùng quy ước của bài.

Tối thiểu, một kết quả đối soát cần truy ngược được:

```mermaid
flowchart TD
    O["Đơn hàng"] --> P["Kiện hàng"]
    P --> W["Vận đơn theo quy ước bài"]
    W --> A["Lần giao khi có phát sinh"]
    P --> E["Nhật ký quét mã và bàn giao"]
    A --> D["POD và biên nhận thu hộ"]
    E --> V["Kiểm tra đối tượng, bằng chứng và hai mốc giờ"]
    D --> V
    V --> Q{"Đủ căn cứ công nhận?"}
    Q -->|Có| S["Kết quả theo kiện và bên giữ hàng"]
    Q -->|Chưa| H["Treo sai lệch và giao người xác minh"]
    S --> C["Đối chiếu COD, phí duyệt và chuyển tiền"]
    C --> R["Tổng hợp đơn và hồ sơ điều chỉnh có kiểm soát"]
    H --> R
```

Sơ đồ thể hiện quan hệ đối chiếu nghiệp vụ, không yêu cầu mọi sự kiện kho phải có mã lần giao. Nhánh treo vẫn được lưu và theo dõi, nhưng không được dùng như một kết quả giao hay khoản thu đã xác nhận.

## 3. Hồ sơ tình huống và dữ liệu đầu vào

Toàn bộ dữ liệu dưới đây là **giả lập riêng cho bài học**, không phải hồ sơ giao dịch thực. Ngày vận hành là **15/04/20XX**, tất cả giờ cùng múi giờ **UTC+07:00**. Chốt đối soát vận hành lúc **16:00**; chốt kiểm tra thanh toán lúc **18:00** cùng ngày. Những số tiền ghi trong bảng đều là đồng Việt Nam.

### 3.1. Thỏa thuận vận hành đã được xác nhận

1. Đơn `DH-101` có hai kiện. Khách đồng ý nhận từng phần, có thể nhận kiện A trước kiện B.
2. Tiền COD được phân bổ cố định theo từng kiện trước khi xuất kho. Không thu toàn bộ COD của đơn khi chỉ giao một kiện.
3. Một kiện chỉ được công nhận **Giao thành công** khi có kết quả giao hợp lệ, đúng kiện, đúng vận đơn, đúng lần giao và bằng chứng giao phù hợp. Với kiện COD trong bài, còn phải có biên nhận số tiền đã thu khớp nghĩa vụ của kiện.
4. Nếu hàng đã bàn giao thực tế nhưng hệ thống kho còn thiếu ghi nhận, không thực hiện thêm một lần xuất hàng vật lý. Điều chỉnh thiếu sự kiện phải đi theo quy trình được phân quyền và giữ liên kết với chứng từ bàn giao gốc.
5. Hãng phải chuyển khoản thuần của các dòng đủ điều kiện trong ngày trước 18:00. Không có dư đầu kỳ, khoản chuyển bù hoặc khoản khác ngoài các dữ kiện trong bài.
6. Phí được phép khấu trừ ở dòng COD của kiện A là 10.000 đồng. Kiện B chưa có phí được chấp thuận trong hồ sơ này.
7. Các bản ghi có bằng chứng gắn nhầm đối tượng phải được treo để xác minh; không dùng chúng để tự động đóng đơn hoặc ghi nhận công nợ thu hộ đã xác nhận.

Đây là quy ước để giải bài, không phải quy định mặc định của mọi hãng hoặc mọi hợp đồng logistics.

### 3.2. Danh mục đơn, kiện và vận đơn

| Đơn | Kiện | Vận đơn | COD phải thu khi giao kiện | Lần giao trong ngày |
|---|---|---|---:|---|
| DH-101 | K-A | VD-A | 600.000 | LG-A-01 |
| DH-101 | K-B | VD-B | 400.000 | LG-B-01 |
| **Tổng đơn** | **2 kiện** | **2 vận đơn** | **1.000.000** | Không phải mã lần giao chung |

`LG-A-01` và `LG-B-01` là hai lần giao độc lập. Mã lần giao không được gán vào mọi sự kiện kho hoặc sự kiện trung chuyển; chỉ các sự kiện liên quan đến lần giao mới cần liên kết này.

### 3.3. Trạng thái đang hiển thị lúc 16:00

| Kiện | Màn hình hệ thống kho | Màn hình tổng hợp của hãng | Vấn đề cần giải thích |
|---|---|---|---|
| K-A | Chờ bàn giao | Đã giao | Thiếu bước bàn giao ở kho hay hãng cập nhật sai? |
| K-B | Đã bàn giao | Đã giao | Có đủ bằng chứng khách nhận kiện B hay không? |

Không có phép kiểm kê mới tại 16:00. Vì vậy, không được viết rằng đã kiểm kê toàn kho và xác nhận số tồn. Phải tách thông tin trên màn hình khỏi chứng cứ nhận giữ hàng có sẵn.

### 3.4. Chứng từ bàn giao và bằng chứng vận hành

| Mã bằng chứng | Nội dung đã có trong hồ sơ | Giới hạn sử dụng |
|---|---|---|
| BG-01 | Biên bản bàn giao lúc 08:35, có mã K-A/VD-A và K-B/VD-B, số lượng 2 kiện, kho và hãng cùng xác nhận nhận đủ | Chứng minh hãng nhận giữ hai kiện; không chứng minh giao khách |
| POD-A-01 | Bằng chứng giao lúc 11:20 cho LG-A-01, mã K-A/VD-A khớp, người nhận xác nhận theo quy trình đã thỏa thuận | Chỉ áp dụng kiện A và lần giao này |
| TH-A-01 | Biên nhận thu hộ 600.000 đồng, liên kết POD-A-01, K-A/VD-A và LG-A-01 | Chứng minh khoản thu của A, không phải khoản thu của cả đơn |
| LG-B-FAIL-01 | Nhật ký giao LG-B-01 lúc 11:40: không liên hệ được người nhận, chưa bàn giao hàng, chưa thu tiền | Chứng minh kết quả của lần giao B này, không phải yêu cầu hoàn về người gửi |
| POD-B-X | Tệp đính kèm sự kiện “Đã giao” của VD-B; mã kiện thể hiện trên bằng chứng không khớp K-B, chưa có biên nhận COD liên kết hợp lệ cho B | Không đủ điều kiện công nhận giao B; cần hãng xác minh liên kết bị sai |
| DEPOT-B-01 | Nhật ký quét nhập điểm khai thác giao lúc 15:00, mã K-B/VD-B khớp, có mã điểm và người nhận giữ theo quyền được cấp | Xác nhận B về bưu cục giao, không phải nhập lại kho người gửi |

Bài chỉ cung cấp kết quả kiểm tra cần thiết của POD-B-X. Không cần xem hay sao chép thông tin của người nhận không liên quan. Khi xử lý thực tế, giới hạn quyền truy cập và che dữ liệu cá nhân không cần cho đối soát.

### 3.5. Nhật ký sự kiện nhận được

`Thời điểm xảy ra` là thời điểm nghiệp vụ trên nguồn; `Thời điểm nhận` là lúc nền tảng đối soát nhận bản ghi. ID sự kiện chỉ duy nhất trong phạm vi nguồn hãng đang xét. Các dòng trùng ID bên dưới được xác nhận có cùng nội dung nghiệp vụ, không phải nội dung sửa đổi.

| ID nguồn | Kiện / vận đơn | Sự kiện | Xảy ra | Nhận | Lần giao / bằng chứng |
|---|---|---|---|---|---|
| E-A-01 | K-A / VD-A | Hãng đã nhận kiện | 08:40 | 14:00 | Khớp BG-01 |
| E-A-02 | K-A / VD-A | Đưa đi giao | 09:10 | 13:05 | Liên kết LG-A-01 |
| E-A-03 | K-A / VD-A | Giao thành công | 11:20 | 11:22 | LG-A-01, POD-A-01, TH-A-01 |
| E-A-03 | K-A / VD-A | Giao thành công, gửi lại | 11:20 | 11:25 | Cùng nội dung và bằng chứng dòng trên |
| E-B-01 | K-B / VD-B | Hãng đã nhận kiện | 08:41 | 08:42 | Khớp BG-01 |
| E-B-02 | K-B / VD-B | Đưa đi giao | 09:15 | 09:16 | Liên kết LG-B-01 |
| E-B-03 | K-B / VD-B | Giao chưa thành công | 11:40 | 11:42 | LG-B-01, LG-B-FAIL-01 |
| E-B-04 | K-B / VD-B | Giao thành công | 11:45 | 11:46 | Gắn LG-B-01 và POD-B-X, không có biên nhận COD hợp lệ |
| E-B-05 | K-B / VD-B | Nhập lại bưu cục giao | 15:00 | 15:05 | DEPOT-B-01 |

Thông tin bổ sung từ vận hành: thiết bị/phân hệ truyền sự kiện của tuyến A bị gián đoạn đồng bộ. Hai sự kiện đầu của A được gửi lại sau khi kết nối phục hồi. Đây là giải thích đã được cung cấp cho bài, không có nghĩa mọi sự kiện nhận muộn đều chắc chắn do mất kết nối.

Màn hình tổng hợp hãng của B vẫn ghi “Đã giao” dù đã có E-B-05. Hồ sơ chưa xác nhận nguyên nhân của mâu thuẫn này. Không tự kết luận chắc chắn rằng lỗi do bộ nhớ đệm, nhân viên hay một thành phần phần mềm cụ thể.

### 3.6. Bảng kê COD và chuyển khoản tại 18:00

Bảng kê `BK-COD-01` có hai dòng; chỉ giao dịch `CK-01` đã được ngân hàng xác nhận nhận tiền. Tham chiếu chuyển khoản `CK-01` chỉ rõ dòng D01, nên có thể phân bổ 580.000 đồng cho A. Không tự phân bổ khoản này cho B.

| Dòng | Kiện | Thu hộ gộp hãng kê | Phí hãng khấu trừ | Thuần hãng kê phải chuyển | Đã nhận có tham chiếu khớp |
|---|---|---:|---:|---:|---:|
| D01 | K-A | 600.000 | 10.000 | 590.000 | 580.000, CK-01 |
| D02 | K-B | 400.000 | 0 | 400.000 | 0 |
| **Tổng** | | **1.000.000** | **10.000** | **990.000** | **580.000** |

Dòng D02 chỉ là điều hãng kê. Nó đang mâu thuẫn với bằng chứng giao và thu tiền của B. Không được chuyển từ “hãng kê có thu” sang “khách đã trả” nếu chưa có bằng chứng hợp lệ theo quy ước của bài.

## 4. Yêu cầu hồ sơ cho sản phẩm mẫu

Các đầu ra dưới đây xác định phạm vi của hồ sơ mẫu DH-101 ở mục 6. Phần Bài thực hành phía sau dùng các bộ dữ liệu độc lập để tự giải và có đáp án thu gọn riêng.

### Đầu ra A: Lập bảng đối soát vận hành

Với mỗi kiện, ghi rõ:

- Trạng thái kho đang báo và trạng thái hãng đang báo.
- Trạng thái nghiệp vụ có thể công nhận lúc 16:00.
- Bên giữ hàng theo chứng cứ gần nhất, mức chắc chắn và nguồn chứng cứ.
- Sự kiện được dùng, sự kiện trùng và sự kiện phải treo.
- Tác động đến đơn DH-101, hàng trong kho và COD.

Không điền “khớp” hoặc “không khớp” mà không giải thích vì sao. Nếu có chi tiết chưa đủ căn cứ, dùng “chưa xác nhận” và nêu bằng chứng cần bổ sung.

### Đầu ra B: Lập danh sách sai lệch và hành động

Lập tối thiểu các trường: mã sai lệch, đối tượng, mô tả, bằng chứng, rủi ro vận hành, hành động, người chịu trách nhiệm, điều kiện đóng. Phân biệt:

1. Khôi phục sự kiện thiếu ở kho.
2. Xử lý bản gửi lại không được tính hai lần.
3. Nhận sự kiện cũ sau một trạng thái mới.
4. Xác minh POD gắn nhầm và kết quả giao B.
5. Đối soát khoản chuyển tiền A và dòng COD B đang tranh chấp.

### Đầu ra C: Tính COD đúng bản chất

Trả lời riêng từng câu, có công thức:

- Bao nhiêu tiền COD đã có đủ bằng chứng thu?
- Khoản thuần đã đến hạn phải chuyển của phần đủ căn cứ là bao nhiêu?
- Đã nhận bao nhiêu và chênh bao nhiêu?
- Khoản 400.000 đồng trên D02 nên phân loại thế nào?
- Vì sao không thể kết luận “thất thoát COD 410.000 đồng” từ chênh tổng bảng kê?

### Đầu ra D: Đề xuất quy tắc và tiêu chí nghiệm thu

Viết ít nhất sáu tiêu chí bao phủ: giao một phần, trùng sự kiện, sai thứ tự, mất kết nối, POD sai đối tượng và chênh chuyển tiền. Mỗi tiêu chí phải nêu được dữ liệu trước xử lý, sự kiện nhận vào và kết quả quan sát được ở đúng cấp đơn/kiện/lần giao/COD.

Sản phẩm mẫu là một bộ hồ sơ có thể dùng để trao đổi với kho, hãng và kế toán, không chỉ là sơ đồ luồng.

## 5. Cách tiếp cận đối soát trên nghiệp vụ

### 5.1. Khóa phạm vi và mốc chốt

Chốt tập đối tượng DH-101, K-A, K-B, VD-A, VD-B và mốc 16:00/18:00. Giữ bản chụp dữ liệu nguồn có thời điểm trích xuất để các bên nói về cùng một tập thông tin.

Nếu đối soát một ngày chưa chốt, dòng nhận sau có thể làm thay đổi kết luận. Cần phân biệt kết quả tạm thời với kết quả đã xác nhận. Khi mới chỉ có màn hình khác nhau, mở sai lệch để kiểm tra chứ chưa ghi thất thoát hàng hoặc tiền.

### 5.2. Kiểm tra nhận diện trước khi xét trạng thái

Đối chiếu liên kết đơn, kiện, vận đơn và lần giao. Một sự kiện đúng tên trạng thái nhưng gắn nhầm mã kiện vẫn không dùng được để đóng kiện đó.

Đối với POD, kiểm tra những thuộc tính liên quan trực tiếp: mã kiện/vận đơn, thời điểm, lần giao, loại bằng chứng, kết quả giao và khoản thu kèm theo nếu quy trình yêu cầu. Không cần thu thập thêm dữ liệu cá nhân để làm báo cáo sai lệch.

### 5.3. Ghép lịch sử, không ghi đè theo thứ tự nhận

Có hai trục thời gian:

- **Xảy ra:** dùng để hiểu trình tự thực hiện ngoài hiện trường, sau khi kiểm tra độ tin cậy của đồng hồ và nguồn.
- **Nhận:** dùng để theo dõi độ trễ đồng bộ, phát hiện mất kết nối và kiểm tra việc tiếp nhận.

E-A-01 nhận lúc 14:00 không có nghĩa hãng chỉ vừa nhận hàng lúc 14:00. Nó nói rằng bản ghi về hành vi lúc 08:40 đến muộn. Hệ thống phải bổ sung lịch sử phù hợp, không kéo A từ Giao thành công về Hãng đã nhận kiện.

Tuy vậy, cũng không chỉ sắp xếp theo giờ xảy ra rồi chọn dòng cuối cùng. Trước khi chấp nhận chuyển trạng thái, còn phải xét đối tượng, tính hợp lệ của bằng chứng và quy tắc của luồng. Giờ nguồn sai hoặc một POD gắn nhầm không trở thành đúng chỉ vì thời gian lớn hơn.

### 5.4. Tách lưu vết tiếp nhận khỏi tác động nghiệp vụ

Với hai dòng E-A-03:

- Có thể giữ hai lần tiếp nhận để biết nguồn đã gửi lại.
- Chỉ công nhận một sự kiện giao, một kết quả của LG-A-01 và một khoản thu 600.000 đồng.
- Không sinh lần giao thứ hai, không tăng số kiện giao, không cộng thêm tiền COD.

Khóa chống trùng cần bao gồm phạm vi nguồn và ID sự kiện, không dùng riêng mã vận đơn. Nếu cùng ID nhưng nội dung khác nhau, đó không còn là bản gửi lại giống hệt: phải mở xung đột nội dung, không âm thầm bỏ qua hoặc ghi đè. Nếu nguồn không có ID đáng tin, cần thống nhất nhận diện nghiệp vụ trước khi tự động gộp; không gộp các lần giao khác nhau chỉ vì chúng cùng trạng thái.

### 5.5. Đặt nguồn làm căn cứ theo từng loại sự thật

Không có quy tắc “luôn tin WMS” hay “luôn tin hãng”. Với hồ sơ này:

| Loại sự thật | Căn cứ chính cần kiểm tra | Không đủ nếu đứng một mình |
|---|---|---|
| Kho đã bàn giao | BG-01, đúng kiện, số lượng và hai bên xác nhận | Nhãn “Đang giao” không có liên kết hàng |
| Khách nhận hàng | Sự kiện giao + POD hợp lệ, đúng đối tượng | Màn hình tổng hợp ghi “Đã giao” |
| Tiền đã thu từ khách | Biên nhận thu hộ liên kết lần giao, đối chiếu nghĩa vụ COD | Số COD dự kiến của đơn |
| Tiền đã về tài khoản | Giao dịch nhận tiền và tham chiếu đối soát | Trạng thái “Đã thanh toán” trên bảng kê |
| Hàng trở về bưu cục | Sự kiện nhập điểm khai thác và bên nhận giữ | Mã “giao thất bại” không có thông tin nơi giữ |

Hồ sơ BG-01 và E-A-01 đủ để xác định A đã được hãng nhận, dù màn hình kho thiếu bước. Hồ sơ của B đủ cho thấy POD-B-X không đủ điều kiện dùng cho B, nhưng không đủ để biết vì sao hãng đã gắn sai. Kết luận sai lệch và kết luận nguyên nhân là hai việc khác nhau.

### 5.6. Điều chỉnh có kiểm soát, không “sửa cho hai bên giống nhau”

Quy trình điều chỉnh nên nêu rõ người đề nghị, người kiểm tra chứng cứ, người có quyền thực hiện và người xác nhận kết quả. Lưu trạng thái trước/sau, lý do, tham chiếu chứng cứ và thời điểm xử lý thực tế.

Nếu bổ sung sự kiện bàn giao thiếu, ghi rõ thời điểm nghiệp vụ 08:35 và thời điểm điều chỉnh sau đó. Không làm cho lịch sử trông như bản ghi đã tồn tại từ đầu. Nếu kho đã trừ lượng ra kho bởi giao dịch khác, không trừ thêm lần nữa. Nếu chưa ghi nhận, bổ sung qua nghiệp vụ điều chỉnh được kiểm soát, không chỉ đổi chữ trên màn hình.

Việc yêu cầu hãng sửa POD hoặc bảng kê chỉ được thực hiện theo kênh và quyền đã được doanh nghiệp cho phép. Trong bài, người học lập hồ sơ đề nghị và điều kiện xử lý; không tự thay chứng từ của hãng.

## 6. Sản phẩm mẫu — Hồ sơ đối soát hoàn chỉnh DH-101

### 6.1. Kết luận theo từng kiện và đơn

| Đối tượng | Kết luận tại mốc chốt | Giải thích và hành động |
|---|---|---|
| K-A | Đã giao thành công cho khách lúc 11:20; COD đã thu đủ 600.000 | POD-A-01 và TH-A-01 hợp lệ; E-A-03 chỉ tính một lần. Màn hình kho thiếu ghi nhận bàn giao cần được khôi phục theo BG-01 |
| K-B | Theo bằng chứng hợp lệ gần nhất: đang tại bưu cục giao từ 15:00; chưa công nhận giao thành công | E-B-03 ghi lần giao chưa thành công; DEPOT-B-01 xác nhận hãng nhận giữ lại. E-B-04 đang treo vì POD sai đối tượng và chưa có biên nhận COD hợp lệ |
| DH-101 | Giao một phần: 1/2 kiện đã giao, 1/2 kiện chưa giao; có sai lệch B đang xử lý | Khách cho phép giao một phần. Không được đóng đơn hoàn tất hoặc coi 1.000.000 là COD đã thu |

K-A đã được chuyển từ kho sang hãng theo BG-01 và sau đó được giao cho khách. K-B đang thuộc trách nhiệm nhận giữ của hãng tại bưu cục giao theo DEPOT-B-01. Không đưa K-B vào tồn kho người gửi, vì chưa có bằng chứng vận chuyển hoàn về và nhập lại kho đó.

“Chưa công nhận giao thành công” không đồng nghĩa tự động hoàn hàng, hủy đơn hoặc kết luận mất hàng. Chưa có yêu cầu khách hủy hay chỉ thị hoàn về người gửi trong dữ liệu. Việc giao lại cần điều phối theo chính sách và xác nhận phù hợp, không tự tạo một lần giao đã xảy ra.

### 6.2. Phân loại từng sự kiện trọng yếu

| Sự kiện | Cách xử lý | Tác động |
|---|---|---|
| E-A-01 và E-A-02 đến muộn | Nhận vào lịch sử theo giờ nghiệp vụ, đánh dấu độ trễ | Bổ sung diễn biến A; không làm lùi Giao thành công |
| E-A-03 lần đầu | Công nhận sau kiểm tra bằng chứng | Một lần giao thành công, một khoản thu 600.000 |
| E-A-03 gửi lại | Lưu dấu tiếp nhận lại, không tác động nghiệp vụ lần hai | Không nhân đôi COD, số kiện hay lần giao |
| E-B-03 | Công nhận kết quả LG-B-01 chưa thành công | Chưa giao hàng, chưa ghi nhận COD của B |
| E-B-04 | Treo sự kiện đối với mục đích đóng giao và ghi nhận COD | Mở sai lệch POD; giữ nguyên bản gốc và lý do chưa chấp nhận |
| E-B-05 | Công nhận việc nhập lại bưu cục giao theo bằng chứng hợp lệ | Xác định nơi giữ B gần nhất; không phải nhập hoàn về kho người gửi |

Không lấy E-B-04 làm trạng thái đích chỉ vì nó là một nhãn “thành công”. Cũng không xóa E-B-04 ra khỏi hồ sơ: đây chính là dữ liệu cần hãng giải thích và điều chỉnh theo thẩm quyền.

### 6.3. Danh sách sai lệch tham khảo

| Mã | Sai lệch | Rủi ro nếu bỏ qua | Chủ trì và hành động | Điều kiện đóng |
|---|---|---|---|---|
| SL-01 | Kho vẫn báo K-A chờ bàn giao | Điều phối tìm hàng hoặc xuất bù dù khách đã nhận | Vận hành kho kiểm tra sổ xuất, BG-01; người được phân quyền bổ sung giao dịch thiếu, tránh trừ hàng hai lần | Có giao dịch khôi phục liên kết BG-01, kiểm tra tác động số lượng và màn hình sau xử lý, lịch sử còn nguyên |
| SL-02 | E-A-03 nhận hai lần | Cộng đôi số giao hoặc tiền thu | Nhóm phụ trách tích hợp và đối soát xác nhận chỉ một tác động nghiệp vụ | Lưu được hai lần nhận nhưng chỉ một kết quả giao và một khoản thu |
| SL-03 | E-A-01/E-A-02 đến muộn sau khi A đã giao | Trạng thái tụt lùi, giao việc lặp | Vận hành tuyến xác nhận mất kết nối; nhóm tích hợp khôi phục lịch sử và kiểm tra hàng đợi còn thiếu | Đủ lịch sử liên quan, A vẫn Đã giao, không phát sinh lệnh giao lại |
| SL-04 | Hãng báo B đã giao nhưng POD không khớp | Đóng sai đơn, ngừng chăm sóc, ghi sai COD | Điều phối giao nhận làm đầu mối xác minh với hãng theo quyền; bộ phận phụ trách dữ liệu ghi nhận kết quả đối soát | Có kết luận liên kết POD/sự kiện, trạng thái nội bộ và phản hồi hãng được đối chiếu; không còn chứng cứ mâu thuẫn chưa xử lý |
| SL-05 | D01 chuyển thiếu so với khoản thuần đến hạn | Bỏ sót khoản cần thu hoặc khấu trừ trùng | Kế toán đối soát D01, CK-01 và phí 10.000 đã duyệt | Có khoản bù được xác nhận hoặc điều chỉnh nghĩa vụ được phê duyệt, chênh còn lại bằng 0 |
| SL-06 | D02 kê thu 400.000 nhưng thiếu chứng cứ | Ghi nhận khoản phải thu chưa đủ căn cứ | Kế toán phối hợp điều phối treo dòng kê, yêu cầu xác minh qua kênh được phép | Dòng bị rút/sửa theo kết luận được chấp thuận, hoặc có chứng cứ mới hợp lệ và được rà soát lại cùng kết quả giao B |

Tên người cụ thể và thời hạn xử lý cần được doanh nghiệp gán trước khi đưa quy trình vào vận hành. Không có dữ kiện để tuyên bố SL-01 hoặc SL-04 đã được sửa xong. Bài thực hành mới đưa ra kết luận đối soát và phương án khắc phục.

### 6.4. Kết quả COD và kiểm tra số học

**Phần đã có đủ bằng chứng thu:**

```text
COD đã xác nhận thu của A                 = 600.000
COD đã xác nhận thu của B                 =       0
Tổng COD đã xác nhận thu                  = 600.000

Khoản thuần đến hạn của A
  = COD đã xác nhận thu - phí được duyệt
  = 600.000 - 10.000                      = 590.000

Đã nhận, khớp D01 qua CK-01               = 580.000
Chênh cần làm rõ/bù của A
  = 590.000 - 580.000                     =  10.000
```

**Phần chưa đủ chứng cứ:** D02 kê 400.000 đồng là **khoản kê thu hộ đang tranh chấp**, chưa phải khoản thu từ khách đã xác nhận. Nghĩa vụ COD của B vẫn còn 400.000 đồng nếu sau này giao thành công theo điều kiện của đơn; không cộng khoản này vào tiền đã thu ngày hiện tại.

**Chênh lệch tổng bảng kê:**

```text
Tổng thuần hãng kê - tổng đã nhận
  = 990.000 - 580.000                     = 410.000

Trong đó, theo dữ kiện của bài:
  10.000: thiếu so với khoản thuần có căn cứ của A
 400.000: dòng kê B treo vì chưa đủ chứng cứ thu/giao
```

410.000 đồng là chênh so với **bảng kê của hãng**, không phải số tiền đã xác nhận thất thoát. Khoản phí 10.000 đã duyệt đã được trừ khi tính 590.000, nên không được trừ lại để làm mất chênh 10.000 còn lại. Cũng không gọi toàn bộ 420.000 chênh giữa 1.000.000 và 580.000 là “tiền chưa nộp”: phép trừ đó đang trộn COD chưa chứng minh đã thu, phí hợp lệ và khoản chuyển thiếu.

Không cộng “COD B chưa thu 400.000” với “D02 tranh chấp 400.000” thành một rủi ro 800.000. Hai con số nói về cùng một nghĩa vụ ở hai góc nhìn, chưa phải hai khoản độc lập.

### 6.5. Vì sao chọn thiết kế hồ sơ này?

1. **Tách các lớp trạng thái:** Giữ riêng nơi giữ hàng, kết quả giao và tình trạng đối soát để B vừa có thể ở bưu cục vừa đang tranh chấp POD. Nếu chỉ giữ một nhãn, điều phối dễ bỏ quên kiện hoặc kho nhận nhầm hàng hoàn.
2. **Quyết định theo chứng cứ ở cấp kiện:** BG-01 giải thích bước bàn giao thiếu của A; POD-A-01 và TH-A-01 chứng minh giao và thu riêng A. Thiết kế này cho phép đơn giao một phần mà không đóng B hoặc thu hộ cả đơn.
3. **Tách nghĩa vụ với dòng tiền:** D01 được tính từ thu đã xác nhận, phí duyệt và CK-01 có tham chiếu; D02 bị treo riêng. Vì vậy 10.000 đồng thiếu có căn cứ không bị che trong 400.000 đồng chưa xác minh.
4. **Giữ lịch sử thay vì ghi đè:** Hai lần nhận E-A-03 chỉ có một tác động; E-A-01 đến muộn chỉ bổ sung hành trình. Ngoại lệ POD-B-X phải mở hồ sơ xác minh, không sửa chứng từ gốc; chỉ đóng SL-04 khi kết luận và bằng chứng liên quan đã được đối chiếu theo quyền.

Hồ sơ mẫu đi từ dữ liệu mục 3 qua phương pháp mục 5 đến bảng kết luận, phân loại sự kiện, danh sách sai lệch và phép tính ở mục 6; các quy tắc và tiêu chí quan sát ở mục 7–8 là đầu ra thiết kế đi kèm. Đây là kết quả phân tích, chưa phải xác nhận rằng hãng đã sửa dữ liệu hoặc đã chuyển bù tiền.

## 7. Quy tắc nghiệp vụ đề xuất từ tình huống

### 7.1. Quy tắc chuyển trạng thái

| Điều kiện | Quyết định nghiệp vụ | Việc không được làm |
|---|---|---|
| Có bàn giao đúng kiện, đủ xác nhận, kho thiếu bước | Mở điều chỉnh giao dịch thiếu; thể hiện hãng đã nhận giữ theo chứng cứ | Xuất thêm hàng hoặc trừ kho lại mà không kiểm tra giao dịch cũ |
| Sự kiện hợp lệ đến muộn, mô tả bước trước trạng thái hiện tại | Bổ sung lịch sử; giữ trạng thái hiện tại nếu không có căn cứ điều chỉnh hợp lệ khác | Đổi trạng thái chỉ vì bản tin vừa nhận sau cùng |
| Cùng nguồn + ID, nội dung nghiệp vụ giống nhau | Chỉ một tác động; tiếp nhận lại có thể được lưu vết | Cộng lại COD, số kiện hoặc số lần giao |
| Cùng nguồn + ID nhưng nội dung khác | Mở xung đột dữ liệu và giữ các phiên bản để xác minh | Coi là bản trùng vô hại hoặc âm thầm lấy nội dung mới |
| POD không khớp kiện hoặc lần giao | Chưa công nhận sự kiện đóng giao; đánh dấu tranh chấp | Sửa mã trên chứng từ gốc cho khớp hoặc đóng đơn dựa vào nhãn |
| Một kiện trong đơn nhiều kiện giao thành công | Cập nhật kiện đó; tổng hợp đơn giao một phần nếu điều kiện nhận từng phần cho phép | Đóng toàn đơn và ghi thu toàn bộ COD |
| Kiện quay lại bưu cục giao | Ghi vị trí và bên giữ hiện tại, chờ điều phối bước tiếp | Tự đổi thành Hoàn tất hoàn hàng về kho người gửi |
| Bảng kê khác với chứng cứ hoặc tiền nhận | Tách sai lệch nghĩa vụ, phí, phân bổ chuyển tiền và dòng tranh chấp | Gộp thành một số thất thoát chưa xác minh |

Nếu có chứng cứ hợp lệ về việc hủy kết quả giao hoặc điều chỉnh một sự kiện đã chấp nhận, không dùng quy tắc “không bao giờ được lùi trạng thái” để từ chối sửa sai. Cần một luồng điều chỉnh riêng, được phê duyệt, giải thích rõ ảnh hưởng đến hàng, đơn, lần giao và tiền. Việc nhận một sự kiện cũ không tương đương với quyền sửa một kết quả giao đã xác nhận.

### 7.2. Thông tin tối thiểu để vận hành xử lý được

Một dòng đối soát nên có mã đối tượng, trạng thái từng nguồn và thời điểm chụp, trạng thái được công nhận, nơi giữ hàng, mã lần giao nếu liên quan, mã sự kiện nguồn, hai mốc thời gian, liên kết bằng chứng, lý do tranh chấp, người phụ trách và điều kiện đóng.

Với COD, bổ sung tiền phải thu theo kiện, tiền xác nhận đã thu, phí được duyệt, tiền thuần đến hạn, tiền đã nhận, tham chiếu chuyển tiền và chênh lệch đã phân loại. Tránh một cột “Số tiền lỗi” không nói đó là tiền dự kiến, tiền đã thu hay tiền đã chuyển.

Ở giao diện nghiệp vụ, có thể thể hiện đồng thời:

```text
K-B / VD-B
Vị trí theo chứng cứ: Bưu cục giao
Kết quả giao được công nhận: Chưa giao thành công
Kết quả hãng báo: Đã giao
Tình trạng đối soát: POD sai liên kết, đang xác minh
COD xác nhận đã thu: 0
COD hãng kê đang treo: 400.000
```

Cách thể hiện này giúp kho không tìm hàng ở vị trí sai, điều phối không bỏ quên kiện và kế toán không ghi nhận chắc chắn một khoản thu còn tranh chấp. Không cần ép cả ba bộ phận dùng một nhãn duy nhất.

## 8. Tiêu chí nghiệm thu và tình huống kiểm thử nghiệp vụ

Các tiêu chí dưới đây mô tả kết quả cần quan sát, không quy định cách cài đặt kỹ thuật.

### AC-01: Khôi phục bước bàn giao thiếu, không tạo xuất kho lần hai

- **Cho trước:** K-A hiện Chờ bàn giao ở kho, BG-01 xác nhận đã giao hãng, có kết quả giao A hợp lệ. Người xử lý đã kiểm tra giao dịch xuất kho hiện có và có quyền điều chỉnh.
- **Khi:** Thực hiện điều chỉnh theo quy trình đã duyệt, có tham chiếu BG-01.
- **Thì:** Kho hiển thị đúng kết quả bàn giao; trạng thái giao khách của A vẫn Đã giao; không phát sinh xuất thêm kiện. Nếu lượng đã được trừ thì không bị trừ lại. Hồ sơ lưu được trước/sau, người thực hiện, thời điểm điều chỉnh và giờ nghiệp vụ 08:35.

### AC-02: Bản gửi lại giống nhau không nhân đôi giao và thu

- **Cho trước:** E-A-03 đã được chấp nhận, COD xác nhận thu của A là 600.000.
- **Khi:** Nhận E-A-03 lần nữa với cùng nội dung.
- **Thì:** A vẫn có một lần giao thành công LG-A-01; COD xác nhận thu vẫn là 600.000; DH-101 vẫn có một kiện giao thành công. Có thể tìm được dấu tiếp nhận lại và biết bản ghi nghiệp vụ gốc.

### AC-03: Sự kiện nhận muộn không làm lùi kết quả giao

- **Cho trước:** E-A-03 đã được chấp nhận lúc 11:22.
- **Khi:** Lần lượt nhận E-A-02 lúc 13:05 và E-A-01 lúc 14:00.
- **Thì:** Lịch sử hiển thị các bước 08:40, 09:10, 11:20 theo giờ nghiệp vụ, đồng thời giữ giờ nhận tương ứng; trạng thái hiện tại vẫn Đã giao. Không sinh nhiệm vụ giao lại A chỉ vì bản nhận muộn.

### AC-04: Mất kết nối tạo trạng thái chờ dữ liệu, không tạo kết luận thất bại

- **Cho trước:** Tuyến A được xác nhận gián đoạn đồng bộ; tại một mốc trước khi phục hồi, nền tảng chưa có đủ các sự kiện tuyến.
- **Khi:** Nhân viên mở đối soát tại mốc đó.
- **Thì:** Hồ sơ chỉ ra dữ liệu đang trễ/chưa đủ theo nguồn và lần cập nhật gần nhất; không tự kết luận kiện mất, giao thất bại hay COD bằng 0 chỉ vì chưa nhận sự kiện. Sau phục hồi, nhận lại không làm trùng tác động và các sai lệch được tính lại trên chứng cứ mới.

### AC-05: POD không khớp không được dùng đóng giao

- **Cho trước:** B có LG-B-FAIL-01; E-B-04 mang POD-B-X không khớp K-B và chưa có biên nhận COD hợp lệ.
- **Khi:** Nền tảng tiếp nhận E-B-04 hoặc nhân viên thực hiện đối soát dòng này.
- **Thì:** E-B-04 được lưu nhưng chưa chấp nhận cho mục đích đóng giao/ghi thu; có sai lệch gắn đúng K-B/VD-B và lý do thiếu căn cứ. DH-101 không trở thành hoàn tất, COD xác nhận thu của B vẫn bằng 0. Người không có quyền không thể tự bỏ trạng thái treo để đóng kiện.

### AC-06: Giao một phần không thu hộ toàn đơn

- **Cho trước:** Đơn DH-101 gồm A và B, được nhận từng phần, COD phân bổ 600.000 và 400.000.
- **Khi:** Chỉ kết quả giao A và biên nhận thu A được công nhận.
- **Thì:** Đơn có kết quả Giao một phần, số kiện đã giao là 1/2, COD xác nhận đã thu là 600.000; nghĩa vụ COD còn lại của B là 400.000 nếu được giao tiếp. Không tự tạo biên nhận 1.000.000.

### AC-07: Về bưu cục không đồng nghĩa hoàn về kho người gửi

- **Cho trước:** Có E-B-05 và DEPOT-B-01 hợp lệ sau lần giao B chưa thành công.
- **Khi:** Chấp nhận sự kiện nhập bưu cục.
- **Thì:** Nơi giữ B là bưu cục giao thuộc hãng, không tăng tồn tại kho người gửi và không đóng một quy trình hoàn chưa tồn tại. Cảnh báo mâu thuẫn với màn hình hãng báo Đã giao vẫn còn cho đến khi xử lý đủ chứng cứ.

### AC-08: Phân biệt phí hợp lệ và khoản chuyển thiếu

- **Cho trước:** D01 có thu gộp 600.000, phí được duyệt 10.000, CK-01 nhận 580.000 đúng tham chiếu D01, đã hết hạn 18:00.
- **Khi:** Chạy đối soát thanh toán.
- **Thì:** Thuần đến hạn của A là 590.000, chênh cần xử lý là 10.000. Không tính chênh 20.000 bằng cách bỏ qua phí; không tính chênh 0 bằng cách trừ phí lần hai. D01 chưa được đánh dấu Đối soát xong.

### AC-09: Dòng COD tranh chấp không biến thành tiền đã thu

- **Cho trước:** D02 kê 400.000 cho B, chưa có bằng chứng giao và thu hợp lệ.
- **Khi:** Tổng hợp kết quả ngày 15/04.
- **Thì:** Báo cáo tách COD xác nhận thu 600.000, khoản thuần thiếu của A 10.000 và dòng kê B đang tranh chấp 400.000. Nếu hiển thị chênh tổng bảng kê 410.000 thì phải đi kèm phân loại; không ghi cả 410.000 là tiền khách đã trả nhưng hãng chưa chuyển.

### AC-10: ID trùng nhưng khác nội dung là một xung đột khác

- **Cho trước:** Đã nhận một sự kiện được chấp nhận với nguồn và ID xác định.
- **Khi:** Có bản cùng nguồn, cùng ID nhưng khác số tiền, kiện hoặc kết quả giao.
- **Thì:** Không tự coi là lần gửi lại vô hại, không âm thầm sửa tiền/trạng thái. Mở xung đột có thể truy nguyên hai nội dung và chuyển cho người có thẩm quyền. Đây là ca kiểm thử mở rộng, không thay đổi dữ kiện E-A-03 trong bài vốn giống hệt nhau.

Khi nghiệm thu, kiểm tra cả màn hình kho, màn hình đơn, lịch sử sự kiện và báo cáo COD. Một màn hình hiển thị đúng nhưng báo cáo cộng đôi tiền vẫn là lỗi chưa đạt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Thấy kho Chờ bàn giao nên xuất bù K-A | Lấy nhãn màn hình thay cho BG-01; có thể xuất thừa và trừ tồn hai lần | Đối chiếu biên bản, giao dịch xuất và POD; nếu thiếu ghi nhận thì người có quyền bổ sung giao dịch tham chiếu BG-01, không xuất thêm kiện |
| Lấy bản nhận cuối làm trạng thái hiện tại | Trộn giờ nhận với giờ xảy ra; A bị kéo về Hãng đã nhận dù khách đã nhận hàng | Lưu cả hai mốc giờ và kiểm tra hợp lệ; E-A-01 nhận 14:00 bổ sung lịch sử 08:40, không thay kết quả giao 11:20 |
| Gộp mọi sự kiện cùng vận đơn hoặc cộng mọi lần nhận | Khóa nhận diện quá rộng làm mất các lần giao khác nhau; quá hẹp làm cộng đôi COD | Đối chiếu nguồn + ID và nội dung; bản E-A-03 giống hệt chỉ tác động một lần, cùng ID khác nội dung phải treo xung đột |
| Công nhận E-B-04 vì nhãn Đã giao, hoặc dùng POD của A cho B | Bằng chứng không khớp đối tượng; đóng sai B và ngừng theo dõi giao lại | Kiểm tra kiện, vận đơn, lần giao và thu hộ; treo E-B-04, giữ bản gốc, không tự chỉnh mã POD cho khớp |
| Coi DEPOT-B-01 là hàng đã hoàn về kho người gửi | Nhầm điểm khai thác hãng với kho xuất; tăng tồn kho không có hàng thực | Ghi đúng điểm và bên nhận giữ theo chứng cứ; chỉ nhập hoàn kho người gửi khi có sự kiện và chứng từ nhận tại kho đó |
| Ghi 410.000 đồng là tiền thất thoát hoặc trừ phí A lần hai | Trộn dòng kê tranh chấp với khoản phải chuyển có căn cứ; làm sai số cần thu | Tính A: 600.000 − 10.000 − 580.000 = 10.000; tách B kê 400.000 đang xác minh, không cộng đôi nghĩa vụ của B |

## Bài thực hành

Bốn bài sau là bốn bộ dữ liệu giả lập độc lập, không cộng với DH-101 hay cộng lẫn nhau. Mỗi bài đã cho dữ kiện cần thiết; không cần lấy đáp án bài trước làm đầu vào. Số tiền đều là đồng Việt Nam; chỉ lập kết quả và đề nghị xử lý trong quyền, không thao tác lên hệ thống hay chứng từ thật.

### Bài 1. Nhận diện kết quả giao một phần

**Đầu vào:** Đơn DH-201 được nhận từng phần, có C1/VD-201A COD 120.000 và C2/VD-201B COD 80.000; mỗi kiện một vận đơn. Lúc chốt 16:00, kho báo cả hai Đã bàn giao. C1 có kết quả giao LG-201A, POD đúng C1/VD-201A và biên nhận 120.000 hợp lệ lúc 10:00; C2 đang được hãng đưa đi giao LG-201B, chưa có POD hoặc biên nhận. Hãng có chứng từ nhận giữ C2; không có thông tin chuyển tiền về tài khoản.

**Yêu cầu đầu ra:** Lập bảng hai dòng theo kiện gồm kết quả giao công nhận, bên giữ theo chứng cứ, COD xác nhận thu; kết luận trạng thái đơn và số kiện đã giao. Nêu một điều không thể kết luận về tiền chuyển về từ dữ liệu này và giải thích.

### Bài 2. Phân loại bản gửi lại và sự kiện đến muộn

**Đầu vào:** Nguồn HG-02 phát E22: giao C22/VD22 tại LG22 lúc 10:30, nhận 10:32, POD và biên nhận 300.000 hợp lệ. Cùng E22, cùng nội dung được nhận lại 10:35. E21: nhận bàn giao C22 lúc 09:00 nhưng đến nền tảng 14:00; chứng từ bàn giao hợp lệ. Lúc 14:05 nhận thêm cùng HG-02 + E22 nhưng số thu bị đổi thành 310.000, không có chứng từ điều chỉnh được duyệt. Không có sự kiện giao khác.

**Yêu cầu đầu ra:** Phân loại bốn lần nhận, viết tác động đến lịch sử, trạng thái, số lần giao và tiền; lập một dòng sai lệch cho bản khác nội dung với chủ trì, hành động và điều kiện đóng. Nêu dữ liệu nào phải giữ lại để người xử lý phân biệt bản gửi lại với xung đột.

### Bài 3. Tách tiền đến hạn và dòng kê tranh chấp

**Đầu vào:** Tại 18:00 đã hết hạn thanh toán trong ngày. C3 giao hợp lệ, có biên nhận COD 250.000; phí được duyệt 5.000; ngân hàng xác nhận đã nhận 240.000 tham chiếu duy nhất dòng D3. Dòng D4 hãng kê thu 70.000, phí 0 nhưng C4 có kết quả giao chưa thành công, chưa thu tiền và chưa có chứng cứ mới hợp lệ. Không có dư đầu kỳ hoặc dòng khác. Bảng kê ghi thuần D3 là 245.000, D4 là 70.000.

**Yêu cầu đầu ra:** Tính COD xác nhận thu, thuần đến hạn có căn cứ, tiền nhận, chênh có căn cứ và chênh tổng bảng kê. Phân loại 70.000 của D4; viết một câu kết luận cho kế toán không gộp các loại chênh thành thất thoát đã xác nhận.

### Bài 4. Thiết kế tiêu chí nghiệm thu tổng hợp

**Đầu vào:** DH-204 được giao từng phần, gồm G1/VD-G1 COD 180.000 và G2/VD-G2 COD 220.000. BG-204 xác nhận hãng nhận đủ hai kiện 08:00, nhưng kho vẫn báo G1 Chờ bàn giao và chưa kiểm tra tác động giao dịch xuất tồn. G1 có POD và biên nhận 180.000 đúng LG-G1 lúc 11:00. Sự kiện giao G1 gửi lại cùng nguồn, ID và nội dung; sự kiện nhận bàn giao 08:00 đến muộn lúc 14:00. Tuyến bị gián đoạn đồng bộ từ 09:00 đến 13:40; không được giả định các sự kiện chưa nhận là giao thất bại. G2 có lần giao LG-G2 thất bại lúc 12:00, sau đó có nhãn Đã giao gắn POD sai kiện và không có biên nhận COD. Phí G1 được duyệt là 0; tại hạn 18:00 chỉ nhận 170.000 tham chiếu G1. Không có giao dịch khác.

**Yêu cầu đầu ra:** Viết bảy tiêu chí Cho trước–Khi–Thì, lần lượt cho: bàn giao thiếu ở kho; gửi lại; nhận muộn; mất kết nối; POD sai; giao một phần; chênh chuyển tiền. Mỗi tiêu chí chỉ rõ đối tượng và kết quả quan sát được. Thêm chủ trì cùng điều kiện đóng cho sai lệch POD và tiền, không tự tuyên bố đã khắc phục.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Bài 1

| Kiện | Kết quả công nhận tại 16:00 | Bên giữ theo chứng cứ | COD xác nhận thu |
|---|---|---|---:|
| C1/VD-201A | Giao thành công LG-201A | Khách theo POD hợp lệ | 120.000 |
| C2/VD-201B | Đang giao, chưa công nhận giao thành công | Hãng theo chứng từ nhận giữ và hành trình | 0 |

DH-201 giao một phần, 1/2 kiện; COD xác nhận thu là 120.000, không phải 200.000. Chưa biết hãng đã chuyển tiền về tài khoản bao nhiêu vì không có giao dịch ngân hàng hoặc tham chiếu thanh toán; tiền thu của khách và tiền chuyển về là hai sự thật khác nhau.

### Bài 2

| Lần nhận | Phân loại và tác động |
|---|---|
| E22 lúc 10:32 | Công nhận một lần giao LG22 và khoản thu 300.000 theo chứng cứ hợp lệ |
| E22 lúc 10:35 | Bản gửi lại giống hệt: giữ dấu tiếp nhận, không tạo lần giao hay khoản thu thứ hai |
| E21 lúc 14:00 | Sự kiện cũ hợp lệ: bổ sung bước 09:00, giữ kết quả giao 10:30, không sinh nhiệm vụ giao lại |
| E22 lúc 14:05 | Xung đột nội dung: cách ly bản thay đổi khỏi tác động tự động, không tăng thu lên 310.000 và không ghi đè bản đã chấp nhận |

Giữ nền kết quả đã chấp nhận là một lần giao, 300.000 và gắn cờ đang xác minh xung đột tiền; đây không phải kết luận rằng mọi nội dung cũ vĩnh viễn đúng. Nếu xác minh cho thấy bản cũ sai, phải điều chỉnh qua luồng có thẩm quyền. Dòng sai lệch: HG-02/E22 đổi số thu không có chứng từ; kế toán đối soát phối hợp đầu mối tích hợp kiểm tra hai nội dung và biên nhận; chỉ đóng khi có kết luận được duyệt, tác động hàng/tiền được kiểm tra và lịch sử còn nguyên. Cần giữ nguồn, ID, nội dung từng bản, giờ xảy ra/nhận, lần giao và liên kết chứng cứ vì ID giống nhau chưa đủ chứng minh nội dung giống nhau.

### Bài 3

- COD xác nhận thu: 250.000; thuần đến hạn có căn cứ: 250.000 − 5.000 = 245.000.
- Tiền đã nhận: 240.000; chênh có căn cứ: 245.000 − 240.000 = 5.000.
- Thuần hãng kê: 245.000 + 70.000 = 315.000; chênh tổng kê: 315.000 − 240.000 = 75.000.
- D4 là dòng kê thu hộ 70.000 đang tranh chấp, không phải tiền khách đã trả được xác nhận; chưa dùng nó để đóng giao hoặc xác nhận công nợ thu hộ.

Kết luận: “C3 còn thiếu 5.000 so với thuần đến hạn có căn cứ; D4 kê 70.000 chưa đủ chứng cứ, cần xác minh riêng; chênh bảng kê 75.000 chưa phải thất thoát được xác nhận.” Phí 5.000 đã được trừ một lần, không được trừ lần nữa để làm chênh bằng 0.

### Bài 4

| Tiêu chí | Cho trước | Khi | Thì |
|---|---|---|---|
| 1. Bàn giao thiếu | G1 chờ bàn giao, BG-204 hợp lệ; chưa kiểm tra giao dịch xuất | Mở đề nghị điều chỉnh kho | Người có quyền kiểm tra giao dịch xuất trước; chỉ bổ sung phần thiếu tham chiếu BG-204, không xuất thêm hoặc trừ tồn hai lần; giữ giờ nghiệp vụ và giờ điều chỉnh |
| 2. Gửi lại | Giao G1 đã chấp nhận, thu 180.000 | Nhận lại cùng nguồn + ID + nội dung | Vẫn một LG-G1 thành công và thu 180.000, lưu lần nhận lại; không cộng đôi trên báo cáo |
| 3. Nhận muộn | G1 đã giao 11:00 | Nhận bước bàn giao 08:00 lúc 14:00 | Lịch sử có bước 08:00 cùng giờ nhận 14:00; hiện tại vẫn Đã giao, không tự giao lại |
| 4. Mất kết nối | Tuyến gián đoạn 09:00–13:40, thiếu sự kiện tại mốc kiểm tra | Mở đối soát trong thời gian thiếu dữ liệu | Hiển thị dữ liệu trễ cùng lần cập nhật nguồn; không suy ra thất bại hoặc mất hàng; khi phục hồi, nhận bổ sung và kiểm tra trùng |
| 5. POD sai | G2 thất bại LG-G2, POD mới không khớp và thiếu biên nhận | Nhận nhãn Đã giao | Lưu nhưng treo kết quả mới, G2 chưa giao thành công, COD xác nhận thu G2 là 0; có lý do và người xử lý |
| 6. Giao một phần | DH-204 cho phép nhận từng phần, chỉ G1 đủ chứng cứ | Tổng hợp đơn | DH-204 giao 1/2 kiện, thu 180.000; 220.000 của G2 chưa thành khoản đã thu, đơn chưa hoàn tất |
| 7. Chuyển thiếu | Thu G1 180.000, phí 0, nhận 170.000 tại hạn | Đối soát thanh toán | Thuần đến hạn 180.000, chênh 10.000; dòng G1 chưa đối soát xong và không nhập chênh này vào COD chưa thu của G2 |

Điều phối giao nhận chủ trì POD: đóng khi có kết luận liên kết chứng cứ được chấp thuận, đối chiếu trạng thái và không còn mâu thuẫn chưa xử lý. Kế toán chủ trì chênh tiền: đóng khi có chuyển bù được xác nhận hoặc điều chỉnh nghĩa vụ được duyệt, chênh còn 0. Hai sai lệch có thể đóng ở hai thời điểm khác nhau vì chúng chứng minh hai loại sự thật khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một biên bản kho bàn giao đủ hai kiện chưa chứng minh đơn đã giao khách đủ hai kiện?
2. Một vận đơn có hai lần giao thất bại ở hai ngày khác nhau có nên gộp thành sự kiện trùng chỉ vì cùng kết quả không? Vì sao?
3. Hai mốc giờ xảy ra và giờ nhận giúp trả lời hai câu hỏi vận hành nào khác nhau?
4. Vì sao sự kiện nhập bưu cục giao có thể được công nhận trong khi nhãn Đã giao của cùng kiện vẫn phải treo?
5. Tại sao khoản thuần đến hạn và khoản đã về ngân hàng cần có cột và chứng cứ riêng?
6. Nếu cùng nguồn và ID nhưng nội dung khác, vì sao cả “bỏ qua mọi bản sau” lẫn “lấy bản mới nhất” đều không đủ an toàn?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Biên bản bàn giao xác nhận chuyển quyền nhận giữ từ kho sang hãng. Giao khách là bước khác, phải có kết quả và bằng chứng đúng từng kiện/lần giao; chỉ mới nhận đủ ở hãng thì đơn chưa đủ điều kiện hoàn tất.
2. Không. Hai lần thực hiện giao có thể có mã lần giao và thời điểm khác nhau, đều cần giữ để điều phối và tính số lần giao đúng. Chống trùng phải xét nhận diện sự kiện và nội dung theo nguồn, không chỉ tên kết quả hay vận đơn.
3. Giờ xảy ra hỗ trợ dựng hành trình và thời điểm bàn giao thực tế; giờ nhận hỗ trợ đo độ trễ, phát hiện gián đoạn đồng bộ. Cả hai vẫn cần kiểm tra nguồn và độ tin cậy đồng hồ, không tự chọn dòng mới nhất để ghi đè.
4. Mỗi chứng cứ có phạm vi riêng: quét nhập điểm hợp lệ chứng minh vị trí/bên giữ tại điểm đó, còn POD sai kiện không chứng minh khách nhận hàng. Tách nơi giữ khỏi kết quả giao giúp giữ cả điều đã biết lẫn tranh chấp thay vì ép hai nhãn giống nhau.
5. Thuần đến hạn dựa vào thu hợp lệ trừ phí được duyệt và hạn thanh toán; tiền đã về dựa vào giao dịch nhận cùng tham chiếu phân bổ. Nếu gộp, lời kê “đã chuyển” có thể che khoản chưa nhận hoặc phân bổ nhầm kiện.
6. Bỏ qua mọi bản sau có thể làm mất một điều chỉnh thực sự cần xác minh; lấy bản mới nhất có thể thay hàng/tiền không có chứng cứ. Cần giữ các phiên bản, treo tác động của bản xung đột và đưa qua luồng điều chỉnh có thẩm quyền.

</details>

## Checklist nghiệm thu

- [ ] Gắn từng kết luận với mã đơn, kiện, vận đơn và lần giao đúng quan hệ; không gắn lần giao vào mọi sự kiện kho.
- [ ] Ghi rõ mốc chốt 16:00/18:00 và giữ cả giờ xảy ra lẫn giờ nhận cho từng sự kiện dùng trong kết luận.
- [ ] Chỉ công nhận giao thành công khi chứng cứ khớp kiện, vận đơn, lần giao và điều kiện thu hộ đã thỏa thuận.
- [ ] Thử bản E-A-03 gửi lại: mọi màn hình và báo cáo chỉ có một lần giao A và 600.000 đồng thu xác nhận.
- [ ] Thử nhận E-A-01/E-A-02 đến muộn: lịch sử được bổ sung, A không bị lùi kết quả giao hoặc sinh nhiệm vụ giao lại.
- [ ] Ghi K-B ở bưu cục hãng theo DEPOT-B-01, không tăng tồn kho người gửi hoặc đóng hoàn hàng chưa có căn cứ.
- [ ] Đối chiếu phép tính A: 600.000 − 10.000 − 580.000 = 10.000; tách riêng D02 kê 400.000 đang tranh chấp.
- [ ] Kiểm tra điều chỉnh kho có chứng từ, người đề nghị/duyệt/thực hiện, trước–sau và không trừ tồn lần hai.
- [ ] Gán chủ trì và điều kiện đóng cho từng sai lệch; ghi đúng Đề nghị/Đang xác minh thay vì Đã xử lý khi chưa có xác nhận.
- [ ] Giới hạn người xem POD và dữ liệu cá nhân theo nhu cầu đối soát; giữ chứng từ gốc cùng lịch sử, không sửa mã hoặc xóa bản xung đột.

## 9. Tổng kết

Kết quả đúng của bài không phải là làm cho hai hệ thống cùng hiện **Đã giao**. Kết quả đúng là: A được công nhận đã giao và cần khôi phục bước bàn giao còn thiếu ở kho; B chưa đủ căn cứ giao thành công, đang do hãng giữ tại bưu cục và cần xử lý POD/bảng kê sai lệch; đơn vẫn giao một phần; COD xác nhận thu là 600.000 đồng, khoản thuần A thiếu 10.000 đồng và dòng kê B 400.000 đồng phải được treo xác minh riêng. Mỗi quyết định đều truy lại được sự kiện, chứng cứ và trách nhiệm liên quan.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/). Tra cứu cấu trúc dữ liệu sự kiện để xác định đối tượng, thời gian và ngữ cảnh cần lưu khi ghép lịch sử kho–hãng; không dùng tiêu chuẩn này thay cho chứng cứ giao và thu hộ trong hợp đồng.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/). Tra cứu từ vựng dùng cùng EPCIS khi thống nhất ý nghĩa bước nghiệp vụ và tình trạng giữa các bên, tránh chỉ so sánh chữ hiển thị giống/khác nhau.
3. [GS1 — Global Traceability Standard](https://ref.gs1.org/standards/global-traceability/). Tra cứu khung nhận diện, ghi nhận và chia sẻ thông tin truy xuất xuyên chuỗi để kiểm tra liên kết hàng hóa, điểm bàn giao và trách nhiệm.

Các nguồn trên hỗ trợ thiết kế dữ liệu và đối chiếu hành trình. Điều kiện POD, phân bổ COD, phí khấu trừ và hạn thanh toán của bài là thỏa thuận giả lập đã nêu ở mục 3, không phải quy định COD do GS1 ban hành.
