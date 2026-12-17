# Thực hành chia đơn hỗn hợp thành các kiện có thể giao độc lập

> **Trọng tâm bài học:** Chuyển một đơn hỗn hợp thành các kiện có nội dung, định danh, quyền nhận riêng và khoản COD đủ rõ để từng kiện đi đến kết quả giao hoặc hoàn có bằng chứng. **Nguyên tắc cốt lõi:** Tách thùng không tự tạo quyền giao riêng; phải bảo toàn hàng và tiền theo từng kiện, đồng thời không để quét trùng, dữ liệu đến muộn hoặc chênh tiền bàn giao làm sai kết quả đã xác nhận.

## Mục tiêu học tập

Sau bài học, người học cần làm được các việc sau:

- Lập bảng phân bổ từng dòng hàng vào từng kiện, không thiếu và không trùng số lượng.
- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao trong cùng một tình huống.
- Xác định điều kiện để một kiện được giao và thu hộ độc lập mà không làm sai quyền nhận hàng của khách.
- Đọc nhật ký quét mã theo thời điểm nghiệp vụ và thời điểm ghi nhận; không đếm trùng hoặc để sự kiện đến muộn làm lùi trạng thái.
- Dùng bằng chứng giao hàng và bảng kê COD để kết luận phần hàng đã giao, phần đang hoàn và khoản tiền còn phải đối soát.
- Viết tiêu chí nghiệm thu đủ rõ để kho, điều phối, giao nhận và kế toán cùng kiểm chứng.

## 1. Hồ sơ đầu ra

Một đơn được đóng thành ba thùng chưa chắc đã trở thành ba kiện có thể giao độc lập. Nếu khách nhận hai kiện nhưng hệ thống chỉ có một khoản thu hộ cho toàn đơn, nhân viên giao hàng sẽ không biết phải thu bao nhiêu. Nếu bằng chứng giao hàng chỉ ghi mã đơn, bộ phận chăm sóc khách hàng cũng không biết chiếc cốc nằm trong kiện đã giao hay kiện đang hoàn.

Bài thực hành này yêu cầu thiết kế một phương án chia kiện có thể vận hành đến cuối: hàng nào nằm ở đâu, kiện nào được phép giao riêng, thu tiền theo kiện nào, bằng chứng nào đủ xác nhận, và xử lý ra sao khi dữ liệu về muộn hoặc tiền bàn giao bị lệch. Trọng tâm là nghiệp vụ logistics, không phải thuật toán xếp hộp hay kiến thức BA đại cương.

**Sản phẩm nộp:** một hồ sơ phương án gồm bảng chia kiện, sơ đồ định danh, quy tắc giao riêng, quy tắc trạng thái, bảng COD và bộ tiêu chí nghiệm thu. Chỉ vẽ hình ba chiếc hộp không đáp ứng yêu cầu.

## 2. Phạm vi và quy ước của tình huống

Toàn bộ mã hàng, khối lượng, kích thước, mức tiền và quy tắc dưới đây là **dữ liệu giả định phục vụ học tập**, không phải chính sách mặc định của một hãng vận chuyển. Hàng trong bài là hàng tiêu dùng thông thường, không nguy hiểm; đèn bàn không có pin và không kèm chất lỏng.

- Đơn `DH-L240` được giao trong nước, đến một địa chỉ và một người nhận.
- Đơn vị tiền là đồng Việt Nam, ký hiệu `đ`; `1.400.000đ` nghĩa là một triệu bốn trăm nghìn đồng.
- Khối lượng dùng kilogram; kích thước dùng centimet, theo thứ tự dài × rộng × cao.
- `D0`, `D1`, `D2`, `D3` là các ngày tương đối liên tiếp; mọi thời điểm trong bài dùng cùng múi giờ UTC+07:00.
- “COD” là khoản tiền hàng cần thu hộ. Phí giao hàng của đơn là `60.000đ`, khách đã thanh toán riêng trước khi xuất kho; không đưa khoản này vào COD.
- Đơn không có chiết khấu bổ sung, phụ phí, khoản thuế cộng thêm hoặc khoản trả trước tiền hàng. Đơn giá trong bảng là giá cuối cùng cần thu cho từng sản phẩm.
- Khách đã chấp thuận nhận từng kiện nguyên vẹn riêng biệt và chỉ trả tiền hàng của kiện được nhận. Chấp thuận này phải được lưu cùng phiên bản đơn trước khi bàn giao.
- Khách không được chọn lấy vài sản phẩm bên trong một kiện trong tình huống này. Từ chối một kiện nghĩa là từ chối toàn bộ nội dung kiện đó; chính sách khác phải được thiết kế thành nhánh nghiệp vụ khác.

Việc khách chấp thuận giao riêng không thay thế kiểm soát đóng gói, kiểm tra hàng hoặc đối soát tiền. Đây là bốn vấn đề liên quan nhưng không đồng nhất.

## 3. Dữ kiện sản phẩm mẫu: một đơn có năm dòng hàng

### 3.1. Dữ liệu đơn hàng đã chốt

| Dòng | SKU | Mô tả | Số lượng | Khối lượng một sản phẩm | Đơn giá | Thành tiền |
|---|---|---|---:|---:|---:|---:|
| L01 | VO-40 | Vở đóng gói khô | 4 | 0,20 kg | 40.000đ | 160.000đ |
| L02 | SACH-120 | Sách bìa mềm | 2 | 0,60 kg | 120.000đ | 240.000đ |
| L03 | COC-150 | Cốc gốm | 2 | 0,35 kg | 150.000đ | 300.000đ |
| L04 | AO-100 | Áo vải trong túi riêng | 3 | 0,25 kg | 100.000đ | 300.000đ |
| L05 | DEN-400 | Đèn bàn không pin | 1 | 0,90 kg | 400.000đ | 400.000đ |
| **Tổng** | | | **12** | **4,35 kg hàng** | | **1.400.000đ** |

Đèn có số sê-ri `DEN-SN-051`. Hai cốc cùng SKU nhưng phải ghi đủ số lượng; không được coi việc có ảnh một chiếc cốc là bằng chứng đã đóng đủ hai chiếc.

### 3.2. Ràng buộc đóng gói và tuyến nhận hàng

Kho chỉ có ba cấu hình đóng gói đã được kiểm tra cho bài tập này:

| Cấu hình | Nội dung cho phép trong tình huống | Bì và vật liệu chèn | Kích thước ngoài sau đóng |
|---|---|---:|---|
| H-GIAY | Tối đa 4 vở và 2 sách; không ghép cốc, đèn hoặc áo | 0,35 kg | 35 × 26 × 14 cm |
| H-COC | Đúng 2 cốc, có vách ngăn; không ghép dòng hàng khác | 0,50 kg | 32 × 24 × 20 cm |
| H-HONHOP | 1 đèn và tối đa 3 áo; đèn có ngăn giữ riêng, áo trong túi riêng | 0,45 kg | 42 × 30 × 24 cm |

Tuyến vận chuyển của bài tập nhận kiện có khối lượng cả bì không quá `3,00 kg` và cạnh dài nhất không quá `50 cm`. Đây là giới hạn giả định đã được các bên thống nhất, không phải quy định chung của ngành.

Vách ngăn và giá giữ trong H-HONHOP phải giữ đèn ổn định; không dùng áo thay cho kết cấu bảo vệ đèn. Việc phù hợp về tổng khối lượng không đủ để suy ra tương thích đóng chung. Bài đã cung cấp cấu hình được phép dùng để người học tập trung vào thiết kế nghiệp vụ, không tự suy đoán khả năng bảo vệ sản phẩm.

### 3.3. Các bên và trách nhiệm

| Vai trò | Trách nhiệm cụ thể |
|---|---|
| Kho đóng gói | Xác nhận SKU, số lượng, sê-ri, bì, khối lượng và phiên bản nội dung kiện |
| Kiểm soát xuất kho | So sánh nội dung đã chốt với nhãn, niêm phong và bảng kê bàn giao |
| Điều phối | Chọn vận đơn cho từng kiện; bố trí giao riêng hoặc giao cùng chuyến theo điều kiện đã duyệt |
| Nhân viên giao nhận | Ghi lần giao đúng kiện, lý do thất bại, bằng chứng giao và tiền thực thu |
| Bộ phận hoàn hàng | Theo dõi kiện hoàn về từng điểm và kiểm đếm trước khi xác nhận nhận hoàn |
| Đối soát COD | So khớp tiền cần thu, đã thu, đã bàn giao và chênh lệch theo kiện |
| Chăm sóc khách hàng | Tra được kiện chứa sản phẩm khách hỏi và giải thích phần đơn chưa hoàn tất |

### 3.4. Các đầu ra cần có trong hồ sơ mẫu

1. Đề xuất số kiện ít nhất theo các cấu hình đã cho. Ghi toàn bộ dòng hàng, số lượng, khối lượng hàng, cả bì và COD mỗi kiện.
2. Chỉ ra vì sao kiện có thể giao độc lập về mặt nhận hàng, chứng từ và tiền, không chỉ về mặt vật lý.
3. Lập bảng liên kết đơn → kiện → vận đơn → lần giao. Phân biệt in lại nhãn, giao lại và đóng lại kiện.
4. Đặt điểm khóa nội dung kiện trước khi xuất kho và quy tắc khi cần sửa sau khi đã khóa.
5. Xử lý bộ sự kiện ở mục 4, tính trạng thái tại cuối D1 và theo dõi tiếp kiện hoàn.
6. Đối soát tiền tại cuối D1, tách khoản chưa thu do khách từ chối khỏi khoản đã thu nhưng chưa bàn giao đủ.
7. Viết ít nhất tám tiêu chí nghiệm thu, trong đó có giao một phần, quét trùng, sai thứ tự, mất kết nối và lệch COD.

Không lấy tổng COD chia đều cho số kiện. Không dùng một lần quét mã đơn để suy ra cả ba kiện đã đi qua cùng điểm bàn giao.

## 4. Dữ liệu phát sinh để thực hành

Các mã kiện và vận đơn trong phần dữ liệu này là nhãn quy ước cho phương án ba kiện: kiện giấy `K01`, kiện cốc `K02`, kiện đèn và áo `K03`. Khi nộp bài, có thể dùng tên khác nhưng phải giữ ánh xạ rõ ràng.

### 4.1. Danh mục liên kết ban đầu

| Đơn | Kiện | Vận đơn đang hiệu lực | Phiên bản nội dung | Người giữ hàng sau xuất kho |
|---|---|---|---|---|
| DH-L240 | K01 | VD-L240-01 | 1 | Đơn vị giao nhận |
| DH-L240 | K02 | VD-L240-02 | 1 | Đơn vị giao nhận |
| DH-L240 | K03 | VD-L240-03 | 1 | Đơn vị giao nhận |

Trong tình huống này mỗi vận đơn chỉ mang một kiện; đây là lựa chọn thiết kế của ca thực hành. Không suy rộng thành quy tắc mọi hệ thống đều có quan hệ một-một giữa kiện và vận đơn.

### 4.2. Nhật ký tác nghiệp

`occurred_at` là lúc nghiệp vụ thực sự diễn ra theo nguồn có thể kiểm chứng. `recorded_at` là lúc hệ thống trung tâm nhận bản ghi. Trường hợp mất kết nối phải giữ cả hai; không sửa giờ xảy ra thành giờ tải lên để làm dữ liệu trông đúng thứ tự.

| Mã sự kiện | Kiện | Lần giao | Nghiệp vụ / bằng chứng | occurred_at | recorded_at |
|---|---|---|---|---|---|
| E001 | K01 | — | Đóng gói xong, nội dung v1 | D0 08:00 | D0 08:00 |
| E002 | K02 | — | Đóng gói xong, nội dung v1 | D0 08:05 | D0 08:05 |
| E003 | K03 | — | Đóng gói xong, nội dung v1, ghi sê-ri đèn | D0 08:10 | D0 08:10 |
| E011 | K01 | — | Quét bàn giao trên bảng kê BK-01 | D0 08:20 | D0 08:20 |
| E012 | K02 | — | Quét bàn giao trên bảng kê BK-01 | D0 08:21 | D0 08:21 |
| E013 | K03 | — | Quét bàn giao trên bảng kê BK-01 | D0 08:22 | D0 08:22 |
| E101 | K01 | LG-K01-1 | Giao thành công, POD-01, biên nhận thu TH-01: 400.000đ | D1 09:00 | D1 09:01 |
| E201 | K03 | LG-K03-1 | Không gặp người nhận; không giao, không thu tiền | D1 09:10 | D1 09:11 |
| E202 | K02 | LG-K02-1 | Khách từ chối nguyên kiện; không giao, không thu tiền; mở yêu cầu hoàn YC-H02 | D1 09:30 | D1 09:32 |
| E301 | K03 | LG-K03-2 | Giao thành công ngoại tuyến, POD-03, TH-03: 700.000đ | D1 14:00 | D1 16:00 |
| E301 | K03 | LG-K03-2 | Gửi lại chính sự kiện E301, cùng nội dung và bằng chứng | D1 14:00 | D1 16:04 |
| E090 | K03 | — | Quét xếp lên xe giao, dữ liệu cũ đến muộn | D1 07:30 | D1 16:05 |
| E401 | K02 | — | Kho hoàn của đơn vị giao nhận tiếp nhận nguyên kiện | D2 10:00 | D2 10:02 |
| E501 | K02 | — | Kho người bán nhận hoàn, kiểm đếm đủ 2 cốc, ghi biên bản NH-02 | D3 11:00 | D3 11:05 |

Bằng chứng POD-01 và POD-03 được giả định đã kiểm tra hợp lệ: xác định được đúng kiện, đúng người nhận được phép nhận, thời điểm và kết quả nhận nguyên kiện. Các khoản thu trên TH-01 và TH-03 đã được xác nhận là tiền thực thu, không chỉ là số dự kiến trên màn hình. Không có sự kiện sửa sai, hủy giao thành công hoặc thu tiền nào khác trong bộ dữ liệu.

### 4.3. Bảng kê tiền tại mốc D1 17:00

Bảng kê `TK-D1` chỉ chốt tiền của các sự kiện hợp lệ mà hệ thống đã nhận đến D1 17:00. Không có phí được phép khấu trừ hoặc khoản chuyển tiền đang chờ ngoài các dòng dưới đây.

| Kiện | Khoản đã thu được xác nhận | Tiền thủ quỹ xác nhận nhận | Chứng từ |
|---|---:|---:|---|
| K01 | 400.000đ | 400.000đ | TH-01; phiếu nhận NQ-01 |
| K02 | 0đ | 0đ | Kết quả từ chối E202 |
| K03 | 700.000đ | 600.000đ | TH-03; phiếu nhận NQ-03 |
| **Tổng** | **1.100.000đ** | **1.000.000đ** | TK-D1 |

Nhân viên giao nhận khai đã bàn giao `1.100.000đ`, trong khi các phiếu nhận tiền được xác nhận chỉ cộng thành `1.000.000đ`. Chưa có kết luận nguyên nhân. Người học phải ghi nhận chênh lệch và đầu mối xử lý, không được tự gán một người có lỗi hoặc tự tạo phiếu điều chỉnh để cân bảng.

---

## 5. Sản phẩm mẫu: hồ sơ chia kiện hoàn chỉnh

Hồ sơ mẫu dùng nguyên dữ kiện DH-L240 ở mục 2–4. Sản phẩm đầu-cuối gồm bảng phân bổ và kiểm tổng ở mục này, điều kiện giao riêng và định danh ở mục 6–7, kết luận sự kiện và COD ở mục 8–9, cùng quy tắc và tiêu chí nghiệm thu ở mục 10–11; mục 13 kết nối các kết quả thành bản kết luận nộp bài. Không tách riêng bảng chia thùng khỏi phần chứng minh khả năng giao, thu và hoàn độc lập.

### 5.1. Bảng chia kiện hoàn chỉnh

| Kiện | Nội dung và số lượng | Tiền hàng cần thu | Khối lượng hàng | Bì / chèn | Cả bì | Kích thước ngoài |
|---|---|---:|---:|---:|---:|---|
| K01 | L01: 4 vở; L02: 2 sách | 160.000 + 240.000 = **400.000đ** | 2,00 kg | 0,35 kg | **2,35 kg** | 35 × 26 × 14 cm |
| K02 | L03: 2 cốc | **300.000đ** | 0,70 kg | 0,50 kg | **1,20 kg** | 32 × 24 × 20 cm |
| K03 | L04: 3 áo; L05: 1 đèn, sê-ri DEN-SN-051 | 300.000 + 400.000 = **700.000đ** | 1,65 kg | 0,45 kg | **2,10 kg** | 42 × 30 × 24 cm |
| **Tổng** | **12 sản phẩm** | **1.400.000đ** | **4,35 kg** | **1,30 kg** | **5,65 kg** | **3 kiện** |

Kiểm tra phép tính:

- K01: `4 × 0,20 + 2 × 0,60 = 2,00 kg`; cộng bì thành `2,35 kg`.
- K02: `2 × 0,35 = 0,70 kg`; cộng bì thành `1,20 kg`.
- K03: `3 × 0,25 + 1 × 0,90 = 1,65 kg`; cộng bì thành `2,10 kg`.
- Cả ba kiện đều không quá `3,00 kg`; cạnh lớn nhất lần lượt là 35, 32 và 42 cm, đều không quá 50 cm.
- Tổng khối lượng cả bì không được so trực tiếp với `4,35 kg` hàng rồi kết luận dư hàng. Phần chênh `1,30 kg` là bì và vật liệu bảo vệ theo cấu hình đã cho.

Ba kiện là số ít nhất **trong phạm vi cấu hình đóng gói của đề**: cốc phải ở cấu hình riêng; nhóm giấy và nhóm đèn/áo không được ghép trong cùng cấu hình được phép. Phương án dùng hai kiện sẽ vi phạm ít nhất một ràng buộc này. Ngay cả nếu bỏ qua cấu hình, tổng khối lượng hàng không phải cốc là `3,65 kg`, đã vượt giới hạn cả bì `3,00 kg` của một kiện. Không được dùng kết quả này để khẳng định tối ưu chi phí trong thế giới thực khi chưa có bảng cước, tỷ lệ hư hỏng và các cấu hình khác.

### 5.2. Kiểm tra bảo toàn theo từng dòng hàng

| Dòng | Số lượng đơn | K01 | K02 | K03 | Chưa phân bổ | Kết luận |
|---|---:|---:|---:|---:|---:|---|
| L01 | 4 | 4 | 0 | 0 | 0 | Đủ |
| L02 | 2 | 2 | 0 | 0 | 0 | Đủ |
| L03 | 2 | 0 | 2 | 0 | 0 | Đủ |
| L04 | 3 | 0 | 0 | 3 | 0 | Đủ |
| L05 | 1 | 0 | 0 | 1 | 0 | Đủ, có sê-ri |

Bất biến cần kiểm soát là tổng số lượng phân bổ của **mỗi dòng đơn** bằng số lượng phải thực hiện của dòng đó. Tổng mười hai sản phẩm vẫn có thể sai nếu kho đóng năm vở và thiếu một áo. Vì vậy kiểm tổng số lượng toàn đơn chỉ là kiểm phụ.

Một sản phẩm có sê-ri không được xuất hiện trong hai kiện còn hiệu lực. Nếu đóng lại K03, không tạo thêm một đèn “ảo” bằng cách giữ cả hai bản phân bổ như hai kiện đang hoạt động.

### 5.3. Vì sao chọn thiết kế này và xử lý biên ở đâu?

1. **Chia theo cấu hình đã được kiểm tra, không chỉ theo tổng cân:** H-COC tách riêng và H-HONHOP giữ đèn có kết cấu bảo vệ giúp ba kiện có thể luân chuyển tách nhau mà không dựa vào thùng khác. Phép kiểm cả bì và cạnh dài nhất chứng minh điều kiện nhận tuyến; nó không thay thế kiểm tra bảo vệ hàng.
2. **Gán tiền theo nội dung kiện đã khóa:** COD 400.000đ, 300.000đ và 700.000đ khớp quyền nhận nguyên kiện của khách và cộng đúng 1.400.000đ. Nhờ vậy việc từ chối K02 không khiến nhân viên phải ước lượng lại số tiền của K01 hoặc thu bù trên K03.
3. **Tách kiện, vận đơn và lần giao:** K03 vẫn là một kiện sau hai lần giao, còn mỗi POD và khoản thu gắn đúng lần giao thành công. Thiết kế này giữ được lịch sử không gặp khách mà không nhân đôi đèn, số lượng xuất hoặc nghĩa vụ thu hộ.
4. **Tách kết quả hàng khỏi kết quả bàn giao tiền:** K03 có POD hợp lệ nên vẫn đã giao dù quỹ chỉ xác nhận 600.000đ. Ngoại lệ CL-COD-03 giữ mở 100.000đ, tránh vừa phủ nhận việc khách nhận hàng vừa thu lại tiền khách đã trả.

**Nhánh ngoại lệ đầu-cuối:** K02 bị từ chối ở D1 nên thu 0đ, mở YC-H02 và theo dõi người giữ hàng; E401 ở D2 chỉ chứng minh kho hoàn bên giao nhận tiếp nhận. Chỉ E501 cùng NH-02 ở D3 mới xác nhận người bán nhận đủ hai cốc. Trong toàn bộ nhánh này K01/K03 vẫn giữ kết quả đã giao, còn 100.000đ chênh COD không tự đóng khi K02 trở về.

## 6. Khi nào một kiện thực sự giao độc lập được?

### 6.1. Sáu điều kiện trước khi xuất kho

| Điều kiện | Câu hỏi phải trả lời | Bằng chứng trong ca này |
|---|---|---|
| Đủ nội dung | Đã biết chính xác kiện có gì, phiên bản nào chưa? | Bảng phân bổ v1, số lượng, sê-ri đèn |
| Đóng gói phù hợp | Kiện tự bảo vệ được hàng khi tách khỏi kiện khác không? | Cấu hình H-GIAY, H-COC, H-HONHOP; cân và đo thực tế |
| Được phép nhận riêng | Khách có thể nhận kiện này mà không buộc phải nhận cả đơn không? | Chấp thuận nhận nguyên kiện riêng, lưu trước bàn giao |
| Tiền xác định được | Nhận kiện này phải trả bao nhiêu, có lặp phí không? | COD K01 400.000đ; K02 300.000đ; K03 700.000đ; phí đã trả riêng |
| Truy vết độc lập | Quét, bàn giao và POD có xác định được đúng kiện không? | Mã kiện riêng, vận đơn hiệu lực, dòng bảng kê riêng |
| Ngoại lệ giải quyết được | Nếu một kiện thất bại hoặc hoàn, hai kiện còn lại có tiếp tục được không? | Quy tắc giao lại, từ chối, hoàn và tổng hợp đơn theo từng kiện |

Độc lập không có nghĩa là bắt buộc ba chuyến xe hoặc ba nhân viên. Ba kiện có thể đi cùng xe, cùng tuyến và cùng giờ, nhưng vẫn phải xác nhận từng kiện. Ngược lại, ba mã vận đơn không tạo ra tính độc lập nếu hệ thống vẫn thu toàn bộ `1.400.000đ` trên vận đơn đầu tiên.

### 6.2. Những trường hợp phải chặn để làm rõ

- Khách chỉ chấp thuận nhận đủ cả đơn cùng lúc: phương án vật lý vẫn có thể là ba kiện, nhưng chưa được giao riêng. Cần điều phối giao đủ bộ hoặc lấy chấp thuận thay đổi, không tự coi việc tách thùng là đổi thỏa thuận nhận hàng.
- Một bộ sản phẩm chỉ dùng được khi đủ phụ kiện nhưng phụ kiện ở kiện khác: phải xác định điều kiện nhận bộ, cách thông báo và xử lý thiếu. Không mặc định từng kiện có giá trị sử dụng độc lập.
- Giá trị COD của đơn đã bị một khoản giảm giá toàn đơn làm thay đổi nhưng chưa có nguyên tắc phân bổ: chưa phát hành COD từng kiện cho đến khi có số tiền được duyệt và tổng được bảo toàn.
- Nhãn có mã đơn nhưng không có mã kiện duy nhất: chưa đủ để theo dõi giao một phần, kể cả khi bên ngoài đã viết “1/3”, “2/3”, “3/3”.

Không sửa giá hoặc giảm COD tại cửa giao hàng chỉ để khiến một phần hàng có vẻ dễ giao. Thay đổi thương mại phải đi qua người có thẩm quyền và tạo được dấu vết thay đổi.

## 7. Định danh và điểm khóa: tách bốn đối tượng

### 7.1. Bảng quan hệ dùng trong hồ sơ

| Đối tượng | Mã ví dụ | Ý nghĩa | Điều không được suy diễn |
|---|---|---|---|
| Đơn hàng | DH-L240 | Cam kết thực hiện năm dòng hàng cho khách | Một trạng thái đơn không mô tả được mọi kiện |
| Kiện hàng | K03 | Đơn vị vật lý có nội dung v1 và niêm phong riêng | Không đồng nhất với số lần giao hoặc số lần in nhãn |
| Vận đơn | VD-L240-03 | Hồ sơ vận chuyển đang áp dụng cho K03 | Không tự thay thế bằng chứng đã nhận hàng của khách |
| Lần giao | LG-K03-1, LG-K03-2 | Hai lần thực hiện giao K03 | Giao lại không phải bán hoặc đóng thêm một đèn |

```mermaid
flowchart LR
    O["Đơn DH-L240"] --> P1["Kiện K01 • giấy • COD 400.000đ"]
    O --> P2["Kiện K02 • 2 cốc • COD 300.000đ"]
    O --> P3["Kiện K03 • đèn và áo • COD 700.000đ"]
    P1 --> W1["VD-L240-01"]
    P2 --> W2["VD-L240-02"]
    P3 --> W3["VD-L240-03"]
    W3 --> A1["LG-K03-1 • không gặp khách"]
    W3 --> A2["LG-K03-2 • giao thành công"]
```

Dấu “1/3” trên nhãn giúp nhận biết đơn có ba kiện, nhưng mã K01/K02/K03 mới là định danh cần dùng cho quét và đối soát. Nếu một kiện mất, người vận hành phải chỉ ra kiện nào và chứa dòng hàng nào, không ghi chung “thiếu một trong ba thùng”.

### 7.2. Hồ sơ nội dung kiện được khóa lúc nào?

Trong bài này, kho khóa nội dung v1 sau khi kiểm hàng, cân đo và đối chiếu nhãn, trước khi xác nhận bàn giao xuất kho. Bảng kê BK-01 có ba dòng kiện, mỗi dòng gắn vận đơn hiệu lực, phiên bản nội dung, COD, tình trạng niêm phong, bên giao và bên nhận.

Trước điểm khóa, người đóng gói có thể điều chỉnh phương án trong quyền được giao, nhưng phải kiểm lại số lượng, cân, tiền và nhãn. Sau điểm khóa, không được sửa âm thầm nội dung đã bàn giao. Ví dụ chuyển một áo từ K03 sang K01 sẽ khiến khối lượng, cấu hình, bảng kê và COD cũ không còn đúng.

Nếu phát hiện cần đóng lại sau khóa, hồ sơ xử lý tối thiểu phải cho biết:

1. Kiện đang ở đâu, ai đang chịu trách nhiệm giữ hàng và có thể dừng giao an toàn về mặt vận hành hay không.
2. Lý do mở kiện, phê duyệt và biên bản kiểm đếm trước/sau mở.
3. Kiện cũ bị giữ hoặc ngừng hiệu lực; kiện kế tiếp có mã hay phiên bản nào theo quy định của hệ thống.
4. Quan hệ kế thừa nội dung, sê-ri và khoản COD; không để kiện cũ và kiện mới đồng thời có quyền thu cùng số tiền.
5. Nhãn, vận đơn và bảng kê nào phải thay; ai xác nhận đã thu hồi hoặc vô hiệu nhãn cũ.

Bài không phát sinh đóng lại. Đây là điểm kiểm soát cần thiết để phương án có thể đưa vào vận hành, không phải yêu cầu tự tạo thêm kiện trong lời giải.

### 7.3. In lại nhãn khác giao lại

| Tình huống | Có thêm kiện đang thực hiện không? | Có thêm lần giao không? | Kiểm soát cần giữ |
|---|---|---|---|
| Nhãn K01 mờ, in lại đúng nội dung và vận đơn | Không | Không | Cùng định danh, quản lý bản in; tránh hai nhãn hợp lệ trên hai thùng |
| K03 không gặp khách rồi giao lại | Không | Có: LG-K03-2 | Giữ lịch sử lần 1; không tăng số lượng hoặc nhân đôi COD |
| K03 phải mở đóng lại và phát sinh hồ sơ thay thế | Chỉ theo quan hệ thay thế được duyệt | Không tự động | Ngừng hiệu lực bản cũ; bảo toàn hàng và tiền |
| Gửi lại bản ghi E301 do mạng gián đoạn | Không | Không | Nhận biết cùng sự kiện, không ghi thêm một lần thu |

## 8. Diễn giải nhật ký: hàng, lần giao và bằng chứng

### 8.1. Kết quả tại mốc D1 17:00

| Kiện | Các sự kiện quyết định | Kết luận giao nhận tại mốc chốt | Bằng chứng / lưu ý |
|---|---|---|---|
| K01 | E011, E101 | Đã giao nguyên kiện | POD-01; TH-01; không suy ra K02 hay K03 đã giao |
| K02 | E012, E202 | Giao thất bại do từ chối; đang chờ thực hiện hoàn | YC-H02 chưa phải xác nhận kho người bán đã nhận hoàn |
| K03 | E013, E201, E301, E090 đến muộn | Đã giao ở lần 2 | Lần 1 thất bại được giữ; E301 chỉ tính một lần; E090 không làm lùi trạng thái |

Đơn `DH-L240` tại mốc này là **đã giao một phần, còn một kiện trong luồng hoàn**. Đã giao 2/3 kiện, tương ứng 10/12 sản phẩm và `1.100.000đ` giá trị hàng. Hai sản phẩm chưa được khách nhận là hai cốc thuộc L03, giá trị `300.000đ`.

Không gọi toàn đơn là “giao thành công” chỉ vì một vận đơn đã thành công. Cũng không gọi toàn đơn “giao thất bại” vì K02 bị từ chối. Màn hình tổng hợp nên thể hiện cả số kiện, nội dung chưa giao và nghĩa vụ còn mở, thay vì ép mọi trạng thái vào một nhãn gây hiểu nhầm.

### 8.2. E301 gửi hai lần: chỉ một nghiệp vụ

Hai dòng E301 có cùng mã, cùng kiện, cùng lần giao, cùng kết quả và cùng bằng chứng. Đây là một sự kiện được gửi lại, không phải hai lần giao thành công và không phải thu `1.400.000đ` cho K03.

Yêu cầu nghiệp vụ là xử lý lặp không tạo thêm tác động: chỉ một lần xác nhận nhận hàng, một khoản thu `700.000đ`, một bộ bằng chứng có hiệu lực. Vẫn có thể giữ dấu vết hai lần tiếp nhận để điều tra chất lượng truyền dữ liệu.

Nếu cùng mã sự kiện nhưng nội dung tiền hoặc kiện khác nhau, đó không còn là trường hợp lặp giống nhau. Phải đưa vào hàng chờ kiểm tra xung đột, giữ bằng chứng gốc và không tự chọn bản đến sau. Ngược lại, hai mã khác nhau cũng có thể là hai bản ghi của cùng lần giao; cần kiểm tra mối liên hệ lần giao, chứng từ và nguồn trước khi tạo thêm khoản thu.

### 8.3. E090 đến muộn: không lấy dòng cuối làm trạng thái hiện tại

E090 xảy ra lúc D1 07:30 nhưng đến hệ thống lúc 16:05. K03 đã giao hợp lệ lúc 14:00, bản ghi đã đến lúc 16:00. Vì thế E090 được bổ sung vào lịch sử vận hành trước lúc giao; không đổi trạng thái hiện tại từ “đã giao” thành “đang trên xe”.

Điều này không có nghĩa là cứ sắp theo `occurred_at` rồi bỏ mọi kiểm tra khác. Cần đối chiếu định danh kiện, quyền gửi, chuỗi trách nhiệm và bằng chứng. Một sự kiện khai thời điểm trước đó nhưng mâu thuẫn nghiêm trọng, chẳng hạn quét K03 tại một điểm không phù hợp sau khi khách đã nhận, cần được điều tra. Không dùng đồng hồ của một thiết bị làm bằng chứng duy nhất để ghi đè kết quả đã xác nhận.

### 8.4. Khoảng mất kết nối phải được nhìn thấy

Từ sau D1 14:00 đến trước khi E301 đồng bộ lúc 16:00, thực tế K03 đã giao nhưng hệ thống trung tâm chưa có sự kiện đó. Một báo cáo được lập ở D1 15:00 chỉ từ dữ liệu trung tâm phải ghi rõ chưa nhận được xác nhận lần 2; không được dùng dữ liệu biết vào 16:00 để giả vờ rằng trung tâm đã biết từ 14:00.

Khi dữ liệu được đồng bộ:

- Giữ thời điểm thực hiện 14:00 và thời điểm nhận 16:00.
- Kiểm tra đúng kiện, đúng lần giao, người thao tác và bằng chứng kèm theo.
- Xác nhận khoản thực thu một lần, kể cả khi thiết bị gửi lại.
- Cập nhật kết quả nghiệp vụ; nếu đã chốt một báo cáo trước đó, thực hiện bổ sung có dấu vết theo quy trình, không sửa số cũ mà không giải thích.
- Không tự điều động một lần giao mới chỉ vì trung tâm chưa nhận được dữ liệu ngoại tuyến; trước hết kiểm tra tình trạng nhiệm vụ đang thực hiện.

### 8.5. Hoàn hàng không kết thúc bằng yêu cầu hoàn

| Mốc | Sự kiện / chứng từ | Có thể khẳng định | Chưa thể khẳng định |
|---|---|---|---|
| D1 09:30 | E202, YC-H02 | Khách không nhận K02; cần đưa vào luồng hoàn | Kho hoàn hoặc người bán đã nhận hàng |
| D2 10:00 | E401 | Kho hoàn đơn vị giao nhận nhận K02 | Người bán đã kiểm đếm đủ hai cốc |
| D3 11:00 | E501, NH-02 | Kho người bán đã nhận và kiểm đếm đủ hai cốc | Hàng tự động bán lại được, nếu chưa có đánh giá chất lượng theo quy định riêng |

Tại D3 11:05, luồng giao nhận của K02 có thể ghi nhận hoàn đã tiếp nhận theo dữ liệu đề. Đơn có kết quả thực hiện gồm K01 và K03 đã giao, K02 đã hoàn nhận; không biến K02 thành “đã giao cho khách”. Chênh lệch COD `100.000đ` vẫn là việc còn mở cho đến khi đối soát xong, dù hàng đã về đủ.

## 9. Đối soát COD theo đúng phạm vi

### 9.1. Bốn con số không thay thế cho nhau

| Chỉ tiêu | K01 | K02 | K03 | Tổng tại D1 17:00 |
|---|---:|---:|---:|---:|
| COD được phân bổ ban đầu | 400.000đ | 300.000đ | 700.000đ | 1.400.000đ |
| Tiền đã thu được xác nhận | 400.000đ | 0đ | 700.000đ | 1.100.000đ |
| Tiền thủ quỹ đã xác nhận nhận | 400.000đ | 0đ | 600.000đ | 1.000.000đ |
| Đã thu nhưng chưa có xác nhận nhận đủ | 0đ | 0đ | 100.000đ | 100.000đ |
| Chưa thu do kiện bị từ chối | 0đ | 300.000đ | 0đ | 300.000đ |

Công thức kiểm tra của **chính tình huống này**:

```text
COD phân bổ toàn đơn
= Tiền hàng các kiện đã giao và đã thu
+ Tiền hàng kiện bị từ chối chưa thu
= 1.100.000 + 300.000
= 1.400.000đ

Tiền đã thu cần đối soát bàn giao
= Tiền thủ quỹ đã xác nhận nhận + Chênh lệch chưa giải quyết
= 1.000.000 + 100.000
= 1.100.000đ
```

Khoản `300.000đ` của K02 chưa thu không phải tiền thất thoát khi bàn giao: khách chưa nhận kiện và không có thu tiền. Khoản `100.000đ` thuộc K03 mới là chênh lệch giữa tiền thực thu đã xác nhận và tiền bàn giao có chứng từ. Không cộng hai khoản thành “nhân viên thiếu 400.000đ”; không lấy hàng hoàn về bù cho khoản tiền thiếu.

### 9.2. Hồ sơ xử lý chênh lệch

Một dòng ngoại lệ có thể ghi như sau:

| Trường | Nội dung |
|---|---|
| Mã ngoại lệ | CL-COD-03 |
| Phạm vi | K03 / VD-L240-03 / LG-K03-2 / TH-03 / NQ-03 |
| Số cần đối soát | Đã thu 700.000đ; đã nhận quỹ 600.000đ; chênh 100.000đ |
| Bằng chứng sẵn có | POD-03, TH-03, NQ-03, bảng kê TK-D1, lịch sử E301 và lần gửi lại |
| Điều chưa thống nhất | Người giao khai đã bàn giao đủ; quỹ chỉ xác nhận 600.000đ cho K03 |
| Đầu mối | Đối soát COD phối hợp người bàn giao và thủ quỹ |
| Trạng thái | Chờ xác minh, chưa ghi nhận đã tất toán |
| Điều kiện đóng | Có chứng từ bổ sung hợp lệ hoặc quyết định xử lý được duyệt, truy được người xác nhận và số tiền |

Bài không cung cấp hạn giải quyết đã được doanh nghiệp phê duyệt, vì vậy người học không tự tuyên bố một SLA bắt buộc. Trong hồ sơ triển khai thực tế cần bổ sung thời hạn phản hồi, cơ chế nhắc việc và cấp xử lý khi quá hạn.

Không liên hệ thu lại khách lần nữa chỉ vì quỹ chưa nhận đủ. Bằng chứng đề bài đã xác nhận khách trả `700.000đ` cho K03; thu lại sẽ biến vấn đề đối soát nội bộ thành thu trùng từ khách.

## 10. Quy tắc trạng thái để ba kiện vận hành độc lập

### 10.1. Tách các chiều trạng thái

| Chiều theo dõi | Câu hỏi | Ví dụ ở K03 tại D1 17:00 |
|---|---|---|
| Hàng / quyền giữ hàng | Hàng ở đâu, ai đã nhận trách nhiệm? | Khách đã nhận K03, có POD hợp lệ |
| Lần giao | Lần nào có kết quả gì? | Lần 1 không gặp khách; lần 2 thành công |
| Thu tiền | Khách đã trả khoản nào? | Đã thu 700.000đ, TH-03 |
| Bàn giao / đối soát tiền | Tiền đã chuyển về bao nhiêu? | Nhận quỹ 600.000đ, còn chênh 100.000đ |
| Ngoại lệ | Việc gì còn phải xử lý? | CL-COD-03 chưa đóng |

Nếu chỉ có một cờ “hoàn thành”, hệ thống dễ buộc phải chọn sai giữa “đã giao” và “chưa nhận đủ tiền bàn giao”. Trong ca này K03 đã giao thật, nhưng chưa đối soát xong. Giữ cả hai kết luận là phản ánh đúng nghiệp vụ, không phải mâu thuẫn dữ liệu.

### 10.2. Các chuyển trạng thái đáng kiểm soát

- **Đóng gói → sẵn sàng bàn giao:** chỉ khi nội dung, bì, COD và nhãn cùng trỏ đến một phiên bản hợp lệ; tổng lượng không vượt đơn.
- **Sẵn sàng → đã bàn giao:** cần bằng chứng chuyển trách nhiệm ở từng dòng kiện; ba dòng BK-01 không được xác nhận chỉ bằng quét K01.
- **Đang giao → giao thành công:** phải xác định đúng lần giao, đúng kiện, đủ bằng chứng và kết quả thu tiền theo quy tắc của ca. Không dùng ảnh không rõ mã kiện để xác nhận toàn đơn.
- **Đang giao → thất bại:** ghi lý do và kết quả tiền thực tế; “không gặp khách” không đồng nghĩa “khách từ chối”.
- **Thất bại → giao lại:** tạo lần giao kế tiếp của cùng kiện nếu được phép; không tạo đơn hàng hoặc nghĩa vụ thu mới.
- **Từ chối → yêu cầu hoàn → tiếp nhận kho hoàn → người bán nhận hoàn:** mỗi bước có chứng từ và người giữ hàng khác nhau, không nhảy thẳng chỉ từ lời khai từ chối.
- **Đã giao → sửa sai:** chỉ qua luồng điều chỉnh có phê duyệt và bằng chứng; không dùng một bản quét cũ tới muộn để xóa giao thành công.

Một hệ thống có thể đặt tên trạng thái khác, nhưng phải giữ được ý nghĩa, điều kiện vào/ra và trách nhiệm tương ứng. Không nghiệm thu chỉ dựa vào việc tên trạng thái giống bảng mô tả.

## 11. Bộ tiêu chí nghiệm thu tham khảo

Các tiêu chí dưới đây là ví dụ có thể kiểm chứng bằng dữ liệu đề bài. “Cho trước” mô tả điều kiện, “khi” là hành động/sự kiện, “thì” là kết quả cần quan sát.

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC01 | Đơn có đúng năm dòng và số lượng ở mục 3 | Chốt ba kiện theo phương án | Từng dòng được phân bổ đủ; không âm, không trùng; tổng COD 1.400.000đ |
| AC02 | K01 có 4 vở, 2 sách và bì 0,35 kg | Kiểm tra trước xuất | Ghi nhận cả bì 2,35 kg theo dữ liệu; không lấy 2,00 kg làm khối lượng vận chuyển |
| AC03 | K03 có nội dung v1, sê-ri DEN-SN-051 | Khóa và in nhãn | Nhãn, hồ sơ kiện và vận đơn dùng cùng nội dung/phiên bản; COD 700.000đ |
| AC04 | Đã khóa K03 và đã bàn giao | Có yêu cầu chuyển một áo sang K01 | Không sửa âm thầm; chặn thay đổi trực tiếp và mở xử lý đóng lại/điều chỉnh theo quyền |
| AC05 | Khách đã chấp thuận nhận riêng | Chỉ K01 giao thành công với POD-01 | Ghi K01 đã giao và thu 400.000đ; không ghi K02/K03 đã giao; đơn mới giao một phần |
| AC06 | K03 lần 1 không gặp khách, không thu tiền | Tạo lần 2 | Giữ lịch sử lần 1; cùng một kiện và COD 700.000đ; không tăng lượng đã xuất |
| AC07 | E301 đã xử lý thành công một lần | Nhận bản E301 giống hệt lần nữa | Không tăng số lần giao thành công, không thêm khoản thu, không nhân đôi POD |
| AC08 | K03 đã giao hợp lệ lúc 14:00 | E090 xảy ra 07:30 đến lúc 16:05 | Bổ sung lịch sử; trạng thái hiện tại vẫn đã giao; có dấu vết tiếp nhận muộn |
| AC09 | Thiết bị mất kết nối khi giao K03 | E301 đồng bộ lúc 16:00 | Giữ occurred_at 14:00, recorded_at 16:00; kiểm tra bằng chứng trước cập nhật và chỉ thu một lần |
| AC10 | K02 từ chối nguyên kiện, không trả tiền | Ghi E202 và YC-H02 | K02 chưa giao, thu 0đ; chưa đánh dấu người bán nhận hoàn; không ảnh hưởng K01 |
| AC11 | K02 có YC-H02 | Chỉ nhận E401 | Xác nhận kho hoàn bên giao nhận đang giữ; chưa coi NH-02 đã tồn tại |
| AC12 | K02 có E501 và biên bản đủ hai cốc | Xác nhận nhận hoàn | Khép bước nhận hoàn theo chứng từ; không tăng hàng đã giao cho khách hoặc tiền đã thu |
| AC13 | TH-01 400.000đ và TH-03 700.000đ hợp lệ | Chốt TK-D1 có NQ tổng 1.000.000đ | Tiền đã thu 1.100.000đ; chênh bàn giao 100.000đ; mở ngoại lệ, chưa tất toán |
| AC14 | K02 chưa thu 300.000đ do từ chối | Tổng hợp chênh tiền | Hiển thị riêng 300.000đ chưa thu và 100.000đ chênh bàn giao; không gộp trách nhiệm |
| AC15 | Nhãn K01 in lại đúng mã và phiên bản | Quét nhãn cũ rồi nhãn in lại cho cùng lần bàn giao | Không tạo kiện thứ tư, không cộng thêm COD hoặc số lượng; cảnh báo nghi vấn nếu có hai vật thể dùng cùng mã |
| AC16 | Cùng mã E301 nhưng bản gửi lại đổi số thu | Tiếp nhận bản xung đột | Không ghi đè theo thứ tự đến; giữ dấu vết, đưa kiểm tra, chưa tạo khoản tiền thứ hai |

Với mỗi tiêu chí, hồ sơ kiểm thử cần chỉ ra nơi quan sát: nội dung kiện, lịch sử lần giao, nhật ký quét, POD, bảng kê tiền hay danh sách ngoại lệ. Một thông báo “thao tác thành công” không chứng minh được các sổ này đã nhất quán.

## 12. Ba biến thể để luyện quyết định nghiệp vụ

Các biến thể dưới đây **độc lập**, không cộng vào nhật ký hoặc tổng tiền của ca chính. Chỉ dùng khi muốn kiểm tra cách thiết kế phản ứng với dữ kiện thay đổi.

### Biến thể A — Khách không còn chấp thuận nhận từng kiện

**Đề:** Trước bàn giao, khách yêu cầu chỉ nhận khi đủ cả ba kiện cùng lúc. Kho vẫn cần dùng ba thùng theo cấu hình đã cho. Có thể tiếp tục ghi “giao độc lập” không?

<details>
<summary>Hướng đối chiếu biến thể A</summary>

Không. Phương án đóng gói vật lý chưa cần đổi, nhưng điều kiện thực hiện phải chuyển sang giao đủ bộ hoặc chờ chấp thuận mới. Điều phối cần nhìn thấy nhóm kiện phải giao cùng, kiểm đủ bộ trước phát giao và không tự thu riêng K01. Giữ dấu vết thay đổi thỏa thuận trước khi xuất. Không được suy từ “ba kiện riêng” thành quyền giao riêng.

</details>

### Biến thể B — Khách chỉ muốn nhận một chiếc cốc trong K02

**Đề:** K02 có hai cốc, COD 300.000đ. Khách muốn mở kiện lấy một cốc, trả 150.000đ và trả lại chiếc còn lại. Nhân viên có được chọn “giao thành công một phần K02” theo quy tắc ca chính không?

<details>
<summary>Hướng đối chiếu biến thể B</summary>

Không. Ca chính chỉ cho nhận hoặc từ chối nguyên kiện. Cần giải thích đúng phương án được chấp thuận; nếu doanh nghiệp muốn hỗ trợ nhận một phần trong kiện thì phải có quy trình khác về mở kiện, kiểm đếm, bằng chứng, điều chỉnh tiền, đóng lại phần còn lại và trách nhiệm. Không dùng ghi chú tự do để biến K02 thành hai kiện có lịch sử không tồn tại.

</details>

### Biến thể C — Cùng mã sự kiện nhưng số tiền khác nhau

**Đề:** Bản E301 đầu ghi 700.000đ, bản gửi lại cùng mã ghi 70.000đ và thiếu TH-03. Có được coi bản sau là sửa lỗi vì đến muộn hơn không?

<details>
<summary>Hướng đối chiếu biến thể C</summary>

Không. Đây là xung đột nội dung, không phải gửi lại giống nhau. Giữ bản gốc, so bằng chứng hợp lệ và nguồn tạo; khóa việc tác động thêm vào thu tiền cho đến khi được xác minh. Nếu có sửa sai hợp lệ, phải có chứng từ điều chỉnh liên kết đến nghiệp vụ ban đầu và quyền duyệt, không xóa lịch sử bản trước. Trạng thái hàng và tiền có thể cần mức cảnh báo khác nhau trong thời gian xử lý.

</details>

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả vận hành | Cách sửa trong hồ sơ |
|---|---|---|
| Chỉ ghi “3 kiện” mà không có nội dung | Không biết hàng thất lạc hoặc trả về thuộc dòng nào | Lập bảng lượng theo dòng và theo phiên bản kiện |
| Chia đều 1.400.000đ cho ba kiện | Số phải thu không khớp hàng khách nhận, có thể phát sinh số lẻ vô nghĩa | Phân bổ theo giá trị dòng hàng và quy tắc thương mại đã duyệt |
| Mỗi kiện thu thêm 60.000đ phí | Thu trùng phí đã trả | Ghi rõ phí 60.000đ trả riêng; COD chỉ gồm tiền hàng |
| Giao K01 thì cập nhật cả đơn hoàn thành | Che khuất K02 đang hoàn và K03 có thể chưa giao | Tổng hợp đơn từ kết quả từng kiện, giữ các nghĩa vụ còn mở |
| Giao lại là tạo kiện mới | Nhân đôi tồn đang đi đường và khoản phải thu | Giữ mã kiện, tạo mã lần giao kế tiếp |
| Dòng sự kiện đến cuối quyết định trạng thái | Quét cũ làm lùi kiện đã giao | Xét thời điểm xảy ra, tính hợp lệ và quy tắc chuyển trạng thái |
| Có ảnh là đủ POD cho cả đơn | Không biết ảnh chứng minh kiện nào, ai nhận gì | Gắn POD vào kiện và lần giao; xác minh phạm vi nội dung |
| Có yêu cầu hoàn là nhập tồn ngay | Tồn khả dụng tăng khi hàng chưa về | Chờ bằng chứng tiếp nhận và kiểm tra chất lượng theo bước phù hợp |
| Hàng đã giao thì COD cũng đã tất toán | Che chênh tiền bàn giao | Tách giao hàng, thu tiền và đối soát tiền |
| Tự điều chỉnh tiền để tổng bằng nhau | Mất dấu vết và quy trách nhiệm sai | Mở ngoại lệ, bảo toàn chứng từ, chờ xử lý được duyệt |

## 13. Mẫu kết luận nộp bài

Một kết luận ngắn nhưng đủ phạm vi có thể viết như sau:

> Đơn DH-L240 được chia thành K01 chứa 4 vở và 2 sách, K02 chứa 2 cốc, K03 chứa 3 áo và 1 đèn có sê-ri. Cả ba kiện đạt giới hạn giả định về khối lượng và kích thước, có nội dung v1 được khóa, vận đơn và COD riêng. Tổng số lượng 12 sản phẩm, COD 1.400.000đ; phí giao 60.000đ đã trả riêng.
>
> Tại D1 17:00, K01 và K03 đã giao nguyên kiện với bằng chứng hợp lệ, K03 thành công ở lần 2. E301 gửi lại không tạo tác động mới; E090 đến muộn chỉ bổ sung lịch sử. K02 bị từ chối và đang trong luồng hoàn, chưa phải đã nhận hoàn tại người bán. Tiền đã thu là 1.100.000đ, quỹ nhận xác nhận 1.000.000đ, chênh 100.000đ đang xác minh ở K03. Khoản 300.000đ của K02 là chưa thu do không giao, không phải chênh bàn giao.
>
> Đến D3 11:05, đã có xác nhận người bán nhận hoàn đủ hai cốc của K02. Phần giao nhận có kết quả cuối theo từng kiện, nhưng ngoại lệ COD 100.000đ vẫn chưa được đóng nếu chưa có chứng từ xử lý bổ sung.

Trước khi nộp, tự kiểm tra năm câu hỏi: **hàng có được bảo toàn theo từng dòng, mỗi kiện có được phép nhận riêng, tiền thu có đúng phần hàng, mỗi kết luận có bằng chứng đúng phạm vi, và mọi việc chưa xong đã có người chịu trách nhiệm theo dõi hay chưa?** Nếu một câu chưa trả lời được, phương án mới chỉ là chia thùng, chưa phải thiết kế giao độc lập.

## Bài thực hành

Bốn bài dưới đây là **bốn tình huống độc lập**, không cộng dữ liệu vào DH-L240 hoặc vào nhau. Mọi hàng hóa đều là hàng tiêu dùng thông thường, không nguy hiểm. Chỉ dùng dữ kiện và chính sách được nêu riêng trong từng bài; tiền là đồng Việt Nam.

### Bài 1 — Tính phương án chia kiện có kiểm tổng

**Đầu vào:** Đơn TH-01 có 3 quyển sổ, mỗi quyển 0,20 kg và 30.000đ; 2 cốc thủy tinh, mỗi cốc 0,30 kg và 100.000đ. Hai cấu hình duy nhất được phép là hộp S chứa tối đa 3 sổ, bì 0,20 kg, kích thước 30 × 20 × 10 cm; hộp C chứa đúng 2 cốc có vách ngăn, bì 0,40 kg, kích thước 30 × 20 × 20 cm. Không ghép hai nhóm. Tuyến nhận tối đa 2,00 kg cả bì và cạnh lớn nhất 45 cm. Khách đã đồng ý nhận từng kiện nguyên vẹn, chỉ trả phần nhận; phí giao 40.000đ đã trả riêng, không có giảm giá hoặc trả trước tiền hàng.

**Yêu cầu đầu ra:** Lập bảng số kiện ít nhất, số lượng từng dòng, khối lượng hàng/cả bì, kích thước và COD từng kiện. Chứng minh bảo toàn số lượng, giá trị và điều kiện nhận tuyến; giải thích vì sao không chia đều COD.

### Bài 2 — Quyết định quyền giao riêng trước khi phát giao

**Đầu vào:** Đơn TH-02 gồm kiện A chứa hàng văn phòng phẩm, COD 180.000đ; kiện B chứa 2 khăn vải, COD 220.000đ. Nội dung, cân đo và nhãn hai kiện đã hợp lệ; phí giao đã trả riêng. Chính sách chỉ cho nhận hoặc từ chối **nguyên kiện**. Xét ba nhánh độc lập trước bàn giao: (a) thỏa thuận hiện tại bắt buộc nhận đủ hai kiện cùng lúc nhưng chỉ A sẵn sàng; (b) khách có xác nhận hợp lệ cho nhận nguyên A riêng, trả đúng 180.000đ, B giữ chờ đủ điều kiện; (c) khách chỉ đề nghị mở B lấy 1 khăn và trả 110.000đ, chưa có chính sách hoặc phê duyệt nhận lẻ trong kiện.

**Yêu cầu đầu ra:** Viết bảng ba quyết định cho phép/chặn, số tiền được yêu cầu khi thực hiện nhánh cho phép, bằng chứng phải có và việc điều phối cần làm. Chỉ ra thay đổi nào thuộc thỏa thuận giao hàng, thay đổi nào đòi quy trình mở/chia lại kiện; không mặc định đề nghị mới đã được phê duyệt.

### Bài 3 — Xử lý ngoại tuyến và tiền bàn giao

**Đầu vào:** Kiện X của đơn TH-03 có COD 200.000đ, khách được nhận nguyên kiện riêng. Trung tâm đã có xác nhận phát giao lúc D1 08:10. Bản GX xảy ra D1 10:00, đồng bộ 12:00, xác nhận nhận nguyên kiện với POD-X hợp lệ và biên nhận TH-X chứng minh đã thu 200.000đ. Lúc 12:03 thiết bị gửi lại chính GX với toàn bộ nội dung giống nhau. Lúc 12:04 trung tâm nhận bản QX quét xếp lên xe đã xảy ra 08:30; QX hợp lệ nhưng không phải sửa sai GX. Đến 13:00 thủ quỹ mới có chứng từ nhận 180.000đ, không có phí khấu trừ hoặc khoản chuyển chờ. Chưa có kết luận nguyên nhân chênh lệch.

**Yêu cầu đầu ra:** Viết kết luận theo thông tin trung tâm có ở 11:00 và 13:00; ghi rõ hai loại thời điểm. Tính số giao thành công, tiền thu, tiền quỹ nhận và chênh lệch; mô tả xử lý GX lặp, QX đến muộn, đầu mối và điều kiện đóng ngoại lệ. Nêu một điều không được làm với khách.

### Bài 4 — Lập hồ sơ nghiệm thu giao một phần và hoàn

**Đầu vào:** Đơn TH-04 đã khóa nội dung v1: PA có 3 sổ × 50.000đ = 150.000đ; PB có 2 khăn × 125.000đ = 250.000đ; PC có 1 đèn bàn không pin = 600.000đ. Ba kiện đã đạt cấu hình/cân đo tuyến, có vận đơn VA/VB/VC riêng và khách đã chấp thuận nhận nguyên kiện riêng; phí đã trả trước ngoài COD, không giảm giá hay trả trước tiền hàng. Chưa có đóng lại hoặc điều chỉnh đơn. Nhật ký sau đã được kiểm chứng bằng chứng và quyền tạo:

| Sự kiện | Nội dung | Xảy ra | Trung tâm nhận |
|---|---|---|---|
| G4A | PA giao nguyên kiện, POD-A, TH-A xác nhận thu 150.000đ | D1 09:00 | D1 09:01 |
| G4A | Gửi lại giống hệt G4A | D1 09:00 | D1 09:03 |
| TC4 | PC bị từ chối nguyên kiện, thu 0đ; tạo YC-C yêu cầu hoàn | D1 09:30 | D1 09:31 |
| G4B | PB giao lần 1 ngoại tuyến, POD-B, TH-B xác nhận thu 250.000đ | D1 10:00 | D1 12:00 |
| Q4B | Quét PB xếp lên xe, không phải sự kiện sửa sai | D1 08:30 | D1 12:05 |

Đến D1 13:00, phiếu quỹ nhận cho PA là 150.000đ, cho PB là 230.000đ; không có phí khấu trừ, tiền chuyển chờ hoặc chứng từ khác. Chưa có tiếp nhận kho hoàn hay biên bản người bán nhận PC.

**Yêu cầu đầu ra:** Lập ma trận từng kiện gồm số lượng đã giao, bằng chứng, tiền thu, quỹ nhận, chênh lệch và nghĩa vụ còn mở. Tổng hợp toàn đơn bằng số kiện/sản phẩm/giá trị đã giao, tiền chưa thu và chênh bàn giao. Viết sáu tiêu chí Cho trước–Khi–Thì lần lượt kiểm tra giao một phần, bản trùng, sai thứ tự, ngoại tuyến, nhận hoàn và lệch tiền; mỗi tiêu chí phải nêu nơi quan sát để kiểm chứng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

| Kiện | Nội dung | Khối lượng hàng | Cả bì | Kích thước | COD |
|---|---|---:|---:|---|---:|
| S-01 | 3 sổ | 0,60 kg | 0,80 kg | 30 × 20 × 10 cm | 90.000đ |
| C-01 | 2 cốc | 0,60 kg | 1,00 kg | 30 × 20 × 20 cm | 200.000đ |
| Tổng | 5 sản phẩm | 1,20 kg | 1,80 kg | 2 kiện | 290.000đ |

Hai kiện là ít nhất vì hai nhóm không được ghép và mỗi cấu hình chứa đủ nhóm tương ứng. Mỗi kiện không quá 2,00 kg, cạnh dài nhất 30 cm không quá 45 cm; phân bổ từng dòng là 3/3 sổ và 2/2 cốc, không còn lượng chưa phân bổ. Bì tổng 0,60 kg giải thích chênh giữa hàng và cả bì. Không chia 145.000đ mỗi kiện vì số đó không khớp giá trị hàng khách được nhận; 40.000đ phí đã trả không xuất hiện lại trong COD.

### Đáp án bài 2

| Nhánh | Quyết định và tiền | Bằng chứng cần giữ | Việc điều phối |
|---|---|---|---|
| a | Chặn giao riêng A; không yêu cầu thu 180.000đ để tự phá điều kiện đủ bộ | Phiên bản thỏa thuận bắt buộc nhận đủ và tình trạng B chưa sẵn sàng | Chờ đủ A+B hoặc xin thay đổi thỏa thuận qua đúng quyền; không ghi giao thất bại cho một lần giao chưa diễn ra |
| b | Cho phép phát giao A riêng theo xác nhận đã hợp lệ; chỉ yêu cầu 180.000đ khi khách nhận A | Xác nhận nhận nguyên A riêng, liên kết đơn/phiên bản; khi giao có POD và biên nhận thu đúng A | Giữ B chưa giao và COD 220.000đ chưa thu, không đánh dấu toàn đơn hoàn tất |
| c | Chặn thao tác giao 1 khăn trong B theo chính sách hiện tại; chưa có quyền yêu cầu 110.000đ cho thao tác đó | Đề nghị của khách và lý do chưa được thực hiện, không coi là phê duyệt | Giải thích chính sách nguyên kiện; nếu muốn hỗ trợ thì cần luồng mở/chia lại, kiểm đếm, tiền và nhãn được duyệt trước |

Nhánh b thay điều kiện nhận hàng nhưng không tự thay nội dung kiện. Nhánh c thay phạm vi nội dung được bàn giao nên cần quy trình khác, không chỉ một ghi chú của nhân viên. Vì các nhánh độc lập nên không cộng tiền của chúng thành khoản thu thực tế.

### Đáp án bài 3

- **Lúc 11:00 theo trung tâm:** X đang trong nhiệm vụ phát giao, chưa có xác nhận giao thành công hoặc chứng từ thu từ GX. Không được báo là khách chưa nhận trong thực tế hay coi nhiệm vụ thất bại; trung tâm chưa biết kết quả ngoại tuyến.
- **Lúc 13:00:** Có một lần giao thành công với POD-X, tiền thực thu 200.000đ, quỹ nhận 180.000đ, chênh bàn giao 20.000đ. Giữ GX xảy ra 10:00 và nhận 12:00; bản nhận lại 12:03 chỉ thêm dấu vết truyền, không tăng số lần giao hoặc số tiền.
- **QX:** Xảy ra 08:30, nhận 12:04 nên bổ sung lịch sử xếp xe trước giao. Vì không có chứng từ sửa sai, nó không làm X lùi từ đã giao về đang trên xe.
- **Ngoại lệ:** Mở hồ sơ liên kết X, POD-X, TH-X, phiếu quỹ và GX; đầu mối đối soát phối hợp người bàn giao/thủ quỹ, chưa gán lỗi. Chỉ đóng khi có chứng từ bổ sung hợp lệ hoặc quyết định xử lý chênh lệch được duyệt và truy vết được người xác nhận.
- **Không thu lại khách 20.000đ:** TH-X đã xác nhận khách trả đủ; khoảng thiếu là giữa thực thu và tiền quỹ nhận, không phải nghĩa vụ mới của khách. Cũng không sửa số thực thu xuống 180.000đ để cân sổ.

### Đáp án bài 4

| Kiện | Sản phẩm đã giao | Bằng chứng quyết định | Thực thu | Quỹ nhận | Chênh bàn giao | Nghĩa vụ còn mở |
|---|---:|---|---:|---:|---:|---|
| PA | 3 | G4A, POD-A, TH-A | 150.000đ | 150.000đ | 0đ | Không có ngoại lệ theo dữ liệu đã cho |
| PB | 2 | G4B, POD-B, TH-B; Q4B chỉ bổ sung lịch sử | 250.000đ | 230.000đ | 20.000đ | Đối soát 20.000đ, chưa tất toán |
| PC | 0 | TC4, YC-C chỉ là yêu cầu hoàn | 0đ | 0đ | 0đ | Theo dõi bàn giao và tiếp nhận hoàn; 600.000đ chưa thu |
| Tổng | 5 | 2 kiện đã giao | 400.000đ | 380.000đ | 20.000đ | 1 kiện chưa giao, đang chờ luồng hoàn |

Đơn đã giao một phần: 2/3 kiện, 5/6 sản phẩm, giá trị hàng đã nhận 400.000đ trong tổng 1.000.000đ. Bảo toàn tiền hàng: 400.000đ đã thu + 600.000đ chưa thu = 1.000.000đ; kiểm tiền bàn giao: 380.000đ quỹ nhận + 20.000đ chênh = 400.000đ đã thu. Không gộp 600.000đ chưa thu với 20.000đ chênh, không biến YC-C thành bằng chứng PC đã về kho.

| Kiểm tra | Cho trước – Khi – Thì | Nơi quan sát |
|---|---|---|
| Giao một phần | Cho trước 3 kiện v1; khi PA/PB có POD còn PC bị từ chối; thì chỉ PA/PB đã giao, toàn đơn giao một phần | Hồ sơ từng kiện, tổng hợp dòng hàng và màn hình đơn |
| Bản trùng | Cho trước G4A đã xử lý; khi bản giống hệt đến lại; thì chỉ 1 lần giao PA và 150.000đ thu, giữ dấu vết gửi lại | Nhật ký tiếp nhận, lần giao và sổ thu |
| Sai thứ tự | Cho trước PB đã giao lúc 10:00; khi Q4B 08:30 đến 12:05; thì thêm lịch sử, không lùi PB về xếp xe | Nhật ký hai thời điểm và trạng thái kiện |
| Ngoại tuyến | Cho trước G4B được tạo ngoại tuyến; khi đồng bộ 12:00; thì giữ giờ xảy ra 10:00, kiểm POD-B/TH-B và ghi thu 250.000đ một lần | Bản sự kiện, POD và sổ thu |
| Nhận hoàn | Cho trước mới có TC4/YC-C; khi tổng hợp cuối mốc; thì PC chưa được ghi người bán nhận hoàn, vẫn có bước theo dõi người giữ | Yêu cầu hoàn, bảng kê bàn giao và sổ nhận hoàn |
| Lệch tiền | Cho trước TH-B 250.000đ và phiếu quỹ 230.000đ; khi đối soát; thì mở chênh 20.000đ của PB, không tất toán, không sửa POD hoặc thu lại khách | Sổ thu, phiếu quỹ và hồ sơ ngoại lệ |

Sáu tiêu chí kiểm tra sáu tác động khác nhau: kết quả hàng, số lần tác động, thứ tự lịch sử, độ trễ thông tin, chứng từ hoàn và trách nhiệm tiền. Chỉ kiểm một nhãn trạng thái cuối sẽ bỏ sót các sai lệch còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ba thùng có ba nhãn vẫn có thể chưa được giao độc lập?
2. In lại nhãn và tạo lần giao lại khác nhau ở đối tượng nào; thao tác nào được phép nhân đôi COD?
3. Vì sao kiểm tổng số sản phẩm toàn đơn không thay thế kiểm bảo toàn từng dòng hàng và sê-ri?
4. Bản quét xếp xe đến sau POD hợp lệ có tự động làm lùi trạng thái không? Cần đối chiếu thêm điều gì?
5. Vì sao kiện đã được người bán nhận hoàn không tự đóng khoản chênh COD của một kiện khác?
6. Một bản gửi lại có cùng mã sự kiện nhưng khác số tiền cần được xử lý giống bản lặp hoàn toàn hay như xung đột? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Ba nhãn mới giải quyết nhận dạng vật lý nếu mã đúng và duy nhất. Còn cần chấp thuận nhận riêng, nội dung/phiên bản khóa, COD riêng đúng phần nhận, bằng chứng và luồng ngoại lệ riêng; thiếu một điều kiện có thể khiến nhân viên không có quyền giao hay không xác định được tiền.
2. In lại không tạo kiện hoặc lần giao mới; giao lại tạo lần giao tiếp theo của cùng kiện và giữ lịch sử lần trước. Không thao tác nào tự nhân đôi COD, vì cùng nội dung hàng vẫn chỉ có nghĩa vụ thu hợp lệ một lần theo kết quả nhận.
3. Tổng vẫn có thể đúng khi dư một vở nhưng thiếu một áo. Kiểm theo dòng ngăn tráo lượng giữa SKU; kiểm sê-ri ngăn cùng một sản phẩm định danh xuất hiện ở hai kiện hiệu lực, nhất là sau đóng lại.
4. Không. Cần so thời điểm xảy ra/ghi nhận, mã kiện và lần giao, nguồn có quyền, chuỗi bàn giao, POD và việc có chứng từ sửa sai hay không; bản cũ hợp lệ bổ sung lịch sử chứ không tự phủ định giao đã được chứng minh.
5. Hàng hoàn là luồng trách nhiệm và số lượng, còn chênh COD là khoảng giữa tiền thực thu và tiền đã bàn giao có chứng từ. Phải có chứng từ tiền hoặc quyết định xử lý được duyệt mới đóng khoản chênh, không dùng việc hàng khác đã về kho làm bút toán bù ngầm.
6. Xử lý như xung đột vì cùng định danh không bảo đảm cùng nội dung nghiệp vụ. Giữ dấu vết hai bản, liên kết chứng từ và đưa xác minh, chưa tạo thêm thu hoặc ghi đè theo bản đến sau; sửa sai hợp lệ phải có luồng điều chỉnh được duyệt.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu từng dòng đơn với tổng phân bổ các kiện hiệu lực; không thiếu/trùng số lượng hoặc sê-ri.
- [ ] Kiểm tra cấu hình đóng chung, khối lượng cả bì và cạnh lớn nhất của từng kiện bằng đúng giới hạn tình huống, không suy từ tổng cân toàn đơn.
- [ ] Xác nhận thỏa thuận nhận nguyên kiện riêng được lưu trước bàn giao, không coi tách thùng là khách đã đồng ý giao riêng.
- [ ] Kiểm tổng COD các kiện bằng tiền hàng phải thu của phiên bản đơn; tách phí đã trả và không chia đều tùy tiện.
- [ ] Đối chiếu mã kiện, vận đơn hiệu lực, phiên bản nội dung và từng dòng bảng kê; thử in lại nhãn không tạo thêm hàng hoặc nghĩa vụ thu.
- [ ] Thử đóng lại sau khóa: chặn sửa âm thầm, truy được quan hệ kế thừa và không để hai kiện cùng quyền thu cho một nội dung.
- [ ] Gắn POD, kết quả nhận nguyên kiện và biên nhận thu vào đúng lần giao; thử một kiện thành công không kéo cả đơn thành công.
- [ ] Phát lại bản quét giống hệt và bản cùng mã khác tiền; kiểm bản trùng không tác động thêm, bản xung đột vào xác minh.
- [ ] Thử bản cũ đến muộn và giao ngoại tuyến; giữ hai thời điểm, không lùi trạng thái đã chứng minh hoặc báo trung tâm biết trước giờ đồng bộ.
- [ ] Thử từ chối một kiện: tiền chưa thu tách khỏi chênh bàn giao; yêu cầu hoàn không tự thành xác nhận kho người bán đã nhận.
- [ ] Đối chiếu tiền thực thu, phiếu quỹ và ngoại lệ theo từng kiện; thử lệch tiền không sửa lịch sử hàng, thu lại khách hoặc tất toán thiếu bằng chứng.
- [ ] Kiểm bản tổng hợp cuối kỳ chỉ rõ số kiện/sản phẩm đã giao, phần hoàn và nghĩa vụ tiền còn mở, có đầu mối và điều kiện đóng từng việc.

## Tài liệu tham khảo

1. [GS1 Việt Nam — Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc) — Tra vai trò định danh duy nhất của đơn vị logistics để đối chiếu cách thiết kế mã kiện và liên kết thông tin. Các mã K01/K02/K03 trong bài là mã giả định, không tự được coi là SSCC đúng chuẩn.
2. [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/) — Tra mục 7.4.1 về eventTime, recordTime và mục 7.4.1.2 về ErrorDeclaration để phân biệt giờ xảy ra/giờ ghi nhận và việc khai báo sửa sai có dấu vết. Hai tên trường occurred_at/recorded_at trong bài là cách gọi nghiệp vụ minh họa, không phải tuyên bố đã triển khai toàn bộ EPCIS.
3. [DHL Express — Packing Advice](https://www.dhl.com/discover/en-gb/ship-with-dhl/products-and-services/packing-advice) — Tra hướng dẫn bảo vệ hàng trong hộp, chèn khoảng trống, bọc riêng hàng dễ vỡ, vách ngăn và nhãn. Dùng để đặt câu hỏi kiểm chứng cấu hình đóng gói; không dùng để suy ra các giới hạn tuyến, COD hoặc chấp thuận nhận riêng giả định của bài.
