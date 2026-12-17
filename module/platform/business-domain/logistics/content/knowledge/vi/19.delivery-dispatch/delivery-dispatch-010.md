# Thực hành phân lại tuyến khi một nhân viên nghỉ đột xuất trước giờ xuất phát

> **Trọng tâm bài học:** Phân lại tuyến phải chứng minh đồng thời khả năng giao đúng cam kết, giới hạn tải và chuỗi bàn giao từng kiện, không chỉ chia lại số vận đơn. **Nguyên tắc cốt lõi:** Phân công mới chỉ thay kế hoạch; trách nhiệm giữ hàng chỉ chuyển theo bàn giao đã xác nhận, còn COD dự kiến không phải tiền đã thu.

## Mục tiêu học tập

- Lập phương án phân lại tuyến dựa trên thời gian phục vụ, tải còn lại, khung giao, tiền COD và khả năng bàn giao thực tế.
- Phân biệt việc đổi người phụ trách trên kế hoạch với việc chuyển trách nhiệm giữ từng kiện hàng.
- Xác định chứng từ phải hủy hiệu lực, chứng từ phải phát hành lại và điều kiện cho phép xuất phát.
- Viết quy tắc nghiệp vụ và tiêu chí nghiệm thu cho quét trùng, mất kết nối, cập nhật sai thứ tự, giao một phần và lệch COD.

Một nhân viên báo nghỉ khi hàng đã chia theo tuyến nhưng xe chưa rời kho. Công việc của điều phối không chỉ là chia đều số đơn cho những người còn lại. Phương án mới phải giao được trong các cam kết đã nhận, không quá tải, không bỏ sót kiện, không tạo hai người cùng chịu trách nhiệm và không biến số COD dự kiến thành khoản tiền đã thu.

Bài thực hành này thuộc nghiệp vụ **Điều phối giao hàng** trong logistics. Các mã, thời gian, tải trọng, hạn mức và quy tắc dưới đây là dữ liệu giả lập cho hàng hóa thông thường; không phải định mức chung cho mọi doanh nghiệp. Không cần dữ liệu bên ngoài để làm bài.

## 1. Bối cảnh và phạm vi xử lý

**Phạm vi:** từ lúc nhận tin nghỉ đến lúc ba tuyến thay thế được phép rời kho. Theo dõi sau giao chỉ dùng để kiểm tra ảnh hưởng của việc đổi tuyến đến bằng chứng giao hàng và đối soát COD. Bài không tối ưu toàn bộ mạng lưới, không thay chính sách giao hàng của khách gửi và không mặc nhiên thuê thêm người.

Một phương án chỉ hoàn tất khi cả hai lớp đều đúng:

1. **Kế hoạch hợp lệ:** đủ khả năng giao và được người có quyền duyệt.
2. **Thực địa khớp kế hoạch:** đúng kiện, đúng người nhận bàn giao, đúng bảng kê đang có hiệu lực.

## 2. Tình huống lúc 07:35

Tại kho K01, cả bốn tuyến dự kiến xuất phát lúc **08:00 cùng ngày**. Lúc 07:35, nhân viên Dũng của tuyến R-D báo nghỉ đột xuất. Người quản lý ca xác nhận Dũng chưa nhận hàng, chưa nhận tiền và chưa rời kho. Tám kiện của tuyến này đang ở ô chờ xuất D, do thủ kho giữ.

Ba nhân viên An, Bình và Chi vẫn làm việc. Họ có thể nhận thêm hàng nếu không phá cam kết của các điểm giao đã có. Ca này không có nhân viên dự phòng hoặc phương án thuê ngoài đã được phê duyệt. Nếu không có phương án đáp ứng, điều phối phải báo quản lý ca để quyết định giữ hàng hoặc xử lý cam kết; không tự đánh dấu khách đã đồng ý giao muộn.

Các mốc điều hành:

| Mốc | Yêu cầu |
|---|---|
| 07:35 | Ghi nhận vắng mặt, khóa xuất phát của R-D |
| Chậm nhất 07:48 | Quản lý ca duyệt phương án thay thế |
| Chậm nhất 07:50 | Kích hoạt kế hoạch mới, thu hồi hiệu lực bảng kê cũ của phần hàng chuyển tuyến |
| Chậm nhất 07:57 | Hoàn tất kiểm đếm, bàn giao và đối chiếu trước xuất phát |
| 08:00 | Chỉ các tuyến đã qua kiểm tra mới được rời kho |

Kế hoạch điều phối hiện hành có mã `DP-K01`, phiên bản `v17`. Phương án mới dự kiến là `v18`. Mọi thời điểm trong bài dùng cùng đồng hồ nghiệp vụ tại K01.

### 2.1. Bốn đối tượng không được gộp thành một

| Đối tượng | Vai trò trong tình huống |
|---|---|
| Đơn hàng | Yêu cầu mua bán/đáp ứng của khách; không đồng nghĩa với một chuyến giao |
| Vận đơn | Hồ sơ vận chuyển xác định nơi nhận, điều kiện giao và số tiền cần thu |
| Kiện hàng | Đơn vị vật lý có mã riêng, được kiểm đếm và chuyển trách nhiệm qua quét mã |
| Lần giao | Một lần thực hiện giao theo định nghĩa nghiệp vụ của đơn vị vận chuyển; không phát sinh chỉ vì đổi người hoặc đổi tuyến |

Trong bài có **5 đơn hàng, 6 vận đơn và 8 kiện** cần phân lại. Đơn `DH-504` được tách thành hai vận đơn giao tới hai địa chỉ khác nhau theo yêu cầu đã xác nhận. Không gom hai điểm đó thành một lần dừng chỉ vì cùng mã đơn hàng. Chưa vận đơn nào có lần giao thực tế trong ngày; đổi R-D sang tuyến khác không được tăng số lần giao thất bại.

## 3. Bộ dữ liệu thực hành

### 3.1. Hàng chưa xuất của R-D

Khung giao được tính theo **thời điểm hoàn thành bàn giao cho người nhận**, không phải thời điểm nhân viên tới cổng. Toàn bộ khung/hạn trong bảng là ràng buộc cứng của bài. Chưa có chấp thuận nới thời gian.

Khối lượng và thể tích là tổng của từng dòng vận đơn. Các kiện đã đóng gói, có kích thước phù hợp phương tiện của ba nhân viên; không có yêu cầu xử lý đặc biệt. Không tách hai kiện trong cùng một vận đơn cho hai người giao ở phương án chính.

| Đơn hàng | Vận đơn | Mã kiện | Khu vực | Khối lượng | Thể tích | COD phải thu | Điều kiện hoàn thành giao | Phục vụ tại điểm |
|---|---|---|---|---:|---:|---:|---|---:|
| DH-501 | VD-501 | K501-01, K501-02 | Bắc | 16 kg | 0,08 m³ | 1.200.000 đ | Từ 09:00 đến 09:30 | 8 phút |
| DH-502 | VD-502 | K502-01 | Bắc | 10 kg | 0,06 m³ | 800.000 đ | Không muộn hơn 11:00 | 7 phút |
| DH-503 | VD-503 | K503-01 | Đông | 12 kg | 0,08 m³ | 0 đ | Không muộn hơn 10:30 | 7 phút |
| DH-504 | VD-504 | K504-01, K504-02 | Đông | 18 kg | 0,12 m³ | 2.000.000 đ | Từ 10:00 đến 11:00 | 10 phút |
| DH-504 | VD-505 | K505-01 | Nam | 8 kg | 0,04 m³ | 600.000 đ | Không muộn hơn 11:30 | 7 phút |
| DH-505 | VD-506 | K506-01 | Nam | 14 kg | 0,09 m³ | 0 đ | Không muộn hơn 11:00 | 8 phút |
| **Tổng** | **6 vận đơn** | **8 kiện** | | **78 kg** | **0,47 m³** | **4.600.000 đ** | | **47 phút** |

Các vận đơn không cho phép giao một phần theo mặc định. Muốn giao một phần phải có phê duyệt riêng, phạm vi kiện được giao và quy tắc thu tiền rõ ràng trước khi thực hiện. Không suy số tiền được thu bằng cách chia đều COD cho số kiện.

### 3.2. Năng lực còn lại sau khi giữ nguyên hàng của ba tuyến

Các con số là **phần có thể nhận thêm**, không phải tổng tải của phương tiện. Tải hiện có và thời gian phục vụ các điểm cũ đã được tính vào kế hoạch nền. Tất cả nhân viên đều có quyền nhận các loại hàng và thu COD trong bài.

| Nhân viên / tuyến | Số kiện nhận thêm tối đa | Khối lượng thêm tối đa | Thể tích thêm tối đa | Dư địa COD | Dự kiến kết thúc tuyến nền | Hạn kết thúc cứng |
|---|---:|---:|---:|---:|---|---|
| An / R-A | 3 | 30 kg | 0,18 m³ | 2.500.000 đ | 10:40 | 11:45 |
| Bình / R-B | 3 | 32 kg | 0,22 m³ | 2.500.000 đ | 10:50 | 12:00 |
| Chi / R-C | 2 | 24 kg | 0,15 m³ | 1.000.000 đ | 11:00 | 12:00 |

**Dư địa COD** trong bài là hạn mức tiền còn có thể tăng thêm ở mức đỉnh trước lần nộp tiền kế tiếp, sau khi đã tính phần dự kiến của tuyến nền. Đây là giới hạn kiểm soát nội bộ giả lập. Không trừ dư địa chỉ vì đã in bảng kê, không ghi nhân viên đang nợ COD khi họ chưa thu tiền và không tự giả định sẽ có lần nộp tiền giữa tuyến.

Giới hạn số kiện là giới hạn xếp giữ hàng của ca này, áp dụng đồng thời với khối lượng và thể tích. Dù chưa quá kg, phương án vẫn không hợp lệ nếu vượt số kiện hoặc thể tích.

### 3.3. Các nhóm chèn tuyến đã được kiểm tra

Để tập trung vào quyết định điều phối, ca thực hành cung cấp kết quả khảo sát đường và chèn điểm sau đây. Đây là đầu vào giả lập lúc 07:40, không phải thời gian di chuyển thực tế được bảo đảm. Người học không cần dựng lại bản đồ.

Chỉ có ba gói chèn đã được kiểm tra đầy đủ. **Mỗi tuyến được nhận tối đa một gói**; mọi cách tách hoặc kết hợp khác phải tính lại tải, khung giao và các điểm cũ, không được cộng cơ học các thời gian trong bảng.

| Gói | Vận đơn | Số kiện | Khối lượng | Thể tích | COD |
|---|---|---:|---:|---:|---:|
| G-Bắc | VD-501, VD-502 | 3 | 26 kg | 0,14 m³ | 2.000.000 đ |
| G-Đông | VD-503, VD-504 | 3 | 30 kg | 0,20 m³ | 2.000.000 đ |
| G-Nam | VD-505, VD-506 | 2 | 22 kg | 0,13 m³ | 600.000 đ |

| Gói / tuyến nhận | Kết quả kiểm tra thời gian của gói chèn |
|---|---|
| G-Bắc → R-A | VD-501: đến 09:10, xong 09:18; VD-502: đến 09:40, xong 09:47. Kết thúc toàn tuyến 11:25; các điểm cũ còn đúng cam kết |
| G-Bắc → R-B | VD-501 sớm nhất xong 10:05, vi phạm hạn 09:30 |
| G-Bắc → R-C | Không lập thời gian chi tiết vì vượt số kiện và khối lượng nhận thêm |
| G-Đông → R-A | Không lập thời gian chi tiết vì vượt thể tích nhận thêm |
| G-Đông → R-B | VD-503: đến 09:20, xong 09:27; VD-504: đến 10:10, xong 10:20. Kết thúc toàn tuyến 11:40; các điểm cũ còn đúng cam kết |
| G-Đông → R-C | Không lập thời gian chi tiết vì vượt số kiện, khối lượng, thể tích và dư địa COD |
| G-Nam → R-A | VD-506 sớm nhất xong 11:15, vi phạm hạn 11:00 |
| G-Nam → R-B | Kết thúc toàn tuyến sớm nhất 12:10, vi phạm hạn kết thúc tuyến |
| G-Nam → R-C | VD-506: đến 09:35, xong 09:43; VD-505: đến 10:10, xong 10:17. Kết thúc toàn tuyến 11:40; các điểm cũ còn đúng cam kết |

Thời gian kết thúc toàn tuyến đã bao gồm hành trình, phục vụ các điểm cũ và mới, cùng phần chờ cần thiết trong mô hình của ca. Không cộng thêm 47 phút phục vụ vào các mốc kết thúc này lần nữa.

## 4. Sản phẩm mẫu: hồ sơ phân lại tuyến đầu-cuối

Đầu vào của hồ sơ mẫu là toàn bộ ca K01 ở mục 2–3: tám kiện còn ở kho, kế hoạch v17 bị khóa và ba gói chèn đã kiểm tra. Đầu ra là bộ phương án v18 ở mục 5, trình tự và bảng kê bàn giao ở mục 6, các bất biến dữ liệu ở mục 7, quy tắc nghiệm thu ngoại lệ ở mục 8 và danh mục hồ sơ kết thúc ở mục 9. Bộ hồ sơ phải trả lời đủ bốn nhóm yêu cầu sau; đây là yêu cầu của ví dụ hoàn chỉnh, không phải bốn bài luyện tập độc lập.

### 4.1. Nhóm yêu cầu 1 — Khoanh vùng ảnh hưởng

1. Liệt kê đối tượng cần khóa ngay khi nhận tin nghỉ.
2. Ghi rõ tám kiện đang do ai giữ và căn cứ nào xác nhận chưa bàn giao cho Dũng.
3. Phân biệt những phần phải đổi trên kế hoạch với trạng thái vận chuyển không được đổi chỉ vì nhân viên nghỉ.

### 4.2. Nhóm yêu cầu 2 — Chọn cách phân lại

1. Chọn người nhận từng gói. Chứng minh đủ đồng thời số kiện, kg, m³, dư địa COD và thời gian.
2. Tính mức sử dụng phần tải còn lại theo từng chiều và khoảng đệm trước hạn kết thúc tuyến.
3. Giải thích vì sao “chia mỗi người hai vận đơn” chưa phải quy tắc phân tuyến đủ dùng.
4. Nêu điều kiện nào sẽ làm bạn dừng phê duyệt, dù bảng tính tải vẫn đạt.

### 4.3. Nhóm yêu cầu 3 — Thiết kế bàn giao

Lập trình tự từ 07:35 đến 08:00. Chỉ rõ người quyết định, người sửa kế hoạch, người giao hàng vật lý, người nhận hàng và bằng chứng phải lưu. Kế hoạch phải thu hồi được bảng kê cũ nhưng không làm mất lịch sử `v17`.

### 4.4. Nhóm yêu cầu 4 — Viết tiêu chí nghiệm thu

Với mỗi trường hợp sau, nêu kết quả mong đợi về hàng, tuyến, trách nhiệm, lần giao và tiền:

- Quét `K501-01` hai lần nhưng chưa quét `K501-02`.
- Thiết bị nhận lại bản phân công `v17` sau khi `v18` có hiệu lực.
- Mất kết nối trước khi hoàn tất bàn giao.
- Một bản ghi “Dũng đã nhận K503-01 lúc 07:30” đến hệ thống lúc 07:53.
- Không tìm thấy `K504-02` khi đếm hàng thực tế.
- Sau khi xuất phát, người nhận VD-501 chỉ muốn nhận một trong hai kiện.
- Nhân viên khai đã thu 1.200.000 đ cho VD-501 nhưng tiền nộp chỉ là 1.100.000 đ.

Phần tiếp theo hoàn thiện hồ sơ mẫu theo đúng bốn nhóm yêu cầu. Các bài luyện tập độc lập có đáp án ẩn nằm sau ví dụ.

## 5. Sản phẩm mẫu: phương án đủ điều kiện

### 5.1. Phân công được chọn

| Tuyến mới | Hàng nhận thêm | Kiện | kg | m³ | COD dự kiến tăng | Hoàn thành tuyến | Đệm trước hạn kết thúc |
|---|---|---:|---:|---:|---:|---|---:|
| R-A / An | VD-501, VD-502 | 3 | 26 | 0,14 | 2.000.000 đ | 11:25 | 20 phút |
| R-B / Bình | VD-503, VD-504 | 3 | 30 | 0,20 | 2.000.000 đ | 11:40 | 20 phút |
| R-C / Chi | VD-505, VD-506 | 2 | 22 | 0,13 | 600.000 đ | 11:40 | 20 phút |
| **Tổng phân lại** | **6 vận đơn** | **8** | **78** | **0,47** | **4.600.000 đ** | | |

Đây là phương án khả thi duy nhất trong **tập gói đã được kiểm tra**, không phải bằng chứng tối ưu toàn cục. Các cách chia khác chưa được khảo sát không tự động bị coi là không thể làm, nhưng chưa đủ căn cứ để duyệt trong ca này.

Kiểm tra phần năng lực sử dụng:

| Tuyến | Số kiện / phần còn lại | Khối lượng / phần còn lại | Thể tích / phần còn lại | COD / dư địa |
|---|---|---|---|---|
| R-A | 3/3 = 100% | 26/30 ≈ 86,7% | 0,14/0,18 ≈ 77,8% | 2,0/2,5 = 80% |
| R-B | 3/3 = 100% | 30/32 ≈ 93,8% | 0,20/0,22 ≈ 90,9% | 2,0/2,5 = 80% |
| R-C | 2/2 = 100% | 22/24 ≈ 91,7% | 0,13/0,15 ≈ 86,7% | 0,6/1,0 = 60% |

Cả ba tuyến đều hết dư địa **số kiện** của ca. Không còn chỗ cho một kiện bổ sung dù vẫn còn dư kg. Quyết định nhận hàng phát sinh sau đó phải mở một lần đánh giá mới.

Các mốc hoàn thành giao mới đều đạt:

- VD-501 xong 09:18, nằm trong 09:00–09:30 và còn 12 phút trước hạn riêng của điểm này.
- VD-502 xong 09:47, sớm hơn hạn 11:00.
- VD-503 xong 09:27, sớm hơn hạn 10:30.
- VD-504 xong 10:20, nằm trong 10:00–11:00.
- VD-506 xong 09:43, sớm hơn hạn 11:00; VD-505 xong 10:17, sớm hơn hạn 11:30.

Tuyến kết thúc còn 20 phút không có nghĩa mọi điểm giao cũng dư 20 phút. VD-501 là điểm nhạy nhất về thời gian trong phần hàng được chuyển; việc xuất phát trễ hoặc xếp sai thứ tự phải đánh giá lại điểm này trước.

### 5.2. Các cách chọn sai cần bác bỏ bằng lý do cụ thể

- **Bắc giao Bình vì còn đủ tải:** không đạt khung hoàn thành VD-501. Khả năng chở hàng không thay thế khả năng đến đúng giờ.
- **Đông giao An vì gần tuyến:** 0,20 m³ lớn hơn 0,18 m³ còn lại. Không giảm thể tích trên giấy để hợp thức hóa phương án.
- **Nam giao Bình vì COD thấp:** toàn tuyến kết thúc 12:10, vượt hạn ca dù riêng hàng Nam có thể giao xong.
- **Mỗi người hai vận đơn nên công bằng:** kết quả đúng trong phương án này chỉ là trùng hợp. Hai vận đơn có thể là hai kiện hoặc nhiều kiện, số điểm và thời gian phục vụ cũng khác nhau.
- **Để nguyên tên Dũng rồi gọi điện nhờ người khác giao hộ:** tạo bảng kê và trách nhiệm sai người; bằng chứng giao hàng, tiền thu và tra soát sau đó khó đối chiếu.

### 5.3. Các điều kiện phải kiểm lại trước khi duyệt

Phương án chỉ có hiệu lực nếu dữ liệu đầu vào vẫn đúng tại lúc duyệt: người nhận thêm thực sự sẵn sàng, phương tiện phù hợp, hàng chưa chuyển trách nhiệm, hàng nền không phát sinh thay đổi, khung giao còn hiệu lực và các dự báo thời gian chưa mất giá trị vì sự cố mới.

Nếu có kiện chưa rõ vị trí, xuất hiện chứng cứ Dũng đã nhận hàng hoặc thời gian bàn giao không thể kịp 07:57, phải xử lý ngoại lệ trước. Không dùng trạng thái “đã phân tuyến” để che một kiện chưa tìm thấy.

### 5.4. Ba quyết định thiết kế và lý do

1. **Kiểm tra từng chiều thay vì một điểm tải tổng hợp:** số kiện, kg, m³, COD và thời gian đều là ràng buộc cứng. Vì vậy R-A không nhận G-Đông dù đủ kg, còn R-B không nhận G-Bắc dù đủ tải; không có điểm số trung bình nào bù được một điều kiện bị vi phạm.
2. **Tách duyệt kế hoạch, bàn giao và xuất phát thành ba cổng:** người duyệt xác nhận phương án khả thi, thủ kho và nhân viên xác nhận hàng thực nhận, người kiểm soát xuất xác nhận đủ điều kiện rời kho. Nhờ vậy kích hoạt v18 không tự chuyển tám kiện đang ở kho sang trách nhiệm nhân viên.
3. **Bảo toàn tập mã và lịch sử phiên bản:** bảng kê mới tham chiếu phần v17 bị thay thế, nhật ký giữ cả thời điểm xảy ra và thời điểm nhận. Thiết kế này cho phép tra lại sự kiện Dũng nhận hàng gửi muộn mà không dùng bản đến cuối để ghi đè trách nhiệm hiện tại.

**Nhánh biên của sản phẩm mẫu:** nếu thiếu K504-02 hoặc phát sinh bằng chứng mâu thuẫn về K503-01, dừng phần hàng liên quan và đưa hồ sơ vào xử lý ngoại lệ ở mục 8. Phương án đạt tải trên giấy chưa phải giấy phép xuất kho; sửa phạm vi hàng hoặc giờ xuất phải kiểm tra lại cam kết và phê duyệt phần bị ảnh hưởng.

## 6. Từ phương án đến hàng được phép xuất kho

Sơ đồ sau nối quyết định kế hoạch với hai cổng kiểm soát hàng thực tế. Nhánh giữ hàng không tự tạo một lần giao thất bại.

```mermaid
flowchart TD
    A["Nhận tin nghỉ và khóa xuất R-D"] --> B["Đếm 8 mã kiện và xác minh người giữ"]
    B --> C["Lập v18 và kiểm tra tải, COD, khung giao"]
    C --> D{"Đủ ràng buộc và được duyệt?"}
    D -->|Không| H["Giữ phần ảnh hưởng và báo quản lý ca"]
    D -->|Có| E["Kích hoạt v18 và vô hiệu phần v17 bị thay"]
    E --> F["Quét từng kiện và xác nhận người giao, nhận"]
    F --> G{"Đủ mã, đúng phiên bản và hết xung đột?"}
    G -->|Không| H
    H --> I["Xác minh và đánh giá lại phương án"]
    I --> C
    G -->|Có| J["Kiểm tra trực tuyến trước xuất kho"]
    J --> K{"Đủ điều kiện xuất và giờ giao còn khả thi?"}
    K -->|Không| H
    K -->|Có| L["Ghi nhận xuất phát theo bảng kê hiệu lực"]
```

### 6.1. Trình tự thao tác và điểm kiểm soát

| Thời gian mục tiêu | Hành động | Người thực hiện / quyết định | Bằng chứng và điều kiện chuyển bước |
|---|---|---|---|
| 07:35–07:36 | Xác nhận vắng, khóa xuất phát R-D và ngăn tạo bàn giao mới theo phân công cũ | Quản lý ca xác nhận; điều phối khóa | Lý do, người xác nhận, thời điểm và phạm vi khóa; chưa sửa lịch sử hàng |
| 07:36–07:40 | Đếm lại tám kiện tại ô D, đối chiếu nhật ký bàn giao | Thủ kho và người kiểm tra ca | Danh sách mã kiện, vị trí, tình trạng; không có bàn giao hợp lệ cho Dũng |
| 07:40–07:46 | Lập bản nháp `v18`, kiểm tra tải và thời gian, lấy xác nhận sẵn sàng | Điều phối; An, Bình, Chi xác nhận | Bảng so sánh cũ/mới, kết quả kiểm tra, ba xác nhận nhận thêm |
| 07:46–07:48 | Duyệt phân lại | Quản lý ca có quyền | Quyết định duyệt gắn với đúng nội dung bản nháp; sửa nội dung sau duyệt phải duyệt lại |
| 07:48–07:50 | Kích hoạt `v18`, phát hành bảng kê mới, vô hiệu phần bị thay thế của `v17` | Điều phối | Chỉ một phân công hiệu lực cho mỗi vận đơn; các thiết bị nhận đúng phiên bản |
| 07:50–07:55 | Chuyển hàng từ ô D sang ô tuyến, quét từng kiện và xác nhận bàn giao | Thủ kho giao; từng nhân viên nhận | R-A đúng 3 kiện, R-B đúng 3 kiện, R-C đúng 2 kiện, kèm người giao/nhận và thời điểm |
| 07:55–07:57 | Đối chiếu đủ mã, tải, bảng kê COD và trạng thái nhận hàng | Thủ kho và điều phối | Không còn mã thiếu, thừa, trùng trách nhiệm hoặc ngoại lệ chưa đóng trên tuyến xin xuất |
| 08:00 | Cho phép các tuyến đã đạt kiểm tra rời kho | Người kiểm soát xuất kho theo phân quyền | Nhật ký xuất phát gắn với tuyến, người, phương tiện và bảng kê hiệu lực |

Các mốc là mục tiêu thao tác, không được ghi lùi thời gian để tạo cảm giác đã kịp hạn. Tuyến nào chưa đủ điều kiện thì giữ tuyến đó và tính lại tác động trễ; tuyến khác chỉ được xuất nếu thật sự độc lập với ngoại lệ, không cần giữ người hoặc hàng để hỗ trợ xử lý.

### 6.2. Bảng kê mới phải đủ thông tin để đối chiếu

Tối thiểu phải có:

- Mã bảng kê, mã tuyến, ngày ca, phiên bản kế hoạch và người giao được phân công.
- Danh sách vận đơn, **từng mã kiện**, địa chỉ/điểm giao, khung giờ và thứ tự phục vụ đã xác nhận.
- Số kiện, tổng kg, tổng m³, yêu cầu xử lý nếu có.
- COD từng vận đơn, tổng COD dự kiến, phương thức thu được phép; không ghi tổng này là tiền nhân viên đã nhận.
- Tham chiếu bảng kê bị thay thế, lý do phân lại, người duyệt, người lập và thời điểm hiệu lực.
- Phần xác nhận bàn giao hàng thực tế tách biệt với phần duyệt kế hoạch.

Bảng kê cũ được giữ để tra soát, mang dấu hiệu hết hiệu lực đối với các vận đơn đã chuyển. Hàng nền của R-A, R-B, R-C vẫn có lịch sử đầy đủ; không hủy hàng nền khi phát hành bảng kê tổng hợp mới. Không để một bản in `v17` không đánh dấu trở thành chỉ dẫn lấy hàng ngoài kho.

### 6.3. Trạng thái và trách nhiệm qua từng lớp

| Thời điểm | Phân công | Vị trí / trách nhiệm giữ hàng | Trạng thái giao thực tế |
|---|---|---|---|
| Trước tin nghỉ | Dũng / R-D theo `v17` | Kho K01, ô D; thủ kho giữ | Chưa xuất kho, chưa có lần giao |
| Đã duyệt nhưng chưa kích hoạt | `v17` bị khóa; `v18` còn chờ hiệu lực | Vẫn do kho giữ | Không đổi chỉ vì đã duyệt |
| `v18` có hiệu lực, chưa bàn giao | An/Bình/Chi theo từng vận đơn | Kho giữ; có thể đang chuyển ô nội bộ | Chưa xuất kho |
| Bàn giao từng kiện được xác nhận | Người nhận theo bảng kê mới | Chuyển trách nhiệm đúng từng kiện đã nhận | Đã nhận bàn giao, nhưng chưa đồng nghĩa đã rời kho |
| Được xác nhận xuất phát | Tuyến mới đang thực hiện | Nhân viên trên tuyến chịu trách nhiệm | Đã xuất kho/đang đi giao theo từ điển trạng thái của đơn vị |

Tên trạng thái có thể khác giữa các hệ thống, nhưng ý nghĩa không được trộn. Chuyển vị trí từ ô D sang ô A không phải bằng chứng An đã nhận hàng. Nếu bàn giao được một phần danh sách, hệ thống phải biểu diễn đúng phần đã nhận, không tự xác nhận toàn vận đơn hoặc toàn bảng kê.

Với `VD-501`, chỉ khi An nhận cả `K501-01` và `K501-02` thì vận đơn mới đủ điều kiện bàn giao trọn vẹn của bài. Nếu chỉ nhận một kiện, phần còn lại vẫn phải xác định được vị trí và người giữ; tuyến chưa được mang vận đơn đó đi giao như một vận đơn đầy đủ.

## 7. Quy tắc dữ liệu phục vụ vận hành

### 7.1. Những bất biến phải bảo vệ

1. Mỗi kiện có tối đa một người hoặc bộ phận chịu trách nhiệm giữ hàng tại một thời điểm nghiệp vụ đã xác nhận.
2. Một vận đơn chưa thực hiện không có hai tuyến giao đang hiệu lực song song trong phạm vi ca này.
3. Tập mã kiện được phân lại phải bảo toàn: không mất mã, không sinh thêm mã và không có mã được nhận ở hai tuyến.
4. Phân công và chuyển trách nhiệm chỉ có hiệu lực theo đúng quyền duyệt, xác nhận bàn giao và phiên bản liên quan.
5. Phân lại tuyến không tự tạo POD, không tạo thất bại giao, không tăng lần giao và không phát sinh tiền COD đã thu.
6. Khi hoàn tất giao, POD phải nối được từ vận đơn tới đúng kiện, người thực hiện và phân công có hiệu lực tại thời điểm giao.

Đối chiếu tập mã của bài:

```text
Hàng của R-D trước phân lại = {K501-01, K501-02, K502-01,
                             K503-01, K504-01, K504-02,
                             K505-01, K506-01}

R-A nhận thêm = {K501-01, K501-02, K502-01}
R-B nhận thêm = {K503-01, K504-01, K504-02}
R-C nhận thêm = {K505-01, K506-01}

Hợp ba tập nhận thêm = đúng tập hàng R-D trước phân lại
Giao của bất kỳ hai tập nhận thêm = rỗng
```

Đếm tổng bằng 8 vẫn chưa đủ: có thể quét trùng một mã và bỏ sót mã khác. Phải đối chiếu cả tập mã và số lượng.

### 7.2. Nhật ký tối thiểu để xử lý tranh chấp

Mỗi bản ghi phân lại, quét nhận hoặc xuất phát cần truy được: mã sự kiện, loại nghiệp vụ, mã kiện/vận đơn liên quan, tuyến, người thao tác, người giao/nhận khi có, thiết bị, địa điểm, phiên bản bảng kê, thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận bản ghi. Sự kiện phân lại còn cần lý do và người duyệt.

Mã sự kiện giúp nhận ra cùng một lần thao tác được gửi lại do mạng chập chờn. Đối chiếu mã kiện, loại thao tác và bước nghiệp vụ giúp phát hiện hai lần quét khác mã sự kiện nhưng thực chất lặp. Không loại bỏ mọi lần xuất hiện lại của một mã kiện: kiện có thể được quét hợp lệ ở nhiều điểm bàn giao khác nhau.

Không lấy “bản ghi đến hệ thống sau cùng” làm sự thật duy nhất. Bản quét cũ gửi muộn không được ghi đè người nhận hàng mới mà không xét thời điểm xảy ra, chứng từ và chuỗi bàn giao. Các kiểm soát này nhằm ngăn xuất sai hàng và quy sai trách nhiệm, không phải yêu cầu một công nghệ triển khai cụ thể.

## 8. Ngoại lệ và tiêu chí nghiệm thu

### 8.1. Quét trùng và hàng thiếu

**Tình huống:** An quét `K501-01` hai lần, sau đó quét `K502-01` nhưng chưa quét `K501-02`.

**Kết quả đúng:** số kiện khác nhau đã xác nhận là 2/3, không phải 3/3. Hệ thống không hoàn thành bảng kê R-A và không cho VD-501 đủ điều kiện xuất. Nhật ký có thể lưu lần quét lặp với kết quả cảnh báo, nhưng không tạo lần nhận hàng, tải hoặc COD dự kiến bổ sung.

**Nghiệm thu:** gửi lại cùng bản ghi nhiều lần và quét lại bằng một thao tác khác đều không làm tăng số kiện đã nhận. Sau khi quét đúng `K501-02` và hoàn thành xác nhận của người giao/nhận, R-A mới đạt 3/3 nếu các điều kiện khác vẫn đúng.

**Tình huống khác:** kho không tìm thấy `K504-02`.

Không được mượn mã `K504-01` để đủ số lượng hoặc ghi mất như một lần giao thất bại. Giữ xử lý VD-504, xác minh lần quét cuối và vị trí thực tế. Trong dữ liệu gốc chưa có quyền giao một phần, vì vậy Bình không được tự mang một kiện của VD-504 đi giao như phương án đã hoàn tất. Nếu bỏ VD-504 khỏi lần xuất, phải sửa phương án, bảng kê, tổng tải/COD và phê duyệt lại phần bị ảnh hưởng. Việc VD-503 có thể xuất riêng phải được điều phối xác nhận theo phương án mới, không suy từ phép đếm 2/3.

### 8.2. Phiên bản cũ và mất kết nối

**Tình huống:** sau 07:50, thiết bị của An nhận lại dữ liệu `v17`.

**Kết quả đúng:** bản cũ không làm An mất phần hàng mới hoặc làm Dũng trở lại thành người giao. Bản xem cũ được nhận diện là hết hiệu lực; thao tác xin nhận hàng theo phân công đó bị chặn hoặc đưa vào xử lý ngoại lệ, không được xác nhận thành bàn giao hợp lệ mới.

**Tình huống:** mất mạng lúc 07:52, sau khi một số kiện đã được xác nhận trước đó.

Trong ca này, quy tắc đã chọn là **phải đối chiếu trực tuyến xong mới mở xuất kho**. Các xác nhận đã hoàn tất vẫn giữ nguyên. Bản quét mới lưu tạm ngoại tuyến chỉ là bằng chứng chờ kiểm tra, chưa đủ mở cổng xuất phát. Người giữ thực tế của từng kiện phải được ghi rõ trên sổ ngoại lệ/biên bản của kho; không để mất mạng làm mờ trách nhiệm.

Khi có mạng lại, đối chiếu bản ghi theo mã sự kiện, phiên bản và thực trạng hàng; không nhận hai lần vì thiết bị gửi lại. Nếu quá 07:57, tính lại giờ xuất và cam kết giao trước khi cho đi. Không ghi giả giờ nhận để giữ kế hoạch 08:00.

Nếu doanh nghiệp muốn có cơ chế xuất kho ngoại tuyến, đó là một quy trình ngoại lệ khác cần quyền phê duyệt, chứng từ và cách chống bàn giao trùng riêng. Không tự coi việc ứng dụng có lưu ngoại tuyến là đã được phép vận hành như vậy.

### 8.3. Cập nhật sai thứ tự làm thay đổi giả định giữ hàng

**Tình huống:** lúc 07:53 hệ thống mới nhận sự kiện “Dũng đã nhận K503-01 lúc 07:30”.

Sự kiện này mâu thuẫn với xác nhận ban đầu rằng Dũng chưa nhận hàng. Không được bỏ qua vì sự kiện đến muộn, cũng không tự chuyển trách nhiệm từ Bình về Dũng chỉ vì vừa nhận bản ghi.

**Cách xử lý:** giữ xuất phần hàng liên quan, kiểm tra tính hợp lệ của sự kiện, chữ ký/xác nhận bàn giao và vị trí thực tế. Nếu xác nhận đó là bàn giao thật, phải bổ sung quá trình nhận lại từ Dũng hoặc người có trách nhiệm rồi mới bàn giao cho Bình. Nếu là bản ghi sai, người có quyền lập bút toán/biên bản điều chỉnh có lý do, giữ dấu vết cũ. Không sửa xóa lịch sử để khớp phương án.

**Nghiệm thu:** bản ghi chưa giải quyết không được tạo hai người giữ cùng kiện; R-B không được xuất với K503-01 khi chuỗi trách nhiệm còn mâu thuẫn. Các tuyến không liên quan chỉ được đi sau khi kiểm tra rằng ngoại lệ không ảnh hưởng hàng hoặc nguồn lực của họ.

### 8.4. Giao một phần sau khi đã đổi người giao

**Tình huống:** tại điểm nhận VD-501, khách chỉ muốn nhận `K501-01`.

Việc đổi từ Dũng sang An không tạo quyền giao một phần. An cần xử lý theo quy tắc giao không trọn vẹn đã được doanh nghiệp cho phép; không tự đánh dấu cả vận đơn thành công.

Nếu có phê duyệt giao một phần, tối thiểu phải xác định:

- Khách/chủ hàng có thẩm quyền đã chấp thuận phần nào; `K501-01` giao, `K501-02` giữ lại hay đưa về theo quy trình nào.
- Số tiền được thu là bao nhiêu theo hướng dẫn hợp lệ. Không mặc nhiên thu 600.000 đ vì “một trong hai kiện”.
- POD thể hiện đúng mã kiện đã nhận, người nhận, thời điểm, nhân viên An và tham chiếu vận đơn/phân công hợp lệ; không tạo POD cho kiện chưa giao.
- Kiện còn lại vẫn có người giữ và trạng thái rõ ràng. Trạng thái cấp vận đơn phản ánh giao một phần/chưa hoàn tất theo từ điển nghiệp vụ, không che bằng “đã giao đủ”.

Đổi tuyến trước giờ xuất không phải lần giao thứ hai. Chỉ ghi nhận lần giao thực tế theo tiêu chí của đơn vị, không cộng một lần cho Dũng vì anh ấy nghỉ.

### 8.5. Lệch tiền COD

**Tình huống:** VD-501 được giao đủ, khoản phải thu được duyệt vẫn là 1.200.000 đ; An ghi đã thu đủ nhưng lúc nộp chỉ có 1.100.000 đ.

```text
COD phải thu hợp lệ của VD-501              1.200.000 đ
Tiền An khai đã thu                         1.200.000 đ
Tiền thực nộp được xác nhận                 1.100.000 đ
Chênh lệch khai thu so với thực nộp            100.000 đ
```

Đây là chênh lệch cần đối soát, chưa đủ căn cứ kết luận khách nợ hoặc nhân viên chiếm dụng. Kiểm tra POD, xác nhận thanh toán, giao dịch chuyển khoản nếu có, bảng kê nộp tiền và các khoản nộp khác. Không trừ 100.000 đ khỏi COD vận đơn để làm khớp sổ, không chuyển trách nhiệm tiền cho Dũng chỉ vì tên anh ấy có trên `v17`.

Trong giả định không có khoản thanh toán hay điều chỉnh hợp lệ nào khác, khoản chênh 100.000 đ phải còn mở trên hồ sơ đối soát của người đã thu. Đóng giao hàng về mặt vật lý không đồng nghĩa đóng đối soát tiền. Trường hợp có giao một phần được duyệt phải đối chiếu với nghĩa vụ COD đã được điều chỉnh hợp lệ, không lấy tổng gốc để quy thiếu tiền một cách máy móc.

**Nghiệm thu:** quét hoặc gửi lại POD không tạo thêm khoản đã thu; tổng COD dự kiến 4.600.000 đ của phần phân lại không bị ghi thành tiền nộp. Từng khoản thực thu/nộp truy được về vận đơn, nhân viên, phương thức thanh toán và bảng kê liên quan.

### 8.6. Tiêu chí nghiệm thu tổng hợp của hồ sơ mẫu

| Mã | Given — Điều kiện ban đầu | When — Sự kiện | Then — Kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | v18 đã duyệt, tám kiện vẫn tại ô D, chưa có bàn giao | Kích hoạt v18 | Người được phân công đổi theo v18; người giữ vẫn là kho; không tạo lần giao, POD hoặc khoản thực thu |
| AC-02 | R-A cần đúng ba mã K501-01, K501-02, K502-01 | Nhận ba lượt quét nhưng chỉ có hai mã khác nhau | Hiển thị 2/3 kiện; không xác nhận đủ VD-501 và không mở xuất R-A |
| AC-03 | Bàn giao đủ theo v18, đối chiếu trực tuyến thành công, không còn ngoại lệ, dự báo vẫn đạt | Người có quyền xác nhận xuất phát | Lưu người, tuyến, phiên bản và thời điểm xuất; không ghi 2.000.000 đ COD dự kiến của R-A thành tiền đã thu |
| AC-04 | Sự kiện K503-01 do Dũng nhận lúc 07:30 đến lúc 07:53 | Kiểm tra chuỗi trách nhiệm phát hiện xung đột | Giữ phần liên quan, mở xác minh; không tự ghi đè Bình thành Dũng, không xóa sự kiện cũ |
| AC-05 | VD-501 có POD giao đủ và khai thu 1.200.000 đ, chỉ xác nhận nộp 1.100.000 đ | Đối soát không tìm thấy khoản hợp lệ khác | Giữ chênh lệch 100.000 đ để xử lý; không giảm COD gốc và không đóng đối soát chỉ vì giao hàng đã xong |

## 9. Hồ sơ kết thúc và cách đánh giá bài làm

Một bộ kết quả đạt yêu cầu gồm:

1. Bản so sánh `v17` → `v18`, có lý do nghỉ đột xuất, phần hàng bị ảnh hưởng, phép kiểm tra năng lực/thời gian và người duyệt.
2. Bảng phân công mới: An nhận 3 kiện của VD-501/502, Bình nhận 3 kiện của VD-503/504, Chi nhận 2 kiện của VD-505/506.
3. Bằng chứng thu hồi hiệu lực bảng kê cũ, xác nhận thiết bị sử dụng bản mới và lịch sử không bị xóa.
4. Nhật ký bàn giao đủ tám **mã kiện khác nhau**, người giao/nhận, vị trí và thời gian, cùng kết quả kiểm tra trước xuất phát.
5. Bảng kê COD dự kiến thêm 2.000.000 đ, 2.000.000 đ và 600.000 đ, tách biệt hoàn toàn với sổ thực thu và thực nộp.
6. Danh sách ngoại lệ còn mở hoặc xác nhận không còn ngoại lệ cản xuất; nếu có thay đổi sau duyệt, thể hiện lần đánh giá/phê duyệt tương ứng.

Không chấm đạt chỉ vì tổng kiện và tổng tiền khớp. Cần kiểm tra thêm khung giao từng điểm, khả năng giữ hàng nền đúng hẹn, quyền nhận bàn giao, phiên bản hiệu lực và khả năng truy trách nhiệm từng kiện. Đặc biệt, không đánh đổi khả năng tra soát để có một màn hình “đủ 100%”.

**Kết luận:** phân lại tuyến trước giờ xuất phát là một thay đổi có kiểm soát trên kế hoạch, hàng vật lý và chứng từ. Phương án tốt không chỉ trả lời “ai giao thay ai” mà còn chứng minh hàng đã được bàn giao đúng, mọi cam kết vẫn khả thi và tiền COD sẽ được ghi cho đúng người thực thu.


## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chia đều hai vận đơn mỗi người rồi coi là đạt | Đếm nhầm vận đơn thành tải; R-A có thể quá m³ hoặc một điểm bị trễ dù tổng số vận đơn bằng nhau | Kiểm đồng thời kiện, kg, m³, đỉnh COD và giờ hoàn thành từng điểm; chỉ duyệt các gói đã kiểm tra hoặc tính lại đầy đủ |
| Cộng thêm 47 phút vào các giờ kết thúc gói | Không phân biệt thời gian phục vụ thành phần với kết quả chèn đã bao gồm phục vụ; bác bỏ sai phương án khả thi | Giữ 11:25/11:40/11:40 của các gói đã kiểm tra; chỉ tính lại khi đầu vào đổi, không cộng trùng |
| Kích hoạt v18 là tự ghi An đã nhận hàng | Trộn người được phân công với người giữ thực tế; kiện chưa rời ô D đã bị quy trách nhiệm cho nhân viên | Tách trạng thái kế hoạch, xác nhận bàn giao từng kiện và sự kiện xuất phát; chưa bàn giao thì kho vẫn giữ |
| Ba lượt quét được coi là đủ ba kiện | Bản gửi lại hoặc quét lặp tạo số đếm giả, bỏ sót K501-02 | Chống gửi trùng theo mã sự kiện và kiểm tập mã theo bước bàn giao; hai mã khác nhau chỉ được tính 2/3 |
| Thiết bị nhận v17 muộn thì ghi đè phân công v18 | Dùng thứ tự nhận dữ liệu thay thứ tự hiệu lực; Dũng có thể trở lại trên bảng kê dù đang nghỉ | Kiểm phiên bản, thời điểm xảy ra và quyền duyệt; giữ lịch sử v17 nhưng chặn thao tác bàn giao mới theo phần hết hiệu lực |
| Mất mạng vẫn mở cổng vì đã có bản quét lưu tạm | Nhầm khả năng lưu ngoại tuyến với quyền xuất kho; hàng có thể đi trước khi phát hiện nhận trùng | Áp dụng quy tắc ca này: đối chiếu trực tuyến xong mới cho xuất; lưu rõ người giữ thực tế, đánh giá lại giờ giao khi chậm |
| Một trong hai kiện giao được thì thu nửa COD | Chia tiền theo số kiện thay cho nghĩa vụ được duyệt; giao sai điều kiện, POD và đối soát mất căn cứ | Chỉ giao một phần khi có phê duyệt phạm vi kiện và khoản thu; giữ trách nhiệm kiện còn lại, không mặc định 600.000 đ cho VD-501 |
| Dùng tiền dự kiến trên bảng kê làm thực thu hoặc tự giảm COD cho khớp tiền nộp | Trộn kế hoạch, thực thu và thực nộp; che mất chênh lệch và dễ quy nợ sai người | Lưu ba khoản riêng, nối về vận đơn và người thực thu; chênh 100.000 đ phải còn mở đến khi có chứng cứ hoặc điều chỉnh hợp lệ |

## Bài thực hành

Bốn bài dưới đây là **bốn ca giả lập độc lập**, tăng dần từ tính tải đến thiết kế kiểm soát. Chỉ dùng dữ kiện trong từng bài; không cộng dồn thay đổi giữa các bài hoặc áp ngược biến thể vào hồ sơ mẫu K01.

### Bài 1 — Kiểm tra phương án cơ bản

**Đầu vào:** An có thể nhận thêm tối đa 3 kiện, 30 kg, 0,18 m³, COD 2.500.000 đ. Gói Bắc gồm 3 kiện, 26 kg, 0,14 m³, COD 2.000.000 đ; giờ hoàn thành tuyến đã kiểm tra là 11:25, hạn cứng 11:45. VD-501 hoàn thành 09:18, khung 09:00–09:30; các điểm khác đã được kiểm tra đúng hạn. Chưa có kiện nào bàn giao, chưa thu tiền.

**Yêu cầu đầu ra:** Lập bảng đạt/không đạt và phần dư cho năm chiều: kiện, kg, m³, COD, hạn kết thúc tuyến; tính thêm đệm của VD-501. Kết luận có được nhận thêm một kiện chỉ vì còn kg hay không, và có khoản COD thực thu nào vừa phát sinh hay chưa.

### Bài 2 — Quét trùng và phiên bản hết hiệu lực

**Đầu vào:** Bảng kê R-A/v18 cần đúng K501-01, K501-02, K502-01. v18 đã hiệu lực; xác nhận trước mỗi dòng đều kiểm tra phiên bản, người giao và người nhận. Nhật ký đến theo thứ tự:

| Dòng | Mã sự kiện | Mã kiện | Phiên bản | Nội dung |
|---|---|---|---|---|
| 1 | E01 | K501-01 | v18 | Xác nhận nhận kiện lần đầu |
| 2 | E01 | K501-01 | v18 | Gửi lại chính sự kiện dòng 1 |
| 3 | E02 | K501-01 | v18 | Quét lại cùng bước nhận, không có bàn giao mới |
| 4 | E03 | K502-01 | v18 | Xác nhận nhận kiện lần đầu |
| 5 | E04 | K501-02 | v17 | Yêu cầu nhận theo phần bảng kê đã hết hiệu lực |

**Yêu cầu đầu ra:** Đánh số kết quả xử lý tương ứng năm dòng, nêu tập kiện đã nhận hợp lệ, kiện còn thiếu và điều kiện để hoàn tất bàn giao R-A. Không xóa lịch sử gửi lại để làm đẹp nhật ký.

### Bài 3 — Mất kết nối và bằng chứng đến muộn

**Đầu vào:** Trong một ca độc lập, R-B/v18 gồm K503-01, K504-01, K504-02 và có hiệu lực 07:50. Hai kiện K504-01/K504-02 đã bàn giao hợp lệ cho Bình lúc 07:51. Mạng mất 07:52; quét K503-01 mới lưu tạm trên máy Bình, chưa đối chiếu. Lúc hệ thống có kết nối lại 07:58, nhận được một bản ghi có xác nhận cần xác minh: Dũng nhận K503-01 lúc 07:30. Ca này bắt buộc đối chiếu trực tuyến trước khi xuất, hạn hoàn tất bàn giao kế hoạch là 07:57; không có quyền xuất ngoại tuyến.

**Yêu cầu đầu ra:** Viết bảng trạng thái ba kiện và quyền xuất R-B; phân biệt người giữ được xác nhận với người giữ đang cần xác minh. Đề xuất ít nhất bốn bước xử lý từ 07:58, nêu chứng cứ phải tìm và điều kiện phê duyệt lại nếu trễ. Không giả định sự kiện đến muộn chắc chắn đúng hoặc chắc chắn sai.

### Bài 4 — Thiết kế nghiệm thu giao một phần và COD

**Đầu vào:** Đây là biến thể độc lập, **có phê duyệt riêng** của chủ thể có thẩm quyền trước khi giao: VD-501 gồm K501-01/K501-02, COD gốc 1.200.000 đ; cho phép giao K501-01 và nghĩa vụ COD của phần được giao là 700.000 đ. K501-02 chưa giao, vẫn do An giữ theo chỉ dẫn chờ xử lý; phần COD còn lại 500.000 đ chưa phát sinh nghĩa vụ thu ở lần này. An có POD chỉ cho K501-01, khai thu 700.000 đ nhưng chỉ nộp 650.000 đ; không có giao dịch hay điều chỉnh hợp lệ khác. Trước xuất phát đã đổi Dũng sang An nhưng chưa có lần giao nào; theo quy tắc ca này, lần đến giao thực tế vừa nêu là lần giao số 1.

**Yêu cầu đầu ra:** Viết bốn tiêu chí Given–When–Then: (1) phạm vi POD và trạng thái giao, (2) trách nhiệm kiện còn lại, (3) lần giao và người thực hiện, (4) ba khoản phải thu lần này/khai thu/thực nộp và chênh lệch. Chỉ ra vì sao không được thu 600.000 đ hoặc chuyển chênh lệch cho Dũng.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

| Chiều kiểm tra | Sử dụng / giới hạn | Phần dư | Kết luận |
|---|---|---|---|
| Kiện | 3/3 | 0 kiện | Đạt nhưng đã hết chỗ theo giới hạn số kiện |
| Khối lượng | 26/30 kg | 4 kg | Đạt |
| Thể tích | 0,14/0,18 m³ | 0,04 m³ | Đạt |
| COD dự kiến | 2.000.000/2.500.000 đ | 500.000 đ | Đạt dư địa, không phải tiền thực thu |
| Giờ kết thúc | 11:25 trước 11:45 | 20 phút | Đạt |

VD-501 còn 12 phút trước hạn 09:30; không được suy nó có đệm 20 phút như toàn tuyến. Không nhận thêm một kiện vì giới hạn kiện đã hết, dù còn 4 kg. Chưa bàn giao và chưa thu tiền nên chưa phát sinh COD thực thu hoặc thực nộp; phương án còn phải qua các cổng duyệt và bàn giao.

### Đáp án Bài 2

1. E01/v18 được xác nhận: thêm K501-01 vào tập nhận hợp lệ.
2. E01 gửi lại: nhận diện cùng sự kiện, trả kết quả đã xử lý; không tăng số kiện hay tạo lần bàn giao mới.
3. E02 khác mã sự kiện nhưng lặp cùng kiện, cùng bước: lưu cảnh báo quét lặp, không cộng thêm một kiện vì không có chuyển trách nhiệm mới.
4. E03/v18 được xác nhận: thêm K502-01.
5. E04/v17 bị chặn xác nhận nhận mới do phần bảng kê hết hiệu lực; lưu dấu vết để tra soát, không tính K501-02 là đã nhận hợp lệ.

Kết quả là {K501-01, K502-01}, tức 2/3; còn thiếu K501-02. Phải xác minh kiện đó, xác nhận bàn giao theo v18 với đúng người giao/nhận rồi kiểm tra các điều kiện còn lại. Không chỉ đổi nhãn phiên bản trên E04 hoặc đếm đủ năm lượt thao tác là cho xuất.

### Đáp án Bài 3

| Kiện | Trạng thái theo bằng chứng hiện có | Trách nhiệm / quyền xuất |
|---|---|---|
| K504-01 | Đã bàn giao hợp lệ 07:51 | Bình giữ; không tự đảo ngược do mất mạng sau đó |
| K504-02 | Đã bàn giao hợp lệ 07:51 | Bình giữ; giữ nguyên lịch sử xác nhận |
| K503-01 | Bản quét mới còn chờ kiểm tra; có chứng cứ nhận cũ mâu thuẫn | Chưa đủ căn cứ chốt chuỗi trách nhiệm; phải xác minh vị trí/người giữ, không tạo hai người giữ được xác nhận |

R-B chưa được xuất theo bảng kê ba kiện. Bốn bước tối thiểu: (1) khóa xuất phần liên quan và kiểm kê vị trí K503-01, ghi rõ người đang giữ thực tế bằng biên bản; (2) đối chiếu xác nhận giao/nhận lúc 07:30, nhật ký kho và thiết bị, kể cả thời điểm xảy ra/nhận sự kiện; (3) nếu Dũng thực nhận, bổ sung bàn giao nhận lại rồi giao Bình, nếu bản ghi sai thì người có quyền điều chỉnh có lý do và giữ lịch sử; xử lý bản lưu tạm chống gửi trùng; (4) kiểm tra lại giờ xuất, khung giao và nguồn lực sau 07:58, duyệt lại thay đổi trước khi mở xuất. Quá mốc 07:57 không được ghi lùi giờ để giữ kế hoạch cũ. Không tự tách hai kiện VD-504 ra xuất nếu chưa có phương án mới hợp lệ cho phạm vi tuyến đó.

### Đáp án Bài 4

1. **POD/giao:** Given phê duyệt chỉ giao K501-01, When POD hợp lệ được nhận, Then chỉ kiện này được ghi đã giao; VD-501 phản ánh giao một phần/chưa hoàn tất theo từ điển trạng thái, không ghi giao đủ hai kiện. Bằng chứng chỉ phủ một kiện nên không thể suy ra kiện kia cũng đã giao.
2. **Kiện còn lại:** Given K501-02 chưa giao và An đang giữ, When kết thúc lần giao này, Then kiện vẫn truy được vị trí/người giữ An cùng chỉ dẫn chờ xử lý; chưa có sự kiện nhận lại thì không tự chuyển trách nhiệm về kho.
3. **Lần giao:** Given đổi tuyến trước xuất chưa tạo lần giao, When An thực hiện lần đến giao đầu tiên, Then ghi lần giao số 1 do An thực hiện, không ghi một lần thất bại cho Dũng. Lịch sử phân công và lịch sử thực hiện là hai lớp khác nhau.
4. **COD:** Given nghĩa vụ thu lần này được duyệt 700.000 đ, When khai thu 700.000 đ và nộp 650.000 đ, Then lưu riêng ba khoản và mở chênh lệch 50.000 đ, chưa đóng đối soát. COD gốc 1.200.000 đ và phần còn lại 500.000 đ vẫn truy vết theo phê duyệt; không tự giảm tiền gốc để khớp thực nộp. 600.000 đ là phép chia kiện không có căn cứ, còn Dũng không phải người thực thu nên không bị ghi chênh lệch chỉ vì có tên ở phân công cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một đơn hàng DH-504 vẫn có thể là hai điểm dừng riêng trong ca K01?
2. Việc duyệt v18 khác việc An ký nhận một kiện ở những đối tượng và trách nhiệm nào?
3. Tại sao đệm 20 phút của toàn tuyến không bảo đảm mọi điểm nhận thêm đều có đệm 20 phút?
4. Nếu một sự kiện đến sau nhưng thời điểm xảy ra trước, có thể lấy nó làm trạng thái hiện tại ngay không? Vì sao?
5. Bản in bảng kê cũ hết hiệu lực có nên bị xóa hoàn toàn không, và ngăn nó được dùng tiếp bằng cách nào?
6. Giao hàng đã có POD hợp lệ nhưng tiền nộp chưa khớp có được đóng toàn bộ hồ sơ nghiệp vụ không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. DH-504 được tách thành VD-504 và VD-505 tới hai địa chỉ khác nhau đã xác nhận. Đơn hàng là yêu cầu thương mại, không phải một điểm giao; phải tính hai điểm và hai tập điều kiện tương ứng.
2. Duyệt v18 xác nhận phương án và người được phân công, chưa chuyển giữ hàng. Ký nhận kiện với chứng từ hợp lệ chuyển trách nhiệm giữ đúng kiện đó từ người giao sang An, không tự xác nhận tất cả kiện trong vận đơn hoặc toàn bảng kê.
3. Mỗi điểm có hạn riêng nằm trước cuối tuyến. VD-501 xong 09:18 trước hạn 09:30 chỉ còn 12 phút, dù R-A kết thúc 11:25 trước 11:45; trễ ở đầu tuyến có thể phá cam kết điểm này trước khi phá hạn toàn ca.
4. Không. Phải xét tính hợp lệ, thời điểm nghiệp vụ và chuỗi bàn giao, vì bản ghi gửi muộn có thể bổ sung lịch sử hoặc gây xung đột cần điều tra, không mặc nhiên là người giữ hiện tại.
5. Không xóa lịch sử v17 vì còn cần đối chiếu trách nhiệm và thay đổi. Đánh dấu phần bị thay thế, thu hồi bản in dùng vận hành và chặn thao tác bàn giao mới theo phần hết hiệu lực; hàng nền không bị hủy nhầm.
6. Không đóng toàn bộ. Có thể xác nhận giao vật lý theo POD nhưng phải giữ đối soát tiền mở, kiểm tra khoản thu/nộp và chứng cứ liên quan; giao thành công không chứng minh mọi khoản tiền đã khớp.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận nhân viên nghỉ đã/ chưa nhận hàng bằng nhật ký và kiểm đếm; không chỉ dựa vào tên trên bảng kê.
- [ ] Liệt kê đúng 5 đơn hàng, 6 vận đơn, 8 kiện của ca gốc; không gộp hai địa chỉ của DH-504.
- [ ] Kiểm cả số kiện, kg, m³ và dư địa COD của từng tuyến; ghi rõ gói nào vi phạm chiều nào.
- [ ] Kiểm giờ hoàn thành từng điểm và các điểm nền, không dùng giờ đến cổng hoặc chỉ giờ cuối tuyến.
- [ ] Không cộng trùng thời gian phục vụ đã có trong kết quả chèn; đánh giá lại nếu đổi gói hoặc chậm xuất.
- [ ] v18 được đúng người duyệt trước kích hoạt; phần v17 bị thay được vô hiệu, lịch sử và hàng nền còn nguyên.
- [ ] Tập kiện nhận bằng đúng tập tám kiện nguồn, không thiếu, thừa hoặc giao nhau giữa các tuyến.
- [ ] Mỗi bàn giao có đúng người giao/nhận, mã kiện, thời điểm và phiên bản; phân công không tự thay người giữ.
- [ ] Thử gửi lại cùng sự kiện và quét lại khác mã sự kiện: số kiện hợp lệ không tăng giả.
- [ ] Thử mất mạng, nhận v17 muộn và sự kiện 07:30 đến muộn: không mở xuất khi chưa đối chiếu hoặc còn xung đột trách nhiệm.
- [ ] Thử giao một phần: yêu cầu phê duyệt phạm vi kiện/khoản thu, POD đúng phần giao và truy được kiện còn lại; không tăng lần giao vì đổi tuyến.
- [ ] Tách COD dự kiến, khoản phải thu được duyệt, thực thu và thực nộp; chênh lệch còn mở, không giảm tiền gốc để che thiếu tiền.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra mô hình và nguyên tắc đối chiếu; hạn mức, thời gian, quyền duyệt và chính sách ngoại tuyến trong bài là quy tắc giả lập của K01, không phải yêu cầu do các nguồn này quy định.

1. [GS1 — Standards](https://www.gs1.org/standards). Tra **EPCIS** và **Core Business Vocabulary** để đối chiếu cách biểu diễn sự kiện truy xuất, mã đối tượng, thời điểm, địa điểm và bước nghiệp vụ khi bàn giao kiện.
2. [Google OR-Tools — Vehicle Routing](https://developers.google.com/optimization/routing). Tra các mục **Capacity Constraints** và **Time Windows** để phân biệt tính khả thi về tải với tính khả thi về lịch giao; không dùng ví dụ thuật toán làm bằng chứng cho thời gian đường thực tế của K01.
3. [UNECE — UN/CEFACT](https://unece.org/trade/uncefact). Tra **Buy-Ship-Pay Reference Data Model** để đối chiếu vai trò các bên, lô hàng vận chuyển và thông tin chứng từ bàn giao; dùng hỗ trợ phân biệt dữ liệu kế hoạch với thực hiện.
