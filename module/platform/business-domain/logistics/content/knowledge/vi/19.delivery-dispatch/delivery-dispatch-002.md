# Phân tuyến giao theo địa chỉ, tải xe và khung giờ người nhận

> **Trọng tâm bài học:** Kiểm chứng một phương án phân tuyến theo địa chỉ thực tế, tải từng chặng và thời điểm hoàn tất bàn giao, thay vì chỉ chọn đường đi ngắn. **Nguyên tắc cốt lõi:** Chỉ phát hành tuyến đáp ứng mọi ràng buộc bắt buộc; kế hoạch không thay thế nhật ký bàn giao theo kiện, bằng chứng giao hàng hoặc đối soát COD.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, điểm dừng, lần giao và phiên bản tuyến khi xác định phạm vi phân công.
- Xác định dữ liệu địa chỉ, khung giờ, tải xe và trạng thái sẵn sàng cần đủ trước khi phát hành tuyến.
- Tính tải khối lượng, thể tích theo từng chặng và lịch đến, chờ, phục vụ, về kho cho một phương án cụ thể.
- Kiểm chứng tính khả thi, chỉ ra ràng buộc bị vi phạm và phân biệt phương án khả thi với phương án tối ưu.
- Thiết kế quy tắc nghiệm thu khi giao một phần, quét trùng, cập nhật sai thứ tự, mất kết nối hoặc chênh lệch COD.


Một tuyến giao không chỉ là danh sách địa chỉ được sắp xếp theo khoảng cách. Đó là một cam kết vận hành: những kiện nào được đưa lên phương tiện nào, giao tại đâu, trong khoảng thời gian nào, ai giữ trách nhiệm và xử lý thế nào khi thực tế khác kế hoạch.

Trong nghiệp vụ logistics, tuyến ngắn nhất chưa chắc là tuyến thực hiện được. Xe có thể đủ tải trọng nhưng thiếu chỗ xếp; địa chỉ ở gần nhưng nằm sau cổng chỉ mở vào buổi chiều; người nhận có mặt lúc 9 giờ nhưng một tuyến đã được xếp đến lúc 11 giờ. Người phân tích nghiệp vụ cần biến các điều kiện này thành dữ liệu, quy tắc lập tuyến và tiêu chí kiểm tra có thể đối chiếu với nhật ký giao nhận.

Bài học tập trung vào hàng hóa thông thường, từ lúc kho chuẩn bị giao đến lúc chốt kết quả tuyến. Các con số trong tình huống đều là dữ liệu minh họa, không phải định mức chung cho phương tiện hay cam kết của một đơn vị vận chuyển.

## 1. Đơn vị nào được phân tuyến?

Cần tách các đối tượng trước khi xác định tải và thứ tự giao.

| Đối tượng | Ý nghĩa trong phân tuyến | Không nên suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại của người gửi hoặc người mua | Một đơn luôn bằng một kiện hoặc một điểm dừng |
| Kiện hàng | Đơn vị vật lý có mã nhận diện, khối lượng, kích thước và lịch sử bàn giao | Đổi tuyến của một kiện đồng nghĩa đổi toàn bộ đơn |
| Vận đơn | Hồ sơ vận chuyển, liên kết hàng hóa với người gửi, người nhận, dịch vụ và nghĩa vụ liên quan | Một mã vận đơn chỉ có một lần giao trong suốt vòng đời |
| Điểm dừng | Nơi phương tiện thực hiện một hoặc nhiều công việc giao nhận | Hai địa chỉ cùng tọa độ chắc chắn có thể gộp thành một lần bàn giao |
| Lần giao | Một lần thực hiện công việc giao cho phạm vi kiện xác định, có kết quả và bằng chứng riêng | Giao lại chỉ là sửa thời gian của lần giao cũ |
| Tuyến giao | Tập công việc, thứ tự điểm dừng, phương tiện, nhân sự và phiên bản kế hoạch | Một tuyến đã lập là bằng chứng hàng đã lên xe |

Ví dụ, một đơn có ba kiện cùng vận đơn. Hai kiện đã về kho giao, kiện còn lại chưa tới. Nếu dịch vụ cho phép giao tách, tuyến hôm nay có thể chỉ mang hai kiện. Nếu dịch vụ bắt buộc giao đủ bộ thì cả công việc phải chờ đủ hàng. Quy tắc này phải được xác định trước khi hệ thống tự động gom điểm.

Đơn vị kiểm soát vật lý nên đi đến mã kiện. Việc tối ưu có thể dùng công việc giao hoặc nhóm điểm dừng, nhưng kết quả phải truy ngược được về danh sách kiện. Một kiện không được đồng thời là hàng giao đang hoạt động trên hai tuyến đã phát hành.

### Gộp điểm khác với gộp nghĩa vụ

Hai vận đơn giao tại cùng một tòa nhà có thể dùng chung điểm đỗ xe, nhưng vẫn có:

- Hai người nhận hoặc hai quầy tiếp nhận khác nhau.
- Hai bộ bằng chứng giao hàng khác nhau.
- Hai khoản COD cần đối chiếu riêng.
- Hai khung giờ hoặc điều kiện ký nhận không giống nhau.

Có thể tiết kiệm thời gian di chuyển bằng một điểm dừng chung, nhưng thời gian phục vụ phải gồm các việc thực sự phải làm. Không được gộp biên nhận hay cộng tiền rồi mất khả năng truy vết từng vận đơn.

## 2. Dữ liệu đầu vào phải mô tả được thực tế giao hàng

Một địa chỉ có chữ và một số cân nặng chưa đủ để lập tuyến đáng tin cậy.

| Nhóm dữ liệu | Thuộc tính cần làm rõ | Hậu quả nếu thiếu hoặc sai |
|---|---|---|
| Nơi giao | Địa chỉ gốc, địa chỉ chuẩn hóa, vị trí cổng giao thực tế, chất lượng định vị, chỉ dẫn tiếp cận | Đi nhầm cổng, sai khu vực, thời gian dự kiến quá lạc quan |
| Người nhận | Đầu mối nhận, điểm liên hệ, yêu cầu báo trước, nơi được phép bàn giao | Đến đúng nơi nhưng không bàn giao được |
| Khung giờ | Ngày, giờ bắt đầu và kết thúc, múi giờ, nguồn xác nhận, mức bắt buộc, thời điểm xác nhận | Hiểu nhầm giờ mong muốn thành cam kết cứng |
| Hàng giao | Mã kiện, khối lượng thực, thể tích hoặc kích thước, số lượng, khả năng xếp chồng, điều kiện giao đủ bộ | Đủ tải trên bảng tính nhưng không xếp được lên xe |
| Trạng thái sẵn sàng | Kiện đã có ở kho nào, đã kiểm đếm chưa, sớm nhất lúc nào có thể bốc | Phân tuyến cho hàng chưa đến hoặc đang chờ xử lý |
| Phương tiện | Tải sử dụng cho phép, không gian chứa hàng hữu dụng, kích thước cửa, khu vực có thể tiếp cận, giờ sẵn sàng | Phải sang tải hoặc quay lại kho ngoài kế hoạch |
| Nhân sự | Ca làm, quyền thực hiện loại công việc, thời gian nghỉ và điểm kết thúc ca | Tuyến không thể hoàn tất trong nguồn lực đã phân |
| Công việc tại điểm | Thời gian đỗ, đi bộ, chờ tiếp nhận, kiểm hàng, ký nhận, thu tiền | Tính thiếu thời gian dù dự báo đường đi đúng |
| Thu hộ | Số tiền và phương thức phải thu, chính sách giao một phần, hạn mức trách nhiệm nếu có | Giao đúng hàng nhưng sai nghĩa vụ tiền hoặc thiếu chứng từ |

### Ba mức địa chỉ cần phân biệt

1. **Địa chỉ gốc:** nội dung nhận từ khách hàng, được giữ để truy vết.
2. **Địa chỉ đã chuẩn hóa:** đã tách và kiểm tra các thành phần phục vụ chia khu vực.
3. **Điểm tiếp cận giao hàng:** cổng, bến nhận hoặc vị trí thực tế phương tiện có thể tới và nhân viên có thể bàn giao.

Một tọa độ trên bản đồ không tự chứng minh địa chỉ chính xác. Cần phân biệt kết quả định vị tin cậy với vị trí phỏng đoán theo tâm phường hoặc tâm đường. Trường hợp chưa rõ địa chỉ phải vào danh sách cần xác minh, không âm thầm nhận một thời gian giao chính xác đến từng phút.

Giữ cả địa chỉ gốc, phiên bản chuẩn hóa và lý do sửa. Nếu người nhận đổi điểm giao sau khi tuyến đã phát hành, đó là một thay đổi kế hoạch cần đánh giá lại, không chỉ là thay chuỗi địa chỉ hiển thị cho tài xế.

## 3. Tách ràng buộc bắt buộc khỏi mục tiêu cải thiện

### Ràng buộc bắt buộc

Đây là điều kiện không được vi phạm trong một kế hoạch được công nhận là khả thi, chẳng hạn:

- Không vượt tải trọng và không gian chứa hàng sử dụng cho phép.
- Phương tiện đi được vào khu vực và đến được điểm bàn giao trong thời gian được phép.
- Hàng đã sẵn sàng tại điểm xuất phát trước khi bốc và khởi hành.
- Mỗi kiện có một phân công giao đang có hiệu lực tại một thời điểm.
- Hoàn tất công việc trong khung giờ đã được cam kết là bắt buộc.
- Tôn trọng điều kiện giao đủ bộ, người được ký nhận và nghĩa vụ thu hộ đã xác định.
- Đủ thời gian quay về hoặc kết thúc tại điểm được chỉ định trong ca làm.

Một yêu cầu không thể đồng thời đáp ứng các điều kiện trên phải được báo là chưa phân được hoặc cần xử lý ngoại lệ. Không gọi một tuyến quá tải là “đã tối ưu” chỉ vì tuyến đó có tổng quãng đường nhỏ.

### Mục tiêu có thể đánh đổi

Sau khi thỏa điều kiện bắt buộc, đơn vị có thể ưu tiên:

- Giảm thời gian hoặc quãng đường di chuyển.
- Giảm chờ ở điểm nhận và giảm nguy cơ trễ.
- Cân bằng khối lượng công việc giữa người giao, không chỉ cân bằng số điểm.
- Hạn chế thay đổi tuyến đã giao cho tài xế.
- Giảm chi phí vận hành trong mức chất lượng dịch vụ được chấp nhận.

Ví dụ, khung giờ “mong nhận trước trưa” chưa được xác nhận có thể là ưu tiên mềm. Khung giờ nhận hàng của kho khách “chỉ nhận 09:00–10:00” có thể là điều kiện cứng. Không được tự đổi điều kiện cứng thành mềm để ép hệ thống tìm ra một phương án.

Khi hai điều kiện cứng xung đột, kết quả đúng có thể là không có tuyến khả thi với nguồn lực hiện tại. Hệ thống cần chỉ ra nguyên nhân, như thiếu xe phù hợp, hàng sẵn sàng quá muộn hoặc cửa sổ nhận quá hẹp, để điều phối viên xử lý.

## 4. Tải xe phải tính theo từng chặng

### Hai kiểm tra cơ bản nhưng độc lập

Với công việc chỉ giao hàng, tại lúc xuất phát:

```text
Tổng khối lượng thực của các kiện trên xe ≤ tải sử dụng cho phép
Tổng thể tích xếp hàng dự kiến ≤ thể tích chứa hàng hữu dụng
```

Tải sử dụng cho phép phải được xác định theo phương tiện và chính sách vận hành đang áp dụng, không mặc định bằng một con số do tài xế nhập. Thể tích hữu dụng không nhất thiết bằng thể tích hình học toàn bộ khoang hàng.

Khối lượng tính cước không thay thế khối lượng thực để kiểm tra tải vật lý. Tương tự, phép cộng thể tích chỉ là bước lọc đầu: kiện dài, cửa xe nhỏ, yêu cầu không chồng hàng hoặc thứ tự dỡ có thể khiến phương án không xếp được dù tổng thể tích chưa vượt ngưỡng.

### Công thức theo chặng

Nếu tuyến có nhận thêm hàng, thu hồi bao bì hoặc mang hàng giao không thành công về kho, cần theo dõi tải sau từng điểm:

```text
Tải sau điểm i
= tải trước điểm i
- hàng đã thực sự bàn giao tại điểm i
+ hàng đã thực sự nhận thêm tại điểm i
```

Áp dụng riêng cho khối lượng và không gian chứa hàng. Hàng bị từ chối không được trừ khỏi tải chỉ vì xe đã ghé điểm giao. Hàng vẫn trên xe tiếp tục chiếm chỗ và thuộc trách nhiệm người đang giữ.

Đối với tuyến chỉ giao, không nhận thêm, tải vật lý thường lớn nhất khi xuất kho. Tuy vậy vẫn phải dự trù hàng không giao được khi quyết định nhận thêm công việc giữa đường. Không dùng tải “sau khi dự kiến giao hết” làm chỗ trống chắc chắn.

### Thứ tự chất hàng phải hỗ trợ thứ tự giao

Nếu điểm giao đầu nằm sâu trong khoang xe, thời gian tìm và dỡ kiện tăng lên. Kế hoạch tuyến nên chuyển được thành hướng dẫn chất hàng, đồng thời kho được quyền báo không thể xếp như dự kiến. Sau khi thay đổi nhiều điểm dừng, cần kiểm tra tác động đến việc lấy hàng, không chỉ cập nhật đường đi trên màn hình.

## 5. Khung giờ người nhận và thời gian phục vụ

Trước khi thiết kế quy tắc, phải thống nhất ý nghĩa của khung giờ:

- Xe đến cổng trước giờ đóng có được tính đúng hẹn không?
- Hay bắt đầu phục vụ phải nằm trong khung giờ?
- Hay toàn bộ việc kiểm, ký, thu tiền phải hoàn tất trước giờ kết thúc?

Ba cách hiểu tạo ra ba kết quả khác nhau. Trong bài này, mọi khung giờ minh họa đều yêu cầu **hoàn tất bàn giao không muộn hơn giờ kết thúc**. Xe tới sớm được chờ nhưng không được tự coi là đã giao.

Với điểm giao `i`, có thể tính kế hoạch như sau:

```text
Đến_i = Rời_điểm_trước + thời_gian_di_chuyển
Bắt_đầu_i = max(Đến_i, Giờ_mở_i)
Hoàn_tất_i = Bắt_đầu_i + thời_gian_phục_vụ_i

Điểm i đáp ứng khung giờ khi Hoàn_tất_i ≤ Giờ_đóng_i.
```

Thời gian di chuyển có thể phụ thuộc giờ rời điểm trước. Thời gian phục vụ cần phản ánh số kiện, thủ tục tiếp nhận và việc thu tiền, không mặc định mỗi điểm đều mất cùng số phút.

Lịch tuyến cũng phải tính:

- Thời gian kiểm hàng và bốc xe trước khi khởi hành.
- Chờ hàng sẵn sàng nếu kho chưa bàn giao xong.
- Thời gian nghỉ bắt buộc hoặc đã được phân trong ca.
- Chặng từ điểm giao cuối về nơi kết thúc tuyến.
- Phần dự phòng vận hành theo chính sách, tách khỏi thời gian phục vụ để dễ giải thích.

ETA là dự kiến đến điểm, không phải kết quả giao. Nếu phương án có chờ trước cửa, nên thể hiện riêng giờ đến dự kiến và khoảng bắt đầu phục vụ dự kiến. Không gửi một ETA tới sớm khiến người nhận hiểu nhầm phải sẵn sàng trước khung giờ đã xác nhận.

## 6. Quy trình lập và phát hành tuyến

```mermaid
flowchart TD
    A[Chọn các công việc giao đủ điều kiện] --> B[Kiểm tra địa chỉ và khung giờ]
    B --> C[Ghép phương tiện và kiểm tải]
    C --> D[Sắp thứ tự điểm và tính lịch]
    D --> E{Thỏa mọi ràng buộc bắt buộc?}
    E -- Không --> F[Giữ công việc chưa phân và nêu lý do]
    F --> G[Điều phối xử lý nguồn lực hoặc điều kiện giao]
    G --> C
    E -- Có --> H[Kiểm tra vận hành và phát hành phiên bản tuyến]
    H --> I[Kho quét bàn giao thực tế theo kiện]
    I --> J{Khớp hàng và điều kiện xuất phát?}
    J -- Không --> K[Giữ xuất phát hoặc phát hành điều chỉnh]
    K --> H
    J -- Có --> L[Khởi hành và theo dõi thực hiện]
```

### Bước 1: Chọn hàng đủ điều kiện

Lọc theo kho thực tế, ngày giao, dịch vụ, tình trạng xử lý và thời điểm sẵn sàng. Không đưa kiện đang thất lạc, bị giữ hoặc đã bàn giao thành công vào một công việc giao mới chỉ vì vận đơn còn xuất hiện trong danh sách đơn.

### Bước 2: Gom khu vực và điểm dừng

Gom theo khả năng tiếp cận thực tế, không chỉ theo khoảng cách đường thẳng. Hai địa chỉ gần nhau có thể nằm hai bên tuyến đường khó qua lại hoặc dùng hai cổng khác nhau. Ngược lại, một khu công nghiệp có thể cho phép dùng chung điểm dừng nhưng vẫn phải làm nhiều lần giao riêng.

### Bước 3: Ghép phương tiện và xây lịch

Kiểm tra tải, kích thước, ca làm và khả năng vào điểm. Sau đó tính cả chờ và phục vụ khi xếp thứ tự. Một cách làm nghiệp vụ dễ giải thích là xem trước những điểm có khung giờ hẹp, rồi chèn các điểm linh hoạt vào giữa; đây chỉ là cách xây phương án ban đầu, không bảo đảm tối ưu toàn cục.

### Bước 4: Kiểm tra và phát hành

Điều phối viên cần thấy ít nhất: các kiện, điểm dừng, thứ tự, giờ đến và hoàn tất dự kiến, tải xuất phát, cảnh báo, công việc chưa phân và lý do. Một thay đổi thủ công phải được kiểm tra lại các ràng buộc, không được bỏ qua bước kiểm tải vì người sửa có quyền điều phối.

Phiên bản tuyến đã phát hành cần lưu được người phê duyệt, thời điểm, giả định lịch và phạm vi công việc. Tài xế và kho phải biết phiên bản nào đang có hiệu lực.

### Bước 5: Đối chiếu bàn giao trước xuất phát

Danh sách dự kiến có mười kiện không chứng minh mười kiện đã lên xe. Nhật ký quét phải giúp kiểm tra thiếu, thừa, sai xe và quét lặp. Kiện thừa phải được xử lý trước khi nhận thêm vào tuyến, vì nó có thể làm vượt tải hoặc không đúng người giữ trách nhiệm.

## 7. Sản phẩm mẫu: gần nhau chưa đủ để chung một xe

### 7.1. Dữ kiện

Kho K đã hoàn tất chuẩn bị hàng trước 08:00. Có sáu điểm giao độc lập A–F. Mỗi điểm trong ví dụ có một đơn hàng và một vận đơn riêng; quan hệ một-một này chỉ là giả định của tình huống. Toàn bộ mười kiện đều đã sẵn sàng tại K.

Hai phương tiện sẵn sàng khởi hành lúc 08:00:

| Phương tiện | Tải khối lượng sử dụng cho phép | Thể tích hữu dụng | Giờ phải về K |
|---|---:|---:|---|
| Xe V | 600 kg | 3,60 m³ | Không muộn hơn 13:00 |
| Xe M | 80 kg | 0,40 m³ | Không muộn hơn 13:00 |

Trong ví dụ, kích thước từng kiện đã được kiểm tra là phù hợp với phương tiện được chọn, các điểm đều cho phép phương tiện tương ứng tiếp cận. Không có công việc nhận thêm hàng hoặc thời gian nghỉ trong khoảng chạy tuyến dưới đây. Chỉ xét các chặng đã cung cấp, không dùng khoảng cách hoặc thời gian tự suy đoán để chứng minh tối ưu.

| Điểm | Các kiện | Khối lượng | Thể tích | Khung giờ nhận | Thời gian phục vụ |
|---|---|---:|---:|---|---:|
| A | K-A1, K-A2 | 120 kg | 0,70 m³ | 09:00–10:00 | 10 phút |
| B | K-B1, K-B2, K-B3 | 180 kg | 1,10 m³ | 09:30–11:00 | 15 phút |
| C | K-C1 | 100 kg | 0,60 m³ | 10:15–11:15 | 10 phút |
| D | K-D1, K-D2 | 150 kg | 0,90 m³ | 08:30–09:30 | 15 phút |
| E | K-E1 | 30 kg | 0,20 m³ | 08:30–09:15 | 10 phút |
| F | K-F1 | 25 kg | 0,15 m³ | 09:30–10:30 | 10 phút |
| **Tổng** | **10 kiện** | **605 kg** | **3,65 m³** | | |

Thời gian đi dùng cho việc kiểm tra các phương án:

| Chặng | Phút | Chặng | Phút |
|---|---:|---|---:|
| K → D | 25 | K → A | 35 |
| D → A | 30 | A → B | 20 |
| B → C | 25 | C → D | 45 |
| C → K | 45 | K → E | 20 |
| E → F | 35 | F → K | 30 |

Giả định các thời gian này cố định cho lượt kiểm tra. Không suy ra thời gian chiều ngược lại từ bảng nếu chưa được cung cấp.

### 7.2. Ba quyết định thiết kế cần giải thích

- **Tách hai phương tiện theo cả hai chiều tải:** E và F dùng M, còn D, A, B, C dùng V. Lựa chọn này đưa tải của từng xe vào giới hạn mà vẫn giữ nguyên nghĩa vụ giao riêng của sáu vận đơn; không dùng cân nặng tính cước để chứng minh tải vật lý.
- **Ưu tiên cửa sổ hẹp của D trước khi xếp các điểm còn lại:** D phải hoàn tất trước 09:30. Dùng giờ hoàn tất thay cho giờ đến ngăn việc công nhận một tuyến đến kịp nhưng ký nhận xong quá muộn.
- **Tách phát hành kế hoạch khỏi thực hiện bàn giao:** Danh sách tuyến là phạm vi dự kiến; chỉ nhật ký quét lên xe xác nhận hàng thực sự được giao cho người giữ. Kết quả giao và COD tiếp tục được chốt theo từng lần giao, không suy ra từ việc xe đã ghé điểm.

### 7.3. Kiểm chứng tải và lịch của sản phẩm đầu ra

**Không gom toàn bộ lên V:** tổng 605 kg vượt giới hạn 600 kg; tổng 3,65 m³ cũng vượt 3,60 m³. Hai vi phạm là độc lập. Chỉ bớt khối lượng mà chưa bớt đủ thể tích vẫn không tạo được phương án hợp lệ.

**Thứ tự A → B → C → D không đáp ứng:**

| Điểm | Giờ đến | Bắt đầu | Hoàn tất | Nhận xét |
|---|---|---|---|---|
| A | 08:35 | 09:00 | 09:10 | Chờ 25 phút |
| B | 09:30 | 09:30 | 09:45 | Trong khung giờ |
| C | 10:10 | 10:15 | 10:25 | Chờ 5 phút |
| D | 11:10 | 11:10 | 11:25 | Trễ khung 08:30–09:30 |

Tuyến này không hợp lệ dù đã sắp các điểm theo một thứ tự địa lý có vẻ thuận mắt.

**Phương án khả thi được kiểm tra:**

Xe V mang tám kiện tại D, A, B, C: 550 kg và 3,30 m³, dưới cả hai giới hạn.

| Chặng hoặc điểm | Giờ đến | Bắt đầu | Hoàn tất hoặc về kho |
|---|---|---|---|
| D | 08:25 | 08:30 | 08:45 |
| A | 09:15 | 09:15 | 09:25 |
| B | 09:45 | 09:45 | 10:00 |
| C | 10:25 | 10:25 | 10:35 |
| Về K | 11:20 | Không áp dụng | 11:20 |

Xe M mang hai kiện tại E, F: 55 kg và 0,35 m³, cũng dưới cả hai giới hạn.

| Chặng hoặc điểm | Giờ đến | Bắt đầu | Hoàn tất hoặc về kho |
|---|---|---|---|
| E | 08:20 | 08:30 | 08:40 |
| F | 09:15 | 09:30 | 09:40 |
| Về K | 10:10 | Không áp dụng | 10:10 |

Cả hai xe đáp ứng các khung giờ đã định nghĩa và về trước 13:00. Đây là một phương án khả thi đối với dữ kiện đã cho, không phải kết luận rằng đã tìm được tuyến ngắn nhất hoặc chi phí thấp nhất trong mọi phương án.

### 7.4. Hồ sơ phát hành, thực hiện và chốt tuyến

Đầu ra hoàn chỉnh của ca mẫu gồm quyết định phân tuyến dưới đây, hai bảng lịch ở trên và bộ tiêu chí nghiệm thu ở phần 11. Giả định phiên bản đầu mang nhãn v1; chỉ cho xuất phát sau khi kho xác nhận đủ từng mã kiện tương ứng.

| Hồ sơ | Tuyến V — phiên bản v1 | Tuyến M — phiên bản v1 |
|---|---|---|
| Phạm vi kiện | K-D1, K-D2, K-A1, K-A2, K-B1, K-B2, K-B3, K-C1 | K-E1, K-F1 |
| Thứ tự và lịch | K → D → A → B → C → K; khởi hành 08:00, về 11:20 | K → E → F → K; khởi hành 08:00, về 10:10 |
| Tải xuất phát | 550 kg; 3,30 m³ | 55 kg; 0,35 m³ |
| Điều kiện phát hành | Đủ dữ liệu tiếp cận, giờ nhận, xếp hàng, nhân sự và tám kiện sẵn sàng | Đủ dữ liệu tiếp cận, giờ nhận, xếp hàng, nhân sự và hai kiện sẵn sàng |
| Điều kiện cho khởi hành | Kho và người giao đối chiếu đủ tám mã kiện, đúng xe, không nhận nhầm hoặc nhân đôi quét | Kho và người giao đối chiếu đủ hai mã kiện, đúng xe, không nhận nhầm hoặc nhân đôi quét |
| Chốt tuyến bình thường | Đối chiếu tám kiện với bằng chứng từng lần giao; đối soát COD theo dữ liệu phải thu và bảng kê thực tế | Đối chiếu hai kiện với bằng chứng từng lần giao; đối soát COD theo dữ liệu phải thu và bảng kê thực tế |

**Nhánh biên tại A:** Áp dụng chính sách giao một phần và phân bổ COD nêu ở phần 8.2. Nếu chỉ K-A1 được nhận, tải V rời A phải là 330 kg, 2,00 m³; bằng chứng không bao gồm K-A2; nghĩa vụ thu cho lần giao này là 700.000 đồng. Giả sử xử lý ngoại lệ không kéo dài thời gian phục vụ đã cho, sau B và C xe V về K lúc 11:20 với K-A2, 50 kg và 0,30 m³. Nếu xử lý kéo dài, phải tính lại lịch phía sau thay vì giữ nguyên giờ về như một sự thật đã xảy ra.

Khi nhận lại K-A2 tại kho, lập bàn giao thực tế để chuyển trách nhiệm từ người giao về kho; kiện chuyển sang chờ xử lý tiếp, không tự coi đã hoàn trả cho người gửi. COD của các điểm khác chưa được cung cấp nên hồ sơ không được tự điền tổng tiền của cả tuyến. Nếu phần A thực thu đúng 700.000 đồng thì bảng kê phải nối được khoản này với lần giao và lần nộp tiền; nếu thực thu khác, giữ nguyên số phải thu và mở đối soát chênh lệch.

## 8. Khi thực tế làm thay đổi tuyến

### 8.1. Người nhận đổi giờ hoặc đổi địa chỉ

Cần lưu cả điều kiện cũ và điều kiện mới, nguồn xác nhận, thời điểm có hiệu lực và công việc bị ảnh hưởng. Nếu tuyến đã khởi hành:

1. Xác định điểm hiện tại, kiện còn trên xe và các cam kết chưa hoàn thành.
2. Tính lại những điểm phía sau, không chỉ điểm vừa đổi.
3. Nêu rõ công việc nào sẽ bị ảnh hưởng và còn phương án nào khả thi.
4. Phát hành phiên bản điều chỉnh theo thẩm quyền; xác nhận người giao đã nhận thay đổi.
5. Giữ lịch sử để phân biệt trễ do kế hoạch ban đầu với trễ sau một yêu cầu đổi giờ.

Không tự coi người nhận đã đồng ý giờ mới chỉ vì hệ thống vừa tính được một ETA mới.

### 8.2. Giao một phần tại A

Giả sử K-A1 nặng 70 kg, chiếm 0,40 m³; K-A2 nặng 50 kg, chiếm 0,30 m³. Khách chỉ nhận K-A1. Chính sách đã xác nhận cho vận đơn A cho phép giao một phần và phân bổ COD: K-A1 là 700.000 đồng, K-A2 là 500.000 đồng.

Kết quả cần ghi nhận:

- K-A1 bàn giao thành công với bằng chứng cho chính kiện này.
- K-A2 chưa bàn giao, có lý do từ chối và hướng xử lý tiếp; vẫn trên xe cho đến một lần bàn giao thực tế khác.
- Lần giao tại A có kết quả một phần, không phải toàn bộ vận đơn đã giao thành công.
- COD phải thu cho phần đã nhận là 700.000 đồng theo chính sách đã cho. Không đánh dấu 1.200.000 đồng đã thu.
- 500.000 đồng của K-A2 là khoản chưa phát sinh thu trong lần giao này, không tự biến thành thiếu quỹ của tài xế. Nghĩa vụ tiếp theo phụ thuộc cách xử lý kiện chưa giao.

Tải xe V sau D là 400 kg và 2,40 m³. Sau A, chỉ trừ K-A1 nên còn 330 kg và 2,00 m³. Nếu B và C giao đủ, xe về K vẫn mang K-A2: 50 kg và 0,30 m³. Không được xóa kiện đó khỏi tải khi đóng điểm A.

Nếu không có chính sách cho phép giao một phần hoặc chưa có quy tắc phân bổ COD, phải xin xử lý theo thẩm quyền trước khi chốt. Không tự chia COD theo tỷ lệ khối lượng hoặc số kiện. Thời gian xử lý ngoại lệ tại A cũng cần được đưa vào dự báo các điểm sau.

### 8.3. Xe gặp sự cố và phải chuyển hàng

Đổi tên tài xế trên tuyến không đủ để chuyển trách nhiệm hàng hóa. Phải có danh sách kiện bàn giao, người giao, người nhận, thời điểm, nơi bàn giao và chênh lệch nếu có. Phương tiện nhận hàng phải được kiểm tra tải và khung giờ còn lại.

Hàng và tiền thu hộ là hai phạm vi bàn giao khác nhau. Chuyển kiện sang xe khác không tự chứng minh tiền đã thu trước đó cũng được bàn giao. Bảng kê COD phải chỉ ra người tiếp tục giữ tiền và lần nộp hoặc chuyển giao tương ứng.

### 8.4. Chèn thêm một điểm giữa đường

Chỉ nhận thêm khi kiện thực sự có thể được bàn giao cho người giao và tuyến sau khi chèn vẫn khả thi. Cần tính tải tại chặng nhận thêm, thời gian quay đến nơi lấy, thời gian phục vụ mới và tác động tới người nhận đã được hẹn. Nếu không còn phương án đáp ứng, giữ công việc mới ở trạng thái chưa phân thay vì làm hỏng các cam kết đã có.

## 9. Theo dõi bằng nhật ký sự kiện thay vì chỉ nhìn trạng thái cuối

Một bảng hiện trạng “đang giao” không giải thích được kiện đã được ai giữ hoặc vì sao ETA thay đổi. Nhật ký nên đủ để nối kế hoạch với thực tế.

| Nhóm thông tin | Ví dụ và mục đích |
|---|---|
| Nhận diện | Mã sự kiện, mã kiện, vận đơn, lần giao, tuyến và phiên bản tuyến |
| Công việc | Quét lên xe, bàn giao tại điểm, giao không thành công, chuyển xe, nhận lại tại kho |
| Thời gian | Thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận được cập nhật |
| Trách nhiệm | Người thực hiện, người giữ trước và sau nếu có bàn giao, thiết bị hoặc nguồn cập nhật |
| Bằng chứng | Mã bằng chứng giao hàng, người nhận, phạm vi kiện, lý do ngoại lệ |
| Tiền | Khoản COD dự kiến, số thực thu, phương thức, tham chiếu thu và bàn giao tiền |

### Quét trùng

Một thiết bị có thể gửi lại sự kiện vì chưa nhận được phản hồi. Sự kiện có cùng định danh đã được chấp nhận không được làm tăng số kiện lên xe, nhân đôi một lần giao hoặc tăng số tiền thu.

Quét lại bằng một mã sự kiện khác vẫn có thể là thao tác lặp về mặt nghiệp vụ. Cần kiểm tra công việc, kiện, lần giao và trạng thái hiện tại. Một lần quét kiểm tra không nên tự tạo thêm một lần bàn giao. Ngược lại, không được chặn mọi sự kiện cùng mã kiện vì một kiện có thể trải qua nhiều lần giao hợp lệ.

### Cập nhật sai thứ tự

Bằng chứng giao có thể được đồng bộ trước nhật ký khởi hành do hai nguồn cập nhật khác nhau. Thứ tự nhận dữ liệu không luôn bằng thứ tự xảy ra nghiệp vụ.

Hệ thống cần giữ dữ kiện gốc, kiểm tra thời điểm và chuỗi bàn giao, rồi đối chiếu hoặc chuyển ngoại lệ. Không tự sửa thời gian để làm lịch sử trông hợp lệ. Một sự kiện “giao thất bại” đến muộn không được tự động kéo kiện đã giao thành công về trạng thái chưa giao mà không xem xét lần giao và bằng chứng liên quan.

### Mất kết nối

Người giao có thể tiếp tục công việc trong phạm vi được phép khi thiết bị không có mạng. Mỗi thao tác cần có mã nhận diện ổn định, dữ kiện thời gian và bằng chứng được giữ để gửi lại. Điều phối phải phân biệt “chưa nhận được cập nhật” với “chưa thực hiện”.

Khi điều phối muốn chuyển một kiện sang tuyến khác trong lúc người đang giữ kiện mất kết nối, không được chỉ dựa vào trạng thái cũ để giao trùng. Cần xác minh trách nhiệm hiện tại và có bàn giao thực tế nếu chuyển người giữ. Một phương án mới chưa được người giao tiếp nhận không được coi như đã thực thi.

### Lệch COD

Cần đối chiếu ít nhất ba lớp:

1. Số phải thu theo kết quả giao hợp lệ và chính sách đã xác nhận.
2. Số thực thu có bằng chứng theo từng lần giao hoặc giao dịch.
3. Số đã nộp hoặc bàn giao tiền theo bảng kê.

Ví dụ tại A, nếu phần được nhận yêu cầu thu 700.000 đồng nhưng chứng từ chỉ ghi nhận thực thu 650.000 đồng, chênh lệch 50.000 đồng cần được xử lý. Không đổi số tiền phải thu thành 650.000 đồng để bảng kê cân. Cũng không dùng việc thu đủ tiền làm bằng chứng rằng K-A2 đã được giao.

## 10. Quy tắc nghiệp vụ nên được viết thành điều kiện rõ ràng

| Mã | Quy tắc | Dấu vết cần kiểm tra |
|---|---|---|
| PT-01 | Chỉ phát hành tuyến khả thi với tải khối lượng, thể tích và điều kiện xếp hàng đã xác nhận | Phiên bản tuyến, danh sách kiện, dữ liệu phương tiện |
| PT-02 | Một kiện không có hai phân công giao đang hiệu lực đồng thời | Lịch sử gán và hủy gán, thời điểm hiệu lực |
| PT-03 | Khung giờ phải có ý nghĩa thống nhất; đổi nghĩa không phải thay đổi hiển thị đơn thuần | Chính sách, dữ liệu giờ, kết quả tính lịch |
| PT-04 | Thay đổi thứ tự, địa chỉ, kiện hoặc phương tiện phải kiểm tra lại phần tuyến bị ảnh hưởng | Phiên bản trước/sau, cảnh báo, người phê duyệt |
| PT-05 | Chỉ kiện thực sự bàn giao thành công mới được trừ khỏi hàng còn giữ | Nhật ký theo kiện và bằng chứng giao |
| PT-06 | Giao một phần chỉ được chốt theo chính sách dịch vụ và quy tắc thu hộ tương ứng | Phạm vi chấp nhận, phạm vi từ chối, số phải thu |
| PT-07 | Gửi lại cùng sự kiện không tạo thêm kết quả nghiệp vụ | Mã sự kiện, kết quả xử lý, số đếm trước/sau |
| PT-08 | Dữ liệu đến muộn không tự ghi đè sự kiện đã xác thực có mâu thuẫn | Thời điểm xảy ra/nhận, tham chiếu lần giao, hồ sơ ngoại lệ |
| PT-09 | Kế hoạch chuyển tuyến không thay thế chứng từ chuyển trách nhiệm hàng và tiền | Biên bản hoặc nhật ký bàn giao, bảng kê COD |
| PT-10 | Công việc chưa phân phải hiện lý do, không bị loại âm thầm khỏi danh sách cần giao | Danh sách đầu vào, danh sách đã phân, danh sách chờ và lý do |

Các quyền ngoại lệ cần gắn với loại quyết định. Quyền sửa tuyến không có nghĩa là được phê duyệt vượt tải. Một ngoại lệ về giờ nhận cũng không tự cho phép thay đổi người được ký nhận hoặc miễn khoản phải thu.

## 11. Tiêu chí nghiệm thu gắn với vận hành

Các tiêu chí dưới đây minh họa cách kiểm tra hành vi, không chỉ kiểm tra rằng màn hình có nút “tạo tuyến”.

| Ca kiểm tra | Điều kiện và thao tác | Kết quả cần thấy |
|---|---|---|
| Vượt tải hai chiều | Gán cả mười kiện A–F lên V trong tình huống | Không phát hành như tuyến khả thi; hiển thị 605/600 kg và 3,65/3,60 m³, các kiện không bị mất khỏi danh sách cần xử lý |
| Đủ tải nhưng trễ giờ | Gán A–D lên V, thứ tự A → B → C → D, xuất phát 08:00 | Phát hiện D hoàn tất 11:25, ngoài khung kết thúc 09:30; không chỉ báo tổng tải đạt |
| Phương án hợp lệ | Dùng hai tuyến đã tính ở phần 7 | V tải 550 kg, 3,30 m³, về 11:20; M tải 55 kg, 0,35 m³, về 10:10; khung giờ đều đạt |
| Địa chỉ chưa xác minh | Điểm chỉ định vị được tới tâm khu vực và chưa xác nhận cổng nhận | Thể hiện chất lượng dữ liệu và yêu cầu xử lý theo chính sách; không khẳng định giờ giao chính xác như địa chỉ đã xác minh |
| Thiếu kiện lúc bốc | Tuyến có K-A2 nhưng kho chưa quét bàn giao được kiện này | Không tự ghi nhận đã lên xe; giữ xuất phát hoặc điều chỉnh phạm vi bằng quy trình được phép |
| Quét lặp lên xe | Gửi lại một sự kiện quét đã được chấp nhận | Số kiện và tải không tăng lần hai; truy được kết quả xử lý lặp |
| Giao một phần | Tại A chỉ bàn giao K-A1 theo điều kiện phần 8 | Bằng chứng chỉ bao phủ K-A1; K-A2 còn trên xe; lần giao một phần; phải thu 700.000 đồng |
| Cập nhật đến muộn | Sau khi đã nhận kết quả giao hợp lệ, nhận thêm sự kiện cũ mâu thuẫn | Không lùi trạng thái mù quáng; giữ lịch sử và đưa ra đối chiếu hoặc xử lý ngoại lệ |
| Đồng bộ sau mất mạng | Thiết bị gửi lại cùng kết quả giao cùng bằng chứng nhiều lần | Một kết quả giao nghiệp vụ, không nhân bản số tiền thu, còn thời điểm thực tế ban đầu |
| Đổi tuyến khi mất mạng | Điều phối muốn giao lại kiện mà người giữ hiện tại chưa liên lạc được | Không tạo phân công thực thi trùng hoặc chuyển trách nhiệm giả; thể hiện việc chuyển còn chờ xác minh |
| Lệch tiền | Phần giao A yêu cầu 700.000 đồng nhưng ghi nhận thu 650.000 đồng | Hiện chênh 50.000 đồng, giữ số gốc; tình trạng xử lý tiền tách khỏi phạm vi kiện đã giao |
| Bàn giao về kho | V mang K-A2 về K sau tuyến | Ghi nhận lần nhận lại thực tế; đối chiếu đúng một kiện 50 kg, 0,30 m³, không tự coi là hoàn tất hoàn trả cho người gửi |

Với các ca có thay đổi dữ liệu giữa chừng, cần kiểm tra cả người giao và điều phối đang nhìn phiên bản tuyến nào. Một phương án đúng trên màn hình điều phối nhưng chưa đến được thiết bị thực hiện chưa thể coi là thay đổi vận hành đã hoàn thành.

## 12. Đo chất lượng tuyến mà không làm sai động lực

Không chỉ theo dõi số điểm mỗi tài xế giao được. Những chỉ số hữu ích gồm:

- **Tỷ lệ công việc đủ điều kiện được phân:** phải nêu rõ thời điểm chốt và mẫu số; tách hàng chưa sẵn sàng, thiếu dữ liệu và thiếu năng lực.
- **Tỷ lệ hoàn tất trong khung giờ:** dùng cùng định nghĩa khung giờ ở khâu lập tuyến; lưu riêng khung giờ ban đầu và khung giờ được người nhận chấp thuận thay đổi.
- **Sai lệch thời gian đến và thời gian phục vụ:** giúp tách dự báo đường đi sai khỏi thiếu thời gian kiểm hàng, chờ hoặc thu hộ.
- **Mức sử dụng tải lúc xuất phát và tải lớn nhất theo chặng:** theo dõi riêng khối lượng và thể tích, không gộp thành một con số che mất giới hạn bị chạm.
- **Tỷ lệ giao thành công theo lần giao và theo kiện:** một điểm giao một phần không được tính như đã giao đủ mọi kiện.
- **Số lần đổi tuyến sau phát hành:** đi kèm lý do để phân biệt dữ liệu đầu vào kém với thay đổi hợp lý từ khách hàng.
- **Chênh lệch hàng và COD cuối tuyến:** dựa trên chứng từ thực tế, không suy ra chỉ từ việc tuyến được đánh dấu kết thúc.

Ví dụ, tăng số điểm trên một tuyến có thể giảm chi phí phân bổ nhưng làm tăng giao trễ và hàng quay về. Đánh giá tốt cần nhìn đồng thời khả năng thực hiện, chất lượng giao và trách nhiệm bàn giao.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Gán theo số đơn hoặc số điểm, không chốt danh sách mã kiện | Một đơn có nhiều kiện hoặc chỉ sẵn sàng một phần, khiến tải và trách nhiệm bị tính sai | Sai: một đơn bằng một đơn vị tải. Đúng: truy từng công việc về mã kiện, trạng thái sẵn sàng và chính sách giao đủ bộ |
| 2 | Chỉ kiểm tổng kg hoặc dùng khối lượng tính cước | Bỏ qua giới hạn không gian, cửa xe và xếp chồng nên hàng không lên xe được | Kiểm riêng kg thực, m³ hữu dụng và điều kiện xếp; 550 kg đạt không bù được việc vượt thể tích |
| 3 | Dùng tọa độ tâm khu vực làm cổng giao đã xác minh | Thời gian tiếp cận sai, xe đến đúng tọa độ nhưng không bàn giao được | Giữ địa chỉ gốc, chất lượng định vị và cổng nhận; đưa điểm chưa xác minh vào hàng chờ xử lý theo chính sách |
| 4 | Tính đúng hẹn theo giờ đến dù cam kết là giờ hoàn tất | Bỏ thời gian chờ, kiểm hàng, ký nhận và thu tiền làm tuyến trễ sau khi đã được công nhận hợp lệ | Dùng công thức đến → bắt đầu → hoàn tất; đến 09:55, phục vụ 10 phút, đóng cửa 10:00 phải bị báo trễ 5 phút |
| 5 | Trừ hết tải khi đóng điểm giao một phần | Nhầm điểm đã ghé với hàng đã bàn giao, dẫn đến nhận thêm hàng quá khả năng hoặc mất dấu kiện | Chỉ trừ mã kiện có bằng chứng hợp lệ; K-A2 vẫn cộng vào tải và danh sách hàng người giao giữ |
| 6 | Cộng thêm kết quả mỗi lần đồng bộ hoặc để bản tin cuối cùng ghi đè | Gửi lại khi mất mạng và dữ liệu đến muộn làm nhân đôi thu tiền hoặc lùi trạng thái đã giao | Chống lặp bằng mã sự kiện và phạm vi nghiệp vụ; đối chiếu lần giao, thời điểm xảy ra, bằng chứng trước khi cập nhật |
| 7 | Đổi người phụ trách tuyến đồng nghĩa đã chuyển cả hàng lẫn tiền | Kế hoạch thay thế chứng từ khiến hai người cùng nhận việc hoặc không ai nhận trách nhiệm COD | Chuyển tuyến có phiên bản và xác nhận; chuyển hàng có mã kiện, hai bên, thời điểm; chuyển tiền phải có bảng kê riêng |

## Bài thực hành

Các ca dưới đây độc lập với nhau và với sản phẩm mẫu A–F. Dữ liệu đều minh họa cho hàng thông thường; không suy thêm thời gian đường đi hay chính sách chưa cho.

1. **Bài 1 — Xác định phạm vi và tải xuất phát.** Đơn DH-11 gắn vận đơn VD-11 gồm P11: 45 kg, 0,25 m³ và P12: 35 kg, 0,20 m³. Đơn DH-12 gắn VD-12 gồm P13: 20 kg, 0,15 m³. Cả ba kiện đã sẵn sàng; xe X có giới hạn 90 kg, 0,55 m³; kích thước kiện phù hợp, không có COD hoặc ràng buộc giờ bổ sung. Yêu cầu: lập bảng tải nếu gán cả ba kiện và nếu dời P13 sang danh sách chưa phân; kết luận từng giới hạn; liệt kê mã kiện, vận đơn trên tuyến sau sửa và trạng thái của P13. Không được gọi việc gán tuyến là đã giao hàng.
2. **Bài 2 — Kiểm tra lịch và tác động chậm phục vụ.** Xe đi K → X → Y → K lúc 08:00, tải hợp lệ và ca kết thúc 10:00. Chặng K → X là 20 phút, X → Y là 25 phút, Y → K là 20 phút. X nhận 08:30–09:00, phục vụ 15 phút; Y nhận 09:00–09:30, phục vụ 15 phút. Cả hai yêu cầu hoàn tất trước hoặc đúng giờ đóng. Yêu cầu: tính giờ đến, chờ, bắt đầu, hoàn tất và về kho; sau đó tính lại nếu chỉ thời gian phục vụ X tăng thêm 10 phút. Nêu điểm vi phạm và hành động điều phối; không tự khẳng định đảo thứ tự sẽ giải quyết được vì chưa có dữ liệu các chặng đó.
3. **Bài 3 — Đồng bộ ngoại tuyến, giao một phần và tiền thu hộ.** VD-31 có C1: 30 kg, 0,18 m³, COD 300.000 đồng; C2: 20 kg, 0,12 m³, COD 200.000 đồng. Chính sách cho phép giao từng kiện theo số COD đã phân bổ. Nhật ký lên xe của cả hai đã được xác nhận lúc 08:00. Lần L30 không gặp người nhận lúc 08:50; sự kiện thất bại E30 chỉ đến hệ thống lúc 09:45. Lần L31 lúc 09:10 khách nhận C1, không nhận C2; bằng chứng POD31 chỉ bao phủ C1, chứng từ thu 280.000 đồng. Sự kiện E31 của L31 đến lúc 09:40 rồi được gửi lại nguyên mã E31 lúc 09:41. Không có bàn giao hoặc thu tiền khác. Yêu cầu: lập bảng xử lý ba bản tin theo thứ tự nhận; kết luận trạng thái từng kiện, tải còn giữ, số phải thu của L31, thực thu, chênh lệch và phần COD chưa phát sinh thu. Giải thích vì sao bản tin đến sau không được lùi C1 về chưa giao.
4. **Bài 4 — Thiết kế chuyển tuyến có kiểm soát trách nhiệm.** Tuyến T40-v1 do A giữ, xe giới hạn 80 kg, 0,50 m³, xuất phát 09:00 với J1: 40 kg, 0,25 m³, COD 400.000 đồng và J2: 30 kg, 0,20 m³, COD 300.000 đồng. J1 giao đủ lúc 09:20, bằng chứng và thu đủ 400.000 đồng đã xác nhận; J2 chưa giao. Thiết bị A mất kết nối từ 09:22. Lúc 09:25 điều phối muốn chuyển J2 sang tuyến T41 do B giữ; xe B đang mang 20 kg, 0,10 m³ hàng thu hồi về kho, không còn điểm giao khác, giới hạn xe là 60 kg, 0,35 m³. Đến 09:35 liên lạc được cả hai; nếu xác nhận bàn giao J2 tại H lúc 09:40 thì B đi H → J2 mất 15 phút, J2 nhận 10:00–10:30, phục vụ 10 phút, rồi về kho mất 20 phút, ca B kết thúc 11:00. Không nhận thêm hàng, không bàn giao tiền tại H; các kiện phù hợp kích thước và điểm tiếp cận. Yêu cầu: nêu việc phải giữ chờ ở 09:25, kiểm tải hai xe sau bàn giao, lập lịch mới của B, xác định người giữ 400.000 đồng và viết ít nhất bốn tiêu chí Given–When–Then cho mất mạng, bàn giao, tải/giờ, COD. Phân biệt phương án dự kiến với thay đổi đã được xác nhận thực hiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Đáp án Bài 1.** Hai phương án phải được so với cả hai giới hạn độc lập:

   | Phương án | Khối lượng so với 90 kg | Thể tích so với 0,55 m³ | Kết luận |
   |---|---|---|---|
   | Gán P11, P12, P13 | 100 kg, vượt 10 kg | 0,60 m³, vượt 0,05 m³ | Không phát hành như tuyến khả thi |
   | Dời P13, giữ P11 và P12 | 80 kg, dư 10 kg | 0,45 m³, dư 0,10 m³ | Đạt cả hai giới hạn |

   Tuyến chứa P11, P12 thuộc VD-11; VD-12/P13 ở danh sách chưa phân, có lý do không đủ năng lực nếu gán chung xe X. P13 vẫn sẵn sàng tại kho, chưa có bàn giao lên xe hoặc kết quả giao. Hai đơn không thể được dùng thay ba kiện khi tính tải.
2. **Đáp án Bài 2.** Lịch gốc: đến X 08:20, chờ 10 phút, bắt đầu 08:30, xong 08:45; đến Y 09:10, không chờ, xong 09:25; về K 09:45. Tất cả cửa sổ và ca đều đạt. Khi X phục vụ 25 phút: X vẫn bắt đầu 08:30, xong 08:55; Y đến/bắt đầu 09:20, xong 09:35; về K 09:55. X và ca vẫn đạt nhưng Y trễ 5 phút nên tuyến không còn đáp ứng mọi ràng buộc. Điều phối cần đánh giá phương án khác có dữ liệu đầy đủ hoặc xin xác nhận đổi điều kiện theo thẩm quyền; ETA mới không tự có nghĩa khách đồng ý giờ nhận mới.
3. **Đáp án Bài 3.** Xử lý theo bảng dưới đây; phạm vi hiện trạng phải được dựng từ các sự kiện đã đối chiếu, không theo bản tin nhận cuối cùng.

   | Nhận bản tin | Xử lý nghiệp vụ | Tác động |
   |---|---|---|
   | E31 lúc 09:40, xảy ra 09:10 | Chấp nhận một kết quả L31 giao một phần với POD31 và chứng từ thu | C1 đã giao; C2 còn trên xe; ghi một khoản thực thu 280.000 đồng |
   | E31 gửi lại lúc 09:41 | Nhận diện cùng mã, trả lại kết quả đã xử lý, lưu dấu gửi lại nếu cần | Không tạo lần giao, trừ tải hoặc cộng tiền lần hai |
   | E30 lúc 09:45, xảy ra 08:50 thuộc L30 | Ghi lịch sử thất bại của lần trước, đối chiếu phạm vi/thời gian | Không lùi kết quả hợp lệ của C1 ở L31 vì L30 xảy ra trước và là lần khác |

   Tải còn giữ là C2: 20 kg, 0,12 m³. L31 phải thu 300.000 đồng, thực thu 280.000 đồng, thiếu 20.000 đồng cần xử lý; 200.000 đồng phân bổ cho C2 chưa phát sinh thu trong L31, không cộng thành thiếu quỹ. Chưa có thông tin nộp tiền nên chỉ xác định người giao đang giữ 280.000 đồng theo chứng từ, không đánh dấu đã nộp. Giữ cả giờ xảy ra và giờ nhận để giải thích thứ tự; POD31 không chứng minh C2 đã được giao.
4. **Đáp án Bài 4.** Lúc 09:25 có thể tính phương án chuyển nhưng phải giữ việc thực thi chuyển J2 ở trạng thái chờ xác minh người giữ và xác nhận; không tạo hai phân công giao đang hiệu lực. Sau 09:35, kiểm danh sách còn giữ và chuẩn bị phiên bản thay thế liên quan cho cả hai tuyến theo quy trình. Phân công J2 của T40 chỉ kết thúc cùng mốc kích hoạt phân công J2 cho T41 khi bàn giao thực tế tại H lúc 09:40 được hai bên xác nhận; trước mốc này A vẫn giữ J2 và phương án cho B chưa có hiệu lực thực thi. Hiệu lực chuyển trách nhiệm không chỉ dựa vào thao tác sửa tên.

   Tải A sau giao J1 là 30 kg, 0,20 m³; sau bàn giao J2 tại H là 0 kg, 0 m³. B nhận J2 thành 50 kg, 0,30 m³, dưới 60 kg và 0,35 m³. B đến J2 lúc 09:55, chờ 5 phút, bắt đầu 10:00, xong 10:10, về kho 10:30: đạt cửa sổ và ca; sau khi giao J2, B còn 20 kg, 0,10 m³ hàng thu hồi tới lúc bàn giao về kho. Đây là lịch có điều kiện bàn giao lúc 09:40, phải tính lại nếu bàn giao trễ. Khoản 400.000 đồng của J1 vẫn do A giữ tới khi có chứng từ nộp/chuyển tiền riêng; B mang J2 không đồng nghĩa đã nhận tiền này.

   - **Given** A mất mạng và J2 chưa có xác nhận bàn giao, **When** điều phối tạo đề xuất lúc 09:25, **Then** đề xuất chờ xác minh, không chốt B đã giữ J2 hoặc tạo phân công thực thi trùng.
   - **Given** hai bên xác nhận đúng J2 tại H lúc 09:40, **When** ghi sự kiện bàn giao và phiên bản tuyến được tiếp nhận, **Then** chỉ một phân công có hiệu lực cho J2, lịch sử nối được người giữ A → B và phiên bản trước/sau.
   - **Given** xe B có 20 kg, 0,10 m³, **When** chèn J2 theo lịch đã cho, **Then** hiển thị tải 50 kg, 0,30 m³, hoàn tất 10:10, về 10:30; nếu thay dữ kiện thì kiểm lại trước khi công nhận khả thi.
   - **Given** J1 đã thu 400.000 đồng và chỉ chuyển hàng J2, **When** chốt bàn giao tại H, **Then** tiền J1 vẫn thuộc bảng kê của A; B chỉ có nghĩa vụ tiếp tục giao và thu 300.000 đồng cho J2 khi giao hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai vận đơn cùng tòa nhà có thể dùng chung điểm dừng nhưng không được tự gộp bằng chứng giao và COD?
2. Một tuyến vừa đủ tải khối lượng có chắc chắn xếp được hàng không? Nêu hai điều kiện phải kiểm thêm.
3. Nếu quy định hoàn tất trước 10:00, xe đến lúc 09:55 và phục vụ 10 phút thì có đúng hẹn không? Vì sao?
4. Vì sao phương án đã đáp ứng mọi khung giờ chưa đủ để kết luận tối ưu toàn cục?
5. Khi thiết bị chưa đồng bộ, vì sao không được suy ra kiện chưa giao để giao trùng sang tuyến khác?
6. Vì sao không được giảm số phải thu để làm bảng kê COD cân với số thực thu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Đáp án Câu 1.** Điểm dừng là cách tổ chức tiếp cận và đỗ xe; nghĩa vụ ký nhận, phạm vi kiện, người nhận và tiền thuộc từng vận đơn/lần giao. Dùng chung điểm không làm mất nghĩa vụ chứng minh riêng, nên phải giữ liên kết chi tiết ngay cả khi tiết kiệm chặng di chuyển.
2. **Đáp án Câu 2.** Không. Ít nhất phải kiểm thể tích hữu dụng và khả năng đưa/xếp kiện qua cửa xe theo kích thước, xếp chồng, thứ tự dỡ. Tổng kg đạt chỉ chứng minh một chiều giới hạn vật lý.
3. **Đáp án Câu 3.** Không đúng hẹn theo định nghĩa đã cho: hoàn tất 10:05, trễ 5 phút. Đổi sang tính giờ đến sẽ thay nghĩa cam kết chứ không phải chỉ đổi cách hiển thị.
4. **Đáp án Câu 4.** Khả thi nghĩa là đạt các ràng buộc đã kiểm; tối ưu còn cần mục tiêu đo được và căn cứ so sánh các phương án trong phạm vi xét. Thiếu thời gian các chặng khác hoặc chi phí không cho phép khẳng định tuyến hiện tại ngắn nhất/rẻ nhất.
5. **Đáp án Câu 5.** Chưa nhận dữ liệu không có nghĩa việc chưa xảy ra. Người giao có thể đã giao hợp lệ khi ngoại tuyến; cần xác minh người giữ, kết quả và việc tiếp nhận phiên bản trước khi chuyển công việc, nếu không có thể giao trùng hoặc chuyển trách nhiệm giả.
6. **Đáp án Câu 6.** Số phải thu xuất phát từ kết quả giao và chính sách đã xác nhận, còn thực thu là sự kiện tiền có chứng từ. Sửa phải thu để che lệch làm mất dấu thiếu/thu thừa và trách nhiệm xử lý; cần giữ cả hai số và khoản chênh lệch có hồ sơ đối soát.

</details>

## Checklist nghiệm thu

- [ ] Mỗi công việc trên tuyến truy được đến đúng mã kiện, vận đơn và điều kiện giao đủ bộ/giao tách.
- [ ] Địa chỉ gốc, bản chuẩn hóa, điểm tiếp cận và chất lượng xác minh được giữ riêng; điểm thiếu dữ liệu có hướng xử lý.
- [ ] Khung giờ có ngày, múi giờ, nguồn xác nhận, mức bắt buộc và định nghĩa rõ giờ đến/bắt đầu/hoàn tất.
- [ ] Tải kg thực và m³ hữu dụng được kiểm độc lập; kiện phù hợp kích thước, khả năng xếp và lấy hàng.
- [ ] Lịch tính đủ chờ, phục vụ, giờ hàng sẵn sàng, chặng về và ca; mọi vi phạm có điểm/chặng và lý do cụ thể.
- [ ] Danh sách đã phân cộng danh sách chưa phân đối chiếu đủ đầu vào; mỗi kiện chỉ có một phân công giao đang hiệu lực.
- [ ] Phiên bản phát hành/điều chỉnh có phạm vi, người phê duyệt, thời điểm và xác nhận người thực hiện đã tiếp nhận.
- [ ] Quét thiếu/thừa/sai xe bị phát hiện trước xuất phát; quét lặp không tăng số kiện hoặc tải.
- [ ] Giao một phần chỉ trừ tải và chốt bằng chứng cho kiện thực nhận; kiện còn lại giữ rõ người chịu trách nhiệm.
- [ ] Đồng bộ lại và dữ liệu sai thứ tự không nhân đôi lần giao/thu tiền hoặc tự lùi kết quả hợp lệ; lưu cả hai loại thời điểm.
- [ ] Chuyển tuyến khi mất mạng phải xác minh và có bàn giao thực tế; chuyển hàng và chuyển tiền có chứng từ tách biệt.
- [ ] COD đối chiếu phải thu, thực thu, đã nộp/bàn giao theo từng phạm vi; khoản chưa phát sinh thu và chênh lệch không bị trộn.

## Kết luận

Phân tuyến đúng bắt đầu từ kiện hàng thực sự sẵn sàng, địa chỉ có thể tiếp cận và khung giờ được hiểu thống nhất. Sau đó mới ghép phương tiện, kiểm tải, sắp điểm và tính lịch đầy đủ cả chờ, phục vụ và chặng về.

Kế hoạch phải tiếp tục đứng vững khi gặp giao một phần, thay đổi địa chỉ, quét trùng hoặc mất kết nối. Muốn vậy, mỗi quyết định phân tuyến cần nối được với phiên bản kế hoạch, từng kiện, từng lần giao, bằng chứng giao hàng và trách nhiệm COD. Kết quả cần hướng đến không phải một đường đi đẹp trên bản đồ, mà là một tuyến có thể thực hiện và có thể giải trình đến cuối ca.


## Tài liệu tham khảo

1. [Google OR-Tools — Vehicle Routing](https://developers.google.com/optimization/routing): Tra cứu cách biểu diễn bài toán phân tuyến, giới hạn năng lực xe và cửa sổ thời gian; dùng để kiểm tra mô hình ràng buộc, không xem kết quả tính toán là chứng từ bàn giao.
2. [Liên minh Bưu chính Thế giới (UPU) — Standards, S42](https://www.upu.int/): Tra cứu tiêu chuẩn S42 về thành phần địa chỉ bưu chính và mẫu địa chỉ theo quốc gia trong khu vực Standards; hỗ trợ phân biệt dữ liệu địa chỉ chuẩn hóa với điểm tiếp cận giao thực tế.
3. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện về đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ để nối lịch sử kiện với bàn giao; tiêu chuẩn không tự thay thế quy tắc nội bộ về giao một phần hay phân bổ COD.
