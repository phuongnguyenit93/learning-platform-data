# Tính cước theo vùng, loại hàng, cấp dịch vụ và phụ phí được thỏa thuận

> **Trọng tâm bài học:** Chuyển thỏa thuận vận chuyển thành các dòng cước có thể tính lại theo vùng, loại hàng, cấp dịch vụ và điều kiện phụ phí. **Nguyên tắc cốt lõi:** Mỗi khoản thu phải có đúng đối tượng, phiên bản giá, bằng chứng phát sinh và giới hạn số lần thu; sự kiện quét lại không tạo nghĩa vụ tiền mới.

## Mục tiêu học tập

- Phân biệt cước vận chuyển, phí dịch vụ thu hộ và tiền hàng COD trong phiếu tính cước và bảng đối soát.
- Xác định vùng, cấp dịch vụ, khối lượng tính cước và phụ phí hợp lệ cho từng kiện theo phiên bản thỏa thuận.
- Tính lại từng dòng phí, tổng phí và tiền chuyển bên gửi trong mô hình minh họa trước thuế.
- Thiết kế quy tắc xử lý giao một phần, quét trùng, sự kiện sai thứ tự, mất kết nối và lệch COD mà không ghi tiền hai lần.
- Viết tiêu chí nghiệm thu chỉ rõ số tiền kỳ vọng, trạng thái hàng, trạng thái tiền và chứng cứ cần kiểm tra.

## Bối cảnh và phạm vi

Một mức cước chỉ có thể giải thích được khi trả lời đủ: vận chuyển cái gì, từ đâu đến đâu, theo dịch vụ nào, lấy số đo nào, áp dụng thỏa thuận nào và vì sao phát sinh từng khoản thu. Trong logistics, hai kiện cùng khối lượng thực có thể có cước khác nhau vì chiếm chỗ khác nhau, đi đến vùng khác nhau hoặc cần cách xử lý khác nhau. Ngược lại, hai bản quét mã của cùng một lần bàn giao không được trở thành hai khoản cước.

Bài học tập trung vào công việc của BA logistics: làm rõ đơn vị tính cước, chuyển biểu giá đã được phê duyệt thành quy tắc vận hành, và xác định chứng cứ để đối soát tiền thu. Các bảng giá dưới đây hoàn toàn là dữ liệu học tập cho hàng hóa thông thường, không phải báo giá của một đơn vị vận chuyển. Không suy ra nghĩa vụ thuế hay chính sách thương mại ngoài thỏa thuận minh họa.

## 1. Xác định đúng đối tượng trước khi tính tiền

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không đồng nghĩa

| Đối tượng | Ý nghĩa trong nghiệp vụ | Vai trò khi tính cước |
|---|---|---|
| Đơn hàng | Cam kết thương mại giữa bên bán và bên mua; có thể gồm nhiều mặt hàng | Cung cấp giá trị hàng, bên trả phí và yêu cầu dịch vụ; không mặc nhiên là đơn vị tính cước |
| Kiện hàng | Đơn vị đóng gói vật lý có mã riêng, được cân đo và bàn giao | Thường là đơn vị áp dụng khối lượng, kích thước và phụ phí xử lý |
| Vận đơn | Hồ sơ nhận vận chuyển, gắn người gửi, người nhận, tuyến và dịch vụ | Liên kết các kiện và các nghĩa vụ vận chuyển; có thể là phạm vi thu phí COD theo hợp đồng |
| Lần giao | Một lần thực hiện giao thực tế, thành công hoặc không thành công | Cung cấp sự kiện và bằng chứng; chỉ phát sinh phí giao lại khi thỏa thuận có quy định |

Quan hệ giữa các đối tượng phải lấy từ mô hình vận hành cụ thể. Có hệ thống một vận đơn chỉ có một kiện; có hệ thống cho phép một vận đơn có nhiều kiện. Không dùng giả định của hệ thống này cho hệ thống khác.

Trong tình huống xuyên suốt bài học, một đơn hàng có một vận đơn gồm hai kiện; cước vận chuyển tính riêng từng kiện, còn phí COD tính một lần trên tổng tiền thực thu đã được xác nhận của vận đơn. Đây là lựa chọn của thỏa thuận minh họa, không phải quy tắc mặc định của ngành.

### 1.2. Mỗi khoản tiền phải có một phạm vi tính rõ ràng

Ví dụ, phụ phí vùng xa có thể tính theo kiện, theo vận đơn hoặc theo chuyến. Nếu biểu giá chỉ ghi “15.000 đồng vùng xa” thì chưa đủ để triển khai. BA phải làm rõ ít nhất:

1. Khoản thu áp dụng cho đối tượng nào?
2. Điều kiện nào làm phát sinh khoản thu?
3. Tối đa bao nhiêu lần cho cùng đối tượng?
4. Căn cứ nào xác nhận điều kiện đã xảy ra?
5. Khi dữ kiện bị sửa hoặc dịch vụ không được thực hiện thì điều chỉnh thế nào?

Một lượt quét tại kho, một lần trung chuyển và một lần giao lại không tự biến thành ba chặng thu tiền. Nếu hợp đồng tính cước trọn tuyến từ điểm nhận đến điểm giao thì các thao tác trung gian nằm trong tuyến đó, trừ phần được thỏa thuận riêng.

## 2. Đọc thỏa thuận như một bộ quy tắc có thể kiểm chứng

Không chỉ lấy bảng giá tiền. Một bộ quy tắc đủ để vận hành cần có các thành phần sau:

| Thành phần | Câu hỏi cần chốt | Hệ quả khi bỏ trống |
|---|---|---|
| Đối tượng áp dụng | Khách hàng, tài khoản thanh toán, nhóm hàng nào? | Áp nhầm giá bán lẻ cho khách có hợp đồng hoặc ngược lại |
| Hiệu lực | Từ thời điểm nào, múi giờ nào, có ngày kết thúc không? | Cùng một kiện được tính theo hai phiên bản |
| Mốc chọn giá | Lúc xác nhận báo giá, nhận hàng hay mốc khác? | Thay giá khi hàng đã ở giữa hành trình |
| Tuyến và vùng | Vùng đi, vùng đến, danh mục địa chỉ, vùng xa | Chọn giá theo tên tỉnh nhưng bỏ sót ngoại lệ địa bàn |
| Cấp dịch vụ | Tiêu chuẩn, nhanh, hẹn giờ; tuyến nào được hỗ trợ? | Bán dịch vụ không thể vận hành tại điểm đến |
| Quy tắc khối lượng | Cân thực, thể tích, hệ số quy đổi, bước làm tròn | Sai tiền dù cùng một số đo |
| Phụ phí | Điều kiện, mức tiền, cơ sở tính phần trăm, phạm vi thu | Phụ phí chồng lên nhau hoặc thu không có căn cứ |
| Ưu đãi | Giảm trên khoản nào, trước hay sau phụ phí, có cộng dồn không? | Giảm cả tiền thu hộ hoặc giảm lặp |
| Hoàn, hủy, giao lại | Điều kiện thu, hoàn, miễn, ai chịu trách nhiệm? | Tự thu thêm khi phát sinh ngoại lệ |
| Làm tròn và tiền tệ | Làm tròn ở khoản nào, đến đơn vị nào? | Tổng chi tiết khác tổng phải trả |
| Chứng từ | Bằng chứng nhận hàng, cân đo, giao hàng, bảng kê COD | Không thể giải thích hoặc giải quyết tranh chấp |

Nếu thiếu quy tắc quyết định số tiền, kết quả phải là “chờ bổ sung thỏa thuận” hoặc “chờ duyệt”, không phải tự chọn phương án tạo doanh thu cao hơn. Địa chỉ chưa xác định vùng cũng không được tự rơi vào vùng rẻ nhất hay đắt nhất.

### Ba lớp số tiền cần tách

- **Báo giá dự kiến:** tính từ địa chỉ, loại hàng và số đo được khai báo. Cần nêu giả định, hiệu lực và trường hợp được điều chỉnh.
- **Cước được xác nhận:** dựa trên dữ kiện đã được kiểm tra tại mốc thỏa thuận. Chênh lệch với báo giá phải giải thích được bằng thay đổi dữ kiện hoặc điều khoản.
- **Khoản đã ghi nhận thanh toán, hóa đơn hoặc đối soát:** là hồ sơ tài chính có liên kết đến kết quả tính cước. Không xóa hoặc sửa ngầm khi có tranh chấp; dùng quy trình điều chỉnh được phép và lưu vết.

## 3. Từ địa chỉ đến vùng cước

Vùng cước là phân loại thương mại của mạng lưới vận chuyển, không nhất thiết trùng với khoảng cách đường thẳng hoặc ranh giới hành chính. Một địa bàn có thể thuộc vùng cước thông thường nhưng đồng thời có cờ “vùng xa” để áp phụ phí riêng.

Luồng xác định vùng nên diễn ra như sau:

```mermaid
flowchart TD
    A["Địa chỉ nhận và giao đã chuẩn hóa"] --> B["Tra mã địa bàn theo danh mục có phiên bản"]
    B --> C{"Ánh xạ duy nhất vùng đi và vùng đến?"}
    C -->|Không| D["Chờ xác minh địa chỉ, chưa chốt cước"]
    C -->|Có| E{"Tuyến hỗ trợ cấp dịch vụ đã chọn?"}
    E -->|Không| F["Chờ chấp thuận phương án dịch vụ khác"]
    E -->|Có| G["Chốt vùng cước và cờ phụ phí theo thỏa thuận"]
    G --> H["Tính từng dòng phí theo số đo đã xác nhận"]
    H --> I["Lưu phiên bản, căn cứ và kết quả để đối soát"]
```

Cần lưu mã địa bàn đã dùng, phiên bản danh mục và kết quả phân vùng, thay vì chỉ lưu chuỗi “liên vùng”. Khi danh mục thay đổi, người đối soát vẫn phải biết vì sao một vận đơn cũ nhận mức giá đó.

Những điểm dễ nhầm:

- Kho trung chuyển đi qua không tự thay thế vùng đi ban đầu của một dịch vụ trọn tuyến.
- Đổi địa chỉ nhận hàng sau khi đã chốt cước là một yêu cầu thay đổi, không chỉ là sửa văn bản. Cần xác định khả năng phục vụ và quy tắc tính phần chênh lệch.
- Nếu địa chỉ có hai kết quả phân vùng, cần xử lý xung đột trước khi chốt tiền; không để nhân viên tự chọn tùy ý.
- Địa bàn có đổi tên vẫn cần đối chiếu bằng mã hoặc ánh xạ được phê duyệt, không tìm gần đúng rồi âm thầm áp phí.

## 4. Từ loại hàng và cấp dịch vụ đến dòng giá phù hợp

### 4.1. Phân loại hàng theo tác động vận hành

Trong phạm vi hàng hóa thông thường, loại hàng có thể ảnh hưởng đến đóng gói, xếp dỡ và bàn giao. Ví dụ, hàng dễ vỡ cần xử lý riêng; kiện cồng kềnh có thể chiếm nhiều chỗ dù nhẹ. Cần phân biệt:

- **Dữ kiện vật lý:** kích thước, khối lượng, tình trạng đóng gói.
- **Phân loại dịch vụ:** dễ vỡ, cần đóng gói bổ sung hoặc xử lý riêng theo danh mục đã duyệt.
- **Khoản thu:** chỉ xuất hiện nếu phân loại đó có điều khoản giá phù hợp và điều kiện thực hiện được đáp ứng.

Nhân viên gắn nhãn “dễ vỡ” để bảo vệ hàng không có nghĩa mọi hợp đồng đều được thu phí dễ vỡ. Ngược lại, khách đã mua dịch vụ đóng gói bổ sung thì cần bằng chứng dịch vụ được cung cấp theo thỏa thuận, không chỉ một nhãn trên ứng dụng.

### 4.2. Cấp dịch vụ là lựa chọn được xác nhận, không phải suy từ kết quả

Một kiện giao sớm hơn dự kiến không được tự đổi từ tiêu chuẩn sang nhanh để thu thêm tiền. Một kiện bị chậm cũng không tự chuyển về mức giá khác, trừ khi có điều khoản giảm phí hoặc bồi hoàn tương ứng.

Khi nâng cấp hoặc đổi dịch vụ giữa hành trình, cần ghi lại người yêu cầu, thời điểm chấp thuận, giá trị chênh lệch và phạm vi áp dụng. Nếu tuyến không hỗ trợ cấp dịch vụ đã chọn, phải phản hồi để chọn phương án khác; không dùng bảng giá của một vùng khác để lấp chỗ trống.

## 5. Tính khối lượng và cước nền

Một quy tắc thường gặp trong biểu giá là lấy giá trị lớn hơn giữa khối lượng thực và khối lượng thể tích. Chỉ áp dụng khi chính thỏa thuận đang dùng quy định như vậy.

Với thỏa thuận minh họa:

```text
Khối lượng thể tích (kg) = dài (cm) × rộng (cm) × cao (cm) / 5.000
Khối lượng đối chiếu = max(khối lượng thực, khối lượng thể tích)
Khối lượng tính cước = làm tròn lên khối lượng đối chiếu theo bước 0,5 kg

B = cước cho 2 kg đầu
    + ceil(max(0, khối lượng tính cước − 2) / 0,5) × giá mỗi 0,5 kg tiếp theo
```

Trong đó `B` là cước nền, gồm phần 2 kg đầu và phần vượt khối lượng. `ceil` nghĩa là làm tròn lên thành số nguyên. Không làm tròn khối lượng thể tích xuống trước khi so sánh. Không cộng kích thước của nhiều kiện rồi quy đổi thành một kiện lớn nếu thỏa thuận tính riêng từng kiện.

Cần kiểm tra đơn vị đầu vào. Kích thước được nhập bằng milimét nhưng xử lý như xentimét có thể làm sai khối lượng thể tích rất lớn. Giá trị thiếu, bằng không hoặc âm phải bị chặn để kiểm tra, không thay bằng số không để tiếp tục tính tiền.

Bằng chứng cân đo nên gắn với mã kiện, thời điểm, trạm thực hiện, nguồn số đo và người hoặc thiết bị xác nhận. Khi kho sau đo lại khác kho đầu, đó là một dữ kiện cần xác minh; không tự cộng thêm một lần cước đầy đủ.

## 6. Bộ biểu giá minh họa có đủ điều kiện áp dụng

### 6.1. Phạm vi của thỏa thuận

Dùng hợp đồng học tập `HD-LOG-01`, phiên bản giá `BG-03`:

- Tiền tệ: VND. Các phép tính là trước thuế; phần thuế không thuộc bài tập này và không được hiểu là được miễn thuế.
- Hiệu lực minh họa: từ 00:00 ngày 01/06/2026 đến trước 00:00 ngày 01/07/2026, múi giờ Việt Nam.
- Mốc chọn phiên bản: thời điểm kho xác nhận tiếp nhận thực tế từng kiện. Kiện chỉ mới tạo nhãn chưa làm phát sinh cước vận chuyển.
- Mọi kiện trong ví dụ xuất phát từ vùng đi `O`. Danh mục `DV-03` ánh xạ địa chỉ đến một trong ba vùng `Z1`, `Z2`, `Z3`; cờ vùng xa nằm trong cùng danh mục. Đây là mã nội bộ giả định, không phải cách chia vùng của một hãng cụ thể.
- Cước nền tính theo kiện; khối lượng và công thức áp dụng như mục 5.
- Không có chiết khấu, phí giao lại thông thường hoặc dịch vụ bổ sung ngoài các khoản ghi rõ dưới đây.
- Bên gửi trả toàn bộ cước và phí COD; bên nhận chỉ trả tiền hàng COD đã xác nhận. Khi đối soát, hợp đồng cho phép trừ các khoản phải trả hợp lệ từ tiền COD trước khi chuyển cho bên gửi.

### 6.2. Bảng cước nền từ vùng đi O

| Vùng đến | Tiêu chuẩn: 2 kg đầu | Tiêu chuẩn: mỗi 0,5 kg tiếp | Nhanh: 2 kg đầu | Nhanh: mỗi 0,5 kg tiếp |
|---|---:|---:|---:|---:|
| Z1 | 28.000 | 5.000 | 38.000 | 7.000 |
| Z2 | 40.000 | 7.000 | 55.000 | 10.000 |
| Z3 | 55.000 | 9.000 | 75.000 | 13.000 |

Ranh giới 2 kg được bao gồm trong mức đầu. Với tiêu chuẩn Z2, 2,00 kg có cước nền 40.000 đồng; 2,01 kg được làm tròn thành 2,5 kg và có cước nền 47.000 đồng. Đây là hai trường hợp kiểm thử khác nhau.

### 6.3. Bảng phụ phí và phí thu hộ

| Khoản | Điều kiện | Cách tính và phạm vi |
|---|---|---|
| Phụ phí nhiên liệu F | Có cước nền vận chuyển đã được xác nhận | 8% của B, tính riêng từng kiện; không tính trên các phụ phí khác |
| Phụ phí vùng xa R | Địa chỉ đến có cờ vùng xa trong DV-03 | 15.000 đồng/kiện, tối đa một lần cho dịch vụ vận chuyển đi của kiện |
| Phí xử lý dễ vỡ H | Dịch vụ xử lý dễ vỡ đã được bên gửi chấp thuận và kho xác nhận tiếp nhận thực hiện | 10.000 đồng/kiện, tối đa một lần |
| Phụ phí quá khổ X | Cạnh lớn nhất trên 60 cm hoặc tổng ba cạnh trên 120 cm | 20.000 đồng/kiện, tối đa một lần dù thỏa cả hai điều kiện |
| Phí COD Q | Có tiền hàng thực thu đã xác nhận | Một lần/vận đơn, bằng số lớn hơn giữa 5.000 đồng và 1% tổng COD thực thu; bằng 0 nếu không có tiền thu hộ |

Quy tắc kết hợp của bảng này cho phép cộng đồng thời R, H, X nếu mỗi điều kiện đều đúng. Khối lượng thể tích và phụ phí quá khổ cũng có thể cùng áp dụng vì thỏa thuận đã quy định hai khoản cho hai đặc điểm khác nhau. Không được mang cách cộng này sang hợp đồng khác nếu chưa được chấp thuận.

Mọi khoản phần trăm làm tròn đến đồng theo quy tắc nửa đơn vị làm tròn lên. F làm tròn trên từng kiện; Q làm tròn trên tổng thực thu của vận đơn. Tổng được tạo từ các dòng đã làm tròn, không tính lại phần trăm trên tổng toàn đơn. Công thức cước vận chuyển một kiện là:

```text
Cước kiện C = B + F + R + H + X
Cước vận chuyển vận đơn = tổng C của các kiện thuộc phạm vi tính phí
Tổng phí vận đơn trước thuế = tổng C + Q
```

Phí COD là tiền trả cho dịch vụ thu hộ. Tiền hàng COD là tiền thu hộ để đối soát với bên gửi. Không cộng tiền hàng vào doanh thu cước và không lấy tổng cước làm cơ sở tính 1% COD.

## 7. Sản phẩm mẫu: tính đủ và đối soát một vận đơn có hai kiện

### 7.1. Dữ kiện đầu vào

Đơn hàng `DH-100` tạo vận đơn `VD-100`, gồm `K-101` và `K-102`. Hai kiện được kho xác nhận tiếp nhận lúc 09:00 ngày 10/06/2026. Vận đơn chọn dịch vụ tiêu chuẩn, đi từ O đến Z2, địa chỉ có cờ vùng xa trong DV-03. Cả hai kiện đều thuộc BG-03.

| Dữ kiện | K-101 | K-102 |
|---|---:|---:|
| Khối lượng thực | 3,1 kg | 1,4 kg |
| Kích thước ngoài bao bì | 35 × 30 × 20 cm | 25 × 20 × 20 cm |
| Xử lý dễ vỡ | Đã chấp thuận và xác nhận | Không |
| COD được phép thu khi giao kiện | 700.000 đồng | 500.000 đồng |

Tổng COD dự kiến của vận đơn là 1.200.000 đồng. Trong ví dụ, giao từng phần đã được bên gửi cho phép; mỗi kiện có danh sách hàng và mức COD riêng được xác nhận trước khi ra giao. Không tự chia tiền COD theo khối lượng hay số lượng kiện nếu không có phân bổ được phép.

### 7.2. Tính K-101

- Khối lượng thể tích: `35 × 30 × 20 / 5.000 = 4,2 kg`.
- So sánh với khối lượng thực: `max(3,1; 4,2) = 4,2 kg`.
- Khối lượng tính cước sau làm tròn lên: `4,5 kg`.
- Phần vượt 2 kg đầu: `4,5 − 2 = 2,5 kg`, tương đương 5 bước 0,5 kg.
- Cước nền B: `40.000 + 5 × 7.000 = 75.000 đồng`.
- Nhiên liệu F: `8% × 75.000 = 6.000 đồng`.
- Vùng xa R: `15.000 đồng`.
- Dễ vỡ H: `10.000 đồng`.
- Quá khổ X: `0 đồng`, vì cạnh lớn nhất 35 cm và tổng ba cạnh 85 cm.

**Cước K-101: 75.000 + 6.000 + 15.000 + 10.000 = 106.000 đồng.**

### 7.3. Tính K-102

- Khối lượng thể tích: `25 × 20 × 20 / 5.000 = 2 kg`.
- Khối lượng tính cước: `max(1,4; 2) = 2 kg`, không có bước vượt.
- Cước nền B: `40.000 đồng`.
- Nhiên liệu F: `3.200 đồng`.
- Vùng xa R: `15.000 đồng`.
- H và X đều bằng `0 đồng`; tổng ba cạnh là 65 cm, cạnh lớn nhất là 25 cm.

**Cước K-102: 40.000 + 3.200 + 15.000 = 58.200 đồng.**

### 7.4. Chốt khi hai kiện đã giao và đối soát đủ tiền

Hai kiện giao thành công, tổng COD thực thu được xác nhận là 1.200.000 đồng:

| Khoản | Số tiền |
|---|---:|
| Tổng cước vận chuyển | 106.000 + 58.200 = 164.200 |
| Phí COD | max(5.000; 1% × 1.200.000) = 12.000 |
| Tổng phí trước thuế của bài tập | 176.200 |
| Tiền hàng đã thu hộ | 1.200.000 |
| Tiền chuyển bên gửi trong mô hình bài tập | 1.200.000 − 176.200 = 1.023.800 |

Số tiền chuyển bên gửi chỉ có ý nghĩa dưới giả định hợp đồng cho phép khấu trừ các phí trên và không có khoản thuế, điều chỉnh hay nghĩa vụ khác được đưa vào bài tập. Trong hồ sơ thực tế phải trình bày riêng các khoản đó nếu có; không coi con số minh họa này là số thực chuyển ngoài thực tế.

Không tính Q thành 7.000 đồng cho K-101 rồi cộng thêm 5.000 đồng cho K-102 chỉ vì tình cờ cho tổng bằng 12.000 đồng. Quy tắc đúng là tính trên phạm vi vận đơn. Sự trùng hợp số học có thể che lỗi và sẽ sai ở các vận đơn có tiền thu nhỏ hơn.

### 7.5. Phiếu đầu ra hoàn chỉnh và quy tắc chuyển bước

Phiếu sau tổng hợp kết quả cần bàn giao cho kho, giao nhận và đối soát. Các tham chiếu bằng chứng là yêu cầu liên kết hồ sơ được phép truy cập, không phải yêu cầu sao chép thông tin người nhận ra mọi báo cáo.

| Phạm vi | Dòng phí trước thuế | Điều kiện và bằng chứng | Trạng thái đầu ra |
|---|---|---|---|
| K-101 | B 75.000; F 6.000; R 15.000; H 10.000; X 0; C 106.000 đồng | Tiếp nhận 10/06/2026; số đo đã xác nhận; BG-03, DV-03; chấp thuận xử lý dễ vỡ | Cước đi đã xác nhận, không lặp khi quét lại |
| K-102 | B 40.000; F 3.200; R 15.000; H 0; X 0; C 58.200 đồng | Tiếp nhận 10/06/2026; số đo đã xác nhận; BG-03, DV-03 | Cước đi đã xác nhận |
| VD-100 | Tổng C 164.200; Q 12.000; tổng phí 176.200 đồng | Hai kiện có bằng chứng giao; COD thực thu 700.000 + 500.000 đồng được xác nhận; bảng kê tiền nộp khớp | Giao đủ; thu đủ; đối soát không chênh lệch |
| Thanh toán bên gửi | COD 1.200.000 trừ phí 176.200 = 1.023.800 đồng | Điều khoản khấu trừ của HD-LOG-01; kỳ chuyển tiền theo thỏa thuận; không có khoản khác trong bài tập | Đủ căn cứ lập lệnh chuyển theo kỳ, chưa tự đồng nghĩa tiền đã chuyển |

Các quy tắc nghiệm thu đầu-cuối của phiếu:

1. **Tiếp nhận:** Với hai kiện có dữ kiện mục 7.1 và sự kiện tiếp nhận hợp lệ, khi xác nhận cước, phải tạo đúng hai kết quả C như trên và lưu phiên bản BG-03/DV-03.
2. **Giao và thu:** Với COD từng kiện đã được phân bổ hợp lệ, khi có bằng chứng giao và xác nhận tiền thực thu, phải cộng vào tổng thực thu của vận đơn một lần cho mỗi nghiệp vụ thu có thật.
3. **Đối soát:** Với cả hai kiện giao đủ và tiền nộp khớp, khi tính phí COD, phải có tổng Q bằng 12.000 đồng và tổng phí bằng 176.200 đồng; lệnh chuyển theo giả định bài tập là 1.023.800 đồng.
4. **Ngoại lệ:** Nếu chỉ K-101 giao và thu 700.000 đồng, vận đơn chỉ ở trạng thái giao một phần và Q mục tiêu tạm là 7.000 đồng. Khi bằng chứng đó được gửi lại, không tăng Q; khi K-102 giao đủ sau đó, chỉ tăng Q thêm 5.000 đồng nếu đã ghi nhận 7.000 đồng trước đó.

### 7.6. Vì sao thiết kế phiếu như vậy?

- **Tách dòng theo kiện và theo vận đơn:** B/F/R/H/X dựa trên từng kiện còn Q dựa trên tổng thực thu của vận đơn. Gắn đúng phạm vi tránh áp mức phí COD tối thiểu hai lần.
- **Đóng băng phiên bản, không đóng băng sai sót:** Lưu BG-03/DV-03 giúp tính lại cước cũ; sai số đo vẫn được sửa qua hồ sơ điều chỉnh có căn cứ, không ghi đè lịch sử.
- **Tách tiến độ hàng khỏi tiến độ tiền:** Bằng chứng giao đủ không thay cho bảng kê nộp đủ. Kho và đối soát có thể cùng thấy một vận đơn giao xong nhưng còn khoản cần xác minh.
- **Chỉ ghi phần chênh lệch khi điều chỉnh:** Giao thêm kiện làm thay đổi Q mục tiêu, không làm mất khoản đã ghi ở kỳ trước. Mỗi bút toán điều chỉnh phải liên kết đến khoản gốc để không thu trùng.

## 8. Giao một phần và các sự kiện bất thường ảnh hưởng đến cước thế nào?

### 8.1. Giao một phần không phải một vận đơn mới

Giả sử K-101 đã được giao và xác nhận thu 700.000 đồng; K-102 chưa giao. Trạng thái cần phản ánh riêng:

- K-101: giao thành công, có bằng chứng giao và tiền thực thu.
- K-102: đang chờ giao tiếp, chưa có COD thực thu.
- VD-100: giao một phần, không phải giao thành công toàn bộ.
- DH-100: tình trạng hoàn tất thương mại phải xét đủ các kiện và quy tắc của bên bán, không suy chỉ từ một ảnh ký nhận.

Theo BG-03, cước vận chuyển hai kiện đã phát sinh tại tiếp nhận thực tế, nên tổng cước đi vẫn là 164.200 đồng. Phí COD được tính tạm trên phần đã thu là 7.000 đồng nhưng chưa được trình bày như số cuối cùng của toàn vận đơn. Khi K-102 giao tiếp và tổng thực thu đạt 1.200.000 đồng, phí COD mục tiêu là 12.000 đồng.

Nếu đã ghi nhận 7.000 đồng phí COD ở kỳ trước thì kỳ sau chỉ điều chỉnh tăng 5.000 đồng để đưa tổng về 12.000 đồng, không ghi thêm cả 12.000 đồng. Lịch chuyển tiền theo kỳ vẫn phải theo thỏa thuận; “chưa giao hết” không tự có nghĩa được giữ hoặc được chuyển toàn bộ tiền đã thu.

Nếu K-102 chuyển hoàn thay vì giao tiếp, không dùng bảng cước đi để tự tạo phí hoàn. Phải có điều khoản hoàn xác định phạm vi, cơ sở tính và điều kiện thu. Khi chưa có, khoản hoàn ở trạng thái chờ xác định, không mặc định bằng 0 và cũng không mặc định bằng cước đi.

### 8.2. Quét trùng và đồng bộ lại khi mất kết nối

Một kiện có thể được quét nhận hai lần, hoặc cùng một bằng chứng giao được gửi lại sau khi ứng dụng kết nối trở lại. Cần nhận diện đây là cùng sự kiện nghiệp vụ từ mã kiện, loại sự kiện, nguồn, mã sự kiện và bằng chứng liên quan.

- Bản gửi lặp giữ dấu vết kỹ thuật cần thiết nhưng không tạo thêm dòng cước, COD hay lần giao.
- Một sự kiện mới có thật, chẳng hạn lần giao khác, phải được phân biệt với bản gửi lại. Tuy nhiên, lần giao mới cũng không tự có phí mới nếu hợp đồng không quy định.
- Nếu ứng dụng đã thu 500.000 đồng khi ngoại tuyến, bản đồng bộ không được hiểu là thu thêm 500.000 đồng lần nữa.

Tác động công nghệ ở đây là tránh thu tiền hai lần và giúp nhân viên giải trình khi đồng bộ, không phải yêu cầu chọn một công nghệ lưu trữ cụ thể.

### 8.3. Cập nhật sai thứ tự

Bằng chứng giao có thể đến hệ thống trước nhật ký bàn giao ra tuyến do một thiết bị mất kết nối. Cần giữ cả thời điểm sự kiện thực tế, thời điểm hệ thống tiếp nhận và nguồn ghi nhận. Không lấy “bản đến sau” làm sự thật duy nhất.

Khi thiếu mắt xích bàn giao, hồ sơ có thể ở trạng thái “có bằng chứng giao, chờ xác minh chuỗi bàn giao”. Không tự hạ kiện đã có bằng chứng giao về “đang trung chuyển” chỉ vì một quét mã cũ được gửi muộn. Cũng không tự xác nhận COD đã nộp chỉ vì trạng thái kiện là giao thành công.

Mốc tiếp nhận thực tế dùng chọn giá chỉ được khôi phục hoặc điều chỉnh từ chứng cứ được phép xác minh. Nếu sự kiện muộn đưa kiện qua ranh giới hiệu lực biểu giá, cần quy tắc xử lý ngoại lệ và người duyệt; không đổi sang phiên bản rẻ hơn hoặc đắt hơn một cách âm thầm.

### 8.4. Lệch tiền thu hộ

Trong một nhánh ngoại lệ độc lập, nếu bên giao báo thu 500.000 đồng của K-102 nhưng bảng kê tiền nộp chỉ xác nhận 480.000 đồng, tồn tại chênh lệch 20.000 đồng. Không được gọi khoản này là phụ phí hoặc tự trừ thêm vào tiền của người gửi.

Cần đối chiếu ít nhất ba lớp:

1. COD được phép thu khi giao, kể cả thay đổi đã được chấp thuận.
2. Tiền thực tế người nhận đã trả theo bằng chứng thu tiền hoặc giao dịch hợp lệ.
3. Tiền đã nộp và được bên đối soát xác nhận.

Nếu người nhận đã trả đủ 500.000 đồng nhưng nhân viên chỉ nộp 480.000 đồng, đây là thiếu tiền nộp cần xử lý trách nhiệm, không phải doanh số COD hợp lệ tự giảm. Nếu có bằng chứng chỉ thu 480.000 đồng, phải xác minh quyền giảm số tiền hoặc lỗi thu thiếu. Chưa xác minh thì không chốt bình thường phí COD và số tiền chuyển bên gửi dựa trên một giá trị tự chọn. Phần không tranh chấp chỉ được đối soát riêng nếu thỏa thuận cho phép.

## 9. Hồ sơ cần giữ để giải thích từng đồng cước

Không cần lưu toàn bộ thông tin cá nhân vào mọi bảng đối soát. Cần liên kết đủ thông tin theo quyền truy cập để tìm được căn cứ của khoản tiền.

| Nhóm hồ sơ | Nội dung tối thiểu cần truy vết |
|---|---|
| Nhận dạng | Mã đơn hàng, vận đơn, kiện và lần giao có liên quan |
| Thỏa thuận | Mã hợp đồng, phiên bản giá, phiên bản vùng, quy tắc phụ phí và mốc hiệu lực |
| Dữ kiện đầu vào | Mã địa bàn, vùng, cấp dịch vụ, số đo, loại hàng, bằng chứng chấp thuận dịch vụ bổ sung |
| Kết quả từng dòng | Khoản thu, đối tượng chịu phí, số lượng tính, đơn giá hoặc tỷ lệ, cơ sở tính, số tiền trước và sau làm tròn |
| Sự kiện vận hành | Tiếp nhận, cân đo, bàn giao, ra tuyến, giao, hoàn; thời điểm thực tế và thời điểm ghi nhận |
| Thu hộ và tiền nộp | COD được phép thu, thực thu, đã nộp, mã bảng kê và chênh lệch chưa xử lý |
| Điều chỉnh | Khoản gốc, lý do, chứng cứ, người đề nghị, người duyệt, số tăng hoặc giảm |

Một phiếu tính cước tốt có thể trình bày: “K-101, Z2, tiêu chuẩn, 4,5 kg; 40.000 đồng cho 2 kg đầu, 5 bước × 7.000 đồng; nhiên liệu 8% của 75.000 đồng; vùng xa theo DV-03; dễ vỡ theo xác nhận tiếp nhận”. Chỉ ghi “cước 106.000 đồng” là chưa đủ để trả lời khiếu nại.

### Điều chỉnh số đo sau khi đã chốt

Giả sử có khiếu nại rằng chiều cao K-101 được nhập sai. BA cần làm rõ quy trình đo lại, chứng cứ được chấp nhận, thẩm quyền duyệt và ảnh hưởng đến các khoản liên quan. Nếu số đo đúng làm thay đổi khối lượng tính cước thì phải tính lại cả B và F, không chỉ B. R và H giữ nguyên nếu điều kiện của chúng không đổi; X được kiểm tra lại theo kích thước đúng.

Hồ sơ điều chỉnh phải chỉ ra chênh lệch so với khoản gốc. Không tạo một vận đơn mới để che việc sửa tiền, không xóa số đo cũ và không sửa bằng chứng giao hàng để khớp số tiền mong muốn.

## 10. Các quyết định nghiệp vụ cần chốt trước triển khai

Dưới đây là những câu hỏi cụ thể để làm việc với điều hành kho, giao nhận và đối soát, không phải danh sách kỹ thuật chung:

- Chốt vùng theo địa chỉ lúc đặt hàng hay địa chỉ thực giao? Đổi địa chỉ cần ai chấp thuận khoản chênh lệch?
- Kho nào có quyền xác nhận cân đo? Khi hai trạm đo khác nhau, dữ kiện nào được dùng tạm và ai giải quyết?
- Phiên bản giá chọn theo từng kiện hay toàn vận đơn? Hai kiện nhận qua ngày hiệu lực mới xử lý ra sao?
- Giao một phần có được phép không, phân bổ COD theo kiện dựa trên chứng từ nào và ai được đổi?
- Phí COD tính trên tiền được yêu cầu, tiền thực thu hay tiền đã nộp? Phạm vi tối thiểu là mỗi kiện, vận đơn hay kỳ đối soát?
- Giao lại, lưu kho, đổi địa chỉ hoặc chuyển hoàn có điều khoản riêng chưa? Một nguyên nhân do đơn vị vận chuyển gây ra có được thu không?
- Khoản phần trăm tính trước hay sau giảm giá? Những phụ phí nào loại trừ nhau, những khoản nào được cộng?
- Khi thiếu quét mã nhưng có bằng chứng giao, bước xác minh nào cho phép tiếp tục đối soát? Phần nào phải giữ ở trạng thái chờ?
- Khi có tranh chấp một kiện, có được thanh toán phần còn lại của vận đơn không?

Kết quả mong đợi là một bảng quyết định có điều kiện, kết quả tiền, phạm vi tính, bằng chứng và người chịu trách nhiệm. Một yêu cầu kiểu “tính theo hợp đồng hiện hành” không đủ vì có thể có nhiều hợp đồng và nhiều phiên bản cùng tồn tại.

## 11. Tiêu chí nghiệm thu theo kết quả vận hành

Các tiêu chí sau áp dụng riêng cho BG-03 và tình huống minh họa:

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| Chỉ tạo nhãn K-101, chưa có tiếp nhận thực tế | Chỉ có báo giá dự kiến; chưa ghi nhận cước vận chuyển phải thu |
| VD-100 được nhận với dữ kiện mục 7 | Hai dòng cước kiện lần lượt 106.000 và 58.200 đồng; lưu BG-03 và DV-03 |
| K-102 có khối lượng tính cước đúng 2 kg | B bằng 40.000 đồng; không tính bước vượt |
| Một kiện tiêu chuẩn Z2 có khối lượng đối chiếu 2,01 kg | Làm tròn lên 2,5 kg, B bằng 47.000 đồng trước phụ phí |
| Cạnh lớn nhất đúng 60 cm và tổng đúng 120 cm | X bằng 0; điều kiện của BG-03 là “trên”, không phải “từ” |
| Một kiện vừa có cạnh trên 60 cm vừa có tổng trên 120 cm | X bằng 20.000 đồng, không phải 40.000 đồng |
| Quét tiếp nhận K-101 lặp cùng sự kiện | Không tăng số kiện tính cước; cước đi vẫn 106.000 đồng cho K-101 |
| Cùng bằng chứng giao K-102 được gửi hai lần sau mất mạng | Không tăng COD thêm 500.000 đồng và không sinh thêm phí COD |
| Chỉ K-101 giao thành công, thu được xác nhận 700.000 đồng | VD-100 ở trạng thái giao một phần; Q mục tiêu tạm là 7.000 đồng, không chốt toàn vận đơn đã thu đủ |
| Sau đó K-102 giao, thu đủ và xác nhận tổng 1.200.000 đồng | Q cuối là 12.000 đồng; nếu đã ghi 7.000 đồng thì điều chỉnh tăng 5.000 đồng |
| Sự kiện trung chuyển cũ đến sau bằng chứng giao | Không ghi lùi trạng thái giao một cách tự động; giữ liên kết để xác minh chuỗi bàn giao |
| Địa chỉ chưa ánh xạ được vùng hoặc không có giá dịch vụ | Không tạo cước xác nhận bằng 0 hay lấy vùng khác thay thế; đưa vào hàng chờ xử lý |
| Có thông báo thu 500.000 đồng nhưng bảng kê chỉ xác nhận 480.000 đồng | Hiện chênh lệch 20.000 đồng và trạng thái chờ xác minh; không tự ghi thành phụ phí |
| Đổi mức 8% trong phiên bản giá có hiệu lực về sau | Không tự thay đổi cước cũ đã chốt theo BG-03; thay đổi hồi tố phải qua quy trình điều chỉnh được phép |

Khi kiểm thử, không chỉ nhìn tổng tiền trên màn hình. Cần đối chiếu các dòng phí, số lần ghi nhận, tham chiếu sự kiện và số tiền trong bảng kê. Tổng đúng do hai lỗi bù trừ cho nhau vẫn là kết quả sai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy vùng của kho trung chuyển cuối làm vùng đi để tra giá trọn tuyến | Nhầm tuyến vận hành với phạm vi thương mại; kiện cùng điểm gửi bị đổi giá khi đổi đường trung chuyển | Lưu vùng đi gốc O và vùng đến theo DV-03. Sai: đổi tuyến kho thì tự đổi vùng cước → Đúng: chỉ đổi cước khi điều khoản hoặc yêu cầu thay đổi được duyệt cho phép |
| Cộng khối lượng thực của hai kiện rồi tính một cước chung | Bỏ qua phạm vi tính theo kiện và khối lượng thể tích; mất khả năng giải thích từng kiện | Tính thể tích, so sánh và làm tròn riêng từng kiện, sau đó cộng C. Với VD-100 giữ C lần lượt 106.000 và 58.200 đồng |
| Thu phí dễ vỡ chỉ vì nhân viên dán nhãn, hoặc nâng lên dịch vụ nhanh vì giao sớm | Đồng nhất cách bảo vệ hàng hay kết quả giao với dịch vụ khách đã chấp thuận; phát sinh thu ngoài thỏa thuận | Kiểm tra chấp thuận dịch vụ và bằng chứng thực hiện. Thiếu một điều kiện thu H thì chưa xác nhận H; giao sớm không đổi dịch vụ đã chọn |
| Tính X hai lần khi vừa vượt cạnh lớn nhất vừa vượt tổng ba cạnh | Hiểu hai điều kiện thay thế thành hai dòng thu; thu quá 20.000 đồng/kiện trong BG-03 | Dùng điều kiện “hoặc” và giới hạn một X/kiện; đúng 60 cm và tổng đúng 120 cm vẫn không phát sinh X |
| Tính F trên B + R + H + X hoặc áp mức tối thiểu Q riêng cho từng kiện | Không tách cơ sở phần trăm và phạm vi phí; tổng có thể đúng ngẫu nhiên nhưng dòng phí sai | F chỉ bằng 8% B của từng kiện; Q tính một lần trên tổng COD thực thu vận đơn. Lập ca hai kiện có tổng COD 250.000 đồng để thấy Q chỉ là 5.000 đồng |
| Mỗi bản đồng bộ bằng chứng giao tạo thêm COD hoặc thêm lần giao | Không phân biệt bản gửi lại với nghiệp vụ mới; thu hộ và phí bị nhân đôi sau mất mạng | Đối chiếu mã sự kiện, nguồn, kiện và bằng chứng; lưu dấu nhận lặp nhưng không tăng tiền hoặc số lần giao cho cùng nghiệp vụ |
| Chọn bảng giá theo ngày hệ thống nhận sự kiện và sửa thẳng cước cũ | Nhầm thời điểm thực tế với thời điểm đồng bộ; bản gửi muộn qua kỳ đổi giá làm sai nghĩa vụ tiền | Chọn phiên bản theo mốc tiếp nhận thực tế có chứng cứ; giữ cả hai thời điểm. Thay đổi đã chốt phải qua hồ sơ điều chỉnh có duyệt |
| Ghi thiếu tiền nộp thành phụ phí hoặc tự giảm COD đã thu | Trộn tiền hàng, phí và trách nhiệm nộp tiền; người gửi chịu khoản thiếu không rõ căn cứ | Tách được phép thu / thực thu / đã nộp. Với báo thu 500.000 và nộp 480.000 đồng, ghi chênh 20.000 đồng chờ xác minh, không tạo phí mới |

## Bài thực hành

Bốn bài độc lập, không cộng dồn vận đơn hoặc nhánh ngoại lệ. Dùng đúng BG-03, DV-03 và cơ chế bên gửi trả phí của mục 6; chỉ xét số tiền trước thuế trong mô hình bài học, không có chiết khấu hay khoản thu khác.

### Bài 1 — Chốt bậc khối lượng

Vận đơn `VD-210` có một kiện, tiêu chuẩn từ O đến Z2, không vùng xa, không xử lý dễ vỡ. Kho nhận thực tế ngày 12/06/2026; khối lượng thực 2,01 kg, kích thước 20 × 20 × 20 cm. Không có tiền hàng COD.

**Đầu ra:** Lập một dòng giải trình gồm khối lượng thể tích, khối lượng tính cước, số bước vượt, B/F/R/H/X/C và Q. Chỉ rõ vì sao không dùng mức cước 2 kg đầu làm toàn bộ B.

### Bài 2 — Quy đổi thể tích và ngưỡng quá khổ

Dùng đúng BG-03, độc lập với VD-100. Vận đơn `VD-200` chỉ có một kiện, dịch vụ nhanh, đi O đến Z1, không thuộc vùng xa. Khối lượng thực 1,8 kg; kích thước 60 × 40 × 25 cm. Không mua dịch vụ xử lý dễ vỡ. Kiện đã được nhận trong thời gian hiệu lực, giao thành công và xác nhận COD thực thu 300.000 đồng. Bên gửi trả phí, áp dụng cơ chế khấu trừ của bài tập; không có khoản thu khác.

**Đầu ra:** Trả lời đủ năm ý:

1. Khối lượng tính cước là bao nhiêu?
2. Có phụ phí quá khổ dù cạnh lớn nhất không trên 60 cm không?
3. Cước nền, nhiên liệu, tổng cước kiện và phí COD lần lượt là bao nhiêu?
4. Trong mô hình trước thuế của bài tập, bên gửi được chuyển bao nhiêu?
5. Nếu bằng chứng giao được đồng bộ lại ba lần, kết quả tiền có đổi không?

### Bài 3 — Giao một phần và phí COD tối thiểu

Vận đơn `VD-310` có hai kiện `K-311`, `K-312`, đều được nhận ngày 15/06/2026, tiêu chuẩn từ O đến Z1, không vùng xa, không dịch vụ dễ vỡ. Mỗi kiện nặng thực 1 kg, kích thước 20 × 20 × 10 cm. Bên gửi cho phép giao từng phần và xác nhận COD riêng K-311 là 100.000 đồng, K-312 là 150.000 đồng. Lần đầu chỉ K-311 giao thành công, thu đủ và tiền nộp đã xác nhận khớp. Phí Q 5.000 đồng đã được ghi nhận ở kỳ này. Sau mất kết nối, cùng bằng chứng giao/thu K-311 gửi lại hai lần. Sau đó K-312 giao thành công và xác nhận thu, nộp đủ 150.000 đồng.

**Đầu ra:** Lập bảng ba mốc “giao kiện đầu / nhận bản lặp / giao kiện sau” với trạng thái vận đơn, tổng COD thực thu, Q mục tiêu và phần Q ghi thêm. Tính tổng cước đi của hai kiện và tổng phí cuối cùng; không suy lịch chuyển tiền từ tiến độ giao hàng.

### Bài 4 — Sự kiện muộn và thiếu tiền nộp

Vận đơn `VD-410` có một kiện tiêu chuẩn từ O đến Z3, có cờ vùng xa, không dễ vỡ; nặng thực 2 kg và kích thước 20 × 20 × 20 cm. Hồ sơ tiếp nhận thực tế 09:00 ngày 29/06/2026 đã được người có quyền xác minh, nhưng bản đồng bộ chỉ đến ngày 01/07/2026. Bằng chứng giao hợp lệ ngày 30/06 đến hệ thống trước nhật ký bàn giao ra tuyến; nhật ký muộn ghi thời điểm thực tế trước lúc giao. COD được phép thu là 600.000 đồng; báo cáo thu và bằng chứng người nhận trả đều ghi 600.000 đồng, nhưng bảng kê mới xác nhận tiền nộp 580.000 đồng. Chênh lệch chưa được xử lý trách nhiệm. Không có thỏa thuận tự chuyển khoản thiếu thành phí.

**Đầu ra:** (a) Chọn phiên bản giá và tính B/F/R/H/X/C; (b) lập dòng chênh lệch tiền, chỉ rõ khoản nào chưa được chốt và Q mục tiêu nếu xác minh thu đủ; (c) viết bốn tiêu chí Given–When–Then cho chọn giá, sự kiện sai thứ tự, gửi lại bằng chứng và xử lý thiếu tiền nộp. Không đưa ra lệnh chuyển tiền cuối cùng khi đối soát còn tranh chấp.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** Thể tích quy đổi `20 × 20 × 20 / 5.000 = 1,6 kg`; đối chiếu với thực tế 2,01 kg rồi làm tròn lên 2,5 kg. Có một bước vượt 0,5 kg nên B = 40.000 + 7.000 = 47.000 đồng; F = 3.760 đồng; R/H/X = 0; C = 50.760 đồng; Q = 0. Mức 2 kg đầu không phủ 2,01 kg vì bước làm tròn lên đã đưa khối lượng tính cước sang bậc tiếp theo.

**Bài 2.**

1. Khối lượng thể tích là `60 × 40 × 25 / 5.000 = 12 kg`; lớn hơn 1,8 kg, nên khối lượng tính cước là 12 kg.
2. Tổng ba cạnh là 125 cm, trên 120 cm, nên X bằng 20.000 đồng dù cạnh lớn nhất chỉ bằng 60 cm. Chỉ cần một trong hai điều kiện quá khổ đúng.
3. Phần vượt 2 kg là 10 kg, tương đương 20 bước 0,5 kg. Với nhanh Z1, B = `38.000 + 20 × 7.000 = 178.000 đồng`; F = `8% × 178.000 = 14.240 đồng`; R/H = 0. C = `178.000 + 14.240 + 20.000 = 212.240 đồng`. Q = `max(5.000; 1% × 300.000) = 5.000 đồng` vì phần trăm thấp hơn mức tối thiểu.
4. Tổng phí trước thuế là 217.240 đồng; tiền chuyển bên gửi theo giả định bài tập là `300.000 − 217.240 = 82.760 đồng`.
5. Gửi lại cùng bằng chứng không đổi tiền thực thu, không đổi số lần giao thực tế và không tạo thêm phí, vì đó không phải nghiệp vụ giao/thu mới.

**Bài 3.** Mỗi kiện có thể tích quy đổi 0,8 kg, khối lượng tính cước 1 kg; B = 28.000, F = 2.240, R/H/X = 0, C = 30.240 đồng. Tổng C = 60.480 đồng đã phát sinh theo mốc tiếp nhận, không chờ giao đủ mới tính kiện sau.

| Mốc | Trạng thái VD-310 | Tổng COD thực thu | Q mục tiêu | Q ghi thêm ở mốc này |
|---|---|---:|---:|---:|
| Giao K-311 | Giao một phần | 100.000 | Tạm 5.000 | 5.000 |
| Hai bản gửi lại cùng nghiệp vụ | Vẫn giao một phần | 100.000 | Tạm 5.000 | 0 |
| Giao K-312, xác nhận thu/nộp đủ | Giao đủ | 250.000 | Cuối cùng 5.000 | 0 |

Q cuối vẫn là 5.000 đồng vì 1% của 250.000 chỉ là 2.500 đồng. Không áp mức tối thiểu lần hai cho K-312. Tổng phí cuối = 60.480 + 5.000 = 65.480 đồng; không suy thời điểm chuyển tiền từ bảng mốc này.

**Bài 4.** Dùng BG-03 vì mốc tiếp nhận thực tế đã được xác minh nằm trong hiệu lực; ngày nhận bản đồng bộ không thay mốc chọn giá. Thể tích 1,6 kg, khối lượng tính cước 2 kg; B = 55.000, F = 4.400, R = 15.000, H/X = 0, C = 74.400 đồng. COD được phép thu và bằng chứng trả đều là 600.000 đồng, tiền nộp 580.000 đồng, thiếu nộp 20.000 đồng. Q mục tiêu là 6.000 đồng nếu kết luận xác minh xác nhận thực thu đủ; không lấy 580.000 làm thực thu chỉ để khớp tiền nộp. Chưa chốt đối soát, Q cuối và số tiền chuyển như hồ sơ bình thường khi khoản chênh chưa được xử lý; không tạo thêm phụ phí 20.000 đồng.

- **Chọn giá:** Given mốc nhận 29/06 đã được xác minh; When đồng bộ ngày 01/07; Then lưu BG-03, C = 74.400 đồng và cả hai thời điểm, không tự dùng giá kỳ mới.
- **Sai thứ tự:** Given đã có bằng chứng giao hợp lệ nhưng thiếu nhật ký ra tuyến; When nhật ký cũ tới muộn; Then không tự hạ về đang ra tuyến, đối chiếu liên kết bàn giao và chỉ đóng việc xác minh chuỗi sau khi người có quyền xác nhận khớp.
- **Bản gửi lại:** Given bằng chứng thu 600.000 đã được ghi nhận; When nhận lại cùng mã sự kiện/nguồn và bằng chứng; Then tổng thực thu vẫn 600.000 và không tạo Q lần hai.
- **Thiếu tiền nộp:** Given bằng chứng thu 600.000 và bảng kê nộp 580.000; When chạy đối soát; Then hiện thiếu nộp 20.000, chuyển xử lý trách nhiệm, không đổi COD hoặc phí để che lệch và không phát lệnh chuyển cuối cùng khi còn tranh chấp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai lượt quét nhận cùng một kiện không mặc nhiên tạo hai dòng cước đi?
2. Khối lượng thể tích và phụ phí quá khổ có loại trừ nhau trong BG-03 không? Có thể áp quy tắc này cho mọi hợp đồng không?
3. Tiền hàng COD khác phí COD ở bản chất và phạm vi ghi nhận như thế nào?
4. Khi sự kiện đến sau thời điểm đổi biểu giá, yếu tố nào quyết định phiên bản phải dùng? Cần làm gì nếu mốc thực tế chưa có chứng cứ?
5. Một kiện trong vận đơn hai kiện đã giao có đủ để đánh dấu cả vận đơn thu đủ tiền không? Vì sao cần tách trạng thái hàng và tiền?
6. Địa chỉ chưa ánh xạ được vùng thì cho cước xác nhận bằng 0 để tiếp tục có an toàn không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. **Không có hai nghĩa vụ vận chuyển mới.** Lượt quét có thể là gửi lại hoặc thao tác lặp của cùng sự kiện. Phải kiểm tra sự kiện và phạm vi thu; bản lặp chỉ thêm dấu vết cần thiết, không nhân cước.
2. **Có thể đồng thời áp dụng trong BG-03.** Khối lượng thể tích ảnh hưởng B còn X là khoản xử lý quá khổ theo điều kiện riêng; thỏa thuận minh họa cho phép cộng. Hợp đồng khác phải có quy tắc kết hợp của chính nó, không suy từ ví dụ này.
3. **Tiền COD là tiền hàng thu hộ cho bên gửi; Q là khoản trả cho dịch vụ thu hộ.** Trong BG-03, Q tính một lần trên tổng thực thu xác nhận của vận đơn, không cộng tiền hàng vào doanh thu cước và không áp tối thiểu riêng cho mỗi kiện.
4. **Dùng mốc chọn giá đã thỏa thuận, ở đây là tiếp nhận thực tế từng kiện.** Thời điểm bản đồng bộ đến không thay mốc đó. Nếu chứng cứ không đủ, chờ xác minh hoặc duyệt ngoại lệ; không tự chọn ngày có lợi cho một bên.
5. **Chưa đủ.** Kiện còn lại có thể chưa giao, chưa thu hoặc có tranh chấp; tiền đã thu cũng có thể chưa nộp khớp. Theo dõi từng kiện và từng lớp tiền giúp tránh đóng vận đơn hoặc thanh toán sai.
6. **Không.** Số 0 biến dữ kiện thiếu thành một mức giá đã xác nhận. Cần giữ trạng thái chờ xác minh vùng hoặc phương án dịch vụ, nêu rõ phần báo giá chưa chốt để kho và giao nhận không hiểu nhầm.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng phí chỉ rõ phạm vi theo kiện, vận đơn hay kỳ; phân biệt được DH, K, VD và lần giao.
- [ ] Mốc chọn giá, múi giờ, BG-03 và DV-03 được lưu cùng kết quả; có ca sự kiện nhận muộn qua ranh giới hiệu lực.
- [ ] Địa chỉ chỉ cho kết quả xác nhận khi ánh xạ vùng duy nhất và tuyến hỗ trợ dịch vụ; trường hợp thiếu hoặc xung đột vào hàng chờ.
- [ ] Cân đo có đơn vị, mã kiện và chứng cứ xác nhận; chặn số đo thiếu, bằng không hoặc âm trước khi tính.
- [ ] Khối lượng được so sánh rồi làm tròn theo từng kiện; kiểm thử đúng 2 kg và 2,01 kg cho kết quả B khác nhau.
- [ ] Các dòng R/H/X có điều kiện và bằng chứng; X không thu hai lần khi đồng thời vượt cả hai ngưỡng, và không thu tại đúng ngưỡng.
- [ ] F chỉ tính trên B, Q tính đúng tổng thực thu vận đơn; các dòng phần trăm được làm tròn đúng cấp trước khi cộng tổng.
- [ ] Giao một phần giữ riêng tiến độ từng kiện và COD đã phân bổ; phần Q ghi thêm bằng Q mục tiêu trừ Q đã ghi, không ghi lại toàn bộ.
- [ ] Gửi lặp quét nhận hoặc bằng chứng giao sau mất mạng không tăng số kiện, số lần giao, tổng COD hay số lần thu phí.
- [ ] Nhật ký đến sai thứ tự giữ cả thời điểm thực tế/tiếp nhận, không tự lùi trạng thái và có bước xác minh bàn giao thiếu.
- [ ] Bảng kê đối chiếu riêng được phép thu, thực thu và đã nộp; chênh lệch được nêu rõ, không che bằng phụ phí hoặc tự giảm COD.
- [ ] Điều chỉnh liên kết khoản gốc, chứng cứ và người duyệt; hồ sơ chỉ dùng dữ liệu được phép truy cập, không sao chép thông tin người nhận không cần thiết.

## Kết luận

Tính cước logistics không kết thúc ở việc tra đúng một ô trong bảng giá. Một kết quả có thể nghiệm thu phải nối được thỏa thuận, dữ kiện vật lý, vùng phục vụ, cấp dịch vụ, sự kiện vận hành và từng dòng tiền. BA cần giữ riêng trạng thái hàng hóa và trạng thái tiền, đồng thời bảo đảm mọi khoản phụ phí có điều kiện đã được chấp thuận và bằng chứng tương ứng. Nhờ vậy, giao một phần hay đồng bộ chậm không trở thành thu trùng, và chênh lệch COD được xử lý đúng trách nhiệm thay vì bị che trong tổng cước.

## Tài liệu tham khảo

Các nguồn chính thức sau dùng để tìm tài liệu dịch vụ và đối chiếu cấu trúc quy tắc, không xác nhận giá thương mại hiện hành và không thay thế hợp đồng được phê duyệt. Toàn bộ hệ số, vùng và số tiền BG-03 trong bài vẫn là giả định học tập. Với tài liệu thay đổi theo thị trường và kỳ hiệu lực, bắt đầu từ trang chính thức và chọn đúng thị trường, dịch vụ, phiên bản trước khi sử dụng.

1. [DHL Express Việt Nam — MyDHL+](https://mydhl.express.dhl/vn/vi/home.html).
   Tra cứu hướng dẫn dịch vụ, biểu giá và phụ phí để lập danh sách điều kiện áp dụng, mốc hiệu lực và phạm vi từng khoản thu cần xác nhận.
2. [FedEx Việt Nam — Trang thông tin chính thức](https://www.fedex.com/vi-vn/home.html).
   Tra cứu mục giá cước, phụ phí và hướng dẫn khối lượng quy đổi; dùng để đặt câu hỏi về cơ sở tính, đơn vị đo và các ngoại lệ của dịch vụ cụ thể.
3. [UPS Việt Nam — Trang thông tin chính thức](https://www.ups.com/vn/vi/home).
   Tra cứu hướng dẫn dịch vụ và giá cước theo thị trường để đối chiếu vùng phục vụ, cấp dịch vụ và điều kiện phụ phí, không trộn quy tắc giữa các hãng.
4. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/).
   Tham khảo mô hình sự kiện truy vết khi xác định chứng cứ nhận, bàn giao và giao hàng làm căn cứ kiểm tra cước; chuẩn sự kiện không tự quy định mức phí hoặc quyền thu tiền.
