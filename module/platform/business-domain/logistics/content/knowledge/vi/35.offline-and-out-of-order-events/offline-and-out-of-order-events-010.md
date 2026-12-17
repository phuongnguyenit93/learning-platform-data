# Thực hành tái dựng hành trình từ sự kiện đến muộn, trùng lặp và thiếu kết nối

> **Trọng tâm bài học:** Tái dựng hành trình từng kiện và nghĩa vụ COD từ bằng chứng nghiệp vụ, thay vì lấy thứ tự nhận bản tin làm thứ tự hàng di chuyển. **Nguyên tắc cốt lõi:** Sự kiện đến muộn có thể bổ sung lịch sử nhưng không tự làm lùi kết quả giao đã xác minh; bản gửi lại nguyên vẹn không tạo thêm lần giao, bàn giao hoặc khoản thu.

## Mục tiêu học tập

- Phân biệt bản nhận dữ liệu với sự kiện nghiệp vụ, giờ nghiệp vụ với giờ trung tâm nhận.
- Dựng hành trình từng kiện từ nhật ký quét mã, bảng kê bàn giao và bằng chứng giao hàng.
- Lập ảnh chụp thông tin đúng thời điểm, tách kết quả theo kiện, lần giao, vận đơn và đơn hàng.
- Tính COD đã thu, đã xác nhận nộp và chênh lệch mà không cộng bản trùng hoặc khoản chưa thu.
- Viết quy tắc và tiêu chí nghiệm thu cho sự kiện đến muộn, thiếu quét, giao một phần và lệch COD.

Một kiện hàng có thể đã đến tay người nhận trong khi màn hình điều hành vừa nhận thêm bản quét nhập kho từ buổi sáng. Nếu lấy bản tin đến cuối cùng làm trạng thái mới nhất, hệ thống sẽ đưa kiện đã giao quay lại kho. Nếu cộng tiền theo số bản tin thu hộ, một lần thu tiền có thể thành hai lần. Cả hai sai lệch đều có thể phát sinh từ việc mất kết nối và gửi lại dữ liệu bình thường, không cần có sai phạm của người vận hành.

Bài thực hành này đặt người học vào vai BA logistics: từ nhật ký quét mã, chứng từ bàn giao, bằng chứng giao hàng và bảng kê COD, dựng lại điều gì đã thực sự xảy ra; xác định điều gì còn chưa biết; rồi chuyển kết luận thành quy tắc trạng thái và tiêu chí nghiệm thu. Các mã, thời điểm và số tiền dưới đây là dữ liệu giả lập phục vụ học tập, không phải quy định áp dụng chung cho mọi doanh nghiệp.

## 1. Cần tái dựng điều gì?

Không nên bắt đầu bằng câu hỏi “Bản tin nào mới nhất?”. Hãy tách bốn lớp thông tin:

| Lớp | Câu hỏi nghiệp vụ | Đầu ra cần có |
|---|---|---|
| Lịch sử hàng hóa | Kiện ở đâu, ai đã bàn giao cho ai? | Chuỗi mốc vật lý và khoảng trống bằng chứng |
| Kết quả giao nhận | Lần giao nào, kiện nào được nhận hoặc bị từ chối? | Kết quả theo kiện và theo lần giao |
| Trạng thái phục vụ điều hành | Hiện kho, điều phối và chăm sóc khách hàng cần xử lý gì? | Trạng thái hiện tại, cảnh báo và công việc tiếp theo |
| Nghĩa vụ tiền thu hộ | Được thu bao nhiêu, đã thu bao nhiêu, đã nộp bao nhiêu? | Sổ đối chiếu COD, chênh lệch và người cần xác minh |

Một bản quét đến muộn có thể bổ sung lớp lịch sử mà không thay đổi kết quả giao nhận. Một bằng chứng giao hàng hợp lệ không tự chứng minh nhân viên đã nộp tiền cho thu ngân. Một bảng kê tài xế khai đã nộp cũng không thay thế xác nhận thực nhận của thu ngân.

### Phân biệt các đối tượng trước khi đọc nhật ký

- **Đơn hàng** ghi nhận nhu cầu mua bán của khách. Trong bài, đơn có hai phần hàng có thể nhận riêng theo thỏa thuận.
- **Vận đơn** tổ chức trách nhiệm vận chuyển. Một vận đơn trong bài chứa hai kiện; không được lấy kết quả của một kiện để kết luận cho cả vận đơn.
- **Kiện hàng** là đơn vị vật lý có mã riêng để quét, bàn giao và theo dõi. Kiện A đã giao không kéo theo kiện B đã giao.
- **Lần giao** là một lần nhân viên thực hiện việc giao cho người nhận. Một lần giao có thể thành công với kiện A và thất bại với kiện B. Một bản tin được gửi lại không tạo thêm lần giao.
- **Sự kiện nghiệp vụ** mô tả một việc xảy ra trên một hoặc nhiều đối tượng đã chỉ rõ. **Bản nhận dữ liệu** là một lần trung tâm nhận được sự kiện đó. Hai bản nhận có thể cùng chỉ một sự kiện.

Trong thực tế, quan hệ giữa đơn, vận đơn và kiện có thể khác bài này. BA phải chốt quan hệ từ quy trình của đơn vị, không mặc định “mỗi đơn bằng một kiện bằng một vận đơn”.

## 2. Bộ dữ kiện thực hành

### 2.1. Phạm vi và quy ước đã được thống nhất

Ngày nghiệp vụ giả lập là **18/06/2026**, tất cả thời điểm dùng giờ Việt Nam, cùng một ngày. Hàng là đồ gia dụng thông thường. Không có thay đổi địa chỉ, người nhận hoặc giá trị COD trong ngày.

| Đối tượng | Dữ kiện |
|---|---|
| Đơn hàng | `DH-620` |
| Vận đơn | `VD-620`, chứa đúng hai kiện bên dưới |
| Kiện A | `K-620-A`, phần COD được phép thu khi giao riêng: **480.000 đồng** |
| Kiện B | `K-620-B`, phần COD được phép thu khi giao riêng: **320.000 đồng** |
| Tổng COD nếu nhận cả hai | **800.000 đồng** |
| Kho đích | `KD-03` |
| Nhân viên giao | `NV-27` |
| Tuyến giao | `TG-19` |
| Lần giao | `LG-01`, cùng một lần gặp người nhận, xử lý kết quả riêng từng kiện |

Quy tắc riêng của tình huống:

1. Người bán đã cho phép nhận từng kiện và đã xác nhận cách phân bổ COD 480.000/320.000 đồng trước khi xuất giao. Người nhận chấp nhận kiện A, từ chối kiện B vì bao ngoài bị móp. Đây là lý do do người nhận cung cấp, chưa phải kết luận về bên gây hư hỏng.
2. Với bài này, bằng chứng giao hàng hợp lệ phải nêu đúng vận đơn, mã kiện, lần giao, người nhận và có xác nhận nhận hàng theo chính sách doanh nghiệp. Biên nhận COD là bằng chứng riêng, dù có thể liên kết với cùng lần giao.
3. Bảng kê bàn giao hàng được dùng xác lập chuyển trách nhiệm khi có danh sách mã kiện cụ thể và xác nhận của cả bên giao lẫn bên nhận. Một lệnh phân công tuyến hoặc một yêu cầu hoàn chưa đáp ứng điều kiện này.
4. Sau khi kiện B bị từ chối, hướng xử lý đã được cho phép là đưa về kho đích để kiểm tra và xử lý hoàn. Đưa về kho đích chưa đồng nghĩa đã hoàn đến người bán.
5. Kho cần một lượt quét nhập khu xử lý hoàn cho từng kiện. Nếu đã có bảng kê bàn giao hợp lệ nhưng thiếu lượt quét này, trách nhiệm giữ kiện vẫn có thể xác định; công việc nhập khu xử lý hoàn còn thiếu phải được mở để bổ sung bằng chứng.
6. Thu ngân ghi nhận số tiền thực nhận. Khai báo của nhân viên giao là dữ kiện chờ đối chiếu. Không tự bù chênh lệch COD bằng phí dịch vụ hoặc bằng khoản chưa được thu của kiện bị từ chối.

### 2.2. Hai thời điểm trong nhật ký

- **Thời điểm nghiệp vụ**: thời điểm thao tác được ghi nhận tại nơi vận hành. Dùng để đặt mốc vào hành trình sau khi đã xét độ tin cậy và chứng từ liên quan.
- **Thời điểm trung tâm nhận**: thời điểm dữ liệu tới hệ thống trung tâm. Dùng để biết tại một thời điểm điều hành đã có thông tin nào và đo độ trễ đồng bộ.

Không sửa đè một thời điểm bằng thời điểm còn lại. Trong bộ dữ kiện, đồng hồ thiết bị không có sai lệch đã biết; chứng từ có thể đối chiếu được. Ngoài tình huống này, nếu đồng hồ sai hoặc bằng chứng mâu thuẫn, cần giữ nguyên dữ liệu gốc và đưa vào xác minh, không chỉ sắp xếp theo giờ thiết bị rồi coi là sự thật.

**Bối cảnh kết nối:** thiết bị quét tại kho mất kết nối từ 07:30 đến 12:15. Ứng dụng của nhân viên giao mất kết nối từ 09:50 đến 10:20. Sau khi kết nối lại, các bản ghi không nhất thiết đến theo thứ tự phát sinh. Hai bản tin được gửi lại vì thiết bị chưa nhận được xác nhận tiếp nhận trước đó.

### 2.3. Nhật ký theo thứ tự trung tâm nhận

`R` là số dòng của bản nhận. `E` là mã sự kiện nghiệp vụ. Dòng có cùng `E` trong bài có cùng toàn bộ nội dung nghiệp vụ; chỉ thời điểm trung tâm nhận khác nhau.

| Dòng | Mã sự kiện | Giờ nghiệp vụ | Giờ trung tâm nhận | Đối tượng | Nội dung và tham chiếu |
|---|---|---|---|---|---|
| R01 | E-D01 | 08:25 | 08:26 | K-620-A | Bắt đầu tuyến TG-19, gắn LG-01, NV-27 |
| R02 | E-D02 | 08:25 | 08:26 | K-620-B | Bắt đầu tuyến TG-19, gắn LG-01, NV-27 |
| R03 | E-P01 | 10:05 | 10:22 | K-620-A | Người nhận nhận kiện A; bằng chứng POD-A-21 |
| R04 | E-P02 | 10:06 | 10:22 | K-620-B | Người nhận từ chối kiện B; biên bản TC-B-21; kiện vẫn do NV-27 giữ |
| R05 | E-C01 | 10:07 | 10:22 | K-620-A | NV-27 đã thu 480.000 đồng tiền mặt; biên nhận TH-78, liên kết LG-01 |
| R06 | E-H01 | 08:10 | 12:18 | K-620-A và K-620-B | KD-03 bàn giao cho NV-27; bảng kê BG-51 liệt kê đủ hai kiện, hai bên xác nhận |
| R07 | E-W01 | 07:40 | 12:20 | K-620-A | Nhận kiện tại KD-03, quét mã có xác nhận nhập kho |
| R08 | E-W02 | 07:42 | 12:20 | K-620-B | Nhận kiện tại KD-03, quét mã có xác nhận nhập kho |
| R09 | E-P01 | 10:05 | 12:24 | K-620-A | Gửi lại nguyên vẹn sự kiện R03, vẫn POD-A-21 |
| R10 | E-C01 | 10:07 | 12:24 | K-620-A | Gửi lại nguyên vẹn sự kiện R05, vẫn TH-78, 480.000 đồng |
| R11 | E-R01 | 10:12 | 12:25 | K-620-B | Yêu cầu đưa B về KD-03 để xử lý hoàn; YC-H09 |
| R12 | E-R02 | 13:30 | 13:31 | K-620-B | NV-27 bàn giao B cho KD-03; bảng kê BG-H09 có mã B và xác nhận hai bên |
| R13 | E-M01 | 17:00 | 17:01 | TH-78 | NV-27 khai đã nộp 480.000 đồng cho ca thu ngân; kê khai KK-18 |
| R14 | E-M02 | 17:05 | 17:06 | TH-78 | Thu ngân xác nhận thực nhận 460.000 đồng; phiếu TN-18 |

Các chứng từ POD-A-21, TC-B-21, TH-78, BG-51 và BG-H09 đã được kiểm tra đủ thông tin theo quy ước của bài. Phiếu TN-18 xác nhận thực nhận đúng **460.000 đồng** và đang chờ làm rõ phần chênh với KK-18. Chưa có chứng từ khác cho 20.000 đồng còn lại.

Đến 17:30, **không có bản quét nhập khu xử lý hoàn của riêng K-620-B**, không có sự kiện giao lần hai, không có chứng từ hoàn tới người bán và không có điều chỉnh COD được phê duyệt. Nhật ký chỉ bao phủ chặng kho đích, giao nhận và đưa B về kho đích; không được tự dựng thêm hành trình trước đó.

## 3. Sản phẩm mẫu: tái dựng VD-620 từ đầu đến cuối

Sản phẩm cần bàn giao là báo cáo đủ cho kho, điều phối, chăm sóc khách hàng và đối soát COD cùng sử dụng. Đầu vào là bộ dữ kiện ở mục 2; yêu cầu phân tích dưới đây dẫn tới các bảng hành trình, ảnh chụp trạng thái, sổ đối chiếu, tiêu chí nghiệm thu và phiếu giao việc hoàn chỉnh ở mục 4–9. Không cần thiết kế cơ sở dữ liệu hoặc lựa chọn công nghệ đồng bộ.

### Nhiệm vụ A: chuẩn hóa và dựng hành trình

1. Có bao nhiêu bản nhận và bao nhiêu sự kiện nghiệp vụ duy nhất? Dòng nào không được tính thêm một lần giao hoặc một lần thu tiền?
2. Dựng hành trình riêng cho A và B theo diễn biến nghiệp vụ. Gắn vào mỗi mốc mã sự kiện và chứng từ xác nhận trách nhiệm nếu có.
3. Đánh dấu ba loại dữ kiện: biết chắc theo bằng chứng; chưa có dữ liệu tại thời điểm quan sát; có chênh lệch phải xác minh. Không biến chỗ trống thành một lượt quét giả định.
4. Cho biết R06 đến sau R03 có làm mất hiệu lực kết quả giao kiện A không. Giải thích bằng quan hệ nghiệp vụ, không chỉ bằng phép so sánh giờ.

### Nhiệm vụ B: chụp trạng thái tại ba thời điểm

Lập bảng tại **10:30**, **13:45** và **17:30**. Với mỗi thời điểm, nêu:

- Trạng thái và chủ thể giữ từng kiện theo thông tin đã tới trung tâm lúc đó.
- Kết quả của LG-01 và mức tổng hợp của VD-620/DH-620.
- Số COD được phép thu cho hàng đã nhận, đã xác nhận thu, đã xác nhận nộp.
- Dữ liệu hoặc công việc còn thiếu để điều hành tiếp.

Không dùng dữ liệu nhận sau thời điểm chụp để mô tả như thể điều hành đã biết trước. Có thể bổ sung một cột riêng “kết luận hồi cứu sau khi đủ nhật ký” nếu cần.

### Nhiệm vụ C: xác định ngoại lệ và trách nhiệm xử lý

- Thiếu bản quét nhập khu xử lý hoàn của B có đồng nghĩa B còn ở trên xe không?
- Chênh lệch COD là bao nhiêu? Phải phân biệt khoản chưa được thu của B với khoản đã thu nhưng chưa xác nhận nộp đủ như thế nào?
- Cần giao việc gì cho kho, điều phối và thu ngân? Bằng chứng nào cần bổ sung? Điều kiện nào cho phép đóng từng ngoại lệ?

### Nhiệm vụ D: viết tiêu chí nghiệm thu

Viết ít nhất sáu tiêu chí có đầu vào và kết quả kiểm tra được, bao phủ: sự kiện đến muộn; bản tin trùng; giao một phần; mất kết nối; thiếu lượt quét; lệch COD. Tránh tiêu chí chung chung như “hệ thống xử lý đúng mọi trường hợp”.

---

## 4. Cách tiếp cận: tách tiếp nhận dữ liệu khỏi quyết định nghiệp vụ

Phần dưới triển khai sản phẩm mẫu, bắt đầu từ việc chuẩn hóa bằng chứng trước khi kết luận trạng thái hàng và tiền.

### 4.1. Giữ nguyên nhật ký, không dùng thao tác cuối cùng để viết lại quá khứ

Giữ được cả giờ nghiệp vụ và giờ trung tâm nhận giúp trả lời hai câu hỏi khác nhau:

- “Kiện A thực tế được bàn giao ra tuyến khi nào?” dùng mốc 08:10 và BG-51.
- “Tại sao lúc 10:30 màn hình chưa có bước bàn giao?” dùng giờ trung tâm nhận 12:18 và bối cảnh kho mất kết nối.

Không chuyển giờ nghiệp vụ của E-H01 thành 12:18. Cũng không khẳng định điều hành đã nhìn thấy BG-51 lúc 08:10. Lịch sử vật lý sau khi được bổ sung có thể đầy đủ hơn lịch sử thông tin mà điều hành biết ở một thời điểm trước đó.

### 4.2. Nhận diện trùng trước khi cộng số hoặc tạo công việc

Bài có **14 bản nhận**, nhưng chỉ **12 sự kiện nghiệp vụ duy nhất**. R09 trùng R03 theo E-P01; R10 trùng R05 theo E-C01. Chúng không làm tăng số kiện đã giao, số lần giao hoặc số tiền đã thu.

| Nhóm | Giữ làm sự kiện duy nhất | Bản nhận gửi lại | Tác động nghiệp vụ |
|---|---|---|---|
| Xác nhận A đã giao | E-P01, POD-A-21 | R09 | Một kết quả giao A trong LG-01 |
| Xác nhận thu hộ | E-C01, TH-78 | R10 | Một khoản thu 480.000 đồng |

Hai lượt quét có cùng kiện và cùng loại thao tác chưa chắc là trùng. Một kiện có thể được nhập hai kho khác nhau, hoặc quay lại cùng kho sau một lần giao thất bại. Nếu không có mã sự kiện ổn định, cần đối chiếu mã chứng từ, kiện, lần giao, địa điểm, nguồn thao tác và nội dung trước khi đề xuất gộp. Mã khác nhưng cùng chứng từ cũng cần kiểm tra quan hệ bản ghi, không tự cộng tiền thêm. Trường hợp cùng mã mà nội dung khác nhau phải được coi là xung đột dữ liệu, không âm thầm chọn bản thuận tiện hơn.

### 4.3. Dựng quan hệ trước sau theo nghiệp vụ

Chuỗi hợp lý của chặng đang xét là:

```mermaid
flowchart TD
    W["Nhận từng kiện tại KD-03"] --> H["BG-51: bàn giao cho NV-27"]
    H --> D["Ra tuyến TG-19, gắn LG-01"]
    D --> A["A: người nhận nhận, POD-A-21"]
    D --> B["B: từ chối, NV-27 vẫn giữ kiện"]
    A --> C["TH-78: thu COD 480.000 đồng"]
    C --> M["Đối chiếu KK-18 với TN-18"]
    M --> X["Chênh 20.000 đồng: mở xác minh"]
    B --> R["YC-H09: yêu cầu đưa B về kho"]
    R --> K["BG-H09: KD-03 nhận B"]
    K --> Q["Thiếu quét nhập khu xử lý hoàn: mở việc kho"]
```

Trạng thái “ra tuyến” là dữ liệu điều hành, không thay bảng kê chuyển trách nhiệm. Yêu cầu xử lý hoàn là quyết định công việc, không chứng minh đã di chuyển kiện về kho. Đối chiếu COD là một nhánh nghĩa vụ tiền, không phải mốc vị trí của kiện.

BA cần phân biệt **bổ sung lịch sử cũ** với **một chuyển tiếp mới**. R07 là bằng chứng nhập kho trước khi xuất giao, không phải bằng chứng A quay trở lại kho sau giao thành công. Vì vậy, tiếp nhận R07 không được tự chuyển A sang “đang ở KD-03”. Nếu thật sự có hàng quay về sau giao, phải có nghiệp vụ và chứng từ mới tương ứng, không tận dụng một mốc cũ.

## 5. Kết quả tái dựng hành trình và trạng thái

### 5.1. Hành trình hồi cứu khi đã có đủ bản nhận trong bài

| Mốc nghiệp vụ | Kiện A | Kiện B | Bằng chứng và ý nghĩa trách nhiệm |
|---|---|---|---|
| 07:40/07:42 | Được nhận tại KD-03 | Được nhận tại KD-03 | E-W01/E-W02; xác nhận từng kiện vào kho |
| 08:10 | KD-03 giao cho NV-27 | KD-03 giao cho NV-27 | E-H01, BG-51; chuyển trách nhiệm giữ hai kiện từ kho sang NV-27 |
| 08:25 | Ra tuyến TG-19 | Ra tuyến TG-19 | E-D01/E-D02; cùng liên kết LG-01, không tạo thêm bàn giao |
| 10:05/10:06 | Người nhận đã nhận A | Người nhận từ chối B, NV-27 giữ B | POD-A-21 và TC-B-21; kết quả riêng từng kiện |
| 10:07 | Thu 480.000 đồng cho A | Không có khoản thu của B | TH-78; phát sinh nghĩa vụ nộp tiền đã thu |
| 10:12 | Không thay đổi kết quả giao | Có yêu cầu đưa B về KD-03 | YC-H09; mới là yêu cầu xử lý |
| 13:30 | Không thay đổi kết quả giao | NV-27 bàn giao B cho KD-03 | BG-H09; kho nhận trách nhiệm giữ B, còn thiếu quét nhập khu xử lý hoàn |
| 17:00/17:05 | Đối chiếu tiền liên quan A | Không phát sinh tiền thu của B | KK-18 khai 480.000; TN-18 xác nhận 460.000; còn 20.000 cần xác minh |

Đối với A, lịch sử kết thúc ở việc người nhận nhận kiện trong phạm vi dữ liệu bài, không có căn cứ nói A đang ở kho. Đối với B, kết thúc ở việc kho đích đã nhận bàn giao, chưa có căn cứ nói đã hoàn đến người bán. Việc xác nhận kho đang giữ B và việc công đoạn nhập khu xử lý hoàn đã hoàn tất là hai nhận định khác nhau.

### 5.2. Ảnh chụp thông tin tại trung tâm

| Thời điểm | Kiện A | Kiện B | LG-01 và vận đơn |
|---|---|---|---|
| 10:30 | Đã giao theo POD-A-21; người nhận đã nhận | Giao không thành công do từ chối; theo TC-B-21, NV-27 vẫn giữ B | Một lần giao, kết quả A thành công/B thất bại. VD-620 giao một phần, 1/2 kiện. Chưa nhận BG-51 và các lượt nhập kho cũ; E-R01 chưa tới nên chưa hiển thị như một yêu cầu đã nhận |
| 13:45 | Vẫn đã giao; lịch sử đầu chặng đã được bổ sung | KD-03 đã nhận bàn giao B; chờ hoàn thiện bước nhập khu xử lý hoàn | Vẫn chỉ LG-01. Vận đơn giao một phần, phần B đang xử lý hoàn tại kho đích; không đóng thành giao đủ hoặc hoàn đủ |
| 17:30 | Vẫn đã giao; trạng thái hàng không đổi vì chênh tiền | Vẫn thuộc trách nhiệm giữ của KD-03 theo BG-H09; bản quét còn thiếu | Kết quả giao không đổi. Ngoại lệ dữ liệu kho và ngoại lệ đối soát COD vẫn mở |

Tại 10:30, bằng chứng giao và từ chối hợp lệ cho phép ghi nhận kết quả LG-01 theo quy ước đã nêu, đồng thời cảnh báo thiếu mắt xích bàn giao đầu tuyến. Không cần hạ A xuống “chưa giao” chỉ vì dữ liệu kho chưa đồng bộ. Sau 12:20, khoảng trống đó được giải thích và bổ sung bằng chứng, không phát sinh một lần di chuyển mới.

Kết luận này phụ thuộc dữ kiện rằng POD và TC-B-21 đã hợp lệ. Nếu bằng chứng chưa đủ hoặc mã kiện không khớp, kết quả phải là “chờ xác minh kết quả”, không dùng mất kết nối làm lý do mặc nhiên chấp nhận mọi bản ghi.

### 5.3. Tổng hợp lên vận đơn và đơn hàng

- **Theo kiện:** A đã giao; B từ chối ở LG-01, sau đó được đưa về kho đích xử lý hoàn.
- **Theo lần giao:** LG-01 có kết quả hỗn hợp, đã ghi đủ kết quả cho hai kiện. B chưa được giao lần hai. Hai bản nhận E-P01 không làm số lần giao tăng thành hai.
- **Theo vận đơn:** giao một phần 1/2 kiện, B đang xử lý hoàn. Không dùng nhãn “hoàn tất giao hàng” nếu nhãn đó tại doanh nghiệp có nghĩa đã giao đủ.
- **Theo đơn hàng:** phần hàng A đã được người nhận nhận; phần hàng B chưa được nhận. Việc hủy phần B, hoàn tiền hàng hoặc điều chỉnh công nợ người bán thuộc quy trình thương mại liên quan, không được tự suy ra chỉ từ bản quét từ chối.

Nếu phần mềm chỉ có một nhãn tổng hợp cho vận đơn, BA phải yêu cầu nhãn đó không che mất tình trạng từng kiện và ngoại lệ đang mở. Có thể trình bày “Giao một phần: A đã giao; B tại kho chờ xử lý hoàn” thay vì ép toàn bộ vận đơn vào một trạng thái của riêng A hoặc riêng B.

## 6. Đối chiếu COD: không cộng bản tin và không bù bằng hàng chưa giao

### 6.1. Tính trên nghiệp vụ duy nhất

Đến 17:30:

```text
COD của cả vận đơn nếu nhận đủ              = 800.000 đồng
COD được phép thu cho phần A đã nhận         = 480.000 đồng
COD của phần B người nhận từ chối            = 320.000 đồng, chưa phát sinh thu
Đã xác nhận thu từ người nhận theo TH-78      = 480.000 đồng
NV-27 khai đã nộp theo KK-18                 = 480.000 đồng
Thu ngân đã xác nhận thực nhận theo TN-18    = 460.000 đồng
Đã thu nhưng chưa được xác nhận nộp đủ        = 480.000 - 460.000 = 20.000 đồng
```

**320.000 đồng của B không phải tiền NV-27 đã thu mà chưa nộp.** Đó là khoản không được thu trong kết quả giao đang xét. **20.000 đồng** mới là chênh lệch giữa số xác nhận đã thu và số xác nhận thực nhận tại quỹ. Không cộng hai khoản thành thiếu quỹ 340.000 đồng. Cũng không lấy 800.000 trừ 460.000 để kết luận trách nhiệm tiền mặt của NV-27.

R10 không làm số thu tăng thành 960.000 đồng. R13 là một lời khai về việc nộp khoản đã thu, không phải một lần thu mới của người nhận. R14 là xác nhận ở đầu nhận tiền nội bộ, không phải kết quả giao hàng thứ hai.

### 6.2. Số liệu theo thời điểm quan sát

| Thời điểm | Được phép thu cho hàng đã nhận | Đã xác nhận thu | Đã có xác nhận thu ngân nhận | Cần thể hiện |
|---|---:|---:|---:|---|
| 10:30 | 480.000 | 480.000 | Chưa có xác nhận | 480.000 đồng đang chờ nộp/đối soát theo quy trình; chưa gọi là thiếu quỹ chỉ vì chưa đến bước nộp |
| 13:45 | 480.000 | 480.000 | Chưa có xác nhận | Không thay đổi do sự kiện kho đến muộn hoặc bản tin thu gửi lại |
| 17:30 | 480.000 | 480.000 | 460.000 | Chênh 20.000 giữa số đã thu và thực nhận; KK-18 và TN-18 chưa khớp |

“Chưa có xác nhận nhận tiền” không đồng nghĩa đã chứng minh không có việc nộp tiền. Khi hiển thị số lũy kế xác nhận bằng 0 ở hai thời điểm đầu, phải kèm trạng thái chưa nhận chứng từ, không diễn đạt thành thu ngân đã xác nhận nhận 0 đồng. Bài không cung cấp hạn chót nộp tiền, nên chưa kết luận NV-27 nộp muộn lúc 13:45.

### 6.3. Hướng xử lý chênh lệch

Mở ngoại lệ gắn với **TH-78, KK-18 và TN-18**, không gắn mơ hồ vào toàn bộ vận đơn. Thu ngân và người phụ trách đối soát cần kiểm tra số thực đếm, liên kết phiếu, việc ghi nhận nhầm ca hoặc phần tiền còn chưa có chứng từ. NV-27 cung cấp chứng từ nộp và giải trình liên quan. Chưa đủ căn cứ kết luận thất thoát do ai hoặc quy kết hành vi.

Chỉ đóng ngoại lệ khi có bằng chứng xử lý được phê duyệt, chẳng hạn xác nhận nhận bổ sung 20.000 đồng hoặc chứng từ điều chỉnh hợp lệ giải thích rõ số đúng. Khi đó cập nhật sổ đối chiếu và giữ liên kết tới dữ kiện ban đầu; không xóa KK-18 hoặc sửa tiền đã thu từ người nhận để làm cho các bảng tự khớp.

## 7. Quy tắc nghiệp vụ rút ra cho kho và giao nhận

### 7.1. Tiếp nhận, đánh giá và cập nhật là các quyết định khác nhau

Một bản tin có thể đã được trung tâm nhận nhưng đang chờ xác minh chứng từ; một sự kiện đã xác minh có thể chỉ bổ sung lịch sử; một sự kiện có thể cập nhật tiền mà không cập nhật trạng thái hàng.

| Tình huống | Quyết định phù hợp | Điều không được làm |
|---|---|---|
| Nhập kho buổi sáng tới sau POD buổi trưa | Bổ sung mốc nhập kho vào đúng chặng, giữ kết quả giao A | Đưa A quay lại “đang ở kho” chỉ vì dữ liệu đến sau |
| E-P01 được gửi lại nguyên vẹn | Ghi nhận lần tiếp nhận lại nếu cần tra cứu; giữ một kết quả giao | Tăng số kiện giao hoặc số lần giao |
| E-C01 được gửi lại nguyên vẹn | Giữ một khoản thu TH-78 | Cộng thêm 480.000 đồng hoặc tạo khoản nợ mới |
| Có yêu cầu xử lý hoàn B | Tạo/theo dõi công việc đưa B về kho theo ủy quyền đã có | Coi B đã được kho nhận hoặc đã về người bán |
| BG-H09 hợp lệ nhưng thiếu quét nhập khu hoàn | Xác định KD-03 đã nhận trách nhiệm giữ B; mở việc hoàn thiện nhận khu xử lý | Kết luận B còn ở xe hoặc bịa một bản quét cho đủ chuỗi |
| Thu ngân nhận 460.000, nhân viên khai 480.000 | Giữ hai dữ kiện, mở chênh lệch 20.000 đồng | Tự sửa phiếu, bù bằng COD chưa thu của B hoặc đổi A thành chưa giao |

### 7.2. Mất kết nối tạo trạng thái chưa đồng bộ, không tạo thêm chuyển động vật lý

Đối với kho và người giao, cần phân biệt ít nhất:

- Đã ghi nhận tại thiết bị, chưa được trung tâm xác nhận tiếp nhận.
- Trung tâm đã nhận dữ liệu, đang kiểm tra điều kiện nghiệp vụ.
- Sự kiện đã được chấp nhận để cập nhật lịch sử hoặc nghĩa vụ liên quan.
- Dữ kiện có vấn đề cần đối chiếu thủ công.

Thông báo trên thiết bị phải cho người vận hành biết cần chờ đồng bộ hay cần làm lại thao tác. Nếu chỉ hiện “lỗi”, nhân viên dễ quét lặp hoặc lập thêm chứng từ. Nhưng việc thiết kế cơ chế truyền tin cụ thể không phải mục tiêu của bài; yêu cầu BA là kết quả nghiệp vụ không bị nhân đôi và người dùng biết trạng thái xác nhận.

Một kho vừa có mạng lại không nên lập tức nhận hàng loạt việc “đi tìm kiện đang ở kho” chỉ từ bản quét cũ. Trước khi phát sinh công việc, phải đối chiếu chặng, kết quả giao đã có và bằng chứng bàn giao. Tương tự, không tự điều thêm nhân viên giao A khi POD đã hợp lệ.

### 7.3. Bổ sung hồ sơ khác với sửa lịch sử cho đẹp

Với B, người phụ trách kho kiểm tra kiện thực tế, khu lưu giữ, BG-H09 và nguyên nhân thiếu quét. Nếu cần ghi nhận bổ sung, hồ sơ phải nêu rõ đó là ghi nhận bổ sung, ai thực hiện, thời điểm thực hiện, bằng chứng tham chiếu và mốc nghiệp vụ được xác nhận. Không thể hiện rằng thiết bị đã quét lúc 13:30 khi không có bản quét đó.

Nếu kiểm tra không tìm thấy B dù bảng kê đã ký, mở ngoại lệ kiểm kê/bàn giao theo trách nhiệm đã nhận; không mặc nhiên quay trách nhiệm về NV-27 hoặc xóa chữ ký nhận. Nếu phát hiện BG-H09 ghi sai mã kiện, đó là một xung đột mới cần xử lý, không còn đúng giả định “bảng kê hợp lệ” của đáp án này.

## 8. Mẫu tiêu chí nghiệm thu có thể dùng để kiểm tra

Các tiêu chí dưới đây là sản phẩm đầu ra theo đúng quy ước tình huống, không thay thế thỏa thuận riêng của doanh nghiệp.

### AC1. Bổ sung mốc đến muộn không làm lùi kết quả giao

**Cho trước:** E-P01 đã được chấp nhận, A có POD-A-21 hợp lệ và trạng thái đã giao.  
**Khi:** trung tâm nhận E-H01 rồi E-W01 với các mốc nghiệp vụ 08:10 và 07:40.  
**Thì:** lịch sử A thể hiện nhập KD-03 → bàn giao NV-27 → ra tuyến → đã giao; trạng thái hiện tại của A vẫn đã giao; không tạo công việc giao lại hoặc tìm A trong kho. Nhật ký vẫn giữ giờ trung tâm nhận thực tế của từng sự kiện.

### AC2. Gửi lại kết quả giao không tăng số lượng

**Cho trước:** R03 đã tạo một kết quả cho A trong LG-01.  
**Khi:** R09 đến với cùng E-P01 và nội dung không đổi.  
**Thì:** A chỉ được tính giao thành công một lần; VD-620 vẫn có 1/2 kiện giao thành công; LG-01 không bị nhân đôi. Có thể tra được việc trung tâm đã nhận lại cùng sự kiện.

### AC3. Gửi lại khoản thu không tăng nghĩa vụ nộp

**Cho trước:** TH-78 đã ghi nhận thu 480.000 đồng từ E-C01.  
**Khi:** R10 được tiếp nhận.  
**Thì:** số thu và nghĩa vụ nộp liên quan TH-78 vẫn là 480.000 đồng, không thành 960.000 đồng; không tạo thêm biên nhận thu cho người nhận.

### AC4. Giao một phần được tổng hợp đúng cấp đối tượng

**Cho trước:** đã được phép giao từng kiện với phần COD xác định; POD-A-21 hợp lệ, TC-B-21 xác nhận từ chối B.  
**Khi:** xử lý kết quả LG-01.  
**Thì:** A đã giao; B giao không thành công và còn do NV-27 giữ tại mốc đó; LG-01 có hai kết quả theo kiện; vận đơn thể hiện giao một phần; số được phép thu cho hàng đã nhận là 480.000 đồng, không phải 800.000 đồng.

### AC5. Khôi phục kết nối không nhân bản tác động nghiệp vụ

**Cho trước:** thiết bị kho đã lưu E-W01, E-W02, E-H01 trong thời gian mất mạng; ứng dụng giao đã lưu E-P01, E-P02, E-C01.  
**Khi:** dữ liệu được tiếp nhận theo đúng các dòng R01–R11 của đề, có bản đến muộn và gửi lại.  
**Thì:** cả hai kiện có lịch sử đúng chặng sau khi xử lý đủ dữ liệu; một lần giao LG-01; một khoản thu TH-78; không phát sinh bàn giao hoặc thu tiền vật lý lần nữa chỉ để hoàn tất đồng bộ. Các mục chưa xác nhận được nhận diện riêng để người dùng xử lý.

### AC6. Thiếu lượt quét không xóa bằng chứng bàn giao hợp lệ

**Cho trước:** BG-H09 liệt kê B và được hai bên xác nhận; chưa có bản quét nhập khu xử lý hoàn.  
**Khi:** tiếp nhận E-R02.  
**Thì:** trách nhiệm giữ B chuyển sang KD-03 theo bảng kê; màn hình còn chỉ rõ thiếu bước nhập khu xử lý hoàn; tạo việc kiểm tra cho kho; không kết luận B đã hoàn đến người bán. Đóng việc bổ sung chỉ khi có kiểm tra và hồ sơ phù hợp chính sách đã thống nhất.

### AC7. Chênh lệch COD không đổi thành chênh lệch hàng

**Cho trước:** đã thu 480.000 đồng theo TH-78; KK-18 khai nộp 480.000; TN-18 thực nhận 460.000.  
**Khi:** đối soát tại 17:30.  
**Thì:** hiển thị chênh lệch 20.000 đồng chưa giải quyết; không cộng 320.000 đồng của B vào số tiền đã thu; không đánh dấu đã nộp đủ; không thay đổi trạng thái giao A hoặc chủ thể giữ B vì chênh tiền.

### AC8. Ảnh chụp quá khứ không dùng thông tin chưa đến

**Cho trước:** cần tái hiện màn hình trung tâm tại 10:30.  
**Khi:** lập báo cáo theo thời điểm nhận dữ liệu.  
**Thì:** có kết quả giao A/B và TH-78, chưa thể hiện E-H01, E-W01, E-W02, E-R01 như thông tin đã có lúc đó. Báo cáo hồi cứu có thể thêm các mốc này nhưng phải phân biệt rõ với thông tin đã biết tại 10:30.

### AC9. Bản tin cùng mã nhưng khác nội dung không bị gộp âm thầm

**Cho trước:** TH-78 đã được xác nhận thu 480.000 đồng.  
**Khi:** xuất hiện một bản khác dùng cùng E-C01 nhưng mang số tiền khác.  
**Thì:** hệ thống không cộng thêm, không ghi đè tự động và không coi là gửi lại nguyên vẹn; mở xung đột để đối soát nguồn và chứng từ. Tiêu chí này là ca kiểm tra mở rộng, không phải một sự kiện bổ sung vào nhật ký của đề.

## 9. Bàn giao kết quả phân tích cho các bên vận hành

Một kết quả tái dựng tốt không chỉ là sơ đồ thời gian. Nó cần dẫn tới công việc cụ thể và điều kiện đóng rõ ràng.

| Bên tiếp nhận | Kết luận cần dùng | Việc cần làm | Điều kiện đóng |
|---|---|---|---|
| Điều phối giao | A đã giao; B kết thúc LG-01 bằng từ chối và đã về KD-03 | Không điều giao lại A; theo dõi phương án xử lý B theo thẩm quyền | Có bước xử lý B tiếp theo được xác nhận; không đóng toàn bộ vận đơn chỉ từ POD của A |
| Kho KD-03 | Đã nhận B theo BG-H09; thiếu quét nhập khu xử lý hoàn | Xác minh kiện, vị trí lưu và hoàn thiện hồ sơ nhập khu xử lý | Hồ sơ bổ sung có bằng chứng và người chịu trách nhiệm; nếu không tìm được B thì chuyển sang ngoại lệ kiểm kê, không đóng giả |
| Đối soát và thu ngân | Thu 480.000; thực nhận 460.000; chênh 20.000 | Đối chiếu TH-78, KK-18, TN-18 với NV-27, xử lý chứng từ liên quan | Chênh lệch được giải thích/xử lý bằng chứng từ hợp lệ và sổ đã cập nhật |
| Chăm sóc khách hàng | Đã nhận A; từ chối B; B ở kho đích chờ xử lý | Thông tin đúng phần đã giao/chưa nhận, không báo giao đủ hoặc hoàn xong | Có kết quả xử lý phần B được cập nhật theo quy trình |
| Phụ trách dữ liệu vận hành | Kho có thời gian mất kết nối; hai bản tin gửi lại không tạo tác động mới | Kiểm tra việc đồng bộ đủ và việc cảnh báo có hữu ích cho kho, người giao hay không | Không còn bản ghi nghiệp vụ của chặng này đang treo không rõ nguyên nhân; ngoại lệ thực sự vẫn được theo dõi riêng |

**Bản tóm tắt mẫu tại 17:30:**

> VD-620 gồm hai kiện. K-620-A đã giao trong LG-01, xác nhận thu hộ 480.000 đồng. K-620-B bị từ chối trong cùng lần giao, đã được KD-03 nhận bàn giao lúc 13:30 theo BG-H09, chưa hoàn thiện lượt quét nhập khu xử lý hoàn và chưa có bằng chứng hoàn tới người bán. Các bản tin gửi lại không tạo thêm lần giao hoặc khoản thu. Thu ngân xác nhận nhận 460.000 đồng, còn chênh 20.000 đồng đang đối chiếu với KK-18. Vận đơn là giao một phần, chưa thể đóng toàn bộ quy trình.

Tự kiểm tra bài làm bằng bốn câu hỏi: **Mỗi kết luận đang nói về đúng đối tượng chưa? Có bằng chứng nào chứng minh việc chuyển trách nhiệm không? Có nhầm giờ nhận dữ liệu với giờ nghiệp vụ không? Có cộng tiền hoặc đếm lần giao theo số bản tin không?** Nếu trả lời được bằng mã kiện, lần giao và chứng từ cụ thể, bản tái dựng mới đủ dùng để thống nhất quy tắc chuyển trạng thái và nghiệm thu vận hành.

### Vì sao chọn cách thiết kế sản phẩm mẫu này?

1. **Tách hai trục thời gian:** bảng hành trình dùng mốc nghiệp vụ để kể diễn biến đã được xác minh; bảng ảnh chụp chỉ dùng thông tin tới trung tâm trước hạn quan sát. Nhờ vậy có thể giải thích quyết định của điều phối lúc 10:30 mà không gán cho họ thông tin đến lúc 12:18.
2. **Tách trạng thái hàng, trách nhiệm giữ và công việc còn thiếu:** BG-H09 đủ xác nhận kho nhận B theo quy ước, nhưng chưa đóng bước nhập khu xử lý hoàn. Cách tách này tránh vừa báo sai B ở trên xe vừa che mất việc kho cần làm.
3. **Tách kết quả giao và sổ COD:** POD xác nhận A đã giao, TH-78 xác nhận khoản thu, TN-18 xác nhận đầu nhận tiền nội bộ. Mỗi loại chứng từ chỉ giải quyết đúng nghĩa vụ của nó, nên chênh tiền không làm mất kết quả giao và bản quét hàng không tự xác nhận đã nộp tiền.
4. **Đặt ngoại lệ vào đúng hồ sơ:** thiếu quét liên kết B/BG-H09; chênh tiền liên kết TH-78/KK-18/TN-18. Mỗi việc có chủ trì và bằng chứng đóng riêng, không dùng nhãn “đã xử lý vận đơn” để đóng đồng loạt hai vấn đề độc lập.

Nhánh biên cần giữ lại trong thiết kế là **cùng mã sự kiện nhưng khác nội dung** ở AC9: không áp dụng quy tắc bỏ trùng nguyên vẹn. Nếu BG-H09 hoặc POD bị phát hiện sai mã kiện, phải mở xác minh chứng từ và đánh giá lại kết luận liên quan; không tiếp tục dùng đáp án của nhánh bằng chứng hợp lệ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy R07 nhận lúc 12:20 để đổi A thành “ở KD-03” | Nhầm giờ nhận bản tin với một lần di chuyển mới; kho bị giao việc đi tìm kiện đã giao | Đặt E-W01 vào mốc 07:40 của chặng cũ; giữ POD-A-21 và trạng thái đã giao nếu không có chứng từ mới phủ định |
| Cộng R05 và R10 thành 960.000 đồng | Đếm bản nhận thay cho khoản thu; nghĩa vụ nộp bị tăng gấp đôi | Đối chiếu E-C01 và TH-78, giữ một khoản 480.000 đồng; bản gửi lại chỉ bổ sung dấu vết tiếp nhận |
| Đánh dấu VD-620 giao đủ vì A có POD | Không phân biệt vận đơn với kiện; chăm sóc khách hàng báo sai kết quả của B | Tổng hợp từ hai kiện: A đã giao/B từ chối; hiển thị giao một phần và tình trạng xử lý B |
| Dùng YC-H09 để kết luận B đã ở kho | Nhầm yêu cầu công việc với bàn giao thực tế; không xác định được ai đang giữ hàng | Chỉ ghi yêu cầu ở mốc 10:12; chuyển trách nhiệm sang KD-03 khi có E-R02/BG-H09 hợp lệ |
| Thiếu quét nhập khu hoàn nên kết luận B còn ở xe | Coi một nguồn dữ liệu là bằng chứng duy nhất; bỏ qua bảng kê đã ký | Tách “KD-03 đã nhận B” khỏi “chưa hoàn thiện nhập khu hoàn”; mở việc kiểm tra vị trí và hồ sơ, không tạo lượt quét quá khứ không có thật |
| Lấy 800.000 trừ 460.000 rồi báo thiếu quỹ 340.000 đồng | Trộn COD dự kiến của hàng bị từ chối với tiền đã thu; quy trách nhiệm sai | Chỉ đối chiếu 480.000 đã thu với 460.000 thực nhận: chênh 20.000; giữ 320.000 của B ở nhóm chưa phát sinh thu |
| Báo cáo tại 10:30 đã có BG-51 và YC-H09 | Dùng kết luận hồi cứu như thông tin từng có; đánh giá sai quyết định điều phối | Lọc theo giờ trung tâm nhận cho ảnh chụp 10:30; nếu thêm lịch sử hoàn chỉnh thì đặt ở cột hồi cứu tách biệt |

## Bài thực hành

Bốn bài dưới đây **độc lập với nhau và với VD-620**; không cộng dữ liệu giữa các bài. Mọi thời điểm thuộc ngày giả lập **19/06/2026**, giờ Việt Nam. Hàng là đồ gia dụng thông thường; đồng hồ không có sai lệch đã biết. Những chứng từ được nêu là hợp lệ thì đã đủ mã kiện, lần giao và xác nhận theo quy ước của bài; thông tin không được cung cấp phải giữ là chưa biết.

### Bài 1. Đặt mốc đến muộn vào đúng chặng

**Đầu vào:** VD-811 có một kiện K-811, một lần giao LG-811. Trung tâm nhận các dữ kiện sau:

| Sự kiện | Giờ nghiệp vụ | Giờ trung tâm nhận | Bằng chứng |
|---|---|---|---|
| Nhận K-811 tại kho KD-04 | 07:50 | 11:10 | QN-811 hợp lệ |
| KD-04 bàn giao K-811 cho NV-31 | 08:20 | 11:12 | BG-811 có hai bên xác nhận |
| Người nhận nhận K-811 trong LG-811 | 10:00 | 10:02 | POD-811 hợp lệ |

Không có dữ kiện K-811 quay về kho; bài không xét COD.

**Đầu ra yêu cầu:** Lập chuỗi ba mốc hồi cứu; nêu kết quả hiển thị tại 10:05 và 11:15; xác định có được tạo việc tìm K-811 trong kho chỉ từ hai bản đến muộn không và giải thích.

### Bài 2. Phân biệt bản gửi lại và kết quả giao một phần

**Đầu vào:** DH-812/VD-812 gồm K-812-X và K-812-Y, giao trong LG-812 bởi NV-36. Người bán cho phép nhận riêng, COD X là 150.000 đồng, Y là 90.000 đồng. Tất cả dữ kiện dưới đây đã tới trung tâm lúc 10:30:

| Bản nhận | Mã sự kiện | Nội dung |
|---|---|---|
| N1 | P-X | Nhận X, POD-X-812 hợp lệ |
| N2 | P-Y | Từ chối Y, TC-Y-812 hợp lệ; NV-36 vẫn giữ Y |
| N3 | C-X | Thu 150.000 đồng cho X theo TH-X-812 |
| N4 | C-X | Gửi lại nguyên vẹn N3 từ cùng nguồn |
| N5 | P-X | Gửi lại nguyên vẹn N1 từ cùng nguồn |

Chưa có chứng từ nộp tiền hay bàn giao Y về kho.

**Đầu ra yêu cầu:** Đếm bản nhận/sự kiện duy nhất/lần giao; lập kết quả từng kiện và vận đơn; tính COD được phép thu cho phần đã nhận, đã xác nhận thu và trạng thái nộp tiền. Viết một tiêu chí nghiệm thu cho N4/N5.

### Bài 3. Bàn giao đã có nhưng lượt quét chưa có

**Đầu vào:** NV-38 đang giữ K-813 sau lần giao LG-813 bị người nhận từ chối lúc 11:40, biên bản hợp lệ đã tới trung tâm lúc 11:41. Yêu cầu đưa kiện về KD-05 phát sinh 11:50, trung tâm nhận 11:51. BG-H813 xác nhận NV-38 bàn giao K-813 cho KD-05 lúc 12:00, hai bên đã ký; trung tâm chỉ nhận bảng kê lúc 12:20 vì kết nối gián đoạn. Đến 12:30 vẫn thiếu quét nhập khu xử lý hoàn. Theo quy ước riêng của bài, bảng kê hợp lệ đủ xác lập chuyển trách nhiệm; quét nhập khu là bước kho phải hoàn thiện riêng. Không có chứng từ hoàn đến người bán.

**Đầu ra yêu cầu:** Nêu chủ thể giữ kiện theo thông tin trung tâm có tại 12:10 và 12:25, cùng kết luận hồi cứu về mốc 12:00. Soạn phiếu ngoại lệ gồm công việc, chủ trì, bằng chứng cần bổ sung, điều kiện đóng và nhánh xử lý nếu kho kiểm tra không tìm thấy kiện.

### Bài 4. Tổng hợp quy tắc cho một ca mất kết nối

**Đầu vào:** DH-815/VD-815 gồm K-815-A và K-815-B; được phép nhận từng kiện, COD lần lượt 210.000 và 140.000 đồng. Hai kiện thuộc một lần giao LG-815 do NV-41 thực hiện. Cùng mã sự kiện từ cùng nguồn trong bảng là bản gửi lại nguyên vẹn. Nhật ký này chỉ bao phủ các nghiệp vụ được liệt kê:

| Bản nhận | Mã sự kiện | Giờ nghiệp vụ | Giờ trung tâm nhận | Nội dung và chứng từ |
|---|---|---|---|---|
| Q1 | P-A815 | 09:30 | 09:45 | A đã nhận, POD-A815 hợp lệ |
| Q2 | P-B815 | 09:31 | 09:45 | B bị từ chối, TC-B815 hợp lệ; NV-41 còn giữ B |
| Q3 | C-A815 | 09:32 | 09:45 | Thu 210.000 đồng, TH-A815 |
| Q4 | H-815 | 08:10 | 12:00 | KD-04 giao đủ A/B cho NV-41, BG-815 hợp lệ |
| Q5 | C-A815 | 09:32 | 12:02 | Gửi lại nguyên vẹn Q3 |
| Q6 | R-B815 | 13:10 | 13:15 | KD-04 nhận B theo BG-H815 hợp lệ, chuyển trách nhiệm giữ kiện |
| Q7 | M-K815 | 17:00 | 17:01 | NV-41 khai nộp 210.000 đồng theo KK-815 |
| Q8 | M-T815 | 17:05 | 17:06 | Thu ngân xác nhận thực nhận 200.000 đồng theo TN-815 |

Thiết bị kho mất kết nối trong buổi sáng nên Q4 đến muộn. Đến 17:30, chưa có quét nhập khu xử lý hoàn của B, chưa có chứng từ cho 10.000 đồng chênh lệch, chưa có lần giao thứ hai và chưa có hoàn tới người bán. Không có hạn chót nộp tiền trong dữ kiện. Bảng kê có hai bên xác nhận đủ chuyển trách nhiệm; bước nhập khu phải theo dõi riêng.

**Đầu ra yêu cầu:**

1. Đếm bản nhận và sự kiện duy nhất; lập ảnh chụp trạng thái hàng/COD tại 10:00 và 17:30, không dùng thông tin tương lai.
2. Lập bảng bốn quy tắc cho: Q4 đến muộn, Q5 gửi lại, Q6 thiếu quét và Q7/Q8 lệch tiền. Mỗi quy tắc có điều kiện, kết quả và công việc nếu còn ngoại lệ.
3. Viết bốn tiêu chí Cho trước–Khi–Thì tương ứng, với số lượng, số tiền hoặc chứng từ kiểm tra được. Không dùng chênh lệch tiền để sửa kết quả giao A.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1

Hồi cứu: **07:50 nhận tại KD-04 → 08:20 bàn giao NV-31 → 10:00 người nhận nhận K-811**. Thứ tự này có cả chứng từ nhập và bàn giao, không chỉ dựa vào giờ ghi trên thiết bị.

- Tại **10:05**, trung tâm đã có POD-811 nên ghi nhận đã giao theo bằng chứng hợp lệ, kèm khoảng trống lịch sử nhập/bàn giao chưa tới; không trình bày như đã nhận BG-811.
- Tại **11:15**, hai mốc đầu đã được bổ sung, K-811 vẫn đã giao. Không tạo việc tìm kiện trong kho, vì bản đến muộn chứng minh một chặng trước giao, không chứng minh kiện quay lại.

### Đáp án bài 2

Có **5 bản nhận, 3 sự kiện duy nhất, 1 lần giao LG-812**. N4 lặp C-X; N5 lặp P-X, nên không tăng số thu hoặc lần giao. X đã giao; Y từ chối và còn do NV-36 giữ; VD-812/DH-812 nhận một phần, không được báo giao đủ hoặc tự hủy phần Y.

COD được phép thu cho hàng đã nhận = đã xác nhận thu = **150.000 đồng**. Khoản **90.000 đồng** của Y chưa phát sinh thu. Chưa có chứng từ nộp tiền, nên ghi “chờ xác nhận nộp/đối soát”; không kết luận thu ngân đã xác nhận 0 đồng hoặc nhân viên đang thiếu quỹ.

**Tiêu chí:** Cho trước P-X và C-X đã được chấp nhận, Khi N4 và N5 tới nguyên vẹn, Thì chỉ có một kết quả giao X trong LG-812, một khoản TH-X-812 trị giá 150.000 đồng và VD-812 vẫn có 1/2 kiện giao thành công. Giữ dấu vết tiếp nhận lại để tra cứu, vì gửi lại là hành vi truyền dữ liệu chứ không phải nghiệp vụ mới.

### Đáp án bài 3

| Góc nhìn | Kết luận có thể đưa ra | Lý do |
|---|---|---|
| Trung tâm tại 12:10 | Theo thông tin đã có, NV-38 vẫn là chủ thể giữ kiện được xác nhận gần nhất; việc đưa về kho chưa được trung tâm xác nhận hoàn thành | Mới có biên bản từ chối và yêu cầu xử lý; BG-H813 chưa tới |
| Trung tâm tại 12:25 | KD-05 đã nhận trách nhiệm; còn thiếu công đoạn nhập khu xử lý hoàn | BG-H813 đã tới lúc 12:20 và hợp lệ theo quy ước |
| Hồi cứu sau khi nhận BG-H813 | Mốc chuyển trách nhiệm nghiệp vụ là 12:00 | Không đổi mốc đó thành 12:20 và không nói điều hành đã biết lúc 12:00 |

**Phiếu ngoại lệ:** Gắn K-813/BG-H813, giao phụ trách kho KD-05 kiểm tra kiện và vị trí lưu, đối chiếu bảng kê, xác minh vì sao thiếu quét, hoàn thiện hồ sơ ghi nhận bổ sung theo chính sách. Hồ sơ phải chỉ rõ người lập, thời điểm lập thực tế và bằng chứng; không mô tả một lượt quét trước đây chưa từng có. Chỉ đóng khi kiểm tra xác nhận được kiện/vị trí và có hồ sơ nhập khu hợp lệ. Nếu không tìm thấy kiện, chuyển sang ngoại lệ kiểm kê/bàn giao thuộc trách nhiệm kho đã nhận; không xóa bảng kê hay tự trả trách nhiệm về NV-38. Chưa thể kết luận đã hoàn đến người bán.

### Đáp án bài 4

Có **8 bản nhận, 7 sự kiện duy nhất**; Q5 lặp Q3. Các dòng không tạo thêm lần giao ngoài LG-815.

| Ảnh chụp | Hàng và trách nhiệm giữ | COD và việc còn mở |
|---|---|---|
| 10:00 | A đã giao; B từ chối, NV-41 giữ B. VD-815 giao một phần, 1/2 kiện. BG-815 chưa tới trung tâm, nên còn thiếu bằng chứng bàn giao đầu tuyến trong màn hình lúc đó | Được phép thu cho phần đã nhận 210.000; đã thu 210.000; chưa có xác nhận nộp, chưa kết luận thiếu quỹ |
| 17:30 | A vẫn đã giao; B do KD-04 giữ theo BG-H815, thiếu quét nhập khu xử lý hoàn. Lịch sử có bàn giao đầu tuyến 08:10 sau khi Q4 tới; vẫn một LG-815, chưa hoàn B tới người bán | Đã thu 210.000; khai nộp 210.000; thực nhận 200.000; chênh **10.000 đồng** mở đối soát. 140.000 của B là chưa thu, không cộng thành thiếu 150.000 |

| Điều kiện | Kết quả cần giữ | Công việc còn lại |
|---|---|---|
| Q4 hợp lệ, mốc trước kết quả giao | Thêm BG-815 ở 08:10; A không quay về kho, B không quay về trạng thái đầu tuyến | Bổ sung liên kết bằng chứng, không yêu cầu giao/bàn giao vật lý lại |
| Q5 cùng nguồn/mã/nội dung với Q3 | Một khoản TH-A815, tổng thu 210.000 | Giữ dấu vết nhận lại, không mở khoản thu mới |
| Q6 có BG-H815 nhưng chưa có quét nhập khu | KD-04 giữ B; công đoạn nhập khu còn thiếu; chưa hoàn tới người bán | Kho kiểm tra vị trí, hoàn thiện hồ sơ bổ sung; nếu không tìm được thì mở ngoại lệ kiểm kê |
| Q7 khai 210.000 nhưng Q8 thực nhận 200.000 | Chênh 10.000 chưa giải quyết; trạng thái hàng không đổi | Thu ngân/đối soát đối chiếu TH-A815, KK-815, TN-815 với NV-41; đóng khi có chứng từ xử lý hợp lệ |

Bốn tiêu chí nghiệm thu tương ứng:

1. **Cho trước** A có POD-A815 hợp lệ, **Khi** Q4 đến lúc 12:00, **Thì** lịch sử thêm mốc bàn giao 08:10 theo BG-815, A vẫn đã giao và không phát sinh việc tìm A tại kho. Giờ nhận Q4 vẫn là 12:00 để giải thích ảnh chụp 10:00.
2. **Cho trước** Q3 đã ghi TH-A815 210.000 đồng, **Khi** Q5 tới nguyên vẹn, **Thì** chỉ còn một khoản thu 210.000 và một LG-815, không tăng thành 420.000 đồng hoặc hai lần giao.
3. **Cho trước** BG-H815 hợp lệ và chưa có quét nhập khu, **Khi** Q6 được tiếp nhận, **Thì** KD-04 nhận trách nhiệm giữ B ở mốc 13:10; việc nhập khu vẫn mở và liên kết B/BG-H815; không đánh dấu hoàn tới người bán.
4. **Cho trước** đã thu 210.000, **Khi** có KK-815 khai 210.000 và TN-815 thực nhận 200.000, **Thì** hiển thị chênh 10.000, không bù 140.000 chưa thu của B, không tự báo nộp đủ và không thay kết quả giao A. Chỉ đóng đối soát bằng chứng từ bổ sung hoặc điều chỉnh được phê duyệt, vì hai đầu tiền hiện chưa khớp.

</details>

## Câu hỏi tự kiểm tra

1. Một sự kiện đến muộn khác một lần hàng di chuyển mới ở điểm nào?
2. Vì sao hai bản tin cùng kiện, cùng loại thao tác nhưng khác chứng từ chưa đủ căn cứ để gộp trùng?
3. POD hợp lệ có chứng minh thu ngân đã nhận COD không? Cần đối chiếu thêm những loại bằng chứng nào?
4. Khi bản ghi có giờ thiết bị mâu thuẫn với bảng kê đã ký, vì sao không nên chỉ sắp xếp theo giờ thiết bị?
5. Một vận đơn giao một phần có đồng nghĩa đơn hàng đã bị hủy phần còn lại hoặc hàng từ chối đã hoàn tới người bán không?
6. “Đã nhận dữ liệu”, “đã chấp nhận nghiệp vụ” và “đã hoàn tất công việc vận hành” khác nhau thế nào khi thiếu kết nối?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Sự kiện đến muộn là thông tin trung tâm nhận sau về việc đã xảy ra; lần di chuyển mới cần nghiệp vụ và bằng chứng mới đúng chặng. Vì vậy một quét nhập trước giao chỉ bổ sung lịch sử, không tự chứng minh hàng quay về kho.
2. Cùng kiện có thể được nhập lại sau giao thất bại hoặc nhận tại kho khác. Phải xét nguồn, mã sự kiện, lần giao, chặng, chứng từ và nội dung; gộp chỉ theo mã kiện/loại thao tác có thể xóa một lần bàn giao thật. Cùng mã nhưng nội dung khác phải mở xung đột, không gộp âm thầm.
3. Không. POD chứng minh kết quả giao theo chính sách, biên nhận thu hộ chứng minh khoản thu từ người nhận, còn phiếu thực nhận của thu ngân và bảng kê nộp phục vụ đối chiếu tiền nội bộ. Các nghĩa vụ này có thể hoàn thành ở những thời điểm khác nhau.
4. Giờ thiết bị có thể sai hoặc thao tác có thể được ghi bổ sung; thứ tự giờ không tự xác nhận tính đúng của chứng từ. Giữ nguyên hai nguồn, xác minh người lập, mốc nghiệp vụ và mã đối tượng trước khi cập nhật kết luận; không tự sửa giờ cho khớp.
5. Không. Kết quả giao theo kiện, quyết định thương mại về đơn và bàn giao hoàn tới người bán là các nghiệp vụ riêng. Muốn hủy hoặc xác nhận hoàn phải có thẩm quyền và bằng chứng tương ứng, không suy từ một bản tin từ chối.
6. Đã nhận dữ liệu chỉ xác nhận trung tâm có bản tin; chấp nhận nghiệp vụ cần kiểm tra bằng chứng/quy tắc; hoàn tất vận hành cần công việc thực tế và hồ sơ đủ điều kiện đóng. Ví dụ, trung tâm đã chấp nhận bảng kê kho nhận B nhưng bước nhập khu xử lý hoàn vẫn chưa xong, nên không thể gộp ba trạng thái thành một nhãn “thành công”.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết luận chỉ rõ đang nói về đơn, vận đơn, kiện hay lần giao; không dùng POD của một kiện để báo giao đủ vận đơn.
- [ ] Nhật ký giữ riêng giờ nghiệp vụ và giờ trung tâm nhận, cùng ngày/múi giờ đã chốt; ảnh chụp quá khứ không dùng dữ liệu đến sau hạn.
- [ ] Có đối chiếu mã sự kiện, nguồn và chứng từ trước khi gộp bản nhận; cùng mã khác nội dung được mở xác minh.
- [ ] Chặng nhập kho đến muộn được thêm vào lịch sử, không làm kiện đã giao quay lại kho hoặc tạo việc giao lại sai.
- [ ] Mỗi chuyển trách nhiệm giữ kiện có bảng kê/chứng từ phù hợp; yêu cầu xử lý hoàn không được coi là đã bàn giao.
- [ ] Thiếu quét nhập khu có công việc và chủ trì cụ thể; không tạo lượt quét quá khứ không có thật hoặc xóa trách nhiệm đã ký nhận.
- [ ] Giao một phần có quy tắc cho phép và phân bổ COD theo phần hàng, với kết quả riêng cho mỗi kiện trong đúng lần giao.
- [ ] Sổ COD tách khoản được phép thu, đã thu, khai nộp và thực nhận; không cộng bản gửi lại hoặc bù bằng COD chưa thu.
- [ ] Mỗi ngoại lệ hàng/tiền có liên kết bằng chứng và điều kiện đóng riêng; không quy kết lỗi cá nhân khi chưa xác minh.
- [ ] Tiêu chí nghiệm thu kiểm tra được cả số kiện, số lần giao, số tiền và công việc còn mở sau khôi phục kết nối, không chỉ kiểm tra nhãn trạng thái cuối.

## Ghi nhớ

Tái dựng hành trình không phải sắp xếp mọi bản tin rồi lấy dòng cuối. Hãy xác minh sự kiện duy nhất, gắn đúng kiện/lần giao/chứng từ, dựng quan hệ nghiệp vụ và giữ riêng góc nhìn điều hành tại từng thời điểm. Hàng đã giao, trách nhiệm giữ hàng, công việc nhập kho và nghĩa vụ COD phải có kết luận riêng; điều chưa biết tiếp tục được theo dõi như điều chưa biết.

## Tài liệu tham khảo

1. [GS1 EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/)
   - Tra cứu mô hình sự kiện truy xuất và các trường `eventTime`, `recordTime`, địa điểm, đối tượng để phân biệt thời gian diễn biến với thời gian ghi nhận. Khi áp dụng phải chốt ý nghĩa từng mốc của hệ thống cụ thể, không mặc định mọi “giờ nhận” nội bộ đều là `recordTime` theo chuẩn.
2. [GS1 Core Business Vocabulary (CBV) Standard, Release 2.0](https://ref.gs1.org/standards/cbv/)
   - Tra cứu từ vựng bước nghiệp vụ và tình trạng hàng để thống nhất cách gọi khi nhận, giữ, xuất hoặc trả hàng giữa các bên vận hành; không dùng từ vựng chuẩn thay cho điều kiện bàn giao riêng của doanh nghiệp.
3. [CloudEvents Specification, Version 1.0](https://github.com/cloudevents/spec/blob/v1.0/spec.md)
   - Tra cứu ý nghĩa `source` và `id`, tính duy nhất của cặp định danh và trường hợp gửi lại sự kiện; dùng để làm rõ yêu cầu không nhân đôi tác động nghiệp vụ, không đi sâu thiết kế truyền tin.

Các nguồn trên hỗ trợ mô tả sự kiện và thống nhất thuật ngữ. Chúng không quy định mức COD, chính sách nhận từng kiện, điều kiện POD hay quyền đóng ngoại lệ của tình huống; những nội dung đó phải được doanh nghiệp xác nhận.
