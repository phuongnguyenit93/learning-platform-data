# Thực hành khôi phục hành trình khi xe gặp sự cố trước điểm trung chuyển

> **Trọng tâm bài học:** Lập phương án khôi phục hành trình theo từng kiện khi xe gặp sự cố trước hub, từ kiểm đếm, bàn giao cứu viện đến đối soát và xếp chuyến nối. **Nguyên tắc cốt lõi:** Chỉ chuyển trách nhiệm và trạng thái khi có bằng chứng phù hợp; xe đến hub, dữ liệu đồng bộ và hàng đủ điều kiện đi tiếp là ba việc khác nhau.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn, kiện, chặng trung chuyển và lần giao khách hàng trong cùng một sự cố.
- Lập bảng cân đối số kiện, khối lượng, vị trí và người giữ hàng trước và sau chuyển tải.
- Tính giờ sẵn sàng có điều kiện và xác định chuyến nối khả thi theo hạn nhận hàng.
- Xử lý quét trùng, quét sai chặng và nhật ký ngoại tuyến đến muộn mà không viết lại lịch sử.
- Soạn hồ sơ khôi phục và tiêu chí nghiệm thu, tách COD dự kiến khỏi tiền thực thu và giữ ngoại lệ chưa đủ bằng chứng ở trạng thái mở.

Một xe dừng trước điểm trung chuyển không chỉ làm trễ giờ xe. Nó làm thay đổi nơi hàng đang nằm, người chịu trách nhiệm, chuyến nối tiếp có thể bắt kịp và bằng chứng cần có cho từng lần bàn giao. Khôi phục tốt là đưa hàng trở lại một hành trình khả thi mà vẫn chứng minh được từng kiện đã đi đâu, do ai giữ và còn chờ xử lý việc gì.

Bài thực hành này tập trung vào phân tích nghiệp vụ vận tải và trung chuyển: quyết định chuyển tải, lập lại bảng kê, khôi phục nhật ký quét mã và xác định điều kiện nghiệm thu. Đây không phải hướng dẫn sửa chữa hoặc vận hành kỹ thuật phương tiện. Tình huống chỉ có hàng thông thường được phép vận chuyển; việc đánh giá an toàn phương tiện, điểm dừng và thao tác hàng thuộc quy trình của đơn vị vận tải có thẩm quyền.

Sau bài học, người học cần lập được phương án khôi phục cho từng kiện thay vì chỉ đổi biển số xe trên chuyến, phân biệt bàn giao thực tế với dữ liệu đến muộn, và chứng minh rằng không có kiện hoặc tiền COD nào bị ghi nhận hai lần.

## 1. Dữ kiện của bài thực hành

Toàn bộ mã, giờ, khối lượng và quy tắc dưới đây là giả định dùng riêng cho bài học. Không suy chúng thành chính sách chung của các doanh nghiệp logistics.

### 1.1. Hành trình trước sự cố

Ngày nghiệp vụ là ngày D, cùng một múi giờ. Xe `X01` thực hiện chặng `L01` từ kho `W01` đến hub trung chuyển `H01` theo chuyến `C01`.

- Xe xuất phát lúc 12:00; kế hoạch đến H01 lúc 14:20.
- Lúc 13:40, xe gặp sự cố và không được tiếp tục chạy cho đến khi đơn vị vận tải xác nhận đủ điều kiện.
- Điểm sự cố `S01` nằm trước H01. S01 đã được điều hành xác nhận là điểm được phép bàn giao trong tình huống này. S01 không phải H01 và không phải điểm giao khách hàng.
- Bảng kê gốc `M01` đã được chốt lúc xuất phát, gồm 10 kiện. Đối chiếu ban đầu lúc 13:50 thấy đủ 10 kiện, chưa có bàn giao cho bên khác.
- Đến thời điểm sự cố, không kiện nào được giao cho người nhận cuối và không có tiền COD nào đã thu.

Xe cứu viện `R02` có thể đến S01 lúc 14:10. Điều hành đã xác nhận R02 trống, phù hợp với hàng, có giới hạn cho lần điều chuyển này là 12 kiện và 70 kg. Các điều kiện về kích thước và khả năng xếp hàng đã được xác nhận riêng; không coi kiểm tra số kiện và khối lượng là toàn bộ kiểm tra an toàn tải.

Trong tình huống đã được phê duyệt này, việc kiểm đếm và bàn giao kéo dài từ 14:10 đến 14:30. Chạy từ S01 đến H01 mất 45 phút. Tiếp nhận và đối soát tại H01 dự kiến mất 15 phút tính từ khi xe đến, bao gồm xử lý các ngoại lệ dữ liệu nếu hoàn thành kịp. Đây là thời lượng kế hoạch, không tự động tạo ra bằng chứng đã tiếp nhận.

### 1.2. Quan hệ đơn hàng, vận đơn và kiện

| Đơn hàng | Vận đơn | Kiện | Khối lượng từng kiện | Nhánh sau H01 | COD theo vận đơn |
|---|---|---|---|---|---:|
| DH401 | VD401 | K01, K02, K03 | 6, 4, 5 kg | Bắc | 1.200.000 đồng |
| DH402 | VD402 | K04, K05 | 8, 7 kg | Đông | 0 đồng |
| DH403 | VD403A | K06, K07 | 5, 5 kg | Đông | 500.000 đồng |
| DH403 | VD403B | K08 | 3 kg | Đông | 300.000 đồng |
| DH404 | VD404 | K09, K10 | 10, 7 kg | Nam | 0 đồng |

Có **4 đơn hàng, 5 vận đơn, 10 kiện, tổng 60 kg**. DH403 có hai vận đơn, vì vậy không được suy một đơn luôn chỉ có một vận đơn. COD của DH403 đã được phân bổ rõ cho từng vận đơn; không ghi lại 800.000 đồng ở cả VD403A lẫn VD403B.

Quy tắc được chủ hàng chấp thuận trong bài:

- Được tách các kiện của một vận đơn sang các chặng trung chuyển khác nhau để xử lý sự cố, nhưng phải giữ liên kết vận đơn gốc.
- Chưa có chấp thuận giao một phần cho người nhận cuối. Việc K09 được trung chuyển trước K10 không cho phép kết luận đã giao một phần DH404.
- COD chỉ được thu khi giao đủ kiện của vận đơn tương ứng, có bằng chứng giao hàng hợp lệ và xác nhận số tiền theo quy trình giao nhận. Chưa đủ kiện thì chưa đủ điều kiện ghi nhận hoàn tất thu COD của vận đơn đó.
- Bài này chưa phát sinh chuyến giao cuối hoặc lần giao khách hàng. Một lần bàn giao giữa hai xe không phải một lần giao khách hàng thất bại hay thành công.

### 1.3. Kiện cần giữ lại và các chuyến nối

Lúc 14:18, phát hiện bao ngoài K10 bị rách. Chưa có kết luận về chất lượng hàng bên trong. Theo quy tắc tình huống, K10 phải được giữ riêng tại S01 để kiểm tra; không được tự đóng lại rồi chuyển tiếp khi chưa có quyết định của người có thẩm quyền.

Người phụ trách xe X01, mã `NV-X`, tiếp tục chịu trách nhiệm giữ K10 tại vị trí đã được kiểm soát ở S01. Người nhận hàng trên R02 là `NV-R`. K10 không được mặc nhiên đi cùng xe X01 đến nơi sửa chữa. Nếu phải đổi vị trí giữ hàng thì cần một bàn giao và cập nhật vị trí riêng, ngoài phạm vi phương án hiện tại.

| Nhánh | Hạn kiện sẵn sàng lên chuyến tại H01 | Giờ xe rời H01 | Phương án dự phòng được phép |
|---|---|---|---|
| Bắc | 15:00 | 15:10 | Hạn sẵn sàng 16:40, xe rời 16:50 cùng ngày |
| Đông | 15:35 | 15:45 | Chưa có chuyến khác được xác nhận trong bài |
| Nam | 15:50 | 16:00 | Chưa có chuyến khác được xác nhận trong bài |

“Sẵn sàng” nghĩa là đã tiếp nhận kiện thực tế, hợp thức hóa liên kết chặng, đối soát bảng kê, giải quyết chặn nghiệp vụ của chính kiện đó và đưa kiện vào luồng chia chọn được phép. Xe qua cổng không có nghĩa hàng đã sẵn sàng.

Hạn sẵn sàng là hạn bao gồm điểm cuối: nếu đủ mọi điều kiện đúng 15:35 thì vẫn được nhận vào chuyến Đông. Quy tắc này được cho riêng để bài toán không mơ hồ. Chưa có dữ liệu thời gian đến bưu cục đích và thời gian giao cuối, nên không thể tính lại cam kết giao khách hàng chỉ từ bảng giờ trên.

### 1.4. Nhật ký thực tế và dữ liệu nhận tại hệ thống

Thiết bị quét tại S01 mất kết nối trong lúc chuyển tải; dữ liệu bàn giao được tải lên lúc 15:25. Đồng hồ thiết bị đã được kiểm tra, sai lệch tối đa một phút. Hệ thống vẫn phải kiểm tra quan hệ nhân quả, không chỉ sắp xếp theo giờ thiết bị.

| Mã dữ liệu | Thời điểm nghiệp vụ | Thời điểm máy chủ nhận | Nội dung |
|---|---|---|---|
| E01 | 12:00 | 12:00 | X01 rời W01 theo L01, M01 có 10 kiện |
| E02 | 13:40 | 13:41 | X01 báo sự cố tại S01; chưa đến H01 |
| BBR01 | 14:10–14:30 | 15:25 | Biên bản có xác nhận NV-X và NV-R: bàn giao K01–K09 sang R02; K10 giữ lại; kèm mã quét riêng cho từng kiện |
| H10 | 14:18 | 15:25 | K10 được gắn giữ kiểm tra bao bì tại S01, NV-X giữ; có ảnh và lý do |
| E03 | 14:30 | 14:31 | Điều hành ghi R02 xuất phát S01 đến H01 với danh sách K01–K09, thông tin biên bản tham chiếu đang chờ đồng bộ |
| E04 | 15:15 | 15:15 | R02 qua cổng H01; đây là sự kiện phương tiện |
| R01–R08 | 15:18 | 15:18 | H01 quét nhận K01, K02, K03, K04, K05, K06, K08, K09 theo chặng cứu viện |
| R03 gửi lại | 15:18 | 15:19 | Gửi lại đúng mã sự kiện nhận K03 và cùng nội dung |
| R09-SAI | 15:20 | 15:20 | Nhân viên thấy K07 tại H01 nhưng thiết bị còn chọn chặng L01/X01 khi quét nhận |
| Y01 | 15:27 | 15:27 | Yêu cầu đóng hoàn tất L01 cho cả 10 kiện chỉ vì đã có xe cứu viện đến hub |

Nhật ký chưa có quyết định giải phóng K10. Chưa có bản sửa hợp lệ cho R09-SAI. Tám quét nhận đúng tại H01 có thể đang chờ liên kết bàn giao đến muộn, chứ không có nghĩa tám kiện không có mặt tại hub.

## Bài thực hành

Sáu bài dưới đây độc lập, dùng dữ kiện chung ở mục 1; không lấy kết quả hoặc giả định bổ sung của một bài làm dữ kiện cho bài khác. Hãy giải trước khi mở đáp án và phần tự đối chiếu. Sản phẩm tổng hợp cần có bảng hành trình khôi phục, bảng cân đối kiện và danh sách ngoại lệ có chủ sở hữu; không cần thiết kế màn hình hoặc cơ sở dữ liệu tổng quát.

### Bài 1. Cân đối tải và tính kế hoạch nối chuyến

**Đầu vào:** M01 có 10 kiện, 60 kg; K10 nặng 7 kg bị giữ. R02 nhận phần còn lại, giới hạn đã được duyệt là 12 kiện/70 kg; rời S01 lúc 14:30, chạy 45 phút và dự kiến đối soát 15 phút. Hạn sẵn sàng Bắc/Đông/Nam lần lượt là 15:00/15:35/15:50; chuyến Bắc dự phòng có hạn 16:40, rời 16:50 thay cho 15:10.

**Yêu cầu:** Đánh số kết quả cho (1) tải cứu viện và cân đối hàng; (2) giờ đến, giờ sẵn sàng dự kiến; (3) kết luận từng nhánh, độ chậm ở mốc rời hub của Bắc. Nêu điều gì chưa thể suy ra về giờ giao khách.

### Bài 2. Lập bảng hành trình và trách nhiệm giữ hàng

**Đầu vào:** Sau sự cố NV-X giữ đủ 10 kiện tại S01. BBR01 xác nhận NV-X giao K01–K09 cho NV-R lúc 14:10–14:30; K10 vẫn do NV-X giữ kiểm tra. M01 là bảng kê gốc; M02 là bảng kê cứu viện. K09, K10 cùng thuộc VD404. Tại H01 có 8 quét đúng chặng và quan sát K07 qua một quét sai chặng; chưa có hiệu chỉnh hợp lệ.

**Yêu cầu:** Lập bảng ba mốc: sau sự cố, sau bàn giao 14:30, sau xử lý tại H01. Ở mốc H01 phân biệt quan sát thực tế với kết quả đủ bằng chứng, không khẳng định K07 đã được sửa. Chỉ rõ người giữ, bảng kê liên quan và điều kiện đóng phần chuyển tải; không sửa M01 thành 9 kiện.

### Bài 3. Phân loại và khôi phục nhật ký

**Đầu vào:** Dùng toàn bộ nhật ký E01, E02, BBR01, H10, E03, E04, R01–R08, R03 gửi lại, R09-SAI và Y01 ở mục 1.4. BBR01/H10 đến máy chủ 15:25; R09-SAI chưa có bản sửa. R03 gửi lại có cùng mã và cùng nội dung.

**Yêu cầu:** Lập bảng quyết định cho từng dòng/nhóm sự kiện: ghi bình thường, ghi có cờ chờ, loại ảnh hưởng trùng, yêu cầu hiệu chỉnh hoặc từ chối chuyển trạng thái. Nêu bằng chứng còn thiếu, cách bảo toàn hai mốc thời gian và điều kiện không làm vị trí hiện tại lùi về S01.

### Bài 4. Xử lý sát hạn mà không bỏ qua bằng chứng

**Đầu vào riêng:** Trong một nhánh kiểm thử thay thế, chỉ xét K07 nhánh Đông. K07 có mặt tại H01 lúc 15:20; BBR01 được đối soát lúc 15:25. So sánh hai ca độc lập: hiệu chỉnh có quyền và mọi điều kiện sẵn sàng của K07 hoàn tất đúng 15:35, hoặc hoàn tất lúc 15:36. Hạn sẵn sàng là 15:35 bao gồm điểm cuối; xe rời 15:45. Chưa có chuyến Đông dự phòng được xác nhận.

**Yêu cầu:** Viết quyết định xếp chuyến cho từng ca và nội dung cần báo điều hành khi không đạt hạn. Giải thích tại sao 15:45 không phải hạn nhận hàng và vì sao không chặn các kiện Đông khác đã đủ điều kiện.

### Bài 5. Soạn báo cáo điều hành và ngoại lệ COD

**Đầu vào riêng:** Giả sử chốt báo cáo lúc 15:30 sau khi K07 đã được hiệu chỉnh hợp lệ và 9 kiện được đối soát. Chưa có xác nhận đã xếp lên chuyến nối; K10 vẫn ở S01 do NV-X giữ. COD dự kiến theo VD401/VD403A/VD403B là 1.200.000/500.000/300.000 đồng; chưa giao khách, chưa thu tiền. Một bảng kê COD lại ghi NV-R nhận 2.000.000 đồng khi chuyển tải; chưa có chứng từ tiền thực tế. Điều hành chịu trách nhiệm xác nhận chuyến nối; bộ phận đối soát COD được giao xử lý sai lệch.

**Yêu cầu:** Viết báo cáo có thời điểm chốt, tác động từng vận đơn, phương án chuyến nối có điều kiện và hai ngoại lệ mở có chủ sở hữu. Nêu số tiền đúng và hành động đối với dòng COD lệch; không tạo khoản thu giả và không hứa giờ giao khách.

### Bài 6. Thiết kế bộ nghiệm thu khôi phục

**Đầu vào:** Hệ thống phải bảo toàn M01 gồm 10 kiện; M02 chỉ có K01–K09. Cho phép lưu dữ liệu ngoại tuyến có hai mốc thời gian; K07 đang có R09-SAI, K10 chưa giải phóng. COD chỉ được thu khi giao đủ vận đơn với bằng chứng giao cuối hợp lệ.

**Yêu cầu:** Viết ít nhất 6 tiêu chí Given–When–Then, đánh số 1–6, lần lượt phủ quét trùng, dữ liệu đến muộn, sai chặng, trung chuyển một phần, giữ kiểm tra và COD. Mỗi tiêu chí cần có kết quả quan sát được cùng điều kiện từ chối hoặc chờ đối soát, không chỉ ghi “xử lý đúng”.

<details>
<summary>Đáp án gợi ý cho Bài 1–6</summary>

1. **Bài 1:** Tải cứu viện = 10 − 1 = 9 kiện, 60 − 7 = 53 kg; 9 ≤ 12 và 53 ≤ 70. Cân đối 10 = 9 + 1 kiện, 60 = 53 + 7 kg; phép so tải không thay thế đánh giá phù hợp hàng đã được đơn vị vận tải xác nhận. Đến cổng dự kiến 15:15; sẵn sàng dự kiến 15:30 chỉ khi đối soát hoàn tất. Bắc lỡ hạn 15:00, đề xuất chuyến 16:50 với hạn 16:40; chậm mốc rời hub 100 phút. Đông còn đệm 5 phút, Nam còn 20 phút cho K09; K10 chưa có chuyến. Chưa biết các chặng sau và giao cuối nên không tính được giờ giao khách mới.
2. **Bài 2:** Sau sự cố: 10 kiện ở S01, NV-X giữ, tra M01. Sau 14:30: K01–K09 đi L02 trên R02, NV-R giữ theo BBR01/M02; K10 ở S01, NV-X giữ theo hồ sơ H10. Tại H01: 8 kiện có quét đúng, chờ khớp BBR01 nếu chưa đối soát; K07 có mặt nhưng chưa đủ liên kết chặng. Khi H01 xác nhận thực nhận, người nhận H01 chịu trách nhiệm phần đã nhận; không dùng cờ dữ liệu để bỏ trống người giữ. K10 vẫn tại S01. Chỉ khi khớp danh sách giao/nhận, số kiện, khối lượng, bằng chứng và người giữ mới đóng phần chuyển tải; VD404 vẫn chỉ 1/2 kiện tại hub. M01 giữ đủ 10 để truy được kiện giữ lại.
3. **Bài 3:** E01/E02 ghi bình thường; BBR01/H10 phải xác minh xác nhận và liên kết theo giờ thực tế, không đổi thành 15:25. E03 ghi xuất phát có cờ bàn giao nguồn chờ đồng bộ; E04 chỉ là xe qua cổng. R01–R08 lưu quan sát nhận và chờ khớp nguồn nếu cần. R03 gửi lại trả kết quả cũ, không tăng số nhận. R09-SAI giữ vết và yêu cầu hiệu chỉnh có quyền, lý do, đúng L02/R02 và bằng chứng K07; Y01 bị từ chối với kết quả “hoàn thành đủ tại H01”. Giữ giờ nghiệp vụ và giờ nhận riêng, kiểm tra quan hệ bàn giao trước/sau; thêm mắt xích S01 vào lịch sử chứ không thay vị trí hiện tại đã được chứng minh ở H01.
4. **Bài 4:** Ca đủ điều kiện đúng 15:35 được nhận vào kế hoạch chuyến Đông; ca 15:36 không đạt, dù xe chưa rời. Hạn nhận dành thời gian cho vận hành sau khi sẵn sàng, không bằng giờ khởi hành. Báo điều hành K07 có mặt nhưng lỡ hạn, yêu cầu xác nhận phương án tiếp theo; không tự đặt giờ chuyến dự phòng. Các kiện khác đã đủ điều kiện có thể đi riêng theo quy tắc tách chặng đã được chấp thuận, không coi một lỗi liên kết của K07 là lệnh giữ cả nhánh.
5. **Bài 5:** Báo cáo chốt 15:30: H01 nhận/đối soát 9 kiện, 53 kg; VD401, VD402, VD403A, VD403B đủ kiện tại hub, VD404 mới có 1/2 kiện tại hub (K09). K10 còn ở S01, NV-X giữ; điều hành theo dõi kết luận có thẩm quyền và chặng tiếp theo, không tự hẹn giải phóng. Bắc đề xuất chuyến 16:50; Đông 15:45 và K09 Nam 16:00 là phương án chờ xác nhận xếp chuyến. COD dự kiến 2.000.000 đồng, thực thu 0, bàn giao tiền 0. Mở ngoại lệ COD cho bộ phận đối soát xác minh dòng 2.000.000 bằng chứng từ/giao dịch gốc và hiệu chỉnh có dấu vết; không coi nhận kiện là nhận tiền. Chưa đủ dữ liệu hứa giờ giao khách. Hai ngoại lệ K10 và COD không đóng chỉ vì 9 kiện đã đến H01.
6. **Bài 6:** Bộ tiêu chí tối thiểu có thể là:
   1. **Given** R03 đã có hiệu lực, **When** gửi lại cùng mã/nội dung, **Then** trả kết quả đã xử lý và vẫn chỉ 1 lần nhận K03 trong bàn giao đó; không tăng tổng kiện.
   2. **Given** quét H01 đang chờ nguồn, **When** BBR01 đến muộn và khớp, **Then** hoàn tất liên kết, giữ cả hai giờ; nếu không khớp thì tiếp tục ngoại lệ, không kéo vị trí về S01.
   3. **Given** R09-SAI gắn L01, **When** yêu cầu công nhận K07 sẵn sàng, **Then** chặn đến khi có hiệu chỉnh có quyền gắn L02 và giữ vết cũ; sau sửa chỉ 1 lần nhận có hiệu lực.
   4. **Given** K09 ở H01, K10 ở S01, **When** tổng hợp VD404, **Then** hiện 1/2 kiện tại hub và vị trí K10; không nhận đủ vận đơn hoặc tạo kết quả giao khách.
   5. **Given** H10 chưa có quyết định giải phóng, **When** yêu cầu xếp K10, **Then** chưa cho đi theo phương án hiện tại, giữ người giữ/lý do và chuyển đúng thẩm quyền quyết định.
   6. **Given** chỉ có bàn giao xe/hub, **When** đề nghị ghi thu COD, **Then** không ghi thu hoặc bàn giao tiền; dự kiến vẫn 2.000.000 đồng, thực thu 0 vì chưa có giao cuối hợp lệ.

</details>

## 2. Cách xây dựng phương án khôi phục

### 2.1. Khóa phạm vi bị ảnh hưởng trước khi đổi hành trình

Ghi nhận sự cố gắn với C01, L01 và X01; giữ nguyên bảng kê xuất phát M01. Chặn việc tự động kết luận L01 đã đến hub hoặc toàn bộ hàng đã được bàn giao. Đồng thời, không chặn vô điều kiện những hàng khác không thuộc sự cố.

Điểm cần xác minh là từng kiện đang có thực ở đâu và ai chịu trách nhiệm, không phải chỉ tọa độ xe. Bảng kê xuất phát là danh sách kỳ vọng; kiểm đếm tại S01 là bằng chứng hiện hữu sau sự cố. Nếu số kiểm đếm lệch danh sách thì phải mở ngoại lệ thiếu/thừa trước khi đóng biên bản. Trong dữ kiện này kiểm đủ 10, sau đó tách 9 được phép chuyển và 1 bị giữ.

Trách nhiệm giữ hàng không thay đổi chỉ vì có lệnh điều xe. Nó thay đổi khi bên giao và bên nhận hoàn tất bàn giao theo quy tắc được chấp thuận. Cần tách ít nhất ba mốc:

- Điều hành duyệt chuyển tải: cho phép thực hiện phương án.
- Bên nhận xác nhận đã nhận các kiện được liệt kê: mốc chuyển trách nhiệm của những kiện đó.
- Dữ liệu được tải lên và xác minh: mốc hệ thống có đủ cơ sở để công bố trạng thái đã đối soát.

Ba mốc có thể khác giờ trong trường hợp ngoại tuyến. Không kéo giờ thực tế của bàn giao thành 15:25 chỉ vì đó là giờ có mạng.

### 2.2. Tạo chặng cứu viện, không viết lại quá khứ

Một mô hình khôi phục đủ dùng cho bài là:

```mermaid
flowchart TD
    A["M01 gốc: 10 kiện, 60 kg; kế hoạch W01 đến H01"] --> B["L01: X01 dừng sự cố tại S01"]
    B --> C["Kiểm đếm đủ 10 kiện; NV-X giữ"]
    C --> D{"Kiện được phép chuyển tải?"}
    D -->|K01–K09| E["BBR01: NV-X bàn giao cho NV-R"]
    E --> F["M02 và L02: R02, 9 kiện, 53 kg"]
    F --> G["H01 quét nhận và đối soát từng kiện"]
    G --> H{"Chuỗi bằng chứng đã khớp?"}
    H -->|Chưa| I["Ngoại lệ dữ liệu: chờ nguồn hoặc K07 sai chặng"]
    I --> J["Xác minh và hiệu chỉnh có quyền; giữ lịch sử"]
    J --> H
    H -->|Đủ| K["Sẵn sàng chia chọn theo hạn chuyến nối"]
    D -->|K10| L["Giữ kiểm tra tại S01: 7 kg; NV-X giữ"]
    L --> M["Chờ quyết định có thẩm quyền; chưa có chặng mới"]
```

M02 là bảng kê cứu viện, có tham chiếu M01, C01 và sự cố. Nó không thay M01 bằng danh sách 9 kiện, vì làm vậy sẽ xóa dấu vết K10 từng xuất phát. Cũng không tạo vận đơn bán hàng mới chỉ để thể hiện R02 thay X01; các vận đơn gốc vẫn giữ nguyên.

L01 có thể được kết thúc về mặt quản lý chuyến với kết quả “gián đoạn tại S01”, nếu quy trình doanh nghiệp cho phép và đã lưu đủ kết quả xử lý từng kiện. Điều đó khác hẳn “hoàn thành giao đủ tại H01”. Không để một cờ đóng chuyến tự đẩy tất cả kiện sang trạng thái đã đến hub.

Bảng kê cứu viện cần có danh sách kiện cụ thể, không chỉ ghi “9/10 kiện”. Những thông tin tối thiểu để đối soát gồm mã kiện, vận đơn, chặng nguồn/chặng mới, bên giao/nhận, điểm bàn giao, giờ thực tế, tình trạng bao bì, mã bằng chứng và kết quả từng kiện. Các trường hợp không nhận, giữ lại hoặc thừa ngoài bảng kê phải có dòng riêng.

### 2.3. Khôi phục từng luồng, không ép cả chuyến đi cùng nhau

Nếu cả 10 kiện đều bị giữ vì một kiện rách bao, 9 kiện còn nguyên sẽ chịu chậm không cần thiết. Ngược lại, nếu kéo K10 đi chỉ để đóng đủ 10/10 thì sẽ vượt điều kiện cho phép chuyển hàng.

Phương án phù hợp với dữ kiện là chuyển K01–K09 đến H01 bằng R02, giữ K10 ở S01. Khi đến hub, cho phép các kiện đã đủ bằng chứng đi tiếp theo nhánh của chúng. Riêng K09 vẫn thuộc VD404 cùng K10; việc đi trước phải được thể hiện là tách hành trình, không biến VD404 thành vận đơn một kiện.

K10 cần một hồ sơ ngoại lệ có người chịu trách nhiệm theo dõi: ai đang giữ, ai có quyền quyết định sau kiểm tra, kết quả nào cho phép đi tiếp và thời điểm phải kiểm tra lại tiến độ. Không tự đặt thời điểm giải phóng K10 khi đề chưa cho kết luận kiểm tra.

## 3. Tự đối chiếu: tải cứu viện, thời gian và trạng thái

### 3.1. Kiểm tra cân đối hàng

| Nhóm | Số kiện | Khối lượng | Nơi giữ sau 14:30 | Người giữ sau bàn giao |
|---|---:|---:|---|---|
| K01–K03 | 3 | 15 kg | Trên R02 đi H01 | NV-R |
| K04–K05 | 2 | 15 kg | Trên R02 đi H01 | NV-R |
| K06–K07 | 2 | 10 kg | Trên R02 đi H01 | NV-R |
| K08 | 1 | 3 kg | Trên R02 đi H01 | NV-R |
| K09 | 1 | 10 kg | Trên R02 đi H01 | NV-R |
| K10 | 1 | 7 kg | Giữ tại S01 | NV-X |
| **Tổng** | **10** | **60 kg** | **9 đi cứu viện, 1 giữ kiểm tra** | **Không có kiện vô chủ** |

Tải cứu viện là 9 kiện, 53 kg: không vượt 12 kiện và 70 kg. Kiểm tra tải không làm mất yêu cầu duyệt tình trạng hàng. Dù còn khả năng chở thêm một kiện, R02 vẫn không được nhận K10 đang bị giữ.

Các đẳng thức cần giữ:

```text
10 kiện gốc = 9 kiện nhận cứu viện + 1 kiện giữ tại S01
60 kg gốc  = 53 kg cứu viện + 7 kg giữ lại
9 kiện cứu viện = 3 Bắc + 5 Đông + 1 Nam
```

Đây là cân đối theo mã kiện duy nhất, không đếm số lần quét. Nếu R03 gửi lại một lần mà báo cáo thành 10 kiện đến H01 thì phép đối soát đã sai dù tổng “10” trông giống số xuất phát.

### 3.2. Tính khả năng bắt chuyến nối

```text
R02 rời S01:                    14:30
Thời gian chạy:                + 45 phút
Dự kiến đến cổng H01:            15:15
Tiếp nhận và đối soát dự kiến:  + 15 phút
Sẵn sàng dự kiến:               15:30
```

So sánh 15:30 với **hạn sẵn sàng**, không so với giờ xe rời H01:

| Nhánh | Kiện có thể đến H01 bằng R02 | So với hạn sẵn sàng | Kết luận kế hoạch |
|---|---|---|---|
| Bắc | K01–K03 | Muộn 30 phút so với 15:00 | Bỏ chuyến 15:10; xin xếp vào chuyến dự phòng 16:50, hạn 16:40 |
| Đông | K04–K08 | Sớm 5 phút so với 15:35 | Có thể bắt chuyến 15:45 nếu đối soát xong đúng kế hoạch |
| Nam | K09 | Sớm 20 phút so với 15:50 | Có thể bắt chuyến 16:00 cho riêng K09 |
| Nam | K10 | Chưa có giờ giải phóng hoặc đến H01 | Chưa đủ cơ sở phân vào chuyến nào |

Giờ rời hub mới của nhánh Bắc chậm 100 phút so với chuyến ban đầu: từ 15:10 sang 16:50. Đây là chậm ở một mốc vận hành, không phải kết luận giao khách muộn đúng 100 phút.

Năm phút dư của nhánh Đông là khoảng đệm kế hoạch rất ngắn. Điều hành cần ưu tiên hoàn tất đối soát cho các kiện Đông, nhưng không được bỏ qua bằng chứng bàn giao hoặc xác nhận sai trạng thái để kịp giờ. Nếu việc sửa K07 và liên kết nhật ký chưa hoàn thành chậm nhất tại hạn thì K07 chưa đủ điều kiện lên chuyến theo quy tắc bài. Khi đó phải cập nhật lại danh sách được phép đi, và do chưa có chuyến Đông khác được xác nhận, không được tự gán một chuyến dự phòng tưởng tượng.

### 3.3. Bảng hành trình và trạng thái sau khôi phục

Tên trạng thái dưới đây là nhãn nghiệp vụ gợi ý, không phải bộ mã bắt buộc cho mọi hệ thống.

| Kiện | Sau sự cố, trước bàn giao | Sau bàn giao thực tế lúc 14:30 | Sau đối soát hợp lệ tại H01 |
|---|---|---|---|
| K01–K03 | Dừng tại S01, NV-X giữ | Đang đi L02, NV-R giữ | Đã nhận tại H01, chờ chuyến Bắc dự phòng |
| K04–K06, K08 | Dừng tại S01, NV-X giữ | Đang đi L02, NV-R giữ | Đã nhận tại H01, có thể phân chuyến Đông |
| K07 | Dừng tại S01, NV-X giữ | Đang đi L02, NV-R giữ | Chỉ xác nhận đã nhận hợp lệ sau khi sửa liên kết chặng và đối soát |
| K09 | Dừng tại S01, NV-X giữ | Đang đi L02, NV-R giữ | Đã nhận tại H01, có thể phân chuyến Nam |
| K10 | Dừng tại S01, NV-X giữ | Giữ kiểm tra tại S01, NV-X giữ | Vẫn giữ tại S01; chưa được coi là đến H01 |

Cột cuối là kết quả mục tiêu sau xử lý, không khẳng định mọi việc đã hoàn tất ngay 15:15. Ở ảnh chụp dữ liệu lúc 15:20, H01 có quan sát vật lý đủ 9 kiện nhưng chỉ có 8 quét nhận đúng chặng; nhật ký bàn giao nguồn còn chưa đồng bộ. Báo cáo cần hiển thị riêng “đã quan sát/đang đối soát”, không đồng nhất với “đã đủ điều kiện xuất tiếp”.

Khi đối soát thành công cho cả 9 kiện, VD401, VD402, VD403A và VD403B có đủ các kiện của mình tại H01. VD404 chỉ có K09 tại H01, K10 còn ở S01. DH404 vì vậy chưa thể hiện là toàn bộ hàng đã đến hub. Không vận đơn nào trong bài được chuyển thành “đã giao người nhận”.

## 4. Khôi phục nhật ký mà không làm sai lịch sử

### 4.1. Hai thời điểm và một chuỗi bằng chứng

Mỗi sự kiện cần giữ cả giờ nghiệp vụ thực tế và giờ hệ thống tiếp nhận. Khi làm việc ngoại tuyến, cần thêm nguồn phát, mã sự kiện, thiết bị/người thao tác, chặng, điểm quét, kiện liên quan và bằng chứng bàn giao tham chiếu.

Chuỗi cần chứng minh cho K07 là:

```text
Xuất W01 bằng X01
-> dừng sự cố tại S01
-> NV-X giao K07 cho NV-R theo BBR01
-> đi L02 bằng R02
-> H01 nhận K07 từ L02
```

Sự kiện đến sau có thể bổ sung một mắt xích quá khứ. Nó không được làm lùi vị trí hiện tại từ H01 về S01. Ngược lại, một giờ nghiệp vụ cũ cũng không tự chứng minh sự kiện đúng: vẫn phải khớp mã kiện, chặng, người xác nhận và bằng chứng.

### 4.2. Quyết định đối với nhật ký đầu vào

| Dữ liệu | Cách xử lý nghiệp vụ |
|---|---|
| E01, E02 | Giữ làm mốc xuất phát và gián đoạn; không đổi địa điểm sự cố thành hub |
| BBR01, H10 đến lúc 15:25 | Xác minh xác nhận hai bên, danh sách 9 nhận/1 giữ và giờ thực tế; liên kết vào lịch sử. H10 giải thích vì sao K10 không nằm trong M02 |
| E03 | Có thể thể hiện R02 đã xuất phát theo xác nhận điều hành, đồng thời gắn cờ bàn giao nguồn chờ đồng bộ; không coi tham chiếu chưa kiểm tra là bằng chứng đã đối soát xong |
| E04 | Ghi nhận xe đến cổng. Không tự tạo 9 hay 10 quét nhận kiện từ sự kiện xe |
| R01–R08 | Lưu việc quan sát nhận kiện; chờ đối chiếu nguồn nếu cần. Sau khi BBR01 khớp mới hoàn tất chuỗi bàn giao theo quy tắc bài |
| R03 gửi lại | Cùng mã sự kiện và cùng nội dung: trả về kết quả đã xử lý, không tăng số kiện hoặc tạo thêm bàn giao |
| R09-SAI | Giữ dấu vết sự kiện sai; yêu cầu xác minh K07 và sửa bằng sự kiện hiệu chỉnh gắn L02/R02. Không âm thầm đổi lịch sử đã ghi và không hợp thức hóa X01 đã đến H01 |
| Y01 | Không chấp nhận yêu cầu hoàn thành L01 cho cả 10 kiện. Chỉ cho phép kết thúc theo kết quả gián đoạn và xử lý riêng từng kiện khi đủ điều kiện |

Một cách sửa R09-SAI phù hợp là người có quyền xác minh lại K07 tại cửa nhận, lập sự kiện nhận/hiệu chỉnh tham chiếu sự kiện sai, nêu lý do chọn nhầm chặng, gắn đúng L02 và bằng chứng kiểm đếm. Hệ thống đánh dấu sự kiện cũ đã bị thay thế về hiệu lực, nhưng vẫn tra cứu được ai sửa, lúc nào và vì sao. Không tính hai lần nhận cho K07.

Cần phân biệt hai loại trùng:

- **Trùng truyền tin:** cùng mã sự kiện được gửi lại. Đây là R03 trong đề.
- **Trùng thao tác:** hai mã sự kiện khác nhau nhưng cùng kiện, cùng loại nhận, cùng chặng và cùng lần bàn giao. Cần đối chiếu nghiệp vụ để tránh nhân đôi; không thể chỉ kiểm tra mã truyền tin.

Cũng không được loại mọi lần quét sau của cùng một kiện: K03 được nhận ở H01 rồi nhận ở bưu cục đích là hai sự kiện hợp lệ khác nhau. Khóa chống trùng phải xét loại sự kiện và ngữ cảnh chặng/bàn giao, không chỉ mã kiện.

### 4.3. Không để lỗi dữ liệu che mất trách nhiệm vận hành

Khi dữ liệu chưa khớp, người giữ hàng vật lý vẫn phải được chỉ rõ. Cờ “chờ đối soát” không phải một đơn vị chịu trách nhiệm.

- Lúc hàng đang trên R02: NV-R giữ 9 kiện theo biên bản thực tế.
- Khi kho H01 nhận hàng: người nhận của H01 xác nhận trách nhiệm theo các kiện thực nhận; phần dữ liệu chưa liên kết được được đưa vào hàng đợi đối soát có người xử lý.
- Với K10: NV-X vẫn giữ tại S01, không chuyển trách nhiệm cho H01 chỉ vì các kiện cùng vận đơn đã đến hub.

Doanh nghiệp có thể cho phép một số hoạt động tiếp theo khi có xác nhận thủ công được phê duyệt, nhưng đó phải là một quy tắc ngoại lệ riêng. Trong bài này, điều kiện lên chuyến nối yêu cầu đối soát hoàn tất; người học không tự tạo quyền bỏ qua điều kiện đó.

## 5. COD, bằng chứng giao hàng và báo cáo ảnh hưởng

### 5.1. Không tạo giao dịch tiền từ việc đổi xe

Tổng COD theo các vận đơn là:

```text
1.200.000 + 500.000 + 300.000 = 2.000.000 đồng
```

Đây là số dự kiến sẽ phải thu theo điều kiện giao cuối, không phải tiền đang có trên X01 hoặc R02. Số COD thực thu tại thời điểm khôi phục vẫn bằng 0; số tiền COD bàn giao trong BBR01 cũng bằng 0.

Không nhân 1.200.000 đồng với ba kiện của VD401. Không tạo khoản thu mới cho mỗi chặng. Nếu xuất hiện bảng kê COD ghi NV-R đã nhận 2.000.000 đồng chỉ vì nhận các kiện liên quan, phải mở ngoại lệ đối soát và tìm giao dịch thực cùng chứng từ, không cân sổ bằng một khoản thu giả.

Biên bản chuyển tải, ảnh bao bì và xác nhận nhận tại hub là bằng chứng luân chuyển hàng. Chúng không thay bằng chứng giao hàng cho người nhận cuối. Muốn ghi nhận giao thành công và thu COD phải có sự kiện giao cuối hợp lệ, danh sách kiện giao, người nhận theo quyền được phép, thời điểm và bằng chứng số tiền phù hợp. Trong bài chưa có các bằng chứng này.

### 5.2. Mẫu báo cáo điều hành sau đối soát

Đoạn sau là mẫu kết quả mục tiêu, chỉ dùng khi đã có hiệu chỉnh K07 và đối soát đủ trước 15:30:

> Sự cố C01/L01 được xử lý bằng chặng cứu viện L02. H01 đã nhận và đối soát 9 kiện K01–K09, tổng 53 kg; K10, 7 kg, còn giữ kiểm tra tại S01 do NV-X chịu trách nhiệm. VD404 mới có 1/2 kiện tại hub. Ba kiện Bắc chuyển sang phương án chuyến 16:50, chậm 100 phút ở mốc rời hub so với chuyến ban đầu; việc xếp chuyến cần được xác nhận trên bảng kê mới. Năm kiện Đông và K09 nhánh Nam đủ điều kiện xếp các chuyến kế hoạch nếu hoàn tất xác nhận xếp chuyến. Chưa có cơ sở xác nhận giờ giao khách mới. COD thực thu 0 đồng, không phát sinh bàn giao tiền. Ngoại lệ K10 tiếp tục mở đến khi có kết quả kiểm tra và phương án đi tiếp.

Nếu K07 chưa được sửa đúng hạn, thay phần báo cáo tương ứng bằng “K07 có mặt tại H01 nhưng đang chờ hoàn tất liên kết chặng; chưa xác nhận lên chuyến Đông”. Không gửi bản báo cáo mục tiêu như thể đã là kết quả thật.

Một báo cáo hữu ích cần có thời điểm chốt dữ liệu. “Đã nhận 9 kiện” sau 15:30 không nên được dùng để giải thích rằng lúc 15:20 hệ thống đã đầy đủ bằng chứng. Với thông tin khách hàng, tách ảnh hưởng đã xác nhận khỏi rủi ro đang đánh giá; việc thông báo ra ngoài theo đúng thẩm quyền và kênh doanh nghiệp cho phép.

## 6. Tiêu chí nghiệm thu gắn với tình huống

Các tiêu chí dưới đây giúp kiểm chứng quy tắc khôi phục, không chỉ kiểm tra nút bấm có hoạt động.

| Ca kiểm tra | Dữ kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| Chuyển tải đúng phạm vi | BBR01 xác nhận K01–K09, K10 bị giữ | M02 có đúng 9 mã kiện, 53 kg; K10 không xuất hiện trong danh sách đã nhận trên R02 |
| Bảo toàn bảng kê gốc | Tạo M02 từ M01 sau sự cố | M01 vẫn tra cứu đủ 10 kiện; truy ra được kết quả 9 chuyển tiếp và 1 giữ, không có kiện bị xóa khỏi lịch sử |
| Quét trùng truyền tin | Gửi lại R03 với cùng mã và nội dung | Chỉ có một lần nhận có hiệu lực cho K03 trong lần bàn giao tại H01; tổng không tăng |
| Quét trùng thao tác | Tạo mã mới nhưng lặp lại đúng lần nhận K03/L02 | Được nhận diện để đối soát/chống nhân đôi theo quy tắc; không tạo thêm một kiện hay thêm một nghĩa vụ COD |
| Dữ liệu đến sai thứ tự | Nhận R01–R08 trước, BBR01 đến sau | Có thể lưu quan sát nhận với cờ chờ đối soát; sau khi khớp thì khép chuỗi, giữ giờ gốc và giờ nhận; không làm vị trí hiện tại lùi về S01 |
| Quét sai chặng | K07 có R09-SAI gắn X01/L01 | Không kết luận X01 đến H01; yêu cầu hiệu chỉnh có quyền, lý do, tham chiếu và dấu vết; sau sửa chỉ một lần nhận có hiệu lực |
| Xe đến nhưng thiếu quét kiện | Chỉ có E04, không có quét nhận K09 | K09 chưa tự động được đánh dấu đã nhận tại hub chỉ từ việc xe qua cổng |
| Trung chuyển một phần | H01 nhận K09, chưa nhận K10 | VD404 hiển thị rõ 1/2 kiện tại H01 và vị trí K10; không chuyển cả vận đơn sang đã nhận đủ hoặc đã giao khách |
| Kiện đang giữ kiểm tra | Chưa có quyết định giải phóng K10 nhưng yêu cầu xếp chuyến | Yêu cầu bị chặn hoặc chuyển luồng duyệt đúng quyền; K10 vẫn có vị trí, người giữ và lý do giữ rõ ràng |
| Kiểm tra chuyến nối | Đủ điều kiện nhánh Đông lúc 15:35 rồi thử lúc 15:36 | Mốc 15:35 đạt hạn theo giả định; 15:36 không đạt. Đến cổng sớm không làm thay đổi điều kiện này |
| Đóng sai kết quả | Thực hiện Y01 cho cả 10 kiện | Không có 10 trạng thái đến H01; nếu đóng quản lý L01 thì kết quả là gián đoạn và vẫn giữ liên kết các ngoại lệ |
| COD không phát sinh | Hoàn tất bàn giao 9 kiện, không có giao cuối | Số thực thu và tiền bàn giao vẫn 0; nghĩa vụ dự kiến 2.000.000 đồng không bị nhân theo số kiện hoặc số chặng |

Với thao tác đồng bộ, cần kiểm tra thêm trường hợp gửi lại sau khi người dùng không thấy phản hồi: kết quả trả về phải cho biết đã tiếp nhận hay còn chờ xử lý. Không buộc nhân viên tạo mã sự kiện mới chỉ để tránh thông báo lỗi, vì điều đó biến lỗi kết nối thành trùng nghiệp vụ.

Điều kiện đóng **phần chuyển tải** là: xác nhận đủ danh sách thực giao/nhận, cân đối số kiện và khối lượng, chỉ rõ hàng không nhận, liên kết bằng chứng và xác định trách nhiệm sau bàn giao. Điều kiện đóng **toàn bộ sự cố** còn cần xử lý xong K10 và các ngoại lệ hành trình liên quan. H01 nhận đủ 9 kiện không làm sự cố tổng thể tự đóng.

## 7. Sản phẩm mẫu: hồ sơ khôi phục đầu-cuối

### 7.1. Nhánh kết quả được giả định rõ

Đây là **mẫu sản phẩm đích**, không bổ sung sự kiện đã xảy ra vào nhật ký đề bài. Giữ nguyên đầu vào C01/L01, 10 kiện/60 kg, BBR01 chuyển 9 kiện và H10 giữ K10. Để minh họa đầu ra sau đối soát, giả sử trước 15:30 người có quyền đã xác minh K07, tạo hiệu chỉnh tham chiếu R09-SAI và H01 xác nhận đủ 9 kiện theo L02. Chưa giả định hàng đã được xếp hoặc xe nối đã rời hub.

Từ lúc E02 ghi sự cố, hồ sơ chuyển lần lượt qua kiểm đếm, quyết định điều R02 đã được duyệt, BBR01 bàn giao, L02 vận chuyển, H01 tiếp nhận và phân chuyến có điều kiện. K10 đi nhánh giữ riêng; đầu-cuối của hồ sơ bao gồm cả việc công khai một ngoại lệ chưa kết thúc, không ép toàn bộ sự cố thành hoàn tất.

### 7.2. Bộ đầu ra có thể bàn giao cho điều hành

**Bảng hành trình chốt 15:30 trong nhánh mẫu:**

| Phạm vi | Bằng chứng và vị trí hiện tại | Kết quả vận đơn tại hub | Bước tiếp theo và người phụ trách |
|---|---|---|---|
| K01–K03 / VD401 | BBR01 → M02/L02 → quét nhận H01 đã khớp; H01 giữ | 3/3 kiện tại H01, chưa giao khách | Điều hành xác nhận xếp chuyến Bắc 16:50; sẵn sàng không muộn hơn 16:40 |
| K04–K05 / VD402 | Cùng chuỗi chuyển tải, nhận đủ tại H01 | 2/2 kiện tại H01 | Điều hành/kho xác nhận xếp chuyến Đông 15:45; sẵn sàng không muộn hơn 15:35 |
| K06–K07 / VD403A | H01 nhận đủ; K07 có hiệu chỉnh tham chiếu R09-SAI, không xóa bản sai | 2/2 kiện tại H01 | Cùng phương án Đông; người đối soát đóng riêng lỗi liên kết sau kiểm chứng |
| K08 / VD403B | H01 nhận hợp lệ theo L02 | 1/1 kiện tại H01 | Cùng phương án Đông, không gộp COD vào VD403A |
| K09 / VD404 | H01 nhận hợp lệ theo L02 | VD404 chỉ 1/2 kiện tại H01 | Điều hành/kho xác nhận xếp riêng K09 vào chuyến Nam 16:00; sẵn sàng không muộn hơn 15:50 |
| K10 / VD404 | H10: giữ kiểm tra S01, NV-X giữ, chưa có giải phóng | Không được nhận đủ VD404 | NV-X giữ; điều hành theo dõi quyết định người có thẩm quyền và chặng mới |

**Cân đối và tiền:** M01 vẫn đủ 10 mã kiện/60 kg; M02 có đúng K01–K09/53 kg; H10 giữ K10/7 kg. H01 đối soát 9 mã kiện duy nhất, không đếm bản gửi lại R03. COD dự kiến: VD401 1.200.000, VD403A 500.000, VD403B 300.000, VD402/VD404 0 đồng; tổng 2.000.000 đồng. Thực thu 0 và tiền bàn giao 0 vì chưa có lần giao khách hàng hay bằng chứng thu tiền.

**Danh sách việc còn mở:**

| Việc | Chủ sở hữu xử lý | Điều kiện đóng hoặc cập nhật |
|---|---|---|
| K10 giữ kiểm tra tại S01 | Điều hành theo dõi; NV-X chịu trách nhiệm giữ hàng | Có kết luận có thẩm quyền; nếu đi tiếp phải có phương án/chặng và bàn giao mới, không tự suy đã về H01 |
| Xác nhận xếp các chuyến Bắc, Đông, Nam | Điều hành phối hợp kho H01 | Có danh sách kiện được chấp nhận, đáp ứng hạn sẵn sàng và bằng chứng xếp/bàn giao theo quy trình; chưa có thì chỉ ghi kế hoạch |
| Kết thúc sự cố C01/L01 | Điều hành | Mỗi kiện có kết quả truy vết; K10 và ngoại lệ hành trình được giải quyết. Đóng phần chuyển tải 9 kiện không đủ để đóng toàn bộ |

**Quy tắc duyệt đầu ra:** Nếu BBR01 chưa khớp thì chưa công bố các quét nhận là đã đối soát; nếu K07 chưa có hiệu chỉnh hợp lệ thì K07 vẫn “có mặt, chờ liên kết”, không dùng dòng 2/2 của VD403A trong bảng mẫu. Nếu K07 chỉ sẵn sàng sau 15:35 thì chuyển thành ngoại lệ lỡ hạn Đông và chờ điều hành xác nhận phương án khác. Không tạo chuyến mới, không sửa giờ sự kiện để đạt hạn và không chặn vô điều kiện các kiện khác đã đủ điều kiện.

### 7.3. Vì sao chọn thiết kế này

1. **Giữ M01, thêm M02:** Bảo toàn danh sách xuất phát và liên kết phần chuyển tải giúp đối soát được 10 = 9 + 1; đổi thẳng M01 xuống 9 sẽ làm mất trách nhiệm đối với K10.
2. **Trạng thái theo kiện, tổng hợp theo vận đơn:** VD404 không bị nhận đủ chỉ vì K09 đi trước; COD và điều kiện giao đủ vẫn theo vận đơn, không nhân theo số chặng hoặc số kiện.
3. **Tách hiện hữu, bằng chứng và sẵn sàng:** H01 biết mình đang giữ K07 nhưng vẫn có thể chặn xuất tiếp do thiếu liên kết; dữ liệu đến muộn không buộc phủ nhận hàng thực tế hoặc sửa lịch sử.
4. **Phân biệt kế hoạch với kết quả:** Mốc 15:30 dùng để so hạn, còn xác nhận xếp chuyến là bằng chứng riêng. Báo cáo vì vậy không biến một ETA hay một phương án được đề xuất thành cam kết giao khách.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đổi xe của L01 thành R02 rồi ghi toàn bộ 10 kiện đã tới H01 | Đồng nhất xe với hàng; K10 bị chuyển vị trí giả và mất người giữ | Giữ L01 gián đoạn, tạo L02/M02 cho đúng K01–K09; K10 giữ S01/NV-X theo H10 |
| Sửa M01 từ 10 xuống 9 để khớp xe cứu viện | Muốn cân số nhanh nhưng xóa dấu vết kiện đã xuất phát | Giữ M01 10; đối chiếu 9 chuyển + 1 giữ bằng mã kiện và 53 + 7 kg |
| Đếm R03 gửi lại thành một lần nhận mới, hoặc loại mọi quét sau của K03 | Khóa chống trùng sai phạm vi; gây thừa hàng hoặc mất sự kiện hợp lệ ở chặng sau | Cùng mã/cùng nội dung trả kết quả cũ; khác mã thì xét loại sự kiện, chặng và lần bàn giao trước khi xác định trùng thao tác |
| Ghi BBR01 xảy ra lúc 15:25 và kéo trạng thái hiện tại từ H01 về S01 | Chỉ dùng giờ máy chủ; làm sai chuỗi trách nhiệm và lịch sử vận chuyển | Giữ giờ nghiệp vụ 14:10–14:30 cùng giờ nhận 15:25; khớp chuỗi nhân quả trước khi cập nhật trạng thái tổng hợp |
| Âm thầm sửa R09-SAI thành L02 hoặc cho K07 xuất khi chưa sửa | Che lỗi chặng, không truy được ai chịu trách nhiệm hiệu chỉnh; có thể công nhận X01 đến hub sai | Giữ sự kiện gốc, tạo hiệu chỉnh có quyền/lý do/tham chiếu và bằng chứng thực nhận; chỉ một lần nhận có hiệu lực |
| Dùng 15:15 qua cổng hoặc 15:45 xe rời để kết luận mọi kiện Đông kịp chuyến | Bỏ qua thời gian đối soát và hạn sẵn sàng 15:35 | So giờ đủ điều kiện từng kiện với 15:35; đúng hạn được nhận, sau hạn mở ngoại lệ, không tự gán chuyến dự phòng |
| Ghi COD 2.000.000 đồng đã bàn giao cùng 9 kiện, hoặc coi K09 đi trước là giao một phần cho khách | Nhầm luân chuyển hàng với giao cuối và tiền thực thu; làm lệch công nợ và báo cáo giao hàng | Giữ thực thu/bàn giao 0; chỉ ghi thu khi đủ điều kiện giao vận đơn và bằng chứng tiền. Sai lệch phải có hồ sơ đối soát, không tạo thu giả |

## Câu hỏi tự kiểm tra

1. Nếu chỉ đọc mã K10, hồ sơ tối thiểu phải cho biết những gì để điều hành tiếp tục xử lý?
2. Vì sao “đã giao cho xe cứu viện”, “đã nhận tại hub” và “đã giao khách” không thể dùng chung một bằng chứng?
3. Làm thế nào nhận ra một kiện bị tính hai lần do dữ liệu gửi lại hoặc biến mất vì sửa bảng kê gốc?
4. Khi đánh giá nhánh Đông, vì sao giờ sẵn sàng có điều kiện quan trọng hơn giờ xe tới cổng?
5. Báo cáo nên trình bày K07 chưa sửa chặng và K10 chưa có chặng tiếp theo thế nào để không tạo kết quả giả?
6. Phân chuyến mới có tạo ra một lần giao khách hoặc khoản COD thực thu mới không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Câu 1:** Cần thấy VD404/M01, vị trí S01, NV-X đang giữ, lý do H10, bằng chứng bao bì và trạng thái chờ kết luận người có thẩm quyền; có người theo dõi quyết định và hành trình tiếp theo. Chỉ nhãn “đang lỗi” không đủ để xác định ai hành động.
2. **Câu 2:** BBR01 chứng minh chuyển trách nhiệm giữa NV-X/NV-R; quét nhận H01 và đối soát chứng minh kho nhận từ L02; bằng chứng giao cuối chứng minh giao người nhận hợp lệ và điều kiện COD. Ba nghiệp vụ khác người nhận, địa điểm và quyền chuyển trạng thái, nên không thay thế nhau.
3. **Câu 3:** Đối chiếu tập mã kiện duy nhất và kết quả từng kiện với M01: 10 = 9 trên M02 + 1 giữ. R03 gửi lại không tăng tập nhận; M01 phải vẫn còn K10. Đếm số dòng quét hoặc chỉ so tổng 10 không phát hiện được vừa thừa một kiện vừa thiếu một kiện khác.
4. **Câu 4:** Xe qua cổng lúc 15:15 chưa chứng minh từng kiện đã nhận, liên kết nguồn và giải quyết chặn nghiệp vụ. Chỉ giờ hoàn tất những điều kiện đó mới so được với hạn 15:35; 15:30 chỉ là dự kiến nếu đối soát hoàn tất.
5. **Câu 5:** Nêu K07 có mặt tại H01 nhưng chờ hiệu chỉnh/đối soát và chưa xác nhận xếp chuyến; K10 còn S01/NV-X giữ, chờ quyết định, chưa có giờ đi tiếp. Gắn thời điểm chốt cùng người xử lý giúp tránh biến bản kế hoạch mục tiêu thành sự kiện đã xảy ra.
6. **Câu 6:** Không. Chặng trung chuyển mới chỉ đổi hành trình được phép của các kiện, không có người nhận cuối hoặc bằng chứng thu tiền. COD vẫn là nghĩa vụ theo vận đơn; trong đề thực thu và bàn giao tiền đều 0.

</details>

## Checklist nghiệm thu

- [ ] M01 tra cứu được đủ 10 mã kiện, 60 kg và chặng xuất phát W01; không bị sửa còn 9 kiện.
- [ ] M02 chỉ có K01–K09, 53 kg, tham chiếu M01/BBR01 và L02/R02; kiểm tra đúng giới hạn đã duyệt cho tình huống.
- [ ] BBR01 xác định điểm S01, hai bên NV-X/NV-R, giờ bàn giao thực tế và kết quả từng kiện; lệnh điều xe không tự chuyển trách nhiệm.
- [ ] K10 không nằm trong danh sách nhận R02/H01; hồ sơ có S01, NV-X, lý do H10 và người theo dõi quyết định có thẩm quyền.
- [ ] Dữ liệu ngoại tuyến giữ cả giờ nghiệp vụ và giờ máy chủ; nhận dữ liệu nguồn muộn không làm vị trí hiện tại lùi ngược trái bằng chứng.
- [ ] Thử gửi lại R03 cùng mã/nội dung và thử quét trùng khác mã: số kiện duy nhất/lần nhận có hiệu lực không tăng sai.
- [ ] R09-SAI không bị xóa hoặc sửa âm thầm; chỉ công nhận K07 sẵn sàng sau hiệu chỉnh có quyền, tham chiếu và đối soát hợp lệ.
- [ ] Sự kiện E04 xe qua cổng không tự sinh trạng thái nhận tất cả kiện; báo cáo tách quan sát vật lý khỏi đã đối soát.
- [ ] Kiểm thử hạn Đông ở 15:35 đạt và 15:36 không đạt; giờ xe rời 15:45 không được dùng thay hạn sẵn sàng.
- [ ] VD404 hiển thị đúng K09 tại hub/K10 tại S01; không nhận đủ vận đơn và không tạo một lần giao khách từ việc tách chặng.
- [ ] COD dự kiến cộng đúng 2.000.000 đồng theo vận đơn, thực thu/bàn giao 0; mọi dòng tiền lệch có hồ sơ xác minh và hiệu chỉnh có dấu vết.
- [ ] Báo cáo có thời điểm chốt, phân biệt kế hoạch với đã xếp chuyến; Y01 không đóng hoàn thành đủ L01 và sự cố vẫn mở khi K10 chưa được xử lý.

## Tổng kết

Điểm cốt lõi của bài không phải đưa tất cả trạng thái về màu xanh. Một phương án khôi phục đáng tin phải bảo toàn danh tính kiện, lịch sử và trách nhiệm, đưa phần hàng đủ điều kiện đi tiếp, đồng thời giữ phần chưa giải quyết thành ngoại lệ có người chịu trách nhiệm. Nhờ đó điều hành biết phải làm gì tiếp theo, kho biết được nhận và xuất kiện nào, còn khách hàng không nhận một lời hứa dựa trên hành trình không có thật.

## Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu chuẩn sự kiện truy xuất và dữ liệu mô tả hàng hóa ở đâu, khi nào, trong bước nghiệp vụ nào; dùng để tham chiếu cách phân biệt thời điểm sự kiện với thời điểm ghi nhận và ngữ cảnh chuyển giao.
- [GS1 — Global Traceability Standard](https://www.gs1.org/standards/traceability): Tra cứu nguyên tắc nhận diện đối tượng và liên kết dữ liệu qua các bên, phục vụ bảo toàn dấu vết kiện giữa bảng kê gốc, bàn giao cứu viện và tiếp nhận hub.
- [UNECE — Vận tải đường bộ, Công ước CMR](https://unece.org/transport): Tra cứu văn bản CMR về chứng từ vận chuyển, tiếp nhận hàng và trách nhiệm người chuyên chở; dùng để đặt câu hỏi về bằng chứng và trách nhiệm khi hành trình gián đoạn. CMR chỉ áp dụng cho hợp đồng thuộc phạm vi của công ước, không tự trở thành quy tắc cho tình huống giả định hoặc mọi chuyến nội địa.

Các giới hạn tải, hạn chuyến, quyền xử lý và điều kiện COD trong bài là quy tắc tình huống đã cho, không được suy ra là yêu cầu pháp lý hoặc điều khoản bắt buộc của các chuẩn tham khảo. Khi áp dụng thực tế, đối chiếu hợp đồng, quy trình doanh nghiệp và thẩm quyền xử lý sự cố; bài không hướng dẫn thao tác kỹ thuật tại hiện trường.
